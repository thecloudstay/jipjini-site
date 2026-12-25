// 일꾼 스케줄러 — 달력 가져오기(주기), 새벽 작업(대조·백업·손님 파기), 매일 건강 점검.
// 새벽 시각은 숙소마다 흩는다(설계 2.5·6.5). 1분마다 깨어 할 일을 본다. 창은 뜨지 않는다.
import { getDb, nowIso } from "../db/db";
import { ICAL } from "../config";
import type { SyncWorker } from "../sync/worker";
import { importOnce, setSiteTzCache } from "../ical/import";
import { dailyBackup, purgeOldGuests } from "./backup";
import { collectHealth } from "./selfcheck";
import { todayInTz } from "../domain/time";
import * as fs from "node:fs";
import { PATHS } from "../config";

export class Scheduler {
  private timer: NodeJS.Timeout | null = null;
  private lastDawnDate = "";
  private feedNext = new Map<string, number>(); // feedId → 다음 가져오기 시각(ms)
  private dawnHour: number;

  constructor(private worker: SyncWorker) {
    // 숙소마다 다른 새벽 시각(3~5시 사이). 숙소 id 해시로 흩는다.
    this.dawnHour = 3; // 기본. init 에서 숙소 id 로 흩음
  }

  start(): void {
    this.init();
    this.timer = setInterval(() => void this.tick().catch(() => { /* 오류는 다음 분에 다시 */ }), 60_000);
    void this.tick();
  }
  stop(): void { if (this.timer) clearInterval(this.timer); this.timer = null; }

  private init(): void {
    const db = getDb();
    const s = db.prepare("select id, timezone from site limit 1").get() as { id: string; timezone: string } | undefined;
    if (s) {
      setSiteTzCache(s.timezone);
      // id 해시 → 3,4,5시 중 하나 + 분 흩기(여기선 시만)
      let h = 0; for (const c of s.id) h = (h * 31 + c.charCodeAt(0)) >>> 0;
      this.dawnHour = 3 + (h % 3);
    }
  }

  private async tick(): Promise<void> {
    const db = getDb();
    const s = db.prepare("select id, timezone from site limit 1").get() as { id: string; timezone: string } | undefined;
    if (!s) return; // 처음 설정 전

    // 1) 달력 가져오기 — 주기 지난 주소만.
    const feeds = db.prepare("select id, state, fail_count from ical_feed where deleted_at is null and state in ('ok','held','error')").all() as Array<{ id: string; state: string; fail_count: number }>;
    const now = Date.now();
    for (const f of feeds) {
      const due = this.feedNext.get(f.id) ?? 0;
      if (now < due) continue;
      await importOnce(db, f.id);
      // 실패가 쌓이면 간격을 2배로(최대 6시간), 아니면 기본 주기.
      const interval = f.fail_count > 0 ? Math.min(ICAL.pollDefaultMs * 2 ** f.fail_count, ICAL.failBackoffMaxMs) : ICAL.pollDefaultMs;
      this.feedNext.set(f.id, now + Math.max(ICAL.pollMinMs, interval));
    }

    // 2) 새벽 작업 — 숙소 날짜가 바뀌고 새벽 시각에 들어서면 하루 한 번.
    const today = todayInTz(s.timezone);
    const hourNow = Number(new Intl.DateTimeFormat("en-GB", { timeZone: s.timezone, hour: "2-digit", hour12: false }).format(new Date()));
    if (today !== this.lastDawnDate && hourNow >= this.dawnHour) {
      this.lastDawnDate = today;
      await this.runDawn();
    }
  }

  private async runDawn(): Promise<void> {
    const db = getDb();
    try { dailyBackup(); } catch { /* 백업 실패는 건강 숫자에 잡힘 */ }
    try { purgeOldGuests(); } catch { /* 무시 */ }
    try { await this.worker.verifyNow(); } catch { /* 불일치는 worker 가 재동기화 */ }
    let diskFree: number | null = null;
    try { const st = fs.statfsSync(PATHS.root); diskFree = Math.floor((st.bavail * st.bsize) / (1024 * 1024)); } catch { /* 미지원 */ }
    collectHealth(true, diskFree);
    db.prepare("insert into audit(actor, action, detail, at) values (?,?,?,?)").run("system", "dawn_jobs", nowIso(), nowIso());
  }
}
