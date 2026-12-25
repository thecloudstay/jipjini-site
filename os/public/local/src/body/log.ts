// 아주 작은 로그 — 파일로만 쓴다(창 없는 서비스라 콘솔에 찍지 않는다, 설계 6.1).
import * as fs from "node:fs";
import * as path from "node:path";
import { PATHS } from "./config";

export function log(line: string): void {
  try {
    fs.mkdirSync(PATHS.logsDir, { recursive: true });
    const file = path.join(PATHS.logsDir, `body-${new Date().toISOString().slice(0, 10)}.log`);
    fs.appendFileSync(file, `${new Date().toISOString()} ${line}\n`);
  } catch {
    // 로그조차 못 쓰면 조용히 넘어간다(서비스 멈춤 방지).
  }
}
