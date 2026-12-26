# -*- coding: utf-8 -*-
"""data/plans/A*.json → 슈퍼베이스(비공개 표) 맞추기 (2026-12-26). 깃허브 작업 plans-sync.yml 이 부른다.
   지문(md5)이 다른 단지만 보낸다. 대표 컴퓨터 공개 도구가 본 가지에 합치면 저절로 따라 올라간다 — 컴퓨터 쪽에서 바꿀 것은 없다.
   저장소에서 사라진 단지는 50곳 이하일 때만 뺀다(폴더를 통째로 옮긴 날 서버 자료까지 지우지 않게)."""
import glob, hashlib, json, os, sys, time, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = 'https://pnqyysuyrovgnmrchrrg.supabase.co/functions/v1/jj-plan-sync'


def token():
    u = os.environ['ACTIONS_ID_TOKEN_REQUEST_URL'] + '&audience=jj-plan-sync'
    q = urllib.request.Request(u, headers={'Authorization': 'Bearer ' + os.environ['ACTIONS_ID_TOKEN_REQUEST_TOKEN']})
    return json.load(urllib.request.urlopen(q, timeout=30))['value']


def call(body, send=None):
    data = json.dumps(body, ensure_ascii=False).encode('utf-8')
    for k in range(4):
        try:   # 신분증은 몇 분짜리라 부를 때마다 새로 받는다
            q = urllib.request.Request(URL, data=data, headers={'Authorization': 'Bearer ' + token(), 'Content-Type': 'application/json'})
            return json.load(urllib.request.urlopen(q, timeout=140))
        except Exception as e:
            if k == 3: raise
            print('다시', k + 1, str(e)[:120]); time.sleep(5 * (k + 1))


def plan(files, have):
    """보낼 단지와 뺄 단지를 고른다"""
    now = {os.path.basename(f)[:-5]: hashlib.md5(open(f, 'rb').read()).hexdigest() for f in files}
    return [c for c in sorted(now) if have.get(c) != now[c]], sorted(set(have) - set(now)), now


def batches(items, size, most=40, limit=3000000):
    b, n = [], 0
    for x in items:
        s = size(x)
        if b and (len(b) >= most or n + s > limit): yield b; b, n = [], 0
        b.append(x); n += s
    if b: yield b


def main():
    P = os.path.join(ROOT, 'data', 'plans'); path = lambda c: os.path.join(P, c + '.json')
    send, gone, now = plan(glob.glob(os.path.join(P, 'A*.json')), call({'할일': '지문'}))
    print('보낼 단지', len(send), '· 저장소에 없는 단지', len(gone)); n = 0
    for b in batches(send, lambda c: os.path.getsize(path(c))):
        n += call({'할일': '넣기', '목록': [{'c': c, 'h': now[c], 'd': json.load(open(path(c), encoding='utf-8'))} for c in b]})['평형']
    if gone and len(gone) <= 50: print(call({'할일': '빼기', '단지': gone}))
    elif gone: print('::warning::저장소에 없는 단지가 %d곳 — 그대로 둠' % len(gone))
    have = call({'할일': '지문'}); bad = [c for c in now if have.get(c) != now[c]]
    print('넣은 평형', n, '· 맞음', len(now) - len(bad), '· 어긋남', len(bad)); return 1 if bad else 0


if __name__ == '__main__': sys.exit(main())
