# -*- coding: utf-8 -*-
r"""주택형마다 무엇을 줄 수 있는지 미리 정해 두는 목록(결제 전에 보여 줌). 모형은 만들지 않고 읽기와 판정만 함.
  python plan_grade_list.py <목록.json> <그림 폴더> <등급목록.csv> [동시에 돌릴 수]
목록.json = [{코드, 그림, 단지, 평형, 전용, 준공}]. 이미 적힌 코드는 건너뛰므로 멈췄다 이어 돌릴 수 있음
열: 코드 · 구분(원본 치수 반영 / 배치 시안 / 제공 불가(크기 근거 부족) / 제공 불가) · 손님에게 보일 까닭 · 판정 기록 · 준공 · 초"""
import csv, json, os, sys, time
from concurrent.futures import ProcessPoolExecutor, as_completed
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
def grade(J):
    """판정 → (구분, 손님에게 보일 까닭)"""
    g = J['판매 등급']
    if g == '원본 치수 반영': return '원본 치수 반영', '평면도에 적힌 치수 숫자를 옮길 수 있음'
    if g == '배치 시안': return '배치 시안', '배치는 원본과 같고 크기는 어림'
    if g == '사람이 볼 것': return g, '전용면적과 25% 넘게 달라 확인한 뒤 답을 드림'
    if J['구조 등급'] == '탈락': return '제공 불가', '평면도를 자동으로 옮길 수 없음'
    if all('치수 숫자' not in x and '침실' not in x for x in J['탈락']): return '제공 불가(크기 근거 부족)', '평면도만으로는 크기를 믿을 수 없음'
    return '제공 불가', '평면도에 적힌 숫자나 넓이가 그림과 맞지 않음'
def one(a):
    q, d = a; t = time.time(); import cv2, numpy as np, plan_read; cv2.setNumThreads(1)
    try:
        b = cv2.imdecode(np.fromfile(os.path.join(d, q['그림']), np.uint8), 1); R = plan_read.finish(plan_read.read(b, q.get('단지', ''), q.get('평형', ''), q.get('전용'), None, q.get('준공')))
        r = ('제공 불가', '평면도를 자동으로 옮길 수 없음', R['오류']) if '오류' in R else (*grade(R['판정']), ' / '.join(R['판정']['탈락']))
    except Exception as e: r = ('제공 불가', '평면도를 자동으로 옮길 수 없음', f'오류 {type(e).__name__}: {e}')
    return [q['코드'], *r, q.get('준공'), round(time.time()-t, 1)]
def main(a):
    L = json.load(open(a[0], encoding='utf-8')); out = a[2]; done = {r[0] for r in csv.reader(open(out, encoding='utf-8-sig'))} if os.path.exists(out) else set(); new = not done
    with open(out, 'a', encoding='utf-8-sig' if new else 'utf-8', newline='') as f, ProcessPoolExecutor(int(a[3]) if len(a) > 3 else 1) as e:
        w = csv.writer(f); w.writerow(['코드', '구분', '손님에게 보일 까닭', '판정 기록', '준공', '초']) if new else None
        for z in as_completed([e.submit(one, (q, a[1])) for q in L if q['코드'] not in done]): w.writerow(z.result()); f.flush()
if __name__ == '__main__': main(sys.argv[1:]) if len(sys.argv) > 3 else print(__doc__)
