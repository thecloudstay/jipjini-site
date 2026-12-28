# -*- coding: utf-8 -*-
r"""완성 그림 한 줄 실행: 세트 파일(평형) → 견적 마감 채우기 → 뼈대·빛 계산 → 그림 → 자체 검사 → 고객용 띠 → 결과 폴더
  대표 컴퓨터: python tools\render\run.py A42983402_110 [--견적 견적줄.json] [--기다림 30]
  깃허브(그래픽 카드 없음): python tools/render/run.py A42983402_110 --입체만 --모형
  3060 두 장: python tools\render\run.py <세트> --두장 [--장치 옵틱스]   ← 둘째 카드가 빛 계산, 첫째 카드는 먼저 끝난 방부터 그림, 빛 계산이 끝난 카드도 이어서 그림
고르는 것: --장치 처리|옵틱스|쿠다(빛 계산 장치, 그래픽 카드는 큐원이 메모리를 쓰고 있으면 못 씀 → --두장 에서만 씀) · --출력 폴더 · --방 거실,주방 · --표본 110 · --비율 100 · --블렌더 경로 · --모형(웹용 .glb·.dae 도) · --스케치업(바로 고칠 수 있는 .skp 도, 스케치업 프로그램 필요 없음) · --입체만(그림 단계 없음) · --기다림 분(큐원이 바쁘면 이만큼 기다림, 기본 0)
큐원: 빛 계산은 처리 장치만 쓰므로 언제든 돈다. 그림 단계만 큐원이 비었을 때 구간전환.py 로 바꿔 돌리고, 성공·실패·강제 종료 어느 쪽이든 되돌린다
  (끝맺음 처리 + 이 프로그램이 죽어도 남아 되돌리는 지켜보기). 바쁘면 그림을 미루고 까닭을 결과.json 에 남긴다(끝난 번호 3).
끝난 번호: 0 모두 통과 · 1 오류 · 2 검사 탈락 있음 · 3 그림 미룸
"""
import json, os, shutil, subprocess, sys, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); WIN = os.name == 'nt'; NOWIN = 0x08000000 if WIN else 0
ART = os.environ.get('JJ_ART') or r'D:\art_train'; REC = os.path.join(ART, '기록'); SWITCH = os.path.join(ART, '코드', '도구', '구간전환.py'); ZONE = os.path.join(REC, '그리기구간.json'); MARK = os.path.join(REC, '완성그림_전환중.json'); JOBS = r'F:\llm\logs\듀엣작업\작업표.json'; QWEN = 'http://127.0.0.1:8391'
def rd(p, d=None):
    try: return json.load(open(p, encoding='utf-8-sig'))
    except Exception: return d
def get(u):
    try: return json.loads(urllib.request.urlopen(u, timeout=5).read() or b'null')
    except Exception: return None
def zone(): return (rd(ZONE, {}) or {}).get('구간')
def alive(pid):
    try: return str(int(pid)) in subprocess.run(['tasklist', '/FI', f'PID eq {int(pid)}', '/NH'], capture_output=True, creationflags=NOWIN, timeout=20).stdout.decode('cp949', 'replace')
    except Exception: return True
def busy():
    """큐원이나 그림 줄에 일이 있으면 까닭 글, 비었으면 None. 확인하지 못한 것은 바쁜 것으로 친다."""
    if zone() == '그리기': return '이미 다른 일이 그리기 구간을 쓰는 중'
    if not isinstance(rd(ZONE), dict): return '구간 파일을 못 읽음'
    s = get(QWEN+'/slots')
    if s is None: return '큐원이 응답하지 않음(이미 내려갔거나 올라오는 중)'
    if any(x.get('is_processing') for x in s): return '큐원이 답을 쓰는 중'
    for f in ('새공정_대기줄.json', '새공정_대기줄_그림2.json'):
        q = rd(os.path.join(REC, f), [])
        if q: return f'애니 그림 대기줄 {len(q)}건'
    st = rd(os.path.join(REC, '새공정_상태.json'), {}) or {}
    if st.get('도는일') or st.get('도는일_그림2'): return '애니 그림 일이 도는 중'
    if os.path.exists(os.path.join(ART, '요청', '진행중.json')): return '그림 요청 진행 중'
    j = rd(JOBS, {}) or {}
    for k, v in (j.items() if isinstance(j, dict) else enumerate(j)):
        t = json.dumps(v, ensure_ascii=False)
        if '큐원 일꾼' in t and isinstance(v, dict) and v.get('pid') and not os.path.exists(os.path.join(os.path.dirname(JOBS), f"{v.get('id', k)}.rc")) and alive(v['pid']): return f'큐원 일꾼 작업 {k} 이 도는 중'
    return None
def restore():
    """큐원을 원래 방법으로 되돌리고 응답까지 본다. 세 번 해 본다."""
    for i in range(3):
        subprocess.run([sys.executable, '-X', 'utf8', SWITCH, '큐원'], creationflags=NOWIN, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=400)
        if zone() != '그리기' and get(QWEN+'/health'):
            if os.path.exists(MARK): os.remove(MARK)
            return True
        time.sleep(10)
    return False
def watch(pid, limit=45*60):      # 본체가 강제로 죽었을 때를 위한 지켜보기(따로 떠 있음)
    t = time.time()
    while alive(pid) and time.time()-t < limit: time.sleep(5)
    time.sleep(3)
    if os.path.exists(MARK) and (rd(MARK, {}) or {}).get('pid') == pid: restore()
CARDS = os.path.join(ART, '설정', '카드배치.json'); COMFY = r'C:\comfy\ComfyUI_windows_portable'
def second(wait=90):
    """그림 카드에 8188 그림 서버를 띄운다(이미 있으면 그대로). 지킴이는 8189 가 돌고 있으면 8188 을 켜지 않고 5분 뒤 먹통으로 보아 둘 다 끄므로, 전환 직후 여기서 띄워야 두 장을 끝까지 쓴다. 돌려줌: 내가 띄운 프로세스 또는 None"""
    u = 'http://127.0.0.1:8188/system_stats'
    if get(u): return None
    lf = open(os.path.join(REC, '완성그림_8188.txt'), 'a', encoding='utf-8'); p = subprocess.Popen([os.path.join(COMFY, 'python_embeded', 'python.exe'), '-s', os.path.join(COMFY, 'ComfyUI', 'main.py'), '--windows-standalone-build', '--listen', '127.0.0.1', '--port', '8188', '--disable-auto-launch', '--cache-ram', '12'], cwd=COMFY, stdout=lf, stderr=lf, creationflags=NOWIN, env={**os.environ, 'CUDA_VISIBLE_DEVICES': (rd(CARDS, {}) or {}).get('그림', '')}); t = time.time()
    while time.time()-t < wait and p.poll() is None:
        if get(u): return p
        time.sleep(1)
    kill(p); raise RuntimeError('둘째 그림 서버(8188)가 안 뜸')
def kill(p):
    if p and p.poll() is None: subprocess.run(['taskkill', '/PID', str(p.pid), '/T', '/F'], creationflags=NOWIN, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
def pair(sp, out, rooms, cmd, tag=''):
    """두 장 나란히: 그림 카드에서 빛 계산, 끝난 방부터 큐원 카드(8189)가 그리고, 빛 계산이 끝나면 그림 카드(8188)도 그린다. 돌려줌: 그림 목록, 때 기록"""
    import threading; G, E, L, t0 = [], [], threading.Lock(), time.time(); left = list(rooms); done = threading.Event(); at = lambda: round(time.time()-t0, 1); log = os.path.join(out, f'블렌더_기록{tag}.txt')
    lf = open(log, 'w', encoding='utf-8'); bl = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT, creationflags=NOWIN, env={**os.environ, 'CUDA_VISIBLE_DEVICES': (rd(CARDS, {}) or {}).get('그림', '')})
    def ready(r): return f'[입체] 방 {r} ' in open(log, encoding='utf-8', errors='replace').read()
    def work(port):
        if port == 8188:
            bl.wait(); done.set()
        while True:
            with L: r = next((x for x in left if done.is_set() or ready(x)), None); left.remove(r) if r else None; empty = not left and not r
            if empty: return
            if not r: time.sleep(.5); continue
            a = at(); p = subprocess.run([sys.executable, '-X', 'utf8', os.path.join(HERE, 'draw.py'), sp, out, r, '--입구', str(port)]+(['--꼬리표', tag] if tag else []), capture_output=True, creationflags=NOWIN).stdout.decode('utf-8', 'replace'); m = [json.loads(l.split('] ', 1)[1]) for l in p.splitlines() if l.startswith('[그림] {')]; g = m[-1] if m else {'방': r, '오류': p[-300:]}
            with L: G.append(g); E.append({'방': r, '입구': port, '시작': a, '끝': at()})
    T = [threading.Thread(target=work, args=(p,)) for p in (8189, 8188)]; [t.start() for t in T]; bl.wait(); b = at(); done.set(); [t.join() for t in T]; lf.close()
    if bl.returncode: raise RuntimeError(f'빛 계산 실패(번호 {bl.returncode})')
    return sorted(G, key=lambda g: rooms.index(g['방'])), {'빛계산끝': b, '모두': at(), '그림': E}
def find_blender(p):
    for c in (p, os.environ.get('BLENDER'), r'F:\art_train\blender\blender.exe', os.path.join(ART, 'blender', 'blender.exe'), shutil.which('blender')):
        if c and os.path.exists(c): return c
    raise SystemExit('블렌더를 못 찾음 — --블렌더 로 알려 줄 것')
def main(a):
    import watermark; a = watermark.take(a)      # --번호 를 주면 완성 그림·스케치업에 모두 들어간다(아래에서 부르는 프로그램에도 이어짐)
    def opt(k, d=None): return a[a.index(k)+1] if k in a else d
    T = {}; t0 = time.time(); src = a[0] if os.path.exists(a[0]) else os.path.join(HERE, 'sets', a[0]+'.json'); S = rd(src)
    if not S: raise SystemExit('세트 파일을 못 읽음: '+src)
    out = os.path.abspath(opt('--출력') or os.path.join(ART, '결과', '완성그림', S['세트']+time.strftime('_%m%d_%H%M%S'))); os.makedirs(out, exist_ok=True); R = {'세트': S['세트'], '폴더': out, '걸린초': T, '가정': S.get('가정'), '손으로_읽은_값': S.get('손으로_읽은_값')}
    def save(**k): R.update(k); T['모두'] = round(time.time()-t0, 1); json.dump(R, open(os.path.join(out, '결과.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    def say(*x): print('[완성그림]', *x, flush=True)
    if opt('--견적'):
        import finish; S = finish.fill(S, rd(opt('--견적')) or []); R['견적연결'] = S['견적연결']; [say(x) for x in S['견적연결']]
    R['색상미정'] = [k for k, v in S['마감'].items() if v.get('색상미정')]; sp = os.path.join(out, '세트.json'); json.dump(S, open(sp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    rooms = [v['방'] for v in S['촬영'] if not opt('--방') or v['방'] in opt('--방').split(',')]; t = time.time(); bl = find_blender(opt('--블렌더')); cmd = [bl, '-b', '--factory-startup', '-P', os.path.join(HERE, 'scene.py'), '--', sp, out, '--표본', opt('--표본', '110'), '--비율', opt('--비율', '100'), '--방', ','.join(rooms)]+(['--모형'] if '--모형' in a else [])+(['--장치', opt('--장치', '옵틱스' if '--두장' in a else '처리')])
    if '--두장' in a: return both(a, opt, S, sp, out, rooms, cmd, R, T, save, say)
    with open(os.path.join(out, '블렌더_기록.txt'), 'w', encoding='utf-8') as lf: rc = subprocess.run(cmd, stdout=lf, stderr=subprocess.STDOUT, creationflags=NOWIN).returncode
    T['뼈대·빛계산'] = round(time.time()-t, 1); need = [os.path.join(out, r+'_빛계산_블렌더.png') for r in rooms]+[os.path.join(out, '기준점.json')]+([os.path.join(out, '집전체.glb')] if '--모형' in a else []); miss = [os.path.basename(p) for p in need if not os.path.exists(p)]
    if rc or miss: save(판정='오류', 까닭=f'빛 계산 실패(번호 {rc}) 빠진 것 {miss}'); say(R['까닭']); print(''.join(open(os.path.join(out, '블렌더_기록.txt'), encoding='utf-8', errors='replace').readlines()[-15:])); return 1
    say('빛 계산 끝', T['뼈대·빛계산'], '초'); import stamp
    if '--스케치업' in a:
        t = time.time(); pc = os.path.join(out, '스케치업_조각'); os.makedirs(pc, exist_ok=True); skp = os.path.join(out, (S.get('파일이름') or S['세트'])+'_집지니시안.skp'); lib = os.path.join(ART, '도구_꾸러미', 'skp'); env = {**os.environ, 'PYTHONUTF8': '1'}
        if os.path.isdir(lib): env.setdefault('JJ_SKP_LIB', lib)
        with open(os.path.join(out, '스케치업_기록.txt'), 'w', encoding='utf-8') as lf: rc = subprocess.run([bl, '-b', '--factory-startup', '-P', os.path.join(HERE, 'scene.py'), '--', sp, pc, '--조각'], stdout=lf, stderr=subprocess.STDOUT, creationflags=NOWIN).returncode or subprocess.run([sys.executable, '-X', 'utf8', os.path.join(HERE, 'skp.py'), sp, pc, skp]+(['--작은그림', need[0]] if rooms else []), stdout=lf, stderr=subprocess.STDOUT, creationflags=NOWIN, env=env).returncode
        T['스케치업'] = round(time.time()-t, 1); R['스케치업'] = {'파일': os.path.basename(skp) if os.path.exists(skp) else None, '판정': '통과' if rc == 0 else f'실패(번호 {rc}) — 스케치업_기록.txt 볼 것'}; say('스케치업 파일', R['스케치업'], T['스케치업'], '초'); shutil.rmtree(pc, ignore_errors=True)
    if '--입체만' in a: R['고객용'] = [os.path.basename(stamp.stamp(p)) for p in need[:len(rooms)]]; bad = R.get('스케치업', {}).get('판정', '통과') != '통과'; save(판정='오류' if bad else '입체만'); say('끝', T['모두'], '초'); return int(bad)
    until = time.time()+60*float(opt('--기다림', '0')); why = busy()
    while why and time.time() < until: time.sleep(20); why = busy()
    if why: save(판정='미룸', 까닭=why); say('그림을 미룸 —', why, '· 빛 계산은 남아 있음'); return 3
    G, ok = [], False; t = time.time(); json.dump({'pid': os.getpid(), '때': time.strftime('%Y-%m-%d %H:%M:%S'), '무엇': '집지니 완성 그림'}, open(MARK, 'w', encoding='utf-8'), ensure_ascii=False)
    subprocess.Popen([sys.executable, '-X', 'utf8', os.path.abspath(__file__), '--지켜보기', str(os.getpid())], creationflags=NOWIN | 0x200, close_fds=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        R['큐원내림'] = time.strftime('%H:%M:%S'); rc = subprocess.run([sys.executable, '-X', 'utf8', SWITCH, '그리기', '20'], creationflags=NOWIN, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=600).returncode; T['내리기'] = round(time.time()-t, 1)
        if rc: raise RuntimeError(f'구간전환 실패(번호 {rc})')
        import draw; t = time.time(); G = draw.draw(S, out, rooms); T['그림'] = round(time.time()-t, 1)
    except Exception as e: R['그림오류'] = str(e)[:300]; say('그림 단계 오류', R['그림오류'])
    finally:
        t = time.time(); ok = restore(); T['올리기'] = round(time.time()-t, 1); R.update(큐원올림=time.strftime('%H:%M:%S'), 큐원확인=ok); say('큐원 되돌림', '확인' if ok else '실패 — 바로 볼 것')
    import check; C = []
    for g in G:
        if g.get('오류'): C.append({'방': g['방'], '판정': '오류', '까닭': [g['오류']]}); continue
        c = check.check(out, g['방'], g['파일']); c.update(초=g['초'], 그림=os.path.basename(g['파일'])); C.append(c)
        if c['판정'] == '통과': c['고객용'] = os.path.basename(stamp.stamp(g['파일']))      # 탈락한 그림은 고객용 판을 만들지 않음
        say(c['방'], c['판정'], f"평균 {c.get('평균어긋남')}화소 최대 {c.get('최대어긋남')}화소 창 {c.get('창')} 문 {c.get('문')} 반전 {c.get('반전')}", ' · '.join(c['까닭']))
    good = len(C) == len(rooms) and all(c['판정'] == '통과' for c in C); save(검사=C, 판정='통과' if good and ok else '탈락' if C and ok else '오류'); say('끝', R['판정'], T, out); return 1 if not ok or not C else 0 if good else 2
def both(a, opt, S, sp, out, rooms, cmd, R, T, save, say):
    import check, stamp; until = time.time()+60*float(opt('--기다림', '0')); why = busy()
    while why and time.time() < until: time.sleep(20); why = busy()
    if why: save(판정='미룸', 까닭=why); say('미룸 —', why); return 3
    G, ok, mine = [], False, None; t = time.time(); json.dump({'pid': os.getpid(), '때': time.strftime('%Y-%m-%d %H:%M:%S'), '무엇': '집지니 완성 그림(두 장)'}, open(MARK, 'w', encoding='utf-8'), ensure_ascii=False)
    subprocess.Popen([sys.executable, '-X', 'utf8', os.path.abspath(__file__), '--지켜보기', str(os.getpid())], creationflags=NOWIN | 0x200, close_fds=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        R['큐원내림'] = time.strftime('%H:%M:%S'); rc = subprocess.run([sys.executable, '-X', 'utf8', SWITCH, '그리기', '20'], creationflags=NOWIN, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=600).returncode
        if rc: raise RuntimeError(f'구간전환 실패(번호 {rc})')
        mine = second(); T['내리기'] = round(time.time()-t, 1); t = time.time(); G, R['두장'] = pair(sp, out, rooms, cmd); T['빛계산·그림'] = round(time.time()-t, 1)
    except Exception as e: R['그림오류'] = str(e)[:300]; say('오류', R['그림오류'])
    finally:
        t = time.time(); kill(mine); ok = restore(); T['올리기'] = round(time.time()-t, 1); R.update(큐원올림=time.strftime('%H:%M:%S'), 큐원확인=ok); say('큐원 되돌림', '확인' if ok else '실패 — 바로 볼 것')
    C = []
    for g in G:
        if g.get('오류'): C.append({'방': g['방'], '판정': '오류', '까닭': [g['오류']]}); continue
        c = check.check(out, g['방'], g['파일']); c.update(초=g['초'], 그림=os.path.basename(g['파일'])); C.append(c)
        if c['판정'] == '통과': c['고객용'] = os.path.basename(stamp.stamp(g['파일']))
        say(c['방'], c['판정'], f"평균 {c.get('평균어긋남')}화소", ' · '.join(c['까닭']))
    good = len(C) == len(rooms) and all(c['판정'] == '통과' for c in C); save(검사=C, 판정='통과' if good and ok else '탈락' if C and ok else '오류'); say('끝', R['판정'], T, out); return 1 if not ok or not C else 0 if good else 2
if __name__ == '__main__':
    for s in (sys.stdout, sys.stderr): s.reconfigure(encoding='utf-8', errors='replace')
    if sys.argv[1:2] == ['--지켜보기']: watch(int(sys.argv[2])); sys.exit(0)
    if len(sys.argv) < 2: print(__doc__); sys.exit(1)
    sys.exit(main(sys.argv[1:]))
