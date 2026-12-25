// setting 표의 동기화 상태값(설계 2.2 "setting 에는 세대 번호, 계정 목록 판 번호, 숙소 상태 사본, 마지막 올리기 성공 시각").
import type { DB } from "../db/db";
import { nowIso } from "../db/db";

export type SiteState = "setup" | "active" | "resyncing" | "uncertain" | "suspended";

const K = {
  epoch: "sync.epoch",
  memberVersion: "sync.member_version",
  siteState: "sync.site_state",
  lastPushOk: "sync.last_push_ok_at",
  lastVerifyOk: "sync.last_verify_ok_at",
  backupOk: "backup.ok_at",
  backupExt: "backup.ext_path",
  recoverySet: "setup.recovery_set",
  deviceToken: "pair.device_refresh_token", // 윈도우 자료 보호로 감싸 저장(여기엔 감싼 값)
  supabaseUrl: "cloud.url",
  publishableKey: "cloud.publishable_key",
};

export function getSetting(db: DB, key: string): string | null {
  const row = db.prepare("select value from setting where key = ?").get(key) as { value: string | null } | undefined;
  return row ? row.value : null;
}

export function setSetting(db: DB, key: string, value: string | null): void {
  db.prepare(
    "insert into setting(key, value, updated_at) values (?,?,?) on conflict(key) do update set value=excluded.value, updated_at=excluded.updated_at",
  ).run(key, value, nowIso());
}

export const SyncState = {
  epoch(db: DB): number { return Number(getSetting(db, K.epoch) ?? "0"); },
  setEpoch(db: DB, v: number): void { setSetting(db, K.epoch, String(v)); },
  memberVersion(db: DB): number { return Number(getSetting(db, K.memberVersion) ?? "0"); },
  setMemberVersion(db: DB, v: number): void { setSetting(db, K.memberVersion, String(v)); },
  siteState(db: DB): SiteState { return (getSetting(db, K.siteState) ?? "setup") as SiteState; },
  setSiteState(db: DB, v: SiteState): void { setSetting(db, K.siteState, v); },
  lastPushOk(db: DB): string | null { return getSetting(db, K.lastPushOk); },
  setLastPushOk(db: DB): void { setSetting(db, K.lastPushOk, nowIso()); },
  lastVerifyOk(db: DB): string | null { return getSetting(db, K.lastVerifyOk); },
  setLastVerifyOk(db: DB): void { setSetting(db, K.lastVerifyOk, nowIso()); },
  backupOk(db: DB): string | null { return getSetting(db, K.backupOk); },
  setBackupOk(db: DB): void { setSetting(db, K.backupOk, nowIso()); },
};

export const KEYS = K;
