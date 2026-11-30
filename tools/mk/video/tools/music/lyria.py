#!/usr/bin/env python3
"""구글 제미나이 API 리리아(Lyria)로 연주곡을 만든다(깃허브 자동 작업에서만 돈다. 키는 비밀값 GEMINI_API_KEY).
근거 문서: https://ai.google.dev/gemini-api/docs/music-generation , https://ai.google.dev/gemini-api/docs/models/lyria-3.5
  - 호출: POST https://generativelanguage.googleapis.com/v1beta/interactions  (x-goog-api-key 머리글)
  - 모델: lyria-3.5(정식, 몇 분짜리 곡) / lyria-3-clip-preview(30초 고정)
  - 연주곡 지정 매개변수는 없다 — 지시문에 「Instrumental only, no vocals」를 넣는 것이 문서 방식
  - 씨앗(seed) 매개변수는 문서에 없다 → 작업 파일에 적어 두기만 하고 보내지 않는다(같은 지시문도 매번 결과가 다름)
  - 입력 소리(이어 만들기·다시 연주)는 문서에 없다. 입력은 글 + 그림 10장까지
  - 결과에는 신스아이디(SynthID) 소리 워터마크가 들어간다(문서 명시)
작업 파일: tools/mk/video/tools/music/jobs/*.json =
  {"out": "이름", "model": "lyria-3.5", "prompt": "지시문", "length_s": 30, "seed": 0, "format": "mp3"|"wav"}
결과: mk/music_out/<이름>.mp3(또는 .wav), 함께 온 글(곡 구조)은 <이름>.meta.json, 실패 사유는 <이름>.txt
안전 상한: 한 번 실행에 최대 10곡, mk/music_out 의 소리 파일이 30개 이상이면 더 만들지 않는다."""
import os, sys, json, glob, base64, time, urllib.request, urllib.error

KEY = os.environ.get('GEMINI_API_KEY', '')
OUT = 'mk/music_out'; os.makedirs(OUT, exist_ok=True)
JOBS = 'tools/mk/video/tools/music/jobs'
URL = 'https://generativelanguage.googleapis.com/v1beta/interactions'
PER_RUN_MAX = 10          # 한 번 실행 상한
TOTAL_MAX = 30            # 누적 상한(소리 파일 수)
GAP_S = 20                # 호출 사이 쉼(분당 한도 대비)
AUD_EXT = ('.mp3', '.wav')

if not KEY: sys.exit('GEMINI_API_KEY 비밀값이 없습니다')


def audio_count():
    return sum(1 for f in os.listdir(OUT) if f.endswith(AUD_EXT))


def done(name):
    return any(os.path.exists(f'{OUT}/{name}{e}') for e in AUD_EXT)


def fail(name, msg):
    open(f'{OUT}/{name}.txt', 'w', encoding='utf-8').write(msg.rstrip() + '\n'); print('실패', name, msg.splitlines()[0])


def call(body):
    req = urllib.request.Request(URL, data=json.dumps(body).encode(),
                                 headers={'Content-Type': 'application/json', 'x-goog-api-key': KEY})
    return json.load(urllib.request.urlopen(req, timeout=900))


def generate(j):
    body = {'model': j.get('model', 'lyria-3.5'), 'input': j['prompt']}
    fmt = j.get('format', 'mp3')
    if fmt == 'wav':   # 문서: 3.5 는 response_format 으로 WAV 요청 가능(정확한 값 미기재) → 시도 후 400 이면 기본(MP3)으로
        body['response_format'] = {'type': 'audio', 'mime_type': 'audio/wav'}
    for attempt in range(5):
        try:
            return call(body)
        except urllib.error.HTTPError as e:
            msg = e.read().decode('utf-8', 'replace')[:800]
            if e.code == 429 and attempt < 4:
                w = 60 * (attempt + 1); print('  429, 기다림', w, '초'); time.sleep(w); continue
            if e.code == 400 and 'response_format' in body:
                print('  WAV 요청 거절 → 기본 형식으로 다시'); body.pop('response_format'); continue
            if e.code in (500, 503) and attempt < 4:
                time.sleep(30); continue
            raise RuntimeError(f'{e.code}\n{msg}')
    raise RuntimeError('재시도 다 씀')


def main():
    made = 0
    jobs = sorted(glob.glob(f'{JOBS}/*.json'))
    only = os.environ.get('MUSIC_ONLY', '')
    for jf in jobs:
        j = json.load(open(jf, encoding='utf-8')); name = j['out']
        if only and not name.startswith(only): continue
        if done(name): continue
        if made >= PER_RUN_MAX: print('한 번 실행 상한', PER_RUN_MAX, '곡 도달 — 멈춤'); break
        if audio_count() >= TOTAL_MAX: print('누적 상한', TOTAL_MAX, '곡 도달 — 멈춤'); break
        if made: time.sleep(GAP_S)
        print('만드는 중', name, j.get('model', 'lyria-3.5'))
        t0 = time.time()
        try:
            r = generate(j)
        except Exception as e:
            fail(name, str(e) if isinstance(e, RuntimeError) else type(e).__name__); made += 1; continue
        made += 1   # 실패도 요금이 날 수 있으니 호출 수로 센다
        auds, texts = [], []
        for st in r.get('steps', []):
            if st.get('type') != 'model_output': continue
            for c in st.get('content', []):
                if c.get('type') == 'audio' and c.get('data'): auds.append(c)
                elif c.get('type') == 'text': texts.append(c.get('text', ''))
        if not auds:
            fail(name, '소리 없음\n' + json.dumps(r, ensure_ascii=False)[:800]); continue
        a = auds[-1]; mt = (a.get('mime_type') or a.get('mimeType') or 'audio/mpeg').lower()
        ext = '.wav' if 'wav' in mt else '.mp3'
        open(f'{OUT}/{name}{ext}', 'wb').write(base64.b64decode(a['data']))
        json.dump({'model': j.get('model', 'lyria-3.5'), 'mime_type': mt, 'seconds_taken': round(time.time() - t0, 1),
                   'seed_note': j.get('seed'), 'text': texts, 'usage': r.get('usage')},
                  open(f'{OUT}/{name}.meta.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        if os.path.exists(f'{OUT}/{name}.txt'): os.remove(f'{OUT}/{name}.txt')
        print('만듦', name, ext, mt)
    print('이번 호출', made, '곡 / 누적 소리 파일', audio_count())


if __name__ == '__main__':
    main()
