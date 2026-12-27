// 가짜 저장소(기억에만 둔다). 실제 서버에서는 같은 일을 데이터베이스 함수가 한다
import fs from "node:fs"; import path from "node:path"; import { createHash } from "node:crypto";
export function memStore(dir, companies, limit) {
  const find = JSON.parse(fs.readFileSync(path.join(dir, "찾기.json"), "utf8")), by = new Map(find.map((r) => [r.c, r])), keep = new Map(), calls = new Map(), log = [];
  const sha = (s) => createHash("sha256").update(s).digest("hex");
  return { 기록: log,
    누구: (req) => sha("날|" + (req.headers.get("x-test-ip") || "127.0.0.1")).slice(0, 24),
    고객사: (k) => companies.find((c) => c.열쇠지문 === sha(k)), 고객사번호: (n) => companies.find((c) => c.번호 === n),
    찾기목록: () => find,
    단지(c) { if (!by.has(c)) return null; if (!keep.has(c)) keep.set(c, { ...by.get(c), 주택형: JSON.parse(fs.readFileSync(path.join(dir, c + ".json"), "utf8")) }); return keep.get(c); },
    그림: (c, i) => fs.readFileSync(path.join(dir, `${c}_${i}.png`)).toString("base64"),
    부름(who, what, at, co) {   // 분당 부른 횟수, 하루에 새로 연 주택형 수(사람마다·고객사마다). 같은 것을 다시 여는 것은 새로 세지 않는다
      const day = Math.floor((at + 9 * 3600e3) / 864e5), g = (k) => { let x = calls.get(k); if (!x || x.day !== day) calls.set(k, x = { day, min: [], set: new Set() }); return x; }, x = g(who), y = g("고객사|" + co);
      x.min = x.min.filter((v) => v > at - 60e3); if (x.min.length >= limit.분) return 60; x.min.push(at);
      if (what) { if (!x.set.has(what) && x.set.size >= limit.사람_하루) return 3600; if (!y.set.has(what) && y.set.size >= limit.고객사_하루) return 3600; x.set.add(what); y.set.add(what); }
      return 0; },
    확정(r, sec) {
      const same = log.find((x) => x.고객사 === r.고객사 && x.확정 === r.확정); if (same) return same;   // 끊겨서 다시 보낸 것
      const near = log.find((x) => x.인정 && x.고객사 === r.고객사 && x.방문자 === r.방문자 && x.c === r.c && x.i === r.i && r.때 - x.때 < sec * 1000);
      const o = { 번호: "JJ" + String(log.length + 1).padStart(8, "0"), ...r, 인정: !r.시험 && !near, 까닭: r.시험 ? "시험 열쇠" : near ? "30분 안 같은 주택형" : "" }; log.push(o); return o; } };
}
