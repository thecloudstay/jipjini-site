#!/usr/bin/env python3
"""구글 음성 합성으로 대본을 소리 파일로 만든다(깃허브 자동 작업에서만 돈다. 키는 비밀값 GOOGLE_TTS_KEY).
작업 파일: tools/mk/video/tools/tts/jobs/*.json = {"out": "이름", "engine": "gemini"|"chirp", "model": "...", "voice": "Kore",
          "prompt": "말투 지시(제미나이만)", "text": "대본", "rate": 1.0}
결과: mk/tts_out/<이름>.mp3, 실패 사유는 mk/tts_out/<이름>.txt (키는 어디에도 적지 않는다)."""
import os, sys, json, glob, base64, urllib.request, urllib.error
KEY = os.environ.get('GOOGLE_TTS_KEY', '')
GKEY = os.environ.get('GEMINI_API_KEY', '')   # 제미나이 음성(감정 지시)용. 구글 AI 스튜디오에서 만든 키
OUT = 'mk/tts_out'; os.makedirs(OUT, exist_ok=True)
if not KEY and not GKEY: sys.exit('GOOGLE_TTS_KEY / GEMINI_API_KEY 비밀값이 없습니다')
for jf in sorted(glob.glob('tools/mk/video/tools/tts/jobs/*.json')):
    j = json.load(open(jf, encoding='utf-8')); name = j['out']
    if os.environ.get('TTS_ONLY') and not name.startswith(os.environ['TTS_ONLY']): continue   # 묶음 제작: 그 화 것만
    if os.path.exists(f'{OUT}/{name}.mp3') or os.path.exists(f'{OUT}/{name}.wav'): continue
    if j.get('engine') == 'gemini_api':   # 제미나이 API(Interactions) — 감정·말투는 style 에 짧게
        if not GKEY: open(f'{OUT}/{name}.txt', 'w', encoding='utf-8').write('GEMINI_API_KEY 비밀값 없음\n'); print('실패', name, '키 없음'); continue
        txt = {'type': 'text', 'text': j['text']}
        if j.get('prompt'): txt['annotations'] = [{'type': 'speech_metadata', 'style': j['prompt']}]
        body = {'model': j.get('model', 'gemini-3.8-flash-tts'), 'input': [{'type': 'user_input', 'content': [txt]}],
                'response_format': {'type': 'audio'}, 'generation_config': {'speech_config': [{'voice': j.get('voice', 'Kore')}]}}
        req = urllib.request.Request('https://generativelanguage.googleapis.com/v1beta/interactions', data=json.dumps(body).encode(),
                                     headers={'Content-Type': 'application/json', 'x-goog-api-key': GKEY})
        try:
            # 분당 요청 한도(1단계 10회)에 걸리면 기다렸다 다시 한다 — 여러 화를 동시에 만들어도 끝까지 가게(2026-11-29 묶음 제작에서 429로 10편 모두 실패)
            import time, random, re as _re
            for _try in range(60):
                try: r = json.load(urllib.request.urlopen(req, timeout=180)); break
                except urllib.error.HTTPError as e:
                    if e.code != 429 or _try == 59: raise
                    m = _re.search(r'retry in ([\d.]+)s', e.read().decode('utf-8', 'replace')); time.sleep((float(m.group(1)) if m else 30) + random.uniform(2, 25))
            time.sleep(1.5)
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
