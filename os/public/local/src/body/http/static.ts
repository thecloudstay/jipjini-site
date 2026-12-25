// 화면(정적 파일) 서빙. 화면 10개는 프로그램 폴더의 ui/ 에 깔린다(config.uiDir).
import * as fs from "node:fs";
import * as path from "node:path";
import type { ServerResponse } from "node:http";
import { uiDir } from "../config";

const TYPES: Record<string, string> = {
  ".html": "text/html; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".svg": "image/svg+xml",
  ".ico": "image/x-icon",
  ".json": "application/json; charset=utf-8",
};

// 경로 넘나들기(..) 막고 ui 폴더 안의 파일만 준다.
export function serveStatic(urlPath: string, res: ServerResponse): boolean {
  const root = uiDir();
  let rel = urlPath === "/" ? "/index.html" : urlPath;
  rel = rel.split("?")[0] ?? rel;
  const target = path.normalize(path.join(root, rel));
  if (!target.startsWith(path.normalize(root))) { res.writeHead(403).end(); return true; }
  if (!fs.existsSync(target) || !fs.statSync(target).isFile()) return false;
  const type = TYPES[path.extname(target).toLowerCase()] ?? "application/octet-stream";
  res.writeHead(200, {
    "Content-Type": type,
    "X-Content-Type-Options": "nosniff",
    "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:",
    "Referrer-Policy": "no-referrer",
  });
  fs.createReadStream(target).pipe(res);
  return true;
}
