// 시각·막힌 밤 계산(설계 2.6). 이 계산이 틀리면 겹침·달력·새벽 대조가 전부 틀린다.
// 막힌 밤 집합·지문은 서버 sync.verify 와 "같은 방식"이어야 한다(아래 digest.ts 가 block_from/block_to 로만 센다).

// ── 시간대 다루기(한국은 서머타임 없음. 그래도 일반적으로 처리) ──

// 주어진 UTC 순간이 그 시간대에서 UTC 와 몇 밀리초 차이인지.
function tzOffsetMs(utcMs: number, tz: string): number {
  const dtf = new Intl.DateTimeFormat("en-US", {
    timeZone: tz, hour12: false,
    year: "numeric", month: "2-digit", day: "2-digit",
    hour: "2-digit", minute: "2-digit", second: "2-digit",
  });
  const p: Record<string, number> = {};
  for (const part of dtf.formatToParts(new Date(utcMs))) {
    if (part.type !== "literal") p[part.type] = Number(part.value);
  }
  const asUtc = Date.UTC(p["year"]!, (p["month"]! - 1), p["day"]!, p["hour"]! === 24 ? 0 : p["hour"]!, p["minute"]!, p["second"]!);
  return asUtc - utcMs;
}

// 시간대 벽시계(날짜 + HH:MM)를 UTC 밀리초로. 서머타임 경계는 한 번 보정.
export function zonedToUtcMs(dateStr: string, hhmm: string, tz: string): number {
  const [y, m, d] = dateStr.split("-").map(Number) as [number, number, number];
  const [hh, mm] = hhmm.split(":").map(Number) as [number, number];
  const guess = Date.UTC(y, m - 1, d, hh, mm);
  const off1 = tzOffsetMs(guess, tz);
  let utc = guess - off1;
  const off2 = tzOffsetMs(utc, tz);
  if (off2 !== off1) utc = guess - off2;
  return utc;
}

// 그 시간대에서 오늘 날짜(YYYY-MM-DD).
export function todayInTz(tz: string, atMs: number = Date.now()): string {
  const dtf = new Intl.DateTimeFormat("en-CA", { timeZone: tz, year: "numeric", month: "2-digit", day: "2-digit" });
  return dtf.format(new Date(atMs)); // en-CA → YYYY-MM-DD
}

// UTC 순간을 그 시간대 날짜(YYYY-MM-DD)로.
export function dateInTz(utcIso: string, tz: string): string {
  return todayInTz(tz, Date.parse(utcIso));
}

// 날짜 더하기(YYYY-MM-DD, 일 단위). 시간대 없이 날짜 산술만.
export function addDays(dateStr: string, days: number): string {
  const [y, m, d] = dateStr.split("-").map(Number) as [number, number, number];
  const t = Date.UTC(y, m - 1, d) + days * 86400000;
  const dt = new Date(t);
  const yy = dt.getUTCFullYear();
  const mm = String(dt.getUTCMonth() + 1).padStart(2, "0");
  const dd = String(dt.getUTCDate()).padStart(2, "0");
  return `${yy}-${mm}-${dd}`;
}

// 두 날짜 차(a - b, 일). a>=b 가정이면 양수.
export function daysBetween(a: string, b: string): number {
  const pa = a.split("-").map(Number) as [number, number, number];
  const pb = b.split("-").map(Number) as [number, number, number];
  return Math.round((Date.UTC(pa[0], pa[1] - 1, pa[2]) - Date.UTC(pb[0], pb[1] - 1, pb[2])) / 86400000);
}

// ── 막힌 밤 범위 계산(설계 2.6) ──
// 날짜 d 의 밤 = [d@checkin, (d+1)@checkout). 예약 [checkin_at,checkout_at) 가 그 밤과 조금이라도 겹치면 d 를 막는다.
// 반환: {block_from, block_to} (block_to 는 마지막 밤의 다음 날, 끝 미포함). 막는 밤이 없으면 둘이 같다.
export function computeBlockRange(
  checkinAtIso: string,
  checkoutAtIso: string,
  siteTz: string,
  siteCheckin: string,
  siteCheckout: string,
): { block_from: string; block_to: string } {
  const ci = Date.parse(checkinAtIso);
  const co = Date.parse(checkoutAtIso);
  const startDate = dateInTz(checkinAtIso, siteTz);
  const endDate = dateInTz(checkoutAtIso, siteTz);

  // 후보 밤: 입실일 하루 전 ~ 퇴실일. (전날 밤 손님의 아침 대실 같은 경우까지 잡는다)
  const first = addDays(startDate, -1);
  const last = endDate;
  const blocked: string[] = [];
  for (let d = first; daysBetween(last, d) >= 0; d = addDays(d, 1)) {
    const nightStart = zonedToUtcMs(d, siteCheckin, siteTz);
    const nightEnd = zonedToUtcMs(addDays(d, 1), siteCheckout, siteTz);
    // 구간 겹침 [ci,co) ∩ [nightStart,nightEnd)
    if (ci < nightEnd && co > nightStart) blocked.push(d);
  }
  if (blocked.length === 0) {
    return { block_from: startDate, block_to: startDate };
  }
  const bf = blocked[0]!;
  const bt = addDays(blocked[blocked.length - 1]!, 1);
  return { block_from: bf, block_to: bt };
}

// 숙박(night) 예약의 기본 입퇴실 시각 산출: 입실일+입실시각, 퇴실일+퇴실시각.
// 객실별 시각이 있으면 그것을 쓴다(없으면 숙소 기본).
export function defaultStayTimes(
  checkinDate: string,
  checkoutDate: string,
  tz: string,
  checkinHHMM: string,
  checkoutHHMM: string,
): { checkin_at: string; checkout_at: string } {
  return {
    checkin_at: new Date(zonedToUtcMs(checkinDate, checkinHHMM, tz)).toISOString(),
    checkout_at: new Date(zonedToUtcMs(checkoutDate, checkoutHHMM, tz)).toISOString(),
  };
}
