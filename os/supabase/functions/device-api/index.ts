// 현장 통제기 전용 창구: 명령 가져가기(poll)와 결과 보고(report). (계약서 5.2)
// 로그에는 오류 코드만 남긴다. 장치 토큰과 detail 은 남기지 않는다.
import { createClient, type SupabaseClient } from "npm:@supabase/supabase-js@2.121.0";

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

const MAX_BODY = 16_384;
const TOKEN_RE = /^[\x21-\x7e]{32,200}$/;
const UUID_RE = /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;
const REPORT_STATUS = new Set(["sent", "confirmed", "failed"]);

// RPC 의 message → [HTTP 상태, 응답 error]
const RPC_ERRORS: Record<string, [number, string]> = {
  invalid_token: [401, "invalid_token"],
  invalid_target: [400, "bad_request"],
  command_not_found: [404, "command_not_found"],
  invalid_transition: [409, "invalid_transition"],
  terminal_state: [409, "terminal_state"],
};

const isObject = (v: unknown): v is Record<string, unknown> =>
  typeof v === "object" && v !== null && !Array.isArray(v);

function reply(status: number, body: Record<string, unknown>): Response {
  return Response.json(body, { status, headers: { "Cache-Control": "no-store" } });
}
const fail = (status: number, error: string) => reply(status, { ok: false, error });

function rpcFail(error: { message?: string; code?: string }): Response {
  const known = RPC_ERRORS[error.message ?? ""];
  if (known) return fail(...known);
  console.error("device-api rpc", error.code ?? "unknown");
  return fail(500, "internal");
}

async function handle(req: Request): Promise<Response> {
  if (req.method !== "POST") return fail(405, "method_not_allowed");
  const token = req.headers.get("x-device-token") ?? "";
  if (!TOKEN_RE.test(token)) return fail(401, "invalid_token");

  const text = await req.text();
  if (text.length > MAX_BODY) return fail(400, "bad_request");
  let body: unknown;
  try {
    body = JSON.parse(text);
  } catch {
    return fail(400, "bad_request");
  }
  if (!isObject(body)) return fail(400, "bad_request");

  if (body.op === "poll") {
    const limit = body.limit ?? 1;
    if (!Number.isInteger(limit) || (limit as number) < 1 || (limit as number) > 10) {
      return fail(400, "bad_request");
    }
    const { data, error } = await core().rpc("device_poll", { p_token: token, p_limit: limit });
    return error ? rpcFail(error) : reply(200, { ok: true, ...data });
  }

  if (body.op === "report") {
    const { command_id: id, status } = body;
    const detail = body.detail ?? {};
    if (
      typeof id !== "string" || !UUID_RE.test(id) ||
      typeof status !== "string" || !REPORT_STATUS.has(status) || !isObject(detail)
    ) return fail(400, "bad_request");
    const { data, error } = await core().rpc("device_report", {
      p_token: token,
      p_command_id: id,
      p_status: status,
      p_detail: detail,
    });
    return error ? rpcFail(error) : reply(200, { ok: true, command: data });
  }

  return fail(400, "bad_request");
}

Deno.serve(async (req: Request) => {
  try {
    return await handle(req);
  } catch {
    console.error("device-api unexpected");
    return fail(500, "internal");
  }
});
