# -*- coding: utf-8 -*-
r"""무인 숙소 운영 프로그램 안내 쪽(/stay/) 자가 점검 하네스.

목적: 사람이 매번 눈으로 안 봐도, 올릴 때마다·매일 스스로 이 쪽들의 흔한 결함을 찾아낸다.
오늘까지 실제로 겪은 사고를 규칙으로 박아 둔다:
  · 한글 깨짐(배치 파일에 한글 바이트) · 금지어(업체 이름·역설계·마스터키) · 비밀 노출(토큰·슈퍼베이스 주소)
  · 끊긴 안쪽 링크 · 내려받기 가리키는 파일 없음 · 자바스크립트 구문 오류 · 금액 어긋남(옛 단가 잔존)
  · 쪽 기본기(제목·설명·공유 그림·집계 코드·낱말 끊김 방지)

쓰는 법: python3 tools/stay/check.py        → 깨끗하면 코드 0, 결함 있으면 1(과 사유 목록)
         python3 tools/stay/check.py --json  → 기계가 읽을 결과

이 점검기는 「찾기」만 한다. 고치기는 사람(클로드)이 결과를 보고 한다. 되돌릴 수 있게 저장소 기록으로 남는다.
"""
import os, re, sys, json, subprocess, glob

ROOT = os.environ.get("STAY_CHECK_ROOT") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
STAY = os.path.join(ROOT, "stay")
PAGES = ["stay/index.html", "stay/start/index.html", "stay/free/index.html"]

# 1) 금지어: 경쟁 업체 이름·역설계·마스터키 등은 안내 쪽에 절대 없어야 한다
FORBIDDEN = ["벤디트", "Vendit", "웅진", "역설계", "리버스", "마스터키", "마스터 카드",
             "카드 형식", "복제", "크랙", "해킹"]
# 2) 비밀 노출: 토큰·열쇠·내부 주소
SECRET = ["sb_publishable", "apikey", "supabase.co", "SUPABASE", "service_role",
          "Bearer ", "device_token", "559n0", "JHv0JL", "eyJhbGci"]
# 3) 옛 단가 잔존(2026-12-23 기본 30만 원 통일 뒤): 이 문자열이 보이면 통일 전 값이 되살아난 것
OLD_PRICE = [r"69만.?9천", r"89만.?9천", r"방문은\s*50만", r"연동이\s*50만"]


def read(p):
    return open(os.path.join(ROOT, p), encoding="utf-8").read()


def pages():
    return [p for p in PAGES if os.path.exists(os.path.join(ROOT, p))]


def check_forbidden(issues):
    for p in pages():
        t = read(p)
        for w in FORBIDDEN:
            if w in t:
                issues.append(("금지어", p, "'%s' 들어 있음 — 경쟁 업체·역설계 표현은 금지" % w))
        for w in SECRET:
            if w in t:
                issues.append(("비밀노출", p, "'%s' 들어 있음 — 토큰·열쇠·내부 주소 금지" % w))


def check_old_price(issues):
    t = read("stay/start/index.html") if os.path.exists(os.path.join(ROOT, "stay/start/index.html")) else ""
    for rx in OLD_PRICE:
        if re.search(rx, t):
            issues.append(("금액어긋남", "stay/start/index.html",
                           "옛 단가 흔적 /%s/ — 시작 비용은 기본 30만 원으로 통일됨" % rx))


def check_links(issues):
    # 안쪽 링크(절대/상대)가 실제 파일을 가리키는지. 바깥(http, sms:, tel:, #)과 메일은 넘긴다.
    for p in pages():
        base = os.path.dirname(os.path.join(ROOT, p))
        t = read(p)
        for m in re.findall(r'(?:href|src)="([^"]+)"', t):
            if m.startswith(("http", "mailto:", "sms:", "tel:", "#", "data:", "javascript:")):
                continue
            path = m.split("#")[0].split("?")[0]
            if not path:
                continue
            target = os.path.normpath(os.path.join(ROOT, path.lstrip("/"))) if path.startswith("/") \
                else os.path.normpath(os.path.join(base, path))
            if path.endswith("/"):
                ok = os.path.isdir(target) and os.path.exists(os.path.join(target, "index.html"))
            else:
                ok = os.path.exists(target)
            if not ok:
                issues.append(("끊긴링크", p, "%s → 가리키는 파일 없음" % m))


def check_downloads(issues):
    free = os.path.join(ROOT, "stay/free/index.html")
    if not os.path.exists(free):
        return
    t = read(free)
    for m in re.findall(r'href="([^"]+\.(?:bat|ps1|zip|exe))"', t):
        path = m.split("?")[0]
        target = os.path.normpath(os.path.join(ROOT, path.lstrip("/"))) if path.startswith("/") \
            else os.path.normpath(os.path.join(os.path.dirname(free), path))
        if not os.path.exists(target):
            issues.append(("내려받기없음", "stay/free/index.html", "%s → 파일 없음" % m))


def check_bat_ascii(issues):
    # 배치 파일에 아스키 아닌 바이트가 있으면 윈도우 코드페이지에서 한글이 깨진다(오늘 겪음)
    for f in glob.glob(os.path.join(STAY, "free/down/*.bat")):
        b = open(f, "rb").read()
        nonascii = [i for i, c in enumerate(b) if c > 0x7F]
        if nonascii:
            issues.append(("한글깨짐위험", os.path.relpath(f, ROOT),
                           "아스키 아닌 바이트 %d개 — 배치 본문은 아스키만(한글은 EncodedCommand로)" % len(nonascii)))


def check_js(issues):
    # 안쪽 <script>(외부·ld+json 제외) 구문 검사
    node = subprocess.run(["bash", "-lc", "command -v node"], capture_output=True, text=True)
    if node.returncode != 0:
        return
    for p in pages():
        t = read(p)
        for i, blk in enumerate(re.findall(r'<script(?![^>]*\bsrc=)(?![^>]*ld\+json)[^>]*>(.*?)</script>', t, re.S)):
            if not blk.strip():
                continue
            tmp = "/tmp/stay_js_%s_%d.js" % (os.path.basename(os.path.dirname(p)) or "root", i)
            open(tmp, "w", encoding="utf-8").write(blk)
            r = subprocess.run(["node", "--check", tmp], capture_output=True, text=True)
            if r.returncode != 0:
                issues.append(("자바스크립트오류", p, (r.stderr.strip().splitlines() or ["구문 오류"])[0][:120]))


def check_basics(issues):
    need = {
        "제목": r"<title>[^<]+</title>",
        "설명": r'<meta\s+name="description"',
        "공유그림": r'og:(?:title|image)',
        "집계코드": r'gtag|googletagmanager|data-ev',
        "낱말끊김방지": r"word-break\s*:\s*keep-all",
    }
    for p in pages():
        t = read(p)
        for name, rx in need.items():
            if not re.search(rx, t):
                issues.append(("쪽기본기", p, "%s 없음" % name))


def main():
    issues = []
    for fn in (check_forbidden, check_old_price, check_links, check_downloads,
               check_bat_ascii, check_js, check_basics):
        try:
            fn(issues)
        except Exception as e:  # 점검기 자체 오류도 결함으로 본다
            issues.append(("점검기오류", fn.__name__, repr(e)))

    if "--json" in sys.argv:
        print(json.dumps({"ok": not issues, "issues": issues}, ensure_ascii=False, indent=2))
    else:
        if not issues:
            print("자가 점검 통과 — /stay/ 쪽에 발견된 결함 없음")
        else:
            print("자가 점검에서 결함 %d건 발견:" % len(issues))
            for kind, where, why in issues:
                print("  · [%s] %s — %s" % (kind, where, why))
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
