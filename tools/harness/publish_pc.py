# -*- coding: utf-8 -*-
r"""대표 컴퓨터 일괄 변환 결과를 누리집에 올린다 (2026-11-13 대표 「도면 준비됨인데 왜 안 열리냐, 왜 자동이 아니냐」).
   컴퓨터는 받아 둔 원본을 집지니 도면으로 바꾸고(자료\변환\도면\<키>.json) 판정·점수를 상태.json 에 남긴다.
   그중 아래 기준을 넘은 평형만 data/plans 에 더한다. 원본 그림은 싣지 않는다 — 집지니가 다시 그린 도면만.
     · 원본 대조 점수 85점 이상(대표 기준) · 판정 통과 또는 예외(출고보류·오류 제외 — 안전 규칙 R1·R5·R10·R11·R16 위반 없음)
     · 주방 과대(R17)·창 없는 방(R8) 이 남은 평형도 뺀다(손님 눈에 바로 틀린 게 보이는 것)
     · 2026-12-26: 막힌 까닭이 창 없는 방(R8) 하나뿐이면 원본과 대조한다(window_cause.py). 원본 그림에도 그 방 창이 없고
       칸마다 바닥색이 맞을 때만 열고, 평형 자료에 등급 「검수 전」을 적는다. 같은 그림을 두 단지가 쓰는 평형은 열지 않는다
     · 2026-12-26 독립 감사 뒤: 「검수 전」은 90점 이상만(85~89점대는 무작위 40개 눈검사에서 큰 틀림이 3개를 넘어 모두 내림) ·
       침실 칸 3.5㎡ 이상 · 원본에 적힌 방 이름 글자와 방 칸이 하나씩 맞아야 함(room_text.py)
     · 2026-12-28: 그림 주인 확인(plan_owner.py) — 주소 속 단지 번호가 다르거나 다른 단지와 같은 그림인데 주인을 못 가리면 열지 않음
     · 2026-12-29 다시 보기(second_look.py): 규칙에 막힌 평형은 방 칸을 먼저 바로잡고 규칙을 다시 잰다. 주방 과대(R17)·문 안전(R5)·둘째 욕실(R18)·피트 외벽(R1)·
       현관문(R10)은 정확한 규칙으로 거르고, 남은 것이 없으면 정식, 창 없는 방뿐이고 90점 이상이면 「검수 전」. 어느 쪽이든 원본 바닥색·방 이름 대조를 통과해야 연다
     · 2026-12-30 대표 「검수 끝난 것만 자동으로, 의심 도면은 내리지 말고 다시 만들어지면 교체」: 새로 여는 것은 정식만. 「검수 전」이 될 것은 열지 않고 검수대기.json 에
       까닭과 함께 쌓는다. 허락·교체·되돌리기는 공개지시.json 으로 한다(release_list.py). 이미 열린 「검수 전」은 그대로 둔다
     · 같은 그림을 다른 단지도 쓰는 평형은 국토부 세대 넓이 구간에 그 넓이가 있어야 함(area_bins.py, 등급과 상관없이)
   python3 tools/harness/publish_pc.py <변환폴더(상태.json·도면/)> <원본_목록.csv>
   결과: data/plans/<단지코드>.json · index.json · opened.json(날마다 열린 수)"""
import collections, csv, json, os, subprocess, sys, time
import cv2, numpy as np
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))      # tools\plan_check.py 를 kitchen_cause·second_look 이 쓴다. 없으면 이 파일이 아예 뜨지 않는다(2026-12-31 밤 5회차 실패)
import form_label, grade_rules, plan_form, plan_owner, publish_more, release_list, room_apply, scale_ledger, second_look

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
PL = os.path.join(ROOT, 'data', 'plans')
CUT = 85.0
CUT_PENDING = 90      # 「검수 전」 문턱. 누리집에 적는 반올림 점수로 본다
TEXT_PY = r'D:\croll\학습\환경\Scripts\python.exe'      # 글자 인식이 깔린 파이썬(이 파일을 돌리는 파이썬에는 없음)
BASIS = 'public_archive_linked.json'      # 국토부 단지 자료(원본_목록.csv 옆)
WORDS = r'D:\croll\작업_방종류\txt.json'      # 원본 그림 속 방 이름 글자(열쇠 → [[글자, 믿음, 자리]])
LOOKS = 0      # 2027-01-01 쉼(전에는 100). 첫 회차 눈검사 40개에서 큰 틀림이 4개로 멈춤 문턱에 닿음(가위표 빈칸·승강기 칸을 집 안으로 칠함). 같은 도면을 새 읽기 엔진(publish_more.py, 큰 틀림 2.5~5%)이 다시 읽고 있어 그쪽 결과를 먼저 쓴다
LOOK_SEC = 720      # 시작하고 12분이 지나면 더 보지 않는다(컴퓨터가 바쁜 때 30분을 넘기지 않게)
BLOCK = ('R16', 'R17', 'R18', 'R8')   # R18 둘째 욕실 놓침(2026-11-15)


def ok(v):
    return (isinstance(v.get('점수'), (int, float)) and v['점수'] >= CUT and v.get('판정') in ('통과', '예외')
            and not any(x and x[0] in BLOCK for x in v.get('점검') or []))


def only_r8(v):
    """창 없는 방 말고는 막힐 것이 없는 평형"""
    P = v.get('점검') or []
    return any(x and x[0] == 'R8' for x in P) and round(v.get('점수') or 0) >= CUT_PENDING and ok(dict(v, 점검=[x for x in P if x and x[0] != 'R8']))


def held(HOLD, code, name):
    """다른 단지 평면이 붙은 단지. 「평형」 칸이 있으면 그 평형만"""
    h = HOLD.get(code); return bool(h) and ('평형' not in h or name in h['평형'])


def scale_kind(cdir, k, d):
    """축척을 무엇으로 잡았는지: 치수(원본의 치수선) · 면적(전용면적). 2026-12-27 까지 늘 「면적」으로 적어 절반(치수선 7,303평형)이 틀려 있었다.
       변환 도면에 적혀 있으면 그대로, 없으면 방 읽기 기록에서 찾는다. 기록의 축척이 이 도면의 축척과 다르면 다른 판이라 쓰지 않는다"""
    s = (d.get('척도') or {}).get('방식')
    if s: return s
    f = os.path.join(os.path.dirname(os.path.realpath(os.path.join(cdir, '도면'))), '방읽기', k + '.json')
    try: r = json.load(open(f, encoding='utf-8')).get('읽기') or {}
    except (OSError, ValueError): return '확인 안 됨'
    if not r.get('mmpp'): return '면적'      # 방 읽기가 축척을 못 잡으면 변환이 전용면적으로 잡는다(pc_convert.py)
    return r.get('척도') or '확인 안 됨' if abs(r['mmpp'] - d['mmpp']) < 1e-6 * d['mmpp'] else '확인 안 됨'


def drawn_form(a, d, G, mm, area, year, kind):
    """기본형·확장형 추정(plan_form.py). 표시만 한다 — 축척은 여기서 고치지 않는다"""
    try: im = cv2.imdecode(np.fromfile(a['파일'], np.uint8), 1)
    except OSError: im = None
    if im is None or not area: return '알 수 없음', '원본 그림을 못 읽음'
    return plan_form.form(im, d.get('rooms') or [], G.get('샷시'), G.get('벽'), d['W'], d['H'], mm, area, year, kind)


class Pending:
    """「검수 전」으로 열어도 되는지. 판정은 변환 판마다 한 번만 하고 cdir/창없는방_판정.json 에 남긴다"""
    def __init__(self, cdir, listf, rows):
        self.f = os.path.join(cdir, '창없는방_판정.json')
        try: self.memo = json.load(open(self.f, encoding='utf-8'))
        except Exception: self.memo = {}
        self.src = collections.defaultdict(set); self.kinds = None; self.cls = os.path.join(os.path.dirname(listf), '분류', '분류표.csv'); self.new = 0
        for r in rows:
            if r.get('원래주소'): self.src[r['원래주소']].add(r['단지코드'])
        self.textf = os.path.join(cdir, '방이름_글자.json'); self.todo = []
        try: self.text = json.load(open(self.textf, encoding='utf-8'))
        except Exception: self.text = {}
        self.lookf = os.path.join(cdir, '다시보기_판정.json'); self.looked = 0; self.wait = 0
        try: self.looks = json.load(open(self.lookf, encoding='utf-8'))
        except Exception: self.looks = {}
        self.t0 = time.time(); self.hold = {}      # 이번 회차의 검수 대기: 열쇠 → {지문, 까닭}
        self.bad = set(json.load(open(os.path.join(HERE, '눈검사_큰틀림.json'), encoding='utf-8')))      # 열쇠 → 까닭

    def why(self, k, v, a, d, area):
        import window_cause as wc
        if k in self.bad: return ['눈검사 큰 틀림']
        if len(self.src.get(a.get('원래주소'), ())) > 1: return ['같은 그림을 다른 단지도 씀']
        ver = '%s·%s' % (wc.VER, v.get('판')); m = self.memo.get(k)
        return (m[1] if m and m[0] == ver else self.color(k, v, a, d, area, ver)) or self.names(k, a, d)

    def again(self, k, v, a, d, area, words, allow=None, made=''):
        """규칙에 막혔거나 「검수 전」 대조에서 떨어진 평형을 칸 바로잡기 뒤 다시 본다 → (등급, 새 도면, 점검) · 막히면 (None, None, []). 판정은 판마다 한 번만.
           allow: 검수가 끝났다고 허락한 지문. 없으면 「검수 전」은 대기에 쌓고 막는다. made: 다시 만든 도면의 지문(정식일 때만 연다)"""
        if k in self.bad and not made: return None, None, []
        words = words if isinstance(words, list) else self.text.get(k)
        if words is None: self.todo.append([k, a['파일'], d]); return None, None, []      # 글자를 읽을 줄에 세우고 다음 회차에
        ver = second_look.stamp(v) + (':' + made if made else ''); kk = k + ('#다시 만듦' if made else ''); m = self.looks.get(kk)
        if m and m[0] == ver and m[1] is None: return None, None, []
        if m and m[0] == ver and m[1] and allow != ver: self.hold[k] = {'지문': ver, '까닭': m[2]}; return None, None, []
        if self.looked >= LOOKS or time.time() - self.t0 > LOOK_SEC: self.wait += 1; return None, None, []      # 「열림」으로 적힌 것도 센다(합치기가 실패해 자료가 되돌아가도 한꺼번에 다시 보지 않게)
        self.looked += 1
        if self.looked % 25 == 0: self.save_looks()      # 시간 제한에 끊겨도 여기까지는 남는다
        try: im = cv2.imdecode(np.fromfile(a['파일'], np.uint8), 1)
        except OSError: im = None
        try: g, new, w, chk = second_look.look(k, v, area, d, im, words, self.kind(a))
        except Exception as e: print(k, '다시 보기 실패', str(e)[:80]); return None, None, []
        if g and len(self.src.get(a.get('원래주소'), ())) > 1: g, w = None, ['같은 그림을 다른 단지도 씀']      # 「검수 전」은 같은 그림을 다른 단지도 쓰면 열지 않는다(위 why 와 같음)
        if g: w = ['원본에 창이 없는 방: ' + ', '.join(sorted({str(x[1]) for x in chk if x and x[0] == 'R8'}))]
        if g and made: g, w = None, ['다시 만든 도면도 「검수 전」'] + w
        self.looks[kk] = [ver, g, w]
        if g and allow != ver: self.hold[k] = {'지문': ver, '까닭': w}; return None, None, []
        return (g, new, chk) if g is not None else (None, None, [])

    def shut(self, k, v):
        """이 판에서 이미 막힌 것. 도면 파일을 읽지 않고 건너뛴다"""
        m = self.looks.get(k); return bool(m) and m[1] is None and m[0] == second_look.stamp(v)

    def full(self, k):
        """이번 회차 몫을 다 봤으면, 아직 판정이 없는 것은 도면 파일을 읽지 않고 다음 회차로 넘긴다. 전에는 남은 2만 개를 모두 읽어 회차가 30분에 걸렸다(2027-01-01)"""
        if k in self.looks or not (self.looked >= LOOKS or time.time() - self.t0 > LOOK_SEC): return False
        self.wait += 1; return True

    def kind(self, a):
        """그림 분류표의 종류(평면 / 그 밖)"""
        if self.kinds is None:
            try: self.kinds = {r['파일'].replace('/', '\\').lower(): r['종류'] for r in csv.DictReader(open(self.cls, encoding='utf-8-sig'))}
            except OSError: self.kinds = {}
        p = str(a.get('파일') or '').replace('/', '\\'); i = p.lower().rfind('\\plans\\'); return self.kinds.get(p[i + 1:].lower())

    def names(self, k, a, d):
        """원본의 방 이름 글자와 우리 방 칸 대조. 아직 안 읽은 그림은 이번에는 열지 않고 읽을 줄에 세운다(다음 회차에 판정)"""
        import room_text
        if k not in self.text: self.todo.append([k, a['파일'], d]); return ['방 이름 글자를 아직 안 읽음']
        return room_text.check(self.text[k], d.get('rooms') or [])

    def read_names(self, cdir, limit=150):
        """못 읽은 그림을 글자 인식 파이썬으로 읽어 둔다(창 없이, 한 회차에 150장까지)"""
        if not self.todo or not os.path.exists(TEXT_PY): return
        f = os.path.join(cdir, '방이름_할일.json')
        json.dump([[k, p, os.path.join(cdir, '도면', k + '.json')] for k, p, _ in self.todo[:limit]], open(f, 'w', encoding='utf-8'), ensure_ascii=False)
        try: subprocess.run([TEXT_PY, os.path.join(HERE, 'room_text.py'), f, self.textf], capture_output=True, timeout=1200, creationflags=0x08000000 if os.name == 'nt' else 0)
        except (OSError, subprocess.SubprocessError) as e: print('방 이름 읽기 실패', str(e)[:80])

    def color(self, k, v, a, d, area, ver):
        import window_cause as wc
        o = wc.shape(d, area, self.kind(a))
        if not o:
            try: im = cv2.imdecode(np.fromfile(a['파일'], np.uint8), 1)
            except OSError: im = None
            o = wc.reasons(d, im, [x[1] for x in v['점검'] if x and x[0] == 'R8'], area)
        self.memo[k] = [ver, o]; self.new += 1
        if self.new % 500 == 0: self.save()
        return o

    def save_looks(self):
        with open(self.lookf + '.tmp', 'w', encoding='utf-8') as h: json.dump(self.looks, h, ensure_ascii=False)
        os.replace(self.lookf + '.tmp', self.lookf)

    def save(self):
        self.save_looks()
        if self.new: json.dump(self.memo, open(self.f, 'w', encoding='utf-8'), ensure_ascii=False)


def main(cdir, listf):
    st = json.load(open(os.path.join(cdir, '상태.json'), encoding='utf-8'))
    rows = list(csv.DictReader(open(listf, encoding='utf-8-sig'))); A = {}
    for r in rows: A.setdefault('%s_%s' % (r['단지코드'], r['평형']), r)      # 평형의 첫 그림(변환이 쓰는 그림)
    added = skipped = pend = 0; PEND = Pending(cdir, listf, rows)
    import area_bins
    try: BINS = area_bins.load(os.path.join(os.path.dirname(listf), BASIS), os.path.join(cdir, '세대넓이구간.json'))
    except OSError: BINS = {}
    NO = plan_owner.numbers(os.path.join(os.path.dirname(listf), 'plan_ledger.json')); stranger = {}
    if not NO: raise SystemExit('수집 대장(plan_ledger.json)을 못 읽어 그림 주인을 확인할 수 없음 — 공개를 멈춤')
    doubt = {}; nowhere = []; SCALE = scale_ledger.load(); fixed = collections.Counter(); again = []
    YEAR = {r[0]: int(str(r[4])[:4]) for r in json.load(open(os.path.join(ROOT, 'data', 'apt', 'find.json'), encoding='utf-8')) if str(r[4])[:4].isdigit()}
    rf = collections.Counter(); twice = []
    # 고친 단지 파일은 임시 자리에 쓰고 끝에 한꺼번에 옮긴다. 시간 제한에 끊겨도 반쯤 고친 자료가 공개 자리에 남지 않게(깃은 새로 생긴 파일을 되돌리지 못한다)
    STAGE = os.path.join(cdir, '공개_임시'); MOVING = os.path.join(cdir, '공개_옮기는중.json'); os.makedirs(STAGE, exist_ok=True)
    for n in os.listdir(STAGE): os.remove(os.path.join(STAGE, n))
    for n in release_list.read(MOVING, []):      # 앞 회차가 옮기다 끊겼으면 그때 새로 생긴 단지 파일을 치운다. 판정은 남아 있어 이번에 다시 연다
        if os.path.exists(os.path.join(PL, n)): os.remove(os.path.join(PL, n))
    def spot(code): f = os.path.join(STAGE, code + '.json'); return f if os.path.exists(f) else os.path.join(PL, code + '.json')
    last = {}      # 마지막으로 읽은 단지 하나. 파일을 고치면 비운다
    def plans_of(code):
        if code not in last:
            last.clear()
            try: last[code] = {t['이름']: t for t in json.load(open(spot(code), encoding='utf-8'))['평형']}
            except (OSError, ValueError, KeyError): last[code] = {}
        return last[code]
    try: TXT = json.load(open(WORDS, encoding='utf-8'))
    except (OSError, ValueError): TXT = {}
    try: HOLD = json.load(open(os.path.join(PL, 'hold.json'), encoding='utf-8'))
    except Exception: HOLD = {}
    ORDER = release_list.load(cdir); CAND = release_list.candidates(cdir, ORDER); ALLOW = {k: w['지문'] for k, w in ORDER['열기'].items()}; SHUT = {k for k, w in ORDER['되돌리기'].items() if w['지문'] == release_list.OPENED}
    back = release_list.undo(cdir, ORDER, PL); st.update({k: {'점수': c.get('점수'), '판정': '통과', '판': c.get('판'), '점검': []} for k, c in CAND.items()}); swaps = []
    for k, v in sorted(st.items(), key=lambda x: (x[0] not in CAND and x[0] not in ALLOW, x[0])):      # 허락된 것 먼저(회차 상한에 밀리지 않게)
        cand = CAND.get(k)
        grade = '' if ok(v) else '검수 전' if only_r8(v) else None; new = None; chk = v.get('점검') or []
        if not (isinstance(v.get('점수'), (int, float)) and v['점수'] >= CUT) or v.get('판정') == '오류':
            continue
        if grade != '' and not cand and (PEND.shut(k, v) or PEND.full(k)): continue
        if not cand and '_' in k:      # 이미 같은 판으로 열린 것은 도면 파일을 읽지 않는다. 뒤에서도 그대로 두던 것이라 결과는 같고, 회차마다 하드디스크에서 1만 3천 개를 읽느라 30분을 넘기던 것이 없어진다(2027-01-01)
            z = plans_of(k.split('_', 1)[0]).get(k.split('_', 1)[1])
            if z and (publish_more.mine(z) or str(v.get('판') or '') and str(v.get('판')) in str(z.get('출처', ''))): continue
        f = os.path.join(cdir, '도면', k + '.json')
        if not (cand or os.path.exists(f)) or k not in A:
            skipped += 1; continue
        code, name = k.split('_', 1); a = A[k]
        if held(HOLD, code, name):   # 2026-12-13 주소 대조에서 다른 단지 평면으로 판정 — 수집 대장이 주소로 다시 받을 때까지 올리지 않는다
            skipped += 1; continue
        d = cand['도면'] if cand else json.load(open(f, encoding='utf-8')); mm = d.get('mmpp') or 0; G = d.get('그림') or {}
        if not mm or not G.get('벽선'):
            skipped += 1; continue
        area = float(a.get('전용면적') or d.get('전용') or 0)
        if len(PEND.src.get(a.get('원래주소'), ())) > 1:      # 같은 그림을 다른 단지도 씀 — 수집 번호가 같은 임대·분양 짝도 본다
            w = area_bins.verdict(BINS.get(code), area)
            if w == '없는 넓이': nowhere.append(k); continue
            if w != '있음': doubt[k] = w
        w = plan_owner.why(code, name, a.get('원래주소'), PEND.src.get(a.get('원래주소'), ()), NO, lambda c: area_bins.verdict(BINS.get(c), area), HOLD, BINS.get(code), area)
        if w: stranger[k] = w; continue
        live = plans_of(code).get(name)
        if live and publish_more.mine(live): continue      # 새 읽기 엔진으로 연 도면은 옛 변환으로 덮지 않는다(2026-12-31)
        if cand:      # 허락된 교체: 다시 만든 도면도 심사를 처음부터 다시 받고 정식일 때만 바꾼다
            if live and release_list.swapped(live) == cand['지문']: continue
            grade, new, chk = PEND.again(k, v, a, d, area, TXT.get(k), made=cand['지문'])
            if grade is None: print(k, '교체 안 함', (PEND.looks.get(k + '#다시 만듦') or [0, 0, '다음 회차에'])[2]); continue
        elif live:      # 이미 열린 평형은 예전 길 그대로(칸을 바꾸지 않는다). 교체한 도면은 허락 없이 덮지 않는다
            if release_list.swapped(live) or grade is None or grade and PEND.why(k, v, a, d, area): continue
        elif k in PEND.bad or k in SHUT: skipped += 1; continue      # 눈검사에서 큰 틀림으로 본 것과 되돌린 것은 새로 변환해 규칙을 통과해도 열지 않는다
        elif grade != '':      # 규칙에 막혔거나 창 없는 방이 남은 것: 칸을 바로잡고 다시 본 뒤에만 연다
            grade, new, chk = PEND.again(k, v, a, d, area, TXT.get(k), ALLOW.get(k))
            if grade is None: continue
        kind = scale_kind(cdir, k, d)
        rooms = []
        for q in d.get('rooms') or []:
            P = q.get('pts') or []
            if len(P) < 3: continue
            rooms.append({'name': q.get('name') or q.get('kind'), 'kind': q.get('kind'), 'pts': P,
                          'area': round(abs(cv2.contourArea(np.array(P, np.float32))) * mm * mm / 1e6, 2)})
        cnt = lambda kk: sum(1 for q in rooms if q.get('kind') == kk)
        plan = {'W': d['W'], 'H': d['H'], 'mmpp': mm,
                'sum': {'방': cnt('방'), '욕실': cnt('욕실'), '발코니': cnt('발코니'),
                        '전용합': round(sum(q['area'] for q in rooms if q.get('kind') not in ('발코니', '공용', '피트')), 1)},
                '척도': {'방식': kind}, 'rooms': rooms,
                '창': [{'x1': s[1], 'y1': s[2], 'x2': s[3], 'y2': s[4]} for s in G.get('샷시') or []],
                '문': [q for q in G.get('문') or [] if isinstance(q, dict)],
                '외곽': None, '치수줄': None, '기구': G.pop('기구', None), '그림': {kk: vv for kk, vv in G.items() if kk not in ('점검',)}}
        pf = spot(code)
        P = json.load(open(pf, encoding='utf-8')) if os.path.exists(pf) else {'단지': a.get('단지명') or code, '평형': []}
        old_i = [i for i, t in enumerate(P['평형']) if t['이름'] == name]
        if old_i and grade: continue      # 이미 열린 평형을 「검수 전」으로 바꿔 끼우지 않는다
        old = P['평형'][old_i[0]] if old_i else None
        if cand and old_i: P['평형'].pop(old_i[0])
        elif old_i:   # 2026-11-13 하네스 약속 1: 이미 열린 평형도 새 판으로 다시 통과하면 바꿔 끼운다(같은 판이면 그대로)
            if str(v.get('판') or '') and str(v.get('판')) in str(P['평형'][old_i[0]].get('출처', '')):
                continue
            P['평형'].pop(old_i[0]); replaced = globals().setdefault('_REPL', [0]); replaced[0] += 1
        if new:      # 규칙을 다시 잰 바로 그 칸을 올린다
            I = [i for i, q in enumerate(new['rooms']) if len(q.get('pts') or []) >= 3]; at = {i: j for j, i in enumerate(I)}; cells = new['그림'].get('칸')      # 칸은 방을 차례로 가리킨다
            room_apply.put(plan, [{n: new['rooms'][i][n] for n in ('name', 'kind', 'pts', 'area', '근거', '경계') if n in new['rooms'][i]} for i in I], {n: new['sum'][n] for n in ('방', '욕실', '발코니', '전용합', '마루합', '마루합_추정뺌')},
                           None if cells is None else [dict(c, i=at[c['i']]) for c in cells if c.get('i') in at]); twice.append([k, '검수 끝' if grade else '정식'])
        t = {'이름': name, '전용': area, '점수': round(float(v['점수'])), 'plan': plan, '출처': '컴퓨터 일괄 변환 ' + str(v.get('판') or '')}
        if cand: t.update(출처='%s %s %s' % (release_list.MADE, v.get('판') or '', cand['지문']), 확인=time.strftime('%Y-%m-%d'))
        elif grade: t['확인'] = time.strftime('%Y-%m-%d')      # 검수가 끝나 여는 것이라 정식이다(grade_rules.py 가 건너뛴다)
        plan['척도']['꼴'] = drawn_form(a, d, G, mm, area, YEAR.get(code), kind)[0]      # 근거 문구는 내부용이라 공개 자료에 싣지 않는다
        w = scale_ledger.put(t, SCALE.get(k)); fixed[w] += 1      # 승인된 보정은 장부에서만 온다
        if k in SCALE and w != '넣음': again.append(k)
        try: rf['다시 보기에서 바로잡음' if new else room_apply.fresh(k, name, area, plan, cv2.imdecode(np.fromfile(a['파일'], np.uint8), 1), TXT.get(k)).split(':')[0]] += 1      # 새 판이 칸 바로잡기를 되돌리지 않게
        except Exception as e: rf['칸 바로잡기 실패'] += 1; print(k, '칸 바로잡기 실패', str(e)[:80])
        if not old_i and not t.get('확인'):      # 새로 여는 것이 방 구성 규칙에 걸려 「검수 전」이 될 것이면 열지 않고 대기에
            ver = second_look.stamp(v)
            if grade_rules.mark({'평형': [t]}, code):
                w = [t.pop('등급사유')]; t.pop('등급')
                if new: twice.pop(); PEND.looks[k] = [ver, '검수 전', w]
                if ALLOW.get(k) != ver: PEND.hold[k] = {'지문': ver, '까닭': w}; continue
                t['확인'] = time.strftime('%Y-%m-%d')
                if new: twice.append([k, '검수 끝'])
        if cand:
            twice.pop(); w = grade_rules.why(plan['rooms'], area)
            if w: print(k, '교체 안 함', w); continue
            release_list.keep_old(cdir, k, cand['지문'], old); swaps.append(k)
        P['평형'].append(t)
        P['평형'].sort(key=lambda t: t.get('전용') or 0)
        with open(os.path.join(STAGE, code + '.json'), 'w', encoding='utf-8') as h: json.dump(P, h, ensure_ascii=False, separators=(',', ':'))
        added += 1; last.clear()
        print(k, '올림', v['점수'], v.get('판정'))
    PEND.save(); PEND.read_names(cdir)
    json.dump(twice, open(os.path.join(cdir, '다시보기_새로열림.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    if twice:      # 회차마다 쌓는다. 되돌리기(release_list.py)가 읽는다
        with open(os.path.join(cdir, '다시보기_열림기록.jsonl'), 'a', encoding='utf-8') as h: h.write(json.dumps({'때': time.strftime('%Y-%m-%d %H:%M:%S'), '판': second_look.VER, '열림': [[k, g, str(st[k].get('판') or '')] for k, g in twice]}, ensure_ascii=False) + '\n')
    names = sorted(os.listdir(STAGE)); release_list.write(MOVING, [n for n in names if not os.path.exists(os.path.join(PL, n))])
    for n in names: os.replace(os.path.join(STAGE, n), os.path.join(PL, n))
    for k, w in PEND.hold.items(): w.update(점수=round(st[k].get('점수') or 0), 전용=float(A[k].get('전용면적') or 0), 단지=A[k].get('단지명') or '')
    release_list.write(os.path.join(cdir, release_list.WAIT), {k: PEND.hold[k] for k in sorted(PEND.hold)}); print('검수 대기', len(PEND.hold), '· 다시 만든 도면으로 바꿈', len(swaps), swaps[:20], '· 옛 도면으로 되돌림', len(back[0]), back[0][:20], '· 닫음', len(back[1]), back[1][:20])
    if twice or PEND.wait: print('다시 보기로 연 평형', len(twice), dict(collections.Counter(g for _, g in twice)), '· 다음 회차로 미룬 수', PEND.wait)
    try: publish_more.run(cdir, listf)      # 새 읽기 엔진으로 통과한 도면(허락 파일이 있을 때만). 여기서 넘어져도 앞에서 연 것은 그대로 간다
    except Exception as e: print('새 읽기 올리기 실패', type(e).__name__, str(e)[:200])
    gone = plan_owner.sweep(PL, HOLD)
    if gone: print('보류 목록에 올라 내린 평형', len(gone), gone[:20])
    if stranger: print('그림 주인이 달라 열지 않은 평형', len(stranger), list(stranger.items())[:10])
    json.dump({'그림 주인 다름(막음)': stranger, '없는 넓이(막음)': nowhere, '넓이 자료가 비었거나 의심스러움(막지 않음)': doubt}, open(os.path.join(cdir, '넓이대조.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    codes = sorted(os.path.basename(x)[:-5] for x in os.listdir(PL) if x.startswith('A') and x.endswith('.json'))
    json.dump(codes, open(os.path.join(PL, 'index.json'), 'w', encoding='utf-8'))
    low = grade_rules.sweep(PL)      # 새 판으로 바꿔 끼우며 등급이 사라져도 규칙에 걸리면 다시 「검수 전」
    if low: print('방 구성이 덜 나뉘어 「검수 전」으로 둔 평형', len(low), low[:20])
    print('기본형·확장형 표시', *form_label.sweep(PL, {k: a.get('크기') for k, a in A.items()}))      # 새 판으로 바꿔 끼워도 표시가 남게 늘 다시 적용
    nt = sum(len(json.load(open(os.path.join(PL, c + '.json'), encoding='utf-8'))['평형']) for c in codes)
    lf = os.path.join(PL, 'opened.json'); log = json.load(open(lf, encoding='utf-8')) if os.path.exists(lf) else []
    day = time.strftime('%Y-%m-%d'); log = [x for x in log if x['날'] != day] + [{'날': day, '단지': len(codes), '평형': nt}]
    json.dump(sorted(log, key=lambda x: x['날']), open(lf, 'w', encoding='utf-8'), ensure_ascii=False)
    if rf: print('방 칸 바로잡기', dict(rf))
    if again: print('축척 장부를 다시 재야 하는 평형(새 판의 축척이 달라 보정을 넣지 않음)', len(again), again[:20])
    json.dump(again, open(os.path.join(cdir, '축척_다시재기.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    if fixed['넣음']: print('축척 보정을 다시 넣은 평형', fixed['넣음'])
    print('새로 연·새 판으로 바꾼 평형', added, '(그중 바꿔 끼움 %d, 검수 전 %d)' % (globals().get('_REPL', [0])[0], pend), '· 건너뜀', skipped, '· 열린 단지', len(codes), '· 열린 평형', nt)
    os.remove(MOVING); return added


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
