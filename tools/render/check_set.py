# -*- coding: utf-8 -*-
"""세트 파일 검사: 세대 안팎과 넓이. 처리 장치만, 1초 안.  python check_set.py <세트.json>
기준(2026-12-25 대표 「엘리베이터실까지 방으로 잡은 거 아니지?」): 세대 경계 = 현관문 안쪽. 현관문 밖 칸(전실·복도·승강기·계단실)과 가위표 칸(설비 통로 따위)은 방으로 세지 않는다.
  세트의 「칸」: [{이름, 용도, 세대안 참/거짓, 바닥재, 자리 [[x0,x1,y0,y1]…], 표기면적(평면도에 적힌 ㎡, 없으면 null)}]
탈락: 칸이 없음 · 세대 밖 칸에 바닥이 깔림 · 바닥이 어느 칸에도 안 듦 · 표기면적이 있는 칸의 넓이 합이 5% 넘게 다름 · 나무 바닥 넓이가 세대 안 바닥 칸 합과 5% 넘게 다름 · 세대 안 합이 전용면적보다 크거나 그 80% 아래
"""
import json, sys
import cv2, numpy as np
Z = 8; OUTSIDE = ('전실', '복도(공용)', '승강기', '엘리베이터', '계단', '공용부', '설비', '덕트', '실외기', '미확인')
def check(S):
    k = S['미터_화소']**2/Z**2; R = {'판정': '통과', '까닭': [], '세대밖으로_뺀_칸': []}; bad = R['까닭'].append
    if not S.get('칸'): return {**R, '판정': '탈락', '까닭': ['「칸」(방마다 세대안·용도)이 없음']}
    A = [q for c in S['칸'] for q in c['자리']]+[b[1:] for b in S['바닥칠']]+[w for w in S['벽']]; x0, y0 = min(q[0] for q in A)-2, min(q[2] for q in A)-2; W, H = [int((max(q[i] for q in A)-o+2)*Z) for i, o in ((1, x0), (3, y0))]
    def m(L):
        g = np.zeros((H, W), np.uint8)
        for a, b, c, d in L: g[int(round((c-y0)*Z)):int(round((d-y0)*Z)), int(round((a-x0)*Z)):int(round((b-x0)*Z))] = 1
        return g.astype(bool)
    wall = m(S['벽']); P = lambda g: round(float((g & ~wall).sum()*k), 2); inn = [c for c in S['칸'] if c['세대안']]; out = [c for c in S['칸'] if not c['세대안']]; R['칸별'] = [{'이름': c['이름'], '용도': c['용도'], '세대안': c['세대안'], '넓이': P(m(c['자리'])), '표기': c.get('표기면적')} for c in S['칸']]
    R['세대밖으로_뺀_칸'] = [f"{c['이름']} · {c['용도']}" for c in out]
    for c in inn:
        if any(w in c['용도'] for w in OUTSIDE): bad(f"「{c['이름']}」 용도가 {c['용도']}인데 세대 안으로 됨")
    floor = m([b[1:] for b in S['바닥칠'] if b[0] == '바닥']); every = m([b[1:] for b in S['바닥칠']]); mo = m([q for c in out for q in c['자리']]); mi = m([q for c in inn for q in c['자리']]); ok = m([q for c in S['칸'] if c.get('바닥재') for q in c['자리']])
    if P(every & mo & ~ok) > .05: bad(f'세대 밖 칸에 바닥이 깔림 {P(every & mo & ~ok)}㎡')
    if P(every & ~ok) > .3: bad(f'어느 칸에도 들지 않는 바닥 {P(every & ~ok)}㎡')
    named = [r for r in R['칸별'] if r['표기'] and r['세대안']]; a, b = sum(r['넓이'] for r in named), sum(r['표기'] for r in named); R['표기면적_대조'] = {'세트': round(a, 2), '평면도': round(b, 2), '차이%': round((a/b-1)*100, 1) if b else None}
    if b and abs(a/b-1) > .05: bad(f'평면도에 적힌 넓이와 {R["표기면적_대조"]["차이%"]}% 다름')
    want = P(m([q for c in inn if c.get('바닥재') == '바닥' for q in c['자리']])); R['나무바닥'] = {'세트': P(floor), '세대 안 칸 합': want}
    if want and abs(P(floor)/want-1) > .05: bad(f'나무 바닥 {P(floor)}㎡ 가 칸 합 {want}㎡ 와 다름')
    R['세대안_합'] = P(mi & m([q for c in inn if not c.get('발코니') for q in c['자리']])); R['전용면적'] = S.get('전용'); q = R['세대안_합']/S['전용']; R['전용_대비%'] = round(q*100, 1)
    if S.get('확장'): R['비고'] = '확장한 발코니를 세대 안 합에서 따로 봄'
    if not .8 <= q <= 1.0: bad(f'세대 안 합이 전용면적의 {q*100:.1f}% (80~100% 여야 함, 벽 두께 몫)')
    if R['까닭']: R['판정'] = '탈락'
    return R
if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8'); r = check(json.load(open(sys.argv[1], encoding='utf-8'))); print(json.dumps(r, ensure_ascii=False, indent=1)); sys.exit(0 if r['판정'] == '통과' else 2)
