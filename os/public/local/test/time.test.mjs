// 막힌 밤 계산(설계 2.6 표의 네 경우). 빌드 뒤 dist 에서 불러 돈다: npm run build && node --test test/
import { test } from "node:test";
import assert from "node:assert/strict";
import { computeBlockRange } from "../dist/body/domain/time.js";

// 숙소: 입실 15:00, 퇴실 11:00, Asia/Seoul(+09, 서머타임 없음). KST→UTC 로 바꿔 넣는다.
const TZ = "Asia/Seoul", CI = "15:00", CO = "11:00";

test("① 25일 15시 → 27일 11시 숙박 → 막는 밤 25,26", () => {
  const r = computeBlockRange("2026-01-25T06:00:00Z", "2026-01-27T02:00:00Z", TZ, CI, CO);
  assert.equal(r.block_from, "2026-01-25");
  assert.equal(r.block_to, "2026-01-27"); // 끝 미포함 → 25,26
});

test("② 25일 13시 → 17시 대실 → 막는 밤 25", () => {
  const r = computeBlockRange("2026-01-25T04:00:00Z", "2026-01-25T08:00:00Z", TZ, CI, CO);
  assert.equal(r.block_from, "2026-01-25");
  assert.equal(r.block_to, "2026-01-26");
});

test("③ 25일 11시30분 → 14시30분 대실 → 막는 밤 없음", () => {
  const r = computeBlockRange("2026-01-25T02:30:00Z", "2026-01-25T05:30:00Z", TZ, CI, CO);
  assert.equal(r.block_from, r.block_to); // 막는 밤 없으면 두 값이 같다
  assert.equal(r.block_from, "2026-01-25");
});

test("④ 25일 09시 → 12시 대실 → 전날 밤 24 를 막는다", () => {
  const r = computeBlockRange("2026-01-25T00:00:00Z", "2026-01-25T03:00:00Z", TZ, CI, CO);
  assert.equal(r.block_from, "2026-01-24");
  assert.equal(r.block_to, "2026-01-25");
});
