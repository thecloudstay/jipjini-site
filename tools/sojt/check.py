# -*- coding: utf-8 -*-
"""S-OJT 쪽(sojt/index.html) 검사기 — 규칙은 옆의 기준.json, 고치는 절차는 루프.md, 검사기를 검사하는 것은 깨뜨리기.py.
결정적이고 토큰을 쓰지 않는다. 접수 폼은 눌러 보되 전송은 가로채 막는다. 허용한 곳(글꼴·같은 주소·접수 함수) 밖으로 나가는 요청은 막고 실패로 센다.

사용: python3 tools/sojt/check.py [--base 주소|파일|폴더] [--root 저장소] [--rules 기준.json] [--out 결과.json] [--slot 저장소|실제\\ 주소] [--shots 폴더]
  --base 없음      저장소를 로컬 서버로 띄워 sojt/index.html 을 본다
  --base 파일      그 파일을 /sojt/ 자리에 놓고 본다(고친 사본 시험용)
  --base https://… 실제 사이트를 본다. 저장소 파일과 글자까지 같은지, 접수 함수가 살아 있는지(읽기 요청만)도 본다
  --wait 초        실제 사이트가 저장소와 같아질 때까지 기다리는 시간(배포가 늦을 수 있어서)
  --numbers        지금 쪽의 숫자를 기준에 넣을 꼴로 찍는다. 기준 파일은 고치지 않는다. 출처 칸이 빈 숫자는 검사에서 실패한다
종료 코드: 0 모두 통과 · 1 실패 있음 · 2 판정 없음(열지 못함, 화면 도구 없음, 검사가 다 돌지 않음). 2 는 통과가 아니다.
"""
import argparse, collections, datetime, functools, hashlib, http.server, json, os, re, subprocess, sys, tempfile, threading, time, urllib.parse, urllib.request
from html.parser import HTMLParser

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
PAGE = "sojt/index.html"
SHOW = int(os.environ.get("SOJT_SHOW", 12))
KST = datetime.timezone(datetime.timedelta(hours=9))
VOID = {"meta", "link", "br", "img", "input", "hr", "source", "area", "base", "col", "wbr"}
SEP = "\x01"          # 꼬리표 경계 — 숫자 두 개가 붙어 읽히지 않게
UNIT = r"(?:시간|개월|단계|가지|일|개|곳|명|배|원|만|억|건|회|분|년|평|%)"
HANSU = r"(?<![가-힣])(?:한|두|세|네|다섯|여섯|일곱|여덟|아홉|열|스무|서른|마흔|쉰|수십|수백|몇)[\s\x01]?(?:곳|가지|개|배|명|번|달|해|주|단계|시간|건|분|유형|업체|회사)|절반|반값|갑절|곱절|열흘|보름|일주일|[일이삼사오육칠팔구십백천만]{1,5}\s?(?:퍼센트|프로(?![가-힣])|분의)"
NUM = re.compile(r"(?<![A-Za-z])(±?\d[\d,]*(?:\.\d+)?(?:-\d+)*)[\s\x01]*(" + UNIT + r")?|(" + HANSU + ")")
EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u20E3\u2100-\u214F\u2300-\u23FF\u2460-\u25FF]")
REMOTE_ONLY = ("저장소와 같음", "접수 함수 살아 있음")
STATES = ("확인", "대표 자료", "미확인", "차례·예시")


class Node:
    def __init__(s, tag, attrs, parent):
        s.tag, s.a, s.p, s.kids = tag, {k: v or "" for k, v in attrs}, parent, []
    def cls(s): return s.a.get("class", "").split()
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
def flat(t): return re.sub(r"\s+", "", t.replace(SEP, ""))
def numbers(t):
    return [flat(m.group(3)) if m.group(3) else m.group(1).rstrip(",") + ("" if "-" in m.group(1) else m.group(2) or "") for m in NUM.finditer(t)]


BLOCK = {"li", "tr", "p", "h1", "h2", "h3", "h4", "h5", "h6", "summary", "label", "button", "a"}
def units(n, skip):
    """단원을 「한 덩이로 읽는 글」로 나눈다. 숫자마다 이 덩이를 함께 굳혀, 숫자는 그대로 두고 옆 낱말만 바꾸는 일을 잡는다."""
    if n.tag in ("script", "style"): return []
    solid = n.tag in BLOCK or {"qd", "share", "ctl"} & set(n.cls()) or (n.p and (n.p.tag == "dl" or "three" in n.p.cls())) or any(isinstance(k, str) and k.strip() for k in n.kids)
    if solid: out = [n.text(SEP, skip)] if n.a.get("id") not in skip else []
    else: out = [u for k in n.kids if isinstance(k, Node) for u in units(k, skip)]
    return [u for u in out if u.replace(SEP, "").strip()]


def page_parts(src, calc_ids):
    root = Tree(src).root
    parts = collections.OrderedDict()
    def add(k, us): parts.setdefault(k, []).extend(u for u in us if u.replace(SEP, "").strip())
    def attrs(n): return [m.a[k] for m in n.walk() for k in ("aria-label", "placeholder", "alt", "title", "label") if m.a.get(k)] + [m.a["value"] for m in n.walk() if m.tag == "input" and m.a.get("type") in ("button", "submit", "reset") and m.a.get("value")]
    for n in root.find("title"): add("머리글", [n.text()])
    for n in root.find("meta"):
        if re.search("[가-힣]", n.a.get("content", "")): add("머리글", [n.a["content"]])
    seen = []
    for n in root.find("header"): add("위 띠", units(n, calc_ids) + attrs(n)); seen.append(n)
    for m in root.find("main"):
        seen.append(m)
        for k in m.kids:
            if isinstance(k, Node): add(k.a.get("id") or ("첫 화면" if k.tag == "div" else "이름 없는 단원"), units(k, calc_ids) + attrs(k))
            elif k.strip(): add("이름 없는 단원", [k])
    for n in root.find("footer"): add("바닥글", units(n, calc_ids) + attrs(n)); seen.append(n)
    # 머리띠·본문·바닥글 밖에 놓인 글도 화면 글이다(사이트 지도 같은 것이 여기에 붙는다)
    def outside(n):
        for k in n.kids:
            if isinstance(k, str):
                if n.tag in ("body", "html", "root") and k.strip(): yield k
            elif k in seen or k.tag in ("script", "style", "head"): continue
            elif k.tag in ("html", "body"): yield from outside(k)
            elif any(x in seen for x in k.walk()): yield from outside(k)
            else: yield from units(k, calc_ids) + attrs(k)
    out = list(outside(root))
    if out: add("단원 밖", out)
    inline = [n for n in root.find("script") if not n.a.get("src") and n.a.get("type") != "application/ld+json"]
    scripts = [n.raw() for n in inline]
    ld = [json.loads(n.raw()) for n in root.find("script") if n.a.get("type") == "application/ld+json"]
    def strings(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if not k.startswith("@"): yield from strings(v)
        elif isinstance(o, list):
            for v in o: yield from strings(v)
        elif isinstance(o, (int, float)) and not isinstance(o, bool): yield str(o)
        elif isinstance(o, str) and re.search(r"[가-힣]|\d", o): yield o
    if ld: add("구조화 자료", list(strings(ld)))
    # 단추를 눌러야 나오는 글도 화면 글이다
    lits = [a or b for s in scripts for a, b in re.findall(r"'((?:[^'\\\n]|\\.)*)'|\"((?:[^\"\\\n]|\\.)*)\"", re.sub(r"/\*.*?\*/", "", s, flags=re.S))]
    add("눌렀을 때 글", [re.sub(r"<[^>]+>", SEP, x) for x in lits if re.search("[가-힣]", x)])
    return root, parts, scripts, ld


def listed(parts): return {k: [(v, squash(u.replace(SEP, " "))) for u in us for v in numbers(u)] for k, us in parts.items()}


class Report:
    def __init__(s, rules): s.rules, s.items = rules, []
    def add(s, name, fails, where, ok="이상 없음", n=None):
        fails = [str(f) for f in fails]
        if n == 0: fails.append("볼 대상이 0개다(없는 것을 통과로 세지 않는다)")
        if name not in s.rules["검사별_묻지않고_고침"]: raise SystemExit("기준.json 에 분류가 없는 검사: " + name)
        s.items.append({"이름": name, "통과": not fails, "근거": " / ".join(fails[:SHOW]) + (f" 외 {len(fails)-SHOW}건" if len(fails) > SHOW else "") if fails else ok,
                        "고칠 자리": where, "묻지않고_고침": s.rules["검사별_묻지않고_고침"][name]})
    def step(s, name, where, fn, ok="이상 없음"):
        """검사 하나가 멈춰도 나머지는 끝까지 보고, 멈춘 것은 실패로 적는다. fn 은 실패 목록이나 (실패 목록, 대상 수)를 준다."""
        try: x = fn()
        except Exception as e: x = [f"검사 중 멈춤: {type(e).__name__} " + str(e).split("\n")[0][:200]]
        bad, n = x if isinstance(x, tuple) else (x, None)
        s.add(name, bad, where, ok, n)


def static(src, R, r, root_dir, remote=False):
    F = PAGE + " "
    calc = tuple(R["숫자"]["계산으로_나오는_자리"])
    root, parts, scripts, ld = page_parts(src, calc)
    allow, srcs = R["숫자"]["허용"], R["숫자"]["출처"]
    got = listed(parts)
    year = datetime.datetime.now(KST).year
    def val(k, v): return "올해" if k == "바닥글" and re.fullmatch(r"\d{4}", v) and 2026 <= int(v) <= year + R.get("_시험_해", 0) else v
    have = {k: [(val(k, v), t) for v, t in x] for k, x in got.items()}
    ref = {k: [(e["값"], e["글"]) for e in x] for k, x in allow.items()}
    keys = list(dict.fromkeys(list(have) + list(ref)))
    C = collections.Counter
    vals = lambda d, k: [v for v, _ in d.get(k, [])]
    total = sum(map(len, have.values()))
    r.step("새 숫자 없음", F + "(근거 앞의 단원)", lambda: ([f"{k}: {x}" for k in keys for x in C(vals(have, k)) - C(vals(ref, k))], total), f"{total}개 숫자가 모두 허용 목록 안")
    r.step("없어진 숫자 없음", F + "(근거 앞의 단원)", lambda: ([f"{k}: {x}" for k in keys for x in C(vals(ref, k)) - C(vals(have, k))], total))
    r.step("숫자 자리 그대로", F + "(근거 앞의 단원)", lambda: ([f"{k}: {' '.join(vals(have, k))}" for k in keys if C(vals(have, k)) == C(vals(ref, k)) and vals(have, k) != vals(ref, k)], total), "단원마다 숫자 차례가 기준과 같음")
    def beside():
        bad = []
        for k in keys:
            fix = lambda t: re.sub(r"20\d\d", "올해", flat(t)) if k == "바닥글" else flat(t)
            a, b = C((v, fix(t)) for v, t in have.get(k, [])), C((v, fix(t)) for v, t in ref.get(k, []))
            bad += [f"{k}: {v}「{t[:40]}」" for v, t in a - b]
        return bad, total
    r.step("숫자 옆 글 그대로", F + "(근거 앞의 단원)", beside, "숫자마다 같은 덩이의 글이 기준과 같음")
    def sources():
        bad = [f"{i}: 상태 「{s.get('상태')}」" for i, s in srcs.items() if s.get("상태") not in STATES] + [f"{i}: 주소 없음" for i, s in srcs.items() if s.get("상태") == "확인" and not s.get("주소", "").startswith("http")]
        bad += [f"{i}: 확인한 날 없음" for i, s in srcs.items() if s.get("상태") == "확인" and not s.get("확인한 날")]
        return bad + [f"{k}: {e['값']}" for k, x in allow.items() for e in x if e.get("출처") not in srcs] + ([] if R["계산기"].get("출처") in srcs else ["계산기 기본값"]), sum(map(len, allow.values()))
    r.step("숫자마다 출처 있음", "tools/sojt/기준.json 숫자", sources, "출처 칸이 모두 채워짐")

    alltext = {k: " ".join(squash(u.replace(SEP, " ")) for u in us) for k, us in parts.items()}
    every = flat("".join(alltext.values()))
    size = len(flat("".join(v for k, v in alltext.items() if k in R["단원"] or k == "첫 화면")))
    size = 0 if size < R["본문_최소_글자"] else size       # 빈 쪽은 「나쁜 것이 없음」으로 통과하지 못한다
    r.step("꼭 있는 문장", F + "본문·접수 폼·눌렀을 때 글", lambda: ([x for x in R["꼭_있는_문장"] + list(R["확인_결과글"].values()) if flat(x) not in every], len(R["꼭_있는_문장"])), f"{len(R['꼭_있는_문장'])}개 문장이 그대로 있음")
    r.step("약속 표현 없음", F + "(근거 앞의 단원)", lambda: ([f"{k}: {m.group()}" for k, t in alltext.items() for m in re.finditer(R["약속_표현꼴"], t)], size))
    r.step("단원 밖의 글 없음", F + "<body> 바로 아래", lambda: [squash(x)[:40] for x in parts.get("단원 밖", [])], "머리띠·본문·바닥글 밖에 글이 없음")

    def cases():
        arts = [squash(a.find("h4")[0].text()) if a.find("h4") else "(이름 없음)" for a in root.find("article")]
        names = R["사례_업체"]; bad = [] if arts == names else [f"사례 제목 {arts}, 기준 {names}"]
        for k, t in alltext.items():
            bad += [f"{k}: {m.group()}" for m in re.finditer(R["업체_이름꼴"], t) if m.group() not in R["업체_아닌_낱말"] and not any(m.group().startswith(n) or m.group() in n for n in names + R["우리_이름"])]
        return bad, len(arts)
    r.step("사례 업체 이름", F + "#cases article h4", cases, "네 곳의 이름과 차례 그대로")

    whole = src + "".join(alltext.values())
    r.step("이모지 없음", F + "(찾은 글자)", lambda: (sorted(set(EMOJI.findall(re.sub(r"<!--.*?-->|/\*.*?\*/", "", whole, flags=re.S)))), size))
    css = "\n".join(n.raw() for n in root.find("style")) + "\n" + "\n".join(n.a["style"] for n in root.walk() if n.a.get("style"))
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    r.step("그림자·그라데이션 없음(이 쪽 CSS)", F + "<style>·style 속성", lambda: (re.findall(r"(?:box-shadow|text-shadow)\s*:\s*(?!none)[^;}]+|drop-shadow\([^)]*\)|[a-z-]*gradient\([^;}]*", css), len(css)))
    def english():
        bad = []
        for k, t in alltext.items():
            u = re.sub(r"https?://\S+|[\w.]+@[\w.]+", "", t)
            for w in R["영어_허용"]: u = re.sub(r"(?<![A-Za-z])" + re.escape(w) + r"(?![A-Za-z])", "", u)
            bad += [f"{k}: {x}" for x in re.findall(r"[A-Za-z\uFF21-\uFF3A\uFF41-\uFF5A]+", u)]
        return bad, size
    r.step("영어 낱말 없음", F + "(근거 앞의 단원)", english)
    r.step("금지 낱말 없음", F + "(근거 앞의 단원)", lambda: ([f"{k}: {w}" for k, t in alltext.items() for w in R["금지_낱말"] if w in t], size))
    def cost():
        ok = [flat(x) for x in R["비용_허용_문장"]]
        return [f"{k}: {m.group()}" for k, us in parts.items() for u in us if flat(u) not in ok for m in re.finditer(R["비용_언급꼴"], squash(u.replace(SEP, " ")))], size
    r.step("컨설팅 비용 언급 없음", F + "(근거 앞의 단원)", cost)

    def robots():
        now = [n.a.get("content") for n in root.find("meta") if n.a.get("name") == "robots"]
        bad = [] if now == [R["검색_표시"]] else [f"지금 {now}, 기준 {R['검색_표시']}"]
        p = os.path.join(root_dir, "robots.txt")
        n = len(re.findall(r"(?m)^Disallow: /sojt/\s*$", open(p, encoding="utf-8").read())) if os.path.exists(p) else 0
        return bad + ([] if n >= R["로봇_막음_줄"] else [f"robots.txt 의 /sojt/ 막음 {n}줄, 기준 {R['로봇_막음_줄']}줄"])
    r.step("검색 공개 여부 그대로", F + "meta[name=robots], robots.txt", robots, R["검색_표시"])
    def head():
        now = {"title": squash(root.find("title")[0].text())}
        now.update({n.a.get("name") or n.a.get("property"): n.a.get("content") for n in root.find("meta") if n.a.get("name") or n.a.get("property")})
        now.update({"canonical": n.a.get("href") for n in root.find("link") if n.a.get("rel") == "canonical"})
        now = {k: v for k, v in now.items() if k not in ("viewport", "theme-color", "robots")}
        return [f"{k}: {str(now.get(k))[:50]}" for k in sorted(set(now) | set(R["머리_정보"])) if now.get(k) != R["머리_정보"].get(k)]
    r.step("검색에 보이는 글·대표 주소 그대로", F + "<head>", head, "제목·설명·대표 주소가 기준과 같음")

    fr = R["접수_폼"]
    form = (root.find("form", id=fr["폼"]) or [None])[0]
    def fields():
        if not form: return ["폼이 없음"]
        bad = []; named = [n for n in form.walk() if n.tag in ("input", "textarea", "select", "button") and n.a.get("name")]
        if [n.a["name"] for n in named] != fr["필드"]: bad.append(f"필드 {[n.a['name'] for n in named]}, 기준 {fr['필드']}")
        need = [n.a["name"] for n in named if "required" in n.a]
        if need != fr["필수"]: bad.append(f"필수 {need}, 기준 {fr['필수']}")
        if not any(any(n.a.get("name") == fr["꿀단지"] for n in p.walk()) for p in form.find("div", cls="hp")): bad.append("꿀단지 칸이 없음")
        ok = [n for n in form.find("input", id=fr["동의"]) if n.a.get("type") == "checkbox"]
        if not ok: bad.append("동의 체크가 없음")
        elif "checked" in ok[0].a: bad.append("동의가 미리 눌려 있음")
        for n in named:
            p = n
            while p and p.tag != "label": p = p.p
            t = squash("".join(k for k in p.kids if isinstance(k, str))) if p else ""
            if t != fr["이름표"][n.a["name"]]: bad.append(f"{n.a['name']} 칸의 이름표 「{t}」")
        agree = flat(form.find("label", cls="agree")[0].text())
        bad += [f"동의 글에 「{t}」가 없음" for k, t in fr["이름표"].items() if k != fr["꿀단지"] and flat(t) not in agree]
        if form.a.get("action") or form.a.get("target"): bad.append("폼에 다른 보낼 곳이 적힘")
        return bad
    r.step("접수 폼 칸 그대로", F + "form#f", fields, f"칸 {len(fr['필드'])}개·이름표·꿀단지·동의 체크, 동의 글의 항목 = 보내는 칸")
    def send():
        s = [x for x in scripts if fr["구간_표시"] in x]
        if len(s) != 1: return [f"전송 구간이 {len(s)}개"]
        h = hashlib.sha256(s[0].replace("\r\n", "\n").strip().encode()).hexdigest()
        return ([] if fr["전송_주소"] in s[0] else ["전송 주소가 다름"]) + ([] if h == fr["전송구간_해시"] else [f"해시 {h[:12]}, 기준 {fr['전송구간_해시'][:12]}"])
    r.step("접수 전송 구간 그대로", F + "form#f 를 보내는 <script>", send, "해시 " + fr["전송구간_해시"][:12])
    def files():
        X, bad = R["바깥_파일"], []
        q = lambda u: u.split("?")[0] if not re.match(r"(?:[a-z]+:)?//", u) else u
        for what, now in (("스크립트", [n.a["src"] for n in root.find("script") if n.a.get("src")]), ("양식", [q(n.a.get("href", "")) for n in root.find("link") if "stylesheet" in n.a.get("rel", "") or n.a.get("as")]),
                          ("바깥_연결", sorted({n.a["href"] for n in root.find("a") if re.match(r"(?:[a-z]+:)?//|mailto:|javascript:|data:", n.a.get("href", ""))}))):
            if now != X[what]: bad.append(f"{what} {now}, 기준 {X[what]}")
        if len(scripts) != X["안쪽_스크립트_수"]: bad.append(f"안쪽 스크립트 {len(scripts)}개, 기준 {X['안쪽_스크립트_수']}개")
        bad += [f"쓰지 않는 꼬리표 <{n.tag}>" for n in root.walk() if n.tag in ("iframe", "object", "embed", "base", "frame", "portal", "svg", "picture", "canvas", "video", "audio", "marquee")]
        # 그림은 기준의 내려받기 표에 지문이 있는 sojt/files 안 사진만, 정해진 꼴 그대로 (2026-12-27)
        for g in re.findall(r"<(?:img|image)\b[^>]*>?", src, re.I):
            m = re.fullmatch(r'<img src="(files/[\w-]+\.jpg)" alt="[^"<>]*[가-힣][^"<>]*" width="\d+" height="\d+" loading="lazy">', g)
            if not m or m.group(1) not in X.get("내려받기", {}): bad.append(f"허용하지 않은 그림 {g[:60]}")
        bad += [f"<{n.tag} {k}>" for n in root.walk() for k in n.a if k in ("background", "poster", "srcset") or n.tag == "input" and k == "type" and n.a[k].lower() == "image"]
        bad += [f"<{n.tag} {k}>" for n in root.walk() for k in n.a if k.startswith("on") or k in ("ping", "srcdoc", "formaction")] + [f"meta {n.a['http-equiv']}" for n in root.find("meta") if n.a.get("http-equiv")]
        bad += ["CSS 안 주소 " + x[:60] for x in re.findall(r"url\([^)]*\)|image-set\([^)]*\)|@import[^;]*", css)]
        for s in scripts: bad += ["스크립트의 " + x for x in re.findall(r"sendBeacon|WebSocket|EventSource|RTCPeer\w*|XMLHttpRequest|\bimport\s*\(|\beval\s*\(|new\s+Function|document\.write|\batob\b|fromCharCode|new\s+Image|createElement|insertAdjacent\w+", s)]
        if sum(len(re.findall(r"\bfetch\s*\(", s)) for s in scripts) != 1: bad.append("보내는 명령이 한 개가 아님")
        return bad
    r.step("불러오는 파일·스크립트 그대로", F + "<script>·<link>·<style>", files, "허용한 양식 파일과 안쪽 스크립트뿐")
    def tels():
        a = [n for n in root.find("a") if n.a.get("href", "").startswith("tel:")]
        return [f"{n.a['href']} 「{squash(n.text())}」" for n in a if not re.sub(r"\D", "", n.a["href"]) == re.sub(r"\D", "", n.text()) == re.sub(r"\D", "", R["전화"])], len(a)
    r.step("전화 연결 = 화면 번호", F + "a[href^=tel]", tels, R["전화"])

    ids = [n.a["id"] for n in root.walk() if n.a.get("id")]
    def sections():
        bad = [f"h1 이 {len(root.find('h1'))}개"] if len(root.find("h1")) != 1 else []
        now = [n.a.get("id") for n in root.find("section")]
        if now != R["단원"]: bad.append(f"단원 차례 {now}, 기준 {R['단원']}")
        for s in root.find("section"):
            if not (s.find("h2") and squash(s.find("h2")[0].text())): bad.append(f"#{s.a.get('id')} 제목 없음")
        return bad + [f"같은 이름표 #{x}" for x, n in C(ids).items() if n > 1]
    r.step("단원 9개와 제목", F + "section h2", sections, "첫 화면 + " + " ".join(R["단원"]))
    def hashes():
        a = [n.a["href"] for n in root.find("a") if n.a.get("href", "").startswith("#")]
        return sorted({h for h in a if h[1:] not in ids}), len(a)
    r.step("닻 이동 대상 있음", F + "a[href^='#']", hashes)

    def faq():
        if [x.get("@type") for x in ld] != ["FAQPage"]: return [f"구조화 자료 {[x.get('@type') for x in ld]}, 기준 묻고 답하기 하나"]
        shown = [(squash(d.find("summary")[0].text()), squash(d.find("div", cls="fd-body")[0].text())) for d in root.find("details", cls="fd")]
        data = [(q["name"], q["acceptedAnswer"]["text"]) for q in ld[0]["mainEntity"]]
        extra = set(ld[0]) - {"@context", "@type", "inLanguage", "mainEntity"}
        return [f"다름: {a[0]}" for a in shown if a not in data] + [f"화면에 없음: {b[0]}" for b in data if b not in shown] + [f"구조화 자료에 더 든 것: {x}" for x in extra], len(shown)
    r.step("묻고 답하기 = 구조화 자료", F + "#faq details 와 application/ld+json", faq, "화면 글과 구조화 자료가 같음")

    f = lambda t: float(re.search(r"\d[\d,]*(?:\.\d+)?", t).group().replace(",", ""))
    def bars():
        bad, qs = [], root.find("div", cls="qd")
        for q in qs:
            name, b = squash(q.find("span")[0].text()), []
            for i in q.find("i"):
                w = re.search(r"--w:([\d.]+)%", i.a.get("style", "")); t = squash(i.text())
                if not w: bad.append(f"{name}: 「{t}」 막대에 길이가 없음"); continue
                b.append((f(t), float(w.group(1))))
                want = "전" if "o" in i.cls() else "목표" if "t" in i.cls() else "뒤"
                if not t.startswith(want + " "): bad.append(f"{name}: 「{t}」 는 막대 모양이 「{want}」")
            m = max([v for v, _ in b] or [1])
            bad += [f"{name}: 값 {v:g} 막대 {w:g}%" for v, w in b if abs(v / m * 100 - w) > .11]
        lis = [x for d in root.find("div", cls="res2") for u in d.find("ul") for x in u.find("li")]
        whole = f(root.find("dl", cls="pk")[0].find("dd")[1].text())
        for li in lis:
            name, sm = squash(li.find("span")[0].text()), li.find("small")
            if not sm: bad.append(f"{name}: 비율 글이 없음"); continue
            pct, w, n = f(sm[0].text()), f(li.find("div", cls="b")[0].find("i")[0].a["style"]), f(li.find("b")[0].text())
            if pct != w: bad.append(f"{name}: {pct}% 막대 {w}%")
            if abs(n / whole * 100 - pct) > .1: bad.append(f"{name}: {n:g} ÷ {whole:g} 과 {pct}% 가 다름")
        return bad, min(len(qs), len(lis))
    r.step("막대 길이 = 숫자", F + "#cases .qd·.bars", bars, "길이·전/뒤/목표 표시·비율이 숫자와 맞음")
    def counts():
        t = root.find("table", cls="ab")[0]
        n = lambda who: sum(len(td.find("li")) for td in t.find("td") if td.a.get("data-h") == who)
        said = [f(b.text()) for s in root.find("div", cls="share") for b in s.find("b")]
        flex = [f(i.a["style"]) for s in root.find("div", cls="share") for i in s.find("i")]
        real = [n("회사"), n("강사")]
        bad = [f"{w} {x}, 표의 줄 수 {real}" for w, x in (("막대 위 숫자", said), ("막대 길이", flex)) if x != real]
        wk = [[int(x) for x in re.findall(r"(\d+)시간", td.text())] for td in root.find("table", cls="wk")[0].find("td")]
        for k, who in ((0, "강사"), (1, "사내강사")):
            col = [sum(x) for x in wk[k::2]]
            if sum(col[:-1]) != col[-1]: bad.append(f"시간표 {who} 합계 {col[-1]}, 날마다 더하면 {sum(col[:-1])}")
        T = root.find("table", cls="wk")[0]
        if [h.text().strip() for h in T.find("thead")[0].find("th")] != ["요일", "강사 박찬영", "사내강사"]: bad.append("시간표 머리칸이 다름")
        for td in T.find("td"):
            h, w = re.search(r"(\d+)시간", td.text()), [f(i.a.get("style", "").replace("--w", "")) for i in td.find("i")]
            if w and (not h or w != [int(h[1]) * 100 / 8]): bad.append(f"시간표 막대 {w}, 글 {td.text()}")
        if sum(sum(x) for x in wk[-2:]) != R["계산기"]["기본"]["시간"]: bad.append("시간표 합계가 계산기의 훈련 시간과 다름")
        b = root.find("div", cls="boxes")
        m = re.search(r"(\d+)곳 중 (\d+)곳이 찼습니다.*?남은 자리는 (\d+)곳", root.find("div", cls="seats")[0].text(), re.S) if len(b) == 1 else None
        if not m: return bad + ["접수 자리 칸이나 「몇 곳 중 몇 곳」 문장이 없음"]
        box, want = b[0].find("i"), [int(x) for x in m.groups()]
        got = [len(box), sum("on" in i.a.get("class", "").split() for i in box)]; got.append(got[0] - got[1])
        return bad + ([] if got == want else [f"자리 칸(전체·찬 것·남은 것) {got}, 문장 {want}"])
    r.step("센 숫자 = 실제 개수", F + "#todo .share·table.ab, #apply .boxes", counts, "나눔 막대와 자리 칸이 실제 개수와 같음")

    def links():
        us = sorted({u for n in root.walk() for u in [n.a.get("href") if n.tag in ("a", "link") else n.a.get("src")] if u and not re.match(r"[a-z]+:|#|//", u)}); bad = []
        for u in us:
            if remote:
                try: urllib.request.urlopen(urllib.request.Request(urllib.parse.urljoin(remote, u), headers=UA), timeout=30).read(1)
                except OSError as e: bad.append(f"{u} {e}")
            else:
                p = os.path.normpath(os.path.join(root_dir, "sojt", urllib.parse.unquote(u.split("?")[0].split("#")[0])))
                if not os.path.exists(os.path.join(p, "index.html") if u.split("?")[0].endswith("/") else p): bad.append(u)
        if not remote:
            want = R["바깥_파일"].get("내려받기", {})
            now = {u: hashlib.sha256(open(os.path.join(root_dir, "sojt", u), "rb").read()).hexdigest() for u in us if u.startswith("files/") and u not in bad}
            bad += [f"{u} 내용이 기준과 다름" for u in now if now[u] != want.get(u)] + [f"{u} 내려받기 자리가 없어짐" for u in want if u not in now]
        return bad, len(us)
    r.step("이어진 쪽·파일 있음", F + "href·src", links)


JS_LOOK = r"""(o)=>{const out={small:[],tight:[],over:[],cut:[],deco:[],dim:[],lap:[],must:[],fake:[],cover:[]};const W=document.documentElement.clientWidth;
const vis=e=>{for(let x=e;x;x=x.parentElement){const s=getComputedStyle(x);if(s.display==='none'||s.visibility!=='visible'||x.matches(o.hide))return false}return true};
const nm=e=>{let s=e.tagName.toLowerCase();if(e.id)s+='#'+e.id;else if(e.className&&e.className.split)s+='.'+e.className.trim().split(/\s+/).join('.');const k=e.closest('section[id]');return (k?'#'+k.id+' ':'')+s};
const push=(a,v)=>{if(!a.includes(v))a.push(v)};
const rgb=c=>{const m=c.match(/^rgba?\(([^)]*)\)$/);if(!m)return null;const p=m[1].split(/[ ,\/]+/).map(Number);return [p[0],p[1],p[2],p.length>3?p[3]:1]};
const mix=(a,b)=>[0,1,2].map(i=>a[i]*a[3]+b[i]*(1-a[3])).concat(1);
const lum=c=>{const f=c.slice(0,3).map(v=>{v/=255;return v<=.03928?v/12.92:((v+.055)/1.055)**2.4});return .2126*f[0]+.7152*f[1]+.0722*f[2]};
const back=e=>{const s=[];for(let x=e;x;x=x.parentElement){const c=rgb(getComputedStyle(x).backgroundColor);if(!c)return null;if(c[3]>0){s.push(c);if(c[3]===1)break}}let b=[255,255,255,1];while(s.length)b=mix(s.pop(),b);return b};
const seen=e=>{let op=1,sc=1;for(let x=e;x;x=x.parentElement){const s=getComputedStyle(x);op*=+s.opacity;const f=s.filter.match(/opacity\(([\d.]+)(%?)\)/);if(f)op*=f[1]/(f[2]?100:1);if(/blur/.test(s.filter))op=0;if(s.clipPath!=='none')op=0;const m=s.transform.match(/^matrix\(([^)]*)\)/);if(m){const p=m[1].split(',').map(Number);sc*=Math.min(Math.hypot(p[0],p[1]),Math.hypot(p[2],p[3]))}else if(s.transform!=='none')sc=0;if(s.scale!=='none')sc*=parseFloat(s.scale);}return [op,sc*(e.currentCSSZoom||1)]};
const boxes=[];
[...document.body.children].filter(e=>!/^(SCRIPT|STYLE)$/.test(e.tagName)).forEach(R=>{const tw=document.createTreeWalker(R,NodeFilter.SHOW_TEXT);let t;while(t=tw.nextNode()){const s=t.textContent.trim();if(!s)continue;const e=t.parentElement;if(e.closest('script,style')||!vis(e))continue;
 const c=getComputedStyle(e),[op,sc]=seen(e),fs=parseFloat(c.fontSize)*sc,min=e.closest(o.aux)?o.auxMin:o.min;if(fs<min-.01)push(out.small,nm(e)+' '+fs.toFixed(1)+'px「'+s.slice(0,14)+'」');
 const r=document.createRange();r.selectNodeContents(t);const rs=[...r.getClientRects()].filter(b=>b.width>0);if(!rs.length)continue;
 const far=rs.every(b=>b.right<-900);   /* 화면 읽기용으로 멀리 뺀 글(좁은 폭의 표 머리)은 넘침도 대비도 보지 않는다 */
 if(!far){const bg=back(e),fg=rgb(c.webkitTextFillColor||c.color);if(!bg||!fg)push(out.dim,nm(e)+' 색을 읽지 못함');else{const a=fg.slice();a[3]*=op;const x=lum(mix(a,bg)),y=lum(bg),k=(Math.max(x,y)+.05)/(Math.min(x,y)+.05),big=fs>=24||(fs>=18.6&&+c.fontWeight>=600);if(k<(big?3:4.5)-.01)push(out.dim,nm(e)+' 대비 '+k.toFixed(2)+'「'+s.slice(0,14)+'」')}
  if(!e.closest('header'))for(const b of rs)boxes.push([e,b,s])}
 for(const b of rs)if(!far&&(b.right>W+1||b.left<-1)){let q=false;for(let x=e;x&&x!==R;x=x.parentElement)if(x.matches(o.slide||'x-none'))q=true;if(!q)push(out.over,nm(e)+' 오른쪽 '+Math.round(b.right)+'/'+W)}
 const lines=new Set(rs.map(b=>Math.round(b.top))).size;if(lines>1&&!e.closest(o.head)){const lh=parseFloat(c.lineHeight)*sc/fs;if(lh<o.lh-.005)push(out.tight,nm(e)+' '+lh.toFixed(2))}
 for(let x=e;x&&x!==R;x=x.parentElement){const y=getComputedStyle(x);if(/hidden|clip/.test(y.overflowX+y.overflowY)){const B=x.getBoundingClientRect();if(rs.some(b=>b.right>B.right+1||b.bottom>B.bottom+3||b.left<B.left-1))push(out.cut,nm(e)+'「'+s.slice(0,14)+'」')}
  else if(/auto|scroll/.test(y.overflowX)&&x.scrollWidth>x.clientWidth+1&&!x.matches(o.slide||'x-none'))push(out.over,nm(x)+' 안에서 옆으로 밀어야 보임')}
 }
 R.querySelectorAll('*').forEach(e=>{if(!vis(e))return;for(const ps of [null,'::before','::after']){const c=getComputedStyle(e,ps);if(ps&&(c.content==='none'||c.content==='normal'))continue;
  if(ps){const q=(c.content.match(/"((?:[^"\\]|\\.)*)"/g)||[]).map(v=>v.slice(1,-1).trim()).filter(Boolean);for(const v of q)if(!o.fake.includes(v))push(out.fake,nm(e)+ps+' 「'+v+'」');if(/attr\(/.test(c.content)&&!o.fake.includes(e.getAttribute('data-h')||''))push(out.fake,nm(e)+ps+' '+c.content)}
  if(/url\(/.test(c.backgroundImage+c.content+c.listStyleImage+c.borderImageSource))push(out.fake,nm(e)+(ps||'')+' 그림');
  if(/gradient/.test(c.backgroundImage))push(out.deco,nm(e)+' 그라데이션');if(c.textShadow!=='none')push(out.deco,nm(e)+' 글자 그림자');if(/drop-shadow/.test(c.filter))push(out.deco,nm(e)+' 그림자');
  if(c.boxShadow!=='none'&&c.boxShadow.split(/,(?![^(]*\))/).some(s=>{const p=s.replace(/rgba?\([^)]*\)/,'').match(/-?[\d.]+px/g)||[];return parseFloat(p[2]||0)>0}))push(out.deco,nm(e)+' 그림자')}})});
for(let i=0;i<boxes.length;i++)for(let j=i+1;j<boxes.length;j++){const [a,p,s]=boxes[i],[b,q,u]=boxes[j];if(a===b)continue;const w=Math.min(p.right,q.right)-Math.max(p.left,q.left),h=Math.min(p.bottom,q.bottom)-Math.max(p.top,q.top);if(w>1&&h>1&&w*h>.3*Math.min(p.width*p.height,q.width*q.height))push(out.lap,nm(a)+'「'+s.slice(0,10)+'」 위에 '+nm(b)+'「'+u.slice(0,10)+'」')}
const f=s=>s.replace(/\s+/g,''),all=[...document.querySelectorAll('main *')].filter(e=>!e.closest('script,style'));
for(const m of o.must){const k=f(m),hit=all.filter(e=>f(e.textContent).includes(k)).pop();if(!hit){push(out.must,'없음: '+m.slice(0,30));continue}const [op]=seen(hit),b=hit.getBoundingClientRect();if(!vis(hit)||op<.9||b.width<40||b.height<10||b.right<0)push(out.must,'보이지 않음: '+m.slice(0,30))}
let n=0;for(const e of document.querySelectorAll('main a,main button,main input,main textarea,main summary')){if(!vis(e))continue;n++;e.scrollIntoView({block:'center',behavior:'instant'});const b=e.getBoundingClientRect(),h=document.elementFromPoint(b.left+b.width/2,b.top+b.height/2);if(b.height<18||b.width<18||!h||!(e.contains(h)||h.contains(e)&&h.tagName==='LABEL')||seen(e)[0]<.9)push(out.cover,nm(e)+(e.name?'['+e.name+']':'')+' 위에 '+(h?nm(h):'없음'))}
scrollTo(0,0);out.n=boxes.length;out.btn=n;out.sw=document.documentElement.scrollWidth-W;out.bw=document.body.scrollWidth-W;return out}"""


def won(n): return f"{int(n):,}"


def dynamic(url, src, R, r, shots):
    from playwright.sync_api import sync_playwright
    S, F, FR = R["화면"], PAGE + " ", R["접수_폼"]
    calc_ids = tuple(R["숫자"]["계산으로_나오는_자리"])
    host = urllib.parse.urlparse(url).netloc
    errs, bad_res, leaks, blocked, ext, asked = [], [], [], set(), set(), [0]
    sent, mock = [], {"ok": False}
    with sync_playwright() as p:
        px = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
        opt = {"proxy": {"server": px, "bypass": "localhost,127.0.0.1"}} if px else {}
        try: br = p.chromium.launch(**opt)
        except Exception:
            if not os.path.exists("/usr/bin/google-chrome"): raise
            br = p.chromium.launch(executable_path="/usr/bin/google-chrome", **opt)
        cx = br.new_context(viewport={"width": S["폭"][0], "height": 900}, locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block", reduced_motion="reduce")
        def gate(route):
            q = route.request; asked[0] += 1; h = urllib.parse.urlparse(q.url).netloc
            if q.url == FR["전송_주소"] and q.method in ("POST", "OPTIONS"):      # 접수 주소도 밖으로 나가지 않는다. 가짜 답을 준다
                if q.method == "POST": sent.append({"url": q.url, "body": json.loads(q.post_data or "{}")})
                return route.fulfill(status=200, headers={"access-control-allow-origin": "*", "access-control-allow-headers": "*"}, content_type="application/json", body=json.dumps({"ok": mock["ok"]}))
            u = urllib.parse.unquote_plus(q.url)
            if q.method in ("GET", "HEAD") and h in [host] + R["바깥_파일"]["허용_주인"] and not any(x in u for x in ("검사용", "000-0000-0000")): return route.continue_()
            blocked.add(q.url); leaks.append(f"{q.method} {u[:90]}"); route.abort()
        cx.route("**/*", gate)
        cx.route_web_socket(re.compile(".*"), lambda w: leaks.append("소켓 " + w.url[:90]))      # 잇지 않으면 밖으로 나가지 않는다(여기서 닫으면 멈춘다)
        pg = cx.new_page(); pg.set_default_timeout(2500)
        def on_console(m):
            if m.type != "error": return
            u = (m.location or {}).get("url", "")
            if u in blocked: return
            if u and urllib.parse.urlparse(u).netloc != host and "Failed to load resource" in m.text: ext.add(urllib.parse.urlparse(u).netloc); return
            errs.append(m.text[:160] + (" @" + u if u else ""))
        pg.on("console", on_console); pg.on("pageerror", lambda e: errs.append("스크립트 오류: " + str(e)[:160]))
        pg.on("dialog", lambda d: (errs.append("뜨는 창: " + d.message[:80]), d.dismiss()))
        cx.on("page", lambda x: leaks.append("새 창 " + x.url[:90]) if x != pg else None)
        pg.on("response", lambda x: bad_res.append(f"{x.status} {x.url}") if x.status >= 400 and urllib.parse.urlparse(x.url).netloc == host else None)
        pg.on("requestfailed", lambda q: ext.add(urllib.parse.urlparse(q.url).netloc) if urllib.parse.urlparse(q.url).netloc != host and q.url not in blocked else None)
        def opened(w):
            pg.set_viewport_size({"width": w, "height": 900}); res = pg.goto(url, wait_until="load", timeout=60000)
            pg.evaluate("document.fonts.ready.then(()=>1)"); pg.wait_for_timeout(250); return res
        res = opened(S["폭"][0])
        _, filed, _, _ = page_parts(src, calc_ids)
        base = {k: listed({k: us})[k] for k, us in filed.items()}

        found = collections.defaultdict(list)
        def step(w, name, fn):
            try: found[name] += [f"폭 {w}: {x}" for x in fn()]
            except Exception as e: found[name].append(f"폭 {w}: 검사 중 멈춤 {type(e).__name__} " + str(e).split("\n")[0][:160])

        def live():
            _, now, _, _ = page_parts(pg.content(), calc_ids)
            nums = [f"{k}: {v}" for k, us in now.items() for v in collections.Counter(v for v, _ in listed({k: us})[k]) - collections.Counter(v for v, _ in base.get(k, []))]
            texts = [f"{k}: {t[:40]}" for k in set(now) | set(filed) for t in (collections.Counter(map(flat, now.get(k, []))) - collections.Counter(map(flat, filed.get(k, [])))) + (collections.Counter(map(flat, filed.get(k, []))) - collections.Counter(map(flat, now.get(k, []))))]
            return nums, texts

        def quick():
            bad, seen, T = [], [pg.inner_text("#chkTxt")], R["확인_결과글"]
            li = pg.locator("#chk>li")
            if li.count() != 4: return [f"문항 {li.count()}개"]
            for i in range(4):
                li.nth(i).locator("button[data-v=y]").click(); seen.append(pg.inner_text("#chkTxt"))
                if i < 3 and pg.locator("#chkGo").is_visible(): bad.append("다 누르기 전에 접수 단추가 보임")
            if len(set(seen)) != 5: bad.append(f"결과 글이 바뀌지 않음: {seen}")
            if flat(seen[-1]) != flat(T["모두 예"]): bad.append("모두 예일 때 글: " + seen[-1])
            if not pg.locator("#chkGo").is_visible(): bad.append("모두 예인데 접수 단추가 없음")
            for i in range(4):
                li.nth(i).locator("button[data-v=n]").click(); no = pg.inner_text("#chkTxt")
                if flat(no) != flat(T["아니오"]): bad.append(f"{i+1}번이 아니오일 때 글: {no}")
                if li.nth(i).locator("[aria-pressed=true]").count() != 1: bad.append("한 문항에 답이 둘")
                li.nth(i).locator("button[data-v=y]").click()
            pg.locator("#chkGo").click()
            return bad

        def calcs():
            bad, C = [], R["계산기"]
            get = lambda i: squash(pg.inner_text("#" + i))
            for k, c in enumerate([C["기본"]] + C["임의"]):
                P, h, n = c["단가"], c["시간"], c["인원"]
                if k == 0:
                    v = pg.evaluate("['cP','cH','cN'].map(i=>+document.getElementById(i).value)")
                    if v != [P, h, n]: bad.append(f"처음 값 {v}, 기준 {[P, h, n]}")
                    v = pg.evaluate("['cP','cH','cN'].map(i=>{const e=document.getElementById(i);return [+e.min,+e.max]})")
                    if v != C["눈금"]: bad.append(f"눈금 {v}, 기준 {C['눈금']}")
                else:
                    for i, x in (("cP", P), ("cN", n)): pg.locator("#" + i).fill(str(x))   # 훈련 시간은 고정(숨은 칸)이라 넣지 않는다
                one, t = P * h * n, P * h * n * C["배수"]
                want = {"cT": f"약 {won(t // 10000)}만 원" if t >= 10000 else won(t) + "원", "cF": f"{won(P)}원 × {h}시간 × {n}명 × {C['배수']}배", "c1": won(one) + "원", "c3": won(t) + "원", "cHv": f"{h}시간", "cNv": f"{n}명"}
                bad += [f"{P}×{h}×{n}: #{i} 화면 「{get(i)}」 식 「{w}」" for i, w in want.items() if flat(get(i)) != flat(w)]
                if k == 0 and (t != C["기본_합계"] or flat(get("cT")) != flat(C["기본_표시"])): bad.append(f"처음 표시 「{get('cT')}」, 기준 「{C['기본_표시']}」")
                a, b = pg.evaluate("['b1','b3'].map(i=>document.getElementById(i).getBoundingClientRect().width)")
                if not b or abs(a / b - 1 / C["배수"]) > .02: bad.append(f"막대 길이 {a:.0f}:{b:.0f}")
            return bad

        def folds():
            bad, d = [], pg.locator("#faq details")
            for i in range(d.count()):
                x = d.nth(i); q = x.locator("summary").inner_text()
                x.locator("summary").click()
                if not x.locator(".fd-body").is_visible(): bad.append("안 펴짐: " + q)
                x.locator("summary").click()
                if x.evaluate("e=>e.open"): bad.append("안 접힘: " + q)
            return bad or ([] if d.count() else ["항목이 없음"])

        def anchors():
            bad, a = [], pg.locator("header a[href^='#']:visible, main a[href^='#']:visible")
            for i in range(a.count()):
                h = a.nth(i).get_attribute("href"); pg.evaluate("scrollTo(0,0)")
                a.nth(i).click(); pg.wait_for_timeout(80)
                y = pg.evaluate("h=>{const s=document.querySelector(h),e=s.querySelector('h2,h3'),b=e.getBoundingClientRect();return [b.top,document.querySelector('header').getBoundingClientRect().bottom,innerHeight,b.top-s.getBoundingClientRect().top]}", h)
                if not (y[1] - 1 <= y[0] < y[2] * .6): bad.append(f"{i+1}번째 연결 {h}: 제목이 {round(y[0])}px 에 섬")
                if y[3] > 300: bad.append(f"{h}: 제목이 단원 위에서 {round(y[3])}px 아래에 있음")
            return bad if a.count() else ["보이는 닻이 없음"]

        def form():
            bad, say = [], lambda: pg.inner_text("#msg")
            sent.clear(); mock["ok"] = False
            pg.click("#go"); m0 = say(); pg.fill("[name=company]", "검사용 회사"); pg.click("#go"); m1 = say()
            pg.fill("[name=phone]", "000-0000-0000"); pg.click("#go"); m2 = say()
            if "회사명" not in m0: bad.append(f"회사명이 비었을 때 글: {m0}")
            if "전화" not in m1: bad.append(f"전화가 비었을 때 글: {m1}")
            if "동의" not in m2: bad.append(f"동의가 없을 때 글: {m2}")
            if sent: bad.append("필수값이 비었는데 전송하려 함")
            want = {"company": "검사용 회사", "phone": "000-0000-0000", "hp": ""}
            for k in FR["필드"]:
                if k not in want: want[k] = {"employees": "7", "email": "a@b.c"}.get(k, "검사용 " + k); pg.fill(f"[name={k}]", want[k])
            pg.check("#ok"); pg.click("#go"); pg.wait_for_function("!document.getElementById('go').disabled")
            if not say(): bad.append("접수 실패 때 안내 글이 없음")
            mock["ok"] = True; pg.click("#go"); pg.wait_for_selector(".done")
            if "접수했습니다" not in pg.inner_text(".done"): bad.append("접수 끝 글이 없음")
            if len(sent) != 2: bad.append(f"가로챈 전송 {len(sent)}번(기준 2번)")
            if sent and sent[-1]["body"] != want: bad.append(f"보내려던 것이 적은 것과 다름: {sent[-1]['body']}")
            pg.wait_for_timeout(200)
            return bad

        for w in S["동작_폭"]:
            opened(w); pg.wait_for_timeout(500)
            step(w, "그려진 화면에도 새 숫자 없음", lambda: live()[0]); step(w, "그려진 글 = 파일 글", lambda: live()[1])
            step(w, "1분 확인 동작", quick); step(w, "계산기 식 = 화면", calcs); step(w, "묻고 답하기 접고 펴기", folds)
            opened(w); step(w, "닻을 누르면 그 단원으로", anchors); step(w, "접수 폼 동작(전송은 막음)", form)
        ws = "·".join(map(str, S["동작_폭"]))
        for name, where, ok in (("그려진 화면에도 새 숫자 없음", "main", "이상 없음"), ("그려진 글 = 파일 글", "<script>", "스크립트가 더하거나 지운 글이 없음"), ("1분 확인 동작", "#chk", "네 문항의 답마다 정해진 결과 글"),
                                ("계산기 식 = 화면", "#money 와 calc()", f"처음 값 + 다른 값 {len(R['계산기']['임의'])}벌 모두 같음"), ("묻고 답하기 접고 펴기", "#faq details", "이상 없음"),
                                ("닻을 누르면 그 단원으로", "header a, .pipe a", "보이는 연결 모두에서 제목이 화면 위쪽에 보임"), ("접수 폼 동작(전송은 막음)", "form#f", "필수값 안내 3가지·실패 안내·끝 글 확인, 실제 전송 0")):
            r.add(name, found[name], F + where, f"{ok} (폭 {ws})")

        o = {"min": S["본문_최소"], "auxMin": S["보조_최소"], "aux": S["보조_글"], "head": S["제목·큰숫자"], "lh": S["줄간격_최소"], "hide": S["숨긴_것"], "slide": ",".join(S["옆으로_미는_상자"]), "must": [x for x in R["꼭_있는_문장"]], "fake": R["꾸밈글_허용"]}
        got = {k: [] for k in ("over", "small", "tight", "cut", "deco", "dim", "lap", "must", "fake", "cover")}; n, btn = [], []
        for w in S["폭"]:
            opened(w)
            if shots:
                os.makedirs(shots, exist_ok=True); pg.screenshot(path=os.path.join(shots, f"sojt_{w}.png"), full_page=True)
            pg.evaluate("document.querySelectorAll('details').forEach(d=>d.open=true)")
            try: m = pg.evaluate(JS_LOOK, o)
            except Exception as e: m = {k: ["검사 중 멈춤: " + str(e)[:160]] for k in got}; m.update(n=0, btn=0, sw=0, bw=0)
            n.append(m["n"]); btn.append(m["btn"])
            if max(m["sw"], m["bw"]) > 0: got["over"].append(f"폭 {w}: {max(m['sw'], m['bw'])}px 넘침")
            for k in got: got[k] += [f"폭 {w}: {x}" for x in m[k]]
        ws, n = "·".join(map(str, S["폭"])), 0 if min(n) < 100 else min(n)
        for name, k, ok, c in (("가로 넘침 없음", "over", f"폭 {ws} 넘침 0", n), ("글자 크기", "small", f"본문 {S['본문_최소']}px·보조 {S['보조_최소']}px 이상(줄여 그린 것까지 셈)", n), ("줄 간격", "tight", f"두 줄 넘는 글 모두 {S['줄간격_최소']} 이상", n),
                               ("글 잘림 없음", "cut", "이상 없음", n), ("글자와 바탕의 대비", "dim", "모두 4.5 이상(큰 글자 3)", n), ("글 겹침 없음", "lap", "이상 없음", n), ("꼭 있는 문장이 보임", "must", "숨기거나 흐리게 하지 않음", n),
                               ("꾸밈으로 넣은 글·그림 없음", "fake", "이상 없음", n), ("누를 것이 가려지지 않음", "cover", "연결·단추·입력 칸이 모두 눌리는 자리에 있음", min(btn)), ("그림자·그라데이션 없음(그려진 화면)", "deco", "이상 없음", n)):
            r.add(name, got[k], F + "(근거의 선택자)", ok, c)
        pg.wait_for_timeout(300)
        r.add("바깥으로 나가는 요청 없음", sorted(set(leaks)), F + "<script>", f"요청 {asked[0]}건이 모두 허용한 곳, 접수는 가로챔", asked[0])
        r.add("콘솔 오류 없음", sorted(set(errs)), F + "<script>")
        r.add("파일 모두 열림", ([f"쪽 자체 {res.status}"] if res.status >= 400 else []) + sorted(set(bad_res)), F + "href·src")
        br.close()
    return sorted(ext)


def serve(page_file, root_dir):
    class Q(http.server.SimpleHTTPRequestHandler):
        def log_message(s, *a): pass
        def translate_path(s, path):
            q = urllib.parse.urlparse(path).path
            return page_file if q in ("/sojt/", "/sojt/index.html") else super().translate_path(path)
    sv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Q, directory=root_dir)); sv.handle_error = lambda *a: None   # 화면을 닫을 때 끊기는 것은 오류가 아니다
    threading.Thread(target=sv.serve_forever, daemon=True).start()
    return sv, f"http://127.0.0.1:{sv.server_port}/sojt/"


UA = {"User-Agent": "Mozilla/5.0 sojt-check", "Cache-Control": "no-cache"}
def fetch(u): return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read().decode("utf-8")
def commit(d):
    try: return subprocess.run(["git", "-C", d, "rev-parse", "--short=10", "HEAD"], capture_output=True, text=True).stdout.strip()
    except OSError: return ""


def inspect(base, R, root_dir=ROOT, shots="", wait=0, only_static=False):
    """검사하고 결과를 돌려준다. 「판정」은 통과·실패·없음 가운데 하나다."""
    remote = base if base.startswith("http") else ""
    now = lambda: datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")
    out = {"본 곳": base or "저장소 " + PAGE, "때": now(), "돌린 곳": "깃허브 실행기" if os.environ.get("GITHUB_ACTIONS") else "작업자 컴퓨터", "커밋": commit(root_dir), "판정": "없음"}
    names = [x for x in R["검사별_묻지않고_고침"] if remote or x not in REMOTE_ONLY]
    r, notes = Report(R), []
    if remote:
        mine, until, src = open(os.path.join(root_dir, PAGE), encoding="utf-8").read(), time.time() + wait, None
        norm = lambda t: t.replace("\r\n", "\n").strip()
        while True:
            url = remote + ("&" if "?" in remote else "?") + f"t={int(time.time())}"
            try: src = fetch(url)
            except OSError as e: why = e
            if src is not None and norm(src) == norm(mine) or time.time() >= until: break
            time.sleep(20)
        if src is None: out.update({"알림": [f"실제 주소를 열지 못했다: {why}"], "해야 할 검사": len(names), "검사": 0, "실패": 0, "항목": []}); return out
        def same():
            if norm(src) == norm(mine): return []
            a, b = norm(mine).split("\n"), norm(src).split("\n")
            i = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
            return [f"{i+1}째 줄부터 다름: 저장소 「{(a + [''])[i][:80]}」 실제 「{(b + [''])[i][:80]}」"]
        r.step("저장소와 같음", "배포(깃허브 쪽)", same, "저장소 파일과 글자까지 같음")
        def alive():
            j = json.loads(fetch(R["접수_폼"]["전송_주소"]))          # 받아 오기 요청 — 함수는 이 요청에 저장도 알림도 하지 않는다
            return [] if j == {"ok": True} else [str(j)[:80]]
        r.step("접수 함수 살아 있음", "슈퍼베이스 sojt-intake", alive, "읽기 요청에 정상 답. 접수는 보내지 않음")
    else:
        f = os.path.abspath(base or os.path.join(root_dir, PAGE))
        if os.path.isdir(f): f = next(x for x in (os.path.join(f, PAGE), os.path.join(f, "index.html")) if os.path.exists(x))
        src = open(f, encoding="utf-8").read()
    try: static(src, R, r, root_dir, remote)
    except Exception as e: notes.append(f"파일 검사가 중간에 멈췄다: {type(e).__name__} {e}")
    if not only_static:
        sv = None
        try:
            import playwright.sync_api  # noqa: F401
            if not remote: sv, url = serve(f, os.path.abspath(root_dir))
            ext = dynamic(url, src, R, r, shots)
            if ext: notes.append("바깥 파일을 못 받음(글꼴이면 화면 폭이 실제와 조금 다를 수 있음): " + ", ".join(ext))
        except ImportError: notes.append("화면을 조작하는 도구(playwright)가 없어 동작·화면 검사를 하지 못했다")
        except Exception as e: notes.append(f"화면 검사가 중간에 멈췄다: {type(e).__name__} " + str(e).split("\n")[0][:200])
        finally:
            if sv: sv.shutdown()
    today = datetime.datetime.now(KST).strftime("%Y-%m-%d")
    notes += [f"유효 기한이 지난 출처: {i} ({s['유효']}까지)" for i, s in R["숫자"]["출처"].items() if s.get("유효") and s["유효"] < today]
    bad = [x for x in r.items if not x["통과"]]; left = [x for x in names if x not in [i["이름"] for i in r.items]]
    if left and not only_static: notes.append("하지 못한 검사: " + ", ".join(left[:20]))
    out.update({"판정": "실패" if bad else "없음" if left else "통과", "해야 할 검사": len(names), "검사": len(r.items), "실패": len(bad), "알림": notes, "항목": r.items})
    return out


def main():
    ap = argparse.ArgumentParser()
    # 작업자 컴퓨터의 결과가 저장소의 점검 기록을 덮지 않게, 기본 자리는 저장소 밖이다
    for k, d in (("--base", ""), ("--root", ROOT), ("--rules", os.path.join(HERE, "기준.json")), ("--out", os.path.join(tempfile.gettempdir(), "sojt_check.json")), ("--slot", ""), ("--shots", "")): ap.add_argument(k, default=d)
    ap.add_argument("--wait", type=int, default=0); ap.add_argument("--numbers", action="store_true")
    a = ap.parse_args()
    R = json.load(open(a.rules, encoding="utf-8"))
    if a.numbers:
        src = open(a.base or os.path.join(a.root, PAGE), encoding="utf-8").read()
        old = {k: {(e["값"], flat(e["글"])): e["출처"] for e in x} for k, x in R["숫자"]["허용"].items()}
        print(json.dumps({k: [{"값": v, "글": t, "출처": old.get(k, {}).get((v, flat(t)), "")} for v, t in x] for k, x in listed(page_parts(src, tuple(R["숫자"]["계산으로_나오는_자리"]))[1]).items()}, ensure_ascii=False, indent=1)); return 0
    def save(out):
        d = out
        if a.slot:
            try: d = {k: v for k, v in json.load(open(a.out, encoding="utf-8")).items() if k in ("저장소", "실제 주소")}
            except (OSError, ValueError): d = {}
            d[a.slot] = out
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        json.dump(d, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    save({"본 곳": a.base, "판정": "없음", "알림": ["검사가 끝나기 전에 멈춤"]})      # 도중에 죽어도 옛 「통과」가 남지 않게
    out = inspect(a.base, R, a.root, a.shots, a.wait); save(out)
    print(f"판정 {out['판정']} · 해야 할 검사 {out['해야 할 검사']} · 한 검사 {out['검사']} · 실패 {out['실패']}")
    for x in out["항목"]:
        if not x["통과"]: print(f"  실패 [{'고침' if x['묻지않고_고침'] else '대표 확인'}] {x['이름']}: {x['근거']}  → {x['고칠 자리']}")
    for x in out["알림"]: print("  알림 " + x)
    return {"통과": 0, "실패": 1}.get(out["판정"], 2)


if __name__ == "__main__": sys.exit(main())
