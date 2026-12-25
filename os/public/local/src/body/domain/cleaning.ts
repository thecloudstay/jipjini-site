// 청소 상태(설계 4.1 화면 6). 한 번 누르면 다음 상태로 돈다. 올리는 열은 unit_id·state 뿐.
import { tx } from "../db/db";
import { setCleaningInternal } from "./booking";

// 상태 순환. 'blocked' 는 순환에 끼우지 않고 따로 지정한다.
const CYCLE = ["dirty", "cleaning", "clean", "inspect"] as const;
export type CleanState = "dirty" | "cleaning" | "clean" | "inspect" | "blocked";

export function nextState(cur: CleanState | null): CleanState {
  if (cur === null || cur === "blocked") return "dirty";
  const i = CYCLE.indexOf(cur as (typeof CYCLE)[number]);
  return CYCLE[(i + 1) % CYCLE.length]!;
}

// 한 번 눌러 다음 상태로.
export function advance(unitId: string, actor: string): CleanState {
  return tx((db) => {
    const row = db.prepare("select state from cleaning where unit_id=?").get(unitId) as { state: CleanState } | undefined;
    const to = nextState(row?.state ?? null);
    setCleaningInternal(db, unitId, to, actor);
    return to;
  });
}

// 특정 상태로(예: 'blocked').
export function setState(unitId: string, state: CleanState, actor: string): void {
  tx((db) => setCleaningInternal(db, unitId, state, actor));
}
