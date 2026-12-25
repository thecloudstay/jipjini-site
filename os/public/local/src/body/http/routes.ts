// 로컬 API. 화면이 부른다. 쓰기(POST)는 위조 방지 토큰(CSRF) 필수, 로그인 전 두 길만 예외.
// 역할 게이트: 설정·연동·내보내기·해지·직원관리는 주인만. 예약 입력은 숙소 설정(staff_can_book)에 따른다.
import type { IncomingMessage, ServerResponse } from "node:http";
import { getDb, nowIso, tx } from "../db/db";
import type { Session } from "./auth";
import { loginOnline, loginOffline, destroySession, getSession } from "./auth";
import type { SyncWorker } from "../sync/worker";
import * as read from "./read";
import * as booking from "../domain/booking";
import * as cleaning from "../domain/cleaning";
import * as ical from "../ical/import";
import { encField } from "../domain/crypto";
import * as setup from "../domain/setup";
import { exportLedgerCsv, exportAllBundle, listBackups } from "../jobs/backup";
import * as crypto from "node:crypto";

export interface ApiCtx {
  url: URL;
  session: Session | null;
  body: unknown;
  cookies: Record<string, string>;
  worker: SyncWorker;
  setSession: (res: ServerResponse, s: Session | null) => void;
}

function json(res: ServerResponse, code: number, obj: unknown): void {
  res.writeHead(code, { "Content-Type": "application/json; charset=utf-8" });
  res.end(JSON.stringify(obj));
}

// 쓰기 요청의 위조 방지 토큰 확인(헤더 x-csrf 가 세션 csrf 와 같아야).
function csrfOk(req: IncomingMessage, s: Session | null): boolean {
  if (!s) return false;
  return (req.headers["x-csrf"] ?? "") === s.csrf;
}

export async function handleApi(req: IncomingMessage, res: ServerResponse, ctx: ApiCtx): Promise<void> {
  const db = getDb();
  const path = ctx.url.pathname;
  const method = req.method ?? "GET";
  const b = (ctx.body ?? {}) as Record<string, unknown>;

  // ── 로그인(세션 전) ──
  if (path === "/api/login" && method === "POST") {
    const r = await loginOnline(db, String(b["access_token"] ?? ""), String(b["password"] ?? ""));
    if (!r.ok || !r.session) return json(res, 401, { ok: false, why: r.why });
    ctx.setSession(res, r.session);
    return json(res, 200, { ok: true, role: r.session.role, csrf: r.session.csrf, offline: false });
  }
  if (path === "/api/login-offline" && method === "POST") {
    const r = loginOffline(db, String(b["login_id"] ?? ""), String(b["password"] ?? ""));
    if (!r.ok || !r.session) return json(res, 401, { ok: false, why: r.why });
    ctx.setSession(res, r.session);
    return json(res, 200, { ok: true, role: r.session.role, csrf: r.session.csrf, offline: true });
  }

  // ── 설치 때 로컬에서 부르는 두 길(세션 전, 127.0.0.1 전용) ──
  // 짝짓기: 클라우드 설정값과 짝짓기 코드를 받아 저장. 라이브면 pair-device 엣지 함수로 기기 토큰을 받는다.
  if (path === "/api/pair" && method === "POST") {
    const url = b["supabaseUrl"] ? String(b["supabaseUrl"]) : null;
    const key = b["publishableKey"] ? String(b["publishableKey"]) : null;
    tx((d) => {
      if (url) d.prepare("insert into setting(key,value,updated_at) values ('cloud.url',?,?) on conflict(key) do update set value=excluded.value, updated_at=excluded.updated_at").run(url, nowIso());
      if (key) d.prepare("insert into setting(key,value,updated_at) values ('cloud.publishable_key',?,?) on conflict(key) do update set value=excluded.value, updated_at=excluded.updated_at").run(key, nowIso());
      if (b["orgId"]) d.prepare("insert into setting(key,value,updated_at) values ('setup.org_id',?,?) on conflict(key) do update set value=excluded.value, updated_at=excluded.updated_at").run(String(b["orgId"]), nowIso());
      if (b["siteId"]) d.prepare("insert into setting(key,value,updated_at) values ('setup.site_id',?,?) on conflict(key) do update set value=excluded.value, updated_at=excluded.updated_at").run(String(b["siteId"]), nowIso());
    });
    // 라이브 전 확인: 짝짓기 코드로 pair-device 엣지 함수를 불러 기기 갱신 토큰(DPAPI 로 감싸 저장)을 받는 단계.
    return json(res, 200, { ok: true, needs_cloud: !(url && key && b["code"]) });
  }
  if (path === "/api/backup-ext" && method === "POST") {
    tx((d) => d.prepare("insert into setting(key,value,updated_at) values ('backup.ext_path',?,?) on conflict(key) do update set value=excluded.value, updated_at=excluded.updated_at").run(String(b["path"] ?? ""), nowIso()));
    return json(res, 200, { ok: true });
  }

  // ── 여기서부터 세션 필요 ──
  const s = ctx.session;
  if (!s) return json(res, 401, { ok: false, why: "no_session" });

  if (path === "/api/logout" && method === "POST") {
    destroySession(s.token); ctx.setSession(res, null); return json(res, 200, { ok: true });
  }
  if (path === "/api/me" && method === "GET") {
    return json(res, 200, { ok: true, role: s.role, offline: s.offline, csrf: s.csrf, status: read.statusSummary(db) });
  }

  // 조회(읽기) — 세션이면 역할 무관(직원도 봄). 손님 표시는 read 가 역할로 좁힌다.
  if (method === "GET") {
    if (path === "/api/today") return json(res, 200, { ok: true, ...read.todayNumbers(db) });
    if (path === "/api/calendar") return json(res, 200, { ok: true, ...read.calendar(db, Number(ctx.url.searchParams.get("days") ?? 14)) });
    if (path === "/api/ledger") {
      return json(res, 200, {
        ok: true,
        rows: read.ledger(db, {
          from: ctx.url.searchParams.get("from") ?? undefined,
          to: ctx.url.searchParams.get("to") ?? undefined,
          phone4: ctx.url.searchParams.get("phone4") ?? undefined,
        }, s.role),
      });
    }
    if (path === "/api/cleaning") return json(res, 200, { ok: true, rows: read.cleaningGrid(db) });
    if (path === "/api/units") return json(res, 200, { ok: true, rows: db.prepare("select id,name,capacity,sort_order,active,checkin_time,checkout_time from unit where deleted_at is null order by sort_order,id").all() });
    if (path === "/api/feeds" && s.role === "owner") return json(res, 200, { ok: true, rows: db.prepare("select id,unit_id,state,held_reason,last_nights,last_ok_at,fail_count from ical_feed where deleted_at is null").all() });
    if (path === "/api/exports" && s.role === "owner") return json(res, 200, { ok: true, rows: db.prepare("select id,unit_id,created_at,revoked_at from ical_export_local where revoked_at is null").all() });
    if (path === "/api/rejected" && s.role === "owner") return json(res, 200, { ok: true, rows: db.prepare("select seq,table_name,row_id,reason,rejected_at from outbox_rejected where resolved_at is null").all() });
    if (path === "/api/backups" && s.role === "owner") return json(res, 200, { ok: true, rows: listBackups() });
    if (path === "/api/settings" && s.role === "owner") return json(res, 200, { ok: true, site: read.siteRow(db) });
    return json(res, 404, { ok: false, why: "not_found" });
  }

  // ── 쓰기(POST) — CSRF 필수 ──
  if (!csrfOk(req, s)) return json(res, 403, { ok: false, why: "csrf" });

  // 예약
  if (path === "/api/reservation/save") {
    return json(res, 200, booking.saveReservation(b as unknown as booking.SaveInput, s.userId, s.role));
  }
  if (path === "/api/reservation/assign") {
    return json(res, 200, booking.assignRoom(String(b["id"]), String(b["unitId"]), s.userId, s.role));
  }
  if (path === "/api/reservation/checkin") return json(res, 200, booking.checkIn(String(b["id"]), s.userId));
  if (path === "/api/reservation/checkout") return json(res, 200, booking.checkOut(String(b["id"]), s.userId));
  if (path === "/api/reservation/cancel") return json(res, 200, booking.cancelReservation(String(b["id"]), s.userId));

  // 손님(민감 — 암호화 저장). 직원도 입력 가능하되 뒤 4자리는 전화에서 뽑는다.
  if (path === "/api/guest/save") {
    const id = String(b["id"] ?? crypto.randomUUID());
    const phone = (b["phone"] ? String(b["phone"]) : "").replace(/\D/g, "");
    tx((d) => d.prepare(
      `insert into guest(id,name_enc,phone_enc,phone_last4,memo_enc,created_at,updated_at)
       values (?,?,?,?,?,?,?)
       on conflict(id) do update set name_enc=excluded.name_enc, phone_enc=excluded.phone_enc,
         phone_last4=excluded.phone_last4, memo_enc=excluded.memo_enc, updated_at=excluded.updated_at`,
    ).run(id, encField(b["name"] as string), encField(phone), phone.slice(-4), encField((b["memo"] as string) ?? null), nowIso(), nowIso()));
    return json(res, 200, { ok: true, id });
  }

  // 청소
  if (path === "/api/cleaning/advance") return json(res, 200, { ok: true, state: cleaning.advance(String(b["unitId"]), s.userId) });
  if (path === "/api/cleaning/set") { cleaning.setState(String(b["unitId"]), String(b["state"]) as cleaning.CleanState, s.userId); return json(res, 200, { ok: true }); }

  // ── 아래부터 주인만 ──
  if (s.role !== "owner") return json(res, 403, { ok: false, why: "owner_only" });

  if (path === "/api/setup/wizard") return json(res, 200, setup.runWizard(b, s.userId));
  if (path === "/api/settings/site") return json(res, 200, setup.updateSiteSettings(b, s.userId));
  if (path === "/api/unit/save") return json(res, 200, setup.saveUnit(b, s.userId));
  if (path === "/api/unit/delete") return json(res, 200, setup.deleteUnit(String(b["id"]), s.userId));
  if (path === "/api/rate/save") return json(res, 200, setup.saveRate(b, s.userId));

  // 연동(에어비앤비)
  if (path === "/api/feed/add") return json(res, 200, ical.addFeed(db, String(b["unitId"]), String(b["url"])));
  if (path === "/api/feed/import") { const o = await ical.importOnce(db, String(b["id"])); return json(res, 200, { ok: true, ...o }); }
  if (path === "/api/feed/resolve") {
    const how = String(b["how"]) as "apply" | "keep" | "refetch";
    ical.resolveHold(db, String(b["id"]), how, s.userId);
    if (how === "refetch") { const o = await ical.importOnce(db, String(b["id"])); return json(res, 200, { ok: true, ...o }); }
    return json(res, 200, { ok: true });
  }
  if (path === "/api/feed/remove") {
    // 조용히 지우지 않는다 — keep(수동 차단 유지)이 기본(설계 5.5). 화면이 선택을 넘긴다.
    tx((d) => d.prepare("update ical_feed set state='removed', deleted_at=?, updated_at=? where id=?").run(nowIso(), nowIso(), String(b["id"])));
    return json(res, 200, { ok: true });
  }
  if (path === "/api/export/create") return json(res, 200, setup.createExportToken(String(b["unitId"]), s));
  if (path === "/api/export/revoke") { tx((d) => d.prepare("update ical_export_local set revoked_at=? where id=?").run(nowIso(), String(b["id"]))); return json(res, 200, { ok: true }); }

  // 직원·기기
  if (path === "/api/invite/create") return json(res, 200, setup.createInvite(s.userId));
  if (path === "/api/staff/remove") return json(res, 200, setup.removeStaff(String(b["userId"]), s.userId, ctx.worker));
  if (path === "/api/device/suspend") return json(res, 200, await setup.suspendDevice(ctx.worker, s.userId));

  // 내보내기·백업·해지
  if (path === "/api/export/ledger") return json(res, 200, exportLedgerCsv(String(b["from"] ?? ""), String(b["to"] ?? ""), s.userId));
  if (path === "/api/export/bundle") return json(res, 200, exportAllBundle(s.userId));
  if (path === "/api/resync/full") { await ctx.worker.fullResync(); return json(res, 200, { ok: true }); }
  if (path === "/api/terminate") return json(res, 200, await setup.terminate(String(b["siteName"] ?? ""), ctx.worker, s.userId));

  return json(res, 404, { ok: false, why: "not_found" });
}

export { getSession };
