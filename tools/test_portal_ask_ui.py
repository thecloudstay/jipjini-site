#!/usr/bin/env python3
# 고객 페이지 「공정별 문의」(progress/ask.js) 화면 시험 — 사진 찍기·올리기 단추가 실제로 파일 선택 창을 여는지, 모드(고객·미리보기·코디)마다 화면이 맞는지
#   쓰는 법: 사이트 폴더에서 python3 -m http.server 8765 를 띄우고
#            JJ_TEST_K=<시험 고객 페이지 열쇠> [JJ_FRAME=http://localhost:8766/?u=] python3 tools/test_portal_ask_ui.py
#   JJ_FRAME 은 콘솔 「고객 화면 미리보기」처럼 고객 페이지를 끼워 넣는 쪽(iframe) 주소 — 주면 틀 안에서도 같은 시험을 한다.
#   저장은 하지 않는다(파일 선택 창이 열리는지와 안내 문구만 본다).
import asyncio, json, os, sys, time, urllib.parse
from playwright.async_api import async_playwright
K = os.environ.get('JJ_TEST_K', ''); BASE = os.environ.get('JJ_BASE', 'http://localhost:8765'); FRAME = os.environ.get('JJ_FRAME', '')
if not K: sys.exit('JJ_TEST_K 가 필요합니다')
R = []
def rec(n, ok, note=''): R.append(bool(ok)); print(('통과 ' if ok else '실패 ') + n + (' — ' + note if note else ''), flush=True)
STAFF = "localStorage.setItem('jj_staff','1');localStorage.setItem('jjf_conf',JSON.stringify({url:'https://pnqyysuyrovgnmrchrrg.supabase.co',anon:'x',org:'jipjini'}));localStorage.setItem('sb-pnqyysuyrovgnmrchrrg-auth-token',JSON.stringify({access_token:'fake',refresh_token:'fake',expires_at:%d}));" % (int(time.time()) + 3600)
async def fake(route): await route.fulfill(status=200, content_type='application/json', body=json.dumps({'ok': True, '고객': '시*객', '공정': [], '포털': {}}))
async def chooser(pg, loc):
    try:
        async with pg.expect_file_chooser(timeout=4000) as fc: await loc.click()
        return await fc.value
    except Exception: return None
async def run(b, dev, w, h, mode, framed):
    ctx = await b.new_context(viewport={'width': w, 'height': h}, device_scale_factor=2, is_mobile=True, has_touch=True)
    if mode == '코디': await ctx.add_init_script(STAFF)
    pg = await ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.route('**/marketing/portal/*.json', fake)
    u = f'{BASE}/progress/?k={K}' + ('&pv=1' if mode == '미리보기' else '')
    await pg.goto(FRAME + urllib.parse.quote(u, safe='') if framed else u, wait_until='domcontentloaded')
    fr = pg.frame_locator('#f') if framed else pg
    tag = f'{dev}·{mode}·{"틀 안" if framed else "단독"}'
    await fr.locator('#ask details.ak-t').first.wait_for(timeout=40000)
    if mode == '코디': await fr.locator('.ak-mode button[data-mode="staff"]').click()
    det = fr.locator('#ask details.ak-t').nth(5); await det.locator('summary').click()
    # 항목을 안 고름: 본문 단추 4개만, 아래 막대 없음
    rec(f'{tag}: 안 고르면 본문 단추 4개·막대 없음', await det.locator('.ak-acts .ak-ab').count() == 4 and not await fr.locator('#akBar').is_visible())
    c1 = await chooser(pg, det.locator('label.ak-ab', has_text='사진 찍기')); rec(f'{tag}: 사진 찍기 → 파일 선택 창', c1 is not None)
    c2 = await chooser(pg, det.locator('label.ak-ab', has_text='올리기')); rec(f'{tag}: 사진·PDF 올리기 → 파일 선택 창(여러 장)', c2 is not None and c2.is_multiple())
    # 항목을 고름: 본문 단추는 사라지고 아래 막대만
    await det.locator('.ak-ln').nth(1).click(); await pg.wait_for_timeout(300)
    bar = fr.locator('#akBar'); rec(f'{tag}: 고르면 아래 막대만(본문 단추 없음)', await bar.is_visible() and await det.locator('.ak-acts').count() == 0)
    if mode == '코디': rec(f'{tag}: 막대는 「답 남기기」', '답 남기기' in await bar.inner_text())
    else:
        c3 = await chooser(pg, bar.locator('label', has_text='사진')); rec(f'{tag}: 막대 「사진」 → 파일 선택 창', c3 is not None)
        if c3 and mode == '미리보기':
            await c3.set_files({'name': 'a.jpg', 'mimeType': 'image/jpeg', 'buffer': b'\xff\xd8\xff\xe0x'}); await pg.wait_for_timeout(400)
            rec(f'{tag}: 미리보기는 「저장되지 않습니다」 바로 안내', '저장되지 않습니다' in await bar.inner_text())
    rec(f'{tag}: 화면 오류 없음', not errs, ';'.join(errs[:2])); await ctx.close()
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for dev, (w, h) in {'아이폰': (390, 844), '갤럭시': (360, 780)}.items():
            for mode in ['고객', '미리보기', '코디']:
                for framed in ([False, True] if FRAME else [False]): await run(b, dev, w, h, mode, framed)
        await b.close()
asyncio.run(main()); print('결과', sum(R), '통과 /', len(R) - sum(R), '실패'); sys.exit(0 if all(R) else 1)
