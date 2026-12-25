// 처음 설정 마법사 + 주인 전용 설정·연동·직원·해지 동작.
// 숙소 쓰기(site/unit)는 로컬이 원본이라 여기서 쓰고 대기열에 올린다.
// 계정·초대·짝짓기·해지·기기끊기는 "클라우드가 먼저 쓴다"(설계 1.2) → 주인의 클라우드 토큰으로 REST/RPC/엣지.
// ★ 라이브 금지: 클라우드 설정·주인 토큰이 없으면 클라우드 호출을 하지 않고 needs_cloud 를 돌려준다.
import * as crypto from "node:crypto";
import { getDb, nowIso, tx } from "../db/db";
import { getSetting, setSetting, KEYS, SyncState } from "../sync/state";
import { enqueue } from "./outbox";
import { makeRecoveryPhrase } from "./crypto";
import type { Session } from "../http/auth";
import type { SyncWorker } from "../sync/worker";

interface Ok { ok: boolean; why?: string; [k: string]: unknown }

// ── 처음 설정 마법사(5단계, 설계 4.1 화면 2) ──
export function runWizard(b: Record<string, unknown>, actor: string): Ok {
  const db = getDb();
  return tx((d): Ok => {
    const existing = d.prepare("select id from site limit 1").get();
    if (existing) return { ok: false, why: "already_set" };
    const siteId = (getSetting(db, "setup.site_id")) ?? crypto.randomUUID();
    const orgId = (getSetting(db, "setup.org_id")) ?? "";
    d.prepare(
      `insert into site(id, org_id, name, timezone, checkin_time, checkout_time, door_type, staff_can_book, guest_keep_days, updated_at)
       values (?,?,?,?,?,?,?,?,?,?)`,
    ).run(siteId, orgId, String(b["name"] ?? "숙소"), String(b["timezone"] ?? "Asia/Seoul"),
      String(b["checkin_time"] ?? "15:00"), String(b["checkout_time"] ?? "11:00"),
      String(b["door_type"] ?? "display"), 0, 60, nowIso());
    // 객실 여러 개 한 번에
    const rooms = Array.isArray(b["rooms"]) ? (b["rooms"] as Array<Record<string, unknown>>) : [];
    let order = 0;
    for (const r of rooms) {
      const id = crypto.randomUUID();
      d.prepare("insert into unit(id, site_id, name, capacity, sort_order, active, epoch, seq, updated_at) values (?,?,?,?,?,1,0,0,?)")
        .run(id, siteId, String(r["name"] ?? `객실${order + 1}`), Number(r["capacity"] ?? 2), order++, nowIso());
      enqueue(d, "unit", id);
    }
    enqueue(d, "site", siteId);
    // 복구 문구(24단어) — 화면에 한 번 보여 주고 종이에 적게 한다(설계 2.2, 6.4).
    const phrase = makeRecoveryPhrase();
    setSetting(db, KEYS.recoverySet, "1");
    SyncState.setSiteState(db, "active");
    d.prepare("insert into audit(actor, action, detail, at) values (?,?,?,?)").run(actor, "setup_wizard", siteId, nowIso());
    return { ok: true, site_id: siteId, recovery_phrase: phrase };
  });
}

// 숙소 설정(입퇴실 시각·보관 기간·직원 예약 허용·도어락). 시각을 바꾸면 앞날 예약 막는 밤 다시 계산은 호출부 작업으로 둔다.
export function updateSiteSettings(b: Record<string, unknown>, actor: string): Ok {
  return tx((d): Ok => {
    const s = d.prepare("select id from site limit 1").get() as { id: string } | undefined;
    if (!s) return { ok: false, why: "site_not_set" };
    const fields: Array<[string, unknown]> = [];
    for (const k of ["name", "checkin_time", "checkout_time", "door_type", "guest_keep_days", "staff_can_book"]) {
      if (b[k] !== undefined) fields.push([k, k === "staff_can_book" ? (b[k] ? 1 : 0) : b[k]]);
    }
    if (fields.length) {
      const set = fields.map(([k]) => `${k}=?`).join(", ");
      d.prepare(`update site set ${set}, updated_at=? where id=?`).run(...fields.map(([, v]) => v), nowIso(), s.id);
    }
    if (b["name"] !== undefined || b["timezone"] !== undefined) enqueue(d, "site", s.id); // 이름만 올라간다
    d.prepare("insert into audit(actor, action, detail, at) values (?,?,?,?)").run(actor, "site_settings", s.id, nowIso());
    return { ok: true };
  });
}

export function saveUnit(b: Record<string, unknown>, _actor: string): Ok {
  return tx((d): Ok => {
    const s = d.prepare("select id from site limit 1").get() as { id: string } | undefined;
    if (!s) return { ok: false, why: "site_not_set" };
    const id = String(b["id"] ?? crypto.randomUUID());
    const ex = d.prepare("select id from unit where id=?").get(id);
    if (ex) {
      d.prepare("update unit set name=?, capacity=?, sort_order=?, active=?, checkin_time=?, checkout_time=?, updated_at=? where id=?")
        .run(String(b["name"]), Number(b["capacity"] ?? 2), Number(b["sort_order"] ?? 0), b["active"] ? 1 : 0,
          (b["checkin_time"] as string) ?? null, (b["checkout_time"] as string) ?? null, nowIso(), id);
    } else {
      d.prepare("insert into unit(id, site_id, name, capacity, sort_order, active, checkin_time, checkout_time, epoch, seq, updated_at) values (?,?,?,?,?,?,?,?,0,0,?)")
        .run(id, s.id, String(b["name"]), Number(b["capacity"] ?? 2), Number(b["sort_order"] ?? 0), b["active"] === false ? 0 : 1,
          (b["checkin_time"] as string) ?? null, (b["checkout_time"] as string) ?? null, nowIso());
    }
    enqueue(d, "unit", id);
    return { ok: true, id };
  });
}

export function deleteUnit(id: string, _actor: string): Ok {
  return tx((d): Ok => {
    d.prepare("update unit set deleted_at=?, active=0, updated_at=? where id=?").run(nowIso(), nowIso(), id);
    enqueue(d, "unit", id);
    return { ok: true };
  });
}

export function saveRate(b: Record<string, unknown>, _actor: string): Ok {
  return tx((d): Ok => {
    d.prepare(
      `insert into rate(unit_id, kind, dow, from_date, to_date, amount, updated_at) values (?,?,?,?,?,?,?)
       on conflict(unit_id, kind, dow, from_date) do update set amount=excluded.amount, to_date=excluded.to_date, updated_at=excluded.updated_at`,
    ).run(String(b["unitId"]), String(b["kind"]), b["dow"] ?? null, (b["from_date"] as string) ?? null, (b["to_date"] as string) ?? null, Number(b["amount"] ?? 0), nowIso());
    return { ok: true };
  });
}

// ── 내보내기 주소(설계 5.6) — 토큰은 로컬이 쥐고, 해시만 클라우드 ical_export 에 주인 토큰으로 등록 ──
export function createExportToken(unitId: string, session: Session): Ok {
  const db = getDb();
  const token = crypto.randomBytes(32).toString("hex"); // 64자리 16진(256비트)
  const hash = crypto.createHash("sha256").update(token).digest("hex");
  const id = crypto.randomUUID();
  tx((d) => d.prepare("insert into ical_export_local(id, unit_id, token, created_at) values (?,?,?,?)").run(id, unitId, token, nowIso()));
  const url = getSetting(db, KEYS.supabaseUrl);
  const result: Ok = { ok: true, id, token };
  if (url && session.cloudToken) {
    // 라이브면 주인 토큰으로 cloud.ical_export 에 해시만 등록. 실패해도 로컬 토큰은 남는다(라이브 전 확인).
    void ownerInsertExport(session.cloudToken, hash, unitId).catch(() => { /* 라이브에서 확인 */ });
  } else {
    result["needs_cloud"] = true;
  }
  return result;
}

// ── 직원 초대(설계 3.2) — 코드 생성, 해시만 cloud.invite 에 주인 토큰으로 ──
export function createInvite(_actor: string): Ok {
  // 코드는 영숫자 10자리, 48시간, 1회(서버가 강제). 등록은 주인 토큰 REST 로 account 화면(11)에서 한다.
  const code = randomCode(10);
  return { ok: true, code, note: "이 코드를 직원에게 직접 전하세요. 등록(해시 저장)은 클라우드 계정 화면에서 주인 토큰으로 처리합니다." };
}

export function removeStaff(userId: string, _actor: string, _worker: SyncWorker): Ok {
  // cloud.org_member 의 직원 행 삭제는 주인 토큰 REST(정책 member_del_staff)로 account 화면이 한다.
  return { ok: true, user_id: userId, note: "직원 삭제는 클라우드가 먼저 처리합니다. 다음 pull_control 로 로컬 목록이 맞춰집니다." };
}

// 기기 끊기(설계 3.5·④) — sync.suspend_device 는 주인 RPC. 주인 토큰이 있어야.
export async function suspendDevice(worker: SyncWorker, actor: string): Promise<Ok> {
  const db = getDb();
  SyncState.setSiteState(db, "suspended");
  tx((d) => d.prepare("insert into audit(actor, action, detail, at) values (?,?,?,?)").run(actor, "device_suspend_local", "", nowIso()));
  // 실제 끊기(기기 계정 삭제·세대 올림)는 클라우드에서 주인 토큰으로. 라이브 전 확인.
  void worker; // 기기 클라이언트로는 못 부른다(주인 RPC)
  return { ok: true, needs_cloud: true };
}

// 해지(설계 4.3) — 엣지 함수 org-terminate. 주인 2단계 토큰 + 숙소 이름 직접 입력 일치.
export async function terminate(siteName: string, _worker: SyncWorker, actor: string): Promise<Ok> {
  const db = getDb();
  const s = db.prepare("select name from site limit 1").get() as { name: string } | undefined;
  if (!s || s.name !== siteName) return { ok: false, why: "name_mismatch" };
  // 1~5단계 중 로컬 쪽(자료·백업·열쇠·서비스 제거)은 uninstall.ps1 과 jobs/backup 이 맡는다.
  // 클라우드 연쇄 삭제는 org-terminate 엣지 함수(주인 aal2 토큰). 라이브 전 확인.
  tx((d) => d.prepare("insert into audit(actor, action, detail, at) values (?,?,?,?)").run(actor, "terminate_begin", siteName, nowIso()));
  return { ok: true, needs_cloud: true, note: "클라우드 조직 삭제는 org-terminate 엣지 함수로. 로컬 파기는 해지 마법사가 이어서 처리합니다." };
}

// ── 주인 토큰 REST 도우미(라이브에서만 실제 호출) ──
async function ownerInsertExport(token: string, tokenHash: string, unitId: string): Promise<void> {
  const db = getDb();
  const url = getSetting(db, KEYS.supabaseUrl);
  const apikey = getSetting(db, KEYS.publishableKey);
  const orgId = getSetting(db, "setup.org_id");
  const siteId = getSetting(db, "setup.site_id");
  if (!url || !apikey) return;
  await fetch(`${url.replace(/\/+$/, "")}/rest/v1/ical_export`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json", apikey,
      Authorization: `Bearer ${token}`, "Content-Profile": "public", Prefer: "return=minimal",
    },
    body: JSON.stringify({ org_id: orgId, site_id: siteId, unit_id: unitId, token_hash: tokenHash }),
    signal: AbortSignal.timeout(15_000),
  });
}

function randomCode(len: number): string {
  const alpha = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"; // 헷갈리는 글자 뺌
  let out = "";
  for (let i = 0; i < len; i++) out += alpha[crypto.randomInt(0, alpha.length)];
  return out;
}
