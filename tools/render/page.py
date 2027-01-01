# -*- coding: utf-8 -*-
"""평형 시안 쪽 만들기(시험, 검색 제외): 완성 그림 + 돌려 보는 입체 + 가견적 + 자재 표 + 스케치업 파일 → sian/<세트>/index.html
  python3 tools/render/page.py A42983402_110 --그림 <고객용 그림 폴더> --모형 집전체.glb --스케치업 파일.skp --빈집 파일_빈집.skp --표지 그림.png
금액은 아파트별 공사비 쪽과 같은 함수(tools/apt_pages.py 의 cost · data/repair-prices.json)를 그대로 부른다 — 여기서 새로 셈하지 않는다. 고객 견적은 쓰지 않는다.
"""
import json, os, re, shutil, sys, glob
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import watermark; ROOT = os.path.normpath(os.path.join(HERE, '..', '..')); sys.path.insert(0, os.path.join(ROOT, 'tools'))
import apt_pages as A
rd = lambda *p: json.load(open(os.path.join(ROOT, *p), encoding='utf-8')); esc = A.esc; man = A.man
def main(a):
    opt = lambda k, d=None: a[a.index(k)+1] if k in a else d
    S = rd('tools', 'render', 'sets', a[0]+'.json'); st = rd('tools', 'render', 'styles', 'jipjini_basic.json'); code, tn = S['세트'].rsplit('_', 1); d = rd('data', 'plans', code+'.json'); t = next(x for x in d['평형'] if str(x['이름']) == S['평형']); row = next(r for r in rd('data', 'plans', 'open.json')['목록'] if r[0] == code); pr = rd('data', 'repair-prices.json'); nq = re.search(r'실견적\s*(\d+)건', pr['source'])[1]
    import subprocess; i = d['평형'].index(t); r = json.loads(subprocess.run(['node', '-e', 'const S=require("./tools/std_apt.js"),d=require("./data/plans/"+process.argv[1]+".json");console.log(JSON.stringify(Object.assign({CATS:S.CATS},S.type(d.평형[+process.argv[2]]))))', code, str(i)], cwd=ROOT, capture_output=True, text=True, check=True).stdout); t['_std'] = dict(r, 공종=dict(zip(r['CATS'], r['공종'])))   # 견적서와 같은 셈
    py, rows, base, _ = A.cost(t, pr); out = os.path.join(ROOT, 'sian', S['세트']); os.makedirs(out, exist_ok=True); url = f"{A.SITE}sian/{S['세트']}/"; name = d['단지']; film = next(r[2] for r in rows if r[0] == '필름')
    rooms = (('거실', 'living'), ('주방', 'kitchen'), ('욕실', 'bath'))
    if opt('--그림'):
        for k, f in rooms: g = glob.glob(os.path.join(opt('--그림'), k+'_*_고객용.png'))[0]; im = Image.open(g).convert('RGB'); watermark.save(im if watermark.tagged(g) else watermark.mark(im), os.path.join(out, f+'.webp'), quality=86)
    if opt('--표지'): watermark.save(watermark.mark(Image.open(opt('--표지'))), os.path.join(out, 'model.webp'), quality=80)
    if opt('--모형'): shutil.copy(opt('--모형'), os.path.join(out, 'model.glb')); watermark.glb(os.path.join(out, 'model.glb'))
    if opt('--스케치업'): shutil.copy(opt('--스케치업'), os.path.join(out, S['세트']+'.skp'))
    if opt('--빈집'): shutil.copy(opt('--빈집'), os.path.join(out, S['세트']+'_empty.skp'))
    K = S['미터_화소']; ox, oy = S['기준점_화소']; P = lambda q: [round((q[0]-ox)*K, 3), q[2], round(-(oy-q[1])*K, 3)]; xs = [v for w in S['벽'] for v in w[:2]]; ys = [v for w in S['벽'] for v in w[2:]]; c = P([(min(xs)+max(xs))/2, (min(ys)+max(ys))/2, 0]); D = (max(ys)-min(ys))*K
    shut = {r for o in S['개구부'] for r in o.get('촬영때뺌', [])}      # 그림에서는 문을 떼고 찍은 방 — 입체에는 문이 있으니 눈을 방 안으로 조금 들임
    eye = lambda v: [v['눈'][0]+(v['보는곳'][0]-v['눈'][0])*.2, v['눈'][1]+(v['보는곳'][1]-v['눈'][1])*.0, v['눈'][2]] if v['방'] in shut else v['눈']
    V = {'전체': [[round(c[0]-D*.45, 2), round(D*1.05, 2), round(c[2]+D*1.2, 2)], [c[0], 0, round(c[2]+.4, 2)], 40, 1], '위에서': [[c[0], round(D*1.72, 2), round(c[2]+.01, 3)], [c[0], 0, c[2]], 42, 1], **{v['방']: [P(eye(v)), P(v['보는곳']), 66 if v['방'] == '욕실' else 60] for v in S['촬영']}}
    top = max(r[2] for r in rows); li = lambda r, n='': f'<li{" class=off" if r[3] else ""}><span>{esc(r[0])}</span><i style="width:{max(2, round(r[2]/top*100))}%"></i><b>{man(r[2])}</b></li>'
    n1 = sum('욕실' not in q[0] for q in S['조명']); n2 = len(S['조명'])-n1; tbl = ''.join(f"<tr><td>{esc(f['종류'])}</td><td>{esc(f['제품'])}</td><td class=sz>{esc(f['규격'])}</td><td class=c>{'상담 때 선택' if f['색상미정'] else esc(f['색상'])}</td></tr>" for k, f in st['마감'].items() if k != '천장')+f'<tr><td>조명</td><td>매입등 {n1}개, 욕실등 {n2}개</td><td class=sz>천장에 묻는 등</td><td class=c>상담 때 선택</td></tr>'
    kb = lambda f: f"{max(1, round(os.path.getsize(os.path.join(out, f))/1024))}킬로바이트"
    mb = lambda f: f"{os.path.getsize(os.path.join(out, f))/1e6:.1f}메가"
    h = A.head(url, f'{name} {tn}형 시안과 공사비 {man(base[1])} | 집지니', f'{name} {tn}형을 고친 모습, 돌려 보는 입체, 공종별 가견적, 자재 표, 스케치업 파일.', [], 2).replace('<meta name="theme-color"', '<meta name="robots" content="noindex,nofollow">\n<meta name="theme-color"', 1).replace(A.SITE+'og-cover.png', url+'living.webp').replace('</head>', '<link rel="stylesheet" href="../../assets/sian/sian.css?v=20261225">\n</head>')
    b = f"""<main class="ap si">
<nav class="crumb"><a href="../../apt/">아파트별 공사비</a> › <a href="../../apt/{code}/">{esc(name)}</a> › <span>{esc(tn)}형 시안</span></nav>
<h1>{esc(name)} {esc(tn)}형, 고치면 이렇게 됩니다</h1>
<p class="sub">전용 {float(t['전용']):.1f}㎡ · 공급 약 {py:.0f}평 · {esc(A.rooms_txt(code, t, (t.get('plan') or {}).get('sum') or {}, 'line'))} · {esc(row[4])}년</p>
<p class="lead"><span>공사는 끝나야 모습이 보입니다. 그래서 이 평형 도면으로 집을 먼저 세웠습니다.</span><span>고친 모습과 공종별 금액을 보고, 스케치업 파일도 받아 가세요.</span></p>
<section class="pics">
""" + ''.join(f'<figure><img src="{f}.webp" width="1152" height="912" alt="{esc(name)} {esc(tn)}형 {k} 완성 그림"{"" if i == 0 else " loading=lazy"}><figcaption>{k}. {st["이름"]}</figcaption></figure>\n' for i, (k, f) in enumerate(rooms)) + f"""</section>
<section>
<h2>집 전체를 돌려 보세요</h2>
<div class="sv" data-glb="model.glb" data-v='{json.dumps(V, ensure_ascii=False)}' style="background-image:url(model.webp)"><p class="svm" role="status">입체를 불러오는 중</p></div>
<div class="svb" role="group" aria-label="보는 자리">""" + ''.join(f'<button type="button" data-go="{k}" aria-pressed="false">{k}</button>' for k in V) + f"""</div>
</section>
<section>
<h2>올수리 가견적</h2>
<p class="sum"><b>{man(base[1])}</b><span>낮게 {man(base[0])}, 높게 {man(base[2])}. 부가세 10% 별도</span></p>
<ul class="tr">{''.join(li(r) for r in rows if not r[3])}</ul>
<p class="p" style="margin-top:34px">합계에 넣지 않은 세 가지입니다. 집 상태를 보고 정합니다.</p>
<ul class="tr">{''.join(li(r) for r in rows if r[3])}</ul>
<p class="p">그림처럼 창틀과 문틀에 필름까지 입히면 {man(film)}을 더해 {man(base[1]+film)}입니다.</p>
<p class="note"><span>집지니가 견적서에 쓰는 단가로 이 집 도면의 물량을 셈한 금액입니다.</span><span>실측 뒤 확정합니다.</span></p>
</section>
<section>
<h2>그림에 쓴 자재</h2>
<table class="tb"><thead><tr><th>자리</th><th>제품</th><th class=sz>규격</th><th>색상</th></tr></thead><tbody>{tbl}</tbody></table>
</section>
<section>
<h2>스케치업 파일로 직접 고쳐 보세요</h2>
<p class="p" style="margin-top:0">문, 창, 가구, 욕실 기구는 하나씩 컴포넌트로 놓았습니다. 눌러서 지우면 벽에는 구멍만 남고, 그 자리에 다른 문을 놓으면 됩니다. 치수는 밀리미터입니다.</p>
<div class="sdl"><a href="{S['세트']}.skp" download="{esc(S.get('파일이름', S['세트']))}_집지니시안.skp" onclick="gtag('event','skp_download',{{set:'{S['세트']}'}})">도면 파일 내려받기 ({kb(S['세트']+'.skp')})</a><a href="{S['세트']}_empty.skp" download="{esc(S.get('파일이름', S['세트']))}_집지니시안_빈집.skp" onclick="gtag('event','skp_download',{{set:'{S['세트']}_empty'}})">문·창·가구 뺀 빈집 파일 ({kb(S['세트']+'_empty.skp')})</a></div>
<p class="note"><span>스케치업 2021부터 쓰는 파일 형식(.skp)입니다.</span><span>자재 사진 없이 색만 넣은 도면입니다. 문 폭과 문·창·천장 높이는 평면도로 알 수 없어 표준값을 넣었습니다. 실측 전 치수입니다.</span></p>
</section>
<section class="end">
<h2>우리 집 금액은 다릅니다</h2>
<p class="p" style="margin-top:0">확장했는지, 샷시를 바꾸는지에 따라 금액이 달라집니다. 단지와 평형은 채워 두었습니다.</p>
<div class="sdl"><a class="go" href="../../req/?apt={code}&amp;t={esc(tn)}">우리 집에 맞춰 정확한 견적 받기</a></div>
<p class="note"><span>같은 평형의 표준 구조 기준입니다. 확장, 좌우 반전, 현장 상태에 따라 달라집니다.</span><span>그림은 참고용입니다.</span></p>
</section>
</main>
<script src="../../assets/sian/view.js?v=20261228a" defer></script>
"""
    open(os.path.join(out, 'index.html'), 'w', encoding='utf-8').write(h+b+A.foot(2)); print('[시안 쪽]', url, '합계', man(base[1]), '필름', man(film), {r[0]: man(r[2]) for r in rows}, '파일', round(sum(os.path.getsize(os.path.join(out, f)) for f in os.listdir(out))/1e6, 2), '메가')
if __name__ == '__main__': main(sys.argv[1:])
