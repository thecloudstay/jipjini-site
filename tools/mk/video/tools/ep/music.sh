#!/usr/bin/env bash
# 말소리 대역(1~4kHz)을 6dB 덜어 대사 자리를 비운다(2026-11-29 대표 「배경음 때문에 대화가 안 들린다」)
# 그 화가 쓰는 배경음 두 곡만 만든다(소리 파일은 저장소에 없다). 쓰기(저장소 뿌리에서): bash tools/mk/video/tools/ep/music.sh s03
set -euo pipefail
EP=$1; V=$PWD/tools/mk/video
MOODS=$(grep -o "bgm: *\[[^]]*\]" "$V/src/toon/$EP.tsx" | grep -o "'[a-z]*'" | tr -d "'" | sort -u | tr '\n' ' ')
[ -n "$MOODS" ] || MOODS="tense up"
echo "배경음: $MOODS"
mkdir -p /tmp/mus && cd /tmp/mus
[ -d node_modules/spessasynth_core ] || npm i --silent spessasynth_core generaluser
cp "$V/tools/music/render.mjs" . && rm -rf o && mkdir o
python3 "$V/tools/music/compose.py" o
for m in $MOODS; do
  [ -f "o/mood_$m.mid" ] || { echo "곡 없음: $m (compose.py 에 더할 것)"; exit 1; }
  node render.mjs node_modules/generaluser/GeneralUser.sf2 "o/mood_$m.mid"
  ffmpeg -loglevel error -y -i "o/mood_$m.wav" -t 56 -af "highpass=f=35,equalizer=f=90:t=q:w=1:g=-2,equalizer=f=2200:t=o:w=2:g=-6,lowpass=f=7500,acompressor=threshold=-18dB:ratio=2.5:attack=15:release=160,loudnorm=I=-16:TP=-1.5,afade=t=out:st=54:d=2" -ar 44100 "$V/public/sfx/mood_$m.wav"
done
