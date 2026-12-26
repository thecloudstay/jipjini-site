// 저장소 → 슈퍼베이스 평형 자료 맞추기. 깃허브 작업(.github/workflows/plans-sync.yml)만 부를 수 있다.
//   열쇠를 저장소에 두지 않는다: 깃허브가 그 실행에만 내주는 신분증(OIDC)을 받아 우리 저장소·본 가지·그 작업인지 확인한다.
import { createRemoteJWKSet, jwtVerify } from "npm:jose@5.9.6";
const URL_ = Deno.env.get("SUPABASE_URL")!, KEY = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;
const JWKS = createRemoteJWKSet(new URL("https://token.actions.githubusercontent.com/.well-known/jwks"));
const REPO = "thecloudstay/jipjini-site";
const json = (st: number, o: unknown) => new Response(JSON.stringify(o), { status: st, headers: { "Content-Type": "application/json; charset=utf-8" } });
const rpc = async (fn: string, args: unknown) => {
  const r = await fetch(`${URL_}/rest/v1/rpc/${fn}`, { method: "POST", headers: { apikey: KEY, Authorization: `Bearer ${KEY}`, "Content-Type": "application/json" }, body: JSON.stringify(args) });
  if (!r.ok) throw new Error(`${fn} ${r.status} ${(await r.text()).slice(0, 200)}`);
  return await r.json();
};
Deno.serve(async (req) => {
  try {
    const { payload: p } = await jwtVerify((req.headers.get("authorization") ?? "").replace(/^Bearer /, ""), JWKS, { issuer: "https://token.actions.githubusercontent.com", audience: "jj-plan-sync" });
    if (p.repository !== REPO || p.ref !== "refs/heads/main" || p.workflow_ref !== `${REPO}/.github/workflows/plans-sync.yml@refs/heads/main`) throw new Error("다른 작업");
  } catch { return json(401, { 오류: "신분 확인 실패" }); }
  try {
    const b = await req.json();
    if (b.할일 === "지문") return json(200, await rpc("jj_plan_hashes", {}));
    if (b.할일 === "빼기") return json(200, { 뺌: await rpc("jj_plan_del", { p_codes: b.단지 }) });
    if (b.할일 === "넣기") { let n = 0; for (const x of (b.목록 ?? []).slice(0, 40)) n += await rpc("jj_plan_put", { p_code: x.c, p_h: x.h, p_doc: x.d }); return json(200, { 평형: n }); }
    return json(400, { 오류: "할일을 모름" });
  } catch (e) { return json(500, { 오류: String(e).slice(0, 300) }); }
});
