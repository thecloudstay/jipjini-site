# -*- coding: utf-8 -*-
r"""새 읽기 엔진(plan_read, 2026-12-30 감사 판)으로 다시 읽어 통과한 도면을 누리집에 더한다 (2026-12-31 대표 「15,000개 수준에서 40,000개 수준으로 최대한 많이 올려. 감사 반드시」).
   까닭: 옛 변환의 규칙에 막힌 주택형 2만여 개와, 주택형마다 하나씩 더 있는 확장형 도면은 옛 길(publish_pc.py)로는 열리지 않는다.
   재료: MORE 폴더의 올릴것\<키>.json (키 = 단지_주택형, 확장형은 끝에 @2). 원본 그림은 싣지 않는다 — 다시 그린 도면만.
   허락: MORE 폴더의 공개허락.json 이 있을 때만 돈다. {"엔진": 지문, "옮김판": 판, "기본형": [묶음 번호], "확장형": [묶음 번호], "막음": [키], "감사": "근거", "회차": 한 번에 여는 수, "상한": 이 길로 여는 전체 수}
         묶음 1 = 엔진이 통과시킨 것, 2 = 배치는 온전하나 크기 근거가 전용면적뿐인 것 등(올릴것만들기.py 의 둘째묶음). 감사는 묶음마다 따로 받는다
         독립 감사가 끝난 엔진·옮김판만 적는다. 지문이 다르면 열지 않는다.
   지키는 것
     · 이미 열린 주택형은 건드리지 않는다. 옛 길이 새로 변환해 통과시켜도 여기서 연 것은 덮지 않는다(publish_pc.py 가 출처를 본다)
     · 그림 주인 확인(plan_owner) · 보류 목록(hold.json) · 단지에 없는 넓이(area_bins) · 방 구성 규칙(grade_rules) · 눈검사 큰 틀림 목록은 옛 길과 똑같이 거친다
     · 같은 그림을 다른 단지도 쓰면 열지 않는다(옛 길보다 엄하게. 2026-12-31 코드 감사)
     · 확장형은 짝인 기본형과 앞뒤가 맞을 때만: 기본형 자리에 이미 확장형 그림이 실렸거나, 방 넓이 합이 기본형보다 작거나, 방·욕실 수가 줄었으면 열지 않는다
     · 자료 파일은 임시 자리에 모두 쓴 뒤 한꺼번에 옮긴다. 재료 하나가 깨져 있으면 그것만 건너뛴다
     · 확장형은 이름 끝에 「확장」을 붙여 따로 싣고 도면 = 확장형 이라고 적는다. 기본형 이름과 겹치지 않는다
   되돌리기: 허락 파일의 「막음」 에 키를 더하면 다음 회차에 내려간다. 모두 내리려면 "모두내림": true
   python3 tools/harness/publish_more.py <변환폴더> <원본_목록.csv>      publish_pc.py 가 끝에서 부른다"""
import collections, csv, json, os, re, shutil, sys, time
import area_bins, grade_rules, plan_owner, release_list
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); PL = os.path.join(ROOT, 'data', 'plans')
MORE = os.environ.get('JJ_MORE') or r'D:\croll\작업_늘리기'
SRC = '새 읽기'      # 평형 자료의 출처 첫머리. publish_pc.py 가 이것을 보고 덮지 않는다
EXT = '확장'
NAME = re.compile(r'\d{1,3}[0-9A-Za-z가-힣\-]{0,12}')


def mine(t): return str(t.get('출처') or '').startswith(SRC)


def key_of(code, t): return '%s_%s' % (code, t['이름'][:-len(EXT)] + '@2' if t.get('도면') == '확장형' else t['이름'])


def dump(p, P):
    with open(p + '.tmp', 'w', encoding='utf-8') as h: json.dump(P, h, ensure_ascii=False, separators=(',', ':'))
    os.replace(p + '.tmp', p)


def drop(OK):
    """허락이 거둬진 것을 내린다 → 내린 키들. 통째로 닫히는 단지는 한 회차에 40곳까지(서버가 한 번에 50곳 넘게 빠지면 그대로 둔다)"""
    bad = set(OK.get('막음') or []); every = bool(OK.get('모두내림')); out = []; shut = 0
    if not bad and not every: return out
    codes = {k.split('_', 1)[0] for k in bad}
    for f in sorted(os.listdir(PL)):
        if not (f.startswith('A') and f.endswith('.json')) or not (every or f[:-5] in codes): continue
        p = os.path.join(PL, f); P = json.load(open(p, encoding='utf-8')); go = [t for t in P['평형'] if mine(t) and (every or key_of(f[:-5], t) in bad)]
        if not go: continue
        keep = [t for t in P['평형'] if t not in go]
        if not keep:
            if shut >= 40: continue
            shut += 1; os.remove(p)
        else: P['평형'] = keep; dump(p, P)
        out += [key_of(f[:-5], t) for t in go]
    return out


def run(cdir, listf):
    try: OK = json.load(open(os.path.join(MORE, '공개허락.json'), encoding='utf-8'))
    except (OSError, ValueError): return 0
    if not isinstance(OK, dict) or not isinstance(OK.get('막음') or [], list) or any(not isinstance(OK.get(x) or [], list) for x in ('기본형', '확장형')) or not isinstance(OK.get('상한'), int): print('새 읽기: 허락 파일의 모양이 달라 아무것도 하지 않음'); return 0
    down = drop(OK)
    if down: print('새 읽기에서 내린 것', len(down), down[:20])
    box = os.path.join(MORE, '올릴것')
    if OK.get('모두내림') or not os.path.isdir(box): return 0
    A = {}; users = collections.defaultdict(set)
    for r in csv.DictReader(open(listf, encoding='utf-8-sig')):
        if r['순서'] in ('1', '2'): A.setdefault('%s_%s' % (r['단지코드'], r['평형']) + ('@2' if r['순서'] == '2' else ''), r)
        if r.get('원래주소'): users[r['원래주소']].add(r['단지코드'])
    D = os.path.dirname(listf); NO = plan_owner.numbers(os.path.join(D, 'plan_ledger.json')); BINS = area_bins.load(os.path.join(D, 'public_archive_linked.json'), os.path.join(cdir, '세대넓이구간.json'))
    if not NO: print('새 읽기: 수집 대장을 못 읽어 쉼'); return 0
    try: HOLD = json.load(open(os.path.join(PL, 'hold.json'), encoding='utf-8'))
    except (OSError, ValueError): HOLD = {}
    BAD = set(json.load(open(os.path.join(HERE, '눈검사_큰틀림.json'), encoding='utf-8'))) | set(OK.get('막음') or []); why = collections.Counter(); by = collections.defaultdict(list); n = 0; cap = int(OK.get('회차') or 1500); held = {}
    CITY = {r[0] for r in json.load(open(os.path.join(ROOT, 'data', 'apt', 'find.json'), encoding='utf-8'))}      # 견적·도면 쪽에 싣는 수도권 단지 목록
    BAD |= set(release_list.load(cdir)['되돌리기']); open_ = {}; mineN = 0
    for f in os.listdir(PL):      # 이미 이 길로 연 수(전체 상한을 넘지 않게)
        if f.startswith('A') and f.endswith('.json'):
            s = open(os.path.join(PL, f), encoding='utf-8').read(); mineN += s.count('"출처":"%s ' % SRC) + s.count('"출처": "%s ' % SRC)
    cap = max(0, min(cap, OK['상한'] - mineN))
    if not cap: print('새 읽기: 전체 상한 %d 에 닿음(지금 %d)' % (OK['상한'], mineN)); return 0
    for f in sorted(os.listdir(box)):
        if not f.endswith('.json'): continue
        k = f[:-5]; ext = k.endswith('@2'); code, name = (k[:-2] if ext else k).split('_', 1); nm = name + EXT if ext else name
        be = OK.get('확장형' if ext else '기본형') or []
        if not be: why['허락 없음'] += 1; continue
        if k in BAD: why['막음 목록'] += 1; continue
        if code not in open_:
            try: open_[code] = {t['이름']: t for t in json.load(open(os.path.join(PL, code + '.json'), encoding='utf-8'))['평형']}
            except OSError: open_[code] = {}
            except (ValueError, KeyError): open_[code] = None
        if open_[code] is None: why['단지 파일이 깨짐'] += 1; continue
        if nm in open_[code]: why['이미 열림'] += 1; continue
        a = A.get(k)
        if not a or code not in CITY: why['목록에 없음'] += 1; continue
        if not NAME.fullmatch(name): why['이름 모양'] += 1; continue
        h = HOLD.get(code)
        if h and ('평형' not in h or name in h['평형']): why['보류 단지'] += 1; continue
        area = float(a.get('전용면적') or 0); us = users.get(a.get('원래주소'), set())
        if len(us) > 1: why['같은 그림을 다른 단지도 씀'] += 1; held[k] = '같은 그림을 다른 단지도 씀'; continue
        w = plan_owner.why(code, name, a.get('원래주소'), us, NO, lambda c: area_bins.verdict(BINS.get(c), area), HOLD, BINS.get(code), area)
        if w: why['그림 주인'] += 1; held[k] = w; continue
        try: v = json.load(open(os.path.join(box, f), encoding='utf-8')); v['plan']['rooms'][0], v['plan']['그림']['벽선'], v['plan']['sum']['전용합'], float(v['점수'])
        except (OSError, ValueError, KeyError, IndexError, TypeError): why['재료가 깨짐'] += 1; continue
        if v.get('엔진') != OK.get('엔진') or v.get('옮김판') != OK.get('옮김판'): why['감사받은 판이 아님'] += 1; continue
        if (v.get('묶음') or 1) not in be: why['묶음 허락 없음'] += 1; continue
        if abs((v.get('전용') or 0) - area) > .011: why['전용면적이 바뀜'] += 1; continue
        t = {'이름': nm, '전용': area, '점수': v['점수'], 'plan': v['plan'], '출처': '%s %s·%s' % (SRC, v['엔진'], v['옮김판'])}
        if ext:
            z = open_[code].get(name); c = lambda p, k: sum(r.get('kind') == k for r in p.get('rooms') or [])
            if z and (z.get('그림순서') == 2 or (z.get('형') or {}).get('구분') == '확장형'): why['기본형 자리가 이미 확장형'] += 1; continue
            if z and (((z['plan'].get('sum') or {}).get('전용합') or 0) > v['plan']['sum']['전용합'] or c(v['plan'], '방') < c(z['plan'], '방') or c(v['plan'], '욕실') < c(z['plan'], '욕실')): why['짝인 기본형과 안 맞음'] += 1; held[k] = '짝인 기본형과 안 맞음'; continue
            t.update(도면='확장형', 형={'구분': '확장형', '근거': '두 그림 겹쳐 가림'})
        if v['점수'] < 85 or grade_rules.mark({'평형': [t]}, code): why['방 구성 규칙'] += 1; continue
        by[code].append((t, a.get('단지명') or code)); n += 1
        if n >= cap: why['다음 회차로'] += 1; break
    for code in list(by):      # 기본형이 하나도 없는 단지는 확장형만으로 열지 않는다(단지 쪽이 만들어지지 않아 잇는 자리가 비게 된다)
        if not any(t.get('도면') != '확장형' for t in list((open_[code] or {}).values()) + [t for t, _ in by[code]]): n -= len(by[code]); why['단지에 기본형이 없음'] += len(by.pop(code))
    new = 0; tmp = os.path.join(MORE, '공개_임시'); os.makedirs(tmp, exist_ok=True); [os.remove(os.path.join(tmp, x)) for x in os.listdir(tmp)]
    for code, L in by.items():
        p = os.path.join(PL, code + '.json'); P = json.load(open(p, encoding='utf-8')) if os.path.exists(p) else {'단지': L[0][1], '평형': []}; new += not P['평형']
        P['평형'] = sorted(P['평형'] + [t for t, _ in L], key=lambda t: (t.get('전용') or 0)); dump(os.path.join(tmp, code + '.json'), P)
    for x in os.listdir(tmp): shutil.move(os.path.join(tmp, x), os.path.join(PL, x)) if os.path.splitdrive(tmp)[0] != os.path.splitdrive(PL)[0] else os.replace(os.path.join(tmp, x), os.path.join(PL, x))
    json.dump(held, open(os.path.join(MORE, '못올림_그림주인.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    with open(os.path.join(MORE, '공개기록.jsonl'), 'a', encoding='utf-8') as h: h.write(json.dumps({'때': time.strftime('%Y-%m-%d %H:%M:%S'), '열림': [key_of(c, t) for c, L in by.items() for t, _ in L], '내림': down, '까닭': dict(why)}, ensure_ascii=False) + '\n')
    print('새 읽기로 연 주택형', n, '(확장형 %d)' % sum(t.get('도면') == '확장형' for L in by.values() for t, _ in L), '· 새 단지', new, '·', dict(why)); return n


if __name__ == '__main__': run(sys.argv[1], sys.argv[2])
