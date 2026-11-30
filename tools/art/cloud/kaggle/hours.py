# -*- coding: utf-8 -*-
"""
캐글 주간 그래픽 카드 시간 장부 (tools/art/cloud/캐글_사용기록.json) — 캐글은 요금이 없어 돈 대신 시간만 센다.

  python3 hours.py check  <이름> <최대초> [--quota <캐글 quota json 파일>]  → 시작 가능 0, 멈춤 2
  python3 hours.py reserve <이름> <최대초>             → 최대 시간을 「예약」으로 먼저 올림(도중에 죽어도 크게 잡힌 채 남음)
  python3 hours.py settle  <이름> <실제초> [상태] [--quota-before <json> --quota-after <json>]
                                                       → 예약을 실제 시간으로 바꿈(셈 기준은 실행 시간 그대로).
                                                         전후 quota 를 주면 캐글이 실제로 깎은 시간도 함께 적음
                                                         (카드 두 장 실행이 시간을 한 배로 깎는지 두 배로 깎는지 장부에서 바로 확인)
  python3 hours.py quota   <캐글 quota json 파일>      → 그래픽 카드 할당 확인: 있음 0, 없음 3(휴대폰 인증 필요), 못 읽음 4

규칙:
  ① 이번 주(협정 세계시 기준 ISO 주, 월요일 시작) 누적이 25시간에 닿으면 새 실행 없음
  ② 누적 + 이번 최대 시간이 25시간을 넘으면 시작 안 함
  ③ 캐글이 알려 주는 실제 사용량(kaggle quota)이 있으면 그것도 같은 기준으로 봄(둘 중 큰 쪽)
     캐글의 주 시작 시각은 계정마다 다를 수 있어 장부 주와 어긋날 수 있음 → ③이 그 틈을 메움
"""
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

LEDGER = Path(__file__).resolve().parent.parent / "캐글_사용기록.json"
CAP_H = 25.0


def week_key(t=None):
    y, w, _ = datetime.fromtimestamp(time.time() if t is None else t, timezone.utc).isocalendar()
    return f"{y}-W{w:02d}"


def load():
    wk = week_key()
    d = json.loads(LEDGER.read_text(encoding="utf-8")) if LEDGER.exists() else {}
    if d.get("week") != wk:
        hist = d.get("history", [])
        if d.get("week"):
            hist.append({"week": d["week"], "total_hours": d.get("total_hours", 0)})
        d = {"week": wk, "cap_hours": CAP_H, "total_hours": 0.0, "runs": [], "history": hist[-12:]}
    return d


def save(d):
    d["total_hours"] = round(sum(r["hours"] for r in d["runs"]), 3)
    d["left_hours"] = round(CAP_H - d["total_hours"], 3)
    LEDGER.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _hours(v):
    if isinstance(v, (int, float)):
        return float(v)
    m = re.search(r"[\d.]+", str(v or ""))
    return float(m.group()) if m else None


def read_quota(path):
    """kaggle quota --format json 결과에서 그래픽 카드 줄 → (쓴 시간, 전체 시간). 없으면 None."""
    try:
        txt = Path(path).read_text(encoding="utf-8")
        cut = [i for i in (txt.find("["), txt.find("{")) if i >= 0]   # 앞에 붙은 안내 글은 건너뜀
        rows = json.loads(txt[min(cut):])
    except Exception:
        return "못읽음"
    if isinstance(rows, dict):
        rows = rows.get("items") or rows.get("rows") or [rows]
    for r in rows if isinstance(rows, list) else []:
        if str(r.get("resource", "")).upper() == "GPU":
            return _hours(r.get("used")), _hours(r.get("total"))
    return None


def main():
    act = sys.argv[1]
    if act == "quota":
        q = read_quota(sys.argv[2])
        if q == "못읽음":
            print("캐글 할당 정보를 읽지 못함 — 커널 안 그래픽 카드 검사로 넘김")
            sys.exit(4)
        if q is None or not q[1]:
            print("그래픽 카드 할당이 보이지 않음 — 캐글 휴대폰 인증 필요(설정 → 휴대폰 인증) 가능성")
            sys.exit(3)
        print(f"캐글 그래픽 카드 이번 주 {q[0]:.1f}/{q[1]:.0f}시간 사용")
        return
    name, sec = sys.argv[2], float(sys.argv[3])
    d = load()
    need = sec / 3600
    if act == "check":
        total = sum(r["hours"] for r in d["runs"])
        if "--quota" in sys.argv:
            q = read_quota(sys.argv[sys.argv.index("--quota") + 1])
            if isinstance(q, tuple) and q[0] is not None:
                print(f"캐글 실제 사용 {q[0]:.1f}시간")
                total = max(total, q[0])
        print(f"이번 주({d['week']}) 누적 {total:.1f}시간 · 이번 최대 {need:.1f}시간 · 한도 {CAP_H:.0f}시간")
        if total >= CAP_H:
            print("멈춤: 이번 주 누적이 한도에 닿음"); sys.exit(2)
        if total + need > CAP_H:
            print(f"멈춤: 이번 실행 최대 시간이 남은 {CAP_H - total:.1f}시간을 넘음"); sys.exit(2)
        print("시작 가능")
    elif act == "reserve":
        d["runs"].append({"name": name, "start": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()),
                          "state": "예약", "hours": round(need, 3)})
        save(d)
        print(f"예약 {name}: {need:.1f}시간")
    elif act == "settle":
        state = sys.argv[4] if len(sys.argv) > 4 and not sys.argv[4].startswith("--") else "끝"
        extra = {}
        if "--quota-before" in sys.argv and "--quota-after" in sys.argv:
            q0 = read_quota(sys.argv[sys.argv.index("--quota-before") + 1])
            q1 = read_quota(sys.argv[sys.argv.index("--quota-after") + 1])
            if isinstance(q0, tuple) and isinstance(q1, tuple) and None not in (q0[0], q1[0]):
                delta = round(q1[0] - q0[0], 2)
                extra = {"캐글_깎인시간": delta, "깎인비율": round(delta / need, 2) if need > 0 else None}
                print(f"캐글이 깎은 시간 {delta:.2f}시간 · 실행 시간 {need:.2f}시간 · 비율 {extra['깎인비율']}"
                      " (1 근처 = 실행 시간 기준, 2 근처 = 카드 수만큼)")
        for r in reversed(d["runs"]):
            if r["name"] == name and r["state"] == "예약":
                r.update({"state": state, "minutes": round(sec / 60, 1), "hours": round(need, 3), **extra})
                break
        else:
            print(f"예약 없음(주가 바뀌었을 수 있음): {name}")
        save(d)
        print(f"정산 {name}: {sec / 60:.1f}분 · 이번 주 누적 {d['total_hours']:.1f}시간")


if __name__ == "__main__":
    main()
