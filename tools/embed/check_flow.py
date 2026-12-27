# -*- coding: utf-8 -*-
"""끼워 넣기 화면 동작 시험: 도메인 막기, 신호, 금액, 1건 세기, 끊김·표 만료, 키보드, 발코니.
   node tools/embed/serve.mjs <자료 폴더> 를 띄운 뒤  python3 tools/embed/check_flow.py
   서버 담당의 가짜 서버로 돌릴 때: JJ_TO=http://127.0.0.1:8822/ JJ_KEY=<홈페이지 열쇠> 를 함께 준다(8802 로 가는 부름을 그쪽으로 돌린다)."""
import json, os, sys, urllib.request, urllib.parse
from playwright.sync_api import sync_playwright
API = 'http://127.0.0.1:8802/'; TO = os.environ.get('JJ_TO'); KEY = os.environ.get('JJ_KEY', 'local-sample-key'); res = []
def t(name, ok, more=''): res.append(bool(ok)); print('통과' if ok else '실패', name, '' if ok else more)
with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path=os.environ.get('CHROME', '/usr/bin/google-chrome'), args=['--no-sandbox'])
    def page(url='http://127.0.0.1:8803/', hook=None, wait='#q', w=390, ctx=None):
        c = ctx or b.new_context(viewport={'width': w, 'height': 844}); c.set_default_timeout(90000); g = c.new_page(); g.er = []; g.on('pageerror', lambda e: g.er.append(str(e)))
        if TO or KEY != 'local-sample-key':
            def go(r):
                q = r.request; r.continue_(url=q.url.replace(API, TO or API), post_data=(q.post_data or '').replace('local-sample-key', KEY) or None)
            c.route(API + '**', go)
        if hook: hook(c, g)
        g.add_init_script("if (window === top) { window.온 = []; addEventListener('message', e => { if (e.data && e.data.집지니) 온.push(e.data) }) }"); g.goto(url)
        f = next((x for x in g.frames if x != g.main_frame), None)
        if wait: f.wait_for_selector(wait)
        return g, f
    def pick(f, q, i=None):
        f.fill('#q', q); f.wait_for_selector('#hits button'); f.locator('#hits button').first.click()
        if i is not None: f.wait_for_selector(f'#types button[data-i="{i}"]'); f.click(f'#types button[data-i="{i}"]')
        f.wait_for_selector('#s3:not([hidden])')
    last = lambda g, s: g.evaluate('s => (온.filter(x => x.신호 === s).slice(-1)[0] || {}).값', s)
    def done(g, f):
        n = g.evaluate("온.filter(x => x.신호 === '확정').length"); f.click('#done'); g.wait_for_function("n => 온.filter(x => x.신호 === '확정').length > n", arg=n); return last(g, '확정')
    A = '청학로68번길 23'

    # 도메인
    g, f = page('http://127.0.0.1:8804/', wait='#off:not([hidden])'); f.wait_for_function("document.getElementById('off').textContent.includes('이 홈페이지에서는')"); t('등록되지 않은 홈페이지에서는 막힘', f.locator('#app').is_hidden())
    g = b.new_page(); g.goto('http://127.0.0.1:8801/embed/plan.html'); t('화면 주소를 바로 열면 막힘', '등록된 홈페이지' in g.inner_text('#off'))
    g, f = page(); tk = g.evaluate("k => fetch('http://127.0.0.1:8802/?m=open', {method: 'POST', body: JSON.stringify({열쇠: k})}).then(r => r.json()).then(j => j.표)", 'local-sample-key')
    e, _ = page('http://127.0.0.1:8804/', wait=None); e.evaluate("t => { document.body.innerHTML = '<iframe id=z src=\"http://127.0.0.1:8801/embed/plan.html\"></iframe>'; const z = document.getElementById('z'); addEventListener('message', m => m.source === z.contentWindow && m.data.신호 === '준비' && z.contentWindow.postMessage({집지니: 1, 신호: '시작', 표: t}, '*')) }", tk)
    e.wait_for_timeout(900); z = [x for x in e.frames if 'plan.html' in x.url][0]; t('훔친 표를 다른 홈페이지에서 써도 막힘', z.locator('#app').is_hidden() and '이 홈페이지에서는' in z.inner_text('#off'))
    t('고객사 쪽에서 자료를 직접 부르면 막힘', g.evaluate("t => fetch('http://127.0.0.1:8802/?m=find&q=청학로', {headers: {'x-jj-ticket': t}}).then(r => r.ok, () => false)", tk) is False)

    # 신호·금액
    pick(f, A); f.click('#all'); g.wait_for_function("온.some(x => x.신호 === '고름')"); v = last(g, '고름')
    t('마루 모두 = 71.68', v['넓이합'] == 71.68, v); t('상자 계산', v['자재']['상자'] == 39 and v['자재']['금액'] == round(39 * 1.93 * 45000), v['자재'])
    g.evaluate("도면.단가({안내: '<b>글자</b>', 상품: [{번호: 'x', 이름: '<img src=x onerror=alert(1)>', 단가: 1000, 여유율: 0}, {번호: 'y', 이름: '빠질 것', 단가: -5}]})"); f.wait_for_function("document.getElementById('money').textContent === '71,680원'")
    t('단가 바꾸기, 이상한 값은 빠짐', f.locator('#goods option').count() == 1); t('넘긴 글자는 글자로만', f.locator('#app img').count() == 0 and f.inner_text('#gn') == '<b>글자</b>')
    t('높이 신호', abs(g.evaluate("document.querySelector('iframe').offsetHeight") - f.evaluate("document.getElementById('app').offsetHeight + 8")) <= 2)
    t('화면 안에 두루마리 막대 없음', f.evaluate('document.documentElement.scrollHeight <= innerHeight + 1'))
    t('좌표·척도가 내려오지 않음', g.evaluate("1") and not any(k in f.evaluate("t => fetch('http://127.0.0.1:8802/?m=plan&c=A47296507&i=0', {headers: {'x-jj-ticket': t}}).then(r => r.text())", tk) for k in ('pts', 'mmpp', '좌표', '벽선')))

    # 1건
    v1 = done(g, f); t('확정 번호 받음', v1['확정번호'], v1); v2 = done(g, f)
    if not TO:
        log = lambda: json.load(urllib.request.urlopen(API + urllib.parse.quote('기록')))
        L = log(); t('같은 방문자·같은 주택형 두 번째는 세지 않음', [x['인정'] for x in L[-2:]] == [True, False] and L[-1]['까닭'] == '30분 안 같은 주택형', L[-2:]); t('서버가 넓이를 다시 셈', L[-1]['넓이합'] == 71.68)
    # 끊김: 고객은 계속, 기록은 다시 보냄
    g.context.route('**/?m=done', lambda r: r.abort()); v3 = done(g, f); t('서버가 끊겨도 값은 넘어감', v3['넓이합'] == 71.68 and v3['확정번호'] is None); t('못 보낸 기록을 간직', f.evaluate("JSON.parse(localStorage.jj_wait).length") == 1); g.context.unroute('**/?m=done')
    g2, f2 = page(ctx=g.context); f2.wait_for_function("localStorage.jj_wait === '[]'"); g2.wait_for_timeout(400); t('다시 열면 보냄', f2.evaluate("localStorage.jj_wait") == '[]')
    # 표 만료
    st = {'n': 0}
    def once(r):
        st['n'] += 1
        if st['n'] == 1: r.fulfill(status=401, body='{}', headers={'Access-Control-Allow-Origin': 'http://127.0.0.1:8801'})
        else: r.fallback()
    g2.context.route('**/?m=types*', once); pick(f2, A); t('표가 지나면 새로 받아 이어감', st['n'] == 2 and not g2.er, st)
    t('화면 오류 없음', not g.er and not g2.er, g.er + g2.er)

    # 키보드만으로
    g, f = page(); f.focus('#q'); g.keyboard.type(A); g.keyboard.press('Enter'); f.wait_for_selector('#hits button')
    act = lambda: f.evaluate("document.activeElement.dataset.k || document.activeElement.id || document.activeElement.textContent.slice(0, 20)")
    for _ in range(3):
        g.keyboard.press('Tab')
        if '별내청학주공3' in str(act()): break
    g.keyboard.press('Enter'); f.wait_for_selector('#s3:not([hidden])'); seen = []
    for _ in range(12):
        g.keyboard.press('Tab'); seen.append(act())
        if seen[-1] == 'r2': break
    ring = f.evaluate("getComputedStyle(document.activeElement).outlineStyle + getComputedStyle(document.activeElement).outlineWidth"); g.keyboard.press('Space'); g.wait_for_function("온.some(x => x.신호 === '고름')"); v = last(g, '고름')
    t('키보드로 방 고르기', [r['이름'] for r in v['방']] == ['안방'], (seen, v)); t('초점 테두리 보임', ring == 'solid3px', ring); t('고른 뒤 초점이 그대로', act() == 'r2', act())
    # 발코니: 연결 자료 없음 → 직접 고름
    f.click('label.open'); f.click('label:has([data-k=r8])'); g.wait_for_function("(온.filter(x => x.신호 === '고름').slice(-1)[0].값.발코니.length)"); v = last(g, '고름'); t('튼 발코니는 따로 더함', v['넓이합'] == 21.8 and v['방넓이'] == 17.48 and v['발코니'][0]['붙은방'] is None, v)
    f.click('label.open'); f.wait_for_function("document.getElementById('area').textContent === '17.48㎡'"); t('「텄어요」를 끄면 빠짐', True)
    # 발코니: 연결 자료가 있을 때
    def link(c, g):
        def go(r):
            q = r.fetch(url=r.request.url.replace(API, TO or API)); j = q.json(); [x.update(붙은방={6: 1, 8: 2}[x['번호']]) for x in j['방'] if x['번호'] in (6, 8)]; r.fulfill(response=q, body=json.dumps(j))
        c.route('**/?m=plan*', go)
    g, f = page(hook=link); pick(f, A); f.click('label:has([data-k=r2])'); f.click('label.open'); f.wait_for_function("document.getElementById('area').textContent === '21.80㎡'"); f.click('label:has([data-k=r1])'); f.wait_for_function("document.getElementById('area').textContent === '52.19㎡'"); f.click('label:has([data-k=r2])'); f.wait_for_function("document.getElementById('area').textContent === '30.39㎡'")
    t('붙은 방 자료가 있으면 그 방 발코니를 저절로 더하고 뺌', '거실에 더함' in f.inner_text('#list'))
    for w in (320, 390, 768, 1280):
        g, f = page(w=w); pick(f, A); t(f'가로 넘침 없음 {w}', not f.evaluate('document.documentElement.scrollWidth > innerWidth') and not g.evaluate('document.documentElement.scrollWidth > innerWidth'))
print(sum(res), '/', len(res)); sys.exit(not all(res))
