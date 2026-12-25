// 예약 저장·배정·입퇴실(설계 2.6). 쓰기는 모두 한 거래 안에서 outbox 에 함께 적재한다.
//
// ★ 대표 확정 원칙(2026-12-25):
//   · 강제 자동배정 금지 — 호실은 "주인이 정한다". 시스템이 손님을 어떤 방으로도 멋대로 넣지 않는다.
//   · 체크인 때 청소 전이라고 다른 방으로 자동 이동하지 않는다. 주인이 정한 방을 유지한다.
//   · 미지정 예약은 "미지정" 그대로 둔다. hold_unit_id 는 "겹침·내보내기 방어용 임시 자리"일 뿐
//     손님의 방 배정이 아니다(화면에는 계속 「미지정」으로 보인다). 주인이 나중에 방을 고른다.
//   · 채널(에어비앤비)로 들어온 예약도 방을 멋대로 정하지 않는다 — 가져오기 차단은 그 주소의 "그 방"만 막는다.
//   · 직원 예약 입력은 기본 꺼짐(주인만). 숙소가 켜면 직원도 입력할 수 있다(site.staff_can_book).
import type { DB } from "../db/db";
import { nowIso, tx } from "../db/db";
import { enqueue } from "./outbox";
import { computeBlockRange, defaultStayTimes } from "./time";
import * as crypto from "node:crypto";

export type Role = "owner" | "staff";
export type StayType = "night" | "dayuse";
export type ResStatus = "held" | "confirmed" | "checked_in" | "checked_out" | "cancelled" | "no_show";

export interface SaveInput {
  id?: string;                 // 없으면 새 예약
  unitId: string | null;       // 주인이 고른 방. null 이면 미지정
  stayType: StayType;
  // 숙박: checkinDate·checkoutDate(+숙소/객실 기본 시각). 대실: checkinAt·checkoutAt 직접.
  checkinDate?: string;
  checkoutDate?: string;
  checkinAt?: string;          // 대실일 때(협정 세계시 ISO)
  checkoutAt?: string;
  source?: "manual" | "airbnb_block";
  guestId?: string | null;
  headcount?: number | null;
  amount?: number | null;
}

export interface SiteTimes {
  id: string; timezone: string; checkin_time: string; checkout_time: string; staff_can_book: number;
}

function site(db: DB): SiteTimes {
  const s = db.prepare("select id, timezone, checkin_time, checkout_time, staff_can_book from site limit 1").get() as SiteTimes | undefined;
  if (!s) throw new Error("SITE_NOT_SET"); // 처음 설정 마법사 전
  return s;
}

function unitTimes(db: DB, unitId: string, s: SiteTimes): { ci: string; co: string } {
  const u = db.prepare("select checkin_time, checkout_time from unit where id = ? and deleted_at is null").get(unitId) as
    { checkin_time: string | null; checkout_time: string | null } | undefined;
  return { ci: u?.checkin_time ?? s.checkin_time, co: u?.checkout_time ?? s.checkout_time };
}

// 살아 있는 예약(막힘 판정 대상): 'held','confirmed','checked_in'. 아래 쿼리에 직접 박는다.

// 그 "막는 방"에서 [ci,co) 와 겹치는 살아 있는 예약이 있는지(자기 자신 제외).
function overlaps(db: DB, blockUnit: string, ci: string, co: string, exceptId: string): boolean {
  const row = db.prepare(
    `select 1 from reservation
      where coalesce(unit_id, hold_unit_id) = ?
        and deleted_at is null and status in ('held','confirmed','checked_in')
        and id <> ?
        and checkin_at < ? and checkout_at > ?
      limit 1`,
  ).get(blockUnit, exceptId, co, ci);
  return Boolean(row);
}

// 그 시간대에 비어 있는 방을 "뒤쪽부터" 하나 고른다(임시 자리 전용. 손님 배정 아님).
function freeRoomForBlock(db: DB, ci: string, co: string, exceptId: string): string | null {
  const units = db.prepare("select id from unit where deleted_at is null and active = 1 order by sort_order desc, id desc").all() as Array<{ id: string }>;
  for (const u of units) {
    if (!overlaps(db, u.id, ci, co, exceptId)) return u.id;
  }
  return null;
}

export interface SaveResult {
  ok: boolean;
  id?: string;
  why?: "forbidden" | "overlap" | "no_free_room" | "bad_time" | "site_not_set";
  conflictWith?: string;
}

// 예약 저장. 겹치면 거절(수동). 미지정이면 임시 자리로 겹침만 막고 손님은 「미지정」으로 둔다.
export function saveReservation(input: SaveInput, actor: string, role: Role): SaveResult {
  return tx((db): SaveResult => {
    const s = site(db);
    if (role === "staff" && s.staff_can_book !== 1) return { ok: false, why: "forbidden" };

    const source = input.source ?? "manual";
    const id = input.id ?? crypto.randomUUID();

    // 시각 계산
    let ci: string, co: string, ciDate: string, coDate: string;
    if (input.stayType === "night") {
      if (!input.checkinDate || !input.checkoutDate) return { ok: false, why: "bad_time" };
      const unit = input.unitId ? unitTimes(db, input.unitId, s) : { ci: s.checkin_time, co: s.checkout_time };
      const t = defaultStayTimes(input.checkinDate, input.checkoutDate, s.timezone, unit.ci, unit.co);
      ci = t.checkin_at; co = t.checkout_at; ciDate = input.checkinDate; coDate = input.checkoutDate;
    } else {
      if (!input.checkinAt || !input.checkoutAt) return { ok: false, why: "bad_time" };
      ci = input.checkinAt; co = input.checkoutAt;
      ciDate = ci.slice(0, 10); coDate = co.slice(0, 10); // 표시용(간이). 정밀 표시는 화면에서 숙소 tz 로.
    }
    if (Date.parse(co) <= Date.parse(ci)) return { ok: false, why: "bad_time" };

    // "막는 방" 정하기: 주인이 고른 방이 있으면 그 방. 없으면(미지정) 임시 자리를 잡는다(겹침 방어용).
    let holdUnit: string | null = null;
    let blockUnit: string | null = input.unitId;
    if (!input.unitId) {
      holdUnit = freeRoomForBlock(db, ci, co, id);
      if (!holdUnit) return { ok: false, why: "no_free_room" }; // 빈 방이 하나도 없으면 미지정 예약 거절
      blockUnit = holdUnit;
    }

    // 겹침 검사. 수동 예약은 거절, 외부 차단은 conflict 로 적고 저장은 진행(설계 2.6·5.5).
    if (overlaps(db, blockUnit!, ci, co, id)) {
      if (source === "manual") return { ok: false, why: "overlap" };
      recordConflict(db, blockUnit!, ci, co, coDate, "import_vs_manual");
    }

    const { block_from, block_to } = computeBlockRange(ci, co, s.timezone, s.checkin_time, s.checkout_time);
    const hasConflict = source === "airbnb_block" && overlaps(db, blockUnit!, ci, co, id) ? 1 : 0;
    const now = nowIso();
    const existing = db.prepare("select id, status from reservation where id = ?").get(id) as { id: string } | undefined;
    if (existing) {
      db.prepare(
        `update reservation set unit_id=?, hold_unit_id=?, guest_id=?, stay_type=?, checkin_at=?, checkout_at=?,
           checkin_date=?, checkout_date=?, block_from=?, block_to=?, source=?, headcount=?, amount=?,
           has_conflict=?, updated_at=? where id=?`,
      ).run(input.unitId, holdUnit, input.guestId ?? null, input.stayType, ci, co, ciDate, coDate,
        block_from, block_to, source, input.headcount ?? null, input.amount ?? null, hasConflict, now, id);
    } else {
      db.prepare(
        `insert into reservation(id, site_id, unit_id, hold_unit_id, guest_id, stay_type, checkin_at, checkout_at,
           checkin_date, checkout_date, block_from, block_to, status, source, headcount, amount, has_conflict, created_by, updated_at)
         values (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)`,
      ).run(id, s.id, input.unitId, holdUnit, input.guestId ?? null, input.stayType, ci, co, ciDate, coDate,
        block_from, block_to, "confirmed", source, input.headcount ?? null, input.amount ?? null, hasConflict, actor, now);
    }
    enqueue(db, "booking", id);
    audit(db, actor, existing ? "reservation_update" : "reservation_create", id);
    return { ok: true, id };
  });
}

// 주인이 방을 지정한다. 임시 자리는 비운다. (강제 자동배정의 반대 — 사람이 정하는 유일한 길)
export function assignRoom(resId: string, unitId: string, actor: string, role: Role): SaveResult {
  return tx((db): SaveResult => {
    const s = site(db);
    if (role === "staff" && s.staff_can_book !== 1) return { ok: false, why: "forbidden" };
    const r = db.prepare("select checkin_at, checkout_at from reservation where id=? and deleted_at is null").get(resId) as
      { checkin_at: string; checkout_at: string } | undefined;
    if (!r) return { ok: false, why: "bad_time" };
    if (overlaps(db, unitId, r.checkin_at, r.checkout_at, resId)) return { ok: false, why: "overlap" };
    db.prepare("update reservation set unit_id=?, hold_unit_id=null, updated_at=? where id=?").run(unitId, nowIso(), resId);
    enqueue(db, "booking", resId);
    audit(db, actor, "reservation_assign", `${resId}->${unitId}`);
    return { ok: true, id: resId };
  });
}

// 입실 처리. ★ 방을 바꾸지 않는다. 청소 전이어도 주인이 정한 방 그대로 둔다.
export function checkIn(resId: string, actor: string): SaveResult {
  return setStatus(resId, "checked_in", actor);
}

// 퇴실 처리. 그 방 청소를 '청소 필요'로 바꾼다(설계 4.1 화면 6). 방 이동 없음.
export function checkOut(resId: string, actor: string): SaveResult {
  return tx((db): SaveResult => {
    const r = db.prepare("select unit_id, hold_unit_id from reservation where id=? and deleted_at is null").get(resId) as
      { unit_id: string | null; hold_unit_id: string | null } | undefined;
    if (!r) return { ok: false, why: "bad_time" };
    db.prepare("update reservation set status='checked_out', actual_out_at=?, updated_at=? where id=?").run(nowIso(), nowIso(), resId);
    enqueue(db, "booking", resId);
    const room = r.unit_id ?? r.hold_unit_id;
    if (room) setCleaningInternal(db, room, "dirty", actor);
    audit(db, actor, "reservation_checkout", resId);
    return { ok: true, id: resId };
  });
}

export function cancelReservation(resId: string, actor: string): SaveResult {
  return setStatus(resId, "cancelled", actor);
}

function setStatus(resId: string, status: ResStatus, actor: string): SaveResult {
  return tx((db): SaveResult => {
    const r = db.prepare("select id from reservation where id=? and deleted_at is null").get(resId);
    if (!r) return { ok: false, why: "bad_time" };
    db.prepare("update reservation set status=?, updated_at=? where id=?").run(status, nowIso(), resId);
    enqueue(db, "booking", resId);
    audit(db, actor, `reservation_${status}`, resId);
    return { ok: true, id: resId };
  });
}

function recordConflict(db: DB, unitId: string, _ci: string, _co: string, _coDate: string, kind: "import_vs_manual" | "manual_vs_manual"): void {
  const id = crypto.randomUUID();
  // block_from/to 는 간이로 날짜만(충돌 표시는 비민감). 폰에는 booking.has_conflict 로 전달된다(설계 2.4).
  db.prepare("insert into conflict(id, unit_id, block_from, block_to, kind, created_at) values (?,?,?,?,?,?)")
    .run(id, unitId, _ci.slice(0, 10), _co.slice(0, 10), kind, nowIso());
}

// 청소 상태 바꾸기(화면 6에서도 부른다). cleaning.ts 와 중복을 피하려 내부 공용.
export function setCleaningInternal(db: DB, unitId: string, state: string, actor: string): void {
  const now = nowIso();
  const prev = db.prepare("select state from cleaning where unit_id=?").get(unitId) as { state: string } | undefined;
  db.prepare(
    `insert into cleaning(unit_id, state, changed_by, epoch, seq, updated_at) values (?,?,?,0,0,?)
       on conflict(unit_id) do update set state=excluded.state, changed_by=excluded.changed_by, updated_at=excluded.updated_at`,
  ).run(unitId, state, actor, now);
  db.prepare("insert into cleaning_log(unit_id, from_state, to_state, changed_by, at) values (?,?,?,?,?)")
    .run(unitId, prev?.state ?? null, state, actor, now);
  enqueue(db, "cleaning", unitId);
}

function audit(db: DB, actor: string, action: string, detail: string): void {
  db.prepare("insert into audit(actor, action, detail, at) values (?,?,?,?)").run(actor, action, detail, nowIso());
}
