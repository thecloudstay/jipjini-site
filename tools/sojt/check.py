# -*- coding: utf-8 -*-
"""S-OJT 쪽(sojt/index.html) 검사기 (2026-12-23) — 규칙은 옆의 기준.json, 고치는 절차는 루프.md.
결정적이고 토큰을 쓰지 않는다. 접수 폼은 눌러 보되 전송은 가로채서 막는다(실제로 보내지 않음).

사용: python3 tools/sojt/check.py [--base 주소|파일|폴더] [--out data/sojt_check.json] [--shots 폴더]
  --base 없음      저장소를 로컬 서버로 띄워 sojt/index.html 을 본다
  --base 파일      그 파일을 /sojt/ 자리에 놓고 본다(고친 사본 시험용)
  --base https://… 실제 사이트를 본다
  --freeze-numbers 지금 화면의 숫자를 기준.json 에 다시 굳힌다(대표가 숫자 변경을 승인했을 때만)
실패가 하나라도 있으면 종료 코드 1. 실제 주소를 열지 못했으면 2(통과도 실패도 아님).
"""
import argparse, collections, datetime, functools, hashlib, html as H, http.server, json, os, re, sys, threading, urllib.parse, urllib.request
from html.parser import HTMLParser

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
RULES = os.path.join(HERE, "기준.json")
PAGE = "sojt/index.html"
SHOW = int(os.environ.get("SOJT_SHOW", 12))
VOID = {"meta", "link", "br", "img", "input", "hr", "source", "area", "base", "col", "wbr"}
SEP = "\x01"          # 꼬리표 경계 — 숫자 두 개가 붙어 읽히지 않게
UNIT = r"(?:시간|개월|단계|가지|일|개|곳|명|배|원|만|억|건|회|분|년|평|%)"
NUM = re.compile(r"(?<![A-Za-z])(±?\d[\d,]*(?:\.\d+)?(?:-\d+)*)[\s\x01]*(" + UNIT + r")?")
EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u20E3]")


class Node:
    def __init__(s, tag, attrs, parent):
        s.tag, s.a, s.p, s.kids = tag, dict(attrs), parent, []
    def cls(s): return (s.a.get("class") or "").split()
    def walk(s):
        yield s
        for k in s.kids:
            if isinstance(k, Node): yield from k.walk()
    def find(s, tag=None, cls=None, id=None):
        return [n for n in s.walk() if n is not s and (not tag or n.tag == tag) and (not cls or cls in n.cls()) and (not id or n.a.get("id") == id)]
    def text(s, sep="", skip=()):
        out = []
        for k in s.kids:
            if isinstance(k, str): out.append(k)
            elif k.tag in ("script", "style") or k.a.get("id") in skip: continue
            else: out.append(sep + k.text(sep, skip) + sep if k.tag != "br" else " ")
        return "".join(out)
    def raw(s): return "".join(k for k in s.kids if isinstance(k, str))


class Tree(HTMLParser):
    def __init__(s, src):
        super().__init__(convert_charrefs=True)
        s.root = s.cur = Node("root", [], None); s.feed(src); s.close()
    def handle_starttag(s, t, a):
        n = Node(t, a, s.cur); s.cur.kids.append(n)
        if t not in VOID: s.cur = n
    def handle_startendtag(s, t, a): s.cur.kids.append(Node(t, a, s.cur))
    def handle_endtag(s, t):
        n = s.cur
        while n and n.tag != t: n = n.p
        if n and n.p: s.cur = n.p
    def handle_data(s, d): s.cur.kids.append(d)


def squash(t): return re.sub(r"\s+", " ", t.replace(SEP, "")).strip()
def numbers(t): return [m.group(1).rstrip(",") + ("" if "-" in m.group(1) else m.group(2) or "") for m in NUM.finditer(t)]


def page_parts(src, calc_ids):
    """화면 글을 단원별로 나눈다. 사이트 지도(SITENAV)는 다른 도구가 자동으로 붙이므로 뺀다."""
    body = re.sub(r"<!--SITENAV-->.*?<!--/SITENAV-->", "", src, flags=re.S)
    root = Tree(body).root
    parts = collections.OrderedDict()
    def add(k, t): parts[k] = parts.get(k, "") + SEP + t
    for n in root.find("title"): add("머리글", n.text())
    for n in root.find("meta"):
        if (n.a.get("name") or n.a.get("property") or "") in ("description", "og:title", "og:description"): add("머리글", n.a.get("content", ""))
    def attrs(n): return SEP.join(m.a[k] for m in n.walk() for k in ("aria-label", "placeholder", "alt", "title") if m.a.get(k))
    for n in root.find("header"): add("위 띠", n.text(SEP) + SEP + attrs(n))
    for m in root.find("main"):
        for k in m.kids:
            if isinstance(k, Node): add(k.a.get("id") or ("첫 화면" if k.tag == "div" else "이름 없는 단원"), k.text(SEP, calc_ids) + SEP + attrs(k))
    for n in root.find("footer"): add("바닥글", n.text(SEP))
    scripts = [n.raw() for n in root.find("script") if not n.a.get("src") and n.a.get("type") != "application/ld+json"]
    ld = []
    for n in root.find("script"):
        if n.a.get("type") == "application/ld+json": ld.append(json.loads(n.raw()))
    def strings(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if not k.startswith("@"): yield from strings(v)
        elif isinstance(o, list):
            for v in o: yield from strings(v)
        elif isinstance(o, str) and re.search("[가-힣]", o): yield o
    if ld: add("구조화 자료", SEP.join(strings(ld)))
    # 단추를 눌러야 나오는 글도 화면 글이다
    lits = [a or b for s in scripts for a, b in re.findall(r"'((?:[^'\\\n]|\\.)*)'|\"((?:[^\"\\\n]|\\.)*)\"", re.sub(r"/\*.*?\*/", "", s, flags=re.S))]
    add("눌렀을 때 글", SEP.join(re.sub(r"<[^>]+>", SEP, x) for x in lits if re.search("[가-힣]", x)))
    return body, root, parts, scripts, ld


class Report:
    def __init__(s, rules): s.rules, s.items = rules, []
    def add(s, name, fails, where, ok="이상 없음"):
        fails = [str(f) for f in fails]
        if name not in s.rules["검사별_묻지않고_고침"]: raise SystemExit("기준.json 에 분류가 없는 검사: " + name)
        s.items.append({"이름": name, "통과": not fails, "근거": " / ".join(fails[:SHOW]) + (f" 외 {len(fails)-SHOW}건" if len(fails) > SHOW else "") if fails else ok,
                        "고칠 자리": where, "묻지않고_고침": s.rules["검사별_묻지않고_고침"][name]})


def static(src, R, r):
    calc = tuple(R["숫자"]["계산으로_나오는_자리"])
    body, root, parts, scripts, ld = page_parts(src, calc)
    allow = R["숫자"]["허용"]
    F = PAGE + " "
    new, order = [], []
    for k, t in parts.items():
        got, ref = numbers(t), allow.get(k, [])
        extra = collections.Counter(got) - collections.Counter(ref)
        new += [f"{k}: {x}" for x in extra]
        it = iter(ref)
        if not extra and not all(any(g == x for x in it) for g in got): order.append(f"{k}: {' '.join(got)}")
    r.add("새 숫자 없음", new, F + "(근거 앞의 단원)", f"{sum(len(numbers(t)) for t in parts.values())}개 숫자가 모두 허용 목록 안")
    r.add("숫자 자리 그대로", order, F + "(근거 앞의 단원)", "단원마다 숫자 차례가 기준과 같음")

    alltext = {k: squash(t.replace(SEP, " ")) for k, t in parts.items()}
    arts = [squash(a.find("h4")[0].text()) if a.find("h4") else "(이름 없음)" for a in root.find("article")]
    names = R["사례_업체"]
    bad = [f"사례 제목: {x}" for x in arts if x not in names] + [f"빠짐: {x}" for x in names if x not in arts]
    for k, t in alltext.items():
        bad += [f"{k}: {x}" for x in re.findall(R["업체_이름꼴"], t) if not any(x in n or n in x for n in names)]
    r.add("사례 업체 이름", bad, F + "#cases article h4", "네 곳 그대로: " + ", ".join(arts))

    r.add("이모지 없음", sorted(set(EMOJI.findall(body))), F + "(찾은 글자)")
    css = "\n".join(n.raw() for n in root.find("style")) + "\n" + "\n".join(n.a["style"] for n in root.walk() if n.a.get("style"))
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    r.add("그림자·그라데이션 없음(이 쪽 CSS)", re.findall(r"(?:box-shadow|text-shadow)\s*:\s*(?!none)[^;}]+|drop-shadow\([^)]*\)|[a-z-]*gradient\([^;}]*", css), F + "<style>·style 속성")
    eng = []
    for k, t in alltext.items():
        u = re.sub(r"https?://\S+|[\w.]+@[\w.]+", "", t)
        for w in R["영어_허용"]: u = re.sub(r"(?<![A-Za-z])" + re.escape(w) + r"(?![A-Za-z])", "", u)
        eng += [f"{k}: {x}" for x in re.findall(r"[A-Za-z]{2,}", u)]
    r.add("영어 낱말 없음", eng, F + "(근거 앞의 단원)")
    r.add("금지 낱말 없음", [f"{k}: {w}" for k, t in alltext.items() for w in R["금지_낱말"] if w in t], F + "(근거 앞의 단원)")
    r.add("컨설팅 비용 언급 없음", [f"{k}: {x}" for k, t in alltext.items() for x in re.findall(R["비용_언급꼴"], t)], F + "(근거 앞의 단원)")

    robots = [n.a.get("content") for n in root.find("meta") if n.a.get("name") == "robots"]
    r.add("검색 공개 여부 그대로", [] if robots == [R["검색_표시"]] else [f"지금 {robots}, 기준 {R['검색_표시']}"], F + "meta[name=robots]", R["검색_표시"])

    fr, bad = R["접수_폼"], []
    form = (root.find("form", id=fr["폼"]) or [None])[0]
    if not form: bad.append("폼이 없음")
    else:
        got = [n.a["name"] for n in form.walk() if n.tag in ("input", "textarea", "select") and n.a.get("name")]
        if got != fr["필드"]: bad.append(f"필드 {got}, 기준 {fr['필드']}")
        need = [n.a["name"] for n in form.walk() if n.a.get("name") and "required" in n.a]
        if need != fr["필수"]: bad.append(f"필수 {need}, 기준 {fr['필수']}")
        if not any(p for p in form.find("div", cls="hp") if any(n.a.get("name") == fr["꿀단지"] for n in p.walk())): bad.append("꿀단지 칸이 없음")
        if not any(n.a.get("type") == "checkbox" for n in form.find("input", id=fr["동의"])): bad.append("동의 체크가 없음")
    r.add("접수 폼 칸 그대로", bad, F + "form#f", f"칸 {len(fr['필드'])}개·꿀단지·동의 체크 있음")
    send = [s for s in scripts if fr["구간_표시"] in s]
    h = hashlib.sha256(send[0].replace("\r\n", "\n").strip().encode()).hexdigest() if len(send) == 1 else ""
    bad = [f"전송 구간이 {len(send)}개"] if len(send) != 1 else []
    if send and fr["전송_주소"] not in send[0]: bad.append("전송 주소가 다름")
    if h != fr["전송구간_해시"]: bad.append(f"해시 {h[:12]}, 기준 {fr['전송구간_해시'][:12]}")
    r.add("접수 전송 구간 그대로", bad, F + "form#f 를 보내는 <script>", "해시 " + h[:12])

    ids = {n.a["id"] for n in root.walk() if n.a.get("id")}
    bad = [f"h1 이 {len(root.find('h1'))}개"] if len(root.find("h1")) != 1 else []
    for k in R["단원"]:
        s = root.find("section", id=k)
        if not s: bad.append(f"#{k} 단원 없음")
        elif not (s[0].find("h2") and squash(s[0].find("h2")[0].text())): bad.append(f"#{k} 제목 없음")
    r.add("단원 9개와 제목", bad, F + "section h2", "첫 화면 + " + " ".join(R["단원"]))
    r.add("닻 이동 대상 있음", sorted({n.a["href"] for n in root.find("a") if n.a.get("href", "").startswith("#") and n.a["href"][1:] not in ids}), F + "a[href^='#']")

    shown = [(squash(d.find("summary")[0].text()), squash(d.find("div", cls="fd-body")[0].text())) for d in root.find("details", cls="fd")]
    data = [(q["name"], q["acceptedAnswer"]["text"]) for x in ld if x.get("@type") == "FAQPage" for q in x["mainEntity"]]
    bad = [f"다름: {a[0]}" for a in shown if a not in data] + [f"화면에 없음: {b[0]}" for b in data if b not in shown] + ([] if shown else ["묻고 답하기가 없음"])
    r.add("묻고 답하기 = 구조화 자료", bad, F + "#faq details 와 application/ld+json", f"{len(shown)}개 글이 같음")

    # 그림과 숫자가 어긋나지 않는지
    bad = []
    f = lambda t: float(re.search(r"\d[\d,]*(?:\.\d+)?", t).group().replace(",", ""))
    for q in root.find("div", cls="qd"):
        b = [(f(i.text()), float(re.search(r"--w:([\d.]+)%", i.a.get("style", "")).group(1))) for i in q.find("i")]
        m = max(v for v, _ in b)
        bad += [f"{squash(q.find('span')[0].text())}: 값 {v:g} 막대 {w:g}%" for v, w in b if abs(v / m * 100 - w) > .11]
    for li in [x for d in root.find("div", cls="res2") for u in d.find("ul") for x in u.find("li")]:
        pct, w = f(li.find("small")[0].text()), f(li.find("div", cls="b")[0].find("i")[0].a["style"])
        if pct != w: bad.append(f"{squash(li.find('span')[0].text())}: {pct}% 막대 {w}%")
    r.add("막대 길이 = 숫자", bad, F + "#cases .qd·.bars")
    bad = []
    t = (root.find("table", cls="ab") or [Node("x", [], None)])[0]
    me = [len(td.find("li")) for td in t.find("td") if td.a.get("data-h") == "운휴원"]; co = [len(td.find("li")) for td in t.find("td") if td.a.get("data-h") == "회사"]
    said = [f(b.text()) for s in root.find("div", cls="share") for b in s.find("b")]
    if said != [sum(co), sum(me)]: bad.append(f"막대 위 숫자 {said}, 표의 줄 수 {[sum(co), sum(me)]}")
    if len(root.find("div", cls="boxes")) != 1 or len(root.find("div", cls="boxes")[0].find("i")) != 10: bad.append("접수 자리 칸이 10개가 아님")
    r.add("센 숫자 = 실제 개수", bad, F + "#todo .share·table.ab, #apply .boxes", f"회사 {sum(co)}가지·운휴원 {sum(me)}가지")

    if ROOT and not R.get("_원격"):
        miss = []
        for n in root.walk():
            u = n.a.get("href") if n.tag in ("a", "link") else n.a.get("src")
            if not u or re.match(r"[a-z]+:|#|//", u): continue
            p = os.path.normpath(os.path.join(ROOT, "sojt", urllib.parse.unquote(u.split("?")[0].split("#")[0])))
            if not os.path.exists(os.path.join(p, "index.html") if u.split("?")[0].endswith("/") else p): miss.append(u)
        r.add("이어진 쪽·파일 있음", sorted(set(miss)), F + "href·src")
    return allow


JS_TYPE = r"""(o)=>{const out={small:[],tight:[],over:[],cut:[],deco:[]};const W=document.documentElement.clientWidth;
const vis=e=>{for(let x=e;x;x=x.parentElement){const s=getComputedStyle(x);if(s.display==='none'||s.visibility==='hidden'||x.matches(o.hide))return false}return true};
const nm=e=>{let s=e.tagName.toLowerCase();if(e.id)s+='#'+e.id;else if(e.className&&e.className.split)s+='.'+e.className.trim().split(/\s+/).join('.');const k=e.closest('section[id]');return (k?'#'+k.id+' ':'')+s};
const roots=document.querySelectorAll('body>header,main,body>footer');
const push=(a,v)=>{if(!a.includes(v))a.push(v)};
roots.forEach(R=>{const tw=document.createTreeWalker(R,NodeFilter.SHOW_TEXT);let t;while(t=tw.nextNode()){const s=t.textContent.trim();if(!s)continue;const e=t.parentElement;if(e.closest('script,style')||!vis(e))continue;
 const c=getComputedStyle(e),fs=parseFloat(c.fontSize),min=e.closest(o.aux)?o.auxMin:o.min;if(fs<min-.01)push(out.small,nm(e)+' '+fs+'px「'+s.slice(0,14)+'」');
 const r=document.createRange();r.selectNodeContents(t);const rs=[...r.getClientRects()].filter(b=>b.width>0);
 for(const b of rs)if(b.right>W+1||(b.left<-1&&b.right>-900)){   /* 화면 읽기용으로 멀리 뺀 글은 넘침이 아니다 */let sc=false;for(let x=e;x&&x!==R;x=x.parentElement)if(/auto|scroll/.test(getComputedStyle(x).overflowX))sc=true;if(!sc)push(out.over,nm(e)+' 오른쪽 '+Math.round(b.right)+'/'+W)}
 const lines=new Set(rs.map(b=>Math.round(b.top))).size;if(lines>1&&!e.closest(o.head)){const lh=parseFloat(c.lineHeight)/fs;if(lh<o.lh-.005)push(out.tight,nm(e)+' '+lh.toFixed(2))}
 for(let x=e;x&&x!==R;x=x.parentElement){const y=getComputedStyle(x);if(/hidden|clip/.test(y.overflowX+y.overflowY)){const B=x.getBoundingClientRect();if(rs.some(b=>b.right>B.right+1||b.bottom>B.bottom+3||b.left<B.left-1))push(out.cut,nm(e)+'「'+s.slice(0,14)+'」')}}
 }
 R.querySelectorAll('*').forEach(e=>{if(!vis(e))return;for(const ps of [null,'::before','::after']){const c=getComputedStyle(e,ps);if(ps&&c.content==='none')continue;
  if(/gradient/.test(c.backgroundImage))push(out.deco,nm(e)+' 그라데이션');if(c.textShadow!=='none')push(out.deco,nm(e)+' 글자 그림자');if(/drop-shadow/.test(c.filter))push(out.deco,nm(e)+' 그림자');
  if(c.boxShadow!=='none'&&c.boxShadow.split(/,(?![^(]*\))/).some(s=>{const p=s.replace(/rgba?\([^)]*\)/,'').match(/-?[\d.]+px/g)||[];return parseFloat(p[2]||0)>0}))push(out.deco,nm(e)+' 그림자')}})});
out.sw=document.documentElement.scrollWidth-W;out.bw=document.body.scrollWidth-W;return out}"""


def won(n): return f"{int(n):,}"


def dynamic(url, R, r, shots, allow):
    from playwright.sync_api import sync_playwright
    S, F = R["화면"], PAGE + " "
    calc_ids = tuple(R["숫자"]["계산으로_나오는_자리"])
    host = urllib.parse.urlparse(url).netloc
    errs, bad_res, blocked, ext = [], [], [], set()
    sent, mock = [], {"ok": False}
    with sync_playwright() as p:
        px = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
        opt = {"proxy": {"server": px, "bypass": "localhost,127.0.0.1"}} if px else {}
        try: br = p.chromium.launch(**opt)
        except Exception as e:
            if not os.path.exists("/usr/bin/google-chrome"): raise
            br = p.chromium.launch(executable_path="/usr/bin/google-chrome", **opt)
        cx = br.new_context(viewport={"width": S["폭"][0], "height": 900}, locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block", reduced_motion="reduce")
        def gate(route):
            q = route.request
            if R["접수_폼"]["구간_표시"] in q.url:      # 접수 주소는 어떤 방식이든 밖으로 나가지 않는다
                if q.method == "POST": sent.append({"url": q.url, "body": json.loads(q.post_data or "{}")})
                return route.fulfill(status=200, headers={"access-control-allow-origin": "*", "access-control-allow-headers": "*"}, content_type="application/json", body=json.dumps({"ok": mock["ok"]}))
            if q.method not in ("GET", "HEAD"): blocked.append(q.url); return route.abort()
            route.continue_()
        cx.route("**/*", gate)
        pg = cx.new_page()
        pg.set_default_timeout(8000)
        def on_console(m):
            if m.type != "error": return
            u = (m.location or {}).get("url", "")
            if u in blocked: return
            if u and urllib.parse.urlparse(u).netloc != host and "Failed to load resource" in m.text: ext.add(urllib.parse.urlparse(u).netloc); return
            errs.append(m.text[:160] + (" @" + u if u else ""))
        pg.on("console", on_console); pg.on("pageerror", lambda e: errs.append("스크립트 오류: " + str(e)[:160]))
        pg.on("response", lambda x: bad_res.append(f"{x.status} {x.url}") if x.status >= 400 and urllib.parse.urlparse(x.url).netloc == host else None)
        pg.on("requestfailed", lambda q: ext.add(urllib.parse.urlparse(q.url).netloc) if urllib.parse.urlparse(q.url).netloc != host and q.url not in blocked else None)
        res = pg.goto(url, wait_until="load", timeout=60000)
        pg.evaluate("document.fonts.ready.then(()=>1)")

        # 검사 하나가 멈춰도 나머지는 끝까지 본다
        def step(name, where, fn, ok="이상 없음"):
            try: bad = fn()
            except Exception as e: bad = ["검사 중 멈춤: " + str(e).split("\n")[0][:200]]
            r.add(name, bad, where, ok)

        def live_numbers():
            _, _, parts, _, _ = page_parts("<main>" + pg.inner_html("main") + "</main>", calc_ids)
            return [f"{k}: {x}" for k, t in parts.items() if k != "눌렀을 때 글" for x in collections.Counter(numbers(t)) - collections.Counter(allow.get(k, []))]
        step("그려진 화면에도 새 숫자 없음", F + "main", live_numbers)

        def quick():
            bad, seen = [], [pg.inner_text("#chkTxt")]
            li = pg.locator("#chk>li")
            if li.count() != 4: return [f"문항 {li.count()}개"]
            for i in range(4):
                li.nth(i).locator("button[data-v=y]").click(); seen.append(pg.inner_text("#chkTxt"))
                if i < 3 and pg.locator("#chkGo").is_visible(): bad.append("다 누르기 전에 접수 단추가 보임")
            if len(set(seen)) != 5: bad.append(f"결과 글이 바뀌지 않음: {seen}")
            if not pg.locator("#chkGo").is_visible(): bad.append("모두 예인데 접수 단추가 없음")
            li.nth(1).locator("button[data-v=n]").click(); no = pg.inner_text("#chkTxt")
            if no in seen: bad.append("아니오를 눌러도 결과 글이 같음")
            if li.nth(1).locator("[aria-pressed=true]").count() != 1: bad.append("한 문항에 답이 둘")
            return bad
        step("1분 확인 동작", F + "#chk", quick, "네 문항·예/아니오마다 결과 글이 바뀜")

        def calcs():
            bad, C = [], R["계산기"]
            get = lambda i: squash(pg.inner_text("#" + i))
            for k, c in enumerate([C["기본"]] + C["임의"]):
                P, h, n = c["단가"], c["시간"], c["인원"]
                if k == 0:
                    v = pg.evaluate("['cP','cH','cN'].map(i=>+document.getElementById(i).value)")
                    if v != [P, h, n]: bad.append(f"처음 값 {v}, 기준 {[P, h, n]}")
                else:
                    pg.evaluate("v=>{for(const i in v){const e=document.getElementById(i);e.value=v[i];e.dispatchEvent(new Event('input',{bubbles:true}))}}", {"cP": P, "cH": h, "cN": n})
                one, t = P * h * n, P * h * n * C["배수"]
                want = {"cT": f"약 {won(t // 10000)}만 원" if t >= 10000 else won(t) + "원", "cF": f"{won(P)}원 × {h}시간 × {n}명 × {C['배수']}배", "c1": won(one) + "원", "c3": won(t) + "원", "cHv": f"{h}시간", "cNv": f"{n}명"}
                bad += [f"{P}×{h}×{n}: #{i} 화면 「{get(i)}」 식 「{w}」" for i, w in want.items() if get(i).replace(" ", "") != w.replace(" ", "")]
                if k == 0 and (t != C["기본_합계"] or get("cT").replace(" ", "") != C["기본_표시"].replace(" ", "")): bad.append(f"처음 표시 「{get('cT')}」, 기준 「{C['기본_표시']}」")
            return bad
        step("계산기 식 = 화면", F + "#money 와 calc()", calcs, f"처음 값 + 다른 값 {len(R['계산기']['임의'])}벌 모두 같음")

        def folds():
            bad, d = [], pg.locator("#faq details")
            for i in range(d.count()):
                x = d.nth(i); q = x.locator("summary").inner_text()
                x.locator("summary").click()
                if not x.locator(".fd-body").is_visible(): bad.append("안 펴짐: " + q)
                x.locator("summary").click()
                if x.evaluate("e=>e.open"): bad.append("안 접힘: " + q)
            return bad or ([] if d.count() else ["항목이 없음"])
        step("묻고 답하기 접고 펴기", F + "#faq details", folds)

        def anchors():
            bad = []
            hrefs = pg.evaluate("[...new Set([...document.querySelectorAll('header a[href^=\"#\"],main a[href^=\"#\"]')].map(a=>a.getAttribute('href')))]")
            for h in hrefs:
                pg.evaluate("scrollTo(0,0)")
                a = pg.locator(f"a[href='{h}']:visible").first
                a.click(); pg.wait_for_timeout(150)
                y = pg.evaluate("h=>{const e=document.querySelector(h).querySelector('h2');const b=e.getBoundingClientRect();return [b.top,document.querySelector('header').getBoundingClientRect().bottom,innerHeight]}", h)
                if not (y[1] - 1 <= y[0] < y[2]): bad.append(f"{h}: 제목이 {round(y[0])}px 에 섬")
            return bad
        step("닻을 누르면 그 단원으로", F + "header a, .pipe a", anchors, "모든 닻에서 제목이 화면 안에 보임")

        def form():
            bad, say = [], lambda: pg.inner_text("#msg")
            pg.click("#go"); m0 = say(); pg.fill("[name=company]", "검사용 회사"); pg.click("#go"); m1 = say()
            pg.fill("[name=phone]", "000-0000-0000"); pg.click("#go"); m2 = say()
            if "회사명" not in m0: bad.append(f"회사명이 비었을 때 글: {m0}")
            if "전화" not in m1: bad.append(f"전화가 비었을 때 글: {m1}")
            if "동의" not in m2: bad.append(f"동의가 없을 때 글: {m2}")
            if sent: bad.append("필수값이 비었는데 전송하려 함")
            pg.check("#ok"); mock["ok"] = False; pg.click("#go"); pg.wait_for_function("!document.getElementById('go').disabled")
            if not say(): bad.append("접수 실패 때 안내 글이 없음")
            mock["ok"] = True; pg.click("#go"); pg.wait_for_selector(".done")
            if "접수했습니다" not in pg.inner_text(".done"): bad.append("접수 끝 글이 없음")
            if len(sent) != 2: bad.append(f"가로챈 전송 {len(sent)}번(기준 2번)")
            if sent and (sent[-1]["url"] != R["접수_폼"]["전송_주소"] or sorted(sent[-1]["body"]) != sorted(R["접수_폼"]["필드"])): bad.append(f"보내려던 것이 기준과 다름: {sent[-1]['url']} {sorted(sent[-1]['body'])}")
            return bad
        step("접수 폼 동작(전송은 막음)", F + "form#f", form, "필수값 안내 3가지·실패 안내·끝 글 확인, 실제 전송 0")

        o = {"min": S["본문_최소"], "auxMin": S["보조_최소"], "aux": S["보조_글"], "head": S["제목·큰숫자"], "lh": S["줄간격_최소"], "hide": S["숨긴_것"]}
        got = {k: [] for k in ("over", "small", "tight", "cut", "deco")}
        for w in S["폭"]:
            pg.set_viewport_size({"width": w, "height": 900}); pg.goto(url, wait_until="load", timeout=60000)
            pg.evaluate("document.fonts.ready.then(()=>1)"); pg.wait_for_timeout(300)
            if shots:
                os.makedirs(shots, exist_ok=True); pg.screenshot(path=os.path.join(shots, f"sojt_{w}.png"), full_page=True)
            pg.evaluate("document.querySelectorAll('details').forEach(d=>d.open=true)")
            m = pg.evaluate(JS_TYPE, o)
            if max(m["sw"], m["bw"]) > 0: got["over"].append(f"폭 {w}: {max(m['sw'], m['bw'])}px 넘침")
            for k in got: got[k] += [f"폭 {w}: {x}" for x in m[k]]
        ws = "·".join(map(str, S["폭"]))
        r.add("가로 넘침 없음", got["over"], F + "(근거의 선택자)", f"폭 {ws} 넘침 0")
        r.add("글자 크기", got["small"], F + "(근거의 선택자)", f"본문 {S['본문_최소']}px·보조 {S['보조_최소']}px 이상")
        r.add("줄 간격", got["tight"], F + "(근거의 선택자)", f"두 줄 넘는 글 모두 {S['줄간격_최소']} 이상")
        r.add("글 잘림 없음", got["cut"], F + "(근거의 선택자)")
        r.add("그림자·그라데이션 없음(그려진 화면)", got["deco"], F + "(근거의 선택자), assets/home/*.css")
        r.add("콘솔 오류 없음", sorted(set(errs)), F + "<script>")
        r.add("파일 모두 열림", ([f"쪽 자체 {res.status}"] if res.status >= 400 else []) + sorted(set(bad_res)), F + "href·src")
        br.close()
    return sorted(ext)


def serve(page_file):
    class Q(http.server.SimpleHTTPRequestHandler):
        def log_message(s, *a): pass
        def translate_path(s, path):
            q = urllib.parse.urlparse(path).path
            return page_file if q in ("/sojt/", "/sojt/index.html") else super().translate_path(path)
    sv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Q, directory=ROOT))
    threading.Thread(target=sv.serve_forever, daemon=True).start()
    return sv, f"http://127.0.0.1:{sv.server_port}/sojt/"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=""); ap.add_argument("--out", default=os.path.join(ROOT, "data", "sojt_check.json")); ap.add_argument("--shots", default="")
    ap.add_argument("--freeze-numbers", action="store_true")
    a = ap.parse_args()
    R = json.load(open(RULES, encoding="utf-8"))
    remote = a.base.startswith("http")
    if remote:
        url = a.base
        try: src = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 sojt-check", "Cache-Control": "no-cache"}), timeout=60).read().decode("utf-8")
        except OSError as e: print(f"실제 주소를 열지 못해 검사하지 못했다(통과가 아님): {e}"); return 2
    else:
        f = os.path.abspath(a.base or os.path.join(ROOT, PAGE))
        if os.path.isdir(f): f = next(x for x in (os.path.join(f, PAGE), os.path.join(f, "index.html")) if os.path.exists(x))
        src = open(f, encoding="utf-8").read()
    if a.freeze_numbers:
        parts = page_parts(src, tuple(R["숫자"]["계산으로_나오는_자리"]))[2]
        R["숫자"]["허용"] = {k: numbers(t) for k, t in parts.items()}
        s = json.dumps(R, ensure_ascii=False, indent=1)
        s = re.sub(r"\[\n\s+([^\[\]{}]*?)\n\s+\]", lambda m: "[" + re.sub(r",\n\s+", ", ", m.group(1)) + "]", s)
        open(RULES, "w", encoding="utf-8").write(s + "\n"); print("숫자를 다시 굳힘"); return 0
    R["_원격"] = remote
    r, notes, sv = Report(R), [], None
    allow = static(src, R, r)
    try: import playwright.sync_api; has = True
    except ImportError: has = False; notes.append("playwright 가 없어 정적 검사만 했다. 동작·화면 검사는 하지 않았다")
    if has:
        if not remote: sv, url = serve(f)
        ext = dynamic(url, R, r, a.shots, allow)
        if ext: notes.append("바깥 파일을 못 받음(판정에서 뺌, 글꼴이면 화면 폭이 실제와 조금 다를 수 있음): " + ", ".join(ext))
        if sv: sv.shutdown()
    bad = [x for x in r.items if not x["통과"]]
    out = {"본 곳": a.base if remote else "로컬 " + PAGE if not a.base else "사본", "때": datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).strftime("%Y-%m-%d %H:%M"),
           "동작검사": has, "검사": len(r.items), "실패": len(bad), "알림": notes, "항목": r.items}
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    json.dump(out, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"검사 {out['검사']} · 통과 {out['검사'] - out['실패']} · 실패 {out['실패']}")
    for x in bad: print(f"  실패 [{'고침' if x['묻지않고_고침'] else '대표 확인'}] {x['이름']}: {x['근거']}  → {x['고칠 자리']}")
    for n in notes: print("  알림", n)
    return 1 if bad else 0


if __name__ == "__main__": sys.exit(main())
