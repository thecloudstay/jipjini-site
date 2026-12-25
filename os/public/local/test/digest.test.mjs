// 막힌 밤 집합·지문 — 서버 sync.verify 와 같은 방식인지(쉼표 이어 sha256, 오늘~block_to-1).
import { test } from "node:test";
import assert from "node:assert/strict";
import * as crypto from "node:crypto";
import { blockedNights, digestOf, fingerprint } from "../dist/body/domain/digest.js";

test("범위 → 밤 집합(끝 미포함, 오늘 이후)", () => {
  const nights = blockedNights([{ block_from: "2026-01-25", block_to: "2026-01-27" }], "2026-01-20");
  assert.deepEqual(nights, ["2026-01-25", "2026-01-26"]);
});

test("오늘보다 과거 밤은 max(from,today) 로 자른다", () => {
  const nights = blockedNights([{ block_from: "2026-01-10", block_to: "2026-01-14" }], "2026-01-12");
  assert.deepEqual(nights, ["2026-01-12", "2026-01-13"]);
});

test("완전히 과거인 범위는 빠진다", () => {
  const nights = blockedNights([{ block_from: "2026-01-01", block_to: "2026-01-03" }], "2026-01-20");
  assert.deepEqual(nights, []);
});

test("지문은 쉼표 이어 sha256(서버와 글자까지 같음)", () => {
  const nights = ["2026-01-25", "2026-01-26"];
  const expected = crypto.createHash("sha256").update(Buffer.from(nights.join(","), "utf8")).digest("hex");
  assert.equal(digestOf(nights), expected);
});

test("여러 범위 합집합·정렬·개수", () => {
  const fp = fingerprint([
    { block_from: "2026-02-03", block_to: "2026-02-05" },
    { block_from: "2026-02-01", block_to: "2026-02-02" },
  ], "2026-01-01");
  assert.equal(fp.nights, 3); // 02-01, 02-03, 02-04
});
