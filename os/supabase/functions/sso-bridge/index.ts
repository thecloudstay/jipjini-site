// 로그인 다리: 기존 프로젝트 세션을 확인하고 코어 로그인용 token_hash 를 돌려준다. (계약서 5.1)
// 로그에는 단계 이름과 오류 코드만 남긴다. 토큰·메일·사용자 번호는 남기지 않는다.
import { createClient, type SupabaseClient } from "npm:@supabase/supabase-js@2.121.0";

// 공개값(화면 파일에도 있는 값). 환경값이 있으면 그것을 쓴다.
const OLD_URL = Deno.env.get("OLD_SUPABASE_URL") ?? "https://pnqyysuyrovgnmrchrrg.supabase.co";
const OLD_ANON = Deno.env.get("OLD_SUPABASE_ANON_KEY") ??
  "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InBucXl5c3V5cm92Z25tcmNocnJnIiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTIxMjE3NjEsImV4cCI6MjEwNzY5Nzc2MX0.9wr00u4CJo-grW2WRBXSTRDg286MDeFKWsbrOqIkcOk";

function serviceKey(): string {
  const legacy = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY");
  if (legacy) return legacy;
  const keys = JSON.parse(Deno.env.get("SUPABASE_SECRET_KEYS") ?? "{}") as Record<string, string>;
  const key = keys.default ?? Object.values(keys)[0];
  if (!key) throw new Error("service_key_missing");
  return key;
}

let cached: SupabaseClient | undefined;
function core(): SupabaseClient {
  return cached ??= createClient(Deno.env.get("SUPABASE_URL")!, serviceKey(), {
    auth: { persistSession: false, autoRefreshToken: false, detectSessionInUrl: false },
  });
}

const ORIGINS = new Set(["https://jipjini.com", "https://www.jipjini.com"]);
const MAX_BODY = 16_384;
const JWT_RE = /^[\w-]+\.[\w-]+\.[\w-]+$/;
const UUID_RE = /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/;

class Fail extends Error {
  constructor(readonly status: number, readonly code: string) {
    super(code);
  }
}

function internal(stage: string, err?: { code?: string; status?: number } | null): Fail {
  console.error("sso-bridge", stage, err?.code ?? err?.status ?? "unknown");
  return new Fail(500, "internal");
}

function corsHeaders(req: Request): Record<string, string> {
  const origin = req.headers.get("origin") ?? "";
  if (!ORIGINS.has(origin)) return { "Vary": "Origin" };
  return {
    "Vary": "Origin",
    "Access-Control-Allow-Origin": origin,
    "Access-Control-Allow-Methods": "POST, OPTIONS",
    "Access-Control-Allow-Headers": "content-type, apikey, authorization, x-client-info",
    "Access-Control-Max-Age": "600",
  };
}

async function readToken(req: Request): Promise<string> {
  let token: unknown;
  try {
    const text = await req.text();
    if (text.length > MAX_BODY) throw new Error("too_large");
    token = JSON.parse(text)?.old_access_token;
  } catch {
    throw new Fail(400, "bad_request");
  }
  if (typeof token !== "string" || !token) throw new Fail(400, "bad_request");
  if (!JWT_RE.test(token)) throw new Fail(401, "old_session_invalid");
  return token;
}

async function oldUser(token: string): Promise<{ uid: string; email: string }> {
  let res: Response;
  let body: { id?: unknown; email?: unknown } | null = null;
  try {
    res = await fetch(`${OLD_URL}/auth/v1/user`, {
      headers: { apikey: OLD_ANON, Authorization: `Bearer ${token}` },
      signal: AbortSignal.timeout(8000),
    });
    if (res.ok) body = await res.json();
    else await res.body?.cancel();
  } catch {
    throw new Fail(502, "old_unreachable");
  }
  if (res.status >= 500 || res.status === 429) throw new Fail(502, "old_unreachable");
  const uid = typeof body?.id === "string" ? body.id.toLowerCase() : "";
  if (!res.ok || !UUID_RE.test(uid)) throw new Fail(401, "old_session_invalid");
  const mail = typeof body?.email === "string" ? body.email.trim().toLowerCase() : "";
  return { uid, email: mail || `old-${uid}@sso.invalid` };
}

/** 허용목록 확인. 허용되지 않으면 여기서 403 으로 끝난다. 같은 메일의 코어 사용자 id 를 돌려준다. */
async function requireAllowed(db: SupabaseClient, uid: string, email: string): Promise<string | null> {
  const { data, error } = await db.rpc("sso_allowed", { p_old_uid: uid, p_email: email });
  if (error) throw internal("sso_allowed", error);
  if (data?.allowed !== true) throw new Fail(403, "not_allowed");
  return data.user_id ?? null;
}

/** 메일만 같은 남의 계정에 붙지 않도록, 이 다리가 같은 기존 사용자로 만든 계정인지 확인한다. */
async function requireSameOwner(db: SupabaseClient, userId: string, uid: string): Promise<void> {
  const { data, error } = await db.auth.admin.getUserById(userId);
  if (error || !data.user) throw internal("get_user", error);
  if (data.user.app_metadata?.old_uid !== uid) throw new Fail(409, "account_conflict");
}

async function bridge(req: Request) {
  const token = await readToken(req);
  const { uid, email } = await oldUser(token);
  const db = core();

  let userId = await requireAllowed(db, uid, email);
  if (!userId) {
    const { data, error } = await db.auth.admin.createUser({
      email,
      email_confirm: true,
      app_metadata: { old_uid: uid },
    });
    if (data?.user) {
      userId = data.user.id;
    } else {
      // 동시에 들어온 첫 로그인이 먼저 만들었을 수 있다.
      userId = await requireAllowed(db, uid, email);
      if (!userId) throw internal("create_user", error);
    }
  }
  await requireSameOwner(db, userId, uid);

  const attached = await db.rpc("sso_attach", { p_user_id: userId, p_old_uid: uid });
  if (attached.error) throw internal("sso_attach", attached.error);

  const link = await db.auth.admin.generateLink({ type: "magiclink", email });
  const hash = link.data?.properties?.hashed_token;
  // 확인한 계정과 링크의 계정이 같아야만 내보낸다.
  if (link.error || !hash || link.data.user?.id !== userId) throw internal("generate_link", link.error);

  return { ok: true, email, token_hash: hash, verify_type: "email" };
}

Deno.serve(async (req: Request) => {
  const headers = { ...corsHeaders(req), "Cache-Control": "no-store" };
  if (req.method === "OPTIONS") return new Response(null, { status: 204, headers });
  try {
    if (req.method !== "POST") throw new Fail(405, "method_not_allowed");
    return Response.json(await bridge(req), { headers });
  } catch (e) {
    const f = e instanceof Fail ? e : internal("unexpected");
    return Response.json({ ok: false, error: f.code }, { status: f.status, headers });
  }
});
