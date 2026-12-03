# -*- coding: utf-8 -*-
r"""확정값 (2026-12-03 22:05 감독, 대표 「이것도 근본적으로 바꾸고」)

까닭: 가까운 컷 깊이 세기를 0.5 로 확정했는데(21:46), 그 전에 만들어 둔 주문·일꾼이 세기 1.0~1.2 로 계속 그려 시운전 4장·경량 비교 3장을 버렸다.
      확정을 「말(지시문·대화)」로만 전해서 생긴 일이다 → 확정값을 파일 한 곳(설정\확정값.json)에 두고, 그리는 도구가 **그리는 순간** 읽어서 맞춘다.
      주문을 언제 누가 만들었든 확정값이 이긴다. 일부러 다른 값을 시험할 때만 주문 항목에 "시험값고정": true 를 적는다.
쓰는 곳: 깊이제어시험.py(경량판시험도 이것을 거친다)의 계획 단계. 일꾼 지시문(SDK작업띄우기)에도 이 파일을 먼저 읽으라고 적는다.
컷 종류 가르기: 깊이 지도(인형만 찍힌 그림)에서 인형이 차지한 자리로 — 인형 높이가 화면의 60% 이상이고 화면 아래 끝에 닿으면 「가까운컷」, 아니면 「먼컷」.
"""
import json, os
import numpy as np
from PIL import Image
FILE = r"D:\art_train\설정\확정값.json"


def 읽기():
    try: return json.load(open(FILE, encoding="utf-8"))
    except Exception: return {}


def 인형자리(path):
    a = np.asarray(Image.open(path).convert("L")).astype(int)
    v, c = np.unique(a, return_counts=True); bg = int(v[c.argmax()])
    m = np.abs(a - bg) > 8
    if not m.any(): return {"높이비": 0.0, "아래닿음": False, "넓이비": 0.0}
    ys = np.where(m.any(axis=1))[0]; H = a.shape[0]
    return {"높이비": round(float(ys[-1] - ys[0] + 1) / H, 3), "아래닿음": bool(ys[-1] >= H - 3), "넓이비": round(float(m.mean()), 3)}


def 컷종류(path):
    s = 인형자리(path)
    if s["넓이비"] >= 0.8: return "배경", s   # 세트 깊이(화면 전체) — 인물 규칙을 적용하지 않는다
    return ("가까운컷" if s["높이비"] >= 0.6 and s["아래닿음"] else "먼컷"), s


def 깊이맞춤(g, 깊이경로):
    """주문 항목 g 의 깊이 세기·끝을 확정값에 맞춘다. 돌려줌: (세기, 시작, 끝, 설명 또는 None)"""
    s = float(g.get("깊이세기") or 0); a = float(g.get("깊이시작") or 0.0); e = float(g.get("깊이끝") if g.get("깊이끝") is not None else 1.0)
    if g.get("시험값고정"): return s, a, e, None
    c = (읽기().get("깊이제어") or {})
    try: kind, st = 컷종류(깊이경로)
    except Exception as ex: return s, a, e, f"컷 종류 못 가름 {ex}"
    r = c.get(kind)
    if not r: return s, a, e, None
    lo, hi = r.get("세기", [s, s]); ee = r.get("끝", e)
    ns = min(max(s, lo), hi)
    if abs(ns - s) > 1e-6 or abs(ee - e) > 1e-6:
        return ns, a, ee, f"확정값 적용({kind}, 높이비 {st['높이비']}): 세기 {s}→{ns} · 끝 {e}→{ee}"
    return s, a, e, None
