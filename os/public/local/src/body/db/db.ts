// 에스큐라이트 연결 + 스키마 적용 + 자료 구조 올림. 본체 전체가 이 한 연결을 쓴다.
import Database from "better-sqlite3";
import * as fs from "node:fs";
import * as path from "node:path";
import { PATHS } from "../config";
import { runMigrations } from "./migrations";

export type DB = Database.Database;

let db: DB | null = null;

// 연결을 연다. 폴더가 없으면 만들고 스키마를 적용한다.
export function openDb(file: string = PATHS.dbFile): DB {
  if (db) return db;
  fs.mkdirSync(path.dirname(file), { recursive: true });
  const conn = new Database(file);
  conn.pragma("journal_mode = WAL");
  conn.pragma("foreign_keys = ON");
  conn.pragma("busy_timeout = 5000");
  applySchema(conn);
  runMigrations(conn);
  db = conn;
  return conn;
}

export function getDb(): DB {
  if (!db) return openDb();
  return db;
}

export function closeDb(): void {
  if (db) {
    db.close();
    db = null;
  }
}

// schema.sql 을 읽어 적용(create table if not exists 라 여러 번 돌려도 안전).
function applySchema(conn: DB): void {
  const sqlPath = path.join(__dirname, "schema.sql");
  const sql = fs.readFileSync(sqlPath, "utf8");
  conn.exec(sql);
}

// 현재 UTC 시각 ISO 문자열(모든 *_at 열의 형식).
export function nowIso(): string {
  return new Date().toISOString();
}

// 한 거래로 묶어 돌린다. 쓰기와 outbox 적재가 항상 같은 거래 안에서 일어나게 한다(설계 2.5 조건 1).
export function tx<T>(fn: (conn: DB) => T): T {
  const conn = getDb();
  const run = conn.transaction(fn);
  return run(conn);
}
