// 올릴 변경분 대기열(설계 2.5). 쓰기와 "같은 거래 안에서" enqueue 한다(db.tx 로 감싸 호출).
// 감사 v2.1: seq 는 로컬에서 단조 증가로만. 되감기 금지. 거절 행은 격리 표로 옮겨 표시한다.
import type { DB } from "../db/db";
import { nowIso } from "../db/db";
import type { WireTable } from "../sync/wire";

// 쓰기 거래 안에서 부른다. 같은 (table,row)가 또 쌓여도 올릴 때 가장 큰 seq 하나만 집계한다.
export function enqueue(db: DB, table: WireTable, rowId: string): void {
  db.prepare("insert into outbox(table_name, row_id, queued_at) values (?,?,?)").run(table, rowId, nowIso());
}

export interface PendingRow {
  seq: number;        // 그 (table,row)의 가장 큰 seq
  table_name: WireTable;
  row_id: string;
  queued_at: string;
}

// 올릴 후보를 seq 오름차순으로. (table,row)마다 최신 seq 만. 묶음 순서는 site→unit→booking→cleaning.
export function collect(db: DB, limit: number): PendingRow[] {
  const rows = db.prepare(
    `select max(seq) as seq, table_name, row_id, max(queued_at) as queued_at
       from outbox
      group by table_name, row_id
      order by
        case table_name when 'site' then 0 when 'unit' then 1 when 'booking' then 2 when 'cleaning' then 3 else 4 end,
        seq asc
      limit ?`,
  ).all(limit) as PendingRow[];
  return rows;
}

// 성공(applied/stale)한 행을 대기열에서 뺀다 — 그 (table,row)의 pushedSeq 이하 항목만.
// pushedSeq 보다 뒤에 또 쌓인 변경(더 큰 seq)은 남겨 다음에 올린다.
export function clearUpTo(db: DB, table: WireTable, rowId: string, pushedSeq: number): void {
  db.prepare("delete from outbox where table_name = ? and row_id = ? and seq <= ?").run(table, rowId, pushedSeq);
}

// 거절 행을 격리로 옮긴다(대기열에서 빼 뒤 행이 막히지 않게, 설계 2.5 조건 3).
export function quarantine(db: DB, row: PendingRow, reason: string): void {
  const run = db.transaction(() => {
    db.prepare(
      "insert or replace into outbox_rejected(seq, table_name, row_id, reason, rejected_at) values (?,?,?,?,?)",
    ).run(row.seq, row.table_name, row.row_id, reason, nowIso());
    db.prepare("delete from outbox where table_name = ? and row_id = ? and seq <= ?").run(row.table_name, row.row_id, row.seq);
  });
  run();
}

// 폰 상태 줄·내보내기 판정에 싣는 밀림 숫자(설계 2.5 조건 4).
export function pendingStats(db: DB): { pending_count: number; oldest_pending_sec: number } {
  const row = db.prepare(
    `select count(distinct table_name || ':' || row_id) as c, min(queued_at) as oldest from outbox`,
  ).get() as { c: number; oldest: string | null };
  const oldestSec = row.oldest ? Math.max(0, Math.floor((Date.now() - Date.parse(row.oldest)) / 1000)) : 0;
  return { pending_count: row.c, oldest_pending_sec: oldestSec };
}

// 격리 숫자(그중 예약 행 수는 내보내기 판정에 쓴다).
export function rejectedStats(db: DB): { rejected_count: number; rejected_booking: number } {
  const total = db.prepare("select count(*) as c from outbox_rejected where resolved_at is null").get() as { c: number };
  const booking = db.prepare("select count(*) as c from outbox_rejected where resolved_at is null and table_name = 'booking'").get() as { c: number };
  return { rejected_count: total.c, rejected_booking: booking.c };
}
