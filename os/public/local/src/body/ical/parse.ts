// .ics 읽기 + 완전성 검사(설계 5.2). 종일 사건만 본다(에어비앤비 차단 달력).
// 완전성: BEGIN:VCALENDAR 로 시작, END:VCALENDAR 로 끝, BEGIN/END:VEVENT 수 일치. 하나라도 어긋나면 잘린 응답.

export interface IcsEvent {
  uid: string;
  start: string; // YYYY-MM-DD (DTSTART;VALUE=DATE)
  end: string;   // YYYY-MM-DD (DTEND;VALUE=DATE, 끝 미포함)
}

export class IcsError extends Error {}

// 줄 펼치기(RFC 5545: 다음 줄이 공백/탭으로 시작하면 이어진 줄).
function unfold(text: string): string[] {
  const raw = text.replace(/\r\n/g, "\n").split("\n");
  const out: string[] = [];
  for (const line of raw) {
    if ((line.startsWith(" ") || line.startsWith("\t")) && out.length > 0) {
      out[out.length - 1] += line.slice(1);
    } else {
      out.push(line);
    }
  }
  return out;
}

export function parseIcs(text: string): IcsEvent[] {
  const trimmed = text.trim();
  if (!trimmed.startsWith("BEGIN:VCALENDAR")) throw new IcsError("not_vcalendar");
  if (!trimmed.endsWith("END:VCALENDAR")) throw new IcsError("truncated"); // 끝 표식 없음 = 잘린 응답

  const lines = unfold(trimmed);
  let begins = 0, ends = 0;
  const events: IcsEvent[] = [];
  let cur: Partial<IcsEvent> | null = null;
  for (const line of lines) {
    if (line === "BEGIN:VEVENT") { begins++; cur = {}; continue; }
    if (line === "END:VEVENT") {
      ends++;
      if (cur && cur.start && cur.end) events.push({ uid: cur.uid ?? `${cur.start}_${cur.end}`, start: cur.start, end: cur.end });
      cur = null;
      continue;
    }
    if (!cur) continue;
    const idx = line.indexOf(":");
    if (idx < 0) continue;
    const name = line.slice(0, idx);
    const value = line.slice(idx + 1);
    if (name === "UID") cur.uid = value.trim();
    else if (name.startsWith("DTSTART")) cur.start = toDate(value);
    else if (name.startsWith("DTEND")) cur.end = toDate(value);
  }
  if (begins !== ends) throw new IcsError("vevent_mismatch"); // 수 불일치 = 잘린 응답
  return events;
}

// 'YYYYMMDD' 또는 'YYYYMMDDT...' → 'YYYY-MM-DD'.
function toDate(v: string): string {
  const m = /^(\d{4})(\d{2})(\d{2})/.exec(v.trim());
  if (!m) throw new IcsError("bad_date");
  return `${m[1]}-${m[2]}-${m[3]}`;
}

// ── 순수 도우미(db 의존 없음) — import.ts·시험이 함께 쓴다 ──
import { addDays, daysBetween } from "../domain/time";

// 종일 사건 → 오늘 이후 막힌 밤 집합(끝 날짜 미포함).
export function nightsFromEvents(events: IcsEvent[], today: string): string[] {
  const set = new Set<string>();
  for (const e of events) {
    for (let d = e.start; daysBetween(e.end, d) > 0; d = addDays(d, 1)) {
      if (daysBetween(d, today) >= 0) set.add(d);
    }
  }
  return Array.from(set).sort();
}

// 연속 밤을 범위 [from, to)(끝 미포함)로 묶는다.
export function toRanges(nights: string[]): Array<{ from: string; to: string }> {
  const sorted = [...nights].sort();
  const out: Array<{ from: string; to: string }> = [];
  let start: string | null = null, prev: string | null = null;
  for (const n of sorted) {
    if (start === null) { start = n; prev = n; continue; }
    if (daysBetween(n, prev!) === 1) { prev = n; continue; }
    out.push({ from: start, to: addDays(prev!, 1) });
    start = n; prev = n;
  }
  if (start !== null) out.push({ from: start, to: addDays(prev!, 1) });
  return out;
}
