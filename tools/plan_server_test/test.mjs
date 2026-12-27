// 서버 통로 시험. 가짜 서버(up.sh)를 켠 뒤:  PG=… PG_FROM=… node tools/plan_server_test/test.mjs
import fs from "node:fs"; import { createHash } from "node:crypto"; import { createRequire } from "node:module";
const pg = createRequire(process.env.PG_FROM || import.meta.url)("pg"), db = new pg.Pool({ connectionString: process.env.PG }), sql = async (q, a) => (await db.query(q, a)).rows;
const E = "http://127.0.0.1:" + (process.env.JJ_EMB_PORT || 8802) + "/", S = "http://127.0.0.1:8805/", J = "https://jipjini.com", HOME = "http://127.0.0.1:8801", CO = "https://gogaek.example.com";
let ok = 0, no = 0; const t = (n, c, x) => { c ? ok++ : no++; if (!c) console.log("실패:", n, x === undefined ? "" : JSON.stringify(x).slice(0, 300)); };
const get = async (u, h = {}, body) => { const r = await fetch(u, { method: body ? "POST" : "GET", headers: h, body: body && JSON.stringify(body) }), x = await r.text(); let j; try { j = JSON.parse(x); } catch {} return { s: r.status, j, x, h: r.headers }; };
let ipn = Date.now() % 1e6; const ip = () => "10." + (ipn++) + ".1";
await sql("delete from plans_priv.call"); await sql("delete from plans_priv.use_day"); await sql("delete from plans_priv.est"); await sql("delete from plans_priv.cust");
const A = (await sql("select t.code c, t.ord i, t.grade g from plans_priv.typ t join plans_priv.emb e using (code, ord) order by 1, 2 limit 40")), P = (await sql("select code c, ord i from plans_priv.typ where grade <> '정식' limit 1"))[0], C = A[0].c, file = (c) => JSON.parse(fs.readFileSync((process.env.JJ_PLANS || "data/plans") + "/" + c + ".json", "utf8"));

// ── 집지니 사이트 통로
const s = (p, o = J, i = ip()) => get(S + "?" + p, { ...(o ? { origin: o } : {}), "x-test-ip": i });
t("다른 출처 막음", (await s("m=list&c=" + C, "https://evil.com")).s === 403); t("출처 없음 막음", (await s("m=list&c=" + C, "")).s === 403);
let r = await s("m=list&c=" + C); t("list", r.s === 200 && r.j.평형.length === file(C).평형.length && !/pts|mmpp/.test(r.x), r); t("전용면적 표기", /^전용 \d+\.\d\d㎡$/.test(r.j.평형[0].표기), r.j.평형[0]);
r = await s("m=rooms&c=" + C); t("rooms 좌표 없음", r.s === 200 && r.j.평형[0].plan.rooms[0].area > 0 && !/pts|mmpp/.test(r.x)); t("rooms 넓이 같음", r.j.평형[0].plan.rooms[0].area === file(C).평형[0].plan.rooms[0].area);
r = await s("m=view&c=" + C + "&near=84"); t("view 척도 없음", r.s === 200 && r.j.plan.rooms.length && !/mmpp|벽선|척도/.test(r.x));
r = await s("m=qty&c=" + C + "&i=0&h=2400"); t("qty", r.s === 200 && r.j.svg.startsWith("<svg") && r.j.res.공정.length > 5 && !/mmpp/.test(r.x), r.x.slice(0, 200));
r = await s("m=draw&c=" + C + "&i=0"); t("draw", r.s === 200 && r.j.svg.includes("@@제목@@"));
r = await s("m=cad&c=" + C + "&i=0"); t("cad 원값 그대로", JSON.stringify(r.j.plan) === JSON.stringify(file(C).평형[0].plan));
r = await s("m=list&c=" + P.c); const pf = file(P.c).평형[P.i]; t("검수 전 등급·까닭", r.j.평형[P.i].등급 === "검수 전" && r.j.평형[P.i].등급사유 === pf.등급사유, r.j.평형[P.i]); t("정식에는 등급 없음", (await s("m=list&c=" + C)).j.평형.every((x, i) => x.등급 === file(C).평형[i].등급));
t("없는 단지", (await s("m=list&c=A99999999")).s === 404); t("없는 순번", (await s("m=cad&c=" + C + "&i=99")).s === 404); t("이상한 요청", (await s("m=all&c=" + C)).s === 400);
let me = ip(), st = []; for (let k = 0; k < 7; k++) st.push((await s("m=cad&c=" + A[k * 3].c + "&i=" + A[k * 3].i, J, me)).s); t("cad 분당 5개에서 막힘", st.slice(0, 5).every((x) => x === 200) && st[6] === 429, st); t("이미 연 것은 다시 열림", (await s("m=cad&c=" + A[0].c + "&i=" + A[0].i, J, me)).s === 200);

// ── 고객사 통로
await sql("insert into plans_priv.cust(id, name, api) values ('sample', '본보기', '{qty,rooms}'), ('trial', '시험 고객', '{}'), ('other', '다른 곳', '{coords}')"); await sql("update plans_priv.cust set test = true where id = 'trial'");
const key = async (...a) => (await sql("select plans_priv.new_key($1, $2, $3) k", a))[0].k, W = await key("sample", "web", [CO]), WT = await key("trial", "web", [CO]), K = await key("sample", "server", []), K2 = await key("other", "server", []);
t("열쇠 원문은 표에 없음", !(await sql("select row_to_json(k)::text x from plans_priv.cust_key k")).some((x) => x.x.includes(W) || x.x.includes(K)));
const open = (k, o, i = ip()) => get(E + "?m=open", { origin: o, "Content-Type": "application/json", "x-test-ip": i }, { 열쇠: k });
t("등록 안 된 홈페이지", (await open(W, "https://evil.com")).s === 403); t("틀린 열쇠", (await open("jw_x", CO)).s === 403); t("서버 열쇠로 화면 못 염", (await open(K, CO)).s === 403);
r = await open(W, CO); t("표 받음", r.s === 200 && r.j.표 && r.h.get("access-control-allow-origin") === CO, r); const tk = r.j.표;
const e = (p, tick = tk, i = ip(), body, o = HOME) => get(E + "?" + p, { origin: o, "x-jj-ticket": tick, "x-test-ip": i }, body);
t("표 없이 막음", (await e("m=types&c=" + C, "")).s === 401); t("고친 표 막음", (await e("m=me", tk.slice(0, -2) + "AA")).s === 401); t("다른 출처에서 표 못 씀", (await e("m=me", tk, ip(), null, CO)).s === 403); t("me", (await e("m=me")).j.출처 === CO);
const nm = (await sql("select name, road, dong from plans_priv.apt where code = $1", [C]))[0];
r = await e("m=find&q=" + encodeURIComponent(nm.name)); t("이름 찾기", r.j.목록.some((x) => x.c === C), r.j); r = await e("m=find&q=" + encodeURIComponent(nm.road.split(" ").slice(-2).join(" "))); t("도로명 찾기", r.j.목록[0]?.c === C, [nm, r.j]);
await sql("update public.apt_complexes set jibun_address = '경기도 남양주시 시험동 777-12 시험' where kapt_code = $1", [C]); await sql("select public.jj_plan_addr()"); r = await e("m=find&q=" + encodeURIComponent("시험동 777-12")); t("지번 찾기", r.j.목록.length === 1 && r.j.목록[0].c === C, r.j);
t("한 글자는 빈 목록", (await e("m=find&q=" + encodeURIComponent("자"))).j.목록.length === 0); t("많아도 20곳", (await e("m=find&q=" + encodeURIComponent("경기"))).j.목록.length <= 20);
r = await e("m=types&c=" + C); t("주택형", r.j.주택형[0].등급 && r.j.주택형[0].표기.startsWith("전용") && !/pts|방수":null/.test(r.x), r.j);
r = await e("m=plan&c=" + C + "&i=0"); t("그림·격자, 좌표 없음", r.s === 200 && r.j.그림값.startsWith("iVBOR") && r.j.격자.값 && !/pts|mmpp/.test(r.x), r.x.slice(0, 200));
const T0 = r.j, room = T0.방.filter((x) => x.마루).slice(0, 2).map((x) => x.번호), uid = () => crypto.randomUUID(), v1 = uid(), done = (b, tick = tk) => e("m=done", tick, ip(), { 확정: uid(), 방문자: v1, c: C, i: 0, 방: room, 발코니: [], ...b });
const u1 = uid(); r = await done({ 확정: u1 }); t("확정 1건", r.s === 200 && r.j.인정 && r.j.넓이합 > 0, r); t("다시 보내면 같은 번호", (await done({ 확정: u1 })).j.번호 === r.j.번호); r = await done({}); t("30분 안 되풀이는 안 셈", !r.j.인정 && r.j.까닭 === "되풀이", r.j); t("다른 방문자는 셈", (await done({ 방문자: uid() })).j.인정);
await sql("update plans_priv.est set at = at - interval '31 minutes' where ok"); t("30분 지나면 다시 셈", (await done({})).j.인정); t("없는 방 번호", (await done({ 방: [999] })).s === 400); t("방 없음", (await done({ 방: [] })).s === 400);
const same = await Promise.all([1, 2, 3, 4].map(() => done({ 방문자: "0123456789abcdef0123" }))); t("한꺼번에 와도 1건", same.filter((x) => x.j.인정).length === 1, same.map((x) => x.j));
const tt = (await open(WT, CO)).j.표; r = await done({}, tt); t("시험 열쇠는 안 셈", !r.j.인정 && r.j.까닭 === "시험 열쇠");
me = ip(); st = []; for (const x of A.slice(0, 11)) st.push((await e(`m=plan&c=${x.c}&i=${x.i}`, tk, me)).s); t("한 사람 하루 8개에서 막힘", st.filter((x) => x === 200).length === 8 && st.at(-1) === 429, st);
await sql("update plans_priv.cust set paused = true where id = 'sample'"); t("멈춘 고객사", (await e("m=types&c=" + C)).s === 401 && (await open(W, CO)).s === 403); await sql("update plans_priv.cust set paused = false where id = 'sample'");

// ── 고객사 서버
const a = (p, k = K, h = {}) => get(E + "?" + p, { "x-jj-key": k, "x-test-ip": "10.9.9.9", ...h });
r = await a("m=find&q=" + encodeURIComponent(nm.name)); t("서버 찾기에 지번", r.j.목록.some((x) => x.c === C && "지번" in x)); r = await a("m=qty&c=" + C + "&i=0&ref=R1"); t("서버 물량", r.s === 200 && r.j.공정[0].줄[0].품목 && r.j.인정 && !/pts|좌표|_mm/.test(r.x), r.x.slice(0, 200)); t("같은 의뢰 되풀이", !(await a("m=qty&c=" + C + "&i=0&ref=R1&h=2400")).j.인정); t("다른 의뢰는 셈", (await a("m=qty&c=" + C + "&i=0&ref=R2")).j.인정);
t("계약에 없는 좌표", (await a("m=coords&c=" + C + "&i=0")).s === 403); t("좌표 계약", (await a("m=coords&c=" + C + "&i=0", K2)).j.한점_mm > 0); t("브라우저에서 서버 열쇠 막음", (await a("m=find&q=aa", K, { origin: CO })).s === 403); t("홈페이지 열쇠로 서버 통로 막음", (await a("m=find&q=aa", W)).s === 403); t("rooms", (await a("m=rooms&c=" + C)).j.주택형[0].방[0].area > 0);
// ── 집계
await sql("insert into plans_priv.price values ('*', 1, 2, 1000), ('*', 2, 4, 800), ('*', 3, null, 500) on conflict do nothing"); const mb = (await sql("select * from plans_priv.month_bill where 고객사 = 'sample'"))[0], n = Number(mb.견적건수), want = Math.min(n, 2) * 1000 + Math.max(0, Math.min(n, 4) - 2) * 800 + Math.max(0, n - 4) * 500;
t("월별 건수", n === Number((await sql("select count(*) n from plans_priv.est where cust = 'sample' and ok"))[0].n) && n >= 5, mb); t("구간 요금", Number(mb.금액_부가세별도) === want, [mb, want]); await sql("delete from plans_priv.price");
t("요약", (await sql("select public.jj_plan_stat() v"))[0].v.평형 > 0);
for (const role of ["anon", "authenticated"]) { const c = await db.connect(); try { await c.query("set role " + role); for (const q of ["select * from plans_priv.typ limit 1", "select public.jj_plan_hashes()", "select plans_priv.find('자이', 5)", "select public.jj_cust_read('sample', null, 'find', null, null, 'a', 'x', 'y')", "select * from plans_priv.month_bill"]) { let bad = false; try { await c.query(q); } catch { bad = true; } t(role + " 막힘 " + q.slice(0, 40), bad); } } finally { await c.query("reset role"); c.release(); } }
console.log("통과", ok, "· 실패", no); process.exit(no ? 1 : 0);
