# -*- coding: utf-8 -*-
"""새 상품군(단지·건물, 공용부 공사, 관리비·운영, 공사비·시방) 쪽에 쓸 수를 세어 data/catalog/goods.json 에 적는다 (2026-12-27).
   판매 파일은 저장소에 없다. 그 파일이 있는 곳에서 손으로 한 번 돌리고, 쪽은 goods.json 만 읽는다.
   goods.json 은 누구나 볼 수 있다 → 낙찰 금액은 앞 한 자리와 자릿수만, 단지 이름은 앞 두 글자만 남긴 글자로 바꿔 적는다. 응찰 업체·관리 업체 이름은 적지 않는다.
   쓰는 법: python3 tools/goods_count.py --facade <외벽 판매본 폴더> --base <단지기본자료.csv> --rules <시방 규칙 rules.json> --docs <근거 문서 register.json> --plan <방별 면적표 견본.csv> --samples <견본 단지 번호 셋> --fee <관리비 견본 단지 번호>
   견본 단지의 번호는 이 저장소에 적지 않는다. 구, 준공 연도, 세대수를 함께 적으면 한 곳으로 좁혀지므로 범위로만 적는다(2026-12-27 바깥 감사)"""
import argparse, collections as C, csv, glob, gzip, json, os, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); A = os.path.join(ROOT, 'data', 'acb')
rd = lambda f: list(csv.DictReader(open(f, encoding='utf-8-sig')))
J = lambda *p: json.load(open(os.path.join(ROOT, 'data', *p), encoding='utf-8'))
at = lambda L, p: sorted(L)[int(len(L) * p)]                                   # 아래에서 p 자리
hide = lambda v: re.sub(r'\d', '■', f'{int(v):,}'.replace(f'{int(v):,}'[0], '\0', 1)).replace('\0', f'{int(v):,}'[0]) + '원'
era = lambda y: f'{int(y) // 10 * 10}년대 ' + ('초' if int(y) % 10 < 5 else '말')                    # 준공 연도 → 2000년대 초
band = lambda h: (lambda lo: f'{lo:,}~{lo + 200:,}세대')((int(h) - 100) // 200 * 200 + 100)     # 세대수 → 500~700세대
empty = lambda v: str(v if v is not None else '').strip() in ('', '0', '0.0')                  # 빈칸 한 글자와 0 은 값이 아니다
NOFIRM = ('자치', '자치관리', '없음', '관리소장', '입주자대표회의', 'shy', 'csk')                  # 관리 업체 칸에 적혔지만 업체 이름이 아닌 것
two = lambda s: s.replace(' ', '')[:2] + '■■■'
SIDO = {'서울특별시': '서울', '경기도': '경기', '인천광역시': '인천'}
# 입찰 제목으로 나눈 종류. 위에서부터 먼저 맞는 것 하나
KIND = [('승강기 공사·부품 교체', r'(승강기|엘리베이터|엘레베이터|E/?L).*(교체|공사|설치|리모델링|보수|수선)(?!.*유지)'), ('승강기 유지관리', r'승강기|엘리베이터|엘레베이터'),
        ('옥상·방수', r'방수|옥상|누수|슁글|싱글|지붕'), ('지하주차장 바닥', r'주차장.*(바닥|에폭시|도장|우레탄)|에폭시'), ('외벽·도장', r'도장|외벽|균열|크랙|페인트|재도장'), ('주차 설비', r'주차'), ('감시 카메라·통신', r'CCTV|씨씨|카메라|통신|네트워크|인터폰|로비폰|출입'),
        ('소방', r'소방|소화|화재|스프링클러'), ('배관·급수·난방', r'배관|급수|펌프|난방|보일러|열교환|오수|저수조|정화조|부스터|온수|배수'), ('전기·조명', r'전기|변압|수전|조명|LED|엘이디|발전기|태양광'), ('경비', r'경비|보안'), ('청소·소독', r'청소|미화|소독|방역'),
        ('조경·수목', r'조경|수목|전지|전정|교목|예초|잔디'), ('재활용·헌옷 수거', r'재활용|헌옷|수거|폐기물'), ('위탁관리', r'주택관리|위탁관리')]

PICK = ('demo-03', 'plumb-02', 'elec-05', 'carp-02', 'wp-03', 'tile-02', 'paint-02', 'paper-03')   # 공개 쪽에 보일 시방 규칙


def main():
    a = argparse.ArgumentParser(); [a.add_argument('--' + k, required=True) for k in ('facade', 'base', 'rules', 'docs', 'plan', 'samples', 'fee')]; a = a.parse_args(); F = lambda n: rd(os.path.join(a.facade, n + '.csv')); O = {'센_날': '2026-12-27'}
    # ── 외벽 ──
    U, D = F('물량표_단지별'), F('물량표_동별'); area = next(k for k in U[0] if k.startswith('주거동외벽겉넓이')); num = lambda v: float(v or 0)
    fit = [float(r[area]) for r in U if r['단가계산사용'] == '가능' and 450 <= num(r['세대수_세대']) <= 550]
    O['외벽'] = {'단지': len(U), '동': len(D), '시도': C.Counter(r['시도'] for r in U), '추정높이_동': sum('의심' in r['높이추정의심(층수×2.88과 같음)'] for r in D),
                 '오백': {'단지': len(fit), '낮은': round(at(fit, .1)), '가운데': round(at(fit, .5)), '높은': round(at(fit, .9)), '칸': [[f'{i}만㎡대', sum(int(x // 10000) == i for x in fit)] for i in range(1, 10)]}}
    p = next(r for r in F('외벽_단가표') if r['판'].startswith('기본') and r['칸'] == '수도권'); O['외벽']['시세'] = {'건': int(p['건수']), **{k: [int(p[f'원/{k}_{q}']) for q in ('사분하', '가운데', '사분상')] for k in ('외벽겉넓이㎡', '세대', '연면적㎡')}}
    O['외벽']['가린칸'] = [[r['나눈기준'], r['칸'], int(r['건수'])] for r in F('외벽_단가표') if r['판'].startswith('기본') and r['나눈기준'] in ('시도', '준공연대', '세대수') and int(r['건수']) >= 30]
    dg = {}
    for ln in open(os.path.join(a.facade, '설명.txt'), encoding='utf-8-sig'):
        m = re.match(r'\s+(\d{4}년대(?: 이전)?)\s+([\d,]+)\s+([\d,]+)\s+([\d.]+)%', ln)
        if m: dg[m[1]] = [int(m[2].replace(',', '')), int(m[3].replace(',', '')), float(m[4])]
    assert len(dg) == 5 and sum(v[1] for v in dg.values()) == len(U); O['외벽']['연대'] = [[k, *v] for k, v in dg.items()]
    O['견본단지'] = []
    for z, code in enumerate(a.samples.split(',')):
        u = next(r for r in U if r['단지부호'] == code); ds = [r for r in D if r['단지부호'] == code and r['동구분'] == '주거동']; w = next(k for k in D[0] if k.startswith('외벽겉넓이')); o = next(k for k in D[0] if k.startswith('옥상자리')); dl = next(k for k in D[0] if k.startswith('둘레')); oo = next(k for k in U[0] if k.startswith('주거동옥상'))
        hh = num(u['세대수_세대']); O['견본단지'].append({'시도': u['시도'], '준공': era(u['준공연도']), '세대': band(hh), '겉넓이_만': round(num(u[area]) / 1e4, 1), '세대당_십': round(num(u[area]) / hh / 10) * 10, **({} if z else {'동수': len(ds), '겉넓이': int(num(u[area])), '옥상': int(num(u[oo])),
                             '동': [[r['동이름'].removesuffix('동') + '동', int(num(r['층수_층'])), num(r['높이_m']), num(r[dl]), int(num(r[w])), int(num(r[o]))] for r in sorted(ds, key=lambda r: r['동이름'])]})})
    # ── 받는 모습에 쓸 것: 폴더의 파일 이름과 크기, 방별 면적표 견본의 앞 줄(벽 넓이 칸은 싣지 않는다) ──
    FN = ('물량표_단지별.csv', '물량표_동별.csv', '외벽_단가표.csv', '외벽_묶음공고_금액참고.csv', '건별낙찰목록_외벽.csv', '설명.txt')
    WHAT = {'물량표_단지별.csv': f'{len(U):,}개 단지', '물량표_동별.csv': f'{len(D):,}개 동', '외벽_단가표.csv': '낙찰 참고 시세', '외벽_묶음공고_금액참고.csv': '여러 공사를 묶은 공고의 금액', '건별낙찰목록_외벽.csv': '낙찰 한 건이 한 줄', '설명.txt': '파일 내용, 계산식, 한계'}
    O['받는파일'] = [[n, WHAT[n], os.path.getsize(os.path.join(a.facade, n))] for n in FN]
    PC = ('단지 번호', '단지 이름', '주택형 이름', '전용면적(㎡)', '등급', '공간 번호', '공간 이름', '공간 종류', '넓이(㎡)', '둘레(m)'); O['방별견본'] = [list(PC)] + [[r[k] for k in PC] for r in rd(a.plan)[:13]]
    # ── 건별 목록: 가린 열 줄 ──
    for key, fn in (('외벽목록', '건별낙찰목록_외벽'), ('옥상주차장목록', '건별낙찰목록_옥상_주차장')):
        L = F(fn); L.sort(key=lambda r: r['공고일'], reverse=True)
        O[key] = {'건': len(L), '처음': L[-1]['공고일'], '끝': L[0]['공고일'], '시도': C.Counter(r['시도'] for r in L), '범위': {k: C.Counter(r['제목으로 본 범위'] for r in L if r['공종'] == k) for k in sorted({r['공종'] for r in L})},
                  '열줄': [[r['공고일'], r['시도'], two(r['단지이름']), r['공종'], r['제목으로 본 범위'].replace('공고 제목만으로는 ', ''), hide(r['낙찰금액_원'])] for r in L[:10]]}
    # ── 입찰 대장 ──
    B = [x for y in (2024, 2025, 2026) for x in json.load(gzip.open(os.path.join(A, 'bid', f'all_{y}.json.gz')))]; bd = json.load(gzip.open(os.path.join(A, 'bid', 'bidders.json.gz')))
    won = [x for x in B if str(x['bidState']) == '5' and str(x.get('amount') or '0').isdigit() and int(x.get('amount') or 0) > 0]
    kind = lambda t: next((k for k, rx in KIND if re.search(rx, t, re.I)), '그 밖'); cn, cw, cs = C.Counter(kind(x['bidTitle']) for x in B), C.Counter(kind(x['bidTitle']) for x in won), C.Counter()
    for x in won: cs[kind(x['bidTitle'])] += int(x['amount'])
    O['입찰'] = {'건': len(B), '단지': len({x['aptCode'] for x in B}), '처음': min(x['bidRegdate'] for x in B), '끝': max(x['bidRegdate'] for x in B), '낙찰': len(won), '낙찰_조': round(sum(int(x['amount']) for x in won) / 1e12, 1),
                 '응찰공고': len(bd), '응찰줄': sum(map(len, bd.values())), '응찰업체': len({n for v in bd.values() for n, _ in v}), '종류': [[k, cn[k], cw[k], round(cs[k] / 1e8)] for k in sorted(cn, key=lambda k: (k == '그 밖', -cn[k]))]}
    ev = J('acb', 'bid', 'out', 'ev.json'); base = rd(a.base); bc = {r['단지 번호']: r for r in base}
    O['승강기'] = {'단지': len(J('acb', 'bid', 'out', 'ev_est.json')), '공고': ev['전체 승강기 교체 공고'], '낙찰': ev['낙찰'], '표본': ev['단가 계산된 건'], '대당_만': round(ev['대당 가운데값'] / 1e4), '유찰단지': len(ev['유찰 많은 단지']), '예측': len(ev['예측']),
                   '유찰줄': [[SIDO[bc[c]['시·도']], bc[c]['시·군·구'], two(n), k] for c, n, k in ev['유찰 많은 단지'] if c in bc and n][:5]}
    # ── 단지·건물 ──
    un = J('acb', 'units.json'); has = lambda k: sum(not empty(v.get(k)) and str(v.get(k)).strip() not in (NOFIRM if k == 'mgr' else ()) for c, v in un.items() if c in bc); col = lambda k: sum(not empty(r[k]) for r in base)
    O['단지'] = {'기본': len(base), '시설': sum(c in bc for c in un), '세대채움': sum(empty(r['세대수']) and not empty(un.get(r['단지 번호'], {}).get('h')) for r in base), '칸': [['난방 방식', has('heat')], ['관리 업체', has('mgr')], ['동수', has('dong')], ['주차 대수', has('park')], ['감시 카메라', has('cctv')], ['수전 용량', has('kw')], ['승강기 대수', has('ev')]],
                 '기본칸': [['세대수', col('세대수')], ['사용승인일', col('사용승인일')], ['난방·관리 방식', min(col('난방 방식'), col('관리 방식'))], ['건축물대장 결합', sum(r['동 정보 있음'] == '예' for r in base)]]}
    sp = os.path.join(ROOT, 'files', 'data-samples', '03-complex-base-sample.csv'); S = rd(sp); f0 = lambda v: v if v not in (None, '', 0, '0') else ''
    for r in S:
        v = un.get(r['단지 번호'], {}); r.update({'승강기 대수': f0(v.get('ev')), '주차 대수': f0(v.get('park')), '감시 카메라 대수': f0(v.get('cctv')), '수전 용량(kW)': f0(v.get('kw')), '관리 업체': '■■■' if v.get('mgr') else ''})
    w = csv.DictWriter(open(sp, 'w', encoding='utf-8-sig', newline=''), list(S[0])); w.writeheader(); w.writerows(S)
    O['단지']['열줄'] = [[r['단지'], SIDO[r['시·도']] + ' ' + r['시·군·구'], r['사용승인일'][:4], r['세대수'], *(str(r[k]) for k in ('승강기 대수', '주차 대수', '감시 카메라 대수', '수전 용량(kW)', '관리 업체'))] for r in S]
    T = C.defaultdict(lambda: [0] * 6); n = 0
    for r in J('apt', 'find.json'):
        y = str(r[4] or '')[:4]
        if not y.isdigit(): continue
        n += 1; age = 2026 - int(y); i = 0 if 15 <= age <= 25 else 2 if 26 <= age <= 35 else 4 if age > 35 else None
        if i is not None: T[r[2]][i] += 1; T[r[2]][i + 1] += int(r[5] or 0)
    O['노후'] = {'확인': n, '줄': [[k, *v] for k, v in sorted(T.items(), key=lambda x: -x[1][2])[:10]]}
    # ── 관리비 ──
    X = [x for f in glob.glob(os.path.join(A, '*_*.json')) if os.path.basename(f)[:2] in ('서울', '경기', '인천') for x in json.load(open(f, encoding='utf-8'))]
    R = [max(L) / min(L) for L in ([q[5] for q in x['pl'] if q[5]] for x in X) if len(L) >= 10]
    x = next(x for x in X if x['c'] == a.fee)
    lk = J('acb', 'leak.json'); mt = J('acb', 'meta.json')
    O['관리비'] = {'단지': len(X), '기준월': mt['기준월'], '벌어짐': round(at(R, .5), 1), '벌어짐_단지': len(R), '보고서_단지': len(J('acb', 'bidref.json')), '견본': {'시도': '서울', '준공': era(x['y']), '세대': band(x['h']), '지수': [[k, round(v / x['pb'][k] * 100)] for k, v in x['b'].items()]}}
    O['점검'] = {'단지': len(lk['단지']), '종류': [[{'roof': '옥상', 'wall': '외벽', 'pipe': '배관', 'park': '지하주차장', 'leak': '누수 보수'}[k], v['n'], v['q1'], v['med'], v['q3']] for k, v in lk['통계'].items()]}
    # ── 공사비·시방 ──
    tk = J('takeoff-map.json'); rp = J('repair-prices.json'); rl = json.load(open(a.rules, encoding='utf-8'))['rules']; dc = {d['id']: d for d in json.load(open(a.docs, encoding='utf-8'))['docs']}; TN = {'prep': '사전 준비', 'demo': '철거', 'plumb': '설비', 'elec': '전기', 'carp': '목공', 'masonry': '조적·미장', 'wp': '방수', 'tile': '타일', 'bath': '욕실', 'paint': '도장', 'film': '필름', 'paper': '도배', 'floor': '바닥', 'window': '창호', 'kitchen': '주방', 'finish': '마감'}
    O['공사비'] = {'공종': len(tk['works']), '항목': len(tk['items']), '공종별': [[v, sum(i['work'] == k for i in tk['items'].values())] for k, v in tk['works'].items()], '단가견본': [[rp['items'][k]['name'], rp['items'][k]['unit'], rp['items'][k]['price'], rp['items'][k]['n']] for k in rp['items'] if rp['items'][k]['n'] >= 3][:8],
                   '규칙': len(rl), '규칙공종': len({r['trade'] for r in rl}), '근거문서': len(dc)}
    pick = [r for r in rl if r['id'] in PICK]; O['공사비']['규칙견본'] = [[TN[r['trade']], r['text'], (dc.get(r['doc']) or {}).get('title') or '집지니 세부공정 표준'] for r in pick]
    json.dump(O, open(os.path.join(ROOT, 'data', 'catalog', 'goods.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1); print('goods.json')


if __name__ == '__main__': main()
