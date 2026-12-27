# -*- coding: utf-8 -*-
"""공개 도면 공간 구성 검사 — 2026-11-15 대표 「벌크 변환 완료 도면 분석·보고를 안 하는 것 같다」
점수(선·모양이 원본과 맞는지)와 따로, 집으로서 말이 되는지를 전수로 센다 → data/plans/quality.json
(콘솔 아침 보고가 이 파일을 읽어 텔레그램에 싣는다. 도면 자동 공개가 올라올 때마다 사이트 작업 흐름이 다시 돌린다.)
  python tools/plan_quality.py          --목록 을 붙이면 면적 합에 걸린 평형을 갈래별로 모두 보여 준다
"""
import json, glob, os, sys, collections, statistics, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    rows = []
    for f in sorted(glob.glob(os.path.join(ROOT, 'data', 'plans', 'A*.json'))):
        d = json.load(open(f, encoding='utf-8')); code = os.path.basename(f)[:-5]
        for t in d.get('평형', []):
            p = t.get('plan') or {}; rs = p.get('rooms', [])
            try: A = float(t.get('전용') or 0)
            except ValueError: A = 0
            c = collections.Counter(r.get('kind') for r in rs)
            inside = sum(r.get('area', 0) for r in rs if r.get('kind') not in ('발코니', '실외기실', '피트'))
            rows.append(dict(code=code, nm=t.get('이름'), A=A, c=c, score=t.get('점수') or 0,
                             gita=[r.get('area', 0) for r in rs if r.get('kind') == '기타']))
            rows[-1].update(ratio=inside / A if A else None, ratio0=(inside - sum(rows[-1]['gita'])) / A if A else None)   # ratio0: 이름 못 붙인 칸을 뺀 값
    N = len(rows) or 1
    # 2026-12-27 면적 합 기준. 방 넓이는 벽 안쪽만 잰 값이고 전용면적에는 세대 안 칸막이벽이 들어가므로, 합은 1.0 이 아니라 그보다 작은 값에 몰린다.
    #   1.0 을 가운데로 놓고 ±15% 를 보면 벽 몫만으로 1,250여 평형이 아래로 걸렸다 → 아래 문턱은 실제 가운데값에서 15% 아래로 잡는다(값은 돌 때마다 계산).
    #   위로 넘친 것은 이름 못 붙인 「기타」를 뺀 값으로 다시 본다. 빼면 정상인 것은 방이 큰 게 아니라 세대 밖 칸이 섞인 것이라 따로 센다.
    mid = statistics.median([r['ratio'] for r in rows if r['ratio']] or [1]); low, high = mid * .85, 1.15
    under = lambda r: bool(r['ratio']) and r['ratio'] < low
    over = lambda r: bool(r['ratio']) and r['ratio0'] > high
    over_gita = lambda r: bool(r['ratio']) and r['ratio'] > high >= r['ratio0']
    checks = [
        ('둘째 욕실 놓침 의심(75㎡ 이상 · 욕실 1개 · 욕실 크기 「기타」)', lambda r: r['A'] >= 75 and r['c']['욕실'] <= 1 and any(2 <= g <= 6.5 for g in r['gita'])),
        ('주방 없음', lambda r: r['c']['주방'] == 0),
        ('거실 없음', lambda r: r['c']['거실'] == 0),
        ('현관 없음', lambda r: r['c']['현관'] == 0),
        ('방 넓이 합이 전용면적과 15% 넘게 다름', lambda r: under(r) or over(r)),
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
    split = {'모자람': under, '방이_넘침': over, '기타가_커서_넘침': over_gita}
    out['면적합'] = {'가운데값': round(mid, 4), '아래문턱': round(low, 4), '위문턱': high, **{k: sum(map(fn, rows)) for k, fn in split.items()}}
    json.dump(out, open(os.path.join(ROOT, 'data', 'plans', 'quality.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != '걸림'}, ensure_ascii=False)); [print(' ', x['이름'], x['수'], x['비율']) for x in out['걸림']]
    if '--목록' in sys.argv:
        for k, fn in split.items(): [print(k, r['code'], r['nm'], r['A'], round(r['ratio'], 3), round(r['ratio0'], 3), sep='\t') for r in rows if fn(r)]


if __name__ == '__main__':
    main()
