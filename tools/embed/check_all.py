# -*- coding: utf-8 -*-
"""끼워 넣기 화면 전수 시험. 본보기 고객사 쪽 안에서 실제로 마우스로 방을 누르고, 부모 창에 온 값을 면적표와 맞춰 본다.
   JJ_MIN=1000000 JJ_DAY=1000000 node tools/embed/serve.mjs <자료 폴더>   를 띄운 뒤
   python3 tools/embed/check_all.py <자료 폴더> <02_주택형별_요약.csv> [너비] [몇째/몇으로 나눔, 예 1/4]
   누르는 자리는 화면 자료가 아니라 원본 방 좌표에서 따로 구한다(격자가 어긋나면 걸리게)."""
import csv, json, os, sys
from playwright.sync_api import sync_playwright
from shapely.geometry import Polygon
from shapely.ops import polylabel, unary_union
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import build
D, W = sys.argv[1], int(sys.argv[3]) if len(sys.argv) > 3 else 390
S = {(r['단지 번호'], r['주택형 이름']): r for r in csv.DictReader(open(sys.argv[2], encoding='utf-8-sig'))}
A, B = map(int, (sys.argv[4] if len(sys.argv) > 4 else '1/1').split('/'))
two = lambda v: round(float(v) + 1e-9, 2)
n = taps = 0; bad = []; hidden = []; err = []
with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path=os.environ.get('CHROME', '/usr/bin/google-chrome'), args=['--no-sandbox']); g = b.new_page(viewport={'width': W, 'height': 900}); g.set_default_timeout(120000)
    g.on('pageerror', lambda e: err.append(str(e))); g.goto('http://127.0.0.1:8803/')
    g.evaluate("addEventListener('message', e => { if (e.data && (e.data.신호 === '고름' || e.data.신호 === '확정')) { window.온 = e.data.값; window.수 = (window.수 || 0) + 1 } })")
    f = [x for x in g.frames if x != g.main_frame][0]; f.wait_for_selector('#q')
    for r in json.load(open(os.path.join(D, '찾기.json'), encoding='utf-8'))[A - 1::B]:
        c = r['c']; src = build.J('plans', c + '.json')['평형']
        f.evaluate("document.getElementById('re1').click()"); f.fill('#q', ''); f.fill('#q', r['주소']); f.click('#ff button')
        hit = f.locator('#hits button'); f.wait_for_function('a => [...document.querySelectorAll("#hits span")].some(x => x.textContent === a)', arg=r['주소'])
        names = [' '.join(z.split()) for z in hit.locator('b').all_inner_texts()]; nm = ' '.join(r['이름'].split()); k = names.index(nm) if nm in names else None
        if k is None: bad.append((c, '주소로 찾기 실패')); continue
        hit.nth(k).click()
        for i, t in enumerate(src):
            if len(src) > 1:
                f.wait_for_selector('#types button', state='attached')
                if n and f.locator('#re2').is_visible(): f.click('#re2')
                f.wait_for_selector(f'#types button[data-i="{i}"]'); f.click(f'#types button[data-i="{i}"]')
            f.wait_for_function("([n,i]) => !document.getElementById('s3').hidden && document.getElementById('tn').textContent === n", arg=[t['이름'], i])
            n += 1; p = t['plan']; R = S[c, t['이름']]; F = build.frame(p); g.evaluate('window.수 = 0')
            if (f.locator('#pend').is_visible()) != (R['등급'] == '검수 전'): bad.append((c, t['이름'], '검수 전 표시 다름'))
            f.click('#all'); g.wait_for_function('window.수 >= 1'); last = g.evaluate('window.온')
            if two(last['넓이합']) != two(R['마루 대상 넓이 합: 복도·알파룸 넣음(㎡)']): bad.append((c, t['이름'], '마루 모두', last['넓이합'], R['마루 대상 넓이 합: 복도·알파룸 넣음(㎡)']))
            f.click('#none'); g.wait_for_function('window.수 >= 2'); n0 = 2; P = [Polygon(q['pts']).buffer(0) for q in p['rooms']]; order = sorted(range(len(P)), key=lambda k: p['rooms'][k]['area']); want = 0; bal = 0
            tap = []
            for z, k in enumerate(order):
                q = p['rooms'][k]
                if q['kind'] == '피트' or q['area'] <= 0: continue
                near = [P[o] for o in order[:z] if p['rooms'][o]['kind'] != '피트' and P[o].intersects(P[k])]; free = P[k].difference(unary_union(near)) if near else P[k]   # 작은 방과 겹친 자리는 빼고
                if free.geom_type != 'Polygon' and not free.is_empty: free = max((u for u in free.geoms if u.geom_type == 'Polygon'), key=lambda u: u.area, default=free)
                taps += 1; want += round(q['area'] * 100); bal += round(q['area'] * 100) * (q['kind'] == '발코니')
                if free.is_empty or free.area < 9: hidden.append((c, t['이름'], q['name'], q['area'])); tap.append([k + 1, None, None]); continue
                a = polylabel(free, 1); tap.append([k + 1, (a.x - F[0]) / (F[2] - F[0]), (a.y - F[1]) / (F[3] - F[1])])
            miss = f.evaluate("""L => L.filter(([k, x, y]) => { const c = document.getElementById('cv'), b = c.getBoundingClientRect(), box = () => document.querySelector('[data-k=r' + k + ']');
              if (x === null) box() && box().click(); else c.dispatchEvent(new MouseEvent('click', {clientX: b.left + x * b.width, clientY: b.top + y * b.height, bubbles: true})); return !(box() && box().checked) }).map(l => l[0])""", tap)
            n0 += len(tap) - len(miss); bad += [(c, t['이름'], p['rooms'][k - 1]['name'], p['rooms'][k - 1]['area'], '눌러도 안 골라짐') for k in miss]
            g.wait_for_function('n => window.수 >= n', arg=n0); v = g.evaluate('window.온')
            inside = sum(round(q['넓이'] * 100) for q in v['방'] if q['종류'] not in ('발코니', '실외기실')) / 100
            if two(inside) != two(R['방 넓이 합(㎡)']) or two(v['발코니넓이']) != two(R['발코니 넓이 합(㎡)']) or round(v['넓이합'] * 100) != want: bad.append((c, t['이름'], '모두 고른 합', inside, R['방 넓이 합(㎡)'], v['발코니넓이'], R['발코니 넓이 합(㎡)']))
            if f.evaluate('document.documentElement.scrollWidth > innerWidth'): bad.append((c, t['이름'], '가로로 넘침'))
print('너비', W, '주택형', n, '방 누름', taps, '겹쳐서 도면에서는 못 누르고 목록으로 고른 방', hidden, '어긋남', len(bad), '화면 오류', err[:3])
for x in bad[:40]: print(x)
sys.exit(bool(bad or err))
