// 동기화 일꾼 — 대기열을 올리고(push), 계정 목록을 맞추고(pull_control), 새벽 대조(verify)·재동기화를 돈다.
// 감사 v2.1 반영: 순번은 로컬 단조 증가만, 거절행 격리 표시, epoch 불일치 시 재동기화 상태 전이.
// ★ 라이브 금지: client.isConfigured() 가 false 면 네트워크를 쓰지 않고 대기열에 쌓기만 한다.
import type { DB } from "../db/db";
import { nowIso } from "../db/db";
import { SYNC, APP_VERSION } from "../config";
import { SyncClient, type VerifyUnit } from "./client";
import { SyncState, type SiteState } from "./state";
import * as outbox from "../domain/outbox";
import { buildRowData, assertNoPii, type WireRow, type StatusNumbers } from "./wire";
import { fingerprint, type BlockRange } from "../domain/digest";
import { todayInTz } from "../domain/time";
import * as fs from "node:fs";
import { PATHS } from "../config";

export class SyncWorker {
  private client: SyncClient;
  private backoffMs = SYNC.retryStartMs;
  private verifyFailStreak = 0;
  private timer: NodeJS.Timeout | null = null;

  constructor(private db: DB) {
    this.client = new SyncClient(db);
  }

  // 주기적으로 돈다. 올릴 것이 없어도 생존 신호로 빈 묶음을 보낸다(설계 2.5 조건 4).
  start(): void {
    const tick = async () => {
      try {
        await this.pushOnce();
        this.backoffMs = SYNC.retryStartMs; // 성공하면 간격을 되돌린다
      } catch {
        this.backoffMs = Math.min(this.backoffMs * 2, SYNC.retryMaxMs); // 통신·서버 오류는 거절이 아니다 — 간격을 늘려 다시
      }
      this.timer = setTimeout(tick, this.nextDelay());
    };
    this.timer = setTimeout(tick, 0);
  }

  stop(): void { if (this.timer) clearTimeout(this.timer); this.timer = null; }

  private nextDelay(): number {
    // 올릴 것이 있으면 짧게, 없으면 생존 신호 주기. 오류 뒤에는 백오프.
    const pending = outbox.pendingStats(this.db).pending_count;
    if (this.backoffMs > SYNC.retryStartMs) return this.backoffMs;
    return pending > 0 ? SYNC.gatherMs : SYNC.heartbeatMs;
  }

  // 상태 숫자 묶음(폰 상태 줄·내보내기 판정 근거).
  private statusNumbers(): StatusNumbers {
    const p = outbox.pendingStats(this.db);
    const r = outbox.rejectedStats(this.db);
    let diskFree: number | null = null;
    try { const st = fs.statfsSync(PATHS.root); diskFree = Math.floor((st.bavail * st.bsize) / (1024 * 1024)); } catch { /* 플랫폼 미지원 시 생략 */ }
    const feedFail = (this.db.prepare("select coalesce(sum(case when state='error' then 1 else 0 end),0) as c from ical_feed where deleted_at is null").get() as { c: number }).c;
    return {
      pending_count: p.pending_count,
      oldest_pending_sec: p.oldest_pending_sec,
      rejected_count: r.rejected_count,
      rejected_booking: r.rejected_booking,
      disk_free_mb: diskFree,
      feed_fail_count: feedFail,
      backup_ok_at: SyncState.backupOk(this.db),
      app_version: APP_VERSION,
    };
  }

  // 한 번 올린다. 결과를 반영한다.
  async pushOnce(): Promise<{ skipped?: boolean; applied?: number; stale?: number; rejected?: number }> {
    if (!this.client.isConfigured()) return { skipped: true }; // 대표 계정 받기 전: 대기열에 쌓기만

    const pending = outbox.collect(this.db, SYNC.batchMaxRows);
    const rows: WireRow[] = [];
    for (const p of pending) {
      const d = buildRowData(this.db, p.table_name, p.row_id);
      if (!d) { outbox.clearUpTo(this.db, p.table_name, p.row_id, p.seq); continue; } // 사라진 행은 대기열에서 뺀다
      rows.push({ t: p.table_name, seq: p.seq, op: "upsert", d });
    }
    assertNoPii(this.db, rows); // 손님 글자 0건 확인(설계 2.4 셋째 방어)

    const epoch = SyncState.epoch(this.db);
    const res = await this.client.push(epoch, this.statusNumbers(), rows);

    if (!res.ok) {
      switch (res.why) {
        case "epoch_mismatch":
        case "epoch_bumped":
          if (typeof res.epoch === "number") SyncState.setEpoch(this.db, res.epoch);
          SyncState.setSiteState(this.db, "resyncing");
          await this.fullResync();
          return { skipped: false };
        case "site_closed":
          SyncState.setSiteState(this.db, "suspended");
          return { skipped: false };
        case "rate_limited":
        case "too_large":
          throw new Error(res.why); // 일시 오류로 취급 — 대기열 유지, 백오프
        default:
          throw new Error(res.why ?? "push_failed"); // not_device 등도 재시도(재짝짓기 전까지)
      }
    }

    // 성공: applied 는 결과에 없다 → 대기열에서 뺀다. stale 도 성공. rejected 는 격리.
    const bySeq = new Map(pending.map((p) => [p.seq, p]));
    const handled = new Set<number>();
    for (const r of res.results ?? []) {
      const p = bySeq.get(r.seq);
      if (!p) continue;
      handled.add(r.seq);
      if (r.r === "stale") outbox.clearUpTo(this.db, p.table_name, p.row_id, p.seq);
      else outbox.quarantine(this.db, p, r.why ?? "rejected");
    }
    for (const p of pending) {
      if (!handled.has(p.seq)) outbox.clearUpTo(this.db, p.table_name, p.row_id, p.seq); // applied
    }

    SyncState.setLastPushOk(this.db);
    if (typeof res.site_state === "string") SyncState.setSiteState(this.db, res.site_state as SiteState);
    if (typeof res.member_version === "number" && res.member_version !== SyncState.memberVersion(this.db)) {
      await this.pullControlNow();
    }
    return { skipped: false, applied: res.counts?.applied, stale: res.counts?.stale, rejected: res.counts?.rejected };
  }

  // 계정 목록을 받아 로컬 사본을 맞춘다. 지워진 계정의 세션은 http 서버가 다음 요청에서 끊는다.
  async pullControlNow(): Promise<void> {
    if (!this.client.isConfigured()) return;
    const res = await this.client.pullControl();
    if (!res.ok) return;
    if (typeof res.member_version === "number") SyncState.setMemberVersion(this.db, res.member_version);
    if (typeof res.site_state === "string") SyncState.setSiteState(this.db, res.site_state as SiteState);
    const members = res.members ?? [];
    const keep = new Set(members.map((m) => m.user_id));
    const run = this.db.transaction(() => {
      for (const m of members) {
        this.db.prepare(
          `insert into local_account(user_id, login_id, role) values (?,?,?)
             on conflict(user_id) do update set login_id=excluded.login_id, role=excluded.role`,
        ).run(m.user_id, m.login_id, m.role);
      }
      // 더는 없는 계정은 지운다(권한 회수 반영, 설계 3.6). 오프라인 해시도 함께 사라진다.
      for (const a of this.db.prepare("select user_id from local_account").all() as Array<{ user_id: string }>) {
        if (!keep.has(a.user_id)) this.db.prepare("delete from local_account where user_id=?").run(a.user_id);
      }
    });
    run();
  }

  // 새벽 대조(설계 2.5 새벽 대조). 객실별 막힌 밤 지문을 서버와 비교. 다르면 재동기화.
  async verifyNow(): Promise<{ ok: boolean }> {
    if (!this.client.isConfigured()) return { ok: true };
    const s = this.db.prepare("select timezone from site limit 1").get() as { timezone: string } | undefined;
    const tz = s?.timezone ?? "Asia/Seoul";
    const today = todayInTz(tz);
    const units = this.db.prepare("select id from unit where deleted_at is null").all() as Array<{ id: string }>;
    const payload: VerifyUnit[] = [];
    for (const u of units) {
      const ranges = this.liveRangesForBlockUnit(u.id);
      const fp = fingerprint(ranges, today);
      payload.push({ unit_id: u.id, nights: fp.nights, digest: fp.digest });
    }
    const res = await this.client.verify(payload);
    if (res.ok) {
      this.verifyFailStreak = 0;
      SyncState.setLastVerifyOk(this.db);
      return { ok: true };
    }
    // 불일치 → uncertain + 재동기화. 두 번 연속 실패면 멈추고 알림.
    SyncState.setSiteState(this.db, "uncertain");
    this.verifyFailStreak += 1;
    if (this.verifyFailStreak >= 2) {
      this.db.prepare("insert into audit(actor, action, detail, at) values (?,?,?,?)")
        .run("system", "verify_stuck", "사본 불일치 — 지원 필요", nowIso());
      return { ok: false };
    }
    await this.fullResync();
    return this.verifyNow();
  }

  // 그 "막는 방"을 막는 살아 있는 예약(출처 둘 다)의 범위 — 서버 verify 와 같은 대상.
  private liveRangesForBlockUnit(unitId: string): BlockRange[] {
    return this.db.prepare(
      `select block_from, block_to from reservation
        where coalesce(unit_id, hold_unit_id) = ?
          and deleted_at is null and status in ('held','confirmed','checked_in')`,
    ).all(unitId) as BlockRange[];
  }

  // 전체 다시 올리기(설계 6.4 재동기화). 세대 올림 → 전부 다시 큐 → 올림 → 옛 세대 지움 → 대조.
  async fullResync(): Promise<void> {
    if (!this.client.isConfigured()) return;
    const begin = await this.client.beginResync();
    if (!begin.ok || typeof begin.epoch !== "number") return;
    SyncState.setEpoch(this.db, begin.epoch);
    SyncState.setSiteState(this.db, "resyncing");

    // 살아 있는 로컬 전부를 대기열에 다시 넣는다(site → unit → booking → cleaning).
    const run = this.db.transaction(() => {
      const s = this.db.prepare("select id from site limit 1").get() as { id: string } | undefined;
      if (s) outbox.enqueue(this.db, "site", s.id);
      for (const u of this.db.prepare("select id from unit").all() as Array<{ id: string }>) outbox.enqueue(this.db, "unit", u.id);
      for (const b of this.db.prepare("select id from reservation where deleted_at is null").all() as Array<{ id: string }>) outbox.enqueue(this.db, "booking", b.id);
      for (const c of this.db.prepare("select unit_id from cleaning").all() as Array<{ unit_id: string }>) outbox.enqueue(this.db, "cleaning", c.unit_id);
    });
    run();

    // 다 올라갈 때까지 반복(상한 안에서). 너무 오래 끌지 않게 묶음 수를 제한한다.
    for (let i = 0; i < 1000; i++) {
      const left = outbox.pendingStats(this.db).pending_count;
      if (left === 0) break;
      await this.pushOnce();
    }
    const fin = await this.client.finishResync();
    if (fin.ok) SyncState.setSiteState(this.db, "active");
  }
}
