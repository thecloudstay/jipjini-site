#!/usr/bin/env python3
"""올린 화를 홈페이지 분투기 목록에 더한다(깃허브 자동 작업 「쇼츠 한 편 만들기」의 올리기 단계).
쓰기(영상 제작 가지 뿌리에서): python3 tools/mk/video/tools/ep/story_add.py mk/episodes/s03.json <본 가지를 꺼내 둔 폴더>
화 파일에 "story": {"n": 3, "title": "쪽 제목(없으면 영상 제목)", "summary": "줄거리 한두 문장", "sec": 45,
                    "terms": [["말", "풀이"], ...], "cta": ["소제목", "설명", "/주소", "단추 글"]} 가 있어야 한다. 없으면 건너뛴다.
유튜브 번호는 mk/episodes/올림기록.jsonl, 대본은 src/toon/<id>_narr.json 에서 읽어 본 가지의 mk/story/episodes.json 에 적는다.
예약 공개(publishAt)면 그 시각을 같이 적고, 쪽은 공개 시각이 지난 뒤 만들어진다(tools/story_pages.py)."""
import sys, os, json, datetime
ef, site = sys.argv[1], sys.argv[2]; e = json.load(open(ef, encoding='utf-8')); st = e.get('story')
if not st: print('홈페이지 쪽: 화 파일에 story 가 없어 건너뜀'); sys.exit(0)
LOG = 'mk/episodes/올림기록.jsonl'
vid = next((d['videoId'] for d in map(json.loads, open(LOG, encoding='utf-8')) if d.get('id') == e['id'] and d.get('videoId')), None) if os.path.exists(LOG) else None
if not vid: print('홈페이지 쪽: 올림 기록에 유튜브 번호가 없어 건너뜀'); sys.exit(0)
narr = json.load(open(f"tools/mk/video/src/toon/{e['id']}_narr.json", encoding='utf-8'))
P = os.path.join(site, 'mk/story/episodes.json'); L = json.load(open(P, encoding='utf-8')); pub = e.get('publishAt')
rec = {'n': st['n'], 'id': e['id'], 'title': st.get('title') or e['title'], 'date': (pub or datetime.date.today().isoformat())[:10], 'sec': st.get('sec', 45), 'youtube': vid,
       'summary': st['summary'], 'terms': st.get('terms', []), 'cta': st.get('cta'),
       'lines': [[narr[k].get('who', '새댁'), narr[k].get('say') or narr[k]['text']] for k in sorted(narr, key=int)]}
if pub: rec['publishAt'] = pub
L = [x for x in L if x['id'] != e['id']] + [rec]; L.sort(key=lambda x: x['n'])
open(P, 'w', encoding='utf-8').write(json.dumps(L, ensure_ascii=False, indent=1) + '\n')
print(f"홈페이지 쪽: {st['n']}화 등록 → https://jipjini.com/story/{st['n']}/" + (f" (공개 {pub} 뒤 보임)" if pub else ''))
