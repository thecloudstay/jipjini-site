#!/usr/bin/env python3
"""구조 틀 겹침 검사(2026-11-29). 쓰기: python3 tools/mk/video/tools/ep/frame_check.py s07  (저장소 뿌리에서)
- 화 정보 파일에 "구조" 가 없거나 mk/구조틀.json 에 없는 틀이면 실패
- 바로 앞 두 화와 같은 틀(세 화 연속)이면 실패
- 최근 다섯 화(자기 포함)에서 같은 틀이 세 번 이상이면 경고
돌려주는 값: 0 통과, 1 실패(멈춤). 다른 도구가 import 해서 check(ep) 로도 쓴다."""
import sys, os, json, glob, re
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../../..'))   # 저장소 뿌리
def load(ep):
    p = os.path.join(ROOT, 'mk', 'episodes', f'{ep}.json')
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else None
def check(ep):
    frames = json.load(open(os.path.join(ROOT, 'mk', '구조틀.json'), encoding='utf-8'))
    n = int(re.sub(r'\D', '', ep)); e = load(ep); errs, warns = [], []
    f = (e or {}).get('구조')
    if not f: errs.append('화 정보에 「구조」 칸이 없음')
    elif f not in frames or f.startswith('_'): errs.append(f'모르는 구조 틀: {f}')
    prev = [(load(f's{k:02d}') or {}).get('구조') for k in (n - 1, n - 2)]
    if f and f != '본디' and prev[0] == f and prev[1] == f: errs.append(f'세 화 연속 같은 틀: {n-2}·{n-1}·{n}화 모두 「{frames[f]["이름"]}」')
    last5 = [(load(f's{k:02d}') or {}).get('구조') for k in range(max(1, n - 4), n + 1)]
    if f and f != '본디' and last5.count(f) >= 3: warns.append(f'최근 다섯 화 중 「{frames[f]["이름"]}」 {last5.count(f)}번')
    return errs, warns
if __name__ == '__main__':
    errs, warns = check(sys.argv[1])
    for w in warns: print('경고 ·', w)
    for x in errs: print('멈춤 ·', x)
    sys.exit(1 if errs else 0)
