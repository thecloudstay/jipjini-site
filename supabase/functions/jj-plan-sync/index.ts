// 저장소 → 슈퍼베이스 평형 자료 맞추기. tools/plans_sync.mjs 만 부른다. 확인은 둘 중 하나:
//   ① 깃허브 작업(plans-sync.yml)이 그 실행에만 받는 신분증(OIDC) — 우리 저장소·본 가지·그 작업인지 본다. 열쇠를 저장소에 두지 않는다
//   ② 올리기 열쇠(x-jj-sync) — 대표 컴퓨터나 처음 한 번 올릴 때. 지문만 plans_priv.sync_key 에 있다
import { createRemoteJWKSet, jwtVerify } from "npm:jose@5.9.6";
const URL_ = Deno.env.get("SUPABASE_URL")!, KEY = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;
const JWKS = createRemoteJWKSet(new URL("https://token.actions.githubusercontent.com/.well-known/jwks")), REPO = "thecloudstay/jipjini-site";
const json = (st: number, o: unknown) => new Response(JSON.stringify(o), { status: st, headers: { "Content-Type": "application/json; charset=utf-8" } });
const auth: Record<string, string> = { apikey: KEY, ...(KEY.startsWith("eyJ") ? { Authorization: `Bearer ${KEY}` } : {}) };
const rpc = async (fn: string, args: unknown) => {
  const r = await fetch(`${URL_}/rest/v1/rpc/${fn}`, { method: "POST", headers: { ...auth, "Content-Type": "application/json" }, body: JSON.stringify(args) });
  if (!r.ok) throw new Error(`${fn} ${r.status} ${(await r.text()).slice(0, 200)}`);
  const t = await r.text(); return t ? JSON.parse(t) : null;
};
const hex = async (s: string) => Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s)))).map((b) => b.toString(16).padStart(2, "0")).join("");
async function allowed(req: Request) {
  const k = req.headers.get("x-jj-sync"); if (k) return /^[0-9a-f]{64}$/.test(k) && await rpc("jj_plan_sync_ok", { p_kh: await hex(k) }) === true;
  try {
    const { payload: p } = await jwtVerify((req.headers.get("authorization") ?? "").replace(/^Bearer /, ""), JWKS, { issuer: "https://token.actions.githubusercontent.com", audience: "jj-plan-sync" });
    return p.repository === REPO && p.ref === "refs/heads/main" && p.workflow_ref === `${REPO}/.github/workflows/plans-sync.yml@refs/heads/main`;
  } catch { return false; }
}
async function pic(name: string, b64: string, type: string, bucket: string) {
  const r = await fetch(`${URL_}/storage/v1/object/${bucket}/${encodeURIComponent(name)}`, { method: "POST", headers: { ...auth, "Content-Type": type, "x-upsert": "true" }, body: Uint8Array.from(atob(b64), (c) => c.charCodeAt(0)) });
  if (!r.ok) throw new Error(`그림 ${name} ${r.status} ${(await r.text()).slice(0, 100)}`); await r.body?.cancel();
}
Deno.serve(async (req) => {
  try { if (!await allowed(req)) return json(401, { 오류: "신분 확인 실패" }); } catch { return json(503, { 오류: "잠시 뒤 다시" }); }
  try {
    const b = await req.json(), L = (b.목록 ?? []).slice(0, 60);
    if (b.할일 === "지문") return json(200, await rpc("jj_plan_hashes", { p_emb: !!b.끼워넣기 }));
    if (b.할일 === "넣기") return json(200, { 평형: await rpc("jj_plan_put", { p_list: L }) });
    if (b.할일 === "빼기") return json(200, { 뺌: await rpc("jj_plan_del", { p_codes: b.단지 }) });
    if (b.할일 === "끼워넣기") {   // 그림을 먼저 창고에 넣고, 다 들어간 뒤 표에 적는다(그림 없는 줄이 생기지 않게)
      if (L.some((x: { c: string; i: number }) => !/^A\d{5,12}$/.test(x.c) || !Number.isInteger(x.i))) return json(400, { 오류: "이름" });
      for (let k = 0; k < L.length; k += 10) await Promise.all(L.slice(k, k + 10).map((x: { c: string; i: number; png: string }) => pic(`${x.c}_${x.i}.png`, x.png, "image/png", "plans")));
      return json(200, { 평형: await rpc("jj_plan_put_emb", { p_list: L.map(({ png: _, ...x }: { png: string }) => x) }) });
    }
    if (b.할일 === "캐드") { for (const x of L) { if (!/^A\d{6,12}_[^\/\\?#]{1,40}\.(dwg|dxf)$/i.test(x.f)) return json(400, { 오류: "이름" }); await pic(x.f, x.b, "application/octet-stream", "cad"); } return json(200, { 파일: L.length }); }
    if (b.할일 === "적기") { if (!["품질", "sojt"].includes(b.k)) return json(400, { 오류: "이름" }); await rpc("jj_plan_note", { p_k: b.k, p_v: b.v }); return json(200, { 적음: b.k }); }
    if (b.할일 === "주소") return json(200, await rpc("jj_plan_addr", {}));
    return json(400, { 오류: "할일을 모름" });
  } catch (e) { return json(500, { 오류: String(e).slice(0, 300) }); }
});
