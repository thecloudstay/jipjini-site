# -*- coding: utf-8 -*-
r"""캐글 그림 배정 — 한 회차 주문을 「캐글」과 「집(대표 컴퓨터)」으로 나누고 예상 시간을 잰다(대표 컴퓨터에서, 창 없이 부름).

  python draw_assign.py <회차> [--단계 완성] [--art D:\art_train] [--문턱 10] [--장부 <캐글_사용기록.json>] [--주문 <파일>]

기본 규칙(2026-12-01 대표 「캐글 가능한 것들 모두 시킬 것」):
  ① 주문 「어디서」 = 캐글 / 집 이 적혀 있으면 그대로(단, 캐글에서 못 하는 주문은 집).
  ② 비어 있으면: 이번 회차에서 캐글로 갈 수 있는 장이 「문턱」(기본 10장) 이상이면 캐글, 아래면 집(급한 몇 장 시험).
  ③ 캐글에서 못 하는 것 → 집: 3D 인형 주문 · 연구용 자료 · 큐원 주문(그림 고치기 형식) — 큐원은 T4 에서 「불확실」이라 대표 컴퓨터 유지.
  ④ 주간 장부: 이번 주 누적 + 이번 예상(여유 1.25배 + 고정 시간)이 25시간을 넘으면, 남은 시간에 들어가는 장만 캐글, 넘치는 장은 집.
내놓는 것: D:\art_train\주문\<회차>_배정.json · <회차>_캐글ids.txt · <회차>_집ids.txt
  → 캐글 몫은 그리기_올리기_캐글.ps1 이 묶어 올리고, 집 몫은 요청 {"작업":"실행","파일":"집그리기","인자":[회차, 단계]} 로 대표 컴퓨터가 그림.
"""
import argparse
import json
import math
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

CAP_H = 25.0
FIXED_H = 0.35          # 캐글 줄 서기·공책 뜨기·설치·모델 받기(약 15~20분) + 결과 정리
SAFETY = 1.25
CARDS = 2
# T4 한 장 초(1메가픽셀 기준 — 대표 컴퓨터 3060 실측 대비 약 1.5배로 잡은 추정. 첫 연결 시험의 결과.json 장당초로 고칠 것)
SEC = {"배경": 80.0, "사물": 50.0, "인물": 110.0}
KAGGLE_ONLY_NOT = ("인형",)


def jload(p, d=None):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8-sig"))
    except Exception:
        return d


def kind(o):
    if o.get("인물"):
        return "인물"
    if o.get("종류") == "배경" or o.get("깊이") or o.get("윤곽"):
        return "배경"
    return "사물"


def sec_of(o, R, stage):
    S = (R.get("단계") or {}).get(stage) or {"w": 832, "h": 1216, "steps": 28}
    w, h = (list(o.get("크기") or [S.get("w", 832), S.get("h", 1216)]) + [None])[:2]
    mp = (int(w) * int(h or w)) / 1_048_576
    steps = S.get("steps", 28) / 28
    return SEC[kind(o)] * max(0.4, mp) * steps


def home_reason(o):
    s = json.dumps(o, ensure_ascii=False)
    if o.get("인형"):
        return "3D 인형"
    if "연구:" in s or o.get("연구자료"):
        return "연구용 자료"
    return None


def week_used(ledger):
    d = jload(ledger, {}) if ledger else {}
    y, w, _ = datetime.now(timezone.utc).isocalendar()
    if not d or d.get("week") != f"{y}-W{w:02d}":
        return 0.0
    return float(sum(r.get("hours", 0) for r in d.get("runs", [])))


def plan(orders, R, stage, used, gate=10, retouch=None):
    """(캐글 ids, 집 ids, 까닭, 예상) — 순수 계산(점검용)."""
    home, why, cand = [], {}, []
    if retouch is not None:                     # 덧칠 주문: 장수 = 그림 × 세기
        n = len(retouch.get("그림") or []) * len(retouch.get("세기") or [0.45])
        per = 15 + 60 * max(float(s) for s in (retouch.get("세기") or [0.45]))
        est = n * per / 3600 / CARDS * SAFETY + FIXED_H
        go = n >= gate and used + est <= CAP_H
        return {"캐글": ["전체"] if go else [], "집": [] if go else ["전체"], "까닭": {} if go else {"전체": "장수 문턱 미만 또는 25시간 초과"},
                "예상시간": round(est, 2), "최대분": int(math.ceil(est * 60 / 10) * 10) if go else 0}
    for o in orders:
        oid = o.get("id")
        r = home_reason(o)
        where = str(o.get("어디서") or "").strip()
        if r:
            home.append(oid); why[oid] = r
        elif where == "집":
            home.append(oid); why[oid] = "주문서 「어디서」=집"
        else:
            cand.append((oid, where, sec_of(o, R, stage)))
    forced = [c for c in cand if c[1] == "캐글"]
    blank = [c for c in cand if c[1] != "캐글"]
    go = list(forced)
    if len(cand) >= gate:
        go += blank
    else:
        for oid, _, _ in blank:
            home.append(oid); why[oid] = f"캐글 갈 장이 {len(cand)}장(문턱 {gate}장 미만) — 급한 몇 장은 집"
    # 25시간 한도: 들어가는 장만
    left_h = CAP_H - used - FIXED_H
    take, acc = [], 0.0
    for oid, _, s in go:
        h = s / 3600 / CARDS * SAFETY
        if acc + h <= left_h:
            take.append(oid); acc += h
        else:
            home.append(oid); why[oid] = f"이번 주 캐글 한도(25시간, 이미 {used:.1f}시간) 초과 — 집"
    est = acc + (FIXED_H if take else 0)
    max_min = int(math.ceil(est * 60 / 10) * 10) if take else 0
    if max_min > 11 * 60:                           # 한 번 최대 12시간 — 넘으면 앞쪽만(다음 실행이 이어 그림)
        max_min = 11 * 60
    return {"캐글": take, "집": home, "까닭": why, "예상시간": round(est, 2), "최대분": max_min}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("회차")
    ap.add_argument("--단계", default="완성")
    ap.add_argument("--art", default=r"D:\art_train")
    ap.add_argument("--문턱", type=int, default=10)
    ap.add_argument("--장부", default="")
    ap.add_argument("--주문", default="")
    a = ap.parse_args()
    art = Path(a.art)
    src = Path(a.주문) if a.주문 else art / "주문" / (a.회차 + ".json")
    raw = jload(src)
    if raw is None:
        sys.exit(f"주문 파일을 읽지 못함: {src}")
    R = jload(art / "규격서" / "지시어.json", {}) or {}
    used = week_used(a.장부)
    if isinstance(raw, dict) and raw.get("그림") and raw.get("세기") is not None and not raw.get("주문"):
        res = plan([], R, a.단계, used, a.문턱, retouch=raw)
    elif isinstance(raw, dict) and raw.get("그림") and not raw.get("주문"):
        res = {"캐글": [], "집": ["전체"], "까닭": {"전체": "큐원 그림 고치기 주문 — T4 에서 「불확실」, 대표 컴퓨터 유지"}, "예상시간": 0, "최대분": 0}
    else:
        orders = raw.get("주문", []) if isinstance(raw, dict) else raw
        done = art / "결과" / a.회차 / a.단계
        orders = [o for o in orders if o.get("id") and not (done / f"{o['id']}.png").exists()]
        res = plan(orders, R, a.단계, used, a.문턱)
    res.update({"회차": a.회차, "단계": a.단계, "이번주사용": round(used, 2), "만든때": time.strftime("%Y-%m-%d %H:%M")})
    d = art / "주문"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{a.회차}_배정.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    (d / f"{a.회차}_캐글ids.txt").write_text("\n".join(res["캐글"]) + "\n", encoding="utf-8")
    (d / f"{a.회차}_집ids.txt").write_text("\n".join(res["집"]) + "\n", encoding="utf-8")
    print(f"배정 {a.회차}: 캐글 {len(res['캐글'])}장(예상 {res['예상시간']}시간, 최대 {res['최대분']}분) · 집 {len(res['집'])}장 · 이번 주 사용 {used:.1f}/{CAP_H:.0f}시간")
    return 0


if __name__ == "__main__":
    sys.exit(main())
