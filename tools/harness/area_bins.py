# -*- coding: utf-8 -*-
r"""「그 단지에 없는 넓이」 검사 (2026-12-26 독립 감사: 임대 단지에 분양 단지의 84·114㎡ 평면이 붙은 채 46평형이 공개돼 있었다).
   국토부 공동주택 기본정보에는 단지마다 세대 넓이 구간(60㎡ 이하 / 60~85 / 85~135 / 135 초과)별 세대수가 있다.
   평형의 전용면적이 든 구간에 한 세대도 없으면 그 단지에 없는 평면이다.
   원인: 앞 검사는 「수집 번호가 서로 다른 단지끼리」 그림이 겹칠 때만 넓이를 봤다. 임대·분양이 번호 하나를 같이 쓰면 건너뛰었다.
   그래서 여기서는 번호를 보지 않는다 — 같은 그림을 다른 단지도 쓰면 무조건 넓이를 본다.
   자료가 비었거나(구간 합 0) 앞뒤가 안 맞으면(구간 합 ≠ 세대수, 세대당 평균 전용이 구간 밖) 막지 않고 목록만 남긴다."""
import json, os
KEYS = ('kaptMparea60', 'kaptMparea85', 'kaptMparea135', 'kaptMparea136'); LO, HI = (0, 60, 85, 135), (60, 85, 135, 400)


def load(src, cache):
    """국토부 자료 → {단지코드: [구간 네 개, 세대수, 전용면적 합]}. 원본이 커서 추려 둔 것(cache)을 쓰고, 원본이 새로우면 다시 추린다"""
    try:
        if os.path.getmtime(cache) >= os.path.getmtime(src): return json.load(open(cache, encoding='utf-8'))
    except (OSError, ValueError): pass
    num = lambda v: float(v or 0); out = {}
    for r in json.load(open(src, encoding='utf-8')):
        b = r.get('basisRaw') or {}
        out[r['complexNo']] = [[num(b.get(k)) for k in KEYS], num(b.get('kaptdaCnt') or r.get('households')), num(b.get('privArea'))]
    json.dump(out, open(cache, 'w', encoding='utf-8'), ensure_ascii=False); return out


def verdict(row, area):
    """'있음' · '없는 넓이' · '자료 없음' · '자료 의심'. 경계(60·85·135)에서 1㎡ 안쪽은 양쪽 구간을 다 본다"""
    if not row or not area or sum(row[0]) <= 0: return '자료 없음'
    b, n, priv = row
    if any(c > 0 and lo - 1 < area <= hi + 1 for c, lo, hi in zip(b, LO, HI)): return '있음'
    if n <= 0 or abs(sum(b) - n) > max(2, .02 * n): return '자료 의심'
    if priv > 0:      # 세대당 평균 전용이 구간으로 낼 수 있는 값이어야 한다
        lo, hi = (sum(c * x for c, x in zip(b, L)) / sum(b) for L in (LO, HI))
        if not lo * .95 <= priv / n <= hi * 1.05: return '자료 의심'
    return '없는 넓이'
