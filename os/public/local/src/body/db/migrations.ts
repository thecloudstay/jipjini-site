// 자료 구조 올림 — "앞으로만" 간다(설계 6.3). 한 판에서는 열 추가만, 삭제·이름바꿈은 다음 판으로.
// schema.sql 이 최신 모양을 만들고, 여기서는 과거 판에서 올라온 컴퓨터만 보완한다.
import type { Database } from "better-sqlite3";

// 현재 코드가 기대하는 자료 구조 판 번호. 열을 더하면 1 올리고 아래 steps 에 한 줄 더한다.
const TARGET = 1;

type Step = { to: number; apply: (db: Database) => void };

// 각 단계는 "열 추가"처럼 되돌릴 필요 없는 전진만 담는다.
const steps: Step[] = [
  // 예시(다음 판에서 열을 더할 때 쓰는 자리):
  // { to: 2, apply: (db) => { db.exec("alter table unit add column note text"); } },
];

export function runMigrations(db: Database): void {
  db.exec("create table if not exists schema_version (version integer not null)");
  const row = db.prepare("select version from schema_version limit 1").get() as { version: number } | undefined;
  let cur = row?.version ?? 0;
  if (row === undefined) {
    // 새로 깐 컴퓨터: schema.sql 이 이미 최신이므로 TARGET 으로 바로 표시한다.
    db.prepare("insert into schema_version(version) values (?)").run(TARGET);
    return;
  }
  for (const step of steps) {
    if (step.to > cur) {
      const run = db.transaction(() => {
        step.apply(db);
        db.prepare("update schema_version set version = ?").run(step.to);
      });
      run();
      cur = step.to;
    }
  }
}
