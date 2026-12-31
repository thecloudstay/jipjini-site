# -*- coding: utf-8 -*-
r"""사람이나 감사가 확인한 것만 여는·바꾸는·되돌리는 길 (2026-12-30 대표 「검수 끝난 것은 자동으로 올리고, 의심 도면은 완벽히 다시 만들어지면 교체. 내리지 말 것」).
   publish_pc.py 가 회차마다 <변환폴더>\공개지시.json 을 읽어 그대로 한다. 깃을 손으로 만질 일이 없다.
     열기     검수대기.json 에 쌓인 「검수 전」 가운데 검수가 끝난 것. 다음 회차에 정식으로 열린다
     교체     이미 열린 도면을 다시 만든 도면으로 바꿈. 교체_후보\<열쇠>.json 이 있어야 하고, 정식 심사도 다시 통과해야 한다. 옛 도면은 교체_보관\ 에 남는다
     되돌리기  교체한 것은 옛 도면으로, 이번에 새로 연 것은 닫음
   허락은 그 도면의 지문과 묶인다. 도면이 달라지면 허락이 듣지 않는다.
   교체_후보 파일: {"도면": 변환 도면과 같은 모양(W·H·mmpp·rooms·그림·척도), "점수": 85 이상, "판": "만든 판 이름"}
   쓰는 법(<변환폴더> = D:\croll\자료\변환_공개준비)
     python release_list.py <변환폴더> 보기
     python release_list.py <변환폴더> 열기 "근거" 열쇠 ...          열쇠 대신 @파일.json(열쇠 목록) 가능
     python release_list.py <변환폴더> 교체 "근거" 열쇠 ...
     python release_list.py <변환폴더> 되돌리기 "근거" 열쇠 ...       「때:2026-12-31 14」처럼 적으면 그때 시작하는 회차에서 연 것 모두, 「때:」 하나면 이번 길로 연 것 모두.
                                                              교체한 것은 옛 도면으로 먼저 돌아가고, 한 번 더 하면 닫힌다
     python release_list.py <변환폴더> 취소 "근거" 열쇠 ...          세 목록에서 뺌"""
import collections, hashlib, json, os, re, sys, time
PL = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'data', 'plans')
NAME, WAIT, LOG = '공개지시.json', '검수대기.json', '다시보기_열림기록.jsonl'
MADE = '다시 만든 도면'      # 교체한 평형의 「출처」 첫머리
OPENED = '열림'              # 되돌리기에서 「새로 연 것을 닫음」
EMPTY = 40                    # 한 회차에 통째로 닫는 단지 수. 한 번에 50곳이 넘으면 서버 자료(tools/plans_sync.mjs)가 빼지 않고 그대로 둔다


def read(f, none):
    try: return json.load(open(f, encoding='utf-8'))
    except OSError: return none


def write(f, o):
    with open(f + '.tmp', 'w', encoding='utf-8') as h: json.dump(o, h, ensure_ascii=False, indent=1)
    os.replace(f + '.tmp', f)


def load(cdir):
    """공개지시.json. 깨져 있으면 되돌린 것이 다시 열릴 수 있으므로 멈춘다"""
    try: o = read(os.path.join(cdir, NAME), {})
    except ValueError: raise SystemExit('공개지시.json 이 깨져 있어 공개를 멈춤')
    return {n: o.get(n) or {} for n in ('열기', '교체', '되돌리기')}


def print_of(f): return hashlib.md5(open(f, 'rb').read()).hexdigest()[:8]
def swapped(t): m = re.match(MADE + r' .* ([0-9a-f]{8})$', str(t.get('출처') or '')); return m.group(1) if m else ''
def spare(cdir, k): return os.path.join(cdir, '교체_후보', k + '.json')
def kept(cdir, k, mark): return os.path.join(cdir, '교체_보관', '%s__%s.json' % (k, mark))


def candidates(cdir, order):
    """허락된 교체 가운데 후보 파일이 그때 그 파일인 것 → {열쇠: {도면, 점수, 판, 지문}}"""
    out = {}
    for k, w in order['교체'].items():
        f = spare(cdir, k)
        if order['되돌리기'].get(k, {}).get('지문') == w['지문']: continue
        if not os.path.exists(f) or print_of(f) != w['지문']: print(k, '교체 안 함: 허락한 뒤 후보 파일이 없어졌거나 바뀜'); continue
        out[k] = dict(json.load(open(f, encoding='utf-8')), 지문=w['지문'])
    return out


def keep_old(cdir, k, mark, t):
    """바꾸기 전 도면(없었으면 None)을 저장소 밖에 둔다"""
    os.makedirs(os.path.join(cdir, '교체_보관'), exist_ok=True); write(kept(cdir, k, mark), {'때': time.strftime('%Y-%m-%d %H:%M:%S'), '옛 도면': t})


def undo(cdir, order, PL=PL):
    """되돌리기 목록대로 고친다. 몇 번을 돌려도 같다. 통째로 닫히는 단지가 많으면 다음 회차에 이어서 닫는다 → (옛 도면으로 되돌린 열쇠, 닫은 열쇠)"""
    back, shut, gone = [], [], 0
    for k, w in order['되돌리기'].items():
        c, n = k.split('_', 1); f = os.path.join(PL, c + '.json'); P = read(f, None); i = next((i for i, t in enumerate((P or {}).get('평형') or []) if t['이름'] == n), None)
        if i is None or len(P['평형']) == 1 and w['지문'] == OPENED and gone >= EMPTY: continue
        if w['지문'] == OPENED: P['평형'].pop(i); shut.append(k)
        elif swapped(P['평형'][i]) == w['지문']:
            old = read(kept(cdir, k, w['지문']), None)
            if old is None: print(k, '되돌리지 못함: 보관한 옛 도면이 없음'); continue
            if old['옛 도면']: P['평형'][i] = old['옛 도면']; back.append(k)
            else: P['평형'].pop(i); shut.append(k)
        else: continue
        if P['평형']: json.dump(P, open(f, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
        else: os.remove(f); gone += 1
    return back, shut


def opened(cdir, when=''):
    """이번 길로 새로 연 열쇠. when 으로 시작하는 때에 연 것만"""
    f = os.path.join(cdir, LOG)
    return sorted({x[0] for l in (open(f, encoding='utf-8') if os.path.exists(f) else ()) for r in [json.loads(l)] if r['때'].startswith(when) for x in r['열림']})


def main(cdir, what='보기', why='', *keys):
    o = load(cdir); W = read(os.path.join(cdir, WAIT), {}); now = time.strftime('%Y-%m-%d %H:%M')
    if what == '보기':
        print('검수 대기', len(W), dict(collections.Counter(x.split(':')[0] for v in W.values() for x in v['까닭'])), '· 새로 연 것', len(opened(cdir)), '·', ', '.join('%s %d' % (n, len(v)) for n, v in o.items())); return
    K = []
    for k in keys: K += list(json.load(open(k[1:], encoding='utf-8'))) if k.startswith('@') else opened(cdir, k[2:].strip()) if k.startswith('때:') else [k]
    if not why or not K: raise SystemExit('근거와 열쇠를 적으세요')
    done = []; no = []
    for k in K:
        if what == '취소': hit = [o[n].pop(k) for n in o if k in o[n]]; (done if hit else no).append(k); continue
        if what == '열기': mark = W.get(k, {}).get('지문')
        elif what == '교체': mark = print_of(spare(cdir, k)) if os.path.exists(spare(cdir, k)) else None
        elif what == '되돌리기':
            c, n = k.split('_', 1); t = next((t for t in (read(os.path.join(PL, c + '.json'), None) or {}).get('평형') or [] if t['이름'] == n), {}); mark = swapped(t) or (OPENED if k in opened(cdir) else None)
        else: raise SystemExit('보기 · 열기 · 교체 · 되돌리기 · 취소 가운데 하나')
        if not mark: no.append(k); continue
        o[what][k] = {'지문': mark, '근거': why, '때': now}; done.append(k)
        if what != '되돌리기': o['되돌리기'].pop(k, None)
        else: o['열기'].pop(k, None); o['교체'].pop(k, None)
    write(os.path.join(cdir, NAME), o); print(what, len(done), '· 못 넣음', len(no), no[:20])


if __name__ == '__main__': main(*sys.argv[1:])
