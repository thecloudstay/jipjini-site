#!/usr/bin/env python3
"""음성 손질: mk/tts_out/<화>_NN.wav → public/sfx/<화>_NN.wav (앞뒤 무음 제거 · 1.12배 · -16 LUFS), 길이를 src/toon/<화>_narr.json 의 dur 에 적는다.
쓰기(저장소 뿌리에서): python3 tools/mk/video/tools/ep/voices.py s03"""
import sys, os, json, subprocess as sp
ep = sys.argv[1]; V = 'tools/mk/video'; NJ = f'{V}/src/toon/{ep}_narr.json'
narr = json.load(open(NJ, encoding='utf-8')); miss = []
TEMPO = os.environ.get('NARR_TEMPO', '1.12')   # 1.25배는 말 알아듣기 검사에서 떨어짐
for k in sorted(narr, key=int):
    name = f'{ep}_{int(k):02d}'
    src = next((f'mk/tts_out/{name}.{x}' for x in ('wav', 'mp3') if os.path.exists(f'mk/tts_out/{name}.{x}')), None)
    if not src: miss.append(name); continue
    out = f'{V}/public/sfx/{name}.wav'
    af = ('silenceremove=start_periods=1:start_threshold=-42dB,areverse,silenceremove=start_periods=1:start_threshold=-42dB,areverse,'
          f'atempo={TEMPO},deesser=i=0.6,lowpass=f=6500,loudnorm=I=-16:TP=-1.5:LRA=11')
    sp.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', src, '-af', af, '-ar', '48000', '-ac', '1', out], check=True)
    d = float(sp.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', out], capture_output=True, text=True).stdout)
    narr[k]['dur'] = round(d * 30) + 3
    print(name, f'{d:.2f}초')
if miss:
    for m in miss:
        t = f'mk/tts_out/{m}.txt'
        print('음성 없음:', m, open(t, encoding='utf-8').read()[:200] if os.path.exists(t) else '')
    sys.exit(1)
json.dump(narr, open(NJ, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('합계', round(sum(v['dur'] for v in narr.values()) / 30, 1), '초(쉼 제외)')
