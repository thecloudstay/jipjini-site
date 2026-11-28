#!/usr/bin/env python3
"""구글 음성 합성으로 대본을 소리 파일로 만든다(깃허브 자동 작업에서만 돈다. 키는 비밀값 GOOGLE_TTS_KEY).
작업 파일: tools/mk/video/tools/tts/jobs/*.json = {"out": "이름", "engine": "gemini"|"chirp", "model": "...", "voice": "Kore",
          "prompt": "말투 지시(제미나이만)", "text": "대본", "rate": 1.0}
결과: mk/tts_out/<이름>.mp3, 실패 사유는 mk/tts_out/<이름>.txt (키는 어디에도 적지 않는다)."""
import os, sys, json, glob, base64, urllib.request, urllib.error
KEY = os.environ.get('GOOGLE_TTS_KEY', '')
OUT = 'mk/tts_out'; os.makedirs(OUT, exist_ok=True)
if not KEY: sys.exit('GOOGLE_TTS_KEY 비밀값이 없습니다')
for jf in sorted(glob.glob('tools/mk/video/tools/tts/jobs/*.json')):
    j = json.load(open(jf, encoding='utf-8')); name = j['out']
    if os.path.exists(f'{OUT}/{name}.mp3'): continue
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
