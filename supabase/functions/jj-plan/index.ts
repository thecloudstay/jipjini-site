// 집지니 평형 자료 읽기 함수. 본문은 core.js. 로그인 없이 부르는 공개 함수라 verify_jwt=false — 출처·호출 제한은 안에서 본다.
import { handle } from "./core.js";
const URL_ = Deno.env.get("SUPABASE_URL")!, KEY = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;
const rpc = async (fn: string, args: unknown) => {
  const r = await fetch(`${URL_}/rest/v1/rpc/${fn}`, { method: "POST", headers: { apikey: KEY, ...(KEY.startsWith("eyJ") ? { Authorization: `Bearer ${KEY}` } : {}), "Content-Type": "application/json" }, body: JSON.stringify(args) });
  if (!r.ok) throw new Error(`${fn} ${r.status}`);
  return await r.json();
};
Deno.serve((req) => handle(req, { rpc, secret: KEY }));
