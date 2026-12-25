// 로그인·세션(설계 3.2, 3.6).
//  · 온라인: 브라우저가 클라우드에 직접 로그인(아이디·비번·앱 인증기)해 토큰을 받고, 본체에 넘긴다.
//    본체는 공개키(JWKS)로 서명을 검증하고 aal2(앱 인증기 통과)인지 확인한 뒤, 받아 둔 계정 목록에서 역할을 본다.
//  · 오프라인: 최근 30일 안에 이 컴퓨터에서 온라인 로그인한 계정만 로컬 확인값(scrypt)으로. 앱 인증기는 확인 못 함.
import * as crypto from "node:crypto";
import type { DB } from "../db/db";
import { nowIso } from "../db/db";
import { HTTP } from "../config";
import { getSetting, KEYS } from "../sync/state";
import { hashOffline, verifyOffline } from "../domain/crypto";

export interface Session {
  token: string;
  userId: string;
  loginId: string;
  role: "owner" | "staff";
  offline: boolean;   // 오프라인 로그인(앱 인증기 미확인)
  expEpochMs: number;
  csrf: string;
  cloudToken?: string; // 주인의 클라우드 접근 토큰(aal2). 내보내기 주소 등록 같은 주인 전용 REST 쓰기에만.
}

const sessions = new Map<string, Session>();

export function getSession(token: string | undefined): Session | null {
  if (!token) return null;
  const s = sessions.get(token);
  if (!s) return null;
  if (Date.now() > s.expEpochMs) { sessions.delete(token); return null; }
  return s;
}

export function destroySession(token: string): void { sessions.delete(token); }

// 권한 회수 반영: 로컬 계정 목록에 없는 세션은 끊는다(pull_control 이 목록을 줄인 뒤).
export function dropSessionsNotIn(userIds: Set<string>): void {
  for (const [t, s] of sessions) if (!userIds.has(s.userId)) sessions.delete(t);
}

function newSession(db: DB, userId: string, loginId: string, role: "owner" | "staff", offline: boolean): Session {
  const s: Session = {
    token: crypto.randomBytes(32).toString("base64url"),
    userId, loginId, role, offline,
    expEpochMs: Date.now() + HTTP.sessionHours * 3600_000,
    csrf: crypto.randomBytes(16).toString("base64url"),
  };
  sessions.set(s.token, s);
  db.prepare("insert into audit(actor, action, detail, at) values (?,?,?,?)").run(userId, offline ? "login_offline" : "login_online", loginId, nowIso());
  return s;
}

// ── 온라인 로그인 ──
export interface OnlineResult { ok: boolean; why?: string; session?: Session }

export async function loginOnline(db: DB, accessToken: string, password: string): Promise<OnlineResult> {
  const claims = await verifyCloudToken(db, accessToken);
  if (!claims) return { ok: false, why: "bad_token" };
  if (claims["aal"] !== "aal2") return { ok: false, why: "need_authenticator" }; // 앱 인증기 필수(설계 3.2)
  const sub = String(claims["sub"] ?? "");
  const acct = db.prepare("select user_id, login_id, role from local_account where user_id=?").get(sub) as
    { user_id: string; login_id: string; role: "owner" | "staff" } | undefined;
  if (!acct) return { ok: false, why: "not_member" }; // 아직 계정 목록에 없음 → pull_control 뒤 다시
  // 다음 오프라인 로그인을 위해 확인값을 저장(비번은 저장하지 않고 scrypt 해시만).
  db.prepare("update local_account set offline_hash=?, last_online_at=?, fail_count=0, locked_until=null where user_id=?")
    .run(hashOffline(password), nowIso(), sub);
  const session = newSession(db, acct.user_id, acct.login_id, acct.role, false);
  if (acct.role === "owner") session.cloudToken = accessToken; // 내보내기 주소 등록 등 주인 전용 쓰기에만
  return { ok: true, session };
}

// ── 오프라인 로그인 ──
export function loginOffline(db: DB, loginId: string, password: string): OnlineResult {
  const acct = db.prepare("select * from local_account where login_id=?").get(loginId) as
    { user_id: string; login_id: string; role: "owner" | "staff"; offline_hash: string | null; last_online_at: string | null; fail_count: number; locked_until: string | null } | undefined;
  if (!acct || !acct.offline_hash || !acct.last_online_at) return { ok: false, why: "offline_unavailable" };
  if (acct.locked_until && Date.now() < Date.parse(acct.locked_until)) return { ok: false, why: "locked" };
  // 최근 30일 안에 온라인 로그인한 계정만.
  if (Date.now() - Date.parse(acct.last_online_at) > HTTP.offlineLoginDays * 86400_000) return { ok: false, why: "offline_expired" };
  if (!verifyOffline(password, acct.offline_hash)) {
    const fails = acct.fail_count + 1;
    const lock = fails >= HTTP.offlineLoginFailMax ? new Date(Date.now() + HTTP.offlineLockMinutes * 60_000).toISOString() : null;
    db.prepare("update local_account set fail_count=?, locked_until=? where user_id=?").run(fails, lock, acct.user_id);
    return { ok: false, why: "bad_password" };
  }
  db.prepare("update local_account set fail_count=0, locked_until=null where user_id=?").run(acct.user_id);
  return { ok: true, session: newSession(db, acct.user_id, acct.login_id, acct.role, true) };
}

// ── 클라우드 토큰 검증(공개키 JWKS, 비대칭 서명 전제) ──
// 라이브 전 확인: 실제 JWKS 로 ES256/RS256 검증. 공유 비밀(HS256)은 쓰지 않는다(설계 ⑤).
let jwksCache: { keys: crypto.JsonWebKey[]; at: number } | null = null;

async function verifyCloudToken(db: DB, token: string): Promise<Record<string, unknown> | null> {
  const url = getSetting(db, KEYS.supabaseUrl);
  if (!url) return null; // 라이브 전: 온라인 로그인 불가(오프라인만)
  const parts = token.split(".");
  if (parts.length !== 3) return null;
  const header = JSON.parse(Buffer.from(parts[0]!, "base64url").toString("utf8")) as { alg: string; kid?: string };
  if (header.alg === "HS256") return null; // 공유 비밀 금지
  const key = await getJwk(url, header.kid);
  if (!key) return null;
  const pub = crypto.createPublicKey({ key, format: "jwk" });
  const signingInput = `${parts[0]}.${parts[1]}`;
  const sig = Buffer.from(parts[2]!, "base64url");
  const algo = header.alg === "RS256" ? "RSA-SHA256" : "SHA256";
  const ok = header.alg === "ES256"
    ? crypto.verify("SHA256", Buffer.from(signingInput), { key: pub, dsaEncoding: "ieee-p1363" }, sig)
    : crypto.verify(algo, Buffer.from(signingInput), pub, sig);
  if (!ok) return null;
  const claims = JSON.parse(Buffer.from(parts[1]!, "base64url").toString("utf8")) as Record<string, unknown>;
  if (typeof claims["exp"] === "number" && Date.now() / 1000 > claims["exp"]) return null;
  return claims;
}

async function getJwk(url: string, kid?: string): Promise<crypto.JsonWebKey | null> {
  if (!jwksCache || Date.now() - jwksCache.at > 3600_000) {
    const res = await fetch(`${url.replace(/\/+$/, "")}/auth/v1/.well-known/jwks.json`, { signal: AbortSignal.timeout(10_000) });
    if (!res.ok) return null;
    const j = (await res.json()) as { keys: crypto.JsonWebKey[] };
    jwksCache = { keys: j.keys, at: Date.now() };
  }
  if (!kid) return jwksCache.keys[0] ?? null;
  return jwksCache.keys.find((k) => (k as { kid?: string }).kid === kid) ?? null;
}
