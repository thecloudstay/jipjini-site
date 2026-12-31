# -*- coding: utf-8 -*-
"""데이터 카탈로그·자료 판매 쪽 숫자를 저장소 자료에서 직접 세어 data/catalog/numbers.json 에 적는다 (2026-12-26).
   손으로 적은 숫자를 두지 않는다. 저장소에서 셀 수 없는 것(건축물대장 결합 수)만 「따로 확인한 값」에 날짜와 함께 둔다.
   쓰는 법: python3 tools/catalog_data.py   → 이어서 live_numbers.py(글자 채우기) · catalog_page.py(카탈로그 쪽)"""
import collections, glob, gzip, json, os, subprocess
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = os.path.join(ROOT, 'data')
J = lambda *p: json.load(open(os.path.join(D, *p), encoding='utf-8'))
# 슈퍼베이스 apt_complexes 에서 ledger_status = '연동 완료(간이)' 를 센 값. 다시 세면 날짜와 함께 고친다.
#   원천 단지 목록은 10,245곳이고 지도(find.json)에는 구역을 못 찾은 3곳이 빠진 10,242곳이 올라 있다.
CHECKED = {'단지_원천': 10245, '단지_원천_시도': {'경기': 5682, '서울': 3419, '인천': 1144}, '건축물대장_결합': 9984, '센_날': '2026-12-26'}
# 평면도 보유 수. 원본 그림은 저장소에 없어 대표 컴퓨터의 그림 파일을 직접 세어 옮긴다(2026-12-27 다시 셈).
#   정의: 평면도 그림 파일을 실제로 받아 둔 단지와 그 주택형(전용면적과 이름이 같은 것은 하나). 다른 단지 그림으로 확인되어 보류한 것(data/plans/hold.json),
#   같은 주택형의 둘째 그림, 평면이 아닌 그림, 목록에만 있고 그림이 없는 단지는 뺀다.
#   앞서 쓴 7,462·36,042 는 12-26 보류분을 빼지 않고, 따로 둔 폴더의 그림을 빠뜨린 값이었다.
#   지도 자료(data/apt)의 「평면 확보」 7,550 은 보류 단지를 넣고 있고 평형 수도 처음 받은 때 값이라 쓰지 않는다. 다시 세면 이 줄만 고친다.
# 이 두 값은 공개 자료(numbers.json)에 싣지 않는다. 한 화면에 「전체」와 「모은 것」 두 분모가 생겨 2026-12-27 에 뺐다. 공개 수보다 작지 않은지 볼 때만 쓴다
HAVE = {'보유_단지': 7453, '보유_평형': 48049, '보유_센_날': '2026-12-31'}      # 받아 둔 그림 수: 주택형의 첫째 그림 36,109 + 둘째 그림 11,940
SIDO_FIX = {'A10019837': '서울'}   # 지도 목록에 없어 지역이 비는 단지. 원천 목록에는 서울 강서구 등촌동
BANDS = [(40, '40㎡ 이하'), (60, '40~60㎡'), (85, '60~85㎡'), (102, '85~102㎡'), (135, '102~135㎡'), (1e9, '135㎡ 넘음')]


def main():
    opened = J('plans', 'opened.json'); last = opened[-1]
    grew = next((opened[i]['날'] for i in range(len(opened) - 1, 0, -1) if opened[i]['평형'] != opened[i - 1]['평형']), opened[0]['날'])
    lst = J('plans', 'open.json')['목록']; idx = J('apt', 'index.json')['합계']
    find = J('apt', 'find.json')
    sido, stype, year = collections.Counter(), collections.Counter(), collections.Counter()
    for r in lst:
        s = r[2].split()[0] if r[2] else SIDO_FIX.get(r[0], '미분류')
        sido[s] += 1; stype[s] += r[6]
        y = str(r[4] or '')[:4]
        year['확인 안 됨' if not y.isdigit() else '1989년 이전' if int(y) < 1990 else '%s년대' % (y[:3] + '0')] += 1
    band = collections.Counter(); score = collections.Counter(); scores = []; balcony = bal_area = xy = n = by_dim = by_area = pend = 0; miss = collections.Counter(); form = collections.Counter(); ext = 0
    for f in glob.glob(os.path.join(D, 'plans', 'A*.json')):
        for t in json.load(open(f, encoding='utf-8')).get('평형') or []:
            n += 1; a = float(t.get('전용') or 0); band[next(nm for lim, nm in BANDS if a <= lim) if a else '확인 안 됨'] += 1
            s = t.get('점수') or 0; scores.append(s); score['95점 이상' if s >= 95 else '90~94점' if s >= 90 else '85~89점' if s >= 85 else '85점 미만'] += 1
            R = t['plan'].get('rooms') or []; B = [r for r in R if r.get('kind') == '발코니']
            form[(t.get('형') or {}).get('구분', '구분 전')] += 1; pend += t.get('등급') == '검수 전'; ext += t.get('도면') == '확장형'; way = (t['plan'].get('척도') or {}).get('방식'); by_dim += way == '치수'; by_area += way == '면적'
            k = collections.Counter(r.get('kind') for r in R); gita = [r.get('area') or 0 for r in R if r.get('kind') == '기타']
            for nm in ('거실', '주방', '현관', '욕실'): miss[nm] += not k[nm]
            miss['문'] += not t['plan'].get('문'); miss['기타5'] += sum(gita) > 5; miss['둘째욕실'] += a >= 75 and k['욕실'] <= 1 and any(2 <= g <= 6.5 for g in gita)
            balcony += bool(B); bal_area += bool(B) and all((r.get('area') or 0) > 0 for r in B); xy += bool(R) and all(r.get('pts') for r in R)
    scores.sort()
    cad = collections.defaultdict(set)
    for f in os.listdir(os.path.join(D, 'cad')): b, e = f.rsplit('.', 1); cad[b].add(e)
    bids = set()
    for f in glob.glob(os.path.join(D, 'acb', 'bid', 'all_*.json.gz')): bids |= {b['bidNum'] for b in json.loads(gzip.open(f).read())}
    tk = J('takeoff-map.json'); q = J('plans', 'quality.json'); acb = J('acb', 'meta.json'); rq = J('real-quotes.json'); rp = J('repair-prices.json')['items']
    qty = json.loads(subprocess.run(['node', os.path.join(ROOT, 'tools', 'catalog_count.js')], capture_output=True, text=True, check=True).stdout)
    assert HAVE['보유_단지'] >= len(lst) and HAVE['보유_평형'] >= n, '보유 수가 공개 수보다 적음. 대장에서 다시 세어 HAVE 를 고친다'
    assert n == qty['평형'] == last['평형'] == sum(r[6] for r in lst), ('공개 평형 수가 파일마다 다름', n, qty['평형'], last['평형'], sum(r[6] for r in lst))
    od = lambda c, keys: [[k, c[k]] for k in keys if c.get(k)]
    out = {'기준일': last['날'], '마지막_공개': grew, '열린_단지': len(lst), '열린_평형': n, '전체_단지': len(find), 
           '시도별': [[s, CHECKED['단지_원천_시도'][s], sido[s], stype[s]] for s in ('경기', '서울', '인천')], '시도_미분류': [sido['미분류'], stype['미분류']],
           '면적대': od(band, [b for _, b in BANDS] + ['확인 안 됨']), '준공': od(year, ['1989년 이전', '1990년대', '2000년대', '2010년대', '2020년대', '확인 안 됨']),
           '없음': dict(miss), '축척_치수': by_dim, '축척_전용면적': by_area, '축척_확인안됨': n - by_dim - by_area, '단지_원천': CHECKED['단지_원천'],
           '점수': od(score, ['95점 이상', '90~94점', '85~89점', '85점 미만']), '점수_가운데': scores[n // 2], '점수_최저': scores[0],
           '물량': qty, '형_기본형': form['기본형'], '형_확장형': form['확장형'], '형_구분전': form['구분 전'], '확장형_도면': ext, '검수전_평형': pend, '정식_평형': n - pend, '방경계_평형': xy, '발코니_평형': balcony, '발코니_없음': n - balcony, '발코니_면적값': bal_area,
           '캐드_평형': sum(v >= {'dxf', 'dwg'} for v in cad.values()), '공종': len(tk['works']), '공종_항목': len(tk['items']), '공종_산식': sum(bool(v.get('mats') or v.get('labor')) for v in tk['items'].values()),
           '관리비_단지': acb['단지'], '관리비_기준월': acb['기준월'], '입찰_건': len(bids), '입체_단지': len(glob.glob(os.path.join(D, 'acb', 'd3', 'A*.json'))),
           '실견적_건': rq['count'], '단가_항목': len(rp), '단가_표본항목': sum(v['n'] > 0 for v in rp.values()), '단가_기준일': J('repair-prices.json')['updated'], '준공확인_단지': sum(str(r[4])[:4].isdigit() for r in find), '세대확인_단지': sum(bool(r[5]) for r in find),
           '방넓이합_비율': round(q['면적합']['가운데값'] * 100), '구성검사': {x['이름']: [x['수'], x['비율']] for x in q['걸림']}, '구성검사_때': q['때'], '따로_확인한_값': CHECKED}
    os.makedirs(os.path.join(D, 'catalog'), exist_ok=True)
    json.dump(out, open(os.path.join(D, 'catalog', 'numbers.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('카탈로그 숫자', out['기준일'], '단지', len(lst), '평형', n)


if __name__ == '__main__': main()
