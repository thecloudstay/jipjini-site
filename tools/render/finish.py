# -*- coding: utf-8 -*-
"""견적 줄 → 세트 파일의 마감·조명 칸. 견적에 없는 색은 세트의 가정색을 그대로 두고 「색상미정」 으로 남긴다.
  python finish.py <세트.json> <견적줄.json> <새 세트.json>
견적줄.json = [{"공종","자재","규격","수량"…}] 또는 [{"data": {…}}]. 고객 정보가 든 칸은 읽지도 옮기지도 않는다. 견적줄 파일은 저장소에 넣지 않는다.
"""
import json, re, sys
COLOR = [(r'크림\s*화이트', '크림화이트', [.82, .805, .765], 'plain flat matte cream-white wallpaper'), (r'웜\s*화이트', '웜화이트', [.82, .80, .76], 'plain flat matte warm-white wallpaper'), (r'라이트\s*그레이', '라이트그레이', [.66, .65, .63], 'plain flat matte light-grey wallpaper')]
def size(t):
    m = re.search(r'(\d{3,4})\s*[×xX*]\s*(\d{3,4})', t); return sorted((int(m[1])/1000, int(m[2])/1000), reverse=True) if m else None
def fill(S, rows):
    rows = [dict(r, 자재=r.get('자재') or r.get('자재명') or '') for r in (r.get('data') or r for r in rows)]; F = S['마감']; log = []
    def find(trade, pat, no=None): return next((r for r in rows if re.search(trade, r.get('공종') or '') and re.search(pat, r.get('자재') or '') and not (no and re.search(no, r.get('자재') or ''))), None)
    def put(k, r, keep_color=False, **x):
        if not r: log.append(f'{k}: 견적 줄 없음 — 가정 그대로'); return
        F[k].update(제품=r['자재'], 출처='견적', **x); s = size((r.get('자재') or '')+' '+(r.get('규격') or ''))
        if s and '규격' in F[k]: F[k]['규격'] = s
        log.append(f"{k}: {r['자재']}"+(' · 색상 미정' if F[k].get('색상미정') else f" · {F[k].get('색상')}"))
    put('바닥', find('바닥', '바닥재|장판|마루|시트', '철거|보수'))
    r = find('도배', '벽지', '초배|제거') or find('도배', '실크|합지', '제거')
    c = next(((n, v, e) for p, n, v, e in COLOR if r and re.search(p, r['자재']+(r.get('규격') or ''))), None); put('벽지', r, **(dict(색상=c[0], 색값=c[1], 영문=c[2], 색상미정=False) if c else {}))
    put('필름', find('필름', '인테리어 필름')); put('문', find('목공|문', '문짝', '철거')); put('욕실벽', find('타일|욕실', '(거실|공용) 욕실 벽 ?타일|욕실 \\d곳 벽 ?타일')); put('욕실바닥', find('타일|욕실', '(거실|공용) 욕실 바닥 ?타일|욕실 \\d곳 바닥 ?타일')); r = find('타일', '주방 벽 ?타일'); put('주방벽', r, **(dict(색상='화이트 유광', 색상미정=False) if r and re.search('화이트|백색', r['자재']) else {}))
    r = find('조명', '매입등', '욕실|방습|배선|타공') or find('조명', '매입등', '방습|배선|타공'); n = {}
    for room, _, _ in S['조명']: n[room] = n.get(room, 0)+1
    if r:
        want = {}; key = [('거실', '거실'), ('주방', '주방'), ('안방', '안방'), ('드레스', '드레스룸')]; key.append(('확장', '확장부')); bed = iter(('침실2', '침실3')); t = re.sub(r'욕실 \d곳 (\d+)', r'욕실합 \1', re.sub(r'([가-힣]+)\s*(\d+)·(\d+)', r'\1 \2 + \1 \3', (r.get('규격') or '').split('—')[-1])); wet = '욕실합' in t; n = {**n, **({'욕실합': n.get('욕실', 0)+n.get('안방욕실', 0)} if wet else {})}
        for nm, q in re.findall(r'([가-힣·]+)\s*(\d+)\s*(?=\+|=)', t): k = '욕실합' if nm == '욕실합' else next((v for p, v in key if p in nm), None) or (next(bed, None) if '침실' in nm or '작은방' in nm else None); want.update({k: int(q)} if k else {})
        got = {k: n.get(k, 0) for k in want}; S['조명_견적'] = {'모두': r.get('수량'), '방별': want}; bad = {k: (want[k], got[k]) for k in want if want[k] != got[k]}; tot = sum(v for k, v in n.items() if '욕실' not in k or k == '욕실합')
        cnt = int(float(r.get('수량') or 0)); log.append(f"매입등: 견적 {cnt}개 · 세트 {tot}개 · "+('방별로 같음' if not bad and tot == cnt else f'다름(견적, 세트) {bad} — 세트의 조명 자리를 고칠 것'))
    else: log.append('매입등: 견적 줄 없음 — 세트 그대로')
    for c in S['욕실']:
        b = find('욕실', ('거실' if c['이름'].startswith('거실') else '안방')+'.*욕조', '철거|방수'); s = size((b.get('규격') or '')) if b and c.get('욕조') else None
        if s and s[0] < 2: c['욕조'][:2] = s; log.append(f"{c['이름']} 욕조: {int(s[0]*1000)}×{int(s[1]*1000)}")
    S['견적연결'] = log; return S
if __name__ == '__main__':
    S = fill(json.load(open(sys.argv[1], encoding='utf-8')), json.load(open(sys.argv[2], encoding='utf-8'))); json.dump(S, open(sys.argv[3], 'w', encoding='utf-8'), ensure_ascii=False, indent=1); print('\n'.join('[견적] '+x for x in S['견적연결']))
