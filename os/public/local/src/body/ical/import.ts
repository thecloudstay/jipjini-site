// 에어비앤비 달력 가져오기(설계 5.2~5.5). 숙소 컴퓨터가 직접 읽는다 — 클라우드를 거치지 않는다.
// 규칙: https·허용 호스트만, 사설 주소 거절, 넘김 응답 안 따라감, 10초·1MB·2000사건 상한, 완전성 검사.
// 비교는 "사건 수가 아니라 막힌 밤의 집합". 풀린 밤은 5규칙(실패≠변경, 두 번 확인, 갑자기 비면 보류,
// 대량 감소 보류, 지우지 않음) + 보류 출구를 거친다.
import * as dns from "node:dns/promises";
import * as net from "node:net";
import * as crypto from "node:crypto";
import type { DB } from "../db/db";
import { nowIso, tx } from "../db/db";
import { ICAL } from "../config";
import { parseIcs, IcsError, nightsFromEvents, toRanges } from "./parse";
import { decField, encField } from "../domain/crypto";
import { todayInTz } from "../domain/time";
import { saveReservation, cancelReservation } from "../domain/booking";

export interface FeedRow {
  id: string; unit_id: string; url_enc: Buffer; etag: string | null; last_mod: string | null;
  last_nights: number | null; last_digest: string | null;
  confirmed_set: string | null; last_fetch_set: string | null;
  fail_count: number; state: string;
}

// 주소 등록 검사(설계 5.2). 통과하면 암호화해 저장.
export function validateFeedUrl(url: string): { ok: boolean; why?: string } {
  if (url.length > ICAL.maxUrlLen) return { ok: false, why: "too_long" };
  let u: URL;
  try { u = new URL(url); } catch { return { ok: false, why: "bad_url" }; }
  if (u.protocol !== "https:") return { ok: false, why: "not_https" };
  const host = u.hostname.toLowerCase();
  const ok = ICAL.allowedHosts.some((h) => host === h || host.endsWith("." + h));
  if (!ok) return { ok: false, why: "host_not_allowed" };
  return { ok: true };
}

// 이름 풀이가 사설·로컬 주소면 거절(SSRF 방어).
async function assertPublicHost(host: string): Promise<void> {
  const addrs = await dns.lookup(host, { all: true });
  for (const a of addrs) {
    if (isPrivate(a.address)) throw new IcsError("private_host");
  }
}

function isPrivate(ip: string): boolean {
  if (net.isIPv4(ip)) {
    const [a, b] = ip.split(".").map(Number) as [number, number, number, number];
    if (a === 10 || a === 127 || a === 0) return true;
    if (a === 169 && b === 254) return true;
    if (a === 172 && b >= 16 && b <= 31) return true;
    if (a === 192 && b === 168) return true;
    return false;
  }
  const low = ip.toLowerCase();
  return low === "::1" || low.startsWith("fc") || low.startsWith("fd") || low.startsWith("fe80");
}

// 한 주소를 한 번 읽어 밤 집합을 만든다. 실패면 throw(가져오기 실패 처리는 호출부가).
async function fetchNights(feed: FeedRow): Promise<{ nights: string[]; etag: string | null; lastMod: string | null }> {
  const url = decField(feed.url_enc);
  if (!url) throw new IcsError("no_url");
  const u = new URL(url);
  await assertPublicHost(u.hostname);

  const headers: Record<string, string> = { "User-Agent": "StayLocal/1.0 (+ical-import)" };
  if (feed.etag) headers["If-None-Match"] = feed.etag;
  if (feed.last_mod) headers["If-Modified-Since"] = feed.last_mod;

  const res = await fetch(url, {
    method: "GET",
    headers,
    redirect: "error", // 다른 호스트로 넘기는 응답을 따라가지 않는다
    signal: AbortSignal.timeout(ICAL.timeoutMs),
  });
  if (res.status === 304) return { nights: [], etag: feed.etag, lastMod: feed.last_mod }; // 안 바뀜 — 본문 없음
  if (!res.ok) throw new IcsError(`http_${res.status}`);

  // 크기 상한(1MB). 길이 머리말이 있으면 대조.
  const declared = Number(res.headers.get("content-length") ?? "0");
  const buf = Buffer.from(await res.arrayBuffer());
  if (buf.length > ICAL.maxBytes) throw new IcsError("too_large");
  if (declared > 0 && declared !== buf.length) throw new IcsError("length_mismatch");

  const events = parseIcs(buf.toString("utf8"));
  if (events.length > ICAL.maxEvents) throw new IcsError("too_many_events");

  const today = todayInTz(siteTz());
  const nights = nightsFromEvents(events, today);
  return { nights, etag: res.headers.get("etag"), lastMod: res.headers.get("last-modified") };
}

let _tz = "Asia/Seoul";
export function setSiteTzCache(tz: string): void { _tz = tz; }
function siteTz(): string { return _tz; }

export { nightsFromEvents, toRanges };

export interface ImportOutcome { state: string; held_reason?: string; newNights: number; freedNights: number }

// 한 주소를 한 번 처리한다(가져오기 → 5규칙 → 반영 또는 보류).
export async function importOnce(db: DB, feedId: string): Promise<ImportOutcome> {
  const feed = db.prepare("select * from ical_feed where id=? and deleted_at is null").get(feedId) as FeedRow | undefined;
  if (!feed) return { state: "removed", newNights: 0, freedNights: 0 };

  let fetched: { nights: string[]; etag: string | null; lastMod: string | null };
  try {
    fetched = await fetchNights(feed);
  } catch {
    // 규칙 1: 실패는 변경이 아니다. 기존 차단을 그대로 두고 실패 수만 올린다.
    const fails = feed.fail_count + 1;
    const state = fails >= ICAL.failHardCount ? "error" : feed.state === "held" ? "held" : "ok";
    db.prepare("update ical_feed set fail_count=?, state=?, updated_at=? where id=?").run(fails, state, nowIso(), feedId);
    return { state, newNights: 0, freedNights: 0 };
  }

  const confirmed = parseSet(feed.confirmed_set);
  const lastFetch = parseSet(feed.last_fetch_set);
  const F = new Set(fetched.nights);

  // 규칙: 새로 막힌 밤은 즉시 반영.
  const added = [...F].filter((n) => !confirmed.has(n));
  // 풀림 후보(확정집합엔 있는데 이번 응답엔 없음).
  const releasedCand = [...confirmed].filter((n) => !F.has(n));

  // 갑자기 비면 보류(규칙 3): 직전 앞날 막힌 밤 ≥1 인데 이번 0.
  if (confirmed.size >= 1 && F.size === 0) {
    db.prepare("update ical_feed set state='held', held_reason='empty', held_since=?, last_fetch_set=?, fail_count=0, etag=?, last_mod=?, updated_at=? where id=?")
      .run(nowIso(), serializeSet(F), fetched.etag, fetched.lastMod, nowIso(), feedId);
    return { state: "held", held_reason: "empty", newNights: added.length, freedNights: 0 };
  }
  // 대량 감소 보류(규칙 4): 앞날 막힌 밤의 절반 이상이면서 3박 이상 풀림.
  if (releasedCand.length >= 3 && confirmed.size > 0 && releasedCand.length * 2 >= confirmed.size) {
    db.prepare("update ical_feed set state='held', held_reason='mass_drop', held_since=?, last_fetch_set=?, fail_count=0, etag=?, last_mod=?, updated_at=? where id=?")
      .run(nowIso(), serializeSet(F), fetched.etag, fetched.lastMod, nowIso(), feedId);
    return { state: "held", held_reason: "mass_drop", newNights: added.length, freedNights: 0 };
  }

  // 두 번 확인(규칙 2): 풀린 밤은 직전 성공 응답에도 없어야 「해제」. 처음 빠진 밤은 이번엔 유지.
  const released = releasedCand.filter((n) => !lastFetch.has(n));

  // 확정집합 갱신: 더하기 + (두 번 확인된) 빼기.
  const nextConfirmed = new Set<string>(confirmed);
  for (const n of added) nextConfirmed.add(n);
  for (const n of released) nextConfirmed.delete(n);

  // 차단 예약을 확정집합에 맞춘다.
  reconcileBlocks(db, feed.unit_id, feedId, nextConfirmed);

  const digest = fingerprintHex([...nextConfirmed].sort());
  db.prepare(
    `update ical_feed set state='ok', held_reason=null, confirmed_set=?, last_fetch_set=?,
       last_nights=?, last_digest=?, last_ok_at=?, etag=?, last_mod=?, fail_count=0, updated_at=? where id=?`,
  ).run(serializeSet(nextConfirmed), serializeSet(F), nextConfirmed.size, digest, nowIso(), fetched.etag, fetched.lastMod, nowIso(), feedId);
  return { state: "ok", newNights: added.length, freedNights: released.length };
}

// 보류 출구(설계 5.4). 사람이 누르는 세 길.
export function resolveHold(db: DB, feedId: string, how: "apply" | "keep" | "refetch", actor: string): void {
  const feed = db.prepare("select * from ical_feed where id=?").get(feedId) as FeedRow | undefined;
  if (!feed) return;
  if (how === "apply") {
    // 풀린 밤을 해제하고 정상. 확정집합을 직전 응답(last_fetch_set)으로 맞춘다.
    const F = parseSet(feed.last_fetch_set);
    reconcileBlocks(db, feed.unit_id, feedId, F);
    db.prepare("update ical_feed set state='ok', held_reason=null, confirmed_set=?, held_since=null, updated_at=? where id=?")
      .run(serializeSet(F), nowIso(), feedId);
  } else if (how === "keep") {
    // 그대로 막아 두고, 그 밤들을 수동 차단으로 바꿔 이 주소 비교에서 뺀다 → 확정집합을 비운다.
    // 차단 예약의 source 를 manual 로 바꾸는 것은 reservation 쪽에서 처리(여기선 확정집합만 비움).
    db.prepare("update ical_feed set state='ok', held_reason=null, confirmed_set='[]', held_since=null, updated_at=? where id=?")
      .run(nowIso(), feedId);
  }
  // 'refetch' 는 호출부가 importOnce 를 한 번 더 부른다.
  tx((d) => d.prepare("insert into audit(actor, action, detail, at) values (?,?,?,?)").run(actor, "ical_hold_resolve", `${feedId}:${how}`, nowIso()));
}

// 확정집합(막힌 밤)을 airbnb_block 예약으로 반영. 범위로 묶어 없는 것은 만들고, 남는 것은 취소.
function reconcileBlocks(db: DB, unitId: string, feedId: string, confirmed: Set<string>): void {
  const ranges = toRanges([...confirmed]);
  // 이 주소에서 온 살아 있는 차단 예약.
  const existing = db.prepare(
    "select id, block_from, block_to from reservation where feed_id=? and source='airbnb_block' and deleted_at is null and status in ('held','confirmed','checked_in')",
  ).all(feedId) as Array<{ id: string; block_from: string; block_to: string }>;
  const want = new Map(ranges.map((r) => [`${r.from}_${r.to}`, r]));
  const have = new Map(existing.map((e) => [`${e.block_from}_${e.block_to}`, e]));

  // 남는 차단은 취소(규칙 5: 지우지 않고 '취소').
  for (const [k, e] of have) {
    if (!want.has(k)) cancelReservation(e.id, "system");
  }
  // 없는 범위는 만든다. (saveReservation 이 겹침이면 conflict 로 적는다)
  for (const [k, r] of want) {
    if (have.has(k)) continue;
    const res = saveReservation(
      { unitId, stayType: "night", checkinDate: r.from, checkoutDate: r.to, source: "airbnb_block" },
      "system", "owner",
    );
    if (res.ok && res.id) db.prepare("update reservation set feed_id=? where id=?").run(feedId, res.id);
  }
}

// ── 작은 도우미 ──
function parseSet(s: string | null): Set<string> {
  if (!s) return new Set();
  try { return new Set(JSON.parse(s) as string[]); } catch { return new Set(); }
}
function serializeSet(s: Set<string>): string { return JSON.stringify([...s].sort()); }
function fingerprintHex(nights: string[]): string {
  // digest.ts 와 같은 방식(쉼표 이어 sha256).
  return crypto.createHash("sha256").update(Buffer.from(nights.join(","), "utf8")).digest("hex");
}

// 주소 등록(암호화 저장).
export function addFeed(db: DB, unitId: string, url: string): { ok: boolean; why?: string; id?: string } {
  const v = validateFeedUrl(url);
  if (!v.ok) return v;
  const perUnit = (db.prepare("select count(*) as c from ical_feed where unit_id=? and deleted_at is null").get(unitId) as { c: number }).c;
  if (perUnit >= ICAL.feedsPerUnit) return { ok: false, why: "unit_feed_cap" };
  const perSite = (db.prepare("select count(*) as c from ical_feed where deleted_at is null").get() as { c: number }).c;
  if (perSite >= ICAL.feedsPerSite) return { ok: false, why: "site_feed_cap" };
  const id = crypto.randomUUID();
  const enc = encField(url);
  db.prepare("insert into ical_feed(id, unit_id, url_enc, state, updated_at) values (?,?,?,?,?)")
    .run(id, unitId, enc, "ok", nowIso());
  return { ok: true, id };
}
