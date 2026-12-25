// 로컬 화면 서버(설계 3.6). 127.0.0.1 만 듣는다. Host·Origin 검사, 세션 쿠키(HttpOnly·SameSite=Strict·12시간),
// 쓰기 요청 위조 방지 토큰(CSRF). 들어오는 연결은 같은 컴퓨터의 브라우저뿐이다.
import * as http from "node:http";
import { HTTP } from "../config";
import { getDb } from "../db/db";
import { getSession, type Session } from "./auth";
import { serveStatic } from "./static";
import { handleApi } from "./routes";
import type { SyncWorker } from "../sync/worker";

export interface Ctx {
  worker: SyncWorker;
}

export function startServer(ctx: Ctx): http.Server {
  const server = http.createServer((req, res) => void handle(req, res, ctx));
  server.listen(HTTP.port, HTTP.host, () => {
    // 창 없이 도는 서비스라 화면에 찍지 않는다. 기록은 로그 파일로(index.ts).
  });
  return server;
}

function parseCookies(header: string | undefined): Record<string, string> {
  const out: Record<string, string> = {};
  if (!header) return out;
  for (const part of header.split(";")) {
    const i = part.indexOf("=");
    if (i > 0) out[part.slice(0, i).trim()] = decodeURIComponent(part.slice(i + 1).trim());
  }
  return out;
}

// Host·Origin 이 로컬 주소인지(요청 위조 방지, 설계 3.6).
function localOrigin(req: http.IncomingMessage): boolean {
  const host = (req.headers["host"] ?? "").toString();
  const okHost = host.startsWith("127.0.0.1") || host.startsWith("localhost");
  const origin = (req.headers["origin"] ?? "").toString();
  if (origin && !/^https?:\/\/(127\.0\.0\.1|localhost)(:\d+)?$/.test(origin)) return false;
  return okHost;
}

async function handle(req: http.IncomingMessage, res: http.ServerResponse, ctx: Ctx): Promise<void> {
  try {
    if (!localOrigin(req)) { res.writeHead(403).end("forbidden"); return; }
    const url = new URL(req.url ?? "/", `http://${req.headers["host"]}`);
    const cookies = parseCookies(req.headers["cookie"]);
    const session = getSession(cookies["sid"]);

    if (url.pathname.startsWith("/api/")) {
      // 쓰기(POST)에는 위조 방지 토큰 필수. 로그인·오프라인 로그인은 세션 전이라 예외(아래 routes 에서 처리).
      const body = await readBody(req);
      await handleApi(req, res, { url, session, body, cookies, worker: ctx.worker, setSession });
      return;
    }
    // 정적 화면
    if (!serveStatic(url.pathname, res)) { res.writeHead(404).end("not found"); }
  } catch {
    if (!res.headersSent) res.writeHead(500, { "Content-Type": "application/json" });
    res.end(JSON.stringify({ ok: false, why: "server_error" }));
  }
}

function setSession(res: http.ServerResponse, s: Session | null): void {
  if (s) {
    res.setHeader("Set-Cookie", `sid=${s.token}; HttpOnly; SameSite=Strict; Path=/; Max-Age=${HTTP.sessionHours * 3600}`);
  } else {
    res.setHeader("Set-Cookie", "sid=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0");
  }
}

function readBody(req: http.IncomingMessage): Promise<unknown> {
  return new Promise((resolve) => {
    const chunks: Buffer[] = [];
    let size = 0;
    req.on("data", (c: Buffer) => { size += c.length; if (size <= 2_000_000) chunks.push(c); });
    req.on("end", () => {
      if (chunks.length === 0) return resolve({});
      try { resolve(JSON.parse(Buffer.concat(chunks).toString("utf8"))); } catch { resolve({}); }
    });
    req.on("error", () => resolve({}));
  });
}

// db 는 routes 에서 getDb() 로 가져온다.
export { getDb };
