// pair-device — 숙소 컴퓨터 짝짓기. 설계 3.4·3.5
// 흐름: 짝짓기 코드(10자리·10분·1회) + 주소별 분당 5회 → 기기 "인증 사용자" 생성 →
//       짝짓기 소진·옛 기기 삭제·새 기기 소속·세대 올림·상태 resyncing 을 한 거래로 →
//       기기 세션(갱신 토큰) 발급해 돌려준다.
// ★ 터널 토큰은 없다(v2 에서 터널 삭제). "기기 자격증명(세션)만" 반환한다.
// 기기 계정은 사람 역할이 아니다 → 어떤 표도 못 읽고, sync.* 만 부른다(aal2 대상 아님).
import {
  admin, publicClient, json, readJson, normalizeCode, sha256hex, randomToken, clientIp,
} from "../_shared/common.ts";

const PAIR_LIMIT = 5; // 주소별 분당 5회(설계 3.4)

Deno.serve(async (req: Request) => {
  // 숙소 컴퓨터(서버 간)가 부른다. 브라우저 교차 출처가 아니므로 CORS 머리말을 붙이지 않는다.
  if (req.method !== "POST") return json(405, { ok: false, why: "method" });

  let body: Record<string, unknown>;
  try {
    body = await readJson(req);
  } catch {
    return json(413, { ok: false, why: "too_large" });
  }

  const code = normalizeCode(String(body.pairing_code ?? ""));
  if (!code || code.length < 8) return json(400, { ok: false, why: "bad_code" });

  const sb = admin();

  // ① 주소별 분당 호출 수 제한(코드 대조 전에 센다)
  const ip = clientIp(req);
  const { data: allowed, error: thrErr } = await sb.rpc("edge_throttle_hit", {
    p_bucket: `pair:${ip}`, p_limit: PAIR_LIMIT, p_window_sec: 60,
  });
  if (thrErr) { console.error("pair throttle", thrErr.code); return json(500, { ok: false, why: "internal" }); }
  if (allowed === false) return json(429, { ok: false, why: "rate_limited" });

  // ② 기기 인증 사용자 생성. 아이디는 합성값(사람이 로그인하는 계정이 아니다), 비밀번호는 무작위 1회용.
  const devEmail = `device-${randomToken().slice(0, 24)}@device.invalid`;
  const devPassword = randomToken(); // 64자 16진. 세션 발급에 한 번 쓰고 버린다.
  const { data: created, error: userErr } = await sb.auth.admin.createUser({
    email: devEmail, password: devPassword, email_confirm: true,
  });
  if (userErr || !created?.user) {
    console.error("pair createUser", userErr?.status ?? "none");
    return json(500, { ok: false, why: "internal" });
  }
  const deviceId = created.user.id;

  // ③ 짝짓기 소진·옛 기기 삭제·새 기기 소속·세대 올림을 한 거래로(app.pair_commit)
  const codeHash = await sha256hex(code);
  const { data: commit, error: commitErr } = await sb.rpc("pair_commit", {
    p_device_user: deviceId, p_code_hash: codeHash,
  });
  if (commitErr) {
    console.error("pair commit", commitErr.code);
    await sb.auth.admin.deleteUser(deviceId).catch(() => {});
    return json(500, { ok: false, why: "internal" });
  }
  const res = commit as {
    ok: boolean; why?: string; org_id?: string; site_id?: string; epoch?: number; old_device_user?: string | null;
  };
  if (!res?.ok) {
    await sb.auth.admin.deleteUser(deviceId).catch(() => {});
    return json(403, { ok: false, why: res?.why ?? "bad_code" });
  }

  // ④ 옛 기기 인증 사용자 삭제(소속 행은 함수가 이미 지웠다). 실패해도 치명적이지 않다(세대가 이미 올랐다).
  if (res.old_device_user) {
    await sb.auth.admin.deleteUser(res.old_device_user).catch(() => {});
  }

  // ⑤ 기기 세션(갱신 토큰) 발급 — 공개 발행키 클라이언트로 한 번 로그인해 세션을 얻는다.
  //    숙소 컴퓨터는 이 갱신 토큰을 윈도우 자료 보호 기능으로 싸서 보관한다(설계 3.5).
  const pub = publicClient();
  const { data: session, error: signErr } = await pub.auth.signInWithPassword({
    email: devEmail, password: devPassword,
  });
  if (signErr || !session?.session) {
    console.error("pair signin", signErr?.status ?? "none");
    return json(500, { ok: false, why: "session_failed" });
  }

  return json(200, {
    ok: true,
    site_id: res.site_id,
    org_id: res.org_id,
    epoch: res.epoch,                                   // 기기는 이 세대로 다시 올리기 시작
    device_user_id: deviceId,
    access_token: session.session.access_token,
    refresh_token: session.session.refresh_token,       // ★ 기기 자격증명. 터널 토큰은 없다.
    expires_at: session.session.expires_at,
  });
});
