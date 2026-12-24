// signup — 주인 가입(공개 가입은 꺼져 있다). 설계 3.2·3.4·3.5
// 흐름: 시범 가입 코드(10자리·기한·1회) + 주소별 분당 5회 → 유출 비밀번호 검사 →
//       인증 사용자 생성(메일 확인 안 함) → 조직·주인·숙소·동의 기록·첫 짝짓기 코드를 한 거래로.
// 돌려주는 것: org_id, site_id, 짝짓기 코드(평문 1회). 비밀 열쇠·토큰은 돌려주지 않는다.
// 앱 인증기(2단계) 등록은 화면이 가입 직후 사용자 토큰으로 직접 한다(슈퍼베이스 기본 기능).
import {
  admin, cors, json, readJson, normalizeCode, sha256hex, randomCode,
  isLeakedPassword, validPassword, EMAIL_RE, clientIp,
} from "../_shared/common.ts";

const PAIRING_TTL_MIN = 10;   // 짝짓기 코드 10분(설계 3.5)
const PILOT_LIMIT = 5;         // 주소별 분당 5회(설계 3.4)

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

  const code = normalizeCode(String(body.pilot_code ?? ""));
  const email = String(body.email ?? "").trim().toLowerCase();
  const password = body.password;
  const orgName = String(body.org_name ?? "").trim();
  const siteName = String(body.site_name ?? "").trim();
  const timezone = String(body.timezone ?? "Asia/Seoul").trim();
  const consents = Array.isArray(body.consents) ? body.consents : [];

  // 입력 검사(설계 3.2: 비밀번호 10자 이상)
  if (!code || code.length < 8) return json(400, { ok: false, why: "bad_code" }, headers);
  if (!EMAIL_RE.test(email)) return json(400, { ok: false, why: "bad_email" }, headers);
  if (!validPassword(password)) return json(400, { ok: false, why: "weak_password" }, headers);
  if (!orgName || !siteName) return json(400, { ok: false, why: "missing_name" }, headers);
  // 동의: 약관·개인정보·사업자 등록·나이 확인 수단·설치 동의가 모두 있어야 한다(설계 4.2 자기 확인 3칸 + 약관)
  const kinds = new Set(consents.map((c) => (c as { kind?: string })?.kind));
  for (const need of ["terms", "privacy", "biz_registered", "age_check_means", "install_agent"]) {
    if (!kinds.has(need)) return json(400, { ok: false, why: "consent_required", need }, headers);
  }

  const sb = admin();

  // ① 주소별 분당 호출 수 제한(예외 아닌 반환값). 코드가 맞기 "전에" 세어 무차별 대입을 막는다.
  const ip = clientIp(req);
  const { data: allowed, error: thrErr } = await sb.rpc("edge_throttle_hit", {
    p_bucket: `signup:${ip}`, p_limit: PILOT_LIMIT, p_window_sec: 60,
  });
  if (thrErr) { console.error("signup throttle", thrErr.code); return json(500, { ok: false, why: "internal" }, headers); }
  if (allowed === false) return json(429, { ok: false, why: "rate_limited" }, headers);

  // ② 시범 코드 소진(미사용·기한 내를 한 문장으로). PostgREST update 는 필터가 붙은 한 번의 UPDATE.
  const codeHash = await sha256hex(code);
  const { data: claimed, error: claimErr } = await sb
    .from("pilot_code")
    .update({ used_at: new Date().toISOString() })
    .eq("code_hash", codeHash).is("used_at", null).gt("expires_at", new Date().toISOString())
    .select("code_hash").maybeSingle();
  if (claimErr) { console.error("signup claim", claimErr.code); return json(500, { ok: false, why: "internal" }, headers); }
  if (!claimed) return json(403, { ok: false, why: "bad_code" }, headers);

  // ③ 유출 비밀번호 검사(k-익명, 비밀번호는 나가지 않는다)
  if (await isLeakedPassword(password as string)) {
    return json(400, { ok: false, why: "leaked_password" }, headers);
  }

  // ④ 인증 사용자 생성(메일 확인 안 함 — 아이디 구실만. 설계 3.2)
  const { data: created, error: userErr } = await sb.auth.admin.createUser({
    email, password: password as string, email_confirm: true,
  });
  if (userErr || !created?.user) {
    console.error("signup createUser", userErr?.status ?? "none");
    // 이미 쓰는 아이디거나 생성 실패. 소진한 코드는 되살리지 않는다(재시도는 새 코드로).
    return json(409, { ok: false, why: "account_exists" }, headers);
  }
  const ownerId = created.user.id;

  // ⑤ 조직·주인·숙소·동의·첫 짝짓기 코드를 한 거래로(app.signup_commit)
  const pairingCode = randomCode(10);
  const pairingHash = await sha256hex(pairingCode);
  const pairingExpires = new Date(Date.now() + PAIRING_TTL_MIN * 60_000).toISOString();
  const { data: commit, error: commitErr } = await sb.rpc("signup_commit", {
    p_owner: ownerId, p_org_name: orgName, p_site_name: siteName, p_timezone: timezone,
    p_pairing_hash: pairingHash, p_pairing_expires: pairingExpires, p_consents: consents,
  });
  if (commitErr || !commit) {
    console.error("signup commit", commitErr?.code ?? "empty");
    // 보상: 방금 만든 인증 사용자를 지운다(반쪽 상태 방지)
    await sb.auth.admin.deleteUser(ownerId).catch(() => {});
    return json(500, { ok: false, why: "internal" }, headers);
  }

  const out = commit as { org_id: string; site_id: string };
  return json(200, {
    ok: true,
    org_id: out.org_id,
    site_id: out.site_id,
    user_id: ownerId,
    pairing_code: pairingCode,          // 평문 1회 — 화면에만 보이고 서버엔 해시만 남는다
    pairing_expires_at: pairingExpires,
    next: "앱 인증기(2단계)를 등록하세요. 설치 담당자에게 짝짓기 코드를 전하세요.",
  }, headers);
});
