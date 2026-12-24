// invite-accept — 직원 가입(주인이 만든 초대 코드로만). 설계 3.2·3.4
// 흐름: 초대 코드(10자리·48시간·1회) + 주소별 분당 5회 → 유출 비밀번호 검사 →
//       인증 사용자 생성(메일 확인 안 함) → 초대 소진 + 직원 소속 행을 한 거래로.
// 기한·강도·1회는 "서버가" 강제한다(화면 값을 믿지 않는다). 앱 인증기 등록은 화면이 직후 직접 한다.
import {
  admin, cors, json, readJson, normalizeCode, sha256hex,
  isLeakedPassword, validPassword, EMAIL_RE, clientIp,
} from "../_shared/common.ts";

const INVITE_LIMIT = 5; // 주소별 분당 5회

Deno.serve(async (req: Request) => {
  const headers = cors(req);
  if (req.method === "OPTIONS") return new Response(null, { status: 204, headers });
  if (req.method !== "POST") return json(405, { ok: false, why: "method" }, headers);

  let body: Record<string, unknown>;
  try {
    body = await readJson(req);
  } catch {
    return json(413, { ok: false, why: "too_large" }, headers);
  }

  const code = normalizeCode(String(body.invite_code ?? ""));
  const email = String(body.email ?? "").trim().toLowerCase();
  const password = body.password;

  if (!code || code.length < 8) return json(400, { ok: false, why: "bad_code" }, headers);
  if (!EMAIL_RE.test(email)) return json(400, { ok: false, why: "bad_email" }, headers);
  if (!validPassword(password)) return json(400, { ok: false, why: "weak_password" }, headers);

  const sb = admin();

  // ① 주소별 분당 호출 수 제한(코드 대조 전에 센다)
  const ip = clientIp(req);
  const { data: allowed, error: thrErr } = await sb.rpc("edge_throttle_hit", {
    p_bucket: `invite:${ip}`, p_limit: INVITE_LIMIT, p_window_sec: 60,
  });
  if (thrErr) { console.error("invite throttle", thrErr.code); return json(500, { ok: false, why: "internal" }, headers); }
  if (allowed === false) return json(429, { ok: false, why: "rate_limited" }, headers);

  // ② 유출 비밀번호 검사(계정 만들기 전에)
  if (await isLeakedPassword(password as string)) {
    return json(400, { ok: false, why: "leaked_password" }, headers);
  }

  // ③ 인증 사용자 생성
  const { data: created, error: userErr } = await sb.auth.admin.createUser({
    email, password: password as string, email_confirm: true,
  });
  if (userErr || !created?.user) {
    console.error("invite createUser", userErr?.status ?? "none");
    return json(409, { ok: false, why: "account_exists" }, headers);
  }
  const userId = created.user.id;

  // ④ 초대 소진 + 직원 소속 행을 한 거래로(기한·1회는 함수가 강제)
  const codeHash = await sha256hex(code);
  const { data: commit, error: commitErr } = await sb.rpc("invite_commit", {
    p_user: userId, p_code_hash: codeHash,
  });
  if (commitErr) {
    console.error("invite commit", commitErr.code);
    await sb.auth.admin.deleteUser(userId).catch(() => {});
    return json(500, { ok: false, why: "internal" }, headers);
  }
  const res = commit as { ok: boolean; why?: string; org_id?: string };
  if (!res?.ok) {
    // 코드가 이미 쓰였거나 기한이 지났다 → 만든 계정을 지운다(반쪽 방지)
    await sb.auth.admin.deleteUser(userId).catch(() => {});
    return json(403, { ok: false, why: res?.why ?? "bad_code" }, headers);
  }

  return json(200, {
    ok: true,
    org_id: res.org_id,
    user_id: userId,
    next: "앱 인증기(2단계)를 등록해야 로그인할 수 있습니다.",
  }, headers);
});
