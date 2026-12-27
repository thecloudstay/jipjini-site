// 고객사 통로. 집지니 자기 사이트 통로(jj-plan)와 표·제한·집계가 따로다. 규격은 docs/끼워넣기_설명.md, 세는 규칙은 docs/평형자료_서버이전.md
//   ① 끼워 넣기 화면: POST ?m=open {열쇠} → 표. 그다음 GET ?m=me|find|types|plan · POST ?m=done (x-jj-ticket 에 표)
//   ② 고객사 서버: GET ?m=find|types|rooms|qty|coords (x-jj-key 에 서버 열쇠). 브라우저에서는 쓸 수 없다
import { Qty } from "./deps.js";
export const TICKET_SEC = 1800;
const te = new TextEncoder(), hex = (b) => Array.from(new Uint8Array(b)).map((v) => v.toString(16).padStart(2, "0")).join("");
const b64u = (b) => btoa(String.fromCharCode(...b)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, ""), un64 = (s) => Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/").replace(/\s/g, "")), (c) => c.charCodeAt(0));
export const sha = async (s) => hex(await crypto.subtle.digest("SHA-256", te.encode(s)));
async function mac(secret, text) { const k = await crypto.subtle.importKey("raw", te.encode("jj-embed|" + secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]); return new Uint8Array(await crypto.subtle.sign("HMAC", k, te.encode(text))); }
export async function makeTicket(secret, o) { const t = b64u(te.encode(JSON.stringify(o))); return t + "." + b64u(await mac(secret, t)); }
export async function readTicket(secret, s, now) {
  const [t, g, more] = String(s || "").split("."); if (!t || !g || more !== undefined || s.length > 1000) return null;
  const want = b64u(await mac(secret, t)); let d = want.length ^ g.length; for (let i = 0; i < want.length; i++) d |= want.charCodeAt(i) ^ (g.charCodeAt(i) || 0);
  if (d) return null; try { const o = JSON.parse(new TextDecoder().decode(un64(t))); return o.e > now / 1000 ? o : null; } catch { return null; }
}
async function unz(b) { return JSON.parse(await new Response(new Blob([un64(b)]).stream().pipeThrough(new DecompressionStream("gzip"))).text()); }
const add = (L) => Math.round(L.reduce((a, r) => a + Math.round(r.넓이 * 100), 0)) / 100;
export function total(T, rooms, balc) {   // 화면이 보낸 합계는 믿지 않고 방 번호로 다시 센다
  const R = T.방.filter((r) => rooms.includes(r.번호) && r.종류 !== "발코니"), B = T.방.filter((r) => balc.includes(r.번호) && r.종류 === "발코니");
  if (R.length !== new Set(rooms).size || B.length !== new Set(balc).size) return null;
  return { 방넓이: add(R), 발코니넓이: add(B), 넓이합: add([...R, ...B]) };
}
const NOTE = "넓이는 벽 안쪽 기준이며 현장 실측과 다를 수 있습니다. 전용면적은 건축물대장 기준입니다.";

export async function handle(req, { rpc, picture, secret, sites, now = Date.now }) {
  const q = new URL(req.url).searchParams, m = q.get("m") || "", origin = req.headers.get("origin") || "", at = now(), int = (v) => /^\d{1,4}$/.test(String(v ?? "")) ? Number(v) : null;
  const H = { "Content-Type": "application/json; charset=utf-8", Vary: "Origin", "Cache-Control": "no-store", "X-Robots-Tag": "noindex" };
  const out = (st, o, more = {}) => new Response(JSON.stringify(o), { status: st, headers: { ...H, ...more } });
  const pre = () => new Response(null, { status: 204, headers: { ...H, "Access-Control-Allow-Methods": "GET, POST", "Access-Control-Allow-Headers": "content-type, x-jj-ticket", "Access-Control-Max-Age": "86400" } });
  const bad = (r) => r.st === 429 ? out(429, { 오류: "너무 많이 열었습니다. 잠시 뒤 다시 열어 주세요." }, { "Retry-After": String(r.retry) }) : out(r.st, { 오류: { 400: "요청 모양이 다릅니다", 401: "표가 없거나 지났습니다", 403: "쓸 수 없는 열쇠이거나 계약에 없는 자료입니다", 404: "없는 단지이거나 주택형입니다" }[r.st] || "잠시 뒤 다시" });
  if (req.method !== "GET" && req.method !== "POST" && req.method !== "OPTIONS") return out(405, { 오류: "GET 과 POST 만 됩니다" });
  const ip = req.headers.get("cf-connecting-ip") || (req.headers.get("x-forwarded-for") ?? "").split(",").pop().trim() || "없음", day = new Date(at + 9 * 3600e3).toISOString().slice(0, 10), who = hex(await mac(secret, "날|" + day + "|" + ip)).slice(0, 24);   // 주소 원문은 남기지 않는다
  let b = {}; if (req.method === "POST") { try { const t = await req.text(); if (t.length > 4000) throw 0; b = JSON.parse(t); } catch { b = null; } if (!b || typeof b !== "object") return out(400, { 오류: "요청 모양이 다릅니다" }); }
  try {
    const c = q.get("c") || String(b.c || ""), i = int(q.get("i") ?? b.i), code = /^A\d{5,12}$/.test(c), ask = (cust, kh, tier) => rpc("jj_cust_read", { p_cust: cust, p_kh: kh, p_tier: tier, p_code: c, p_ord: i, p_q: (q.get("q") || "").slice(0, 60), p_iph: who, p_origin: origin });
    const apt = (r) => ({ 단지: r.단지, 주소: r.주소, 지번: r.지번 }), typ = (r) => ({ 이름: r.이름, 전용: r.전용, 표기: "전용 " + Number(r.전용).toFixed(2) + "㎡", 평: r.평, 등급: r.등급, 등급사유: r.등급사유 });
    const count = (cust, uid, person, via, R, B, m2) => rpc("jj_cust_done", { p_cust: cust, p_uid: uid, p_who: person, p_via: via, p_code: c, p_ord: i, p_rooms: R, p_balc: B, p_m2: m2, p_origin: origin });

    const sk = req.headers.get("x-jj-key");
    if (sk) {   // ② 고객사 서버
      if (origin) return out(403, { 오류: "이 열쇠는 서버에서만 씁니다. 홈페이지에는 홈페이지 열쇠를 붙이세요" });
      if (!["find", "types", "rooms", "qty", "coords"].includes(m) || (m !== "find" && !code) || (["qty", "coords"].includes(m) && i == null)) return bad({ st: 400 });
      const h = int(q.get("h")) ?? 2300, ref = (q.get("ref") || "").slice(0, 60); if (h < 2000 || h > 3500) return bad({ st: 400 });
      const r = await ask(null, await sha(sk), m); if (r.st !== 200) return bad(r);
      if (m === "find") return out(200, { 목록: r.목록, 비슷: r.비슷 });
      if (m === "types" || m === "rooms") return out(200, { ...apt(r), 주택형: r.주택형, 안내: NOTE });
      const p = await unz(r.z), more = m === "qty" ? (() => { const v = Qty.calc(p, h); return { 천장: h, 공정: v.공정.map((g) => ({ 이름: g.이름, 줄: g.줄.map((x) => ({ 품목: x.n, 수량: x.q, 단위: x.u, 계산: x.f })) })), 합계: v.합계 }; })()
        : { 한점_mm: p.mmpp, 방: p.rooms.map((x) => ({ 이름: x.name, 종류: x.kind, 넓이: x.area, 좌표: x.pts })), 창: p.창, 문: p.문 };
      const d = await count(r.고객사, crypto.randomUUID(), ref ? "의뢰|" + ref : "서버", m, null, null, null); if (d.st !== 200) return bad(d);   // 값을 다 만든 뒤에 센다 — 실패한 것은 세지 않는다
      return out(200, { ...apt(r), i, ...typ(r), ...more, 번호: d.번호, 인정: d.인정, 까닭: d.까닭, 안내: NOTE });
    }

    if (m === "open") {   // ① 고객사 홈페이지에서 직접 부른다 → 브라우저가 붙인 출처가 곧 고객사 주소
      if (req.method === "OPTIONS") { H["Access-Control-Allow-Origin"] = origin || "null"; return pre(); }
      if (req.method !== "POST") return bad({ st: 400 });
      const r = await rpc("jj_cust_open", { p_kh: await sha(String(b.열쇠 || "")), p_origin: origin, p_iph: who });
      if (r.st === 429) { H["Access-Control-Allow-Origin"] = origin || "null"; return bad(r); }
      if (r.st !== 200) return out(403, { 오류: "등록되지 않은 열쇠나 홈페이지입니다" });
      H["Access-Control-Allow-Origin"] = origin; return out(200, { 표: await makeTicket(secret, { k: r.고객사, o: origin, e: Math.floor(at / 1000) + TICKET_SEC, t: r.시험 ? 1 : 0 }), 초: TICKET_SEC });
    }
    if (!sites.has(origin)) return out(403, { 오류: "허용되지 않은 출처" });
    H["Access-Control-Allow-Origin"] = origin; if (req.method === "OPTIONS") return pre();
    const t = await readTicket(secret, req.headers.get("x-jj-ticket"), at); if (!t) return bad({ st: 401 });
    const read = (tier) => rpc("jj_cust_read", { p_cust: t.k, p_kh: null, p_tier: tier, p_code: c, p_ord: i, p_q: (q.get("q") || "").slice(0, 60), p_iph: who, p_origin: t.o });
    if (m === "me") return out(200, { 출처: t.o, 시험: !!t.t });
    if (m === "find") { const r = await read("find"); return r.st !== 200 ? bad(r) : out(200, { 목록: r.목록.map((x) => ({ c: x.c, 이름: x.이름, 주소: x.주소, 주택형: x.주택형 })), 비슷: r.비슷 }); }
    if (!code) return bad({ st: 404 });
    if (m === "types") { const r = await read("types"); return r.st !== 200 ? bad(r) : out(200, { ...apt(r), 주택형: r.주택형 }); }
    if (i == null) return bad({ st: 404 });
    if (m === "plan") { const r = await read("plan"); if (r.st !== 200) return bad(r); const [e, img] = await Promise.all([unz(r.z), picture(c + "_" + i + ".png")]); return out(200, { ...typ(r), ...e, 그림값: img }); }
    if (m === "done" && req.method === "POST") {
      const ids = (a) => Array.isArray(a) && a.length <= 60 && a.every(Number.isInteger) ? a : null, R = ids(b.방), B = ids(b.발코니), ok = /^[0-9a-f-]{16,40}$/i;
      if (!R || !B || !ok.test(b.확정 || "") || !ok.test(b.방문자 || "")) return bad({ st: 400 });
      const r = await read("done"); if (r.st !== 200) return bad(r); const S = total(await unz(r.z), R, B); if (!S || !(S.넓이합 > 0)) return out(400, { 오류: "고른 방이 없습니다" });
      const d = await count(t.k, b.확정, b.방문자, "화면", R, B, S.넓이합); return d.st !== 200 ? bad(d) : out(200, { 번호: d.번호, 인정: d.인정, 까닭: d.까닭, ...S });
    }
    return bad({ st: 400 });
  } catch (e) { console.error("고객사 통로 실패", m, String(e).slice(0, 200)); return out(503, { 오류: "잠시 뒤 다시" }); }
}
