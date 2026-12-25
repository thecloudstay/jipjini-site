// 화면이 읽는 조회 모델. 전부 숙소 시간대 기준 계산. 직원에게는 손님 전화 뒤 4자리만 준다(설계 3.2).
import type { DB } from "../db/db";
import { todayInTz, addDays, daysBetween } from "../domain/time";
import { decField } from "../domain/crypto";
import { SyncState } from "../sync/state";
import * as outbox from "../domain/outbox";

function siteRow(db: DB): { id: string; timezone: string; name: string; checkin_time: string; checkout_time: string; staff_can_book: number; guest_keep_days: number } | undefined {
  return db.prepare("select id, timezone, name, checkin_time, checkout_time, staff_can_book, guest_keep_days from site limit 1").get() as never;
}

// 오늘 숫자 4개: 오늘 입실·오늘 퇴실·투숙 중·빈 방(설계 4.1 화면 3).
export function todayNumbers(db: DB): { checkin: number; checkout: number; staying: number; empty: number; date: string } {
  const s = siteRow(db);
  const tz = s?.timezone ?? "Asia/Seoul";
  const today = todayInTz(tz);
  const checkin = (db.prepare("select count(*) c from reservation where checkin_date=? and deleted_at is null and status in ('held','confirmed','checked_in')").get(today) as { c: number }).c;
  const checkout = (db.prepare("select count(*) c from reservation where checkout_date=? and deleted_at is null and status in ('checked_in','checked_out','confirmed')").get(today) as { c: number }).c;
  const staying = (db.prepare("select count(*) c from reservation where checkin_date<=? and checkout_date>? and deleted_at is null and status in ('confirmed','checked_in')").get(today, today) as { c: number }).c;
  const units = (db.prepare("select count(*) c from unit where deleted_at is null and active=1").get() as { c: number }).c;
  // 오늘 밤 막힌 방 수 = 오늘을 막는 살아 있는 예약의 서로 다른 '막는 방' 수.
  const blocked = (db.prepare(
    `select count(distinct coalesce(unit_id, hold_unit_id)) c from reservation
      where deleted_at is null and status in ('held','confirmed','checked_in')
        and block_from <= ? and block_to > ?`,
  ).get(today, today) as { c: number }).c;
  return { checkin, checkout, staying, empty: Math.max(0, units - blocked), date: today };
}

// 14일(또는 30일) 달력: 가로 날짜 × 세로 객실 + 미지정 줄.
export function calendar(db: DB, days: number): {
  dates: string[];
  units: Array<{ id: string; name: string }>;
  cells: Array<{ unit_id: string | null; date: string; status: string; source: string; has_conflict: boolean; stay_type: string; res_id: string }>;
} {
  const s = siteRow(db);
  const tz = s?.timezone ?? "Asia/Seoul";
  const start = todayInTz(tz);
  const dates: string[] = [];
  for (let i = 0; i < days; i++) dates.push(addDays(start, i));
  const end = addDays(start, days);
  const units = db.prepare("select id, name from unit where deleted_at is null and active=1 order by sort_order, id").all() as Array<{ id: string; name: string }>;
  const rows = db.prepare(
    `select id, unit_id, hold_unit_id, status, source, has_conflict, stay_type, block_from, block_to
       from reservation where deleted_at is null and status in ('held','confirmed','checked_in','checked_out')
         and block_from < ? and block_to > ?`,
  ).all(end, start) as Array<{ id: string; unit_id: string | null; hold_unit_id: string | null; status: string; source: string; has_conflict: number; stay_type: string; block_from: string; block_to: string }>;
  const cells: Array<{ unit_id: string | null; date: string; status: string; source: string; has_conflict: boolean; stay_type: string; res_id: string }> = [];
  for (const r of rows) {
    const shownUnit = r.unit_id; // 미지정이면 null → '미지정' 줄
    for (let d = r.block_from; daysBetween(r.block_to, d) > 0; d = addDays(d, 1)) {
      if (daysBetween(d, start) < 0 || daysBetween(end, d) <= 0) continue;
      cells.push({ unit_id: shownUnit, date: d, status: r.status, source: r.source, has_conflict: Boolean(r.has_conflict), stay_type: r.stay_type, res_id: r.id });
    }
  }
  return { dates, units, cells };
}

// 예약 장부: 검색(이름·전화 뒤자리·날짜). role 로 손님 표시를 좁힌다.
export function ledger(db: DB, q: { from?: string; to?: string; phone4?: string }, role: "owner" | "staff"): Array<Record<string, unknown>> {
  const rows = db.prepare(
    `select r.id, r.unit_id, r.hold_unit_id, r.stay_type, r.checkin_date, r.checkout_date, r.checkin_at, r.checkout_at,
            r.status, r.source, r.headcount, r.amount, r.guest_id, r.has_conflict
       from reservation r
      where r.deleted_at is null
        and (? is null or r.checkout_date >= ?)
        and (? is null or r.checkin_date <= ?)
      order by r.checkin_at desc limit 500`,
  ).all(q.from ?? null, q.from ?? null, q.to ?? null, q.to ?? null) as Array<Record<string, unknown>>;
  const out: Array<Record<string, unknown>> = [];
  for (const r of rows) {
    const g = r["guest_id"] ? db.prepare("select name_enc, phone_enc, phone_last4 from guest where id=?").get(r["guest_id"]) as { name_enc: Buffer | null; phone_enc: Buffer | null; phone_last4: string | null } | undefined : undefined;
    if (q.phone4 && g?.phone_last4 !== q.phone4) continue;
    // 손님 표시: 주인은 전체, 직원은 뒤 4자리만(금액도 숨긴다).
    const name = role === "owner" ? decField(g?.name_enc ?? null) : null;
    const phone = role === "owner" ? decField(g?.phone_enc ?? null) : (g?.phone_last4 ? `****${g.phone_last4}` : null);
    out.push({
      id: r["id"], unit_id: r["unit_id"], unassigned: r["unit_id"] === null,
      stay_type: r["stay_type"], checkin_date: r["checkin_date"], checkout_date: r["checkout_date"],
      checkin_at: r["checkin_at"], checkout_at: r["checkout_at"], status: r["status"], source: r["source"],
      headcount: r["headcount"], amount: role === "owner" ? r["amount"] : null,
      guest_name: name, guest_phone: phone, has_conflict: Boolean(r["has_conflict"]),
    });
  }
  return out;
}

// 청소 상태 격자.
export function cleaningGrid(db: DB): Array<{ unit_id: string; name: string; state: string }> {
  return db.prepare(
    `select u.id as unit_id, u.name, coalesce(c.state,'clean') as state
       from unit u left join cleaning c on c.unit_id=u.id
      where u.deleted_at is null and u.active=1 order by u.sort_order, u.id`,
  ).all() as Array<{ unit_id: string; name: string; state: string }>;
}

// 상태 줄(설계 4.2)에 쓸 요약.
export function statusSummary(db: DB): {
  last_push_ok: string | null; pending: number; oldest_pending_sec: number;
  rejected: number; rejected_booking: number; site_state: string; export_ok: boolean; export_reason: string | null;
} {
  const p = outbox.pendingStats(db);
  const r = outbox.rejectedStats(db);
  const state = SyncState.siteState(db);
  // 내보내기 정상/중단(설계 5.6 판정의 로컬 요약 — 실제 응답은 클라우드 함수가 낸다).
  let exportOk = state === "active" && r.rejected_booking === 0 && p.oldest_pending_sec <= 600;
  let reason: string | null = null;
  if (state !== "active") { exportOk = false; reason = state; }
  else if (r.rejected_booking > 0) { exportOk = false; reason = "격리 예약"; }
  else if (p.oldest_pending_sec > 600) { exportOk = false; reason = "밀림"; }
  return {
    last_push_ok: SyncState.lastPushOk(db),
    pending: p.pending_count, oldest_pending_sec: p.oldest_pending_sec,
    rejected: r.rejected_count, rejected_booking: r.rejected_booking,
    site_state: state, export_ok: exportOk, export_reason: reason,
  };
}

export { siteRow };
