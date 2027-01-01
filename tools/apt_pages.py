# -*- coding: utf-8 -*-
"""단지별·평형별 인테리어 비용 쪽 (2026-11-16 대표 「평형별 단지별 아파트별 견적 주면 되겠다. 노출시키게」)

도면이 열린 단지(data/plans/open.json)마다
  apt/index.html                 아파트별 공사비 — 시·구별 단지 목록
  apt/<단지번호>/index.html       단지 쪽 — 평형마다 올수리 예상 금액
  apt/<단지번호>/<평형>.html      평형 쪽 — 집지니 도면 + 공종별 금액 + 코디비 + 견적서 받기
를 만든다. 올수리 기본 금액은 견적서·도면 화면·첫 화면과 같은 셈(assets/std_quote.js → tools/std_apt.js). 먼저 node tools/std_apt.js /tmp/std_all.json 을 돌리고 STD_ALL=/tmp/std_all.json 으로 부른다.
글·표는 전부 글자(검색 로봇이 읽음), 쪽마다 위치 경로·자주 묻는 질문 구조화 자료. 도면이 새로 열리면 매일 저절로 늘어난다.
평면도는 좌표가 든 도형이 아니라 그림 파일(apt/<단지번호>/<평형>.webp)로 넣는다 — 바뀐 평형만 다시 굽는다(tools/plan_img.py, 2026-12-26).
사용: python3 tools/apt_pages.py            바뀐 평형 그림만 굽기
      python3 tools/apt_pages.py --rebake   그림 전부 다시 굽기
"""
import os, re, sys, json, html, datetime, math, csv
import data_words as W, plan_img, unit_name as U
import seo_hygiene as HY   # 2026-12-31 모든 쪽 공통 머리·꼬리(SITEHEAD·SITENAV)를 여기서 바로 넣는다

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://jipjini.com/"
OUT = os.path.join(ROOT, "apt")
TODAY = (datetime.datetime.utcnow() + datetime.timedelta(hours=9)).date().isoformat()   # 한국 날짜(러너는 UTC)
ORDER = ['철거·준비', '샷시', '설비', '전기·조명', '목공', '욕실·타일', '도장', '필름', '도배', '바닥', '주방', '문·현관', '베란다']
BASE_OFF = {'샷시', '필름', '베란다'}   # 첫 화면과 같은 「올수리 기본」
FILL = {'거실': '#F6F7F4', '방': '#FFFFFF', '주방': '#F6F7F4', '욕실': '#EAF2E6', '발코니': '#EEF0EB', '현관': '#EEF0EB', '복도': '#F6F7F4', '알파룸': '#FFFFFF', '세대 밖': '#E3E5E0'}
CODI = [(5e6, .15), (1e7, .11), (2e7, .085), (3e7, .07), (4e7, .06), (5e7, .05), (7e7, .045), (1e8, .04)]
SIDO = {'서울': '서울특별시', '인천': '인천광역시', '경기': '경기도'}
esc = lambda s: html.escape(str(s if s is not None else ''), quote=True)


def man(v):
    v = int(round(v / 10000.0))
    return f"{v:,}만 원"


def codi_rate(total):
    for lim, r in CODI:
        if total <= lim:
            return r
    return .035


def supply(t):
    m = re.match(r"^([0-9.]+)", str(t.get('이름', '')))
    n = float(m.group(1)) if m else 0
    e = float(t.get('전용') or 0)
    return n if (n and e and e < n < e * 1.7) else (e * 1.32 if e else n)


def slug(name):
    s = re.sub(r"[^0-9A-Za-z가-힣]+", "-", str(name)).strip("-").lower()
    return s or "t"


def ro(w):
    """낱말 뒤 「로/으로」"""
    c = (ord(str(w)[-1]) - 0xAC00) % 28 if '가' <= str(w)[-1] <= '힣' else 0
    return f"{w}{'로' if c in (0, 8) else '으로'}"


def ext_txt(t, base):
    """발코니를 넓힌 짝이 있는 평형은 그 금액도 적는다 — 기본형 값만 보이면 확장한 집의 견적보다 작다 (2027-01-01 감사)"""
    x = t.get('_ext')
    return man(x) if x and x - base >= 100000 else ''


def cost(t, pr):
    """올수리 기본은 견적서와 같은 셈(tools/std_apt.js 가 평형마다 구한 t['_std'], 2027-01-01 대표 「견적보다 작으면 문제」). 샷시·필름·베란다는 실견적 평당 가운데값"""
    py = supply(t) / 3.3058
    T = pr['trades']; S = t.get('_std')
    rows, base, full = [], [0, 0, 0], [0, 0, 0]
    for k in ORDER:
        if S and k not in BASE_OFF:
            v = S['공종'].get(k, 0)
            if not v: continue
            a = [v * S['낮게'] / S['총'], v, v * S['높게'] / S['총']]
            rows.append((k, int(round(v / py, -3)), v, False))
        elif k in T:
            a = [T[k]['p25'] * py, T[k]['p50'] * py, T[k]['p75'] * py]
            rows.append((k, T[k]['p50'], a[1], k in BASE_OFF))
        else: continue
        for i in range(3):
            full[i] += a[i]
            if k not in BASE_OFF:
                base[i] += a[i]
    return py, rows, base, full


NOW_Y = datetime.date.today().year
H_CEIL = 2.3
SKIP_LEAK = re.compile(r"피트|발코니|실외기|세대 밖|대피|다용도")


def half(n):
    return math.ceil(n * 2) / 2


def r1(n):
    return round(n * 10) / 10


def rooms_of(t):
    return [r for r in (t.get('plan') or {}).get('rooms') or [] if r.get('area', 0) >= 1.5 and not SKIP_LEAK.search(str(r.get('kind', '')) + str(r.get('name', '')))]


def leak_calc(sel, I, lvl, cause, wp='silk', fl='maru'):
    """leak/index.html calc() 와 같은 규칙. sel = [(방, {'ceil','wall','floor'})]"""
    sec = {}
    def add(sname, qty, price):
        if qty > 0:
            sec[sname] = sec.get(sname, 0) + round(qty * price)
    ceil = wall = floorA = perimC = perimF = gyp = 0.0
    bathCeil = n = 0
    for r, parts in sel:
        if not parts:
            continue
        n += 1
        a = r1(r['area']); per = 4.03 * math.sqrt(a)
        if r.get('kind') == '욕실':
            if 'ceil' in parts:
                bathCeil += 1
            continue
        if 'ceil' in parts:
            ceil += a; perimC += per; gyp += a if lvl == 3 else max(3, a * .4) if lvl == 2 else 0
        if 'wall' in parts:
            wall += per * H_CEIL * .85
        if 'floor' in parts:
            floorA += a; perimF += per
    if not n:
        return None
    add('사전준비', 1, I['protect']['price'])
    if cause == 'unknown':
        add('사전준비', 1, I['leak_find']['price'])
    dry = 5 if lvl == 3 else 3 if lvl == 2 else 0
    if dry:
        add('건조·곰팡이', n * dry, I['dry_day']['price'])
    if lvl == 3:
        add('건조·곰팡이', n, I['mold_fix']['price'])
    gyp = r1(gyp)
    if gyp:
        if gyp * I['gypsum_m2']['price'] < I['carp_day']['price']:
            add('목공', 1, I['carp_day']['price'])
        else:
            add('목공', gyp, I['gypsum_m2']['price'])
        if lvl >= 2:
            add('목공', math.ceil(perimC), I['molding']['price'])
    if lvl == 3:
        add('목공', r1(wall * .3), I['putty_m2']['price'])
    surf = ceil + wall
    if surf:
        rolls = math.ceil(surf / 10.5); days = max(1, half(rolls / 6))
        rollP = round(I['wall_roll']['price'] * .55 / 100) * 100 if wp == 'hap' else I['wall_roll']['price']
        add('도배', rolls, rollP)
        add('도배', 1, max(50000, round(rolls * rollP * .15 / 1000) * 1000))
        add('도배', days, I['wallpaper_day']['price'])
    if floorA:
        floorA = r1(floorA)
        if fl == 'maru':
            add('바닥', floorA, I['maru_demo']['price']); add('바닥', r1(floorA * 1.05), I['floor_maru']['price']); add('바닥', math.ceil(perimF), I['baseboard']['price'])
        else:
            add('바닥', r1(floorA * 1.1), I['floor_vinyl']['price'])
    if bathCeil:
        add('욕실', bathCeil, 230000)
    ton = half(gyp * .012 + floorA * .015 + (.5 if cause == 'mybath' else 0))
    if ton:
        add('철거·폐기물', max(.5, ton), I['waste_ton']['price'])
    if cause == 'mybath':
        add('욕실 방수(원인)', 1, I['demo_day']['price']); add('욕실 방수(원인)', 1, I['bath_wp']['price']); add('욕실 방수(원인)', 1, 250000)
        add('욕실 방수(원인)', 1.5, I['tile_day']['price']); add('욕실 방수(원인)', 1, I['helper_day']['price'])
    days = dry + (1 if gyp else 0) + (1 if surf else 0) + (1 if floorA else 0) + (4 if cause == 'mybath' else 0) + (1 if cause == 'unknown' else 0)
    return {'tot': sum(sec.values()), 'sec': sec, 'days': max(1, days)}


def leak_cases(t, I):
    """평형 도면으로 흔한 누수 네 경우를 계산"""
    R = rooms_of(t)
    pick = lambda k: sorted([r for r in R if r.get('kind') == k], key=lambda r: -r['area'])
    lv, kt, bd, ba = pick('거실'), pick('주방'), pick('방'), pick('욕실')
    out = []
    if lv:
        x = leak_calc([(lv[0], {'ceil'})], I, 2, 'up')
        if x: out.append(('윗집 물이 거실 천장으로 번짐', '거실 천장 · 보통', x))
    if lv:
        sel = [(lv[0], {'ceil', 'wall'})] + ([(kt[0], {'ceil'})] if kt else [])
        x = leak_calc(sel, I, 3, 'unknown')
        if x: out.append(('원인 모를 누수 · 거실' + ('·주방' if kt else '') + ' 천장과 벽', '탐지 포함 · 심함', x))
    if bd:
        x = leak_calc([(bd[0], {'wall', 'floor'})], I, 2, 'up')
        if x: out.append((f"{bd[0]['name']} 벽·마루 바닥까지 젖음", '강마루 교체 · 보통', x))
    if ba:
        x = leak_calc([(ba[0], {'ceil'})], I, 2, 'mybath')
        if x: out.append(('우리 욕실 방수 불량 · 아랫집 욕실 천장', '방수 재시공 포함', x))
    return out


A_SETS = {
    'rent': [('도배', 1), ('바닥', .5), ('전기·조명', .4), ('욕실·타일', .15), ('도장', .5)],
    'basic': [('철거·준비', 1), ('도배', 1), ('바닥', 1), ('욕실·타일', 1), ('주방', 1), ('전기·조명', 1), ('필름', 1), ('도장', 1)],
    'full': [('철거·준비', 1), ('샷시', 1), ('설비', 1), ('전기·조명', 1), ('목공', 1), ('욕실·타일', 1), ('도장', 1), ('도배', 1), ('바닥', 1), ('주방', 1), ('문·현관', 1), ('필름', 1), ('베란다', 1)],
}
A_GOAL = {'rent': '임대 놓기', 'basic': '기본 수리', 'full': '올수리'}
A_DAYS = {'rent': '5~7일', 'basic': '3~4주', 'full': '5~6주'}


def auction_calc(t, pr, year, goal, cond=2):
    """auction/index.html calc() 와 같은 규칙"""
    A = max(20, float(t.get('전용') or 84)); py = round(A / 2.5 * 10) / 10; age = max(0, NOW_Y - int(year or 2000))
    T = pr['trades']; st = list(A_SETS[goal]); S = t.get('_std')
    if S:   # 이 집 도면으로 셈한 공종 금액이 있으면 그것으로 — 같은 쪽의 올수리 금액보다 작아지지 않게 (2027-01-01 감사)
        py = round(supply(t) / 3.3058, 1)
        T = dict(T, **{k: {'p25': v * S['낮게'] / S['총'] / py, 'p50': v / py, 'p75': v * S['높게'] / S['총'] / py} for k, v in S['공종'].items() if v})
    if goal == 'basic' and age >= 25: st.append(('설비', 1))
    if goal == 'rent' and age >= 20: st.append(('욕실·타일', .25))
    nb = ((t.get('plan') or {}).get('sum') or {}).get('욕실') or len([r for r in rooms_of(t) if r.get('kind') == '욕실'])
    lo = mid = hi = 0
    for k, m in st:
        if k not in T: continue
        if k == '욕실·타일' and nb and not S: m *= min(1.5, max(.5, nb / 2))
        x = T[k]
        q = [x['p25'] * .85, x['p25'], x['p50']] if cond == 1 else [x['p50'], x['p75'], x['p75'] * 1.15] if cond == 3 else [x['p25'], x['p50'], x['p75']]
        lo += q[0] * m * py; mid += q[1] * m * py; hi += q[2] * m * py
    lo += py * 15000; mid += py * 20000; hi += py * 25000
    sash = T['샷시']['p50'] * py if (goal == 'basic' and age >= 25 and '샷시' in T) else 0
    return {'lo': lo, 'mid': mid, 'hi': hi, 'py': py, 'age': age, 'sash': sash}


def age_notes(year, hh):
    """연식·세대 수로 이 단지에서 먼저 볼 곳 — 단지마다 다른 글"""
    try: y = int(year)
    except Exception: y = 0
    age = NOW_Y - y if y else 0
    n = []
    if age >= 30:
        n += [f"{y}년 사용승인, {age}년 차 단지입니다. 급수·난방 배관이 처음 그대로인 집이 많아 올수리 때 설비(배관 교체)와 전기 배선 점검을 같이 보는 편이 안전합니다.",
              "이 연식의 샷시는 단열이 약해 결로·곰팡이가 잦습니다. 샷시를 바꾸지 않으면 베란다 쪽 벽 곰팡이 처리부터 확인하세요.",
              "욕실은 바닥 방수층이 낡아 아랫집 누수 민원이 나기 쉬운 시기입니다. 욕실을 뜯는다면 방수를 새로 하고 물 채움 시험까지 받으세요.",
              "1990년대 중반 이전 단지는 천장·벽 마감재에 석면이 쓰였을 수 있어, 철거 전에 관리사무소에 석면 조사 이력을 물어보세요."]
    elif age >= 20:
        n += [f"{y}년 사용승인, {age}년 차 단지입니다. 욕실·주방 같은 물 쓰는 곳이 손볼 때가 됐고, 난방 분배기와 보일러 교체 시기도 겹칩니다.",
              "샷시는 상태를 보고 정합니다. 바꾸면 위 금액에 샷시 금액이 더해집니다.",
              "욕실을 뜯는 공사라면 방수를 새로 하는 편이 아랫집 누수 분쟁을 막는 길입니다."]
    elif age >= 10:
        n += [f"{y}년 사용승인, {age}년 차 단지입니다. 배관·샷시는 대개 쓸 만해 도배·바닥·조명·주방 위주의 부분 수리로도 충분한 집이 많습니다.",
              "욕실은 타일 위 덧방이나 도기 교체로 비용을 줄일 수 있는지 먼저 보세요."]
    elif y:
        n += [f"{y}년 사용승인, {age}년 차 신축급 단지입니다. 하자 보수 기간(마감 2년, 방수 3년 등)이 남았을 수 있으니 공사 전에 하자 접수부터 하세요.",
              "새 아파트는 철거가 적어 도배·바닥 교체보다 조명·가구·필름 위주로 꾸미는 경우가 많습니다."]
    try: h = int(hh or 0)
    except Exception: h = 0
    if h >= 1000:
        n.append(f"{h:,}세대 대단지라 관리사무소 공사 신고, 엘리베이터 보양, 이웃 동의서 절차가 정해져 있는 경우가 많습니다. 공사 시간(보통 평일 9~18시)도 미리 확인하세요.")
    elif h:
        n.append("공사 전 관리사무소에 공사 신고와 엘리베이터 사용 신고를 하고, 같은 라인 이웃에게 공사 안내문을 붙이세요.")
    return n


def near_cases(loc, cases):
    sido, rest = (loc.split(" ", 1) + [""])[:2]
    key = rest[:2]
    hit = [c for c in cases if c['region'].startswith(sido) and c['region'].split(" ", 1)[-1][:2] == key and c.get('file')]
    return hit[:3]


def plan_svg(p):
    """그림으로 굽기 전의 도형. 좌표가 들어 있으니 쪽에 바로 넣지 말고 plan_pic 을 쓴다"""
    g = p.get('그림') or {}
    f = g.get('틀')
    if f:
        x0, y0, w, h = f[0] - 12, f[1] - 12, f[2] - f[0] + 24, f[3] - f[1] + 24
    else:
        x0, y0, w, h = 0, 0, p.get('W', 800), p.get('H', 600)
    s = [f'<svg viewBox="{x0:.0f} {y0:.0f} {w:.0f} {h:.0f}" role="img" aria-label="평면도">']
    for r in p.get('rooms') or []:
        pts = " ".join(f"{q[0]},{q[1]}" for q in r['pts'])
        s.append(f'<polygon points="{pts}" fill="{FILL.get(r.get("kind"), "#FFFFFF")}" stroke="#DCDFD8" stroke-width="1"/>')
    if g.get('벽'):
        s.append(f'<path d="{esc(g["벽"])}" fill="#1C1F1B" fill-rule="{esc(g.get("벽채움") or "nonzero")}"/>')
    for a in g.get('샷시') or []:
        s.append(f'<rect x="{min(a[1], a[3])}" y="{min(a[2], a[4])}" width="{abs(a[3] - a[1])}" height="{abs(a[4] - a[2])}" fill="#fff" stroke="#6B7067" stroke-width="1.5"/>')
    s.append('</svg>')
    return "".join(s)


def plan_names(p, least=3):
    """그림에 이름을 적을 방 [(방 차례, 이름, 넓이)]"""
    return [(i, str(r["name"]), r["area"]) for i, r in enumerate(p.get("rooms") or []) if r.get("area", 0) > least]


BAKED = [0, 0]   # 이번에 구운 그림 수, 바이트
REBAKE = "--rebake" in sys.argv
PICS = {}


def plan_alt(name, tn, sm, rooms):
    """그림 대체 글 — 「○○아파트 84A 평면도 — 거실, 주방, 침실 3, 욕실 2, 발코니 4」"""
    kinds = {r.get("kind") for r in rooms}
    b = [k for k in ("거실", "주방") if k in kinds] + [f"{w} {sm[k]}" for k, w in (("방", "침실"), ("욕실", "욕실"), ("발코니", "발코니")) if sm.get(k)]
    return f"{name} {tn} 평면도" + (" — " + ", ".join(b) if b else "")


def prebake(rows):
    """바뀐 평형 그림을 쪽 만들기 전에 한꺼번에 굽는다"""
    keys, jobs = [], []
    for row in rows:
        p = os.path.join(ROOT, "data", "plans", row[0] + ".json")
        if not os.path.exists(p): continue
        for t in json.load(open(p, encoding="utf-8")).get("평형") or []:
            if not (t.get("plan") and t["plan"].get("rooms")) or t.get("도면") == "확장형": continue
            k = (row[0], slug(t["이름"]))
            if k in PICS: continue
            PICS[k] = None; keys.append(k); jobs.append((plan_svg(t["plan"]), plan_names(t["plan"]), os.path.join(OUT, k[0], k[1] + ".webp"), REBAKE))
    for k, r, j in zip(keys, plan_img.bake_all(jobs), jobs):
        PICS[k] = r
        if r[3]: BAKED[0] += 1; BAKED[1] += os.path.getsize(j[2])


def pending(t):
    """등급이 「검수 전」인 평형 표시 (2026-12-26 publish_pc.py 가 적는다). 도면 아래 작은 글씨"""
    return f' · 자동 변환본 · {esc(t["등급"])}' if t.get('등급') else ''


def loose(t):
    """벽 없이 이어진 곳을 어림으로 가른 방(room_apply.py 의 경계 「임의」) 표시. 방 넓이 뒤 작은 글씨"""
    k = sorted({str(r.get("kind")) for r in t["plan"].get("rooms") or [] if r.get("경계") == "임의"})
    return f" · {esc('·'.join(k))} 나눈 선은 어림" if k else ""


def plan_pic(code, name, t, lazy):
    """평면도 그림 한 장. 단지 쪽과 평형 쪽이 같은 파일을 쓴다"""
    fn = slug(t["이름"]) + ".webp"
    m, w, h, _ = PICS[(code, slug(t["이름"]))]
    alt = plan_alt(name, f'{t["이름"]}(전용 {U.area(t)}㎡)' if t.get("전용") else t["이름"], t["plan"].get("sum") or {}, t["plan"].get("rooms") or [])
    return f'<img src="{fn}?v={m[:6]}" width="{w}" height="{h}" alt="{esc(alt)}"{" loading=" + chr(34) + "lazy" + chr(34) if lazy else ""} decoding="async">'


def plan_rooms(t):
    """그림 안에 적힌 방 이름·넓이를 글자로도 남긴다(검색용) — 도면이 그림이 되면서 쪽에서 사라지는 글자를 채움"""
    return " · ".join(f'<span>{esc(r["name"])} {r["area"]:.1f}㎡</span>' for r in sorted(t["plan"].get("rooms") or [], key=lambda r: -r.get("area", 0)) if r.get("area", 0) > 3)


def rooms_fold(t):
    """단지 대문의 방 넓이 글 — 큰 방 넷은 보이고, 다섯 번째부터는 접어 둔다"""
    L = plan_rooms(t).split(" · ")
    return " · ".join(L[:4]) + (f'<details><summary>나머지 {len(L) - 4}칸 넓이</summary>{" · ".join(L[4:])}</details>' if len(L) > 4 else "")


def yh(year, hh, sep, mode):
    """사용승인 연도·세대수 글 — 자료가 빈 단지에서 「년 · 0세대」가 찍히던 것 막음(2026-11-22). mode 1: 뒤에 구분자 / 2: 괄호 / 3: 앞에 구분자"""
    b = [x for x in ((str(year).strip() + "년") if str(year or "").strip() else "", (format(int(hh), ",") + "세대") if int(hh or 0) else "") if x]
    if not b: return ""
    j = sep.join(b)
    return j + sep if mode == 1 else "(" + j + ")" if mode == 2 else sep + j


def head(url, title, desc, ld, depth, kw="", canon=None):
    up = "../" * depth
    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<meta name="keywords" content="{esc(kw)}">
<link rel="canonical" href="{canon or url}">
<meta property="og:type" content="website"><meta property="og:site_name" content="집지니 · 집에서 나가는 돈을 줄입니다">
<meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}"><meta property="og:url" content="{url}">
<meta property="og:image" content="{SITE}og-cover.png"><meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#FFFFFF">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+KR:wght@400;500;600;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{up}assets/home/home.css?v=20261116c">
<link rel="stylesheet" href="{up}assets/apt/apt.css?v=20261227a">
<script async src="https://www.googletagmanager.com/gtag/js?id=G-35EM7T3M9W"></script>
<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}gtag('js',new Date());(function(){{try{{if(localStorage.getItem('jj_staff'))window['ga-disable-G-35EM7T3M9W']=true}}catch(e){{}}}})();gtag('config','G-35EM7T3M9W');</script>
{"".join(f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False)}</script>' for x in ld)}
</head>
<body>
{HY.head_block(depth)}
"""


def foot(depth):
    up = "../" * depth
    return f"""{HY.nav_block(depth, "apt/")}
</body>
</html>
"""


def crumb(items):
    return {"@context": "https://schema.org", "@type": "BreadcrumbList",
            "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": u} for i, (n, u) in enumerate(items)]}


def faq(qa):
    return {"@context": "https://schema.org", "@type": "FAQPage",
            "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qa]}


def complex_ld(name, loc, dong, hh, url):
    sido, rest = (loc.split(" ", 1) + [""])[:2]
    x = {"@context": "https://schema.org", "@type": "ApartmentComplex", "name": name, "url": url,
         "address": {"@type": "PostalAddress", "addressCountry": "KR", "addressRegion": SIDO.get(sido, sido), "addressLocality": rest, "streetAddress": dong}}
    try:
        if int(hh or 0): x["numberOfAccommodationUnits"] = int(hh)
    except Exception: pass
    return x


def floor_plan(name, t, sm):
    """구조화 자료의 주택형 한 줄 — 전용면적·방·욕실"""
    x = {"@type": "FloorPlan", "name": f"{name} {U.paren(t)}"}
    if t.get("전용"): x["floorSize"] = {"@type": "QuantitativeValue", "value": float(U.area(t)), "unitCode": "MTK", "name": "전용면적"}
    if sm.get("방"): x["numberOfBedrooms"] = sm["방"]
    if sm.get("욕실"): x["numberOfBathroomsTotal"] = sm["욕실"]
    return x


def areas(ts):
    """단지 쪽 제목에 넣는 전용면적 — 「전용 59·84㎡ 」. 넷까지만"""
    a = sorted({int(float(t.get("전용") or 0)) for t in ts} - {0})
    return f"전용 {'·'.join(map(str, a[:4]))}㎡{' 등' if len(a) > 4 else ''} " if a else ""


ACBF = {}
SUPP = None
def support_html(code, name, loc, year, hh, warn_keys=()):
    """2026-11-28 대표 「정부지원사업도 안내해주면 좋을 것 같은데 국토부 등 (아파트 관련)」: 이 단지가 알아볼 만한 지원 사업(data/apt/support.json).
    지역·준공 연수·세대수로 거르고, 누수 위험 점검에서 「살펴볼 때」가 나온 공사와 이어지는 것을 앞에 둔다."""
    global SUPP
    if SUPP is None:
        try: SUPP = json.load(open(os.path.join(ROOT, "data", "apt", "support.json"), encoding="utf-8"))
        except Exception: SUPP = {}
    if not SUPP: return ""
    try: age = int(TODAY[:4]) - int(year)
    except Exception: age = None
    try: hhn = int(hh)
    except Exception: hhn = None
    L = []
    for p in SUPP.get("사업", []):
        if p.get("지역") and not (loc or "").startswith(p["지역"]): continue
        if p.get("최소연수") and (age is None or age < p["최소연수"]): continue
        if p.get("최대준공") and (not year or int(year) > p["최대준공"]): continue
        if p.get("최대세대") and (hhn is None or hhn > p["최대세대"]): continue
        hit = any(k in warn_keys for k in p.get("관련", []))
        L.append((0 if hit else 1, 0 if p.get("지역") else 1, p, hit))
    L.sort(key=lambda z: (z[0], z[1]))
    rows = "".join(f'<tr><td><b>{esc(p["이름"])}</b><small>{esc(p["주관"])}</small>' + ('<small class="lk2">누수 점검과 이어짐</small>' if hit else '')
                   + f'</td><td>{esc(p["내용"])}<small>{esc(p["언제"])} · {esc(p["누가"])} · <a href="{esc(p["출처"])}" rel="nofollow noopener" target="_blank">근거</a></small></td></tr>'
                   for _, _, p, hit in L)
    sd, gu = ((loc or "").split() + ["", ""])[:2]
    if sd == "경기" and len(gu) > 3 and gu.endswith("구"): gu = gu[:2] + "시"   # 안양만안구 → 안양시(경기 일반구는 시청이 맡음)
    office = (gu + "청") if gu else "시·군·구청"
    if not any(len(p.get("지역", "").split()) > 1 for _, _, p, _ in L): rows += (f'<tr><td><b>{esc(gu or "우리 시·군·구")} 공동주택 지원 조례 보조금</b><small>{esc(office)} 주택과(공동주택 담당)</small></td>'
             '<td>수도권 시·군·구는 대부분 조례로 공용시설(옥상 방수·외벽·배관·보안등·놀이터 등) 보수비 일부를 보조합니다. 비율·한도는 지역마다 다릅니다.'
             '<small>대개 해마다 연초 공고 · 입주자대표회의 의결 → 관리사무소가 신청</small></td></tr>')
    return (f'<section id="support"><h2>{esc(name)} 알아볼 만한 지원 사업</h2>'
            '<div style="overflow-x:auto"><table class="tb lkr"><thead><tr><th>사업</th><th>내용 · 신청</th></tr></thead><tbody>' + rows + '</tbody></table></div>'
            f'<p class="note">이 단지의 {" · ".join(x for x in ["지역", f"준공 {age}년째" if age is not None and age < 200 else "", f"{hhn:,}세대" if hhn else ""] if x)}에 맞춰 골랐습니다. 지원 내용은 {esc(SUPP.get("확인", ""))} 확인한 공고 · 보도 기준이며 해마다 바뀌니, 신청 전에 「근거」와 담당 기관 공고를 꼭 보세요. <a href="../../support/?c={code}">접수 달력과 전체 지원 사업 보기</a></p></section>')


LEAKR = None
WARNK = []
def leak_risk_html(code, name, year):
    """2026-11-27 대표 「누수 파트 업그레이드」: 이 단지가 어디서 샐 위험이 큰지 — 최근 3년 공개 입찰에서 옥상 방수·외벽·배관·지하주차장 방수를
    했는지와, 수도권 단지들이 그 공사를 준공 몇 년째에 하는지(tools/leak_risk.py → data/acb/leak.json)를 나란히 둔다."""
    global LEAKR
    del WARNK[:]
    if LEAKR is None:
        try: LEAKR = json.load(open(os.path.join(ROOT, "data", "acb", "leak.json"), encoding="utf-8"))
        except Exception: LEAKR = {}
    if not LEAKR or not year: return ""
    try: age = int(TODAY[:4]) - int(year)
    except Exception: return ""
    me, st, cat = LEAKR["단지"].get(code, {}), LEAKR.get("통계", {}), LEAKR.get("분류", {})
    rows, warn = "", []
    for k in ("roof", "wall", "pipe", "park"):
        if k not in st: continue
        nm, where = cat[k]; s = st[k]; rec = me.get(k)
        if rec:
            stt, cls, rc = "최근 공사함", "lk1", f'{rec[0][:7].replace("-", ".")}<small>{esc(rec[1])}</small>'
        elif age >= s["q3"]:
            stt, cls, rc = "살펴볼 때 지남", "lk3", "3년 안 기록 없음"; warn.append((nm, where)); WARNK.append(k)
        elif age >= s["med"]:
            stt, cls, rc = "살펴볼 때", "lk2", "3년 안 기록 없음"; warn.append((nm, where)); WARNK.append(k)
        else:
            stt, cls, rc = "아직 이른 편", "lk0", "3년 안 기록 없음"
        rows += (f'<tr><td><b>{esc(nm)}</b><small>새면 {esc(where)}</small></td><td>{rc}</td>'
                 f'<td class=n>{s["med"]}년째<small>보통 {s["q1"]}~{s["q3"]}년</small></td><td class="n {cls}">{stt}</td></tr>')
    if not rows: return ""
    lk = me.get("leak")
    head_ = (f'준공 {age}년째입니다. ' + (f'최근 3년 공개 입찰 기준으로 {", ".join(n for n, _ in warn)} 기록이 없어, '
             f'{", ".join(w for _, w in warn)} 쪽 물 자국을 먼저 보세요.' if warn else '네 가지 모두 최근에 공사했거나 아직 이른 편입니다.'))
    if lk: head_ += f' {lk[0][:7].replace("-", ".")}에 공용부 누수 보수 입찰이 있었습니다.'
    return (f'<h3>{esc(name)} 누수 위험 점검</h3><p>{esc(head_)}</p>'
            '<div style="overflow-x:auto"><table class="tb lkr"><thead><tr><th>공용부 공사</th><th>이 단지 최근 입찰</th>'
            '<th class=n>보통 하는 때(준공 후)</th><th class=n>상태</th></tr></thead><tbody>' + rows + '</tbody></table></div>'
            f'<p class="note">공동주택관리정보시스템에 2024년 1월~2026년 11월 공개된 입찰 제목으로 셌습니다. 「보통 하는 때」는 이 기간 그 공사를 입찰에 올린 수도권 단지들의 준공 후 연수 가운데값과 사분 범위입니다. '
            '수의계약이나 2023년 이전 공사는 잡히지 않으니, 정확한 이력은 관리사무소 장기수선계획서로 확인하세요.</p>')
def acb_row(code):
    """관리비 단지 자료 한 줄(data/acb/시도_시군구.json) — 평형 쪽에 이 평형 한 달 관리비를 싣는다(2026-11-22, 쪽끼리 같은 글 줄이기)"""
    k = acb_key(code)
    if not k: return None
    if k not in ACBF:
        try: ACBF[k] = {x['c']: x for x in json.load(open(os.path.join(ROOT, "data", "acb", k + ".json"), encoding="utf-8")) if isinstance(x, dict)}
        except Exception: ACBF[k] = {}
    return ACBF[k].get(code)


ACB_NAME = {1: '신나는 집', 2: '웃는 집', 3: '보통 집', 4: '우는 집', 5: '화난 집'}
def acb_type_html(code, name, tn, e):
    o = acb_row(code)
    if not o or not o.get('ga') or not e: return ""
    sup = e * (o.get('k') or 1.3); mon = (o['ga'] + (o.get('iu') or 0)) * sup
    lo, hi = (o.get('lo') or 0) * sup, (o.get('hi') or 0) * sup
    lv = o.get('lv'); m2, pm = o.get('m2'), o.get('pmed')
    vs = ""
    if m2 and pm:
        df = round((m2 - pm) / pm * 100)
        vs = f"비슷한 10곳보다 ㎡당 {abs(df)}% {'더' if df > 0 else '덜'} 냅니다." if abs(df) >= 3 else "비슷한 10곳과 거의 같습니다."
    return (f'<section><h2>{esc(name)} {esc(tn)} 한 달 관리비</h2><table class="tb"><tbody>'
            f'<tr><td>한 달 평균 (세대 몫 어림)</td><td class=n><b>{man(mon)}</b></td></tr>'
            + (f'<tr><td>가장 싼 달 ~ 비싼 달</td><td class=n>{man(lo)} ~ {man(hi)}</td></tr>' if lo and hi else '')
            + (f'<tr><td>집지니 아관비 지수</td><td class=n>{esc(ACB_NAME.get(lv, ""))} {esc(str(o.get("ix", "")))}</td></tr>' if lv else '')
            + f'</tbody></table><p class="note">{esc(vs)} 국토교통부 공개 관리비 2026년 1~9월, 전용 {e:.0f}㎡ 기준. <a href="../../acb/?c={code}">항목별로 보기</a></p></section>')


def form(t):
    """이 도면이 기본형인지 확장형인지 (tools/harness/form_label.py 가 붙인다)"""
    return (t.get('형') or {}).get('구분') or '구분 전'


def form_cap(t):
    return ' · 기본형·확장형 구분 전' if form(t) == '구분 전' else f' · {form(t)}'


def form_note(t):
    """도면 아래 설명. 문구는 tools/data_words.py"""
    f = form(t)
    if f == '구분 전': return W.FORM_NONE
    return f'이 도면은 {f}입니다. ' + ('발코니를 넓힌 확장형 평면이 따로 있는 주택형입니다. ' if f == '기본형' else '발코니를 넓히지 않은 기본형 평면이 따로 있는 주택형입니다. ') + W.FORM_SCOPE


def type_page(code, row, d, t, pr, nq, siblings, cases=()):
    name, loc, dong, year, hh = d['단지'], row[2], row[3], row[4], row[5]
    tn = str(t['이름']); e = float(t.get('전용') or 0); sm = (t.get('plan') or {}).get('sum') or {}
    py, rows, base, full = cost(t, pr)
    turn = base[1] / 0.7
    rate = codi_rate(base[1]); codi = max(750000, base[1] * rate) if base[1] <= 5e6 else base[1] * rate
    url = f"{SITE}apt/{code}/{slug(tn)}.html"
    # 2026-11-17 대표 「셀인 반셀인 등 주요 키워드 넣어서」 — 제목·설명·검색어·소제목·자주 묻는 질문에 셀인·반셀인·직영·셀프 인테리어·올수리·리모델링
    title = f"{name} {U.paren(t)} 인테리어 비용 {man(base[1])} — 셀인대행·반셀프 인테리어·올수리 | 집지니"
    desc = f"{loc} {dong} {name} {U.paren(t)} 올수리 리모델링 예상 {man(base[1])}(낮게 {man(base[0])} ~ 높게 {man(base[2])}, 부가세 별도). 셀인·셀인대행·반셀프 인테리어(반셀인)·직영 비용 비교, 누수 복구비·경매 수리비, 집지니 도면."
    kw = ", ".join([f"{name} 인테리어", f"{name} {tn} 인테리어 비용", f"{name} {int(e)}㎡ 인테리어", f"{name} {py:.0f}평 인테리어", f"{name} 올수리", f"{name} 리모델링", f"{name} 셀인", f"{name} 셀인대행", f"{name} 반셀인", f"{name} 반셀프 인테리어", f"{name} 셀프 인테리어", f"{name} 누수", f"{name} 경매 수리비", f"{name} 도면", f"{py:.0f}평 인테리어 비용", "셀인", "셀인대행", "반셀인", "반셀프 인테리어", "셀프 인테리어", "직영 인테리어", "올수리 비용", "누수 복구 비용", "경매 수리비", "인테리어 견적"])
    I = pr['items']; LK = leak_cases(t, I); AU = {g: auction_calc(t, pr, year, g) for g in ('rent', 'basic', 'full')}
    big = max([r for r in rows if not r[3]], key=lambda r: r[2]); share = big[2] / base[1] * 100 if base[1] else 0
    others = [x for x in siblings if x is not t]
    near = min(others, key=lambda x: abs(float(x.get('전용') or 0) - e)) if others else None
    notes = age_notes(year, hh)
    cs = near_cases(loc, cases)
    ans = (f"{name} {tn}(전용 {U.area(t)}㎡, 공급 약 {py:.0f}평)을 샷시·필름·베란다 없이 올수리하면 약 {man(base[1])}, 샷시까지 하면 약 {man(full[1])}입니다(부가세 별도). "
           f"가장 큰 몫은 {ro(big[0])} 약 {man(big[2])}({share:.0f}%)입니다. "
           f"업체에 통째로 맡기는 턴키는 약 {man(turn)}으로 추정되고, 셀인대행(반셀프 인테리어)으로 기술자·자재상과 직접 거래하면 공사비 {man(base[1])}에 코디비 약 {man(codi)}만 더 듭니다.")
    if ext_txt(t, base[1]): ans += f" 발코니를 넓힌 확장형이면 올수리 기본이 약 {ext_txt(t, base[1])}입니다."
    if LK: ans += f" 누수 복구는 {LK[0][0]} 기준 약 {man(LK[0][2]['tot'])}, 경매 낙찰 뒤 기본 수리는 약 {man(AU['basic']['mid'])}입니다."
    qa = [(f"{name} {tn} 올수리 인테리어 비용은 얼마인가요?", f"샷시·필름·베란다를 뺀 올수리 기본은 약 {man(base[1])}(낮게 {man(base[0])} ~ 높게 {man(base[2])}), 샷시까지 포함하면 약 {man(full[1])}입니다. 집지니가 견적서에 쓰는 단가로 이 집 도면의 물량을 셈한 값이며 부가세 10% 별도입니다."),
          (f"{name} {tn} 셀인(셀프 인테리어)으로 하면 어떻게 하나요?", f"셀인은 기술자·자재를 직접 구해 진행하는 방식입니다. 집지니 CAD에서 이 집 도면으로 도배·바닥·타일 물량을 무료로 뽑고, 공종별 예상 금액({man(base[1])} 기준)을 보며 업체 견적과 비교할 수 있습니다."),
          (f"{name} {tn} 반셀인(반셀프)은 비용이 얼마인가요?", f"반셀인은 공사비를 기술자·자재상에게 직접 내고 집지니에는 코디비만 내는 방식입니다. 이 집 올수리 기본 {man(base[1])}이면 코디비는 정찰제로 약 {man(codi)}({rate * 100:.1f}%)입니다. 견적·업체 연결·공정표를 집지니가 맡습니다."),
          ] + ([(f"{name} {tn} 누수 복구 비용은 얼마인가요?", f"이 평형 도면 기준으로 {LK[0][0]}이면 약 {man(LK[0][2]['tot'])}, " + (f"{LK[1][0]}이면 약 {man(LK[1][2]['tot'])}" if len(LK) > 1 else "") + "입니다(부가세 별도). 건조·석고·도배·바닥을 실제 단가로 계산한 값이며, 윗집 원인이면 그 집 보험(일상배상책임)으로 처리하는 경우가 많습니다.")] if LK else []) + [
          (f"{name} {tn} 경매로 낙찰받으면 수리비가 얼마나 드나요?", f"안을 못 본 상태(보통)로 잡으면 임대 놓기 {man(AU['rent']['lo'])}~{man(AU['rent']['hi'])}, 기본 수리 {man(AU['basic']['lo'])}~{man(AU['basic']['hi'])}, 올수리 {man(AU['full']['lo'])}~{man(AU['full']['hi'])}입니다(부가세 별도, 입주 청소 포함). 입찰 상한은 수리 뒤 시세에서 높은 쪽 수리비를 빼서 정하세요.")]
    ld = [crumb([("집지니", SITE), ("아파트별 공사비", SITE + "apt/"), (name, f"{SITE}apt/{code}/"), (U.paren(t), url)]), faq(qa),
          complex_ld(name, loc, dong, hh, f"{SITE}apt/{code}/"),
          {"@context": "https://schema.org", "@type": "Service", "name": f"{name} {U.paren(t)} 인테리어 올수리 (셀인대행·반셀프 인테리어)", "serviceType": "아파트 인테리어 리모델링",
           "provider": {"@type": "HomeAndConstructionBusiness", "name": "집지니", "url": SITE}, "areaServed": f"{loc} {dong}", "url": url, "description": ans,
           "offers": {"@type": "AggregateOffer", "priceCurrency": "KRW", "lowPrice": int(round(base[0], -4)), "highPrice": int(round(base[2], -4)), "offerCount": 3,
                      "priceSpecification": {"@type": "PriceSpecification", "priceCurrency": "KRW", "price": int(round(base[1], -4)), "valueAddedTaxIncluded": False}}},
          {"@context": "https://schema.org", **floor_plan(name, t, sm), "url": url}]
    tr = "".join(f'<tr{" class=off" if off else ""}><td>{esc(k)}{" <small>기본 제외</small>" if off else ""}</td><td class=n>{p50:,}원</td><td class=n><b>{man(v)}</b></td></tr>' for k, p50, v, off in rows)
    sib = "".join(f'<a href="{slug(x["이름"])}.html"{" aria-current=page" if x is t else ""}><b>{esc(x["이름"])}</b>{U.small(x)}</a>' for x in siblings)
    w = lambda v: max(4, round(v / turn * 100))
    near_txt = ""
    if near is not None:
        nb = cost(near, pr)[2][1]; df = base[1] - nb
        near_txt = f' 같은 단지 <a href="{slug(near["이름"])}.html">{esc(near["이름"])}</a>({U.sub(near).replace(" · ", ", ")})는 약 {man(nb)}으로 이 평형보다 {man(abs(df))} {"적게" if df > 0 else "더"} 듭니다.' if abs(df) >= 10000 else f' 같은 단지 <a href="{slug(near["이름"])}.html">{esc(near["이름"])}</a>와 금액이 거의 같습니다.'
    tq = esc(tn)
    leak_html = ""
    if LK:
        leak_html = (f'<section><h2>{esc(name)} {esc(tn)} 누수 복구 비용</h2>'
                     f'<p class="note" style="margin-top:0">{esc(tn)} 방 크기 기준, 부가세 별도.</p>'
                     '<table class="tb"><thead><tr><th>경우</th><th class=n>기간</th><th class=n>복구 비용</th></tr></thead><tbody>'
                     + "".join(f'<tr><td>{esc(a)} <small>{esc(b)}</small></td><td class=n>약 {x["days"]}일</td><td class=n><b>{man(x["tot"])}</b></td></tr>' for a, b, x in LK)
                     + f'</tbody></table><div class="cta"><a href="../../leak/?apt={code}&amp;t={tq}">우리 집 젖은 곳으로 다시 계산<small>누수 복구 공사비 산정서 · 무료</small></a><a href="./#leak">{esc(name)} 평형별 누수 비용</a></div></section>')
    auc_html = (f'<section><h2>{esc(name)} {esc(tn)} 경매 낙찰 전 수리비</h2>'
                f'<p class="note" style="margin-top:0">{str(AU["basic"]["age"]) + "년 차 · " if str(year or "").strip() else ""}상태 보통 · 부가세 별도.</p>'
                '<table class="tb"><thead><tr><th>수리 단계</th><th class=n>기간</th><th class=n>가운데 값</th><th class=n>범위</th></tr></thead><tbody>'
                + "".join(f'<tr><td>{A_GOAL[g]}</td><td class=n>{A_DAYS[g]}</td><td class=n><b>{man(AU[g]["mid"])}</b></td><td class=n>{man(AU[g]["lo"])} ~ {man(AU[g]["hi"])}</td></tr>' for g in ('rent', 'basic', 'full'))
                + '</tbody></table>'
                + (f'<p class="note">{str(AU["basic"]["age"]) + "년 차라" if str(year or "").strip() else "사용승인 연도를 확인하지 못해 오래된 집으로 보고"} 기본 수리에 설비를 넣었습니다. 샷시를 바꾸면 약 {man(AU["basic"]["sash"])}이 더 듭니다.</p>' if AU['basic']['sash'] else '')
                + f'<div class="cta"><a href="../../auction/?apt={code}&amp;t={tq}">입찰 상한·총 취득원가 계산<small>감정평가서 올리면 자동 · 무료</small></a><a href="./#auction">{esc(name)} 평형별 경매 수리비</a></div></section>')
    case_html = ""
    if cs:
        case_html = ('<section><h2>가까운 지역 집지니 실제 견적</h2><table class="tb"><tbody>'
                     + "".join(f'<tr><td><a href="../../{esc(c["file"])}">{esc(c["region"])} {c["py"]}평 · {esc(c["method"])}</a></td><td class=n><b>{man(c["total"])}</b></td></tr>' for c in cs)
                     + '</tbody></table></section>')
    body = f"""<main class="ap">
<nav class="crumb"><a href="../">아파트별 공사비</a> › <span>{esc(loc)}</span> › <a href="./">{esc(name)}</a> › <span>{esc(tn)}</span></nav>
<h1>{esc(name)} {esc(tn)} 인테리어 비용<small class="ha">{esc(U.sub(t))}</small></h1>
<p class="sub">{esc(loc)} {esc(dong)} · {yh(year, hh, ' · ', 1)}{rooms_txt(code, t, sm, 'line')}</p>
<p class="ans">{esc(ans)}</p>
<div class="types">{sib}</div>
<section class="hero">
  <figure class="plan">{plan_pic(code, name, t, False)}<figcaption>집지니가 다시 그린 {esc(name)} {esc(U.paren(t))} 도면{form_cap(t)}{pending(t)} · {plan_rooms(t)}{loose(t)}<br><small>{form_note(t)}</small></figcaption></figure>
  <div class="cost">
    <p class="k">올수리 기본 예상 공사비 <small>샷시·필름·베란다 제외 · 부가세 10% 별도</small></p>
    <p class="big">{man(base[1])}</p>
    <p class="rng">{"실측 뒤 정산 · " if t.get("등급") else ""}낮게 {man(base[0])} ~ 높게 {man(base[2])} · 샷시까지 하면 약 {man(full[1])}{' · 발코니를 넓힌 확장형은 약 ' + ext_txt(t, base[1]) if ext_txt(t, base[1]) else ''}</p>
    <ul class="bars">
      <li><span>같은 범위를 턴키 업체에 맡기면 (추정)</span><b>{man(turn)}</b><i style="width:100%"></i></li>
      <li class="me"><span>집지니로 직접 거래하면</span><b>{man(base[1])}</b><i style="width:{w(base[1])}%"></i></li>
    </ul>
    <div class="cta"><a class="go" href="../../req/?apt={code}&amp;t={esc(tn)}">이 집 도면으로 견적서 받기<small>무료 · 24시간 안에</small></a><a href="../../cad.html?apt={code}">도면에서 물량 직접 뽑기<small>집지니 CAD · 무료</small></a></div>
  </div>
</section>
<section>
  <h2>공종별 예상 금액</h2>
  <table class="tb"><thead><tr><th>공종</th><th class=n>공급 평당</th><th class=n>이 집 (공급 {py:.0f}평)</th></tr></thead><tbody>{tr}</tbody></table>
  <p class="note">이 집에서 가장 큰 몫은 {esc(big[0])} 약 {man(big[2])}으로 올수리 기본의 {share:.0f}%입니다.{near_txt}</p>
</section>
<section>
  <h2>{esc(name)} 공사 전에 먼저 볼 곳</h2>
  <ul class="pts">{"".join(f"<li>{esc(x)}</li>" for x in notes)}</ul>
</section>
{acb_type_html(code, name, tn, e)}
{leak_html}
{auc_html}
{case_html}
<section>
  <h2>{esc(tn)} 방식별 총액</h2>
  <table class="tb"><thead><tr><th>방식</th><th class=n>공사비</th><th class=n>코디비·마진</th><th class=n>합계</th></tr></thead><tbody>
    <tr><td>턴키 업체 (추정)</td><td class=n>{man(base[1])}</td><td class=n>{man(turn - base[1])}</td><td class=n>{man(turn)}</td></tr>
    <tr class="me"><td><b>반셀인 · 셀인대행</b></td><td class=n>{man(base[1])}</td><td class=n>{man(codi)} ({rate * 100:.1f}%)</td><td class=n><b>{man(base[1] + codi)}</b></td></tr>
    <tr><td>셀인 (직접)</td><td class=n>{man(base[1])}</td><td class=n>0원 · 본인 시간</td><td class=n>{man(base[1])}</td></tr>
  </tbody></table>
  <p class="note">턴키 금액은 업체 관리비와 이윤을 30%로 보고 셈한 추정입니다. 업체마다 다릅니다.</p>
</section>
<section class="qa"><h2>자주 묻는 질문</h2>{"".join(f"<h3>{esc(q)}</h3><p>{esc(a)}</p>" for q, a in qa)}</section>
<p class="note">견적서에 쓰는 단가로 이 집 도면의 물량을 셈한 금액입니다. 벽지는 실크, 바닥은 강마루 기준이고 붙박이장, 중문, 에어컨은 뺐습니다. 낮게는 합지와 장판, 높게는 고급 벽지와 타일 모양 마루에 욕실 타일을 모두 뜯어내고 가스레인지를 인덕션으로 바꿀 때입니다.{' 도면에서 욕실을 1곳만 찾았지만 이 크기는 대개 2곳이라 2곳으로 셈했습니다.' if (t.get('_std') or {}).get('욕실채움') else ''} 문 교체는 문·현관에, 걸레받이는 바닥에 들어 있습니다. 샷시·필름·베란다는 집지니가 보낸 견적서의 평당 가운데값입니다. 실측 뒤 확정, 부가세 10% 별도. {TODAY} 기준.</p>
</main>
"""
    rec = {"url": url, "단지": name, "평형": tn, "전용": e, "공급평": round(py, 1), "올수리기본": int(round(base[1], -4)), "낮게": int(round(base[0], -4)), "높게": int(round(base[2], -4)),
           "샷시포함": int(round(full[1], -4)), "코디비": int(round(codi, -4)), "턴키추정": int(round(turn, -4)),
           "누수": [[a, int(round(x["tot"], -4))] for a, _b, x in LK], "경매": {A_GOAL[g]: [int(round(AU[g]["lo"], -4)), int(round(AU[g]["mid"], -4)), int(round(AU[g]["hi"], -4))] for g in AU}}
    # 2026-11-27 대표 승인: 같은 단지 평형 쪽끼리 글이 93% 같아(서로 다른 단지 평형끼리도 84%) 구글 「대량 생성 콘텐츠」로 사이트 전체 순위가 깎일 위험
    #   → 평형 쪽은 고객용으로 두고 대표 주소를 단지 대문으로(사이트 지도에서도 빠짐). 도면·공종 금액은 대문에 평형별로 모은다.
    return url, head(url, title, desc, ld, 2, kw, canon=f"{SITE}apt/{code}/") + body + foot(2), rec


ACB = None
def acb_key(code):
    """아관비(관리비 비교) 자료 파일 이름 — data/acb/index.json (2026-11-21)"""
    global ACB
    if ACB is None:
        p = os.path.join(ROOT, "data", "acb", "index.json")
        ACB = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
    e = ACB.get(code)
    return e[5] if e else None


def acb_html(code, depth):
    k = acb_key(code)
    if not k:
        return ""
    up = "../" * depth
    return (f'<section class="acb" data-c="{code}" data-f="{esc(k)}" data-root="{up}"></section>'
            f'<link rel="stylesheet" href="{up}assets/acb/acb.css?v=20261122h"><script src="{up}assets/acb/acb.js?v=20261122j" defer></script>')


NEAR = {}   # 단지번호 → 같은 시·구 이웃 단지 [(번호, 이름, 동, 연도, 세대)] — main 이 먼저 채운다


def near_html(code, loc):
    """2026-12-11 구글 「등록 안 된 쪽」 10,455개 원인 점검: 단지 대문 4,375쪽이 아파트별 공사비 목록 한 쪽(링크 4,453개)으로만 이어져
    구글이 대문을 찾아도 차례를 뒤로 미뤘다(발견됨·색인 안 함). → 같은 구의 이웃 단지 8곳을 대문끼리 서로 잇는다."""
    nb = NEAR.get(code) or []
    if not nb: return ""
    li = "".join(f'<li><a href="../{c}/">{esc(n)} 인테리어 비용</a> <small>{esc(dg)}{yh(y, h, " · ", 3)}</small></li>' for c, n, dg, y, h in nb)
    return f'<section id="near"><h2>{esc(loc)} 다른 단지 공사비</h2><ul class="pts">{li}</ul></section>'


CASES = []   # 실견적 목록 — main 이 채운다
TRADE_LINKS = [("bath", "욕실"), ("dobae", "도배"), ("floor", "바닥"), ("kitchen", "주방·싱크대"), ("window", "창호(샷시)"), ("tile", "타일")]


def money_html(name, loc, ts):
    """2026-12-11 대표 「인테리어 쪽 노출을 높이고 싶다」: 단지 대문 4,375쪽이 평형별·공종별 비용 쪽과 실견적으로 거의 이어지지 않아
    (공종별 쪽은 들어오는 링크 1~2개, 평형별 22개) 구글이 그 쪽들을 약하게 봤다 → 대문마다 같은 평형 비용·공종 단가·가까운 실견적을 잇는다."""
    pys = []
    for t in ts:
        k = int(round(supply(t) / 3.3058))
        if k and k not in pys and os.path.exists(os.path.join(ROOT, "py", f"{k}py.html")): pys.append(k)
    li = "".join(f'<li><a href="../../py/{k}py.html">{k}평 인테리어 비용</a> <small>{k}평대 아파트 올수리 금액 비교</small></li>' for k in sorted(pys)[:4])
    tl = " · ".join(f'<a href="../../trade/{s}.html">{esc(n)}</a>' for s, n in TRADE_LINKS if os.path.exists(os.path.join(ROOT, "trade", f"{s}.html")))
    if tl: li += f'<li>공종별 실견적 단가: {tl}</li>'
    cs = near_cases(loc, CASES)
    if len(cs) < 3:
        sido = loc.split(" ")[0]
        ty = [supply(t) / 3.3058 for t in ts] or [0]
        more = sorted([c for c in CASES if c.get('file') and c not in cs and c['region'].startswith(sido) and c.get('py')], key=lambda c: min(abs(float(c['py']) - y) for y in ty))
        cs = cs + more[:3 - len(cs)]
    cl = "".join(f'<li><a href="../../{esc(c["file"])}">{esc(c["region"])} {float(c["py"]):g}평 실견적 {man(c["total"])}</a></li>' for c in cs if c.get('file'))
    if not li and not cl: return ""
    # 2026-12-11 대표 「지역 쪽은 미끼용으로, 잘 안 보이는 곳에」 — 메뉴 대신 대문 맨 아래 작은 이음 한 줄로만 지역 쪽을 잇는다
    rg = region_map().get(loc)
    rl = (f'<p class="note"><a href="../../region/{rg["slug"]}.html">{esc(rg["label"])} 아파트 인테리어 비용</a></p>'
          if rg and os.path.exists(os.path.join(ROOT, "region", rg["slug"] + ".html")) else '')
    return (f'<section id="money"><h2>{esc(name)} 공사비, 다른 집과 비교</h2><ul class="pts">{li}</ul>'
            + (f'<h3>가까운 지역 실견적</h3><ul class="pts">{cl}</ul><p class="note">집지니가 고객에게 실제로 보낸 견적서입니다. 상표·수량·단가를 줄마다 공개합니다.</p>' if cl else '') + rl + '</section>')


_RM = None
_RF = None


def room_fix(code, tn):
    """data/apt/rooms_fix.json — 도면(대개 기본형)으로 센 방 수와 다른 확장형 평면이 있는 평형 (2026-12-14 베르디움더퍼스트 86B 제보)"""
    global _RF
    if _RF is None:
        p = os.path.join(ROOT, "data", "apt", "rooms_fix.json")
        try: _RF = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
        except Exception: _RF = {}
    return ((_RF.get(code) or {}).get(str(tn)) or {}) if isinstance(_RF.get(code), dict) else {}


def rooms_txt(code, t, sm, mode):
    """방·욕실 표기. 확장형이 따로 있으면 확장형을 앞에, 기본형을 함께 쓴다."""
    fx = room_fix(code, t.get('이름'))
    ex, bs = fx.get('확장형') or {}, fx.get('기본형') or {}
    b_room, b_bath = bs.get('방', sm.get('방', '-')), bs.get('욕실', sm.get('욕실', '-'))
    if not ex:
        return f"{b_room} / {b_bath}" if mode == 'cell' else f"방 {b_room} · 욕실 {b_bath}"
    e_room, e_bath = ex.get('방', b_room), ex.get('욕실', b_bath)
    if mode == 'cell':
        return f"{e_room} / {e_bath}<small>확장형 · 기본형 {b_room} / {b_bath}</small>"
    return f"방 {e_room} · 욕실 {e_bath}(확장형) · 기본형 방 {b_room} · 욕실 {b_bath}"


def region_map():
    """tools/region_pages.py 가 만든 「지역(시·구) → 지역 쪽 주소」 표"""
    global _RM
    if _RM is None:
        p = os.path.join(ROOT, "data", "region-map.json")
        _RM = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
    return _RM


def apt_page(code, row, d, pr, nq):
    name, loc, dong, year, hh = d['단지'], row[2], row[3], row[4], row[5]
    ts = d['평형']
    items = []
    for t in ts:
        py, rows, base, full = cost(t, pr)
        sm = (t.get('plan') or {}).get('sum') or {}
        items.append((t, base, full, sm))
    lo = min(b[1] for _, b, _, _ in items); hi = max(b[1] for _, b, _, _ in items)
    url = f"{SITE}apt/{code}/"
    rng = man(lo) if lo == hi else f"{man(lo)} ~ {man(hi)}"
    title = f"{name} 인테리어 비용 {rng} — {areas(ts)}평형별 셀인대행·반셀프 인테리어 | 집지니"
    desc = f"{loc} {dong} {name}{yh(year, hh, ', ', 2)} 평형별 올수리 리모델링 예상 공사비 {rng}(부가세 별도). 셀인·셀인대행·반셀프 인테리어·직영 비용, 누수 복구비·경매 수리비와 집지니 도면. 평형 {", ".join(U.paren(t) for t in ts[:4])}{f" 외 {len(ts) - 4}개" if len(ts) > 4 else ""}."
    kw = ", ".join([f"{name} 인테리어", f"{name} 인테리어 비용", f"{name} 올수리", f"{name} 리모델링", f"{name} 셀인", f"{name} 셀인대행", f"{name} 반셀인", f"{name} 반셀프 인테리어", f"{name} 누수", f"{name} 경매", f"{name} 도면", f"{name} 평면도"] + [f"{name} {t['이름']} 인테리어" for t in ts[:6]] + [f"{name} {a}㎡" for a in dict.fromkeys(int(float(t.get("전용") or 0)) for t in ts[:6]) if a] + [f"{name} {p}평" for p in dict.fromkeys(U.py(t) for t in ts[:6]) if p] + ["셀인", "셀인대행", "반셀인", "반셀프 인테리어", "셀프 인테리어", "직영 인테리어", "올수리 비용"])
    ans = f"{name}({loc} {dong}{yh(year, hh, ', ', 3)})은 집지니 도면이 있는 평형 {len(ts)}개의 올수리 기본 예상 공사비가 {rng}입니다(샷시·필름·베란다 제외, 부가세 별도). 셀인대행(반셀프 인테리어)으로 직접 거래하면 업체 턴키보다 약 30% 적게 듭니다."
    ld = [crumb([("집지니", SITE), ("아파트별 공사비", SITE + "apt/"), (name, url)]), {**complex_ld(name, loc, dong, hh, url), "accommodationFloorPlan": [floor_plan(name, t, sm) for t, _b, _f, sm in items]}]
    tr = "".join(f'<tr><td><a href="{slug(t["이름"])}.html"><b>{esc(t["이름"])}</b></a>{f"<small>공급 약 {U.py(t)}평</small>" if U.py(t) else ""}<small>{form(t) if form(t) != "구분 전" else "형 구분 전"}</small></td><td class=n>{U.area(t)}㎡</td><td class=n>{rooms_txt(code, t, sm, "cell")}</td><td class=n><b>{man(b[1])}</b>{f"<small>확장형 {ext_txt(t, b[1])}</small>" if ext_txt(t, b[1]) else ""}</td><td class=n>{man(f[1])}</td></tr>' for t, b, f, sm in items)
    # 2026-11-22 대표 승인(방안 가): 구글이 단지별 경매·누수 쪽을 닮은꼴로 보고 색인을 거절 → 그 숫자를 대문 한 쪽에 합쳐 대문을 두껍게 하고,
    #   따로 있던 auction.html·leak.html 은 대문을 대표 주소(canonical)로 가리킨다.
    arows = [(t, {g: auction_calc(t, pr, year, g) for g in ('rent', 'basic', 'full')}) for t in ts]
    atr = "".join(f'<tr><td><b>{esc(t["이름"])}</b>{U.small(t)}</td>'
                  + "".join(f'<td class=n>{man(x[g]["mid"])}<small>{man(x[g]["lo"])}~{man(x[g]["hi"])}</small></td>' for g in ('rent', 'basic', 'full'))
                  + f'<td class=n><a href="../../auction/?apt={code}&amp;t={esc(str(t["이름"]))}">계산</a></td></tr>' for t, x in arows)
    ltr = ""
    for t in ts:
        LK = leak_cases(t, pr['items'])
        if not LK: continue
        mn = min(LK, key=lambda z: z[2]['tot']); mx = max(LK, key=lambda z: z[2]['tot'])
        ltr += (f'<tr><td><b>{esc(t["이름"])}</b>{U.small(t)}</td><td class=n>{man(mn[2]["tot"])}<small>{esc(mn[0])} · 약 {mn[2]["days"]}일</small></td>'
                f'<td class=n>{man(mx[2]["tot"])}<small>{esc(mx[0])} · 약 {mx[2]["days"]}일</small></td><td class=n><a href="../../leak/?apt={code}&amp;t={esc(str(t["이름"]))}">산정서</a></td></tr>')
    # 2026-11-27 대문을 이 단지에만 있는 내용으로: 평형별 집지니 도면(방 이름·면적) + 공종 × 평형 금액 표
    figs = "".join(f'<figure class="plan"><a href="{slug(t["이름"])}.html">{plan_pic(code, name, t, True)}</a><figcaption><b>{esc(t["이름"])}</b> · {U.sub(t)}{form_cap(t)}{pending(t)} · {rooms_txt(code, t, sm, "line")} · '
                   + rooms_fold(t)
                   + '</figcaption></figure>' for t, b, f, sm in items[:6])
    cols = items[:5]
    cm = {str(t['이름']): {r[0]: r[2] for r in cost(t, pr)[1]} for t, _b, _f, _s in cols}
    mtr = "".join(f'<tr><td>{esc(k)}</td>' + "".join(f'<td class=n>{man(cm[str(t["이름"])].get(k, 0))}</td>' for t, _b, _f, _s in cols) + '</tr>' for k in ORDER if any(cm[str(t["이름"])].get(k) for t, _b, _f, _s in cols))
    matrix = ('<section id="trades"><h2>' + esc(name) + ' 평형별 공종 금액</h2><div style="overflow-x:auto"><table class="tb"><thead><tr><th>공종</th>'
              + "".join(f'<th class=n>{esc(t["이름"])}{U.small(t)}</th>' for t, _b, _f, _s in cols) + '</tr></thead><tbody>' + mtr + '</tbody></table></div>'
              + f'<p class="note">견적서에 쓰는 단가로 평형마다 도면의 물량을 셈한 금액입니다. 철거·준비에는 보양, 폐기물, 운반, 마감이 들어 있습니다. 문 교체는 문·현관에, 걸레받이는 바닥에 들어 있습니다. 샷시·필름·베란다는 집지니가 보낸 견적서의 평당 가운데값입니다. 부가세 10% 별도.</p></section>')
    thin = len(ts) < 2 and not (str(year or '').strip() and str(hh or '').strip())   # 평형 하나에 준공·세대수도 없는 대문은 색인 제외
    body = f"""<main class="ap">
<nav class="crumb"><a href="../">아파트별 공사비</a> › <span>{esc(loc)}</span> › <span>{esc(name)}</span></nav>
<h1>{esc(name)} 인테리어 비용</h1>
<p class="kw">평형별 올수리 · 리모델링 · 셀인 · 셀인대행 · 반셀프 인테리어 · 직영 · 누수 · 경매 수리비</p>
<p class="sub">{esc(loc)} {esc(dong)} · {yh(year, hh, ' · ', 1)}집지니 도면 {len(ts)}개 평형</p>
<p class="ans">{esc(ans)}</p>
<section>
  <table class="tb"><thead><tr><th>평형</th><th class=n>전용</th><th class=n>방 / 욕실</th><th class=n>올수리 기본</th><th class=n>샷시 포함</th></tr></thead><tbody>{tr}</tbody></table>
  <p class="note">올수리 기본은 샷시·필름·베란다를 뺀 금액, 부가세 10% 별도. 기본형·확장형은 집지니 도면이 어느 쪽인지 적은 것이며, 실제 세대가 확장했는지는 이 표시로 알 수 없습니다. 평형을 누르면 도면과 공종별 금액, 셀인(셀프 인테리어)·반셀인(반셀프)·직영 인테리어로 할 때의 비용이 나옵니다.</p>
  <div class="cta"><a class="go" href="../../req/?apt={code}">우리 집 견적서 받기<small>무료 · 24시간 안에</small></a><a href="../../cad.html?apt={code}">도면에서 바꿀 곳 골라 보기<small>무료 · 방마다 물량이 나옵니다</small></a></div>
</section>
<section id="plans"><h2>{esc(name)} 평형별 집지니 도면</h2><div class="plans">{figs}</div><!--DATALINK--><p class="note">업무에 쓰실 방별 넓이와 물량표, 스케치업 파일은 <a href="../../data.html" style="text-decoration:underline">집지니 데이터</a>에서 드립니다.</p><!--/DATALINK--></section>
{matrix}
{acb_html(code, 2)}
<section>
  <h2>{esc(name)} 공사 전에 먼저 볼 곳</h2>
  <ul class="pts">{"".join(f"<li>{esc(x)}</li>" for x in age_notes(year, hh))}</ul>
</section>
<section id="auction">
  <h2>{esc(name)} 경매 수리비</h2>
  <div style="overflow-x:auto"><table class="tb"><thead><tr><th>평형</th><th class=n>임대 놓기 · {A_DAYS['rent']}</th><th class=n>기본 수리 · {A_DAYS['basic']}</th><th class=n>올수리 · {A_DAYS['full']}</th><th class=n></th></tr></thead><tbody>{atr}</tbody></table></div>
  <p class="note">경매로 낙찰받을 때의 수리비입니다. 가운데 값 아래 작은 글씨는 범위. 상태 「보통」 기준, 입주 청소 포함, 부가세 10% 별도. 안을 못 봤다면 높은 쪽 값으로 입찰 상한을 잡으세요.</p>
</section>
{('<section id="leak"><h2>' + esc(name) + ' 누수 복구 비용</h2>' + leak_risk_html(code, name, year) + '<h3>평형별 복구 비용</h3><div style="overflow-x:auto"><table class="tb"><thead><tr><th>평형</th><th class=n>가장 가벼운 경우</th><th class=n>가장 큰 경우</th><th class=n></th></tr></thead><tbody>' + ltr + '</tbody></table></div><p class="note">이 단지 평형 도면의 방 크기로 계산했습니다. 원인 세대의 일상생활배상책임 보험에 낼 산정서를 바로 만들 수 있습니다. 부가세 10% 별도.</p></section>') if ltr else ""}
{support_html(code, name, loc, year, hh, tuple(WARNK) if ltr else ())}
{money_html(name, loc, ts)}
{near_html(code, loc)}
</main>
"""
    hd = head(url, title, desc, ld, 2, kw)
    if thin: hd = hd.replace('<link rel="canonical"', '<meta name="robots" content="noindex,follow">\n<link rel="canonical"', 1)
    return url, hd + body + foot(2)


def has_leak(d, pr):
    """이 단지에 누수 쪽(leak.html)이 만들어지는가 — 없으면 링크도 걸지 않는다."""
    return any(leak_cases(t, pr['items']) for t in d['평형'])


def leak_apt_page(code, row, d, pr):
    name, loc, dong, year, hh = d['단지'], row[2], row[3], row[4], row[5]
    I = pr['items']; url = f"{SITE}apt/{code}/leak.html"
    rows, allv = [], []
    for t in d['평형']:
        LK = leak_cases(t, I)
        if not LK: continue
        allv += [x['tot'] for _a, _b, x in LK]
        rows.append((t, LK))
    if not rows: return None
    lo, hi = min(allv), max(allv)
    title = f"{name} 누수 복구 비용 {man(lo)}~{man(hi)} — 평형별 천장·벽·바닥·욕실 방수 | 집지니"
    desc = f"{loc} {dong} {name} 누수 복구 공사비를 평형 도면으로 계산했습니다. 윗집 누수 천장 도배, 원인 모를 누수 탐지, 마루 교체, 욕실 방수 재시공 {man(lo)}~{man(hi)}(부가세 별도)."
    kw = ", ".join([f"{name} 누수", f"{name} 누수 비용", f"{name} 누수 복구", f"{name} 천장 누수", f"{name} 욕실 방수", "아파트 누수 복구 비용", "윗집 누수 도배", "누수 탐지 비용", "욕실 방수 비용", "누수 보험 견적"])
    ans = f"{name} 누수 복구 비용은 평형과 젖은 범위에 따라 약 {man(lo)}에서 {man(hi)}입니다(부가세 별도). 거실 천장만 젖은 보통 누수는 건조 3일과 석고·도배로 끝나고, 원인을 모르면 탐지비가, 욕실이 원인이면 방수 재시공비가 더해집니다."
    qa = [(f"{name} 윗집 누수로 천장이 젖으면 복구 비용은 누가 내나요?", "원인 세대가 내는 것이 원칙이고, 그 집의 일상생활배상책임 보험으로 처리하는 경우가 많습니다. 보험사에 낼 산정서는 집지니 누수 복구 공사비 산정서로 바로 만들 수 있습니다."),
          (f"{name} 누수 복구는 며칠 걸리나요?", "젖은 곳을 3~5일 말린 뒤 석고·도배·바닥을 합니다. 마르기 전에 도배하면 곰팡이가 다시 올라옵니다."),
          ("욕실 방수 재시공은 얼마인가요?", f"바닥 타일 철거·액체 방수 2회·타일 재시공·48시간 물 채움 시험까지 약 {man(I['demo_day']['price'] + I['bath_wp']['price'] + 250000 + I['tile_day']['price'] * 1.5 + I['helper_day']['price'])}입니다(욕실 1곳, 부가세 별도).")]
    ld = [crumb([("집지니", SITE), ("아파트별 공사비", SITE + "apt/"), (name, f"{SITE}apt/{code}/"), ("누수 복구 비용", url)]), faq(qa), complex_ld(name, loc, dong, hh, f"{SITE}apt/{code}/")]
    parts = []
    for t, LK in rows:
        tn = str(t['이름'])
        parts.append(f'<h3><a href="{slug(tn)}.html">{esc(tn)}</a> <small>{U.sub(t)}</small></h3><table class="tb"><tbody>'
                     + "".join(f'<tr><td>{esc(a)} <small>{esc(b)}</small></td><td class=n>약 {x["days"]}일</td><td class=n><b>{man(x["tot"])}</b></td></tr>' for a, b, x in LK)
                     + f'</tbody></table><p class="note" style="margin-top:6px"><a href="../../leak/?apt={code}&amp;t={esc(tn)}">{esc(tn)} 도면으로 젖은 곳 골라 산정서 만들기</a></p>')
    body = f"""<main class="ap">
<nav class="crumb"><a href="../">아파트별 공사비</a> › <span>{esc(loc)}</span> › <a href="./">{esc(name)}</a> › <span>누수 복구 비용</span></nav>
<h1>{esc(name)} 누수 복구 비용</h1>
<p class="kw">천장 누수 · 벽 곰팡이 · 마루 교체 · 욕실 방수 · 누수 탐지 · 보험 산정서</p>
<p class="sub">{esc(loc)} {esc(dong)} · {yh(year, hh, ' · ', 1)}평형 {len(rows)}개</p>
<p class="ans">{esc(ans)}</p>
<section>{"".join(parts)}</section>
<section>{leak_risk_html(code, d["단지"], row[4])}</section>
{support_html(code, d["단지"], row[2], row[4], row[5], tuple(WARNK))}
<section class="qa"><h2>자주 묻는 질문</h2>{"".join(f"<h3>{esc(q)}</h3><p>{esc(a)}</p>" for q, a in qa)}</section>
<div class="cta"><a class="go" href="../../leak/?apt={code}">누수 복구 공사비 산정서 만들기<small>무료 · 보험 제출용</small></a><a href="auction.html">{esc(name)} 경매 수리비</a></div>
<p class="note">집지니 실견적 단가(도배 기술자 {I['wallpaper_day']['price']:,}원/품, 강마루 {I['floor_maru']['price']:,}원/㎡, 건조기 {I['dry_day']['price']:,}원/일 등)로 이 단지 평형 도면의 방 크기를 넣어 계산했습니다. 현장 상태에 따라 달라지며 부가세 10% 별도. {TODAY} 기준.</p>
</main>
"""
    return url, head(url, title, desc, ld, 2, kw, canon=f"{SITE}apt/{code}/") + body + foot(2)


def auction_apt_page(code, row, d, pr):
    name, loc, dong, year, hh = d['단지'], row[2], row[3], row[4], row[5]
    url = f"{SITE}apt/{code}/auction.html"
    rows = [(t, {g: auction_calc(t, pr, year, g) for g in ('rent', 'basic', 'full')}) for t in d['평형']]
    b = [x['basic']['mid'] for _t, x in rows]; lo, hi = min(b), max(b); age = rows[0][1]['basic']['age']
    rng = man(lo) if man(lo) == man(hi) else f"{man(lo)}~{man(hi)}"
    title = f"{name} 경매 수리비 {rng} — 낙찰 전 임대·기본·올수리 비용 | 집지니"
    desc = f"{loc} {dong} {name}{("(" + str(year) + "년, " + str(age) + "년 차)") if str(year or "").strip() else ""} 경매 물건 낙찰 전 수리비. 평형별 임대 놓기·기본 수리·올수리 범위와 입찰 상한 계산(부가세 별도)."
    kw = ", ".join([f"{name} 경매", f"{name} 경매 수리비", f"{name} 낙찰", f"{name} 인테리어 비용", "경매 수리비", "낙찰 후 인테리어", "경매 아파트 수리비", "입찰가 계산", "명도 후 수리"])
    ans = f"{name}을 경매로 낙찰받아 기본 수리(도배·바닥·욕실·주방·전기·필름)를 하면 평형에 따라 약 {rng}입니다(상태 보통, 입주 청소 포함, 부가세 별도). 안을 못 봤다면 높은 쪽 값으로 입찰 상한을 잡으세요."
    qa = [(f"{name} 경매 물건은 수리비를 얼마로 잡아야 하나요?", "안을 볼 수 없으니 한 값이 아니라 임대 놓기·기본 수리·올수리 세 단계 범위로 보고, 입찰 상한에는 높은 쪽 값을 넣습니다."),
          ("입찰 상한은 어떻게 정하나요?", "수리 뒤 시세 − 수리비(높은 값) − 취득세·명도비 등 그 밖의 비용 − 남길 금액이 입찰 상한입니다. 집지니 경매 수리비 계산에서 감정평가서를 올리면 자동으로 계산됩니다."),
          ("밀린 관리비도 떠안나요?", "밀린 관리비 가운데 공용 부분은 낙찰자가 떠안을 수 있습니다. 입찰 전 관리사무소에 체납액을 확인하세요.")]
    ld = [crumb([("집지니", SITE), ("아파트별 공사비", SITE + "apt/"), (name, f"{SITE}apt/{code}/"), ("경매 수리비", url)]), faq(qa), complex_ld(name, loc, dong, hh, f"{SITE}apt/{code}/")]
    tr = "".join(f'<tr><td><a href="{slug(t["이름"])}.html"><b>{esc(t["이름"])}</b></a>{U.small(t)}</td>'
                 + "".join(f'<td class=n>{man(x[g]["mid"])}<small>{man(x[g]["lo"])}~{man(x[g]["hi"])}</small></td>' for g in ('rent', 'basic', 'full'))
                 + f'<td class=n><a href="../../auction/?apt={code}&amp;t={esc(str(t["이름"]))}">계산</a></td></tr>' for t, x in rows)
    body = f"""<main class="ap">
<nav class="crumb"><a href="../">아파트별 공사비</a> › <span>{esc(loc)}</span> › <a href="./">{esc(name)}</a> › <span>경매 수리비</span></nav>
<h1>{esc(name)} 경매 수리비</h1>
<p class="kw">경매 낙찰 전 수리비 · 임대 놓기 · 기본 수리 · 올수리 · 입찰 상한 · 총 취득원가</p>
<p class="sub">{esc(loc)} {esc(dong)} · {(esc(year) + '년 사용승인 · ' + str(age) + '년 차') if str(year or '').strip() else '사용승인 연도 미확인'}{(' · ' + format(int(hh), ',') + '세대') if int(hh or 0) else ''}</p>
<p class="ans">{esc(ans)}</p>
<section>
  <div style="overflow-x:auto"><table class="tb"><thead><tr><th>평형</th><th class=n>임대 놓기 · {A_DAYS['rent']}</th><th class=n>기본 수리 · {A_DAYS['basic']}</th><th class=n>올수리 · {A_DAYS['full']}</th><th class=n></th></tr></thead><tbody>{tr}</tbody></table></div>
  <p class="note">가운데 값 아래 작은 글씨는 범위입니다. 상태 「보통」 기준, 입주 청소 포함, 부가세 10% 별도.</p>
</section>
<section>
  <h2>이 단지 경매 물건에서 먼저 볼 곳</h2>
  <ul class="pts">{"".join(f"<li>{esc(x)}</li>" for x in age_notes(year, hh))}<li>밀린 관리비 가운데 공용 부분은 낙찰자가 떠안을 수 있습니다. 입찰 전 관리사무소에 체납액을 확인하세요.</li></ul>
</section>
<section class="qa"><h2>자주 묻는 질문</h2>{"".join(f"<h3>{esc(q)}</h3><p>{esc(a)}</p>" for q, a in qa)}</section>
<div class="cta"><a class="go" href="../../auction/?apt={code}">입찰 상한·총 취득원가 계산<small>감정평가서 올리면 자동 · 무료</small></a>{('<a href="leak.html">' + esc(name) + ' 누수 복구 비용</a>') if has_leak(d, pr) else ""}</div>
<p class="note">집지니가 견적서에 쓰는 단가로 이 집 도면의 물량을 셈한 값입니다. 샷시·필름·베란다는 보낸 견적서의 평당 가운데값으로 더했습니다. {TODAY} 기준.</p>
</main>
"""
    return url, head(url, title, desc, ld, 2, kw, canon=f"{SITE}apt/{code}/") + body + foot(2)


def index_page(groups, n_apt, n_type):
    url = SITE + "apt/"
    title = f"아파트별 인테리어 비용 — 셀인대행·반셀프 인테리어·올수리 {n_apt:,}개 단지 | 집지니"
    desc = f"서울·경기·인천 {n_apt:,}개 단지, {n_type:,}개 평형의 집지니 도면과 올수리 리모델링 예상 공사비. 셀인·셀인대행(반셀프 인테리어)·직영 비용, 누수 복구비와 경매 수리비를 우리 아파트 평형으로 확인하세요."
    ld = [crumb([("집지니", SITE), ("아파트별 공사비", url)])]
    parts = []
    for sido in ['서울', '경기', '인천']:
        gu = groups.get(sido) or {}
        if not gu:
            continue
        parts.append(f'<h2>{SIDO[sido]} <small>{sum(len(v) for v in gu.values()):,}개 단지</small></h2>')
        for g in sorted(gu):
            links = "".join(f'<a href="{c}/">{esc(n)}</a>' for c, n in sorted(gu[g], key=lambda x: x[1]))
            parts.append(f'<div class="gu"><h3>{esc(g)}</h3><p>{links}</p></div>')
    body = f"""<main class="ap">
<h1>아파트별 인테리어 비용</h1>
<p class="sub">서울·경기·인천 {n_apt:,}개 단지 · {n_type:,}개 평형 · 집지니가 다시 그린 도면과 올수리 예상 금액</p>
<div class="cta"><a class="go" href="../#f1">아파트 이름으로 바로 찾기</a></div>
{"".join(parts)}
</main>
"""
    return head(url, title, desc, ld, 1, "아파트 인테리어 비용, 아파트 올수리 비용, 아파트 리모델링 비용, 셀인, 셀인대행, 반셀인, 셀프 인테리어, 반셀프 인테리어, 직영 인테리어, 아파트 누수 복구 비용, 경매 수리비, 아파트 평면도, 인테리어 견적") + body + foot(1)


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    old = open(path, encoding="utf-8").read() if os.path.exists(path) else None
    if old != text:
        open(path, "w", encoding="utf-8").write(text)
        return 1
    return 0


def main():
    op = json.load(open(os.path.join(ROOT, "data", "plans", "open.json"), encoding="utf-8"))
    pr = json.load(open(os.path.join(ROOT, "data", "repair-prices.json"), encoding="utf-8"))
    m = re.search(r"실견적\s*(\d+)건", str(pr.get("source", "")))
    nq = int(m.group(1)) if m else 0
    STD = json.load(open(os.environ['STD_ALL'], encoding='utf-8'))   # 없으면 멈춘다 — 옛 셈(견적보다 작음)으로 되돌아가지 않게
    rq = os.path.join(ROOT, "data", "real-quotes.json")
    cases = json.load(open(rq, encoding="utf-8")).get("cases", []) if os.path.exists(rq) else []
    CASES[:] = [c for c in cases if c.get('file') and os.path.exists(os.path.join(ROOT, c['file']))]
    groups, keep, changed, n_type, made, recs = {}, set(), 0, 0, [], []
    # 이웃 단지 표 — 대문이 실제로 만들어지고 색인 제외(thin)가 아닌 단지만 잇는다
    live = []
    for row in op['목록']:
        p = os.path.join(ROOT, "data", "plans", row[0] + ".json")
        if not os.path.exists(p):
            continue
        try: dd = json.load(open(p, encoding="utf-8"))
        except Exception: continue
        nts = sum(1 for t in dd.get('평형') or [] if t.get('plan') and t['plan'].get('rooms') and t.get('도면') != '확장형')
        if not nts or (nts < 2 and not (str(row[4] or '').strip() and str(row[5] or '').strip())):
            continue
        live.append((row[0], dd.get('단지') or row[1], row[2], row[3], row[4], row[5]))
    bygu = {}
    for x in live: bygu.setdefault(x[2], []).append(x)
    def _yr(v):
        try: return int(str(v)[:4])
        except Exception: return 0
    for row in op['목록']:
        me = row[0]; pool = [x for x in bygu.get(row[2], []) if x[0] != me]
        pool.sort(key=lambda x: (x[3] != row[3], abs(_yr(x[4]) - _yr(row[4])) if _yr(x[4]) and _yr(row[4]) else 99, x[1]))
        NEAR[me] = [(c, n, dg, y, h) for c, n, _l, dg, y, h in pool[:8]]
    prebake(op['목록'])
    for row in op['목록']:
        code = row[0]
        p = os.path.join(ROOT, "data", "plans", code + ".json")
        if not os.path.exists(p):
            continue
        d = json.load(open(p, encoding="utf-8"))
        for t, s in zip(d.get('평형') or [], STD['단지'].get(code) or []):
            if s and s['이름'] == str(t['이름']): t['_std'] = dict(s, 공종=dict(zip(STD['CATS'], s['공종'])))
        X = {str(t['이름']): t['_std']['총'] for t in d.get('평형') or [] if t.get('도면') == '확장형' and t.get('_std')}
        for t in d.get('평형') or []:
            if t.get('도면') != '확장형' and str(t['이름']) + '확장' in X: t['_ext'] = X[str(t['이름']) + '확장']
        ts = [t for t in d.get('평형') or [] if t.get('plan') and t['plan'].get('rooms') and t.get('도면') != '확장형']      # 확장형 도면은 쪽을 따로 만들지 않는다(같은 주택형 쪽이 둘이 되지 않게). 도면 화면에서는 고를 수 있다
        if not ts:
            continue
        d['평형'] = ts
        seen = {"leak", "auction", "index"}
        for t in ts:
            s = slug(t['이름'])
            if s in seen:
                continue
            seen.add(s)
            url, txt, rec = type_page(code, row, d, t, pr, nq, ts, cases)
            rec.update({"단지번호": code, "지역": f"{row[2]} {row[3]}", "사용승인": row[4], "세대": row[5]}); recs.append(rec)
            changed += write(os.path.join(OUT, code, s + ".html"), txt); keep.update((os.path.join(code, s + ".html"), os.path.join(code, s + ".webp"))); n_type += 1
        url, txt = apt_page(code, row, d, pr, nq)
        changed += write(os.path.join(OUT, code, "index.html"), txt); keep.add(os.path.join(code, "index.html"))
        lp = leak_apt_page(code, row, d, pr)
        if lp:
            changed += write(os.path.join(OUT, code, "leak.html"), lp[1]); keep.add(os.path.join(code, "leak.html"))
        ap = auction_apt_page(code, row, d, pr)
        changed += write(os.path.join(OUT, code, "auction.html"), ap[1]); keep.add(os.path.join(code, "auction.html"))
        sido, gu = (row[2].split(" ", 1) + [""])[:2]
        groups.setdefault(sido, {}).setdefault(gu or sido, []).append((code, d['단지']))
        made.append(code)
    changed += write(os.path.join(OUT, "index.html"), index_page(groups, len(made), n_type)); keep.add("index.html")
    # 닫힌 단지·평형 쪽 지우기
    gone = 0
    for dp, _dn, fns in os.walk(OUT):
        for fn in fns:
            rel = os.path.relpath(os.path.join(dp, fn), OUT)
            if fn.endswith((".html", ".webp", ".tmp")) and rel not in keep:
                os.remove(os.path.join(dp, fn)); gone += 1
    # 기계가 읽는 표 — 인공지능 검색·데이터 인용용 (2026-11-17)
    meta = {"이름": "집지니 아파트별 인테리어 비용", "설명": "수도권 아파트 단지·평형별 올수리 예상 공사비, 셀인대행(반셀프 인테리어) 코디비, 누수 복구비, 경매 수리비. 올수리 기본은 집지니 견적서 단가 × 도면 물량, 샷시·필름·베란다는 실견적 평당 가운데값 × 공급 평수. 원, 부가세 별도.",
            "출처": SITE + "apt/", "기준일": TODAY, "실견적수": nq, "건수": len(recs), "목록": recs}
    changed += write(os.path.join(ROOT, "data", "apt-costs.json"), json.dumps(meta, ensure_ascii=False, separators=(",", ":")))
    import io
    b = io.StringIO(); w = csv.writer(b)
    w.writerow(["단지번호", "단지", "지역", "사용승인", "세대", "평형", "전용㎡", "공급평", "올수리기본", "낮게", "높게", "샷시포함", "코디비", "턴키추정", "경매_기본수리", "url"])
    for r in recs:
        w.writerow([r["단지번호"], r["단지"], r["지역"], r["사용승인"], r["세대"], r["평형"], r["전용"], r["공급평"], r["올수리기본"], r["낮게"], r["높게"], r["샷시포함"], r["코디비"], r["턴키추정"], r["경매"]["기본 수리"][1], r["url"]])
    changed += write(os.path.join(ROOT, "data", "apt-costs.csv"), "\ufeff" + b.getvalue())
    print(f"아파트별 쪽: 단지 {len(made):,} · 평형 {n_type:,} · 바뀜 {changed:,} · 지움 {gone} · 구운 그림 {BAKED[0]:,}장 {BAKED[1] / 1e6:.1f}MB")


if __name__ == "__main__":
    main()
