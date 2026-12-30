# -*- coding: utf-8 -*-
"""도면이 열린 단지 목록 → data/plans/open.json (첫 화면 「우리 집 공사비」 찾기가 읽는다, 2026-11-16)
   줄: [단지번호, 단지 이름, 시도 구, 동, 준공 연도, 세대수, 열린 평형 수] — 세대수 많은 순
   공개 도면(data/plans/A*.json)이 바뀔 때마다 plan-quality 작업이 함께 돌린다."""
import json, os, datetime
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, 'data', 'plans')
# 지도 구역에 못 들어가 find.json 에 없는 단지의 [이름, 시도 구, 동, 사용승인 연도, 세대수] — 국토교통부 공동주택 기본정보에서 옮김(2026-12-27)
EXTRA = {'A10019837': ['A10019837', '힐스테이트 등촌역 아파트', '서울 강서구', '등촌동', 2026, 543],
         'A10024713': ['A10024713', '숭인상가아파트', '서울 종로구', '숭인동', 1979, 109], 'A10022657': ['A10022657', 'e편한세상가평퍼스트원아파트', '경기 가평군', '가평읍', 2023, 472]}


def main():
    try: find = {r[0]: r for r in json.load(open(os.path.join(ROOT, 'data', 'apt', 'find.json'), encoding='utf-8'))}
    except Exception: find = {}
    out, types, units = [], 0, {}
    for fn in sorted(os.listdir(P)):
        if not (fn.startswith('A') and fn.endswith('.json')): continue
        try: d = json.load(open(os.path.join(P, fn), encoding='utf-8'))
        except Exception: continue
        n = len(d.get('평형') or [])
        if not n: continue
        c = fn[:-5]; r = find.get(c) or EXTRA.get(c)
        types += n; units[c] = [[str(t.get('이름') or ''), t.get('전용') or 0] for t in d['평형']]
        out.append([c, d.get('단지') or (r[1] if r else ''), r[2] if r else '', r[3] if r else '', r[4] if r else '', r[5] if r else 0, n])
    out.sort(key=lambda x: (-(x[5] or 0), x[1]))
    day = (datetime.datetime.utcnow() + datetime.timedelta(hours=9)).strftime('%Y-%m-%d')
    json.dump({'만든날': day, '단지': len(out), '평형': types, '목록': out}, open(os.path.join(P, 'open.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    json.dump({r[0]: units[r[0]] for r in out}, open(os.path.join(P, 'types.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))   # 「84」 「34평」 으로 주택형 찾기(assets/aptsearch.js)
    print('열린 단지', len(out), '평형', types)
if __name__ == '__main__': main()
