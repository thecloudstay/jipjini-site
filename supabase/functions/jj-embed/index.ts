// 집지니 고객사 통로. 본문은 core.js. 로그인 없이 부르는 공개 함수라 verify_jwt=false — 열쇠·출처·제한은 안에서 본다.
import { handle } from "./core.js";
const URL_ = Deno.env.get("SUPABASE_URL")!, KEY = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!, auth: Record<string, string> = { apikey: KEY, ...(KEY.startsWith("eyJ") ? { Authorization: `Bearer ${KEY}` } : {}) };
const rpc = async (fn: string, args: unknown) => {
  const r = await fetch(`${URL_}/rest/v1/rpc/${fn}`, { method: "POST", headers: { ...auth, "Content-Type": "application/json" }, body: JSON.stringify(args) });
  if (!r.ok) throw new Error(`${fn} ${r.status}`); return await r.json();
};
const picture = async (name: string) => {
  const r = await fetch(`${URL_}/storage/v1/object/plans/${name}`, { headers: auth }); if (!r.ok) throw new Error(`그림 ${r.status}`);
  const b = new Uint8Array(await r.arrayBuffer()); let s = ""; for (let i = 0; i < b.length; i += 8192) s += String.fromCharCode(...b.subarray(i, i + 8192)); return btoa(s);
};
const sites = new Set(["https://jipjini.com", "https://www.jipjini.com"]);
Deno.serve((req) => handle(req, { rpc, picture, secret: KEY, sites }));
