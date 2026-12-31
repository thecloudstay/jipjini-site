# -*- coding: utf-8 -*-
r"""「이 그림이 정말 이 단지 것인가」 검사 (2026-12-28 전수조사: 이웃 단지 평면이 섞인 채 12단지 27평형이 공개돼 있었다).
   원인: 수집 때 화면에 들어온 응답을 단지 번호 확인 없이 모두 모아, 이웃 단지의 평형·그림이 이 단지 것으로 저장됐다.
   앞 검사(area_bins)는 같은 그림을 둘이 쓸 때 「없는 넓이」만 막아, 아래 셋은 빠져나갔다.
     1 그림 주소에 적힌 단지 번호가 이 단지와 다름     411_12864_1_109A_….jpg 의 둘째 칸
     2 수집 번호가 다른 단지와 같은 그림을 쓰는데 넓이로도 주인을 가릴 수 없음
     3 이미 섞임이 확인된 단지(hold.json 에 「평형」 칸이 있음)에서, 혼자 쓰는 그림이라도 국토부 자료에 없는 넓이
     4 세대가 거의 한 넓이 구간에 몰린 단지인데, 평형 전용이 단지 평균의 1.6배를 넘음. 원룸 단지에 실제로 큰 집이 몇 채 있는 곳이 있어, 그림을 다른 단지와 같이 쓰거나 섞임이 확인된 단지에만 본다(독립 감사: 원룸·임대 단지에 붙은 59·84㎡)
   보류 목록에 나중에 오른 평형은 sweep() 이 이미 공개된 것까지 내린다.
   국토부 넓이 자료는 새 아파트에서 틀린 곳이 있어 3을 모든 단지에 쓰지 않는다. 수집 번호를 모르면 막지 않는다."""
import json, os, re


def numbers(ledger):
    """수집 대장(plan_ledger.json) → {단지코드: 수집 번호}"""
    try: return {r['단지코드']: str(r.get('네이버번호') or '') for r in json.load(open(ledger, encoding='utf-8')) if r.get('단지코드')}
    except (OSError, ValueError, TypeError): return {}


def url_number(url):
    m = re.match(r'\d{2,3}_(\d+)_\d+[_.]', str(url or '').rsplit('/', 1)[-1])
    return m.group(1) if m else ''


def too_big(row, area):
    """area_bins 줄 [구간 네 개, 세대수, 전용 합]. 자료가 앞뒤가 안 맞으면 판단하지 않는다"""
    if not row or not area: return False
    b, n, priv = row; s = sum(b)
    if s <= 0 or n <= 0 or priv <= 0 or abs(s - n) > max(2, .02 * n) or max(b) < .98 * s: return False
    i = b.index(max(b)); lo, hi = (0, 60, 85, 135)[i], (60, 85, 135, 400)[i]; m = priv / n
    return lo * .95 <= m <= hi * 1.05 and area > 1.6 * m


def sweep(PL, HOLD):
    """보류 목록에 있는데 아직 공개돼 있는 평형을 내린다 → 내린 열쇠들"""
    out = []
    for c, h in HOLD.items():
        f = os.path.join(PL, c + '.json')
        if not os.path.exists(f): continue
        P = json.load(open(f, encoding='utf-8')); keep = [t for t in P['평형'] if '평형' in h and (t['이름'][:-2] if t.get('도면') == '확장형' else t['이름']) not in h['평형']]
        if len(keep) == len(P['평형']): continue
        out += ['%s_%s' % (c, t['이름']) for t in P['평형'] if t not in keep]; P['평형'] = keep
        if keep: json.dump(P, open(f, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
        else: os.remove(f)
    return out


def why(code, name, url, users, no, area_of, HOLD, row=None, area=0):
    """막을 까닭. 없으면 ''.  users: 같은 그림을 쓰는 단지코드들, no: 수집 번호표, area_of(단지코드) → area_bins.verdict"""
    me = no.get(code) or ''; u = url_number(url)
    if (set(users) - {code} or '평형' in (HOLD.get(code) or {})) and too_big(row, area): return '단지 평균보다 너무 넓음'
    if u and me and u != me: return '그림 주소의 단지 번호가 다름(%s)' % u
    if u and u == me: return ''
    h = HOLD.get(code) or {}
    if '평형' in h and area_of(code) == '없는 넓이': return '섞임이 확인된 단지에 없는 넓이'
    for c in sorted(set(users) - {code}):
        o = no.get(c) or ''; hc = HOLD.get(c)
        if not me or not o or o == me: continue                                  # 번호를 같이 쓰는 임대·분양 짝은 area_bins 가 본다
        if hc and ('평형' not in hc or name in hc['평형']): continue              # 상대가 이미 보류됨
        if area_of(c) != '없는 넓이': return '다른 단지(%s)와 같은 그림이고 주인을 가릴 수 없음' % c
    return ''
