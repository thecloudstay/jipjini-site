// ical-export — 객실별 .ics 내보내기. 설계 5.6(감사 B)
// 주소 끝 64자리 16진 토큰(256비트)이 곧 권한이다. 서버엔 해시만 있다.
// 판정은 전적으로 app.ical_lookup 을 따른다:
//   200 → 그 사본으로 .ics 생성(막는 밤을 종일 사건으로. 제목 「예약됨」 고정)
//   503/404/429 → 그 코드를 그대로. ★ 어떤 경우에도 "빈 달력"으로 대신하지 않는다.
// 달력 글(.ics) 만들기(줄 접기·날짜 처리)는 기존 os/supabase/functions/ical 방식을 재사용한다.
import { admin, sha256hex } from "../_shared/common.ts";

const PATH_RE = /\/([0-9a-f]{64})\.ics$/;

const escapeText = (s: string) => s.replace(/[\\;,]/g, "\\$&").replace(/\r\n|\r|\n/g, "\\n");

// RFC 5545: 한 줄 75바이트 제한. 넘으면 다음 줄을 빈칸으로 시작해 잇는다.(기존 ical 과 같은 방식)
function fold(line: string): string {
  const enc = new TextEncoder();
  let out = "";
  let size = 0;
  for (const ch of line) {
    const n = enc.encode(ch).length;
    if (size + n > 75) { out += "\r\n "; size = 1; }
    out += ch;
    size += n;
  }
  return out;
}

const ymd = (d: string) => d.replace(/-/g, ""); // 'YYYY-MM-DD' → 'YYYYMMDD'
const utcStampNow = () => new Date().toISOString().replace(/\.\d{3}/, "").replace(/[-:]/g, "");

interface Night { from: string; to: string } // to 는 끝 날짜(포함하지 않음)

async function render(unitName: string, nights: Night[]): Promise<string> {
  const stamp = utcStampNow();
  const lines = [
    "BEGIN:VCALENDAR",
    "VERSION:2.0",
    "PRODID:-//muin-os//ical-export 1.0//KO",
    "CALSCALE:GREGORIAN",
    "METHOD:PUBLISH",
    `X-WR-CALNAME:${escapeText(unitName || "객실")}`,
  ];
  for (const n of nights) {
    const start = ymd(n.from);
    let end = ymd(n.to);
    if (!(end > start)) {
      // 끝이 시작과 같거나 이르면 최소 하루로(종일 사건 DTEND 는 배타적)
      const d = new Date(Date.UTC(+start.slice(0, 4), +start.slice(4, 6) - 1, +start.slice(6, 8) + 1));
      end = d.toISOString().slice(0, 10).replace(/-/g, "");
    }
    const uid = (await sha256hex(`${unitName}|${start}|${end}`)).slice(0, 32);
    lines.push(
      "BEGIN:VEVENT",
      `UID:${uid}@muin-os`,
      `DTSTAMP:${stamp}`,
      `DTSTART;VALUE=DATE:${start}`,
      `DTEND;VALUE=DATE:${end}`,
      "SUMMARY:예약됨",
      "TRANSP:OPAQUE",
      "END:VEVENT",
    );
  }
  lines.push("END:VCALENDAR");
  return lines.map(fold).join("\r\n") + "\r\n";
}

function plain(status: number, text: string): Response {
  return new Response(text, {
    status,
    headers: { "Content-Type": "text/plain; charset=utf-8", "Cache-Control": "no-store" },
  });
}

Deno.serve(async (req: Request) => {
  try {
    if (req.method !== "GET" && req.method !== "HEAD") return plain(405, "Method not allowed");
    const token = PATH_RE.exec(new URL(req.url).pathname)?.[1];
    if (!token) return plain(404, "Not found");

    const sb = admin();
    const tokenHash = await sha256hex(token); // 주소 속 토큰 → 해시로만 대조
    const { data, error } = await sb.rpc("ical_lookup", { p_token_hash: tokenHash });
    if (error || !data) {
      console.error("ical-export lookup", error?.code ?? "empty");
      return plain(500, "Internal error");
    }

    const v = data as { http: number; reason: string; unit_id?: string; nights?: Night[] };

    // 판정이 200 이 아니면 그 코드를 그대로. 달력 본문을 싣지 않는다(설계 5.6).
    if (v.http !== 200) {
      const msg = v.http === 404 ? "Not found" : v.http === 429 ? "Too many requests" : "Service unavailable";
      return plain(v.http, msg);
    }

    // 객실 이름(달력 제목용)만 한 번 더 읽는다. 날짜만 담으므로 시간대는 필요 없다(종일 사건).
    let unitName = "객실";
    if (v.unit_id) {
      const { data: u } = await sb.from("unit").select("name").eq("id", v.unit_id).maybeSingle();
      if (u?.name) unitName = u.name as string;
    }

    const bodyText = await render(unitName, v.nights ?? []);
    if (req.method === "HEAD") {
      return new Response(null, {
        headers: { "Content-Type": "text/calendar; charset=utf-8", "Cache-Control": "public, max-age=300" },
      });
    }
    return new Response(bodyText, {
      headers: { "Content-Type": "text/calendar; charset=utf-8", "Cache-Control": "public, max-age=300" },
    });
  } catch {
    console.error("ical-export unexpected");
    return plain(500, "Internal error");
  }
});
