// 본보기 서버 규칙 시험(시간을 마음대로 돌려 본다).  node tools/embed/check_server.mjs <자료 폴더>
import { createHash } from "node:crypto"; import { handle } from "./server_core.mjs"; import { memStore } from "./store_mem.mjs";
const sha = (s) => createHash("sha256").update(s).digest("hex"), CO = "https://a.example", SITE = "https://jipjini.com"; let T = Date.parse("2026-12-28T10:00:00+09:00"), bad = 0;
const store = memStore(process.argv[2], [{ 번호: "가", 열쇠지문: sha("k1"), 출처: [CO] }, { 번호: "나", 열쇠지문: sha("k2"), 출처: ["https://b.example"] }, { 번호: "시험", 시험: true, 열쇠지문: sha("k3"), 출처: [CO] }], { 분: 60, 사람_하루: 5, 고객사_하루: 1000 });
const call = async (m, { o = SITE, t, b, q = "", ip = "1" } = {}) => { const r = await handle(new Request("https://x/?m=" + m + q, { method: b ? "POST" : "GET", headers: { origin: o, "x-test-ip": ip, ...(t ? { "x-jj-ticket": t } : {}) }, body: b && JSON.stringify(b) }), { store, secret: "s", site: SITE, now: () => T }); return { st: r.status, ...await r.json() }; };
const ok = (n, v, x) => { console.log(v ? "통과" : "실패", n, v ? "" : JSON.stringify(x)); bad += !v; }, open = async (k, o = CO) => (await call("open", { o, b: { 열쇠: k } })).표;
const u = (n) => String(n).padStart(32, "0"), done = (t, id, who, i = 0, more = {}) => call("done", { t, b: { 확정: u(id), 방문자: u(who), c: "A10019998", i, 방: [1, 2], 발코니: [], ...more } });
ok("다른 도메인에는 표를 주지 않음", !(await open("k1", "https://b.example")) && !(await open("k2")) && !(await open("없는 열쇠")));
const t = await open("k1"), t3 = await open("k3"); ok("고친 표는 막힘", (await call("find", { t: t.slice(0, -2) + "AA", q: "&q=도심" })).st === 401);
let r = await done(t, 1, 1); ok("첫 확정은 1건", r.인정, r); ok("끊겨 다시 보낸 것은 같은 번호", (await done(t, 1, 1)).번호 === r.번호 && store.기록.length === 1);
T += 29 * 60e3; const tb = await open("k1"); ok("29분 뒤 같은 주택형은 안 셈", !(await done(tb, 2, 1)).인정); ok("다른 주택형은 셈", (await done(tb, 3, 1, 1)).인정); ok("다른 방문자는 셈", (await done(tb, 4, 2)).인정);
T += 1.1 * 60e3; ok("30분 지나면 셈", (await done(tb, 5, 1)).인정); ok("시험 열쇠는 안 셈", (await done(await open("k3"), 6, 9)).까닭 === "시험 열쇠"); ok("처음 표는 30분 뒤 끝남", (await call("find", { t, q: "&q=도심" })).st === 401);
ok("없는 방 번호는 물리침", (await done(tb, 7, 3, 0, { 방: [99] })).st === 400); ok("발코니를 방으로 속여 보내면 물리침", (await done(tb, 8, 3, 0, { 방: [], 발코니: [1] })).st === 400);
let st = []; for (let i = 0; i < 6; i++) st.push((await call("plan", { t: tb, q: "&c=" + store.찾기목록()[i].c + "&i=0", ip: "9" })).st); ok("하루에 새로 여는 주택형 수를 넘으면 막힘", st.join() === "200,200,200,200,200,429", st);
process.exit(bad ? 1 : 0);
