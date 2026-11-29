#!/usr/bin/env python3
"""연속극 「신혼집 인테리어 분투기」 홈페이지 쪽 만들기 (2026-11-29 대표 「영상 제작 홈페이지에도 컨텐츠 올리자, 제작·배포 시 같이 자동으로」)
자료: mk/story/episodes.json (화 번호·제목·줄거리·유튜브 번호·용어 풀이) + tools/mk/video/src/toon/<id>_narr.json (대본)
결과: story/index.html (목록) · story/<화>/index.html (영상 + 줄거리 + 대본 전문 + 용어 풀이)
유튜브 번호(youtube)가 있는 화만 쪽을 만든다. 영상을 올린 뒤 episodes.json 에 번호를 적고 이 프로그램을 돌린다.
쪽마다 대본·용어가 달라 서로 닮지 않는다(검색 봇이 새 글로 가져갈 거리)."""
import json, os, html, datetime
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
E = html.escape
HEAD = '''<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title} · 집지니</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{url}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+KR:wght@400;500;600&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/assets/fix/fix.css?v=20261116">
<meta property="og:title" content="{title}"><meta property="og:description" content="{desc}"><meta property="og:image" content="{img}"><meta property="og:url" content="{url}"><meta name="twitter:card" content="summary_large_image">
<style>
.vid{{position:relative;width:100%;max-width:360px;aspect-ratio:9/16;margin:8px auto 6px;background:#111;border-radius:4px;overflow:hidden}}
.vid iframe{{position:absolute;inset:0;width:100%;height:100%;border:0}}
.cap{{text-align:center;font-size:13px;color:var(--pen);margin:0 0 30px}}
.script{{margin:0;padding:0;list-style:none}}
.script li{{display:grid;grid-template-columns:64px 1fr;gap:12px;padding:11px 0;border-bottom:1px solid var(--rule)}}
.script b{{font-weight:600;color:var(--g);font-size:14px}}
.script li.n b{{color:var(--pen)}}
dl.terms{{margin:0}} dl.terms div{{display:grid;grid-template-columns:110px 1fr;gap:12px;padding:10px 0;border-bottom:1px solid var(--rule)}}
dl.terms dt{{font-weight:600}} dl.terms dd{{margin:0;color:var(--ink)}}
.eps{{list-style:none;margin:0;padding:0}} .eps li{{padding:16px 0;border-bottom:1px solid var(--rule)}}
.eps a{{font-size:17px;font-weight:600;text-decoration:none}} .eps p{{margin:6px 0 0;color:var(--pen);font-size:14.5px}} .eps small{{color:var(--pen);margin-right:8px}}
.pn{{display:flex;justify-content:space-between;gap:12px;margin-top:36px;font-size:14.5px}}
</style>
{ld}
</head>
<body>
<main>
<div class="top"><a class="logo" href="/">집지니</a><nav><a href="/story/"{cur}>분투기</a><a href="/pricing.html">가격</a><a href="/workflow.html">진행 방식</a></nav></div>
'''
FOOT = '''
<p class="hint" style="margin-top:40px">이 연속극은 고객 여정을 재구성한 이야기입니다. 인물·대사·글은 이야기용 예시이고, 화면 속 금액은 집지니 실제 화면의 예시이며 턴키 금액은 추정입니다.</p>
</main>
</body>
</html>
'''
def main():
    now = datetime.datetime.now(datetime.timezone.utc)
    # 예약 공개(publishAt) 화는 공개 시각이 지난 뒤에 쪽을 만든다(그 전에는 영상이 비공개라 빈 화면). 매일 사이트 자동 작업이 다시 돌려 준다.
    eps = [e for e in json.load(open(os.path.join(ROOT, 'mk/story/episodes.json'), encoding='utf-8')) if e.get('youtube') and not (e.get('publishAt') and datetime.datetime.fromisoformat(e['publishAt']) > now)]
    eps.sort(key=lambda e: e['n'])
    for i, e in enumerate(eps):
        # 대본: 화 자료에 lines 가 있으면 그것을(영상 제작 가지에서 넘어온 화), 없으면 대본 파일을 읽는다
        narr = {str(i + 1): {'who': a, 'say': b} for i, (a, b) in enumerate(e['lines'])} if e.get('lines') else json.load(open(os.path.join(ROOT, f"tools/mk/video/src/toon/{e['id']}_narr.json"), encoding='utf-8'))
        url = f"https://jipjini.com/story/{e['n']}/"; img = f"https://i.ytimg.com/vi/{e['youtube']}/hqdefault.jpg"
        title = f"{e['title']} — 신혼집 인테리어 분투기 {e['n']}화"
        ld = '<script type="application/ld+json">' + json.dumps({"@context": "https://schema.org", "@type": "VideoObject", "name": title, "description": e['summary'], "thumbnailUrl": img, "uploadDate": e['date'], "embedUrl": f"https://www.youtube.com/embed/{e['youtube']}", "contentUrl": f"https://www.youtube.com/shorts/{e['youtube']}"}, ensure_ascii=False) + '</script>'
        h = HEAD.format(title=E(title), desc=E(e['summary']), url=url, img=img, ld=ld, cur='')
        h += f'<p class="lead" style="margin-bottom:6px">신혼집 인테리어 분투기 · 제{e["n"]}화</p>\n<h1>{E(e["title"])}</h1>\n<p class="lead">{E(e["summary"])}</p>\n\n'
        h += f'<div class="vid"><iframe src="https://www.youtube.com/embed/{e["youtube"]}" title="{E(title)}" loading="lazy" allow="accelerometer; encrypted-media; gyroscope; picture-in-picture" allowfullscreen></iframe></div>\n<p class="cap">{e["sec"]}초 · <a href="https://www.youtube.com/shorts/{e["youtube"]}">유튜브에서 보기</a></p>\n\n'
        h += '<h2>대본</h2>\n<ul class="script">\n'
        for k in sorted(narr, key=int):
            v = narr[k]; who = v.get('who', '새댁')
            h += f'<li{" class=\"n\"" if who == "새댁" else ""}><b>{E(who)}</b><span>{E(v.get("say") or v["text"])}</span></li>\n'
        h += '</ul>\n'
        if e.get('terms'):
            h += '\n<h2>이 화에 나온 말 풀이</h2>\n<dl class="terms">\n' + ''.join(f'<div><dt>{E(a)}</dt><dd>{E(b)}</dd></div>\n' for a, b in e['terms']) + '</dl>\n'
        if e.get('cta'):
            h += f'\n<h2>{E(e["cta"][0])}</h2>\n<p>{E(e["cta"][1])}</p>\n<div class="btns"><a class="btn" href="{e["cta"][2]}">{E(e["cta"][3])}</a></div>\n'
        pv = f'<a href="/story/{eps[i-1]["n"]}/">← {eps[i-1]["n"]}화 {E(eps[i-1]["title"])}</a>' if i else '<span></span>'
        nx = f'<a href="/story/{eps[i+1]["n"]}/">{eps[i+1]["n"]}화 {E(eps[i+1]["title"])} →</a>' if i + 1 < len(eps) else '<a href="/story/">전체 목록</a>'
        h += f'<div class="pn">{pv}{nx}</div>' + FOOT
        d = os.path.join(ROOT, 'story', str(e['n'])); os.makedirs(d, exist_ok=True)
        open(os.path.join(d, 'index.html'), 'w', encoding='utf-8').write(h)
    t = '신혼집 인테리어 분투기 — 27살 아파트를 고치는 부부의 연속극'
    dsc = f'집 계약부터 셀프 인테리어 카페, 발품, 견적, 시공, 입주까지. 한 편 1분, 지금 {len(eps)}화까지 나왔습니다.'
    h = HEAD.format(title=E(t), desc=E(dsc), url='https://jipjini.com/story/', img='https://jipjini.com/og-cover.png', ld='', cur=' aria-current="page"')
    h += f'<h1>신혼집 인테리어 분투기</h1>\n<p class="lead">27살 된 아파트를 계약한 신혼부부가 셀프 인테리어 카페부터 입주까지 가는 이야기입니다. 한 편에 1분, 하루 두 편씩 올라옵니다.</p>\n\n<h2>지금까지 {len(eps)}화</h2>\n<ul class="eps">\n'
    for e in reversed(eps):
        h += f'<li><small>{e["n"]}화 · {e["date"][5:7].lstrip("0")}월 {e["date"][8:10].lstrip("0")}일</small><a href="/story/{e["n"]}/">{E(e["title"])}</a><p>{E(e["summary"])}</p></li>\n'
    h += '</ul>' + FOOT
    os.makedirs(os.path.join(ROOT, 'story'), exist_ok=True)
    open(os.path.join(ROOT, 'story/index.html'), 'w', encoding='utf-8').write(h)
    print(f'분투기 쪽 {len(eps)}화 + 목록')
if __name__ == '__main__': main()
