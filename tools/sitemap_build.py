# -*- coding: utf-8 -*-
"""사이트 지도 다시 만들기 (2026-10-09)
공개 쪽 전부를 넣고, 마지막 수정일은 저장소 기록(git)에서 가져온다. 고객 개인 화면·관리 화면은 뺀다.
사용: python3 tools/sitemap_build.py
"""
import os, re, glob, subprocess, datetime
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://jipjini.com/"
SKIP_DIRS = ("admin", "console", "assets", "q", "node_modules", ".github", "cards", "data")
SKIP_FILES = {"quote.html", "client-input.html", "schedule.html", "sign.html", "contract.html", "payment.html"}
PRIO = [("index.html", "1.0"), ("request.html", "0.9"), ("interior-price-table.html", "0.9"), ("pricing.html", "0.8"), ("py/index.html", "0.8"), ("trade/index.html", "0.8"), ("data.html", "0.9"), ("sketchup.html", "0.9"), ("data-api.html", "0.8"), ("data/catalog/index.html", "0.8"), ("data-faq.html", "0.8"), ("data-works.html", "0.9"), ("data-building.html", "0.8"), ("data-fee.html", "0.8"), ("data-cost.html", "0.8"), ("data-report.html", "0.8"), ("data-price.html", "0.8"), ("data-sample.html", "0.7")]

DIRTY = set()
try:
    for ln in subprocess.run(["git", "status", "--porcelain", "--untracked-files=all"], cwd=ROOT, capture_output=True, text=True, timeout=30).stdout.splitlines():
        DIRTY.add(ln[3:].strip().strip('"'))
except Exception: pass

# 2026-11-29 수정일을 「내용이 실제로 바뀐 날」로: 단지 쪽 3,800여 개가 본문 속 날짜 글자(「2026-11-28 기준」)만 매일 바뀌어
#   전부 「오늘 수정」으로 나갔고, 색인 알림(IndexNow)도 매일 3,800건씩 다시 나갔다. 네이버는 하루 20~95쪽만 가져가므로 새 쪽이 차례를 못 받는다.
#   → 날짜 글자를 뺀 본문 지문이 같으면 예전 수정일을 그대로 둔다.
import hashlib, json
HSTATE = os.path.join(ROOT, "tools", "sitemap_state.json")
try: HS = json.load(open(HSTATE, encoding="utf-8"))
except Exception: HS = {}
def content_date(rel, fallback):
    try: t = open(os.path.join(ROOT, rel), encoding="utf-8", errors="ignore").read()
    except Exception: return fallback
    t = re.sub(r"\d{4}-\d{2}-\d{2}|\d{4}\. ?\d{1,2}\. ?\d{1,2}\.?", "", t)
    t = re.sub(r"<!--DATALINK-->.*?<!--/DATALINK-->", "", t, flags=re.S)   # 2026-12-27 단지 쪽에 붙인 자료 소개 줄은 「내용이 바뀐 날」이 아니다(5,600여 쪽이 한꺼번에 「오늘 수정」으로 나가 새 쪽 차례를 막는 것 방지)
    if rel.startswith("apt/"): t = re.sub(r"\?v=[0-9a-z]+", "", t)   # 2026-12-26 평면도 그림·꾸밈 파일의 판 번호만 바뀐 것은 「내용이 바뀐 날」이 아니다
    h = hashlib.md5(t.encode("utf-8")).hexdigest()[:16]
    old = HS.get(rel)
    if old and old[0] == h: return old[1]
    d = fallback if not old else datetime.date.today().isoformat()   # 처음 보는 쪽은 기존 계산값, 지문이 바뀐 쪽은 오늘
    HS[rel] = [h, d]; return d

def _lastmod_raw(rel):
    if rel in DIRTY: return datetime.date.today().isoformat()   # 아직 반영 전인 변경은 오늘
    try:
        out = subprocess.run(["git", "log", "-1", "--format=%cs", "--", rel], cwd=ROOT, capture_output=True, text=True, timeout=30).stdout.strip()
        if re.match(r"^\d{4}-\d{2}-\d{2}$", out): return out
    except Exception: pass
    return datetime.date.fromtimestamp(os.path.getmtime(os.path.join(ROOT, rel))).isoformat()

def lastmod(rel):
    return content_date(rel, _lastmod_raw(rel))

def main():
    rows = []
    for f in sorted(glob.glob(os.path.join(ROOT, "**", "*.html"), recursive=True)):
        rel = os.path.relpath(f, ROOT).replace(os.sep, "/")
        if (rel.split("/")[0] in SKIP_DIRS and rel != "data/catalog/index.html") or os.path.basename(rel) in SKIP_FILES or rel.startswith("naver"): continue
        # 2026-11-22 대표 「사이트 크기에 비해 노출이 안 된다」: 구글이 단지별 경매·누수 쪽 1,353쪽을 「크롤링됨 - 색인 안 함」으로 돌려보냄(쪽끼리 글이 85~92% 같음).
        #   네이버는 하루 20~40쪽만 가져가는데 이 6,089쪽이 차례를 차지해 본문·사례가 밀렸다 → 사이트 지도에서 빼고 단지 대문·평형 쪽에서 링크로만 잇는다.
        if re.match(r"apt/[^/]+/(auction|leak)\.html$", rel): continue
        s = open(f, encoding="utf-8", errors="ignore").read(30000)   # 2026-11-27 앞 2,000자만 보다가 머리 뒤쪽에 noindex 가 있는 req/ 를 지도에 넣었다
        if re.search(r'name=["\']robots["\'][^>]*noindex', s): continue
        loc = SITE + (rel[:-10] if rel.endswith("index.html") else rel)   # cases/index.html → cases/
        _cn = re.search(r'rel=["\']canonical["\'][^>]*href=["\']([^"\']+)', s)
        if _cn and _cn.group(1) != loc: continue   # 표준 주소가 다른 쪽은 지도에 넣지 않는다(구글 「대체 페이지」)
        pr = dict(PRIO).get(rel) or ("0.6" if re.match(r"apt/[^/]+/index\.html$", rel) else "0.4" if rel.startswith("apt/") else "0.8" if rel.startswith(("region/", "py/", "trade/")) else "0.6" if rel.startswith("cases/q-") else "0.5" if rel.startswith("cases/") else "0.7")
        cf = "weekly" if rel.startswith(("region/", "py/", "trade/", "apt/")) or rel in ("interior-price-table.html", "cases/index.html", "index.html") else "monthly"
        rows.append(f"  <url><loc>{loc}</loc><lastmod>{lastmod(rel)}</lastmod><changefreq>{cf}</changefreq><priority>{pr}</priority></url>")
    rows.sort(key=lambda r: ("/apt/" in r and "<loc>https://jipjini.com/apt/</loc>" not in r, ))   # 본문·사례·공종 쪽이 앞, 단지별 쪽이 뒤(안정 정렬)
    xml = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(rows) + "\n</urlset>\n"
    p = os.path.join(ROOT, "sitemap.xml")
    old = open(p, encoding="utf-8").read() if os.path.exists(p) else ""
    if xml != old: open(p, "w", encoding="utf-8").write(xml)
    json.dump(HS, open(HSTATE, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"사이트 지도 {len(rows)}쪽" + ("" if xml != old else " (변경 없음)"))

if __name__ == "__main__":
    main()
