// 막힌 밤 집합의 지문(sha256) — 새벽 대조(sync.verify)에 쓴다.
// 반드시 서버 계산과 "같은 방식"이어야 한다(0002_sync_functions.sql sync.verify):
//   · 범위: 오늘 ~ (각 예약 block_to-1). block_to-1 >= 오늘 인 예약만.
//   · 살아 있는 예약(held/confirmed/checked_in, 지움 없음, 출처 둘 다)의 밤을 모아 중복 제거·오름차순 정렬.
//   · 'YYYY-MM-DD' 를 쉼표로 이어 UTF-8 로 sha256, 16진.
import * as crypto from "node:crypto";
import { addDays, daysBetween } from "./time";

export interface BlockRange {
  block_from: string; // YYYY-MM-DD
  block_to: string;   // YYYY-MM-DD (끝 미포함)
}

// 한 객실의 막힌 밤 집합(오늘 이후)을 만든다. 서버 generate_series(greatest(from,today), to-1) 와 같다.
export function blockedNights(ranges: BlockRange[], today: string): string[] {
  const set = new Set<string>();
  for (const r of ranges) {
    // 마지막 밤 = block_to - 1. 그게 오늘보다 이르면 통째로 건너뛴다(서버 조건).
    const lastNight = addDays(r.block_to, -1);
    if (daysBetween(lastNight, today) < 0) continue;
    // 시작 = max(block_from, today)
    const start = daysBetween(r.block_from, today) >= 0 ? r.block_from : today;
    for (let d = start; daysBetween(lastNight, d) >= 0; d = addDays(d, 1)) {
      set.add(d);
    }
  }
  return Array.from(set).sort();
}

// 집합 → 지문. 서버와 글자까지 같아야 한다.
export function digestOf(nights: string[]): string {
  const s = nights.join(",");
  return crypto.createHash("sha256").update(Buffer.from(s, "utf8")).digest("hex");
}

// 편의: 범위 목록으로 {nights, digest} 한 번에.
export function fingerprint(ranges: BlockRange[], today: string): { nights: number; digest: string } {
  const nights = blockedNights(ranges, today);
  return { nights: nights.length, digest: digestOf(nights) };
}
