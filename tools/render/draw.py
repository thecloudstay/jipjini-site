# -*- coding: utf-8 -*-
"""빛 계산 그림 위에 재질을 입힌다(대표 컴퓨터의 그림 서버, 그래픽 카드 필요). 보통은 run.py 가 부른다.
  python draw.py <세트.json> <작업 폴더> <방> [방…] [--설정 '{"깊이세기":0.6}'] [--꼬리표 이름] [--입구 8188]
살아 있는 그림 서버(8189 먼저, 없으면 8188)만 쓴다. 띄우거나 끄지 않는다. 작업도는 큐원 2.1 고치기 + 깊이 제어.
"""
import io, json, os, sys, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); CODE = os.environ.get('JJ_ART_CODE') or r'D:\art_train\코드'
KEEP = "Keep the camera, every wall, window, door, cabinet, fixture, ceiling light, tile joint and proportion exactly where they are in <image1>. Do not mirror, widen or enlarge the room. Do not add or remove anything. No furniture, no people, no text, no logo. The floor is even in colour with no stains. The ceiling is clean white."
HEAD = "<image1> is a lighting study of a real Korean apartment room. Turn it into a genuine photograph taken with a full-frame camera on a tripod by an interior photographer: natural exposure, neutral daylight white balance with no orange or yellow cast, soft contact shadows, subtle reflections, fine real surface texture. "
mm = lambda s: 'x'.join(str(int(round(v*1000))) for v in sorted(s))+' mm'
def prompt(S, room):
    F = S['마감']; lamps = sum(1 for m in S['조명'] if m[0] == room); f, w = F['바닥']['영문'], F['벽지']['영문']; common = f"Floor: {f}. Walls and ceiling: {w}, perfectly even, no sheen, no glossy patches. "
    body = {'거실': f"Living room. {common}White slim baseboard and thin white ceiling moulding. {'White-framed two-panel sliding window with a soft pale blue sky outside, a plain wide square opening in front of it and the same wood floor running through to the window.' if any(o['종류'] == '트임' for o in S['개구부']) else 'White-framed two-panel sliding window down to the floor, behind it a white balcony with white floor tiles and an outer window with a soft pale blue sky.'} Small round recessed downlights.",
            '주방': f"Kitchen. Flat {F['필름']['영문']} cabinet doors with slim vertical brushed aluminium bar handles, light engineered-stone countertop, {F['주방벽']['영문']} {mm(F['주방벽']['규격'])} laid horizontally with soft reflections, stainless sink with a chrome gooseneck tap{' below a small white two-panel window' if S['주방'].get('창_구간') else ''}, black glass cooktop, slim stainless hood. {F['문']['영문'].capitalize()} door with a lever handle. {common}Small round recessed downlights.",
            '욕실': f"Small bathroom. Walls: {F['욕실벽']['영문']} {mm(F['욕실벽']['규격'])} laid horizontally with thin joints. Floor: {mm(F['욕실바닥']['규격'])} {F['욕실바닥']['영문']}. {'White built-in acrylic bathtub with tiled front, white' if S['욕실'][0].get('욕조') else 'No bathtub, an open shower area on the tiled floor. White'} one-piece toilet, white pedestal washbasin with chrome single-lever tap, two-door mirror cabinet, chrome hand shower on a slide bar with flexible hose and chrome bath mixer. No window. Bright even ceiling light."}
    return HEAD+(body.get(room) or f"{room}. {common}")+' '+KEEP
def graph(C, room, text, board, depth, inp, swatch=None):
    n = lambda t, **k: {'class_type': t, 'inputs': k}
    w = {'1': n('UNETLoader', unet_name=C['본모형'], weight_dtype='default'), '2': n('CLIPLoader', clip_name=C['글읽개'], type='qwen_image', device='default'), '3': n('VAELoader', vae_name=C['그림압축']), '4': n('LoadImage', image=inp(board)),
         '6': {'class_type': 'TextEncodeQwenImage21', 'inputs': {'clip': ['2', 0], 'vae': ['3', 0], 'prompt': text, 'negative_prompt': '', 'resolution': 0, 'images.image_1': ['4', 0]}}}
    if swatch: w['5'] = n('LoadImage', image=inp(swatch)); w['6']['inputs']['images.image_2'] = ['5', 0]
    m = ['1', 0]
    for i, (f, s) in enumerate(C['학습파일']): w[str(20+i)] = n('LoraLoaderModelOnly', model=m, lora_name=f, strength_model=s); m = [str(20+i), 0]
    if C['깊이세기'] > 0: w['50'] = n('ModelPatchLoader', name=C['제어모형']); w['51'] = n('LoadImage', image=inp(depth)); w['52'] = n('ZImageFunControlnet', model=m, model_patch=['50', 0], vae=['3', 0], image=['51', 0], strength=C['깊이세기'], start_percent=0., end_percent=1.); m = ['52', 0]
    lat = ['6', 2]
    if C['다시그림'] < 1: w['30'] = n('VAEEncode', pixels=['4', 0], vae=['3', 0]); lat = ['30', 0]
    w['7'] = n('KSampler', model=m, positive=['6', 0], negative=['6', 1], latent_image=lat, seed=C['씨앗'].get(room, 72009), steps=C['걸음'], cfg=1., sampler_name='euler', scheduler='simple', denoise=C['다시그림']); w['8'] = n('VAEDecode', samples=['7', 0], vae=['3', 0]); w['9'] = n('SaveImage', images=['8', 0], filename_prefix='jipjini/render'); return w
def server(wait=240, port=None):
    t = time.time()
    while time.time()-t < wait:
        for p in ((port,) if port else (8189, 8188)):
            try: urllib.request.urlopen(f'http://127.0.0.1:{p}/system_stats', timeout=5); return p
            except Exception: pass
        time.sleep(3)
    return None
def run_graph(comfy, w, timeout=600):
    """작업도를 넣고 기다린다. 서버가 도중에 꺼지면(지킴이가 다시 켤 때) 15초쯤 만에 알아채고 오류를 낸다 — comfy.run 은 제한 시간까지 기다리므로 쓰지 않음"""
    import uuid; pid = comfy._req('/prompt', {'prompt': comfy.fill(w), 'client_id': uuid.uuid4().hex}, timeout=120)['prompt_id']; t = time.time(); lost = 0
    while time.time()-t < timeout:
        time.sleep(1)
        try: h = (comfy._req('/history/'+pid, timeout=60) or {}).get(pid); lost = 0
        except Exception:
            lost += 1; time.sleep(2)
            if lost >= 5: raise RuntimeError('그림 서버가 도중에 꺼짐')
            continue
        if h and (h.get('status') or {}).get('status_str') == 'error': raise RuntimeError('작업 오류 '+json.dumps(h['status'], ensure_ascii=False)[:250])
        if h and h.get('outputs'): return h['outputs']
    raise TimeoutError('제한 시간을 넘음')
def draw(S, work, rooms, over=None, tag='', swatch=None, port=None):
    """방마다 그림 한 장. 서버가 중간에 바뀌면(지킴이가 다시 켬) 살아 있는 쪽으로 한 번 더 한다. 돌려줌: [{방, 파일, 초, 오류}]"""
    C = json.load(open(os.path.join(HERE, 'draw_config.json'), encoding='utf-8')); C.update(over or {}); out = []; sys.path.insert(0, CODE)
    for r in rooms:
        rec = {'방': r}; b = os.path.join(work, r)
        for turn in range(2):
            p = server(port=port if turn == 0 else None)
            if not p: rec['오류'] = '그림 서버 없음'; break
            import comfy; comfy._info.clear(); comfy.URL = f'http://127.0.0.1:{p}'; comfy.OUT2 = r'C:\comfy\출력2' if p == 8189 else ''
            t = time.time()
            try:
                res = run_graph(comfy, graph(C, r, C.get('글', {}).get(r) or prompt(S, r), b+'_빛계산_블렌더.png', b+'_깊이_블렌더.png', comfy.to_input, swatch)); from PIL import Image
                f = f'{b}_완성_블렌더+큐원{tag}.png'; Image.open(comfy.out_path(res['9']['images'][0])).convert('RGB').save(f); rec.update(파일=f, 초=round(time.time()-t, 1), 입구=p); rec.pop('오류', None); break
            except Exception as e: rec['오류'] = str(e)[:300]; print('[그림]', r, '다시 해 봄:' if turn == 0 else '그만둠:', rec['오류'], flush=True)
        out.append(rec); print('[그림]', json.dumps(rec, ensure_ascii=False), flush=True)
    return out
if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8'); a = sys.argv[1:]; opt = {}
    for k in ('--설정', '--꼬리표', '--견본', '--입구'):
        if k in a: i = a.index(k); opt[k] = a[i+1]; del a[i:i+2]
    r = draw(json.load(open(a[0], encoding='utf-8')), a[1], a[2:], json.loads(opt.get('--설정', '{}')), opt.get('--꼬리표', ''), opt.get('--견본'), int(opt['--입구']) if '--입구' in opt else None); sys.exit(1 if any('오류' in x for x in r) else 0)
