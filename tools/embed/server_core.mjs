// 끼워 넣기 화면이 부르는 서버의 본보기(시험용). 실제 서버 함수로 옮길 때 store 만 데이터베이스로 바꾼다. 규격 설명은 docs/끼워넣기_설명.md
//   고객사 쪽이 부르는 것: POST ?m=open {열쇠}           → 표(짧게 쓰는 서명된 입장표)
//   끼운 화면이 부르는 것: GET ?m=me|find|types|plan · POST ?m=done   (모두 x-jj-ticket 에 표를 싣는다)
const te = new TextEncoder(), b64u = (b) => Buffer.from(b).toString("base64url");
export const TICKET_SEC = 1800, REPEAT_SEC = 1800;

async function mac(secret, text) {
  const k = await crypto.subtle.importKey("raw", te.encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign", "verify"]);
  return b64u(new Uint8Array(await crypto.subtle.sign("HMAC", k, te.encode(text))));
}
export async function makeTicket(secret, o) { const t = b64u(te.encode(JSON.stringify(o))); return t + "." + await mac(secret, t); }
export async function readTicket(secret, s, now) {
  const [t, g, more] = String(s || "").split("."); if (!t || !g || more !== undefined) return null;
  const want = await mac(secret, t); let d = want.length ^ g.length; for (let i = 0; i < want.length; i++) d |= want.charCodeAt(i) ^ (g.charCodeAt(i) || 0);
  if (d) return null;
  try { const o = JSON.parse(Buffer.from(t, "base64url").toString("utf8")); return o.e > now / 1000 ? o : null; } catch { return null; }
}

// ── 단지 찾기: 낱말이 모두 이름·시군구·동·도로명 주소 어딘가에 있어야 한다. 하나도 없으면 맞는 낱말만으로 「비슷한 단지」를 준다
const norm = (s) => String(s || "").toLowerCase().replace(/\(.*?\)/g, "").replace(/[\s·,.\-]/g, "").replace(/아파트|apt/g, "");
export function search(rows, q, limit = 20) {
  const raw = String(q || "").trim(), skip = /^\d+(동|호|층|평|평형)$/, toks = raw.split(/\s+/).filter((t) => !skip.test(t)).map(norm).filter(Boolean), whole = toks.join("");
  if (whole.length < 2) return { 목록: [], 비슷: false };
  const hit = (r, t) => /^\d+(번길|로|길)?$/.test(t) ? (r.nums.includes(t) ? 3 : r.nn.includes(t) ? 2 : r.nums.some((n) => n.startsWith(t)) ? 1 : 0) : r.nn.includes(t) ? 3 : r.na.includes(t) ? 2 : 0;
  const S = rows.map((r) => {
    r.nn ??= norm(r.이름); r.na ??= norm(r.시군구 + r.동 + r.주소); r.nums ??= r.주소.split(/\s+/).filter((x) => /^\d/.test(x)).map(norm);
    const h = toks.map((t) => hit(r, t)), all = h.every(Boolean) || r.nn.includes(whole) || (r.na + r.nn).includes(whole) || norm(r.동 + r.이름).includes(whole);
    return { r, all, n: h.filter((v, k) => v && !/^\d/.test(toks[k])).length, s: h.reduce((a, b) => a + b, 0) + (r.nn === whole ? 50 : r.nn.startsWith(whole) ? 20 : r.nn.includes(whole) ? 10 : 0) - r.nn.length / 50 };
  });
  let L = S.filter((x) => x.all), near = false;
  if (!L.length && toks.length > 1) { const m = Math.max(...S.map((x) => x.n)); if (m) { L = S.filter((x) => x.n === m); near = true; } }
  return { 목록: L.sort((a, b) => b.s - a.s).slice(0, limit).map(({ r }) => ({ c: r.c, 이름: r.이름, 주소: r.주소 || [r.시군구, r.동].join(" "), 주택형: r.주택형 })), 비슷: near };
}

const add = (L) => Math.round(L.reduce((a, r) => a + Math.round(r.넓이 * 100), 0)) / 100;
export function total(T, rooms, balc) {   // 화면이 보낸 합계는 믿지 않고 방 번호로 다시 센다
  const R = T.방.filter((r) => rooms.includes(r.번호) && r.종류 !== "발코니"), B = T.방.filter((r) => balc.includes(r.번호) && r.종류 === "발코니");
  if (R.length !== new Set(rooms).size || B.length !== new Set(balc).size) return null;
  return { 방넓이: add(R), 발코니넓이: add(B), 넓이합: add([...R, ...B]) };
}

// store: { 고객사(열쇠)·고객사번호(번호)·찾기목록()·단지(c)·그림(c,i)·부름(이름,무엇,때)→막힘초·확정(줄,거르는초)→{번호,인정,까닭} }
export async function handle(req, { store, secret, site, now = Date.now }) {
  const u = new URL(req.url), q = u.searchParams, m = q.get("m") || "", origin = req.headers.get("origin") || "", at = now();
  const H = { "Content-Type": "application/json; charset=utf-8", Vary: "Origin", "Cache-Control": "no-store", "X-Robots-Tag": "noindex" };
  const out = (st, o, more = {}) => new Response(JSON.stringify(o), { status: st, headers: { ...H, ...more } });
  const pre = () => new Response(null, { status: 204, headers: { ...H, "Access-Control-Allow-Methods": "GET, POST", "Access-Control-Allow-Headers": "content-type, x-jj-ticket", "Access-Control-Max-Age": "86400" } });
  const who = store.누구(req);   // 주소를 날마다 바뀌는 값으로 뭉갠 것
  let b = {}; if (req.method === "POST") { try { const t = await req.text(); if (t.length > 4000) throw 0; b = JSON.parse(t); } catch { b = null; } if (!b || typeof b !== "object") return out(400, { 오류: "요청 모양이 다릅니다" }); }

  if (m === "open") {   // 고객사 홈페이지에서 직접 부른다 → 브라우저가 붙인 출처가 곧 고객사 도메인
    if (req.method === "OPTIONS") { H["Access-Control-Allow-Origin"] = origin || "null"; return pre(); }
    const wait = store.부름("표|" + who, null, at); if (wait) return out(429, { 오류: "잠시 뒤 다시" }, { "Retry-After": String(wait) });
    const c = req.method === "POST" ? store.고객사(String(b.열쇠 || "")) : null;
    if (!c || c.멈춤 || !c.출처.includes(origin)) return out(403, { 오류: "등록되지 않은 열쇠나 홈페이지입니다" });
    H["Access-Control-Allow-Origin"] = origin;
    return out(200, { 표: await makeTicket(secret, { k: c.번호, o: origin, e: Math.floor(at / 1000) + TICKET_SEC, t: c.시험 ? 1 : 0 }), 초: TICKET_SEC });
  }

  if (origin !== site) return out(403, { 오류: "허용되지 않은 출처" });
  H["Access-Control-Allow-Origin"] = site; if (req.method === "OPTIONS") return pre();
  const t = await readTicket(secret, req.headers.get("x-jj-ticket"), at), co = t && store.고객사번호(t.k);
  if (!t || !co || co.멈춤 || !co.출처.includes(t.o)) return out(401, { 오류: "표가 없거나 지났습니다" });
  if (m === "me") return out(200, { 출처: t.o, 시험: !!t.t });
  const c = q.get("c") || String(b.c || ""), i = Number(q.get("i") ?? b.i);
  const wait = store.부름(who, m === "plan" ? c + "_" + i : null, at, t.k); if (wait) return out(429, { 오류: "너무 많이 열었습니다. 잠시 뒤 다시 열어 주세요." }, { "Retry-After": String(wait) });
  if (m === "find") return out(200, search(store.찾기목록(), (q.get("q") || "").slice(0, 60)));
  const D = /^A\d{5,12}$/.test(c) && store.단지(c); if (!D) return out(404, { 오류: "없는 단지" });
  if (m === "types") return out(200, { 단지: D.이름, 주소: D.주소, 주택형: D.주택형.map((x, k) => ({ i: k, 이름: x.이름, 전용: x.전용, 평: x.평, 등급: x.등급 })) });
  const T = Number.isInteger(i) && D.주택형[i]; if (!T) return out(404, { 오류: "없는 주택형" });
  if (m === "plan") return out(200, { ...T, 그림값: store.그림(c, i) });
  if (m === "done" && req.method === "POST") {
    const ids = (a) => Array.isArray(a) && a.length <= 60 && a.every(Number.isInteger) ? a : null, R = ids(b.방), B = ids(b.발코니), ok = /^[0-9a-f-]{16,40}$/i;
    if (!R || !B || !ok.test(b.확정 || "") || !ok.test(b.방문자 || "")) return out(400, { 오류: "요청 모양이 다릅니다" });
    const S = total(T, R, B); if (!S || !(S.넓이합 > 0)) return out(400, { 오류: "고른 방이 없습니다" });
    const r = store.확정({ 고객사: t.k, 시험: !!t.t, 확정: b.확정, 방문자: b.방문자, c, i, 등급: T.등급, 방: R, 발코니: B, ...S, 출처: t.o, 때: at }, REPEAT_SEC);
    return out(200, { 번호: r.번호, 인정: r.인정, 까닭: r.까닭, ...S });
  }
  return out(400, { 오류: "요청 모양이 다릅니다" });
}
