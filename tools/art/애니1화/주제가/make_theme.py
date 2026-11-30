#!/usr/bin/env python3
"""1화 주제가(오프닝·엔딩) 작곡·합성·마무리. 선율은 새로 쓴 것(기존 곡 참조 없음).
사용: python3 make_theme.py  -> 같은 폴더에 미디·소리·가사표를 만든다."""
import mido, random, json, os, subprocess, sys
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt
random.seed(1127)
OUT = os.path.dirname(os.path.abspath(__file__))
SF = '/tmp/mus/node_modules/generaluser/GeneralUser.sf2'
SR = 44100
NAMES = ['도','도#','레','레#','미','파','파#','솔','솔#','라','라#','시']
def pname(n): return f'{NAMES[n%12]}{n//12-1}'

def swing(b):
    f = b - int(b // 1); d = 0.0
    for p, s in ((.25, .0125), (.5, .05), (.75, .0625)):
        if abs(f - p) < 0.01: d = s
    return b + d

class Song:
    def __init__(s, name, bpm):
        s.name, s.bpm = name, bpm; s.notes = []; s.ccs = []; s.bends = []; s.prog = {}; s.lyr = []
    def inst(s, ch, prog, vol, pan, rev, cho=0): s.prog[ch] = (prog, vol, pan, rev, cho)
    def n(s, ch, note, beat, dur, vel, sw=False, hum=0.0, late=0):
        if sw: beat = swing(beat)
        beat += late / 480 + (random.uniform(-hum, hum) if hum else 0)
        s.notes.append((max(0, beat), ch, int(note), max(1, min(127, int(vel))), dur))
    def cc(s, beat, ch, c, v): s.ccs.append((beat, ch, c, int(v)))
    def bend(s, beat, ch, v): s.bends.append((beat, ch, int(v)))
    def end_beat(s): return max(b + d for b, _, _, _, d in s.notes)
    def save(s, path, pick, rev_on=True, rev_override=None, extra_end=0):
        m = mido.MidiFile(ticks_per_beat=480); t = mido.MidiTrack(); m.tracks.append(t)
        t.append(mido.MetaMessage('set_tempo', tempo=mido.bpm2tempo(s.bpm), time=0))
        chans = {c for b, c, n, v, d in s.notes if pick(c, n)}
        ev = []
        for c in chans:
            p, v, pan, rev, cho = s.prog[c]
            if rev_override is not None: rev = rev_override
            elif not rev_on: rev = 0
            if c != 9: ev.append((0, 0, mido.Message('program_change', channel=c, program=p)))
            for cc, val in ((7, v), (10, pan), (91, rev), (93, cho if rev_on else 0)): ev.append((0, 0, mido.Message('control_change', channel=c, control=cc, value=val)))
        T = lambda b: int(round(b * 480)) + 240
        for b, c, n, v, d in s.notes:
            if pick(c, n):
                ev.append((T(b), 2, mido.Message('note_on', channel=c, note=n, velocity=v)))
                ev.append((T(b + d), 1, mido.Message('note_off', channel=c, note=n, velocity=0)))
        for b, c, cc, val in s.ccs:
            if c in chans and cc in (1, 11): ev.append((T(b), 0, mido.Message('control_change', channel=c, control=cc, value=val)))
        for b, c, val in s.bends:
            if c in chans: ev.append((T(b), 0, mido.Message('pitchwheel', channel=c, pitch=val)))
        for b, c, p in getattr(s, 'pc', []):
            if c in chans: ev.append((T(b), 0, mido.Message('program_change', channel=c, program=p)))
        ev.sort(key=lambda e: (e[0], e[1])); last = 0
        for tk, _, msg in ev:
            msg.time = tk - last; last = tk; t.append(msg)
        m.save(path)

def fold(x, lo): return (x - lo) % 12 + lo
# 화음 표: 이름 -> (근음 음이름 번호, 종류)
CH = {'Fmaj7': (5, 'maj'), 'Gm7': (7, 'min'), 'Am7': (9, 'min'), 'D7': (2, 'dom'), 'Cmaj7': (0, 'maj'), 'Bm7': (11, 'min'),
      'Em7': (4, 'min'), 'Gmaj9': (7, 'maj'), 'E7': (4, 'dom'), 'C7': (0, 'dom'), 'Bb': (10, 'maj')}
IV = {'maj': (4, 11, 14), 'min': (3, 10, 14), 'dom': (4, 10, 14)}
def voic(name, lo=58, hi=76, third_seventh_only=False):
    r, q = CH[name]; ivs = IV[q] if not third_seventh_only else IV[q][:2]
    return sorted(fold(48 + r + i, lo) for i in ivs)
def rootn(name, lo=36): return fold(CH[name][0], lo)

def strum(S, ch, notes, beat, dur, vel, sw=False):
    for k, x in enumerate(notes): S.n(ch, x, beat, dur, vel - k * 3, sw, late=k * random.randint(5, 15))

def bass_bar(S, ch, segs, bar0, nxt_root, style='slap'):
    for i, (st, ln, name) in enumerate(segs):
        r = rootn(name); b0 = bar0 + st
        nr = rootn(segs[i + 1][2]) if i + 1 < len(segs) else nxt_root
        ap = nr + (1 if r <= nr and (nr - r) % 12 else -1) if nr != r else nr + 1
        ap = nr - 1 if (b0 // 1) % 2 else nr + 1
        if style == 'slap':
            if ln >= 4:
                pat = [(0, r, .45, 102), (.75, r + 12, .2, 80), (1.5, r, .3, 88), (2.25, r + 7, .2, 70), (2.75, r + 12, .25, 84), (3.5, ap, .22, 86), (3.75, nr, .22, 92)]
            else:
                pat = [(0, r, .5, 102), (.75, r + 12, .2, 80), (1.5, ap, .22, 86), (1.75, nr, .2, 92)]
            for bb, nn, d, v in pat: S.n(ch, nn, b0 + bb, d, v, True, .01)
        else:  # 손가락 베이스(엔딩)
            if ln >= 4:
                pat = [(0, r, 1.4, 92), (1.5, r + 12, .3, 70), (2.5, r + 7, .6, 74), (3.5, ap, .4, 78)]
            else:
                pat = [(0, r, 1.2, 90), (1.5, ap, .4, 76)]
            for bb, nn, d, v in pat: S.n(ch, nn, b0 + bb, d, v, False, .01)

def lead_line(S, lines, ch, dbl=None, vib_ch=True, dbl_oct=12, dbl_vel=0.62, scoop=True):
    """lines: [(시작박, [(상대시작, 음높이, 글자, 길이(없으면 자동))...], 줄번호)] — 절대 박 단위"""
    allnotes = []
    for base, notes, ln in lines:
        for i, nt in enumerate(notes):
            st, p, chr_ = nt[0], nt[1], nt[2]; d = nt[3] if len(nt) > 3 else None
            nxt = notes[i + 1][0] if i + 1 < len(notes) else None
            slot = (nxt - st) if nxt is not None else (d or 1.0)
            dur = d if d else slot * random.uniform(.85, .92)
            allnotes.append((base + st, dur, p, chr_, ln, i == 0, slot))
    for b, d, p, chr_, ln, first, slot in allnotes:
        S.n(ch, p, b, d, 92 + (6 if d >= 1 else 0), False, .004)
        if dbl is not None: S.n(dbl, p + dbl_oct, b, d, int(80 * dbl_vel), False, .004)
        if first and scoop:
            sec = 60 / S.bpm; ms = 0.075 / sec   # 75ms
            for k, v in enumerate((-3500, -2300, -1100, -300, 0)): S.bend(b - ms + ms * k / 4, ch, v)
        elif scoop: S.bend(b - 0.001, ch, 0)
        if d >= 1.0 and vib_ch:  # 긴 음의 늦은 떨림
            S.cc(b, ch, 1, 0); S.cc(b + d * .55, ch, 1, 0)
            for k in range(1, 5): S.cc(b + d * (.55 + .45 * k / 4), ch, 1, 22 * k)
            S.cc(b + d + 0.02, ch, 1, 0)
        S.lyr.append({'시작초': round(b * 60 / S.bpm, 4), '길이초': round(d * 60 / S.bpm, 4), '음높이': p, '음이름': pname(p), '글자': chr_, '줄': ln})

# ------------------------------------------------------------------ 오프닝
def build_op(lead_prog, name):
    S = Song(name, 120)
    S.inst(0, lead_prog, 108, 64, 55, 0); S.inst(1, 9, 80, 70, 50, 0)       # 주선율, 글로켄
    S.inst(2, 5, 90, 60, 40, 30); S.inst(3, 36, 108, 64, 8); S.inst(4, 27, 82, 90, 25)
    S.inst(5, 61, 92, 46, 45); S.inst(6, 62, 92, 82, 45); S.inst(7, 50, 70, 64, 80, 20)
    S.inst(10, 117, 100, 64, 40); S.inst(11, 119, 100, 64, 55); S.inst(9, 0, 110, 64, 25)
    # 마디: (시작박, 길이, 화음)
    bars = [[(0, 4, 'Fmaj7')], [(0, 2, 'Am7'), (2, 2, 'D7')]] if False else None
    prog = [[(0, 2, 'Fmaj7'), (2, 2, 'Gm7')], [(0, 2, 'Am7'), (2, 2, 'D7')],      # 1·2마디 (바장조) -> 사장조로 들어가는 ii-V
            [(0, 4, 'Cmaj7')], [(0, 4, 'D7')], [(0, 4, 'Bm7')], [(0, 4, 'Em7')],
            [(0, 2, 'Am7'), (2, 2, 'D7')], [(0, 4, 'Gmaj7')]]
    CH['Gmaj7'] = (7, 'maj')
    for bi, segs in enumerate(prog):
        b0 = bi * 4
        nxt = rootn(prog[bi + 1][0][2]) if bi + 1 < len(prog) else rootn('Gmaj7')
        # 베이스(첫 마디 첫 박은 비워 브라스 히트가 또렷하게)
        bass_bar(S, 3, segs, b0, nxt)
        for st, ln, name_ in segs:
            v = voic(name_)
            # 일렉트릭 피아노: 넓은 3·7·9 화음, 어긋나게
            hits = [(0, 1.3, 74), (2.5, .9, 62)] if ln >= 4 else [(0, 1.3, 72)]
            if bi >= 2: hits.append((1.75, .2, 56) if ln >= 4 else (1.75, .2, 50))
            for hb, hd, hv in hits: strum(S, 2, v, b0 + st + hb, hd, hv, True)
            # 패드
            S.n(7, v[0], b0 + st, ln - .1, 44, False)
            S.n(7, v[2], b0 + st, ln - .1, 40, False)
            # 커팅 기타(16분)
            gv = [x + 12 for x in v[:2]]
            cuts = [.5, 1.25, 1.75, 2.5, 3.25, 3.75] if ln >= 4 else [.5, 1.25]
            for cb in cuts:
                if bi < 2 and cb < 1: pass
                for x in gv: S.n(4, x, b0 + st + cb, .1, 66 + random.randint(-6, 6), True, .005)
    # --- 드럼 (스네어 2·4박, 닫힌 하이햇 16분 85-50-70-50, 마디 끝 열린 하이햇)
    HV = [85, 50, 70, 50]
    for bi in range(8):
        b0 = bi * 4
        fill = bi == 1
        for k in range(16):
            pos = k * .25
            if fill and pos >= 2: continue
            if bi in (6,) and False: pass
            if k == 14 and not (fill): S.n(9, 46, b0 + pos, .2, 78, True, .005)       # 마디 끝 열린 하이햇
            elif k == 15 and not fill: continue
            else: S.n(9, 42, b0 + pos, .1, HV[k % 4] + random.randint(-4, 4), True, .004)
        if not fill:
            S.n(9, 38, b0 + 1, .2, 108, False, .004); S.n(9, 38, b0 + 3, .2, 108, False, .004)
        else:
            S.n(9, 38, b0 + 1, .2, 100, False, .004)
        kicks = [0, 1.75, 2.5, 3.5] if bi % 2 == 0 else [0, .75, 2.0, 2.75]
        for kb in kicks:
            if fill and kb >= 2: continue
            S.n(9, 36, b0 + kb, .2, 100 if kb == 0 else 88, True, .004)
    # 필인: 마지막 2박(절대 6~8박) 멜로딕 탐 하행 + 역심벌
    for k, p in enumerate([81, 79, 76, 74, 72, 69, 67, 64]):   # 16분 8개 하행
        S.n(10, p - 12 if p > 78 else p, 6 + k * .25, .22, 96 - k * 2, False, .002)
    S.n(11, 60, 5.0, 3.0, 100, False)    # 역심벌(소리 안에 되감기 들어 있음)
    # 크래시: 0, 8(후렴 들어갈 때 약하게), 24(제목), 28(마지막)
    for b, v in ((0, 112), (8, 86), (24, 118), (28, 118)): S.n(9, 49, b, 1.6, v, False)
    # 브라스 히트(길이 40%): 정확한 박은 0, 24, 28 / 나머지는 16분 앞당겨 찌르기
    def hit(b, name_, ln=.45, vel=104, ex=None):
        v = voic(name_, 55, 74)
        for k, x in enumerate(v): S.n(5, x, b, ln * .4 * 2 if ln > .4 else ln * .4 + .1, vel - k * 3, False, late=k * 6)
        for k, x in enumerate(v): S.n(6, x, b, ln * .4 * 2 if ln > .4 else ln * .4 + .1, vel - 6 - k * 3, False, late=k * 6)
    hit(0, 'Fmaj7', 1.2, 118)
    hit(2.75, 'Fmaj7', .5, 96); hit(5.75, 'Am7', .5, 96); hit(7.75, 'D7', .5, 100)
    hit(15.75, 'Bm7', .5, 94); hit(23.5, 'Em7', .4, 90)
    hit(24, 'Am7', 1.5, 122); hit(26.75, 'D7', .5, 96); hit(28, 'Gmaj7', 2.2, 122)
    # 기타 화답(선율이 쉬는 자리) + 도입 기타 리프
    for b, p in ((4.5, 69), (5, 72), (5.5, 71), (5.75, 69)): S.n(4, p + 12, b, .22, 92, False)
    for b, ps in ((15.5, (74, 78)), (23.0, (76, 79))):
        for p in ps: S.n(4, p, b, .18, 90, False, late=6)
    # --- 주선율 (가사 3·4·5줄, 글자 수 = 음표 수)
    G = lambda s: s
    L3 = [(0, 64, '스'), (.5, 67, '물'), (1, 69, '일'), (1.5, 71, '곱'), (2, 69, '살', .85), (3, 67, '우'), (3.5, 69, '리'), (4, 71, '집', .45),
          (4.5, 69, '우'), (5, 66, '리'), (5.5, 67, '친'), (6, 69, '구'), (6.5, 71, '하'), (7, 69, '자', .72)]
    L3[5] = (3, 67, '우'); L3 = [(a, b, c, *r) for a, b, c, *r in L3]
    L3 = [(0, 64, '스'), (.5, 67, '물'), (1, 69, '일'), (1.5, 71, '곱'), (2, 69, '살', .85), (3, 67, '우'), (3.5, 69, '리'), (4, 71, '집', .45),
          (4.5, 69, '우'), (5, 66, '리'), (5.5, 67, '친'), (6, 69, '구'), (6.5, 71, '하'), (7, 69, '자', .72)]
    L4 = [(0, 66, '한'), (.5, 69, '천'), (1, 71, '만', .95), (2, 69, '원'), (2.5, 66, '이'), (3, 62, '면', .95), (4, 64, '될'), (4.5, 67, '줄'),
          (5, 69, '알'), (5.5, 71, '았'), (6, 71, '지', 1.5)]
    L5 = [(0, 69, '달'), (.5, 71, '려'), (1, 72, '가'), (1.5, 71, '자', 1.3), (3, 69, '신'), (3.5, 66, '혼'), (4, 71, '분', .75), (5, 69, '투', .75), (6, 67, '기', 1.7)]
    lines = [(8, L3, 3), (16, L4, 4), (24, L5, 5)]
    lead_line(S, lines, 0, dbl=1)
    return S

# ------------------------------------------------------------------ 엔딩
def build_ed():
    S = Song('ed_s01', 96)
    S.inst(0, 4, 104, 64, 50, 0); S.inst(1, 11, 70, 78, 50, 0); S.inst(3, 33, 106, 64, 8); S.inst(8, 48, 80, 64, 80, 26); S.inst(7, 89, 62, 64, 90, 35)
    S.inst(9, 0, 100, 64, 30)
    CH['Gm7'] = (7, 'min')
    prog = [[(0, 2, 'Gm7'), (2, 2, 'C7')], [(0, 4, 'Fmaj7')], [(0, 4, 'E7')], [(0, 4, 'Am7')], [(0, 2, 'Gm7'), (2, 2, 'C7')], [(0, 4, 'Fmaj7')], [(0, 4, 'Fmaj7')]]
    for bi, segs in enumerate(prog):
        b0 = bi * 4; nxt = rootn(prog[bi + 1][0][2]) if bi + 1 < len(prog) else rootn('Fmaj7')
        bass_bar(S, 3, segs, b0, nxt, 'finger')
        for st, ln, nm in segs:
            v = voic(nm, 55, 74)
            for k, x in enumerate(v): S.n(8, x, b0 + st, ln - .05, 52 - k * 2, False, late=k * 10)
            S.n(7, v[0] - 12, b0 + st, ln - .05, 40, False); S.n(7, v[1], b0 + st, ln - .05, 34, False)
    HV = [58, 38]
    for bi in range(7):
        b0 = bi * 4
        for k in range(8): S.n(9, 42, b0 + k * .5, .1, HV[k % 2] + random.randint(-4, 4), True, .004)
        S.n(9, 37, b0 + 1, .15, 84, False, .004); S.n(9, 37, b0 + 3, .15, 84, False, .004)    # 림
        S.n(9, 36, b0, .2, 88, False); S.n(9, 36, b0 + 2.5, .2, 72, True)
    L1 = [(0, 69, '새'), (.5, 72, '벽'), (1, 71, '세'), (1.5, 69, '시'), (2, 67, '불'), (2.5, 69, '켜'), (2.75, 67, '진'), (3, 65, '창'), (3.25, 69, '하'), (3.5, 72, '나', .42)]
    L2 = [(0, 71, '닳'), (.5, 68, '아'), (1, 64, '가'), (1.5, 68, '는'), (2, 71, '형'), (2.25, 72, '광'), (2.5, 71, '펜'), (2.75, 68, '옆'), (3, 64, '에'), (3.25, 66, '서'), (3.5, 68, '도', 1.25)]
    L3 = [(0, 67, '괜'), (.5, 69, '찮'), (1, 72, '아', .85), (2, 71, '우'), (2.5, 69, '리'), (3, 67, '둘'), (3.25, 69, '이'), (3.5, 67, '니'), (3.75, 64, '까', 1.0)]
    L4 = [(0, 70, '내'), (.5, 69, '일'), (.75, 67, '은'), (1, 64, '줄'), (1.5, 67, '자'), (2, 70, '들'), (2.25, 69, '고'), (2.5, 72, '걸'), (3, 69, '어'), (3.25, 67, '가'), (3.75, 69, '보'), (4.25, 72, '자', 1.9)]
    # 마디 시작: 2마디=4박, 3마디=8박, 4마디(1박 늦게)=13박, 5마디(1.5박 늦게)=17.5박
    lead_line(S, [(4, L1, 1), (8, L2, 2), (13, L3, 3), (17.5, L4, 4)], 0, dbl=1, dbl_oct=0, dbl_vel=.55)
    return S

# ------------------------------------------------------------------ 합성·합치기
def render(mids):
    r = subprocess.run(['node', '/tmp/mus/r.mjs', SF] + mids, cwd='/tmp/mus', capture_output=True, text=True)
    if r.returncode: print(r.stderr); sys.exit(1)

def load(p):
    sr, x = wavfile.read(p); x = x.astype(np.float64)
    if x.dtype.kind == 'i' or np.abs(x).max() > 4: x /= 32768
    return x
def hp(x, f): return sosfilt(butter(4, f, 'hp', fs=SR, output='sos'), x, axis=0)
def lp(x, f): return sosfilt(butter(4, f, 'lp', fs=SR, output='sos'), x, axis=0)

def stems(S, tag, lead_fix=None):
    d = f'{OUT}/stems'; os.makedirs(d, exist_ok=True)
    drum = lambda c, n: c == 9 and n != 38
    snare = lambda c, n: c == 9 and n == 38
    rest = lambda c, n: c != 9
    P = {'rest_dry': (rest, dict(rev_on=False)), 'rest_wet': (rest, dict()), 'drum': (drum, dict(rev_on=False)),
         'snare_dry': (snare, dict(rev_on=False)), 'snare_wet': (snare, dict(rev_override=127))}
    paths = []
    for k, (pick, kw) in P.items():
        p = f'{d}/{tag}_{k}.mid'; S.save(p, pick, **kw); paths.append(p)
    render(paths)
    return {k: load(f'{d}/{tag}_{k}.wav') for k in P}

def mixdown(S, st, snare_gate=.30, rest_g=1.0, drum_g=.9, snare_g=.95, wet_g=1.0):
    n = max(len(v) for v in st.values())
    st = {k: (np.vstack([v, np.zeros((n - len(v), 2))]) if len(v) < n else v) for k, v in st.items()}
    sec = 60 / S.bpm
    # 반주·선율 : 건조 + 되돌림(300Hz 아래 자름)
    ret = hp(st['rest_wet'] - st['rest_dry'], 300)
    rest = st['rest_dry'] + ret * wet_g
    # 스네어: 건조 + 되돌림, 되돌림은 게이트(유지 0.3초 후 20ms 안에 닫음) 후 300Hz 아래 자름
    hits = sorted(b * sec for b, c, nn, v, d in S.notes if c == 9 and nn == 38)
    gate = np.zeros(n)
    for i, t in enumerate(hits):
        a = int(t * SR); e = int((t + snare_gate) * SR); f = int(.02 * SR)
        if i + 1 < len(hits): e = min(e, int(hits[i + 1] * SR))
        gate[a:e] = 1.0; gate[e:e + f] = np.maximum(gate[e:e + f], np.linspace(1, 0, f)[:max(0, min(f, n - e))])
    sret = hp((st['snare_wet'] - st['snare_dry']) * gate[:, None], 300)
    snare = st['snare_dry'] + sret * 1.4
    mix = rest * rest_g + st['drum'] * drum_g + snare * snare_g
    return mix, len(hits)

def ff(args): return subprocess.run(['ffmpeg', '-hide_banner', '-y'] + args, capture_output=True, text=True)

def master(mixwav, outwav, total, fade_st, fade_d):
    pre = f'highpass=f=30,lowpass=f=14000,acompressor=threshold=-22dB:ratio=2:attack=20:release=180:makeup=1,asoftclip=type=tanh:threshold=0.9,extrastereo=m=0.6,apad,atrim=0:{total},afade=t=out:st={fade_st}:d={fade_d}'
    r = ff(['-i', mixwav, '-af', pre + ',loudnorm=I=-14:TP=-1:LRA=7:print_format=json', '-f', 'null', '-'])
    j = json.loads(r.stderr[r.stderr.rfind('{'):])
    ln = f"loudnorm=I=-14:TP=-1.2:LRA=7:measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true"
    ff(['-i', mixwav, '-af', pre + ',' + ln, '-ar', '44100', '-ac', '2', '-c:a', 'pcm_s16le', outwav])

def write_lyr(S, path):
    json.dump({'곡': S.name, '템포': S.bpm, '음표': S.lyr}, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

def melody_midi(S, path):
    S.save(path, lambda c, n: c == 0, rev_on=False)

if __name__ == '__main__':
    only = sys.argv[1:] or ['op_sax', 'op_lead', 'ed']
    os.makedirs(OUT, exist_ok=True)
    for tag in only:
        if tag.startswith('op'):
            S = build_op(65 if tag == 'op_sax' else 81, tag)
            name = 'op_s01' if tag == 'op_sax' else 'op_s01_리드'
            S.save(f'{OUT}/{name}.mid', lambda c, n: True, rev_on=True)
            st = stems(S, tag); mix, ns = mixdown(S, st)
            wavfile.write(f'{OUT}/stems/{tag}_mix.wav', SR, mix.astype(np.float32))
            master(f'{OUT}/stems/{tag}_mix.wav', f'{OUT}/{name}.wav', 16.0, 15.85, .15)
            if tag == 'op_sax': melody_midi(S, f'{OUT}/op_s01_주선율.mid'); write_lyr(S, f'{OUT}/op_s01_가사표.json')
            print(tag, '스네어', ns)
        else:
            S = build_ed()
            S.save(f'{OUT}/ed_s01.mid', lambda c, n: True, rev_on=True)
            st = stems(S, 'ed'); mix, ns = mixdown(S, st)
            wavfile.write(f'{OUT}/stems/ed_mix.wav', SR, mix.astype(np.float32))
            master(f'{OUT}/stems/ed_mix.wav', f'{OUT}/ed_s01.wav', 17.0, 15.0, 2.0)
            melody_midi(S, f'{OUT}/ed_s01_주선율.mid'); write_lyr(S, f'{OUT}/ed_s01_가사표.json')
            print('ed')
