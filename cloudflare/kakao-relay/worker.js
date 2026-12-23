// 카카오 오픈빌더 스킬 → 집지니 카톡봇(앱스 스크립트 웹앱) 중계 — 클라우드플레어 워커판 (2026-10-12)
// 앱스 스크립트는 응답을 302로 넘기는데 카카오 서버가 이를 따라가지 못해 이 중계가 필요하다. 사이트 대화창(assets/chatbot.js)도 같은 주소를 쓴다.
// 2026-12-23 「스킬 서버 연결 오류」(15:00) 뒤 고침:
//   ① 카카오에는 2.8초 안에 온 구글 답만 쓰고, 늦거나 잘못된 답이면 안내 카드를 200 으로 먼저 보낸다(카카오 제한 5초). 사이트 대화창은 10초.
//   ② 구글 요청은 끊지 않고 뒤에서 25초까지 마저 기다린다 → 챗봇이 뒤늦게라도 「카톡문의」에 적는다.
//   ③ 제때 못 답한 문의와 걸린 시간을 슈퍼베이스 kakao_relay_log 에 남긴다 → 콘솔 2분 고리(kakao_relay.gs)가 「카톡문의」·대표 알림으로 잇는다.
//      제때 답한 것은 걸린 시간만(말·사용자 값 없음). 다음에 오류 알림이 오면 볼 곳: 슈퍼베이스 kakao_relay_recent (그 시각에 줄이 없으면 카카오가 이 중계까지 오지 않은 것)
const GAS_URL = "https://script.google.com/macros/s/AKfycbyTMw196qwKBmpz_TA3erW4OcBsmRFWTYioecO5evjq4poPOEXpyqkSKZZ91eTHWUI-/exec";
const LOG_URL = "https://pnqyysuyrovgnmrchrrg.supabase.co/rest/v1/rpc/kakao_relay_put";
const LOG_KEY = "sb_publishable_bABuZLQjcFFFGKIxZQ9o1g_nyvRIJmK";   // 공개용 열쇠(사이트 assets/pro/check.js 와 같음) — 할 수 있는 것은 넣기 함수뿐, 읽기는 막혀 있다
const WAIT_KAKAO = 2800, WAIT_SITE = 10000, WAIT_BACK = 25000;
const SITE = "https://jipjini.com", TEL = "010-9806-0422";
const FALLBACK = {
  version: "2.0",
  template: {
    outputs: [
      { simpleText: { text: "문의 감사합니다. 지금 답이 조금 늦어지고 있습니다.\n남겨 주신 내용은 코디에게 전달됩니다. 바로 확인이 필요하시면 잠시 뒤 다시 보내 주세요." } },
      { basicCard: { title: "집지니 바로가기", description: "무료 견적 신청 · 가격과 진행 방식 · 상담 예약", buttons: [
        { action: "webLink", label: "무료 견적 신청", webLinkUrl: SITE + "/request.html" },
        { action: "webLink", label: "가격·코디비", webLinkUrl: SITE + "/pricing.html" },
        { action: "webLink", label: "상담 예약", webLinkUrl: SITE + "/showroom.html#book" } ] } },
      { textCard: { title: "코디와 직접 대화하기", description: "급하시면 아래로 연락 주세요. 담당 코디가 직접 답변드립니다.\n· 전화·문자: " + TEL + "\n· 이메일: thecloudstay@gmail.com",
        buttons: [{ action: "operator", label: "상담직원과 채팅하기" }, { action: "phone", label: "전화하기", phoneNumber: TEL }] } }
    ],
    quickReplies: ["처음으로", "내 페이지", "코디 연결"].map((l) => ({ label: l, action: "message", messageText: l }))
  }
};
// 2026-10-12 사이트 대화창(jipjini.com)도 같은 두뇌를 쓴다 → 브라우저 호출 허용(CORS)
const ALLOW = /^https:\/\/(www\.)?jipjini\.com$|^https:\/\/thecloudstay\.github\.io$|^http:\/\/localhost(:\d+)?$/;
const corsOf = (origin) => ALLOW.test(origin) ? { "access-control-allow-origin": origin, "access-control-allow-methods": "POST, GET, OPTIONS", "access-control-allow-headers": "content-type", "vary": "origin" } : {};
const json = (obj, extra) => new Response(JSON.stringify(obj), { status: 200, headers: Object.assign({ "content-type": "application/json; charset=utf-8" }, extra || {}) });

async function gasCall(body, signal) {
  const r1 = await fetch(GAS_URL, { method: "POST", headers: { "content-type": "application/json" }, body, redirect: "manual", signal });
  const loc = r1.headers.get("location");
  if (loc && r1.status >= 300 && r1.status < 400) return fetch(loc, { redirect: "follow", signal });
  return r1;
}
// 구글 답 받기 — 던지지 않는다. { data } 또는 { err }
async function askGoogle(body, t0) {
  try {
    const r = await gasCall(body, AbortSignal.timeout(WAIT_BACK)), text = await r.text();
    try { const data = JSON.parse(text); if (data && data.version === "2.0" && data.template) return { data, ms: Date.now() - t0 }; } catch (_) {}
    return { err: "구글 답이 카카오 모양이 아님 " + r.status, ms: Date.now() - t0 };
  } catch (e) { return { err: "구글 연결 실패 " + String((e && e.name) || e), ms: Date.now() - t0 }; }
}
async function putLog(p) {   // 기록이 실패해도 답에는 영향이 없다
  try {
    const r = await fetch(LOG_URL, { method: "POST", headers: { apikey: LOG_KEY, authorization: "Bearer " + LOG_KEY, "content-type": "application/json" }, body: JSON.stringify({ p }), signal: AbortSignal.timeout(8000) });
    if (!r.ok) console.log("relay(cf): 기록 실패", r.status);
  } catch (e) { console.log("relay(cf): 기록 실패", e && e.name); }
}

async function relay(request, ctx, cors) {
  const t0 = Date.now(), body = await request.text(), site = !!cors["access-control-allow-origin"];
  let ur = {}; try { ur = (JSON.parse(body) || {}).userRequest || {}; } catch (_) {}
  const utterance = String(ur.utterance || "").slice(0, 1000), uid = String((ur.user && ur.user.id) || "").slice(0, 12);
  const probe = /^\s*\[(시험|진단)\]/.test(utterance);   // 진단 호출은 기록하지 않는다(챗봇도 같은 규칙)
  const work = askGoogle(body, t0);
  let timer; const late = new Promise((ok) => { timer = setTimeout(() => ok(null), site ? WAIT_SITE : WAIT_KAKAO); });
  const got = await Promise.race([work, late]); clearTimeout(timer);
  const ms = Date.now() - t0, row = { id: crypto.randomUUID(), src: site ? "site" : "kakao", answer: !got ? "늦음" : got.data ? "제때" : "오류", answer_ms: ms };
  if (got) Object.assign(row, { google_ms: got.ms, google_ok: !!got.data, err: got.err });
  if (!got || !got.data) Object.assign(row, { uid, utterance });
  if (!probe) ctx.waitUntil((async () => {
    await putLog(row);   // 늦은 문의는 구글을 기다리지 않고 먼저 남긴다
    if (!got) { const w = await work; await putLog({ id: row.id, src: row.src, answer: row.answer, google_ms: w.ms, google_ok: !!w.data, err: w.err }); }
  })());
  else if (!got) ctx.waitUntil(work);
  if (got && got.data) return json(got.data, Object.assign({ "x-relay": "cf", "x-relay-ms": String(ms) }, cors));
  console.log("relay(cf): 안내 카드로 답함", row.answer, ms, row.err || "");
  return json(FALLBACK, Object.assign({ "x-relay": "cf-fallback", "x-relay-ms": String(ms) }, cors));
}

export default {
  async fetch(request, env, ctx) {
    const cors = corsOf(request.headers.get("origin") || "");
    if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: cors });
    if (request.method === "GET") {
      if (new URL(request.url).searchParams.get("probe") === "1") {   // 손으로만 쓰는 진단(구글까지 다녀온다)
        const w = await askGoogle(JSON.stringify({ userRequest: { utterance: "[진단] ping", user: { id: "EDGE_PROBE" } } }), Date.now());
        return json({ ok: !!w.data, totalMs: w.ms, err: w.err }, Object.assign({ "x-relay": "cf-probe" }, cors));
      }
      return new Response("ok", { headers: { "content-type": "text/plain; charset=utf-8", "x-relay": "cf", "x-relay-ver": "20261223" } });
    }
    if (request.method !== "POST") return new Response("Method Not Allowed", { status: 405, headers: { allow: "GET, POST" } });
    try { return await relay(request, ctx, cors); }
    catch (e) { console.log("relay(cf): 처리 오류", e && e.name, e && e.message); return json(FALLBACK, Object.assign({ "x-relay": "cf-fallback" }, cors)); }   // 무슨 일이 있어도 카카오 모양 200
  }
};
