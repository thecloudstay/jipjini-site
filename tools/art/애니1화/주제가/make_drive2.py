#!/usr/bin/env python3
"""드라이브 2판: 색소폰을 뒤로 빼고 악기 보강. make_drive.py 의 곡을 바탕으로 한다."""
import copy, json, numpy as np
from scipy.io import wavfile
import make_drive as D
import make_theme as M
from make_theme import *

def split(S):
    """S 의 주선율(채널 0)을 노래 합성용 한 줄 곡 Mel 로 빼 둔다."""
    Mel = Song(S.name, S.bpm); Mel.prog = dict(S.prog)
    Mel.notes = [x for x in S.notes if x[1] == 0]; Mel.ccs = list(S.ccs); Mel.bends = list(S.bends); Mel.lyr = S.lyr
    S.notes = [x for x in S.notes if x[1] != 0]; S.ccs = []; S.bends = []
    return Mel

def sax_support(S, Mel, lines_end, vel=84, grace=True):
    """색소폰은 긴 음(1박 이상)과 악구 끝에서만 받쳐 준다."""
    ns = sorted(Mel.notes)
    for i, (b, ch, p, v, d) in enumerate(ns):
        last = i + 1 == len(ns) or ns[i + 1][0] - (b + d) > .45
        if d >= .9 or last:
            S.notes.append((b, 0, p, vel, d))
            if last and grace: S.notes.append((b - .25, 0, p + 2, vel - 14, .2))
    S.ccs += [x for x in Mel.ccs]; S.bends += [x for x in Mel.bends]

def double(S, Mel, assign):
    """assign: (시작박, 끝박, [채널...], 세기)"""
    for b, ch, p, v, d in Mel.notes:
        for lo, hi, chs, vel in assign:
            if lo <= b < hi:
                for c, off in chs: S.n(c, p + off, b, d, vel, False, .004)

def drum_perc(S, bars, tamb=True, conga=True, cow=False):
    for bi in bars:
        b0 = bi * 4
        if tamb:
            for k in range(8): S.n(9, 54, b0 + k * .5 + .25 * (k % 2) * 0, .1, 42 + (10 if k % 2 else 0), True, .003)
        if conga:
            for pos, nn, v in ((1.5, 63, 60), (2.75, 64, 66), (3.5, 62, 56)) if bi % 2 else ((.75, 62, 58), (2.5, 63, 62), (3.25, 64, 60)): S.n(9, nn, b0 + pos, .15, v, True, .004)
        if cow and bi % 2 == 0:
            for pos in (1.25, 3.0): S.n(9, 56, b0 + pos, .12, 54, True, .003)

def toms(S, b, ns=(50, 48, 47, 45)):
    for k, n in enumerate(ns): S.n(9, n, b + k * .25, .2, 92 - k * 3, False, .003)

def sparkle(S, b, ps=(88, 91, 93), vel=70):
    for k, p in enumerate(ps): S.n(12, p, b + k * .125, .3, vel - k * 4, False)

def op2():
    S = D.build_op(); Mel = split(S)
    S.prog[0] = (65, 70, 78, 58, 0)                      # 색소폰 -6dB, 오른쪽 뒤
    sax_support(S, Mel, None, 80)
    S.inst(14, 5, 90, 36, 40, 25); S.inst(15, 11, 86, 88, 60, 0); S.inst(8, 48, 62, 100, 70, 20)
    S.inst(1, 89, 62, 64, 85, 35); S.inst(10, 28, 78, 64, 25); S.inst(11, 38, 78, 64, 8)
    S.prog[7] = (50, 64, 64, 90, 35); S.prog[6] = (62, 88, 96, 80, 30); S.prog[2] = (5, 82, 44, 45, 55)
    S.prog[4] = (27, 74, 14, 25, 0); S.prog[13] = (27, 74, 114, 25, 0)
    S.pc = [(23.9, 10, 55)]
    # 선율 나눠 맡기기: 3줄 = 전자 피아노(벨)+비브라폰, 4줄 = 비브라폰+색소폰 끝, 5줄 = 벨+비브라폰
    double(S, Mel, [(8, 16, [(14, 0), (15, 0)], 82), (16, 24, [(15, 0), (14, -12)], 84), (24, 33, [(14, 0), (15, 12)], 86)])
    # 패드 90 : 5~8마디
    for bi, segs in enumerate([[(0,4,'Fmaj7')],[(0,4,'E7')],[(0,4,'Am7')],[(0,2,'Gm7'),(2,2,'C7')],[(0,4,'Fmaj7')],[(0,4,'E7')],[(0,2,'Dm7'),(2,2,'G13')],[(0,4,'Cmaj9')]]):
        if bi >= 4:
            for st, ln, nm in segs:
                v = voic(nm, 60, 78); S.n(1, v[0], bi * 4 + st, ln - .05, 44, False); S.n(1, v[2], bi * 4 + st, ln - .05, 40, False)
        for st, ln, nm in segs:       # 신스 베이스 39 옥타브 겹침: 후렴만
            if bi >= 2:
                r = rootn(nm)
                for bb, iv, d, vv in D.BP[bi % 4][:4]:
                    if iv not in ('a', 'n'): S.n(11, r + iv, bi * 4 + st + bb, d, 60, True, .008)
                    if ln < 4: break
        # 뮤트 기타 단음 리프(후렴 3~6마디)
        if 2 <= bi <= 5:
            v = voic(segs[0][2], 60, 80)
            for pos, k in ((.75, 1), (1.25, 2), (1.75, 1), (2.75, 0), (3.25, 1)): S.n(10, v[k], bi * 4 + pos, .15, 66, True, .004)
    # 스트링 앙상블 높은 대선율(후렴)
    for b, p, d in ((8, 76, 4), (12, 74, 2), (14, 76, 2), (16, 81, 4), (20, 80, 4), (24, 77, 2), (26, 83, 2), (28, 84, 4)): S.n(8, p, b, d - .1, 58, False, late=10)
    # 신스 브라스 63 화답(쉬는 자리)
    for b, nm in ((11.75, 'Gm7'), (19.75, 'E7'), (27.5, 'Dm7')):
        for k, x in enumerate(voic(nm, 62, 76)): S.n(6, x, b, .3, 88 - k * 3, False, late=k * 6)
    # 반짝이(악구 끝)
    for b in (15.5, 23.0, 31.0): sparkle(S, b)
    drum_perc(S, range(2, 8), cow=True); toms(S, 7.0); toms(S, 23.0, (50, 48, 47, 45))
    # 제목 로고 강세: 24박 = 12.857초(7마디 첫 박) — 브라스+신스 브라스+오케스트라 히트+크래시
    for k, x in enumerate(voic('Am7', 55, 74)):
        S.n(5, x, 24, .6, 124 - k * 3, False); S.n(6, x, 24, .6, 116 - k * 3, False)
    for x in (45, 57, 64, 69): S.n(10, x, 24, .9, 118, False)
    S.n(9, 49, 24, 1.8, 124, False); S.n(9, 36, 24, .2, 112, False)
    return S, Mel

def ed2():
    S = D.build_ed(); Mel = split(S)
    S.prog[0] = (65, 52, 78, 58, 0)
    sax_support(S, Mel, None, 70, grace=False)
    S.inst(14, 4, 84, 40, 40, 25); S.inst(15, 11, 82, 88, 60, 0); S.inst(8, 48, 58, 104, 70, 20)
    S.inst(10, 28, 70, 64, 25); S.inst(6, 62, 78, 96, 80, 30); S.inst(12, 9, 74, 64, 90)
    S.prog[2] = (4, 80, 44, 45, 40)
    double(S, Mel, [(4, 12, [(14, 0), (15, 0)], 74), (12, 33, [(15, 0), (14, -12)], 76)])
    for b, p, d in ((12, 76, 4), (16, 74, 2), (18, 72, 2), (20, 77, 4)): S.n(8, p, b, d - .1, 52, False, late=10)
    for bi in (3, 4):
        v = voic('Am7' if bi == 3 else 'Gm7', 60, 80)
        for pos, k in ((.75, 1), (1.75, 2), (2.5, 1), (3.25, 0)): S.n(10, v[k], bi * 4 + pos, .18, 58, True, .004)
    for k, x in enumerate(voic('Am7', 62, 76)): S.n(6, x, 11.75, .5, 70 - k * 3, False, late=k * 8)
    for b in (3.5, 11.5, 19.0): sparkle(S, b, vel=56)
    drum_perc(S, range(1, 6), tamb=False, cow=False)
    for bi in (3, 4, 5):
        for k in range(4): S.n(9, 54, bi * 4 + k + .5, .1, 36, True, .003)
    return S, Mel

def master3(mixwav, outwav, total, fade_st, fade_d):
    pre = (f'highpass=f=30,equalizer=f=70:t=q:w=1:g=-2,equalizer=f=300:t=q:w=1.2:g=-2.5,equalizer=f=9000:t=q:w=1:g=2.5,lowpass=f=14000,'
           f'acompressor=threshold=-22dB:ratio=2:attack=20:release=180,asoftclip=type=tanh:threshold=0.85,extrastereo=m=0.7,'
           f'apad,atrim=0:{total},afade=t=out:st={fade_st}:d={fade_d}')
    r = ff(['-i', mixwav, '-af', pre + ',loudnorm=I=-14:TP=-1:LRA=7:print_format=json', '-f', 'null', '-'])
    j = json.loads(r.stderr[r.stderr.rfind('{'):])
    ln = f"loudnorm=I=-14:TP=-1.2:LRA=7:measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true"
    ff(['-i', mixwav, '-af', pre + ',' + ln, '-ar', '44100', '-ac', '2', '-c:a', 'pcm_s16le', outwav])

if __name__ == '__main__':
    for tag, (S, Mel), total, fs, fd in (('op', op2(), 8 * 4 * 60 / 112, 8 * 4 * 60 / 112 - .15, .15), ('ed', ed2(), 6 * 4 * 60 / 92 + 2, 6 * 4 * 60 / 92, 2)):
        base = f'{tag}_s01_드라이브2'
        S.save(f'{OUT}/{base}.mid', lambda c, n: True)
        st = stems(S, 'd2_' + tag); mix, _ = mixdown(S, st, wet_g=1.5)
        wavfile.write(f'{OUT}/stems/d2_{tag}_mix.wav', SR, mix.astype(np.float32))
        master3(f'{OUT}/stems/d2_{tag}_mix.wav', f'{OUT}/{base}.wav', round(total, 3), round(fs, 3), fd)
        melody_midi(Mel, f'{OUT}/{base}_주선율.mid'); write_lyr(Mel, f'{OUT}/{base}_가사표.json')
        print(tag, 'ok')
