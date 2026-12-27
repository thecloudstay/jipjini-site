// 끼워 넣기 화면을 이 컴퓨터에서 띄운다.  node tools/embed/serve.mjs <build.py 가 만든 폴더>
//   8801 집지니 사이트 · 8802 가짜 서버 · 8803 본보기 고객사(등록됨) · 8804 같은 쪽을 등록되지 않은 주소로 연 것
import http from "node:http"; import fs from "node:fs"; import path from "node:path"; import { fileURLToPath } from "node:url"; import { createHash } from "node:crypto";
import { handle } from "./server_core.mjs"; import { memStore } from "./store_mem.mjs";
const here = path.dirname(fileURLToPath(import.meta.url)), root = path.join(here, "..", ".."), dir = process.argv[2]; if (!dir) { console.error("자료 폴더를 적어 주세요"); process.exit(1); }
const sha = (s) => createHash("sha256").update(s).digest("hex"), H = "http://127.0.0.1:";
export const store = memStore(dir, [
  { 번호: "본보기", 열쇠지문: sha("local-sample-key"), 출처: [H + 8803] },
  { 번호: "시험", 시험: true, 열쇠지문: sha("local-test-key"), 출처: [H + 8803] }], { 분: Number(process.env.JJ_MIN || 60), 사람_하루: Number(process.env.JJ_DAY || 60), 고객사_하루: Number(process.env.JJ_ALL || 20000) });
const secret = "이 컴퓨터 시험용", MIME = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".png": "image/png", ".json": "application/json" };
const files = (base) => (q, s) => {
  let p = path.normalize(path.join(base, decodeURIComponent(new URL(q.url, "http://x").pathname))); if (p.endsWith(path.sep)) p += "index.html";
  if (!p.startsWith(path.normalize(base)) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { s.writeHead(404); return s.end(); }
  s.writeHead(200, { "Content-Type": (MIME[path.extname(p)] || "application/octet-stream") + "; charset=utf-8", "Cache-Control": "no-store" }); fs.createReadStream(p).pipe(s); };
const api = async (q, s) => {
  if (q.url === "/기록" || q.url === encodeURI("/기록")) { s.writeHead(200, { "Content-Type": "application/json; charset=utf-8" }); return s.end(JSON.stringify(store.기록)); }   // 가짜 서버에만 있다
  const buf = []; for await (const x of q) buf.push(x);
  const r = await handle(new Request(H + 8802 + q.url, { method: q.method, headers: q.headers, body: /GET|HEAD|OPTIONS/.test(q.method) ? undefined : Buffer.concat(buf) }), { store, secret, site: H + 8801 });
  s.writeHead(r.status, Object.fromEntries(r.headers)); s.end(Buffer.from(await r.arrayBuffer())); };
http.createServer(files(root)).listen(8801, "127.0.0.1"); http.createServer((q, s) => api(q, s).catch((e) => { console.error(e); s.writeHead(500); s.end(); })).listen(8802, "127.0.0.1");
for (const p of [8803, 8804]) http.createServer(files(path.join(here, "sample"))).listen(p, "127.0.0.1");
console.log("본보기 고객사 " + H + "8803/");
