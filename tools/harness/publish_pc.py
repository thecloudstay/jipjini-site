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
     · 같은 그림을 다른 단지도 쓰는 평형은 국토부 세대 넓이 구간에 그 넓이가 있어야 함(area_bins.py, 등급과 상관없이)
   python3 tools/harness/publish_pc.py <변환폴더(상태.json·도면/)> <원본_목록.csv>
   결과: data/plans/<단지코드>.json · index.json · opened.json(날마다 열린 수)"""
import collections, csv, json, os, subprocess, sys, time
import cv2, numpy as np
import form_label, grade_rules, plan_form, plan_owner, room_apply, scale_ledger

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
PL = os.path.join(ROOT, 'data', 'plans')
CUT = 85.0
CUT_PENDING = 90      # 「검수 전」 문턱. 누리집에 적는 반올림 점수로 본다
TEXT_PY = r'D:\croll\학습\환경\Scripts\python.exe'      # 글자 인식이 깔린 파이썬(이 파일을 돌리는 파이썬에는 없음)
BASIS = 'public_archive_linked.json'      # 국토부 단지 자료(원본_목록.csv 옆)
WORDS = r'D:\croll\작업_방종류\txt.json'      # 원본 그림 속 방 이름 글자(열쇠 → [[글자, 믿음, 자리]])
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
        self.bad = set(json.load(open(os.path.join(HERE, '눈검사_큰틀림.json'), encoding='utf-8')))

    def why(self, k, v, a, d, area):
        import window_cause as wc
        if k in self.bad: return ['눈검사 큰 틀림']
        if len(self.src.get(a.get('원래주소'), ())) > 1: return ['같은 그림을 다른 단지도 씀']
        ver = '%s·%s' % (wc.VER, v.get('판')); m = self.memo.get(k)
        return (m[1] if m and m[0] == ver else self.color(k, v, a, d, area, ver)) or self.names(k, a, d)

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
        if self.kinds is None:
            try: self.kinds = {r['파일'].replace('/', '\\').lower(): r['종류'] for r in csv.DictReader(open(self.cls, encoding='utf-8-sig'))}
            except OSError: self.kinds = {}
        p = str(a.get('파일') or '').replace('/', '\\'); i = p.lower().rfind('\\plans\\'); o = wc.shape(d, area, self.kinds.get(p[i + 1:].lower()))
        if not o:
            try: im = cv2.imdecode(np.fromfile(a['파일'], np.uint8), 1)
            except OSError: im = None
            o = wc.reasons(d, im, [x[1] for x in v['점검'] if x and x[0] == 'R8'], area)
        self.memo[k] = [ver, o]; self.new += 1
        if self.new % 500 == 0: self.save()
        return o

    def save(self):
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
    rf = collections.Counter()
    try: TXT = json.load(open(WORDS, encoding='utf-8'))
    except (OSError, ValueError): TXT = {}
    try: HOLD = json.load(open(os.path.join(PL, 'hold.json'), encoding='utf-8'))
    except Exception: HOLD = {}
    for k, v in sorted(st.items()):
        grade = '' if ok(v) else '검수 전' if only_r8(v) else None
        if grade is None:
            continue
        f = os.path.join(cdir, '도면', k + '.json')
        if not os.path.exists(f) or k not in A:
            skipped += 1; continue
        code, name = k.split('_', 1); a = A[k]
        if held(HOLD, code, name):   # 2026-12-13 주소 대조에서 다른 단지 평면으로 판정 — 수집 대장이 주소로 다시 받을 때까지 올리지 않는다
            skipped += 1; continue
        d = json.load(open(f, encoding='utf-8')); mm = d.get('mmpp') or 0; G = d.get('그림') or {}
        if not mm or not G.get('벽선'):
            skipped += 1; continue
        area = float(a.get('전용면적') or d.get('전용') or 0)
        if len(PEND.src.get(a.get('원래주소'), ())) > 1:      # 같은 그림을 다른 단지도 씀 — 수집 번호가 같은 임대·분양 짝도 본다
            w = area_bins.verdict(BINS.get(code), area)
            if w == '없는 넓이': nowhere.append(k); continue
            if w != '있음': doubt[k] = w
        w = plan_owner.why(code, name, a.get('원래주소'), PEND.src.get(a.get('원래주소'), ()), NO, lambda c: area_bins.verdict(BINS.get(c), area), HOLD, BINS.get(code), area)
        if w: stranger[k] = w; continue
        if grade and PEND.why(k, v, a, d, area):
            continue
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
        pf = os.path.join(PL, code + '.json')
        P = json.load(open(pf, encoding='utf-8')) if os.path.exists(pf) else {'단지': a.get('단지명') or code, '평형': []}
        old_i = [i for i, t in enumerate(P['평형']) if t['이름'] == name]
        if old_i and grade and not P['평형'][old_i[0]].get('등급'): continue      # 이미 정식으로 열린 평형을 「검수 전」으로 낮추지 않는다
        if old_i:   # 2026-11-13 하네스 약속 1: 이미 열린 평형도 새 판으로 다시 통과하면 바꿔 끼운다(같은 판이면 그대로)
            if str(v.get('판') or '') and str(v.get('판')) in str(P['평형'][old_i[0]].get('출처', '')):
                continue
            P['평형'].pop(old_i[0]); replaced = globals().setdefault('_REPL', [0]); replaced[0] += 1
        t = {'이름': name, '전용': area, '점수': round(float(v['점수'])), 'plan': plan, '출처': '컴퓨터 일괄 변환 ' + str(v.get('판') or '')}
        if grade:
            t.update(등급=grade, 등급사유='원본 평면도에 창이 그려져 있지 않은 방: ' + ', '.join(sorted({str(x[1]) for x in v['점검'] if x and x[0] == 'R8'}))); pend += 1
        plan['척도']['꼴'] = drawn_form(a, d, G, mm, area, YEAR.get(code), kind)[0]      # 근거 문구는 내부용이라 공개 자료에 싣지 않는다
        w = scale_ledger.put(t, SCALE.get(k)); fixed[w] += 1      # 승인된 보정은 장부에서만 온다
        if k in SCALE and w != '넣음': again.append(k)
        try: rf[room_apply.fresh(k, name, area, plan, cv2.imdecode(np.fromfile(a['파일'], np.uint8), 1), TXT.get(k)).split(':')[0]] += 1      # 새 판이 칸 바로잡기를 되돌리지 않게
        except Exception as e: rf['칸 바로잡기 실패'] += 1; print(k, '칸 바로잡기 실패', str(e)[:80])
        P['평형'].append(t)
        P['평형'].sort(key=lambda t: t.get('전용') or 0)
        json.dump(P, open(pf, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':')); added += 1
        print(k, '올림', v['점수'], v.get('판정'))
    PEND.save(); PEND.read_names(cdir)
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
    return added


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
