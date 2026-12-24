// 공용 도우미 — 공개용 1판 엣지 함수가 함께 쓴다. (설계 3.2, 3.4, 3.5, 4.3)
// 비밀 열쇠(서비스 역할)는 환경 변수에서만 읽는다. 로그에 토큰·코드·비밀번호·주소를 남기지 않는다.
import { createClient, type SupabaseClient } from "npm:@supabase/supabase-js@2.121.0";

// ───────────────────────── 환경 값 ─────────────────────────
// 비대칭 서명키 전제(설계 ⑤): 공유 비밀(HS256) 은 쓰지 않는다. 아래 키는 "서비스 역할 비밀 열쇠"와
// "공개 발행키(publishable/anon)" 두 가지뿐이다. JWT 검증은 슈퍼베이스 관문이 공개키(JWKS)로 한다.
export function serviceKey(): string {
  const legacy = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY");
  if (legacy) return legacy;
  const keys = JSON.parse(Deno.env.get("SUPABASE_SECRET_KEYS") ?? "{}") as Record<string, string>;
  const key = keys.default ?? Object.values(keys)[0];
  if (!key) throw new Error("service_key_missing");
  return key;
}

// 공개 발행키(anon/publishable). 기기 세션 발급·주인 토큰 확인에 쓰는 "공개" 클라이언트용.
export function publishableKey(): string {
  const k = Deno.env.get("SUPABASE_ANON_KEY") ?? Deno.env.get("SUPABASE_PUBLISHABLE_KEY");
  if (!k) throw new Error("publishable_key_missing");
  return k;
}

export function supabaseUrl(): string {
  const u = Deno.env.get("SUPABASE_URL");
  if (!u) throw new Error("url_missing");
  return u;
}

// 비밀 열쇠 클라이언트(정책 우회). 표·함수 쓰기는 모두 이쪽으로만.
let adminCached: SupabaseClient | undefined;
export function admin(): SupabaseClient {
  return adminCached ??= createClient(supabaseUrl(), serviceKey(), {
    auth: { persistSession: false, autoRefreshToken: false, detectSessionInUrl: false },
  });
}

// 공개 발행키 클라이언트. signInWithPassword(기기 세션 발급)·getUser(주인 토큰 확인)에만.
export function publicClient(): SupabaseClient {
  return createClient(supabaseUrl(), publishableKey(), {
    auth: { persistSession: false, autoRefreshToken: false, detectSessionInUrl: false },
  });
}

// ───────────────────────── 응답 ─────────────────────────
export function json(status: number, body: unknown, extra: Record<string, string> = {}): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store", ...extra },
  });
}

// 우리 화면(가입·계정)에서만 부른다. 허용 출처는 환경 변수로. 기본은 아무 곳도 허용하지 않음.
function allowedOrigins(): Set<string> {
  return new Set((Deno.env.get("ALLOWED_ORIGINS") ?? "").split(",").map((s) => s.trim()).filter(Boolean));
}
export function cors(req: Request): Record<string, string> {
  const origin = req.headers.get("origin") ?? "";
  if (!allowedOrigins().has(origin)) return { "Vary": "Origin" };
  return {
    "Vary": "Origin",
    "Access-Control-Allow-Origin": origin,
    "Access-Control-Allow-Methods": "POST, OPTIONS",
    "Access-Control-Allow-Headers": "content-type, apikey, authorization, x-client-info",
    "Access-Control-Max-Age": "600",
  };
}

// ───────────────────────── 해시·무작위 ─────────────────────────
// 코드·토큰은 "해시로만" 저장·대조한다(설계 ⑤, 금지 ⓒ). 코드는 대문자·영숫자만 남겨 정규화.
export function normalizeCode(s: string): string {
  return (s ?? "").toUpperCase().replace(/[^A-Z0-9]/g, "");
}
export async function sha256hex(s: string): Promise<string> {
  const buf = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s));
  return [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");
}
async function sha1hex(s: string): Promise<string> {
  const buf = await crypto.subtle.digest("SHA-1", new TextEncoder().encode(s));
  return [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");
}
// 영숫자 10자리(헷갈리는 글자 뺌). 짝짓기·초대 코드용.
const CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";
export function randomCode(len = 10): string {
  const bytes = crypto.getRandomValues(new Uint8Array(len));
  return [...bytes].map((b) => CODE_ALPHABET[b % CODE_ALPHABET.length]).join("");
}
// 256비트 16진 토큰(내보내기 주소용).
export function randomToken(): string {
  const bytes = crypto.getRandomValues(new Uint8Array(32));
  return [...bytes].map((b) => b.toString(16).padStart(2, "0")).join("");
}

// ───────────────────────── 유출 비밀번호 검사(설계 3.2) ─────────────────────────
// 공개 대조 서비스를 "k-익명" 방식으로 직접 부른다: 비밀번호 SHA-1 의 "앞 5자"만 보낸다.
// 비밀번호 전체·전체 해시는 절대 나가지 않는다. 바깥 서비스 장애 때는 가입을 막지 않는다(fail-open).
// 슈퍼베이스 내장 「유출 비밀번호 보호」는 무료 요금제에 없다(README). 그래서 함수가 직접 한다.
export async function isLeakedPassword(password: string): Promise<boolean> {
  try {
    const hash = (await sha1hex(password)).toUpperCase();
    const prefix = hash.slice(0, 5);
    const suffix = hash.slice(5);
    const ctl = AbortSignal.timeout(2500);
    const res = await fetch(`https://api.pwnedpasswords.com/range/${prefix}`, {
      headers: { "Add-Padding": "true" },
      signal: ctl,
    });
    if (!res.ok) return false; // 장애 → 막지 않음
    const text = await res.text();
    for (const line of text.split("\n")) {
      const [suf, count] = line.trim().split(":");
      if (suf === suffix && Number(count) > 0) return true;
    }
    return false;
  } catch {
    return false; // 시간 초과·연결 실패 → 막지 않음
  }
}

// ───────────────────────── 입력 검사 ─────────────────────────
export const EMAIL_RE = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;
export function validPassword(p: unknown): p is string {
  return typeof p === "string" && p.length >= 10 && p.length <= 200;
}
export function clientIp(req: Request): string {
  // 슈퍼베이스 관문이 넣는 머리말. 없으면 'unknown'(그래도 세긴 센다).
  const xff = req.headers.get("x-forwarded-for") ?? "";
  return xff.split(",")[0].trim() || "unknown";
}

// 본문을 안전하게 읽는다(크기 상한).
export async function readJson(req: Request, maxBytes = 16_384): Promise<Record<string, unknown>> {
  const buf = await req.arrayBuffer();
  if (buf.byteLength > maxBytes) throw new Error("too_large");
  if (buf.byteLength === 0) return {};
  return JSON.parse(new TextDecoder().decode(buf)) as Record<string, unknown>;
}

// JWT 본문(가운데 조각)만 풀어 본다. 서명 검증은 슈퍼베이스 관문이 공개키로 끝냈다(검증은 getUser 로 한 번 더).
export function decodeJwtPayload(jwt: string): Record<string, unknown> | null {
  try {
    const part = jwt.split(".")[1];
    const b64 = part.replace(/-/g, "+").replace(/_/g, "/").padEnd(Math.ceil(part.length / 4) * 4, "=");
    return JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(b64), (c) => c.charCodeAt(0))));
  } catch {
    return null;
  }
}
