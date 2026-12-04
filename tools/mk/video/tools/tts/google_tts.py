#!/usr/bin/env python3
"""구글 음성 합성으로 대본을 소리 파일로 만든다(깃허브 자동 작업에서만 돈다. 키는 비밀값 GOOGLE_TTS_KEY).
작업 파일: tools/mk/video/tools/tts/jobs/*.json = {"out": "이름", "engine": "gemini"|"chirp", "model": "...", "voice": "Kore",
          "prompt": "말투 지시(제미나이만)", "text": "대본", "rate": 1.0}
  gemini38 = {"out", "engine": "gemini38", "model": "gemini-3.8-flash-tts", "voice", "style": "짧은 영어 연기", "text": "대본 + <scream> 같은 영어 꼬리표"}
결과: mk/tts_out/<이름>.mp3, 실패 사유는 mk/tts_out/<이름>.txt (키는 어디에도 적지 않는다)."""
import os, sys, json, glob, base64, urllib.request, urllib.error
KEY = os.environ.get('GOOGLE_TTS_KEY', '')
GKEY = os.environ.get('GEMINI_API_KEY', '')   # 제미나이 음성(감정 지시)용. 구글 AI 스튜디오에서 만든 키
OUT = 'mk/tts_out'; os.makedirs(OUT, exist_ok=True)
if not KEY and not GKEY: sys.exit('GOOGLE_TTS_KEY / GEMINI_API_KEY 비밀값이 없습니다')
FAIL = []   # gemini38 실패 — 하나라도 있으면 실행을 실패로 끝낸다(결과 올리기는 always 로 남은 것을 올림)
for jf in sorted(glob.glob('tools/mk/video/tools/tts/jobs/*.json')):
    j = json.load(open(jf, encoding='utf-8')); name = j['out']
    if os.environ.get('TTS_ONLY') and not name.startswith(os.environ['TTS_ONLY']): continue   # 묶음 제작: 그 화 것만
    if os.path.exists(f'{OUT}/{name}.mp3') or os.path.exists(f'{OUT}/{name}.wav'): continue
    if j.get('engine') == 'gemini38':   # 제미나이 3.8 음성 — 문서(ai.google.dev/gemini-api/docs/speech-generation)대로
        # text = 받아쓴 대본 그대로(연기 지시 금지) + 순간 소리는 글 속 영어 꺾쇠 꼬리표(<scream> <whispers> <sob> <short pause> …)
        # style = 줄 전체 연기를 짧은 영어로(speech_metadata.style). 모델 = 작업 파일 model(gemini-3.8-flash-tts / -lite-tts)
        import time, re as _re
        if not GKEY: open(f'{OUT}/{name}.txt', 'w', encoding='utf-8').write('GEMINI_API_KEY 비밀값 없음\n'); print('실패', name, '키 없음'); FAIL.append(name); continue
        if not j.get('model'): open(f'{OUT}/{name}.txt', 'w', encoding='utf-8').write('작업 파일에 model 없음\n'); print('실패', name, 'model 없음'); FAIL.append(name); continue
        txt = {'type': 'text', 'text': j['text']}
        if j.get('style'): txt['annotations'] = [{'type': 'speech_metadata', 'style': j['style']}]
        body = {'model': j['model'], 'input': [{'type': 'user_input', 'content': [txt]}],
                'response_format': {'type': 'audio'}, 'generation_config': {'speech_config': [{'voice': j['voice']}]}}
        req = urllib.request.Request('https://generativelanguage.googleapis.com/v1beta/interactions', data=json.dumps(body).encode(),
                                     headers={'Content-Type': 'application/json', 'x-goog-api-key': GKEY})
        t0 = time.time()
        try:
            for _try in range(3):
                try: r = json.load(urllib.request.urlopen(req, timeout=180)); break
                except urllib.error.HTTPError as e:
                    msg = e.read().decode('utf-8', 'replace')
                    m = _re.search(r'retry in ([\d.]+)s', msg)   # 「11h19m40s」 같은 하루 한도는 안 맞음 → 기다리지 않고 실패
                    if e.code != 429 or not m or 'per day' in msg or _try == 2: raise urllib.error.HTTPError(e.url, e.code, msg, e.headers, None)
                    time.sleep(float(m.group(1)) + 1)
            aud = [c['data'] for st in r.get('steps', []) if st.get('type') == 'model_output' for c in st.get('content', []) if c.get('type') == 'audio']
            if not aud: raise ValueError('답에 소리 없음: ' + json.dumps(r, ensure_ascii=False)[:300])
            wav = base64.b64decode(aud[-1])
            if len(wav) < 4800 or wav[:4] != b'RIFF': raise ValueError(f'소리가 너무 짧거나 WAV 아님 ({len(wav)}바이트)')
            open(f'{OUT}/{name}.wav', 'wb').write(wav)
            print('만듦', name, j['model'], f'{time.time() - t0:.1f}초', f'{(len(wav) - 44) / 48000:.2f}초 소리')
            if os.path.exists(f'{OUT}/{name}.txt'): os.remove(f'{OUT}/{name}.txt')
        except urllib.error.HTTPError as e:
            open(f'{OUT}/{name}.txt', 'w', encoding='utf-8').write(f'{e.code}\n{str(e.msg)[:600]}\n'); print('실패', name, e.code, str(e.msg)[:300]); FAIL.append(name)
        except Exception as e:
            open(f'{OUT}/{name}.txt', 'w', encoding='utf-8').write(f'{type(e).__name__} {e}'[:600] + '\n'); print('실패', name, type(e).__name__, str(e)[:300]); FAIL.append(name)
        time.sleep(6.5)   # 분당 10회 한도
        continue
    if j.get('engine') == 'gemini_api':   # 제미나이 API(Interactions) — 감정·말투는 style 에 짧게
        if not GKEY: open(f'{OUT}/{name}.txt', 'w', encoding='utf-8').write('GEMINI_API_KEY 비밀값 없음\n'); print('실패', name, '키 없음'); continue
        txt = {'type': 'text', 'text': j['text']}
        if j.get('prompt'): txt['annotations'] = [{'type': 'speech_metadata', 'style': j['prompt']}]
        body = {'model': j.get('model', 'gemini-3.8-flash-tts'), 'input': [{'type': 'user_input', 'content': [txt]}],
                'response_format': {'type': 'audio'}, 'generation_config': {'speech_config': [{'voice': j.get('voice', 'Kore')}]}}
        req = urllib.request.Request('https://generativelanguage.googleapis.com/v1beta/interactions', data=json.dumps(body).encode(),
                                     headers={'Content-Type': 'application/json', 'x-goog-api-key': GKEY})
        try:
            # 분당 10회 한도: 호출 사이 6.5초 쉬고, 429 는 응답의 대기 초만큼 기다렸다 최대 3번 다시 한다
            import time, re as _re
            for _try in range(4):
                try: r = json.load(urllib.request.urlopen(req, timeout=180)); break
                except urllib.error.HTTPError as e:
                    if e.code != 429 or _try == 3: raise
                    m = _re.search(r'retry in ([\d.]+)s', e.read().decode('utf-8', 'replace')); time.sleep((float(m.group(1)) if m else 30) + 1)
            time.sleep(6.5)
            aud = [c['data'] for st in r.get('steps', []) if st.get('type') == 'model_output' for c in st.get('content', []) if c.get('type') == 'audio']
            open(f'{OUT}/{name}.wav', 'wb').write(base64.b64decode(aud[-1])); print('만듦', name)
            if os.path.exists(f'{OUT}/{name}.txt'): os.remove(f'{OUT}/{name}.txt')
        except urllib.error.HTTPError as e:
            open(f'{OUT}/{name}.txt', 'w', encoding='utf-8').write(f'{e.code}\n' + e.read().decode('utf-8', 'replace')[:600] + '\n'); print('실패', name, e.code)
        except Exception as e:
            open(f'{OUT}/{name}.txt', 'w', encoding='utf-8').write(type(e).__name__ + '\n'); print('실패', name, type(e).__name__)
        continue
    if j.get('engine') == 'gemini':
        body = {'input': {'text': j['text'], **({'prompt': j['prompt']} if j.get('prompt') else {})},
                'voice': {'languageCode': 'ko-KR', 'name': j.get('voice', 'Kore'), 'modelName': j.get('model', 'gemini-2.5-flash-tts')},
                'audioConfig': {'audioEncoding': 'MP3'}}
    else:
        body = {'input': {'text': j['text']}, 'voice': {'languageCode': 'ko-KR', 'name': 'ko-KR-Chirp3-HD-' + j.get('voice', 'Kore')},
                'audioConfig': {'audioEncoding': 'MP3', 'speakingRate': j.get('rate', 1.0)}}
    req = urllib.request.Request('https://texttospeech.googleapis.com/v1/text:synthesize', data=json.dumps(body).encode(),
                                 headers={'Content-Type': 'application/json', 'X-Goog-Api-Key': KEY})
    try:
        r = json.load(urllib.request.urlopen(req, timeout=120))
        open(f'{OUT}/{name}.mp3', 'wb').write(base64.b64decode(r['audioContent'])); print('만듦', name)
        if os.path.exists(f'{OUT}/{name}.txt'): os.remove(f'{OUT}/{name}.txt')
    except urllib.error.HTTPError as e:
        msg = e.read().decode('utf-8', 'replace')[:600]; open(f'{OUT}/{name}.txt', 'w', encoding='utf-8').write(f'{e.code}\n{msg}\n'); print('실패', name, e.code)
    except Exception as e:
        open(f'{OUT}/{name}.txt', 'w', encoding='utf-8').write(type(e).__name__ + '\n'); print('실패', name, type(e).__name__)
if FAIL: sys.exit(f'gemini38 실패 {len(FAIL)}건: ' + ', '.join(FAIL))
