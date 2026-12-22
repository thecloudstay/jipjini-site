// 객실별 .ics 내보내기. 주소에 든 토큰이 곧 권한이다. (계약서 5.3)
// 이름·전화·메모·금액은 넣지 않고, 로그에 주소나 토큰을 남기지 않는다.
import { createClient, type SupabaseClient } from "npm:@supabase/supabase-js@2.121.0";

function serviceKey(): string {
  const legacy = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY");
  if (legacy) return legacy;
  const keys = JSON.parse(Deno.env.get("SUPABASE_SECRET_KEYS") ?? "{}") as Record<string, string>;
  const key = keys.default ?? Object.values(keys)[0];
  if (!key) throw new Error("service_key_missing");
  return key;
}

let cached: SupabaseClient | undefined;
function core(): SupabaseClient {
  return cached ??= createClient(Deno.env.get("SUPABASE_URL")!, serviceKey(), {
    auth: { persistSession: false, autoRefreshToken: false, detectSessionInUrl: false },
  });
}

interface Feed {
  unit_name: string;
  timezone: string;
  events: { id: string; start_at: string; end_at: string; updated_at: string }[];
}

const PATH_RE = /\/([0-9a-f]{64})\.ics$/;

const escapeText = (s: string) =>
  s.replace(/[\\;,]/g, "\\$&").replace(/\r\n|\r|\n/g, "\\n");

/** RFC 5545: 한 줄은 75바이트까지. 넘으면 다음 줄을 빈칸으로 시작해 잇는다. */
function fold(line: string): string {
  const enc = new TextEncoder();
  let out = "";
  let size = 0;
  for (const ch of line) {
    const n = enc.encode(ch).length;
    if (size + n > 75) {
      out += "\r\n ";
      size = 1;
    }
    out += ch;
    size += n;
  }
  return out;
}

const utcStamp = (iso: string) =>
  new Date(iso).toISOString().replace(/\.\d{3}/, "").replace(/[-:]/g, "");

function nextDay(ymd: string): string {
  const d = new Date(Date.UTC(+ymd.slice(0, 4), +ymd.slice(4, 6) - 1, +ymd.slice(6, 8) + 1));
  return d.toISOString().slice(0, 10).replace(/-/g, "");
}

function render(feed: Feed): string {
  const fmt = new Intl.DateTimeFormat("en-US", {
    timeZone: feed.timezone,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  });
  const localDate = (iso: string) => {
    const p = Object.fromEntries(fmt.formatToParts(new Date(iso)).map((x) => [x.type, x.value]));
    return `${p.year}${p.month}${p.day}`;
  };
  const lines = [
    "BEGIN:VCALENDAR",
    "VERSION:2.0",
    "PRODID:-//muin-os//ical 1.0//KO",
    "CALSCALE:GREGORIAN",
    "METHOD:PUBLISH",
    `X-WR-CALNAME:${escapeText(feed.unit_name)}`,
  ];
  for (const e of feed.events) {
    const start = localDate(e.start_at);
    const end = localDate(e.end_at);
    lines.push(
      "BEGIN:VEVENT",
      `UID:${e.id}@muin-os`,
      `DTSTAMP:${utcStamp(e.updated_at)}`,
      `DTSTART;VALUE=DATE:${start}`,
      `DTEND;VALUE=DATE:${end > start ? end : nextDay(start)}`,
      "SUMMARY:Reserved",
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
    const { data, error } = await core().rpc("ical_feed", { p_token: token });
    if (error?.message === "feed_not_found") return plain(404, "Not found");
    if (error || !data) {
      console.error("ical rpc", error?.code ?? "empty");
      return plain(500, "Internal error");
    }
    return new Response(render(data as Feed), {
      headers: {
        "Content-Type": "text/calendar; charset=utf-8",
        "Cache-Control": "public, max-age=300",
      },
    });
  } catch {
    console.error("ical unexpected");
    return plain(500, "Internal error");
  }
});
