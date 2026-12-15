# -*- coding: utf-8 -*-
"""현장 도구(/pro/) 쪽 만들기 — tools/pro/*.html 본문 조각 + data/pro-terms.json·pro-phases.json → pro/**/index.html
머리(검색 정보·방문 집계·구조화 데이터)와 탭은 여기 한 곳에서 만든다. 사용: python3 tools/pro_build.py  (--check 는 바뀐 게 있으면 실패)"""
import json, os, sys, html, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "tools", "pro")
V = "20261215a"
TERMS = json.load(open(os.path.join(ROOT, "data", "pro-terms.json"), encoding="utf-8"))
PH = json.load(open(os.path.join(ROOT, "data", "pro-phases.json"), encoding="utf-8"))
NT = sum(len(g["terms"]) for g in TERMS["groups"])
NUM = {"terms": NT, "items": PH["counts"]["items"], "leads": PH["counts"]["leads"], "blocks": len(PH["blocks"])}

PAGES = [  # 경로, 탭 이름, 제목, 설명, 본문 조각, 스크립트, 자주 묻는 질문
 ("", "전체", "현장 도구 — 작업일보·사진대지·공정표 무료 · 집지니",
  "인테리어 현장 작업일보, 사진대지, 리모델링 공정표, 물량 계산, 현장 용어 {terms}개. 가입 없이 휴대폰에서 바로 쓰는 집지니 무료 현장 도구.", "hub.html", "", [
  ("가입해야 쓰나요?", "아니요. 가입·연락처 입력 없이 바로 씁니다. 적은 글과 사진은 휴대폰 안에만 남고 집지니 서버로 가지 않습니다."),
  ("셀프 인테리어 하는 집주인도 써도 되나요?", "네. 공정표 작성기에 착공일만 넣으면 공정 순서와 자재 주문 마감일이 나옵니다. 직영·반셀프 공사 계획에 그대로 쓰시면 됩니다."),
  ("공정 순서와 기간은 무엇을 기준으로 했나요?", "집지니가 실제 현장에 쓰는 세부공정 표준 {items}개와 자재 주문 마감 기준 {leads}개입니다. 30평대 올수리 4주를 기준으로 평형에 따라 늘고 줍니다.")]),
 ("daily/", "작업일보", "작업일보 만들기 — 문자로 보내는 인테리어 현장 일보 · 집지니",
  "출역 인원, 오늘 한 일, 내일 필요한 자재를 넣으면 문자용 작업일보가 바로 나옵니다. 공종을 고르면 그날 확인할 검수 포인트가 같이 붙습니다. 무료.", "daily.html", "daily.js", [
  ("작업일보에는 무엇을 적나요?", "현장 이름과 날짜, 공종별 출역 인원, 오늘 끝낸 일, 내일 할 일과 필요한 자재, 민원·변경 같은 특이사항, 퇴근 전 전기·수도·문단속 확인까지 여섯 가지입니다."),
  ("어제 적은 내용이 남아 있나요?", "네. 휴대폰 안에 저장되어 다음 날 열면 현장 이름이 그대로 있고, 어제의 「내일 할 일」을 오늘 한 일로 불러올 수 있습니다. 공수 누계도 현장별로 쌓입니다.")]),
 ("photo/", "사진대지", "사진대지 만들기 — 현장 사진 2·4·6컷 A4 한 장 · 집지니",
  "현장 사진을 고르면 A4 사진대지 한 장으로 묶어 그림으로 저장합니다. 시공 전·후 비교, 2컷·4컷·6컷. 사진은 휴대폰 밖으로 나가지 않습니다. 무료.", "photo.html", "photo.js", [
  ("사진이 서버에 올라가나요?", "아니요. 사진은 휴대폰 안에서만 합쳐집니다. 집지니 서버로 보내지 않습니다."),
  ("사진대지는 언제 쓰나요?", "벽을 덮기 전 배관·배선, 방수, 단열처럼 나중에 안 보이는 곳을 남길 때, 추가 공사 근거를 남길 때, 공사 전 기존 하자를 기록할 때 씁니다.")]),
 ("plan/", "공정표", "리모델링 공정표 만들기 — 착공일 넣으면 순서·기간·주문 마감일 · 집지니",
  "착공일과 평형, 할 공사만 고르면 아파트 리모델링 공정표가 나옵니다. 소음 공정은 휴일을 피하고, 방수·줄눈·도배 양생을 지키며, 창호·싱크대 주문 마감일까지 알려 줍니다. 무료.", "plan.html", "plan.js", [
  ("30평대 아파트 올수리는 며칠 걸리나요?", "집지니 표준으로 작업일 19일, 쉬는 날과 양생 대기를 넣어 달력으로 25일, 4주 안쪽입니다. 일요일과 공휴일만 쉬고 소음 공정은 토요일을 피한 경우입니다. 평형이 크거나 토요일도 쉬면 늘어납니다."),
  ("창호와 싱크대는 언제 주문해야 하나요?", "둘 다 실측 뒤 제작에 2~3주가 걸려 설치일 21일 전까지 주문해야 합니다. 공정표 작성기가 착공일에 맞춰 주문 마감일을 계산합니다."),
  ("욕실 방수 뒤 타일은 언제 붙이나요?", "방수 뒤 48~72시간 양생한 다음 붙입니다. 작성기는 방수가 끝난 날부터 3일을 비우고 타일을 잡습니다.")]),
 ("terms/", "현장 용어", "인테리어 현장 용어 {terms}개 — 현장 말을 쉬운 말로 · 집지니",
  "헤베, 다루끼, 덧방, 메지, 젠다이. 인테리어 현장에서 쓰는 말 {terms}개를 공정 순서대로 쉬운 말로 풀었습니다. 견적서 읽을 때, 기술자와 통화할 때 찾아보세요.", "terms.html", "terms.js", []),
 ("check/", "등록 확인", "집지니 현장관리자·기술자 등록 확인",
  "집지니에 등록된 현장관리자·기술자인지 등록 번호로 확인합니다.", "check.html", "check.js", []),
]
EXTRA = [("../calc/", "물량 계산")]

GA = """<script async src="https://www.googletagmanager.com/gtag/js?id=G-35EM7T3M9W"></script>
<script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}gtag('js',new Date());(function(){try{if(/[?&]jj_staff=1/.test(location.search))localStorage.setItem('jj_staff','1');if(localStorage.getItem('jj_staff'))window['ga-disable-G-35EM7T3M9W']=true}catch(e){}})();gtag('config','G-35EM7T3M9W');</script>"""

def fill(s):
    for k, v in NUM.items(): s = s.replace("{" + k + "}", str(v))
    return s

def tabs(cur, depth):
    up = "../" if depth else ""
    out = []
    for path, name, *_ in PAGES:
        if path == "check/": continue
        href = (up + path) if path else (up or "./")
        out.append('<a href="%s"%s>%s</a>' % (href, ' aria-current="page"' if path == cur else "", name))
        if path == "plan/":
            out.append('<a href="%s../calc/">물량 계산</a>' % up)
    return '<nav class="tabs" aria-label="현장 도구">' + "".join(out) + "</nav>"

def terms_html():
    out = []
    for g in TERMS["groups"]:
        out.append('<h2 id="%s"><span class="n">%s</span>%s <small style="font-weight:400;color:#6B7067;font-size:13.5px">%d개</small></h2>\n<ul class="terms">' % (g["id"], g["no"], html.escape(g["label"]), len(g["terms"])))
        for t in g["terms"]:
            out.append('<li data-k="%s"><b>%s</b><span>%s</span><small>%s</small></li>' % (html.escape((t[0] + " " + t[1]).lower()), html.escape(t[0]), html.escape(t[1]), html.escape(t[2])))
        out.append("</ul>")
    return "\n".join(out)

def ld(path, title, desc, faq):
    url = "https://jipjini.com/pro/" + path
    g = [{"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": "집지니", "item": "https://jipjini.com/"}, {"@type": "ListItem", "position": 2, "name": "현장 도구", "item": "https://jipjini.com/pro/"}] + ([{"@type": "ListItem", "position": 3, "name": title.split(" — ")[0], "item": url}] if path else [])}]
    if path in ("daily/", "photo/", "plan/"):
        g.append({"@type": "WebApplication", "name": title.split(" — ")[0], "url": url, "applicationCategory": "BusinessApplication", "operatingSystem": "모든 기기(웹)", "offers": {"@type": "Offer", "price": "0", "priceCurrency": "KRW"}, "description": desc, "provider": {"@id": "https://jipjini.com/#business"}})
    if path == "terms/":
        g.append({"@type": "DefinedTermSet", "name": "인테리어 현장 용어", "url": url, "hasDefinedTerm": [{"@type": "DefinedTerm", "name": t[0], "description": t[1] + ". " + t[2]} for gr in TERMS["groups"] for t in gr["terms"]]})
    if faq:
        g.append({"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": fill(a)}} for q, a in faq]})
    return '<script type="application/ld+json">' + json.dumps({"@context": "https://schema.org", "@graph": g}, ensure_ascii=False, separators=(",", ":")) + "</script>"

def page(path, tab, title, desc, frag, js, faq):
    depth = 1 if path else 0
    up = "../" if depth else ""
    title, desc = fill(title), fill(desc)
    body = fill(open(os.path.join(SRC, frag), encoding="utf-8").read()).replace("<!--TERMS-->", terms_html())
    faq_html = ""
    if faq:
        faq_html = '<h2>자주 묻는 질문</h2>\n' + "\n".join('<details class="qa"><summary>%s</summary><p>%s</p></details>' % (html.escape(q), html.escape(fill(a))) for q, a in faq)
    robots = '<meta name="robots" content="noindex">\n' if path == "check/" else ""
    tool = (path.strip("/") or "hub")
    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{html.escape(title)}</title>
{robots}<meta name="description" content="{html.escape(desc)}">
<link rel="canonical" href="https://jipjini.com/pro/{path}">
<meta property="og:type" content="website">
<meta property="og:title" content="{html.escape(title)}">
<meta property="og:description" content="{html.escape(desc)}">
<meta property="og:url" content="https://jipjini.com/pro/{path}">
<meta property="og:image" content="https://jipjini.com/og-cover.png"><meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#1F5E2E">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+KR:wght@400;500;600;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/assets/fix/fix.css?v=20261116">
<link rel="stylesheet" href="/assets/pro/pro.css?v={V}">
{GA}
{ld(path, title, desc, faq)}
</head>
<body data-tool="{tool}">
<main>
<div class="top"><a class="logo" href="/">집지니</a><nav><a href="/pro/"{' aria-current="page"' if not path else ''}>현장 도구</a><a href="/cad.html">집지니 CAD</a><a href="/pm/">현장관리자 모집</a></nav></div>
{tabs(path, depth)}
{body}
{faq_html}
</main>
<footer class="fix">집지니 · 대표 박찬영 · 사업자등록번호 874-10-00088 · 서울·경기·인천 · <a href="/privacy.html">개인정보 처리방침</a></footer>
<script src="/assets/pro/pro.js?v={V}"></script>
{f'<script src="/assets/pro/{js}?v={V}"></script>' if js else ''}
</body>
</html>
"""

def main():
    check = "--check" in sys.argv; bad = []
    for p in PAGES:
        out = os.path.join(ROOT, "pro", p[0], "index.html")
        new = page(*p)
        old = open(out, encoding="utf-8").read() if os.path.exists(out) else ""
        # 공통 안내 띠(seo_hygiene 이 넣는 SITENAV)는 남긴다
        m = re.search(r"<!--SITENAV-->.*?<!--/SITENAV-->\n?(?:<script src=\"[^\"]*chatbot\.js\"[^>]*></script>\n?)?", old, re.S)
        if m: new = new.replace("</body>", m.group(0).rstrip("\n") + "\n</body>")
        if new != old:
            bad.append(p[0] or "(대문)")
            if not check:
                os.makedirs(os.path.dirname(out), exist_ok=True); open(out, "w", encoding="utf-8").write(new)
    print("현장 도구 쪽 %d개 · 용어 %d개 · 세부공정 %d개 · 바뀐 쪽: %s" % (len(PAGES), NT, NUM["items"], ", ".join(bad) or "없음"))
    if check and bad: sys.exit(1)

if __name__ == "__main__":
    main()
