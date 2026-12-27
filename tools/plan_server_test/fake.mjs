// 이 컴퓨터에서 서버 통로를 그대로 흉내 낸다: 진짜 표·함수(포스트그레스)와 진짜 함수 본문(core.js). 로그인 문과 창고만 가짜다.
//   node tools/plan_server_test/fake.mjs   (PG = psql 접속 글, JJ_PICS = 그림 폴더)   8802 끼워 넣기 · 8805 사이트 · 8806 올리기
import http from "node:http"; import fs from "node:fs"; import path from "node:path"; import { createRequire } from "node:module";
const pg = createRequire(process.env.PG_FROM || import.meta.url)("pg"), pool = new pg.Pool({ connectionString: process.env.PG, max: 8 });
const T = { p_list: "jsonb", p_v: "jsonb", p_codes: "text[]", p_rooms: "int[]", p_balc: "int[]" };
export const rpc = async (fn, a) => { const k = Object.keys(a), r = await pool.query(`select public.${fn}(${k.map((x, i) => `${x} => $${i + 1}${T[x] ? "::" + T[x] : ""}`).join(",")}) v`, k.map((x) => T[x] === "jsonb" ? JSON.stringify(a[x]) : a[x])); return r.rows[0].v; };
const { handle: site } = await import("../../supabase/functions/jj-plan/core.js"), { handle: embed } = await import("../../supabase/functions/jj-embed/core.js");
const PICS = process.env.JJ_PICS || "/tmp/pics", down = () => fs.existsSync("/tmp/jj_down"); fs.mkdirSync(PICS, { recursive: true });
const wrap = (f) => async (q, s) => { const b = []; for await (const x of q) b.push(x); let r; try { r = down() ? new Response("{}", { status: 503, headers: { "Access-Control-Allow-Origin": "*" } }) : await f(new Request("http://127.0.0.1" + q.url, { method: q.method, headers: { ...q.headers, "x-forwarded-for": q.headers["x-test-ip"] || "127.0.0.1" }, body: /GET|OPTIONS/.test(q.method) ? undefined : Buffer.concat(b) })); } catch (e) { console.error(e); r = new Response("{}", { status: 500 }); }
  s.writeHead(r.status, Object.fromEntries(r.headers)); s.end(Buffer.from(await r.arrayBuffer())); };
http.createServer(wrap((r) => site(r, { rpc, secret: "시험" }))).listen(8805, "127.0.0.1");
http.createServer(wrap((r) => embed(r, { rpc, secret: "시험", sites: new Set(["http://127.0.0.1:8801"]), picture: async (n) => fs.readFileSync(path.join(PICS, n)).toString("base64") }))).listen(Number(process.env.JJ_EMB_PORT || 8802), "127.0.0.1");
http.createServer(wrap(async (r) => { const b = await r.json(), o = (v) => new Response(JSON.stringify(v)); if (b.할일 === "지문") return o(await rpc("jj_plan_hashes", { p_emb: !!b.끼워넣기 })); if (b.할일 === "넣기") return o({ 평형: await rpc("jj_plan_put", { p_list: b.목록 }) }); if (b.할일 === "빼기") return o(await rpc("jj_plan_del", { p_codes: b.단지 })); if (b.할일 === "주소") return o(await rpc("jj_plan_addr", {})); if (b.할일 === "적기") { await rpc("jj_plan_note", { p_k: b.k, p_v: b.v }); return o({}); }
  if (b.할일 === "끼워넣기") { for (const x of b.목록) { fs.writeFileSync(path.join(PICS, `${x.c}_${x.i}.png`), Buffer.from(x.png, "base64")); delete x.png; } return o({ 평형: await rpc("jj_plan_put_emb", { p_list: b.목록 }) }); } return new Response("{}", { status: 400 }); })).listen(8806, "127.0.0.1");
console.log("가짜 서버 켜짐");
