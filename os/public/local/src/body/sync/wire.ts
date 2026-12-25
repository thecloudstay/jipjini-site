// 올리는 열 "허용 목록" + 묶음(wire) 빌더.
// 경계 1겹(설계 2.4): 표마다 올릴 열 상수를 둔다. 손님 이름·전화·메모·금액·정원·시각은 들어오지 못한다.
// 서버 app.apply_row 의 허용 목록과 "정확히" 맞춘다(0002_sync_functions.sql).
import type { DB } from "../db/db";
import { decField } from "../domain/crypto";

// 서버 apply_row 가 받는 표와 열(그 밖은 unknown_field 로 거절됨).
export const ALLOWED: Record<string, string[]> = {
  site: ["name", "timezone"],
  unit: ["id", "name", "sort_order", "active", "deleted_at"],
  booking: [
    "id", "unit_id", "block_unit_id", "stay_type", "checkin_at", "checkout_at",
    "block_from", "block_to", "status", "source", "has_conflict", "deleted_at",
  ],
  cleaning: ["unit_id", "state"],
};

// 올리는 wire 표 이름(로컬 reservation → 서버 booking). conflict 는 올리지 않는다(has_conflict 로만, 설계 2.4).
export type WireTable = "site" | "unit" | "booking" | "cleaning";

export interface WireRow {
  t: WireTable;
  seq: number;
  op: "upsert";
  d: Record<string, unknown>;
}

// 상태 숫자(설계 2.5 조건 4). 글자 값은 app_version 20자뿐.
export interface StatusNumbers {
  pending_count: number;
  oldest_pending_sec: number;
  rejected_count: number;
  rejected_booking: number;
  disk_free_mb: number | null;
  feed_fail_count: number;
  backup_ok_at: string | null;
  app_version: string;
}

// 허용 목록만 남기고 나머지는 버린다(둘째 방어: 받는 쪽에도 자리가 없다).
function pick(table: WireTable, src: Record<string, unknown>): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  for (const k of ALLOWED[table]!) {
    if (src[k] !== undefined) out[k] = src[k];
  }
  return out;
}

// 로컬 행 한 개 → wire d. "막는 방"(block_unit_id)은 coalesce(unit_id, hold_unit_id).
export function buildRowData(db: DB, table: WireTable, rowId: string): Record<string, unknown> | null {
  if (table === "site") {
    const s = db.prepare("select name, timezone from site where id = ?").get(rowId) as { name: string; timezone: string } | undefined;
    return s ? pick("site", s) : null;
  }
  if (table === "unit") {
    const u = db.prepare("select id, name, sort_order, active, deleted_at from unit where id = ?").get(rowId) as Record<string, unknown> | undefined;
    if (!u) return null;
    return pick("unit", { ...u, active: Boolean(u["active"]) });
  }
  if (table === "cleaning") {
    const c = db.prepare("select unit_id, state from cleaning where unit_id = ?").get(rowId) as Record<string, unknown> | undefined;
    return c ? pick("cleaning", c) : null;
  }
  // booking (로컬 reservation)
  const r = db.prepare(
    `select id, unit_id, hold_unit_id, stay_type, checkin_at, checkout_at,
            block_from, block_to, status, source, has_conflict, deleted_at
       from reservation where id = ?`,
  ).get(rowId) as Record<string, unknown> | undefined;
  if (!r) return null;
  const blockUnit = (r["unit_id"] as string | null) ?? (r["hold_unit_id"] as string | null);
  const d: Record<string, unknown> = {
    id: r["id"],
    unit_id: r["unit_id"] ?? null,
    block_unit_id: blockUnit,
    stay_type: r["stay_type"],
    checkin_at: r["checkin_at"],
    checkout_at: r["checkout_at"],
    block_from: r["block_from"],
    block_to: r["block_to"],
    status: r["status"],
    source: r["source"],
    has_conflict: Boolean(r["has_conflict"]),
    deleted_at: r["deleted_at"] ?? null,
  };
  return pick("booking", d);
}

// 손님 글자가 올라가지 않는지 점검(설계 2.4 셋째 방어). 묶음 전체를 훑어 손님 이름·전화 글자가 있으면 던진다.
// 갱신·시험 때마다 돈다. guest 행의 복호화 값과 대조한다.
export function assertNoPii(db: DB, rows: WireRow[]): void {
  const payload = JSON.stringify(rows);
  const guests = db.prepare("select name_enc, phone_enc, memo_enc from guest where deleted_at is null").all() as
    Array<{ name_enc: Buffer | null; phone_enc: Buffer | null; memo_enc: Buffer | null }>;
  for (const g of guests) {
    for (const blob of [g.name_enc, g.phone_enc, g.memo_enc]) {
      const v = decField(blob);
      if (v && v.length >= 2 && payload.includes(v)) {
        throw new Error("PII_LEAK_DETECTED");
      }
    }
  }
}
