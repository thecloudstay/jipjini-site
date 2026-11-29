#!/usr/bin/env python3
"""유튜브 올리기(깃허브 자동 작업용). 비밀값 YT_CLIENT_ID · YT_CLIENT_SECRET · YT_REFRESH_TOKEN.
쓰기(저장소 뿌리에서): python3 tools/mk/video/tools/ep/yt_upload.py mk/episodes/s04.json
화 파일: {"id","파일","title","description","tags":[],"publishAt"(없으면 바로 공개)}
1) 제목·설명 형식 검사(분투기 화는 「화 제목 | 신혼집 인테리어 분투기 N화」, 설명 첫 줄 「신혼집 인테리어 분투기 N화」 + 빈 줄) — 틀리면 올리지 않고 멈춘다
2) 올림 기록에 이미 있으면 다시 올리지 않는다
3) 올린 뒤(또는 이미 올린 화도) 섬네일(mk/thumb/<id>.jpg)과 재생목록 「신혼집 인테리어 분투기」 넣기 — 결과는 mk/episodes/부가기록.jsonl
   권한이 올리기 전용이라 거절되면 기록만 남기고 넘어간다(연결을 넓은 권한으로 다시 승인해야 함)."""
import sys, os, re, json, urllib.request, urllib.parse, urllib.error, datetime
KST = datetime.timezone(datetime.timedelta(hours=9)); now = lambda: datetime.datetime.now(KST).isoformat(timespec='seconds')
ef = sys.argv[1]; e = json.load(open(ef, encoding='utf-8')); LOG = 'mk/episodes/올림기록.jsonl'; EXTRA = 'mk/episodes/부가기록.jsonl'
SERIES = '신혼집 인테리어 분투기'
# 1~2화는 이전 대화가 스튜디오·컴퓨터로 올려 올림 기록에 없다
KNOWN = {'s01': 'KkVn-rRkiHg', 's02': 'qEeegsoN32c'}

m = re.fullmatch(r's(\d+)', e['id'])
if m:
    n = int(m.group(1)); want = f'{SERIES} {n}화'
    errs = []
    if not re.fullmatch(rf'.+ \| {re.escape(want)}', e['title']): errs.append(f'제목 형식: 「화 제목 | {want}」 이어야 함 → 지금 「{e["title"]}」')
    if len(e['title']) > 100: errs.append(f'제목 100자 넘음({len(e["title"])})')
    d = e.get('description', '').split('\n')
    if d[0] != want or len(d) < 3 or d[1] != '': errs.append(f'설명 첫 줄 「{want}」 + 빈 줄이어야 함 → 지금 「{d[0]}」 / 「{d[1] if len(d) > 1 else ""}」')
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import frame_check
    fe, fw = frame_check.check(e['id']); errs += ['구조 틀: ' + x for x in fe]
    for w in fw: print('경고 · 구조 틀:', w)
    if errs: sys.exit('형식 검사 실패, 올리지 않음:\n- ' + '\n- '.join(errs))

done = [json.loads(l) for l in open(LOG, encoding='utf-8')] if os.path.exists(LOG) else []
extra = [json.loads(l) for l in open(EXTRA, encoding='utf-8')] if os.path.exists(EXTRA) else []
def call(req, soft=False):
    try: return json.load(urllib.request.urlopen(req, timeout=600)) if soft != 'raw' else urllib.request.urlopen(req, timeout=600)
    except urllib.error.HTTPError as x:
        body = x.read().decode('utf-8', 'replace')[:400]
        if soft: return {'_실패': x.code, '_내용': body}
        sys.exit(f'실패 {x.code}: ' + body)
tok = call(urllib.request.Request('https://oauth2.googleapis.com/token', data=urllib.parse.urlencode({
    'client_id': os.environ['YT_CLIENT_ID'], 'client_secret': os.environ['YT_CLIENT_SECRET'],
    'refresh_token': os.environ['YT_REFRESH_TOKEN'], 'grant_type': 'refresh_token'}).encode()))['access_token']
H = {'Authorization': 'Bearer ' + tok}
def api(method, path, body=None, soft=True):
    h = dict(H); data = None
    if body is not None: h['Content-Type'] = 'application/json; charset=UTF-8'; data = json.dumps(body).encode()
    import time
    for k in range(5):   # 재생목록 넣기는 409 「작업 중단」·5xx 가 자주 잠깐 난다 → 기다렸다 다시
        r = call(urllib.request.Request('https://www.googleapis.com/youtube/v3/' + path, data=data, method=method, headers=h), soft=soft)
        if not (isinstance(r, dict) and r.get('_실패') in (409, 500, 503)): return r
        time.sleep(4 * (k + 1))
    return r
def note(kind, **kw):
    rec = {'때': now(), 'id': e['id'], '일': kind, **kw}; open(EXTRA, 'a', encoding='utf-8').write(json.dumps(rec, ensure_ascii=False) + '\n'); print(json.dumps(rec, ensure_ascii=False)); extra.append(rec)

prev = next((d for d in done if d.get('id') == e['id'] and d.get('videoId')), None)
if prev:
    vid = prev['videoId']; print('이미 올림:', e['id'], vid, '— 섬네일·재생목록만 확인')
else:
    mp4 = f"mk/video/{e['파일']}"
    status = {'selfDeclaredMadeForKids': False, 'privacyStatus': 'public'}
    if e.get('publishAt'): status.update(privacyStatus='private', publishAt=datetime.datetime.fromisoformat(e['publishAt']).astimezone(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'))
    body = {'snippet': {'title': e['title'], 'description': e.get('description', ''), 'tags': e.get('tags', []), 'categoryId': '26', 'defaultLanguage': 'ko', 'defaultAudioLanguage': 'ko'}, 'status': status}
    size = os.path.getsize(mp4)
    r = call(urllib.request.Request('https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status', data=json.dumps(body).encode(),
        headers={**H, 'Content-Type': 'application/json; charset=UTF-8', 'X-Upload-Content-Type': 'video/mp4', 'X-Upload-Content-Length': str(size)}), soft='raw')
    got = call(urllib.request.Request(r.headers['Location'], data=open(mp4, 'rb').read(), method='PUT', headers={'Content-Type': 'video/mp4', 'Content-Length': str(size)}))
    vid = got.get('id')
    rec = {'때': now(), 'id': e['id'], 'title': e['title'], 'videoId': vid, '주소': 'https://youtube.com/shorts/' + vid, '공개 상태': got.get('status', {}).get('privacyStatus'),
           '예약': got.get('status', {}).get('publishAt'), '올림 상태': got.get('status', {}).get('uploadStatus')}
    open(LOG, 'a', encoding='utf-8').write(json.dumps(rec, ensure_ascii=False) + '\n'); print(json.dumps(rec, ensure_ascii=False)); done.append(rec)

# 섬네일
th = f"mk/thumb/{e['id']}.jpg"
if os.path.exists(th) and not any(x['id'] == e['id'] and x['일'] == '섬네일' and x.get('결과') == '됨' for x in extra):
    r = call(urllib.request.Request(f'https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={vid}', data=open(th, 'rb').read(), method='POST',
        headers={**H, 'Content-Type': 'image/jpeg'}), soft=True)
    note('섬네일', 결과='됨' if '_실패' not in r else '거절', 영상=vid, 내용=r.get('_내용', ''))

# 재생목록: 분투기 화를 번호 순서대로
if m:
    ids = dict(KNOWN); ids.update({d['id']: d['videoId'] for d in done if d.get('videoId') and re.fullmatch(r's\d+', d['id'])})
    pl = next((x['재생목록'] for x in reversed(extra) if x.get('재생목록')), None)
    if not pl:
        r = api('GET', 'playlists?part=snippet&mine=true&maxResults=50')
        if '_실패' in r: note('재생목록', 결과='거절', 내용=r['_내용']); sys.exit(0)
        pl = next((p['id'] for p in r.get('items', []) if p['snippet']['title'] == SERIES), None)
        if not pl:
            r = api('POST', 'playlists?part=snippet,status', {'snippet': {'title': SERIES, 'description': '셀인 카페부터 입주까지, 신혼부부의 인테리어 연속극. 집지니 jipjini.com', 'defaultLanguage': 'ko'}, 'status': {'privacyStatus': 'public'}})
            if '_실패' in r: note('재생목록', 결과='거절', 내용=r['_내용']); sys.exit(0)
            pl = r['id']
        note('재생목록', 결과='찾음', 재생목록=pl)
    r = api('GET', f'playlistItems?part=contentDetails&playlistId={pl}&maxResults=50')
    have = {i['contentDetails']['videoId'] for i in r.get('items', [])} if '_실패' not in r else set()
    for k in sorted(ids, key=lambda s: int(s[1:])):
        if int(k[1:]) > n or ids[k] in have: continue
        r = api('POST', 'playlistItems?part=snippet', {'snippet': {'playlistId': pl, 'resourceId': {'kind': 'youtube#video', 'videoId': ids[k]}}})
        note('재생목록 넣기', 화=k, 결과='됨' if '_실패' not in r else '거절', 내용=r.get('_내용', ''))
        if '_실패' in r: break
