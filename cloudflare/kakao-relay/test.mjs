// 중계 시험(바깥에 요청을 보내지 않는다 — 구글·슈퍼베이스를 흉내 낸다) — node cloudflare/kakao-relay/test.mjs
import fs from "node:fs";
const src = fs.readFileSync(new URL("./worker.js", import.meta.url), "utf8");
const worker = (await import("data:text/javascript;base64," + Buffer.from(src).toString("base64"))).default;
let bad = 0; const t = (m, ok) => { console.log((ok ? "통과: " : "실패: ") + m); if (!ok) bad++; };
const good = { version: "2.0", template: { outputs: [{ simpleText: { text: "챗봇 답" } }] } };
let logs = [], google, logDown = false;
globalThis.fetch = async (url, o = {}) => {
  url = String(url);
  if (url.includes("supabase")) { if (logDown) throw new Error("기록 막힘"); logs.push(JSON.parse(o.body).p); return new Response(null, { status: 204 }); }
  if (url.includes("/exec")) return google(o);
  if (url === "https://next/") return new Response(JSON.stringify(good));
  throw new Error("모르는 주소 " + url);
};
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const hop = () => new Response(null, { status: 302, headers: { location: "https://next/" } });
const ask = async (text, origin) => {
  logs = []; const bg = [], t0 = Date.now();
  const r = await worker.fetch(new Request("https://relay/", { method: "POST", headers: origin ? { origin } : {}, body: typeof text === "string" ? JSON.stringify({ userRequest: { utterance: text, user: { id: "abcdefghijklmnop" } } }) : text.raw }), {}, { waitUntil: (p) => bg.push(p) });
  const ms = Date.now() - t0, j = await r.json(); return { r, j, ms, done: () => Promise.all(bg) };
};
const card = (a) => a.r.status === 200 && a.j.version === "2.0" && a.j.template.outputs.length === 3 && /잠시 뒤 다시/.test(a.j.template.outputs[0].simpleText.text);
google = async () => hop();
let a = await ask("안녕하세요"); await a.done();
t("제때: 302 를 따라가 챗봇 답 그대로", a.j.template.outputs[0].simpleText.text === "챗봇 답");
t("제때: 시간만 기록(말·사용자 없음)", logs.length === 1 && logs[0].answer === "제때" && logs[0].src === "kakao" && logs[0].google_ok && !("utterance" in logs[0]) && !("uid" in logs[0]));
google = async () => { await wait(3600); return hop(); };
a = await ask("늦는 문의"); t("늦음: 2.8초에 안내 카드 200 (" + a.ms + "ms)", card(a) && a.ms >= 2780 && a.ms < 3100);
await a.done(); t("늦음: 문의를 먼저 남기고, 구글이 늦게 답하면 같은 줄 마무리", logs.length === 2 && logs[0].utterance === "늦는 문의" && logs[0].uid === "abcdefghijkl" && !("google_ok" in logs[0]) && logs[1].id === logs[0].id && logs[1].google_ok === true && logs[1].google_ms >= 3500);
a = await ask("사이트 문의", "https://jipjini.com"); await a.done();
t("사이트 대화창: 10초까지 기다려 챗봇 답 + CORS", a.j.template.outputs[0].simpleText.text === "챗봇 답" && a.r.headers.get("access-control-allow-origin") === "https://jipjini.com" && logs[0].src === "site");
google = async () => new Response("<html>오류</html>", { status: 500 });
a = await ask("오류 문의"); await a.done(); t("구글 오류 화면: 바로 안내 카드 + 문의 남김", card(a) && a.ms < 500 && logs.length === 1 && logs[0].answer === "오류" && logs[0].google_ok === false && logs[0].utterance === "오류 문의");
google = async () => { throw new TypeError("연결 끊김"); };
a = await ask("끊긴 문의"); await a.done(); t("연결 끊김: 안내 카드 + 문의 남김", card(a) && logs[0].answer === "오류");
logDown = true; a = await ask("기록도 막힘"); await a.done(); t("기록이 막혀도 답은 나감", card(a)); logDown = false;
a = await ask({ raw: "깨진 글" }); await a.done(); t("깨진 요청에도 카카오 모양 200", card(a));
a = await ask("[진단] 점검"); await a.done(); t("진단 호출은 기록 안 함", logs.length === 0);
const g = await worker.fetch(new Request("https://relay/"), {}, {}); t("단순 조회는 구글을 부르지 않고 ok", (await g.text()) === "ok");
if (bad) process.exit(1); console.log("OK 카톡 중계");
