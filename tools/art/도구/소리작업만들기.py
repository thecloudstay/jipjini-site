# -*- coding: utf-8 -*-
r"""1화 소리 작업 파일(2026-12-03 곁자원채우기) — 새로 합성하지 않고 시사조립.py 의 소리 함수를 그대로 불러
한 화 길이의 갈래 소리(대사·배경음·효과음·섞은 것)를 미리 만든다. 처리 장치만(ffmpeg 해독).

  python 소리작업만들기.py          ← 이미 있는 파일은 건너뜀(다시 만들지 않음)
낸 것: D:\art_train\소리\s01L_작업\s01L_대사.wav · s01L_배경음.wav(덕킹 없음) · s01L_효과음.wav · s01L_섞음.wav(시사조립과 같은 섞기) · 목록.json
재료(이미 있는 것): 대사 = 제미나이 음성(저장소 mk\tts_out) · 배경음 = 리리아(mk\music_out) · 효과음 = 소리\효과음90(17종).
"""
import json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import 시사조립 as S

ART = r"D:\art_train"; OUT = os.path.join(ART, "소리", "s01L_작업"); SR = 44100


def save(p, a):
    import wave
    a = np.clip(a, -1, 1); b = (a * 32767).astype("<i2").tobytes()
    with wave.open(p, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(b)


def main():
    os.makedirs(OUT, exist_ok=True)
    t = json.load(open(os.path.join(ART, "시사", "s01L_시사_컷표.json"), encoding="utf-8"))
    T = float(t["총초"]); n = int(round(T * SR)); rec = {"총초": T, "파일": {}}
    def want(nm): return not os.path.exists(os.path.join(OUT, nm))
    if want("s01L_대사.wav"):
        os.environ["JJ_NO_MUSIC"] = "1"; os.environ.pop("JJ_NO_VOICE", None)
        a = S.add_voice_music(np.zeros(n, np.float32), t, 0.0, T, SR); save(os.path.join(OUT, "s01L_대사.wav"), a)
        rec["파일"]["s01L_대사.wav"] = dict(S.AUDIO_NOTE)
    if want("s01L_배경음.wav"):
        os.environ["JJ_NO_VOICE"] = "1"; os.environ.pop("JJ_NO_MUSIC", None)
        a = S.add_voice_music(np.zeros(n, np.float32), t, 0.0, T, SR); save(os.path.join(OUT, "s01L_배경음.wav"), a)
        rec["파일"]["s01L_배경음.wav"] = dict(S.AUDIO_NOTE)
    if want("s01L_효과음.wav"):
        os.environ["JJ_NO_VOICE"] = "1"; os.environ["JJ_NO_MUSIC"] = "1"
        a, _, used, miss = S.build_audio(t, 0.0, T, SR); save(os.path.join(OUT, "s01L_효과음.wav"), a)
        rec["파일"]["s01L_효과음.wav"] = {"쓴것": len(used), "없음": miss}
    if want("s01L_섞음.wav"):
        os.environ.pop("JJ_NO_VOICE", None); os.environ.pop("JJ_NO_MUSIC", None)
        a, _, used, miss = S.build_audio(t, 0.0, T, SR); save(os.path.join(OUT, "s01L_섞음.wav"), a)
        rec["파일"]["s01L_섞음.wav"] = dict(S.AUDIO_NOTE, 효과음=len(used), 효과음없음=miss)
    rec["때"] = time.strftime("%Y-%m-%d %H:%M:%S")
    old = {}
    lp = os.path.join(OUT, "목록.json")
    if os.path.exists(lp):
        try: old = json.load(open(lp, encoding="utf-8")).get("파일", {})
        except Exception: pass
    rec["파일"] = dict(old, **rec["파일"])
    json.dump(rec, open(lp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(rec, ensure_ascii=False)[:600])


if __name__ == "__main__":
    main()
