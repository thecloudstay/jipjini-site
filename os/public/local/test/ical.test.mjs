// 달력 읽기 완전성 검사(설계 5.2) + 밤 집합·범위 묶기.
import { test } from "node:test";
import assert from "node:assert/strict";
import { parseIcs, IcsError, nightsFromEvents, toRanges } from "../dist/body/ical/parse.js";

const good = [
  "BEGIN:VCALENDAR", "VERSION:2.0",
  "BEGIN:VEVENT", "UID:a@airbnb", "DTSTART;VALUE=DATE:20260125", "DTEND;VALUE=DATE:20260127", "END:VEVENT",
  "END:VCALENDAR",
].join("\r\n");

test("정상 달력은 사건을 읽는다", () => {
  const ev = parseIcs(good);
  assert.equal(ev.length, 1);
  assert.equal(ev[0].start, "2026-01-25");
  assert.equal(ev[0].end, "2026-01-27");
});

test("END:VCALENDAR 없으면 잘린 응답으로 거절", () => {
  const truncated = good.replace("\r\nEND:VCALENDAR", "");
  assert.throws(() => parseIcs(truncated), IcsError);
});

test("BEGIN/END:VEVENT 수 불일치면 거절", () => {
  const bad = good.replace("END:VEVENT", "X");
  assert.throws(() => parseIcs(bad), IcsError);
});

test("사건 → 오늘 이후 막힌 밤(끝 미포함)", () => {
  const nights = nightsFromEvents([{ uid: "a", start: "2026-01-25", end: "2026-01-27" }], "2026-01-20");
  assert.deepEqual(nights, ["2026-01-25", "2026-01-26"]);
});

test("연속 밤을 범위로 묶는다(끝 미포함)", () => {
  const ranges = toRanges(["2026-01-25", "2026-01-26", "2026-01-28"]);
  assert.deepEqual(ranges, [
    { from: "2026-01-25", to: "2026-01-27" },
    { from: "2026-01-28", to: "2026-01-29" },
  ]);
});
