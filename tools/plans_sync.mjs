// 평형 자료(data/plans/A*.json) → 슈퍼베이스 비공개 표 맞추기. 바뀐 단지만 보낸다. 몇 번을 돌려도, 중간에 끊겨도 안전하다.
//   node tools/plans_sync.mjs                 도면 자료(깃허브 작업 plans-sync.yml 이 부른다. 열쇠 없이 깃허브 신분증으로 확인)
//   node tools/plans_sync.mjs --embed <폴더>  끼워 넣기 화면 자료(tools/embed/build.py 가 만든 폴더. 도면 자료를 먼저 올려야 한다)
//   node tools/plans_sync.mjs --cad           캐드 파일(data/cad)을 비공개 창고로
//   --check  보내지 않고 다른 것만 센다
//   컴퓨터에서 돌릴 때: 환경값 JJ_SYNC_KEY 에 올리기 열쇠(64자). 자료 자리는 JJ_PLANS 로 바꿀 수 있다
import fs from "node:fs"; import path from "node:path"; import zlib from "node:zlib"; import { createHash } from "node:crypto"; import { fileURLToPath } from "node:url";
import "../assets/plan_shape.js";
const ROOT = path.dirname(path.dirname(fileURLToPath(import.meta.url))), P = process.env.JJ_PLANS || path.join(ROOT, "data/plans"), S = globalThis.JJPlanShape, FORM = "3";   // FORM: 표 모양이 바뀌면 올린다 → 모두 다시 보낸다
const API = process.env.JJ_SYNC_URL || "https://pnqyysuyrovgnmrchrrg.supabase.co/functions/v1/jj-plan-sync", CHECK = process.argv.includes("--check");
const md5 = (b) => createHash("md5").update(b).digest("hex"), gz = (o) => zlib.gzipSync(JSON.stringify(o), { level: 9 }).toString("base64"), rest = (ms) => new Promise((r) => setTimeout(r, ms));

async function pass() {
  if (process.env.JJ_SYNC_KEY) return { "x-jj-sync": process.env.JJ_SYNC_KEY.trim() };
  const u = process.env.ACTIONS_ID_TOKEN_REQUEST_URL; if (!u) throw new Error("JJ_SYNC_KEY 가 없습니다");
  const r = await fetch(u + "&audience=jj-plan-sync", { headers: { Authorization: "Bearer " + process.env.ACTIONS_ID_TOKEN_REQUEST_TOKEN } }); return { Authorization: "Bearer " + (await r.json()).value };   // 몇 분짜리라 부를 때마다 새로 받는다
}
async function call(body) {
  const data = JSON.stringify(body);
  for (let k = 0; ; k++) {
    let e; try { const r = await fetch(API, { method: "POST", headers: { ...(await pass()), "Content-Type": "application/json" }, body: data, signal: AbortSignal.timeout(140000) }); if (r.ok) return await r.json(); e = new Error(r.status + " " + (await r.text()).slice(0, 200)); if (r.status === 401 || r.status === 400) throw Object.assign(e, { stop: 1 }); } catch (x) { e = x; }
    if (e.stop || k === 4) throw e; console.log("다시", k + 1, String(e.message).slice(0, 150)); await rest(3000 * 2 ** k);
  }
}
export function shape(c, h, d) {   // 한 단지를 표에 넣을 모양으로
  return { c, h, n: d.단지 || c, t: d.평형.map((t) => { const { 방, 욕실, sum, ...x } = S.head(t); return { ...x, sum, 방, 욕실, 등급: t.등급 || undefined, 등급사유: t.등급사유 || undefined, rooms: S.rooms(t.plan), z: gz(t.plan) }; }) };
}
async function send(items, make, 할일, most, limit, lanes) {   // 여러 줄로 나눠 보낸다
  const B = []; let i = 0, n = 0, done = 0; const next = () => { let L = [], s = 0; while (i < items.length && L.length < most && s < limit) { const x = make(items[i++]); s += JSON.stringify(x).length; L.push(x); } return L; };
  const lane = async () => { for (;;) { const L = next(); if (!L.length) return; const r = await call({ 할일, 목록: L }); n += r.평형 ?? r.파일 ?? 0; done += L.length; if (done % 400 < L.length) console.log(할일, done + "/" + items.length); } };
  for (let k = 0; k < lanes; k++) B.push(lane()); await Promise.all(B); return n;
}

async function plans() {
  const now = {}; for (const f of fs.readdirSync(P)) if (/^A\d+\.json$/.test(f)) now[f.slice(0, -5)] = md5(FORM + md5(fs.readFileSync(path.join(P, f))));
  const have = await call({ 할일: "지문" }), todo = Object.keys(now).filter((c) => have[c] !== now[c]).sort(), gone = Object.keys(have).filter((c) => !now[c]);
  console.log("단지", Object.keys(now).length, "· 보낼", todo.length, "· 저장소에 없는", gone.length); if (CHECK) return todo.length || gone.length ? 2 : 0;
  const n = await send(todo, (c) => shape(c, now[c], JSON.parse(fs.readFileSync(path.join(P, c + ".json"), "utf8"))), "넣기", 40, 1500000, 3);
  if (gone.length && gone.length <= 50) console.log(await call({ 할일: "빼기", 단지: gone })); else if (gone.length) console.log("::warning::저장소에 없는 단지가 " + gone.length + "곳 — 그대로 둠");   // 폴더를 통째로 옮긴 날 서버 자료까지 지우지 않게
  if (todo.length) console.log("주소", JSON.stringify(await call({ 할일: "주소" })));
  for (const [k, f, how] of [["품질", path.join(P, "quality.json"), JSON.parse], ["sojt", path.join(ROOT, "tools/sojt/일지.md"), String]]) if (fs.existsSync(f)) await call({ 할일: "적기", k, v: how(fs.readFileSync(f, "utf8")) });
  const again = await call({ 할일: "지문" }), bad = Object.keys(now).filter((c) => again[c] !== now[c]); console.log("넣은 평형", n, "· 맞음", Object.keys(now).length - bad.length, "· 어긋남", bad.length); return bad.length ? 1 : 0;
}
async function embed(dir) {
  const key = {}, doc = {}; for (const f of fs.readdirSync(dir)) if (/^A\d+\.json$/.test(f)) JSON.parse(fs.readFileSync(path.join(dir, f), "utf8")).forEach((t, i) => { const c = f.slice(0, -5), k = c + "_" + i; const { 이름, 전용, 평, 등급, ...x } = t; doc[k] = x; key[k] = md5(JSON.stringify(x) + md5(fs.readFileSync(path.join(dir, k + ".png")))); });
  const have = await call({ 할일: "지문", 끼워넣기: true }), todo = Object.keys(key).filter((k) => have[k] !== key[k]); console.log("주택형", Object.keys(key).length, "· 보낼", todo.length); if (CHECK) return todo.length ? 2 : 0;
  const n = await send(todo, (k) => { const [c, i] = k.split("_"); return { c, i: Number(i), h: key[k], z: gz(doc[k]), png: fs.readFileSync(path.join(dir, k + ".png")).toString("base64") }; }, "끼워넣기", 40, 1500000, 3);
  const again = await call({ 할일: "지문", 끼워넣기: true }), bad = Object.keys(key).filter((k) => again[k] !== key[k]); console.log("넣은 주택형", n, "· 어긋남", bad.length); return bad.length ? 1 : 0;
}
async function cad() { const D = path.join(ROOT, "data/cad"), L = fs.readdirSync(D).filter((f) => /\.(dwg|dxf)$/i.test(f)); console.log("캐드 파일", L.length); if (CHECK) return 0; console.log("넣음", await send(L, (f) => ({ f, b: fs.readFileSync(path.join(D, f)).toString("base64") }), "캐드", 10, 1500000, 2)); return 0; }
if (path.resolve(process.argv[1] || "") === fileURLToPath(import.meta.url)) { const a = process.argv.indexOf("--embed"); process.exit(await (a > 0 ? embed(path.resolve(process.argv[a + 1])) : process.argv.includes("--cad") ? cad() : plans())); }
