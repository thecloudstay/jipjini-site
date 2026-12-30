# -*- coding: utf-8 -*-
"""견적·도면 자료에 서울·경기·인천 밖 단지가 들어오면 실패한다 (2026-12-30 대표 「사이트 내 견적 및 도면 쪽은 서울·경기·인천만」).
   지방은 자료 판매 쪽에 숫자로만 적는다(data/catalog/local.json). 단지 이름이나 도면을 그 파일에 넣어도 실패한다.
   보는 곳: data/plans(도면, index·open·types) · data/apt(찾기 목록, 구역별 목록) · apt/(단지별 쪽) · data/apt-costs.json
   기준: 단지 번호가 찾기 목록(find.json)에 있고 그 시·도가 서울·경기·인천일 것. 목록에 없으면 어디인지 모르므로 실패로 본다.
   쓰는 법: python3 tools/capital_only.py [저장소 폴더]"""
import json, os, re, sys
import open_list
ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OK = ('서울', '경기', '인천'); ZONE = ('11', '23', '31')     # 통계청 시·도 번호: 서울 11, 인천 23, 경기 31
BOX = (36.85, 38.35, 124.5, 127.9)      # 수도권을 넉넉히 두른 위도·경도. 시·도 이름이 잘못 적힌 먼 단지를 거른다
CODE = re.compile(r'A\d{8}')
J = lambda *p: json.load(open(os.path.join(ROOT, *p), encoding='utf-8'))
sido = lambda s: (str(s or '').split() or ['빈칸'])[0]


def check():
    """[(어디, 단지 번호나 구역, 까닭)]"""
    find = J('data', 'apt', 'find.json'); home = {r[0]: sido(r[2]) for r in find}; bad = []
    home.update({c: sido(r[2]) for c, r in open_list.EXTRA.items() if c not in home})      # 지도 구역에 없는 수도권 단지
    bad += [('data/apt/find.json', c, s) for c, s in home.items() if s not in OK]
    def codes(where, C): bad.extend((where, c, home.get(c, '찾기 목록에 없음')) for c in sorted(set(C)) if home.get(c) not in OK)
    P = [f[:-5] for f in os.listdir(os.path.join(ROOT, 'data', 'plans')) if re.fullmatch(CODE.pattern + r'\.json', f)]
    assert P and find, '자료를 못 읽음'
    codes('data/plans', P); codes('data/plans/index.json', J('data', 'plans', 'index.json')); codes('data/plans/types.json', J('data', 'plans', 'types.json'))
    L = J('data', 'plans', 'open.json')['목록']; codes('data/plans/open.json', [r[0] for r in L]); bad += [('data/plans/open.json', r[0], sido(r[2])) for r in L if sido(r[2]) not in OK]
    codes('apt/', [d for d in os.listdir(os.path.join(ROOT, 'apt')) if CODE.fullmatch(d)])
    codes('data/apt-costs.json', [m.group() for r in J('data', 'apt-costs.json')['목록'] for m in [CODE.search(r['url'])] if m])
    bad += [('data/apt/index.json', r['id'], r['짧은시도']) for r in J('data', 'apt', 'index.json')['구역'] if r['짧은시도'] not in OK]
    for f in sorted(os.listdir(os.path.join(ROOT, 'data', 'apt'))):
        if not re.fullmatch(r'\d{5}\.json', f): continue
        if f[:2] not in ZONE: bad.append(('data/apt', f, '수도권 구역 번호가 아님'))
        Z = J('data', 'apt', f); codes('data/apt/' + f, [x['c'] for x in Z])
        bad += [('data/apt/' + f, x['c'], '자리가 수도권 밖 %s' % x['ll']) for x in Z if x.get('ll') and not (BOX[0] <= x['ll'][0] <= BOX[1] and BOX[2] <= x['ll'][1] <= BOX[3])]
    lf = os.path.join(ROOT, 'data', 'catalog', 'local.json')
    if os.path.exists(lf):
        s = open(lf, encoding='utf-8').read(); D = json.loads(s)
        if CODE.search(s) or set(D) != {'기준일', '세는_기준', '시도별'}: bad.append(('data/catalog/local.json', '형식', '숫자 말고 다른 것이 들어 있음'))
        bad += [('data/catalog/local.json', str(r), '수도권이거나 꼴이 다름') for r in D['시도별'] if len(r) != 3 or r[0] in OK or not all(type(v) is int and v >= 0 for v in r[1:])]
    return bad, len(P), len(find)


if __name__ == '__main__':
    bad, n, m = check()
    if bad:
        for b in bad[:50]: print('수도권 밖', *b)
        sys.exit('견적·도면 자료에 서울·경기·인천 밖 단지 %d건. 지방은 자료 판매 쪽에 숫자로만 적는다' % len(bad))
    print('수도권만 있음: 도면 단지', n, '· 찾기 목록', m)
