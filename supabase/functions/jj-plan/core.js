// 평형 자료 읽기 — 단지 하나씩, 화면에 필요한 값만. GET ?m=list|rooms|view|qty|draw|cad&c=단지번호[&i=평형순번][&near=84][&h=2300]
//   제한·기록은 데이터베이스 함수 jj_plan_read 가 한 번에 한다. 여기서는 출처를 보고, 받은 값을 줄여서 내준다.
import { Shape, Style, Qty } from "./deps.js";
const SITES = new Set(["https://jipjini.com", "https://www.jipjini.com"]);
const okOrigin = (o) => SITES.has(o) || /^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/.test(o);
const TIER = { list: "list", rooms: "rooms", view: "view", qty: "view", draw: "view", cad: "cad" };

export async function hashIp(ip, secret) {   // 주소 원문은 남기지 않는다. 날마다 달라져 여러 날을 이어 볼 수도 없다
  const day = new Date(Date.now() + 9 * 3600e3).toISOString().slice(0, 10), te = new TextEncoder();
  const k = await crypto.subtle.importKey("raw", te.encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  return Array.from(new Uint8Array(await crypto.subtle.sign("HMAC", k, te.encode(day + "|" + ip)))).slice(0, 12).map((b) => b.toString(16).padStart(2, "0")).join("");
}
export async function handle(req, { rpc, secret }) {
  const origin = req.headers.get("origin") ?? "", ok = okOrigin(origin);
  const H = { "Content-Type": "application/json; charset=utf-8", Vary: "Origin", "X-Robots-Tag": "noindex", ...(ok ? { "Access-Control-Allow-Origin": origin } : {}) };
  const out = (st, o, more = {}) => new Response(JSON.stringify(o), { status: st, headers: { ...H, "Cache-Control": "no-store", ...more } });
  if (!ok) return out(403, { 오류: "허용되지 않은 출처" });
  if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: { ...H, "Access-Control-Allow-Methods": "GET", "Access-Control-Max-Age": "86400" } });
  if (req.method !== "GET") return out(405, { 오류: "읽기만 됩니다" });
  const q = new URL(req.url).searchParams, m = q.get("m") ?? "", c = q.get("c") ?? "", int = (k) => /^\d{1,4}$/.test(q.get(k) ?? "") ? Number(q.get(k)) : null;
  const i = int("i"), near = int("near"), h = int("h") ?? 2300;
  if (!TIER[m] || !/^A\d{5,12}$/.test(c) || h < 2000 || h > 3500 || (m !== "list" && m !== "rooms" && m !== "view" && i == null)) return out(400, { 오류: "요청 모양이 다릅니다" });
  // cf-connecting-ip 는 앞단이 덮어쓴다. 없으면 앞단이 맨 뒤에 붙인 값(앞쪽 값은 부르는 사람이 지어낼 수 있다)
  const ip = req.headers.get("cf-connecting-ip") || (req.headers.get("x-forwarded-for") ?? "").split(",").pop().trim() || "없음";
  let r; try { r = await rpc("jj_plan_read", { p_tier: TIER[m], p_code: c, p_ord: i, p_near: near, p_iph: await hashIp(ip, secret), p_origin: origin }); }
  catch (e) { console.error("읽기 실패", String(e).slice(0, 200)); return out(503, { 오류: "잠시 뒤 다시" }); }
  if (r.st === 429) return out(429, { 오류: "너무 많이 열었습니다. 잠시 뒤 다시 열어 주세요." }, { "Retry-After": String(r.retry) });
  if (r.st !== 200) return out(r.st, { 오류: "없는 단지" });
  const heads = r.평형.map(Shape.head), base = { 단지: r.단지, 평형: heads };
  const body = m === "list" ? base : m === "rooms" ? { 단지: r.단지, 평형: r.평형.map((t, k) => ({ ...heads[k], plan: { rooms: Shape.rooms(t.plan) } })) }
    : m === "view" ? { ...base, i: r.i, plan: Shape.view(r.plan) } : m === "qty" ? { i: r.i, ...Shape.qty(r.plan, h, Style, Qty) }
    : m === "draw" ? { i: r.i, svg: Shape.draw(r.plan, Style) } : { ...base, i: r.i, plan: r.plan };
  return out(200, body, { "Cache-Control": "private, max-age=3600" });
}
