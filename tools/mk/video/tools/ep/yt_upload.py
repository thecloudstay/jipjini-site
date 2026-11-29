#!/usr/bin/env python3
"""유튜브 올리기(깃허브 자동 작업용). 비밀값 YT_CLIENT_ID · YT_CLIENT_SECRET · YT_REFRESH_TOKEN.
쓰기(저장소 뿌리에서): python3 tools/mk/video/tools/ep/yt_upload.py mk/episodes/s03.json
화 파일: {"id","파일","title","description","tags":[],"publishAt":"2026-11-29T19:30:00+09:00"(없으면 바로 공개)}
결과는 mk/episodes/올림기록.jsonl 에 한 줄(영상 주소 · 실제 공개 상태). 같은 화가 이미 기록에 있으면 다시 올리지 않는다."""
import sys, os, json, urllib.request, urllib.parse, urllib.error, datetime
ef = sys.argv[1]; e = json.load(open(ef, encoding='utf-8')); LOG = 'mk/episodes/올림기록.jsonl'
done = [json.loads(l) for l in open(LOG, encoding='utf-8')] if os.path.exists(LOG) else []
if any(d.get('id') == e['id'] and d.get('videoId') for d in done): print('이미 올림:', e['id']); sys.exit(0)
mp4 = f"mk/video/{e['파일']}"
def call(req):
    try: return urllib.request.urlopen(req, timeout=600)
    except urllib.error.HTTPError as x: sys.exit(f'실패 {x.code}: ' + x.read().decode('utf-8', 'replace')[:500])
tok = json.load(call(urllib.request.Request('https://oauth2.googleapis.com/token', data=urllib.parse.urlencode({
    'client_id': os.environ['YT_CLIENT_ID'], 'client_secret': os.environ['YT_CLIENT_SECRET'],
    'refresh_token': os.environ['YT_REFRESH_TOKEN'], 'grant_type': 'refresh_token'}).encode())))['access_token']
status = {'selfDeclaredMadeForKids': False, 'privacyStatus': 'public'}
if e.get('publishAt'): status.update(privacyStatus='private', publishAt=datetime.datetime.fromisoformat(e['publishAt']).astimezone(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'))
body = {'snippet': {'title': e['title'][:100], 'description': e.get('description', ''), 'tags': e.get('tags', []), 'categoryId': '26', 'defaultLanguage': 'ko', 'defaultAudioLanguage': 'ko'}, 'status': status}
size = os.path.getsize(mp4)
r = call(urllib.request.Request('https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status', data=json.dumps(body).encode(),
    headers={'Authorization': 'Bearer ' + tok, 'Content-Type': 'application/json; charset=UTF-8', 'X-Upload-Content-Type': 'video/mp4', 'X-Upload-Content-Length': str(size)}))
up = r.headers['Location']
got = json.load(call(urllib.request.Request(up, data=open(mp4, 'rb').read(), method='PUT', headers={'Content-Type': 'video/mp4', 'Content-Length': str(size)})))
rec = {'때': datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).isoformat(timespec='seconds'), 'id': e['id'], 'title': e['title'], 'videoId': got.get('id'),
       '주소': 'https://youtube.com/shorts/' + got.get('id', ''), '공개 상태': got.get('status', {}).get('privacyStatus'), '예약': got.get('status', {}).get('publishAt'), '올림 상태': got.get('status', {}).get('uploadStatus')}
open(LOG, 'a', encoding='utf-8').write(json.dumps(rec, ensure_ascii=False) + '\n'); print(json.dumps(rec, ensure_ascii=False))
