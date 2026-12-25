// 자가 점검 고리(설계 6.5) + 자가 발전 모델(대표 필수 지시: 매일 스스로 점검→고침→2주 검증·되돌림).
// 여기서는 "점검(측정)"과 "판별(2주 비교)"을 한다. 실제 "고침·교체"는 갱신기(updater)가 맡는다.
import { getDb, nowIso } from "../db/db";
import { APP_VERSION } from "../config";
import * as outbox from "../domain/outbox";

export interface Health {
  app_version: string; svc_body: boolean; svc_updater: boolean; disk_free_mb: number | null;
  pending: number; rejected: number; feed_error: number; feed_held: number;
  backup_ok: boolean; verify_ok: boolean;
}

// 매일(또는 수시) 건강 숫자를 모아 기록하고 돌려준다. 상태 숫자는 worker 가 push 에 싣는다.
export function collectHealth(updaterAlive: boolean, diskFreeMb: number | null): Health {
  const db = getDb();
  const p = outbox.pendingStats(db);
  const r = outbox.rejectedStats(db);
  const feedError = (db.prepare("select count(*) c from ical_feed where deleted_at is null and state='error'").get() as { c: number }).c;
  const feedHeld = (db.prepare("select count(*) c from ical_feed where deleted_at is null and state='held'").get() as { c: number }).c;
  const backupOk = Boolean(db.prepare("select value from setting where key='backup.ok_at'").get());
  const verifyOk = Boolean(db.prepare("select value from setting where key='sync.last_verify_ok_at'").get());
  const h: Health = {
    app_version: APP_VERSION, svc_body: true, svc_updater: updaterAlive, disk_free_mb: diskFreeMb,
    pending: p.pending_count, rejected: r.rejected_count, feed_error: feedError, feed_held: feedHeld,
    backup_ok: backupOk, verify_ok: verifyOk,
  };
  db.prepare(
    `insert into health_log(at, app_version, svc_body, svc_updater, disk_free_mb, pending, rejected, feed_error, feed_held, backup_ok, verify_ok)
     values (?,?,?,?,?,?,?,?,?,?,?)`,
  ).run(nowIso(), h.app_version, 1, updaterAlive ? 1 : 0, diskFreeMb, h.pending, h.rejected, feedError, feedHeld, backupOk ? 1 : 0, verifyOk ? 1 : 0);
  return h;
}

// 자가 발전 판별(설계 6.5 마지막 줄): 갱신 뒤 2주 동안 되돌림·오류를 이전 판과 비교해 나빠졌으면 "그 판을 내린다".
// 반환이 shouldRollback=true 면 갱신기가 이전 판으로 되돌린다.
export function evaluateVersion(): { app_version: string; shouldRollback: boolean; reason?: string } {
  const db = getDb();
  const cur = db.prepare("select * from version_health where app_version=?").get(APP_VERSION) as
    { app_version: string; started_at: string; rollbacks: number; errors: number } | undefined;
  if (!cur) {
    db.prepare("insert into version_health(app_version, started_at) values (?,?)").run(APP_VERSION, nowIso());
    return { app_version: APP_VERSION, shouldRollback: false };
  }
  // 2주가 지나기 전엔 판별만 쌓고 되돌리지 않는다.
  const twoWeeks = 14 * 86400_000;
  const prev = db.prepare("select * from version_health where app_version <> ? order by started_at desc limit 1").get(APP_VERSION) as
    { rollbacks: number; errors: number } | undefined;
  if (!prev) return { app_version: APP_VERSION, shouldRollback: false };
  const worse = cur.rollbacks > prev.rollbacks || cur.errors > prev.errors * 1.5 + 1;
  if (worse && Date.now() - Date.parse(cur.started_at) <= twoWeeks) {
    return { app_version: APP_VERSION, shouldRollback: true, reason: `rollbacks ${cur.rollbacks}/${prev.rollbacks}, errors ${cur.errors}/${prev.errors}` };
  }
  return { app_version: APP_VERSION, shouldRollback: false };
}

// 오류·되돌림 집계 올리기(갱신기·일꾼이 부른다).
export function bumpVersionError(): void {
  const db = getDb();
  db.prepare("insert into version_health(app_version, started_at, errors) values (?,?,1) on conflict(app_version) do update set errors=errors+1")
    .run(APP_VERSION, nowIso());
}
export function bumpVersionRollback(): void {
  const db = getDb();
  db.prepare("insert into version_health(app_version, started_at, rollbacks) values (?,?,1) on conflict(app_version) do update set rollbacks=rollbacks+1")
    .run(APP_VERSION, nowIso());
}
