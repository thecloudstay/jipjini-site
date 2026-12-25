// 본체(StayLocal) 진입점. 윈도우 서비스로 돌되 창은 뜨지 않는다(WinSW 가 콘솔 없이 띄운다, install/ 참고).
// 여는 것: 에스큐라이트 → 동기화 일꾼 → 일꾼 스케줄러 → 로컬 화면 서버(127.0.0.1).
import { openDb, closeDb } from "./db/db";
import { SyncWorker } from "./sync/worker";
import { Scheduler } from "./jobs/scheduler";
import { startServer } from "./http/server";
import { log } from "./log";
import { HTTP } from "./config";

function main(): void {
  log("본체 시작");
  const db = openDb();
  const worker = new SyncWorker(db);
  const scheduler = new Scheduler(worker);
  const server = startServer({ worker });

  worker.start();
  scheduler.start();
  log(`화면 서버 127.0.0.1:${HTTP.port} 대기`);

  const shutdown = (sig: string) => {
    log(`종료 신호 ${sig}`);
    try { scheduler.stop(); } catch { /* 무시 */ }
    try { worker.stop(); } catch { /* 무시 */ }
    try { server.close(); } catch { /* 무시 */ }
    try { closeDb(); } catch { /* 무시 */ }
    process.exit(0);
  };
  process.on("SIGINT", () => shutdown("SIGINT"));
  process.on("SIGTERM", () => shutdown("SIGTERM"));
  process.on("uncaughtException", (e) => { log(`예외: ${String(e)}`); });
  process.on("unhandledRejection", (e) => { log(`거부: ${String(e)}`); });
}

main();
