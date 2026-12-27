# -*- coding: utf-8 -*-
"""공개 도면 공간 구성 검사 — 2026-11-15 대표 「벌크 변환 완료 도면 분석·보고를 안 하는 것 같다」
점수(선·모양이 원본과 맞는지)와 따로, 집으로서 말이 되는지를 전수로 센다 → data/plans/quality.json
(콘솔 아침 보고가 이 파일을 읽어 텔레그램에 싣는다. 도면 자동 공개가 올라올 때마다 사이트 작업 흐름이 다시 돌린다.)
  python tools/plan_quality.py          --목록 을 붙이면 면적 합·주방에 걸린 평형을 갈래별로 모두 보여 준다
"""
import json, glob, os, sys, collections, statistics, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KINDS = json.load(open(os.path.join(ROOT, 'tools', 'harness', 'room_kinds.json'), encoding='utf-8'))['종류']      # 종류마다: 합에 넣는지·마루를 까는지


def main():
    rows = []
    for f in sorted(glob.glob(os.path.join(ROOT, 'data', 'plans', 'A*.json'))):
        d = json.load(open(f, encoding='utf-8')); code = os.path.basename(f)[:-5]
        for t in d.get('평형', []):
            p = t.get('plan') or {}; rs = p.get('rooms', [])
            try: A = float(t.get('전용') or 0)
            except ValueError: A = 0
            c = collections.Counter(r.get('kind') for r in rs)
            B = A * float((p.get('척도') or {}).get('보정') or 1)      # 넓이 합과 견줄 값. 축척을 보정한 확장형은 방 합이 전용보다 그 배수만큼 큰 것이 맞다
            inside = sum(r.get('area', 0) for r in rs if KINDS.get(r.get('kind'), {}).get('합', True))
            rows.append(dict(code=code, nm=t.get('이름'), A=A, B=B, c=c, score=t.get('점수') or 0,
                             gita=[r.get('area', 0) for r in rs if r.get('kind') == '기타']))
            rows[-1].update(liv=max([r.get('area', 0) for r in rs if r.get('kind') == '거실'] or [0]), kit=sum(r.get('area', 0) for r in rs if r.get('kind') == '주방'))
            rows[-1].update(ratio=inside / B if A else None, ratio0=(inside - sum(rows[-1]['gita'])) / B if A else None, big=bool(A) and B > A and inside / A > 1.3)   # ratio0: 이름 못 붙인 칸을 뺀 값
    N = len(rows) or 1
    # 2026-12-27 면적 합 기준. 방 넓이는 벽 안쪽만 잰 값이고 전용면적에는 세대 안 칸막이벽이 들어가므로, 합은 1.0 이 아니라 그보다 작은 값에 몰린다.
    #   1.0 을 가운데로 놓고 ±15% 를 보면 벽 몫만으로 1,250여 평형이 아래로 걸렸다 → 아래 문턱은 실제 가운데값에서 15% 아래로 잡는다(값은 돌 때마다 계산).
    #   위로 넘친 것은 이름 못 붙인 「기타」를 뺀 값으로 다시 본다. 빼면 정상인 것은 방이 큰 게 아니라 세대 밖 칸이 섞인 것이라 따로 센다.
    mid = statistics.median([r['ratio'] for r in rows if r['ratio']] or [1]); low, high = mid * .85, mid * 1.15
    #   같은 날 독립 감시 지적: 위쪽만 전용의 115% 로 두면 비대칭이다 → 위 문턱도 같은 가운데값에서 같은 폭(15%)으로 본다.
    under = lambda r: bool(r['ratio']) and r['ratio'] < low
    over = lambda r: bool(r['ratio']) and r['ratio0'] > high
    over_gita = lambda r: bool(r['ratio']) and r['ratio'] > high >= r['ratio0']
    # 「주방 없음」의 대부분은 주방과 거실 사이에 벽이 없어 한 칸(거실)으로 잡힌 것이다. 주방이 따로 있는 평형의 (거실+주방) 몫과 견줘,
    #   거실이 그 아래 10% 선보다 크면 주방이 거실에 들어 있는 것으로 보고, 거실이 작거나 아예 없으면 주방을 놓친 것으로 의심한다.
    share = sorted((r['liv'] + r['kit']) / r['B'] for r in rows if r['A'] and r['liv'] and r['kit']); cut = share[len(share) // 10] if share else 0
    no_kit = lambda r: r['c']['주방'] == 0
    open_kit = lambda r: no_kit(r) and bool(r['A']) and r['liv'] / r['B'] >= cut
    checks = [
        ('둘째 욕실 놓침 의심(75㎡ 이상 · 욕실 1개 · 욕실 크기 「기타」)', lambda r: r['A'] >= 75 and r['c']['욕실'] <= 1 and any(2 <= g <= 6.5 for g in r['gita'])),
        ('주방 없음', lambda r: no_kit(r) and not open_kit(r)),
        ('거실 없음', lambda r: r['c']['거실'] == 0),
        ('현관 없음', lambda r: r['c']['현관'] == 0),
        ('방 넓이 합이 전용면적과 15% 넘게 다름', lambda r: under(r) or over(r)),
        ('이름 못 붙인 「기타」 때문에 방 넓이 합이 넘침', over_gita),
        ('축척을 보정한 확장형의 방 넓이 합이 전용의 1.3배 넘음', lambda r: r['big']),
        ('이름 못 붙인 「기타」 5㎡ 넘음', lambda r: sum(r['gita']) >= 5),
        ('59~75㎡ 욕실 1개(원본 확인 필요)', lambda r: 59 <= r['A'] < 75 and r['c']['욕실'] <= 1),
    ]
    out = {'때': datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).strftime('%Y-%m-%d %H:%M'),
           '평형': len(rows), '단지': len({r['code'] for r in rows}),
           '점수_가운데': statistics.median([r['score'] for r in rows]) if rows else 0, '걸림': []}
    for name, fn in checks:
        hit = [r for r in rows if fn(r)]
        out['걸림'].append({'이름': name, '수': len(hit), '비율': round(len(hit) / N * 100, 1), '보기': ['%s %s' % (r['code'], r['nm']) for r in hit[:12]]})
    # 콘솔은 「걸림」만 읽는다. 갈래별 수는 여기 따로 두고, 전체 목록은 --목록 으로 화면에만 낸다
    split = {'아래_모자람': under, '위_넘침': over, '기타_때문에_넘침': over_gita}
    out['면적합'] = {'가운데값': round(mid, 4), '아래문턱': round(low, 4), '위문턱': round(high, 4), **{k: sum(map(fn, rows)) for k, fn in split.items()}}
    kit = {'거실과_한_칸': open_kit, '놓침_의심': lambda r: no_kit(r) and not open_kit(r)}
    out['주방'] = {'거실_몫_기준': round(cut, 4), **{k: sum(map(fn, rows)) for k, fn in kit.items()}}
    split.update({'주방_놓침_의심': kit['놓침_의심']})
    json.dump(out, open(os.path.join(ROOT, 'data', 'plans', 'quality.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != '걸림'}, ensure_ascii=False)); [print(' ', x['이름'], x['수'], x['비율']) for x in out['걸림']]
    if '--목록' in sys.argv:
        for k, fn in split.items(): [print(k, r['code'], r['nm'], r['A'], round(r['ratio'], 3), round(r['ratio0'], 3), sep='\t') for r in rows if fn(r)]


if __name__ == '__main__':
    main()
