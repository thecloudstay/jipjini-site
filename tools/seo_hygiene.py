# -*- coding: utf-8 -*-
"""사이트 전체 검색 위생 (2026-10-09) — 공개 쪽 전부에
  · og:image / twitter:card 기본값 (없는 쪽만)
  · 글꼴 서버 미리 연결 (없는 쪽만)
  · 쪽 맨 아래 공통 안내 띠 (<!--SITENAV-->): 시세표·지역별·평형별·공종별·사례·무료 견적 링크 → 고아 쪽 없애고 내부 연결 강화
  · 이미지 alt 빠진 곳 보고
를 적용한다. 바뀐 쪽만 다시 쓴다.  사용: python3 tools/seo_hygiene.py
"""
import os, re, glob, sys, json
from html import unescape as html_unescape
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_DIRS = ("admin", "console", "kiosk", "sojt", "assets", "q", "node_modules", ".github", "progress", "measure", "wage", "genie-plan",
             "os", "checkin", "crew", "work", "stay", "freeota", "story", "tools", "apt")   # 2026-12-31 숙소·현장 화면은 손대지 않는다. apt/ 는 apt_pages.py 가 같은 머리·꼬리를 직접 넣는다   # progress·measure·wage = 고객·기사 개인 화면 (2026-11-09) · genie-plan = 집지니 CAD(cad.html)로 넘기는 빈 쪽(색인 제외. 2026-11-11)
# freeota = 숙소 운영 프로그램 — 인테리어 상품으로 오해되지 않게 머리·꼬리를 넣지 않는다(2026-12-31)
# sojt = 운휴원 훈련 컨설팅 — 인테리어 사이트 지도·상담 도우미가 붙으면 훈련 비용으로 오해된다(2026-12-23 감사 41번)
SKIP_FILES = {"data-price-print.html", "quote.html", "client-input.html", "schedule.html", "sign.html", "contract.html", "payment.html", "doc.html", "order.html"}   # 고객 개인 화면
OG = '<meta property="og:image" content="https://jipjini.com/og-cover.png">'
TW = '<meta name="twitter:card" content="summary_large_image">'
PRE = '<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
START, END = "<!--SITENAV-->", "<!--/SITENAV-->"

# ── 2026-12-31 전면 개편: 모든 쪽 공통 머리(SITEHEAD)와 꼬리(SITENAV) ──
#   머리  메뉴 다섯 개 + 「무료 견적 받기」. 쪽에 손으로 쓴 <header class="top|jjtop"> 은 이것으로 바꿔 끼운다.
#   꼬리  「견적 의뢰」 띠 + 네 묶음 링크 + 사업자 정보. 전에 쪽마다 길게 붙던 「사이트 지도」 40줄을 대신한다(전체 목록은 sitemap.html).
#   양식·동작은 assets/site/chrome.css · chrome.js 한 벌. 다른 도구(apt_pages·data_pages)도 head_block·nav_block 을 불러 같은 것을 쓴다.
VER = "20261231c"
HSTART, HEND = "<!--SITEHEAD-->", "<!--/SITEHEAD-->"
MENU = [("workflow.html", "인테리어", "self-interior-agency banself-interior jikyoung-interior interior-coordinator showroom"),
        ("cad.html", '<span class="w">우리 집 </span>평면도', "cad-guide /apt/ /plan/"),
        ("sketchup.html", "스케치업", ""),
        ("portfolio/", "시공 사진", ""),
        ("pricing.html", "비용", "/cases/ /py/ /trade/ /region/ interior-price-table")]
GROUPS = [
    ("인테리어", [("workflow.html", "진행 방식"), ("self-interior-agency.html", "셀인·반셀인 코디"), ("pricing.html", "비용과 코디비"), ("cases/", "견적 사례"), ("portfolio/", "시공 사진"), ("showroom.html", "가양동 샘플실")]),
    ("평면도와 도구", [("cad.html", "우리 집 평면도 찾기"), ("apt/", "아파트별 공사비"), ("sketchup.html", "스케치업 입체 파일"), ("compare/", "받은 견적서 검토"), ("calc/", "물량 계산"), ("kitchen/", "싱크대 설계")]),
    ("알아보기", [("interior-price-table.html", "실견적 시세표"), ("py/", "평형별 비용"), ("trade/", "공종별 비용"), ("faq.html", "자주 묻는 질문"), ("start.html", "처음 하는 인테리어"), ("sitemap.html", "글 전체 보기")]),
    ("그 밖의 일", [("leak/", "누수 복구비 산정"), ("disaster/", "재난 복구비"), ("auction/", "경매 수리비"), ("acb/", "관리비 비교"), ("data.html", "기업용 평면 자료"), ("pro/", "현장 도구"), ("freeota/", "프리오타 숙소 운영 프로그램"), ("about.html", "회사소개")]),
]
NO_CTA = ("req/", "request.html", "404.html", "privacy.html", "pm/")          # 의뢰서 안, 넘김 쪽 등에는 「견적 의뢰」 띠를 두지 않는다
NO_HEAD = ("req/", "request.html", "data-price-print.html")                    # 자기 머리가 따로 있는 쪽


def head_block(depth):
    r = "../" * depth
    nav = "".join(f'<a href="{r}{h}"' + (f' data-also="{al}"' if al else "") + f'>{t}</a>' for h, t, al in MENU)
    return (f'{HSTART}<link rel="stylesheet" href="{r}assets/site/chrome.css?v={VER}">'
            f'<header class="jjh"><a class="jjh-b" href="{r or "./"}"><span class="jjh-m">집</span>집지니</a>'
            f'<nav class="jjh-n" aria-label="주 메뉴">{nav}</nav><a class="jjh-go" href="{r}req/" data-ev="head_req">무료 견적 받기</a></header>{HEND}')


def nav_block(depth, rel=""):
    r = "../" * depth
    cols = "".join('<div><b>' + g + '</b>' + "".join(f'<a href="{r}{h}">{t}</a>' for h, t in items) + '</div>' for g, items in GROUPS)
    cta = "" if rel.startswith(NO_CTA) else (
        '<section class="jjc" aria-label="견적 의뢰"><div><h2>우리 집 견적, 24시간 안에 받아 보세요</h2>'
        '<p>단지와 평형만 알려 주셔도 됩니다. 도면에서 물량을 세어 공종마다 자재와 단가를 적어 보내 드립니다.</p><p class="jjc-pick" hidden></p></div>'
        f'<div class="jjc-a"><a class="jjc-go" href="{r}req/" data-ev="foot_req">무료 견적 받기</a><a href="{r}cad.html" data-ev="foot_cad">우리 집 평면도 먼저 보기</a></div></section>')
    return (f'{START}<link rel="stylesheet" href="{r}assets/site/chrome.css?v={VER}">{cta}'
            f'<footer class="jjf"><div class="jjf-g">{cols}</div>'
            f'<p class="jjf-i">집지니 · 대표 박찬영 · 사업자등록번호 874-10-00088 · <span>서울·경기·인천</span> · 금액은 모두 부가세 별도<br>'
            f'샘플실 <a href="{r}showroom.html">서울 강서구 공항대로41길 66 세신종합상가 지하 1층 B156호</a> · <span>상담 예약 010-9806-0422</span> · '
            f'<a href="https://pf.kakao.com/_NjpxhC/chat" target="_blank" rel="noopener">카카오톡 문의</a> · <a href="{r}privacy.html">개인정보 처리방침</a></p></footer>'
            f'<script src="{r}assets/site/chrome.js?v={VER}" defer></script>{END}')


OLD_HEAD = re.compile(r'<header class="(?:top|jjtop)"[^>]*>.*?</header>', re.S)
OLD_FOOT = re.compile(r'<footer class="(?:foot|jjfoot)"[^>]*>.*?</footer>\s*', re.S)


def put_head(s, rel):
    """공통 머리를 넣는다. 이미 있으면 갈아 끼우고, 손으로 쓴 옛 머리가 있으면 그 자리에, 없으면 <body> 바로 뒤에."""
    if rel.startswith(NO_HEAD): return s
    block = head_block(rel.count("/"))
    if HSTART in s: return re.sub(re.escape(HSTART) + ".*?" + re.escape(HEND), lambda m: block, s, count=1, flags=re.S)
    m = OLD_HEAD.search(s)
    if m and 'class="brand"' in m.group(0): return s[:m.start()] + block + s[m.end():]
    m = re.search(r"<body[^>]*>", s)
    return s[:m.end()] + "\n" + block + s[m.end():] if m else s


def main():
    files = []
    for f in glob.glob(os.path.join(ROOT, "**", "*.html"), recursive=True):
        rel = os.path.relpath(f, ROOT).replace(os.sep, "/")
        if rel.split("/")[0] in SKIP_DIRS or os.path.basename(rel) in SKIP_FILES or rel.startswith("naver"): continue
        files.append((f, rel))
    changed, noalt = 0, []
    for f, rel in files:
        s = open(f, encoding="utf-8").read(); o = s
        if "</head>" not in s or "<body" not in s: continue
        add = ""
        if "og:image" not in s: add += OG
        if "twitter:card" not in s: add += TW
        if "fonts.googleapis.com/css" in s and 'rel="preconnect"' not in s: add += PRE
        if add: s = s.replace("</head>", add + "\n</head>", 1)
        depth = rel.count("/")
        # 2026-10-12 견적 사례 글에 기사 구조화 데이터(제목·날짜·글쓴이) — 검색 결과에 날짜·출처가 붙게
        if rel.startswith("cases/") and "application/ld+json" not in s:
            mt = re.search(r"<title>(.*?)</title>", s, re.S); md = re.search(r'name="description" content="([^"]*)"', s); dt = re.match(r"cases/(\d{4})(\d{2})(\d{2})", rel)
            if mt:
                art = {"@context": "https://schema.org", "@type": "Article", "headline": html_unescape(mt.group(1).strip())[:110], "description": html_unescape(md.group(1))[:200] if md else "",
                       "author": {"@type": "Organization", "name": "집지니", "url": "https://jipjini.com/"}, "publisher": {"@type": "Organization", "name": "집지니"},
                       "mainEntityOfPage": "https://jipjini.com/" + rel.replace("index.html", ""), "inLanguage": "ko"}
                if dt: art["datePublished"] = f"{dt.group(1)}-{dt.group(2)}-{dt.group(3)}"
                s = s.replace("</head>", '<script type="application/ld+json">' + json.dumps(art, ensure_ascii=False) + "</script>\n</head>", 1)
        if 'http-equiv="refresh"' in s[:3000]: continue      # 넘기는 빈 쪽은 그대로 둔다
        s = OLD_FOOT.sub("", put_head(s, rel))                # 공통 머리 넣고, 손으로 쓴 옛 꼬리는 걷는다
        block = nav_block(depth, rel)
        if START in s:
            s = re.sub(re.escape(START) + ".*?" + re.escape(END), lambda m: block, s, flags=re.S)
        else:
            i = s.rfind("</body>")
            if i > 0: s = s[:i] + block + "\n" + s[i:]
        # 2026-10-12 사이트 상담 도우미(카톡봇과 같은 두뇌) — 모든 공개 쪽에
        if "assets/chatbot.js" not in s:
            i2 = s.rfind("</body>")
            if i2 > 0: s = s[:i2] + f'<script src="{"../" * depth}assets/chatbot.js" defer></script>\n' + s[i2:]
        for img in re.findall(r"<img\b[^>]*>", s):
            if not re.search(r'\balt=', img): noalt.append(rel); break
        if s != o: open(f, "w", encoding="utf-8").write(s); changed += 1
    # 2026-10-12 없는 주소로 들어온 사람을 놓치지 않게 404 쪽 (안내 띠·상담 도우미 포함)
    p404 = os.path.join(ROOT, "404.html")
    if not os.path.exists(p404):
        open(p404, "w", encoding="utf-8").write('<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>찾는 쪽이 없습니다 · 집지니</title><meta name="robots" content="noindex">'
            '<style>body{margin:0;background:#FBF8F1;color:#2A2A2A;font-family:Pretendard,"Apple SD Gothic Neo","Noto Sans KR",sans-serif}main{max-width:640px;margin:0 auto;padding:64px 20px 24px;text-align:center}h1{font-size:24px;margin:0 0 10px}p{color:#5a6b60;line-height:1.7}a.b{display:inline-block;margin:6px;padding:11px 18px;border-radius:10px;background:#1a472a;color:#F5F1E8;text-decoration:none;font-weight:600}a.o{background:#fff;color:#1a472a;border:1px solid rgba(26,71,42,.3)}</style></head><body><main>'
            '<h1>찾으시는 쪽이 없거나 주소가 바뀌었습니다</h1><p>인테리어 비용·사례·진행 방식은 아래에서 바로 보실 수 있고, 오른쪽 아래 「상담 도우미」에 물어보셔도 됩니다.</p>'
            '<a class="b" href="/">첫 화면</a><a class="b o" href="/interior-price-table.html">실견적 시세표</a><a class="b o" href="/faq.html">자주 묻는 질문</a><a class="b o" href="/request.html">무료 견적 신청</a></main></body></html>')
    print(f"공개 쪽 {len(files)} · 바뀐 쪽 {changed}" + (f" · 대체 글 없는 그림 있는 쪽 {len(noalt)}: {', '.join(noalt[:8])}" if noalt else ""))

if __name__ == "__main__":
    main()
