# -*- coding: utf-8 -*-
r"""주택형마다 「이 도면이 기본형인지 확장형인지」 표시를 붙이는 한 곳 (2026-12-28 바깥 감사 통과 뒤).
   공개 자료의 도면은 주택형의 첫째 그림을 다시 그린 것이다. 첫째와 둘째 그림을 겹쳐 발코니 자리가 방으로 바뀌었는지 보고 가렸다.
   장부 form_label.json: 열쇠 → [첫째 그림의 형, 튼몫, 첫째 그림의 파일 크기]. 장부에 없는 주택형은 모두 「구분 전」이다(짐작으로 기본형을 붙이지 않는다).
   튼몫 = 발코니였다가 방·거실로 바뀐 넓이 ÷ 첫째 그림의 바닥 전체(발코니 포함). 작으면 거실만 튼 것 같은 부분 확장이다. 확장 범위는 단지마다 다르다.
   평형 자료에 붙는 칸: 형 = {구분: 기본형 | 확장형 | 구분 전, 튼몫, 근거}. 둘째 그림의 방 이름·넓이는 싣지 않는다.
   날마다 올리기(publish_pc.py)가 끝에서 sweep() 을 부르므로 새 판으로 바꿔 끼워도 표시가 남는다. 첫째 그림 파일이 바뀐 주택형은 「구분 전」으로 되돌린다.
   2026-12-28 첫째 그림이 공개 기준에 못 미쳐 둘째 그림으로 연 주택형은 평형 자료에 그림순서 = 2 를 적는다. 표시는 장부의 「열쇠#2」 줄에서 찾고, 없으면 「구분 전」이다.
   척도.꼴(plan_form.py)은 그림 한 장만 보고 짐작한 내부 값이라 이 표시와 다르다.
   쓰는 법: python3 tools/harness/form_label.py        data/plans 전체에 다시 적용"""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__))
LEDGER = json.load(open(os.path.join(HERE, 'form_label.json'), encoding='utf-8'))
NONE, WHY = '구분 전', '두 그림 겹쳐 가림'


def label(key, size=None):
    """size = 지금 첫째 그림의 파일 크기. 알 때만 견준다"""
    e = LEDGER.get(key)
    if not e or (size and str(size) != str(e[2])): return {'구분': NONE}
    return {'구분': e[0], '튼몫': e[1], '근거': WHY}


def sweep(PL, sizes=None):
    """폴더의 모든 단지에 적용하고 바뀐 파일만 쓴다. (바뀐 단지 수, 구분별 주택형 수)"""
    n = {}; hit = 0
    for f in sorted(os.listdir(PL)):
        if not (f.startswith('A') and f.endswith('.json')): continue
        p = os.path.join(PL, f); P = json.load(open(p, encoding='utf-8')); ch = False
        for t in P.get('평형') or []:
            if t.get('도면') == '확장형': n['확장형 도면'] = n.get('확장형 도면', 0) + 1; continue      # 확장형을 따로 실은 것은 표시가 이미 적혀 있다(publish_more.py)
            k = f[:-5] + '_' + t['이름']; v = label(k + '#2') if t.get('그림순서') == 2 else label(k, (sizes or {}).get(k)); n[v['구분']] = n.get(v['구분'], 0) + 1
            if t.get('형') != v: t['형'] = v; ch = True
        if ch: json.dump(P, open(p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':')); hit += 1
    return hit, n


if __name__ == '__main__':
    print(sweep(os.path.join(os.path.dirname(os.path.dirname(HERE)), 'data', 'plans')))
