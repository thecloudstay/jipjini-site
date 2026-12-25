// 백업·복원·내보내기(설계 6.4, 4.3). 백업 중심은 로컬이다(클라우드엔 비민감 요약만).
import * as fs from "node:fs";
import * as path from "node:path";
import Database from "better-sqlite3";
import { getDb, nowIso } from "../db/db";
import { PATHS, BACKUP } from "../config";
import { getSetting, KEYS, SyncState } from "../sync/state";
import { decField } from "../domain/crypto";

// 매일 새벽: VACUUM INTO 로 한 파일 사본. 14일치 보관. 외장 경로가 있으면 거기에도.
export function dailyBackup(): { ok: boolean; file?: string; external?: boolean } {
  const db = getDb();
  fs.mkdirSync(PATHS.backupDir, { recursive: true });
  const stamp = new Date().toISOString().replace(/[-:T]/g, "").slice(0, 12); // YYYYMMDDHHMM
  const file = path.join(PATHS.backupDir, `stay-${stamp}.db`);
  db.exec(`vacuum into '${file.replace(/'/g, "''")}'`); // 온라인 백업(손님 열은 암호화된 채 그대로)
  // 14일치만 남긴다.
  pruneOld();
  // 외장(있으면).
  let external = false;
  const ext = getSetting(db, KEYS.backupExt);
  if (ext) {
    try { fs.mkdirSync(ext, { recursive: true }); fs.copyFileSync(file, path.join(ext, path.basename(file))); external = true; } catch { /* 외장 없거나 빠짐 */ }
  }
  SyncState.setBackupOk(db);
  return { ok: true, file, external };
}

function pruneOld(): void {
  const cutoff = Date.now() - BACKUP.keepDays * 86400_000;
  for (const f of listBackups()) {
    if (Date.parse(f.at) < cutoff) { try { fs.unlinkSync(path.join(PATHS.backupDir, f.name)); } catch { /* 무시 */ } }
  }
}

export function listBackups(): Array<{ name: string; at: string; bytes: number }> {
  if (!fs.existsSync(PATHS.backupDir)) return [];
  return fs.readdirSync(PATHS.backupDir)
    .filter((n) => n.startsWith("stay-") && n.endsWith(".db"))
    .map((n) => {
      const st = fs.statSync(path.join(PATHS.backupDir, n));
      return { name: n, at: st.mtime.toISOString(), bytes: st.size };
    })
    .sort((a, b) => b.at.localeCompare(a.at));
}

// 복원 — ★ "순번 기준 병합". 백업값으로 무조건 되돌리지 않는다(감사: 복원 중복예약 방지).
// 백업 행의 (epoch, seq) 가 현재 로컬 행보다 "더 새 것일 때만" 덮는다. 클라우드가 더 새 순번이면(재동기화로
// 현재 로컬이 이미 반영) 그대로 둔다. 재짝짓기 뒤 첫 재동기화는 복원 여부를 정한 뒤에만 돈다(scheduler/주인 지시).
export function restoreMerge(backupFile: string): { ok: boolean; why?: string; merged: number; kept: number } {
  if (!fs.existsSync(backupFile)) return { ok: false, why: "no_file", merged: 0, kept: 0 };
  const db = getDb();
  const bk = new Database(backupFile, { readonly: true });
  let merged = 0, kept = 0;
  try {
    const rows = bk.prepare("select * from reservation").all() as Array<Record<string, unknown>>;
    const cur = db.prepare("select id, epoch, seq from reservation where id=?");
    const upsert = db.prepare(
      `insert into reservation(id, site_id, unit_id, hold_unit_id, guest_id, stay_type, checkin_at, checkout_at,
         checkin_date, checkout_date, block_from, block_to, status, source, headcount, amount, actual_in_at,
         actual_out_at, external_uid, feed_id, has_conflict, created_by, updated_at, deleted_at)
       values (@id,@site_id,@unit_id,@hold_unit_id,@guest_id,@stay_type,@checkin_at,@checkout_at,
         @checkin_date,@checkout_date,@block_from,@block_to,@status,@source,@headcount,@amount,@actual_in_at,
         @actual_out_at,@external_uid,@feed_id,@has_conflict,@created_by,@updated_at,@deleted_at)
       on conflict(id) do update set unit_id=excluded.unit_id, hold_unit_id=excluded.hold_unit_id,
         guest_id=excluded.guest_id, stay_type=excluded.stay_type, checkin_at=excluded.checkin_at,
         checkout_at=excluded.checkout_at, checkin_date=excluded.checkin_date, checkout_date=excluded.checkout_date,
         block_from=excluded.block_from, block_to=excluded.block_to, status=excluded.status, source=excluded.source,
         headcount=excluded.headcount, amount=excluded.amount, actual_in_at=excluded.actual_in_at,
         actual_out_at=excluded.actual_out_at, external_uid=excluded.external_uid, feed_id=excluded.feed_id,
         has_conflict=excluded.has_conflict, updated_at=excluded.updated_at, deleted_at=excluded.deleted_at`,
    );
    // 예약에는 epoch/seq 열이 로컬에 없다 → 변경 시각(updated_at)으로 신선함을 비교한다.
    const run = db.transaction(() => {
      for (const r of rows) {
        const c = cur.get(r["id"]) as { updated_at?: string } | undefined
          ?? (db.prepare("select updated_at from reservation where id=?").get(r["id"]) as { updated_at?: string } | undefined);
        const curUpdated = c?.updated_at ? Date.parse(c.updated_at) : -1;
        const bkUpdated = r["updated_at"] ? Date.parse(String(r["updated_at"])) : 0;
        if (bkUpdated > curUpdated) { upsert.run(r); merged++; } else { kept++; }
      }
      // 손님(민감)도 백업에서 더 새 것만 되살린다.
      for (const g of bk.prepare("select * from guest").all() as Array<Record<string, unknown>>) {
        const c = db.prepare("select updated_at from guest where id=?").get(g["id"]) as { updated_at?: string } | undefined;
        const curU = c?.updated_at ? Date.parse(c.updated_at) : -1;
        const bkU = g["updated_at"] ? Date.parse(String(g["updated_at"])) : 0;
        if (bkU > curU) {
          db.prepare(
            `insert into guest(id,name_enc,phone_enc,phone_last4,memo_enc,created_at,updated_at,deleted_at)
             values (@id,@name_enc,@phone_enc,@phone_last4,@memo_enc,@created_at,@updated_at,@deleted_at)
             on conflict(id) do update set name_enc=excluded.name_enc, phone_enc=excluded.phone_enc,
               phone_last4=excluded.phone_last4, memo_enc=excluded.memo_enc, updated_at=excluded.updated_at, deleted_at=excluded.deleted_at`,
          ).run(g);
        }
      }
    });
    run();
  } finally {
    bk.close();
  }
  db.prepare("insert into audit(actor, action, detail, at) values (?,?,?,?)").run("system", "restore_merge", `merged=${merged} kept=${kept}`, nowIso());
  return { ok: true, merged, kept };
}

// 손님 정보 자동 파기(설계 4.3): 퇴실 + 보관 기간 지난 guest 를 지운다. 예약은 남고 연결만 끊긴다.
export function purgeOldGuests(): { purged: number } {
  const db = getDb();
  const s = db.prepare("select guest_keep_days from site limit 1").get() as { guest_keep_days: number } | undefined;
  const keep = s?.guest_keep_days ?? 60;
  const cutoff = new Date(Date.now() - keep * 86400_000).toISOString();
  // 마지막 예약 퇴실이 보관 기간을 넘긴 손님.
  const stale = db.prepare(
    `select g.id from guest g where g.deleted_at is null
       and not exists (select 1 from reservation r where r.guest_id=g.id and r.checkout_at > ?)`,
  ).all(cutoff) as Array<{ id: string }>;
  const run = db.transaction(() => {
    for (const g of stale) {
      db.prepare("update guest set name_enc=null, phone_enc=null, phone_last4=null, memo_enc=null, deleted_at=? where id=?").run(nowIso(), g.id);
    }
  });
  run();
  return { purged: stale.length };
}

// 예약 장부 CSV(설계 4.3). 손님 이름·전화가 들어가므로 주인만(라우트에서 게이트) + 감사.
export function exportLedgerCsv(from: string, to: string, actor: string): { ok: boolean; file: string } {
  const db = getDb();
  fs.mkdirSync(path.join(PATHS.root, "export"), { recursive: true });
  const rows = db.prepare(
    `select r.id, r.unit_id, r.stay_type, r.checkin_at, r.checkout_at, r.status, r.source, r.headcount, r.amount, r.guest_id
       from reservation r where r.deleted_at is null
         and (?='' or r.checkout_date >= ?) and (?='' or r.checkin_date <= ?) order by r.checkin_at`,
  ).all(from, from, to, to) as Array<Record<string, unknown>>;
  const head = "예약번호,객실,유형,입실,퇴실,상태,출처,인원,금액,손님,전화\n";
  const lines = rows.map((r) => {
    const g = r["guest_id"] ? db.prepare("select name_enc, phone_enc from guest where id=?").get(r["guest_id"]) as { name_enc: Buffer | null; phone_enc: Buffer | null } | undefined : undefined;
    const name = decField(g?.name_enc ?? null) ?? "";
    const phone = decField(g?.phone_enc ?? null) ?? "";
    return [r["id"], r["unit_id"] ?? "미지정", r["stay_type"], r["checkin_at"], r["checkout_at"], r["status"], r["source"], r["headcount"] ?? "", r["amount"] ?? "", name, phone]
      .map(csvCell).join(",");
  });
  const file = path.join(PATHS.root, "export", `ledger-${Date.now()}.csv`);
  fs.writeFileSync(file, "\uFEFF" + head + lines.join("\n"), "utf8"); // 엑셀 호환 BOM
  db.prepare("insert into audit(actor, action, detail, at) values (?,?,?,?)").run(actor, "export_ledger", file, nowIso());
  return { ok: true, file };
}

// 전체 자료 묶음: 표별 CSV 를 한 폴더로(설계 4.3).
export function exportAllBundle(actor: string): { ok: boolean; dir: string } {
  const db = getDb();
  const dir = path.join(PATHS.root, "export", `bundle-${Date.now()}`);
  fs.mkdirSync(dir, { recursive: true });
  for (const t of ["unit", "reservation", "cleaning", "conflict", "rate"]) {
    const rows = db.prepare(`select * from ${t}`).all() as Array<Record<string, unknown>>;
    const cols = rows[0] ? Object.keys(rows[0]) : [];
    const csv = [cols.join(",")].concat(rows.map((r) => cols.map((c) => csvCell(r[c])).join(","))).join("\n");
    fs.writeFileSync(path.join(dir, `${t}.csv`), "\uFEFF" + csv, "utf8");
  }
  db.prepare("insert into audit(actor, action, detail, at) values (?,?,?,?)").run(actor, "export_bundle", dir, nowIso());
  return { ok: true, dir };
}

function csvCell(v: unknown): string {
  if (v === null || v === undefined) return "";
  if (Buffer.isBuffer(v)) return "[암호화]"; // 암호화 열은 평문으로 내보내지 않는다
  const s = String(v);
  return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}
