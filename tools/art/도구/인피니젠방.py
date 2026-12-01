# -*- coding: utf-8 -*-
r"""인피니젠 방 → 우리 카메라 규칙으로 찍기 → 셀·식별·깊이·윤곽 (2026-12-01 3D 감독). 미술팀 요청 처리기 「실행」이 창 없이 부른다.

  {"작업": "실행", "파일": "인피니젠방", "인자": ["점검"]}                 ← 설치·블렌더·파이썬 있는지만
  {"작업": "실행", "파일": "인피니젠방", "인자": ["설치"]}                 ← D:\art_train\인피니젠\ 에 격리 설치(공개 코드 + 파이썬 꾸러미만)
  {"작업": "실행", "파일": "인피니젠방", "인자": ["거실", "0"]}            ← 방 종류·씨앗(·시간대). 「--첫장만」 = 대원경 한 장만(첫 장 점검)
  {"작업": "실행", "파일": "인피니젠방", "인자": ["묶음", "0"]}            ← 거실 첫 장 점검 → 통과하면 다섯 종류 전부
  {"작업": "실행", "파일": "인피니젠방", "인자": ["거실", "0", "--주문"]}   ← 찍은 뒤 칠 얹기 주문까지(그리기 요청은 넣지 않음)

방 종류 → 인피니젠 2 생성기(Infinigen 2.0 미리보기판, 꾸러미 infinigen==1.26.0)
  거실 room_livingroom_rand · 침실 room_bedroom_rand · 부엌 room_kitchen_rand · 욕실 room_bathroom_rand · 식당 room_diningroom_rand
  현관 — 인피니젠에 현관 생성기가 없음 → room_unfurnished_rand(문 달린 빈 방)로 우회, 신발장 등은 우리 세트 소품으로 더함

하는 일(한 칸)
  ① 생성: <가상환경 python> -m infinigen2.generate <생성기> --seed N --output <칸>\생성 --save_blend   → scene.blend
  ② 찍기: blender.exe -b -P ..\infinigen_shoot.py -- scene.blend <칸>   (블렌더 없으면 가상환경 bpy 로)
          set_build 카메라 규칙 여섯 각도 + 인피니젠 기본 카메라, 각도마다 색·깊이(16비트)·식별 → 그 자리에서 점검
  ③ 뒤처리: set_build.post → <id>_깊이8·윤곽·셀.png, 모음.png
  ④ 기록: <칸>\인피니젠_기록.json(단계별 초), D:\art_train\인피니젠\시간표.json(종류별 누적), 출처 대장 한 줄
출력: D:\art_train\입체\인피니젠\<종류>_s<씨앗>_<시간대>\
기록: D:\art_train\인피니젠\기록\인피니젠방.txt · 잠금: D:\art_train\인피니젠\기록\잠금.lock(동시에 두 번 안 돎)
받는 것: 인피니젠 공개 코드(파이썬 꾸러미)와 그 의존 꾸러미뿐. 다른 자산 묶음(모형·질감·하늘 그림)은 받지 않는다 — 인피니젠 2 는 질감·가구를 전부 코드로 만든다.
"""
import glob, json, os, shutil, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__)); CODE = os.path.dirname(HERE)
sys.path.insert(0, CODE)
import set_build as B

IGV = "1.26.0"   # 고정 — 2.0 정식판 전까지 인터페이스가 바뀔 수 있어 판을 묶어 둠(문서 권고)
PFV = "0.37.1"
ART = B.ART
IG = os.path.join(ART, "인피니젠")
VENV = os.path.join(IG, "venv")
VPY = os.path.join(VENV, "Scripts", "python.exe") if os.name == "nt" else os.path.join(VENV, "bin", "python")
LOGD = os.path.join(IG, "기록")
OUT = os.path.join(ART, "입체", "인피니젠")
SRC_MD = os.path.join(ART, "자산", "인피니젠_출처.md")
LIC_DIR = os.path.join(ART, "자산", "인피니젠_이용허가")
NOWIN = 0x08000000 if os.name == "nt" else 0
KINDS = {"거실": "room_livingroom_rand", "침실": "room_bedroom_rand", "부엌": "room_kitchen_rand", "욕실": "room_bathroom_rand",
         "식당": "room_diningroom_rand", "현관": "infinigen2.scenes.room.room.room_unfurnished_rand"}   # 빈 방은 목록에 없어 점 경로로 부름
BATCH = ["거실", "침실", "부엌", "욕실", "현관"]


def log(*a):
    s = time.strftime("%m-%d %H:%M:%S ") + " ".join(str(x) for x in a)
    print(s, flush=True)
    os.makedirs(LOGD, exist_ok=True)
    with open(os.path.join(LOGD, "인피니젠방.txt"), "a", encoding="utf-8") as f: f.write(s + "\n")


class Lock:
    STALE = 4 * 3600

    def __init__(self): self.p = os.path.join(LOGD, "잠금.lock")

    def __enter__(self):
        os.makedirs(LOGD, exist_ok=True)
        if os.path.exists(self.p) and time.time() - os.path.getmtime(self.p) > self.STALE: os.remove(self.p)
        try: fd = os.open(self.p, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError: raise SystemExit("이미 도는 중(잠금) — 이번은 건너뜀")
        os.write(fd, str(os.getpid()).encode()); os.close(fd); return self

    def __exit__(self, *e):
        try: os.remove(self.p)
        except OSError: pass


def run(cmd, out_txt, timeout=7200):
    """창 없이 돌리고 출력 끝부분을 파일로. 돌려줌: (코드, 초)."""
    env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    t0 = time.time()
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, errors="ignore", timeout=timeout, creationflags=NOWIN, env=env)
        code, so, se = r.returncode, r.stdout or "", r.stderr or ""
    except subprocess.TimeoutExpired as e:
        code, so, se = -9, str(e.stdout or ""), "시간 초과"
    with open(out_txt, "w", encoding="utf-8") as f: f.write(so[-30000:] + "\n---- 오류 출력 ----\n" + se[-15000:])
    return code, round(time.time() - t0, 1)


# ───────────────────────── 설치 ─────────────────────────
def py311():
    """파이썬 3.11 찾기 — 블렌더 4.2 내장 파이썬이 3.11 이라 그것으로 가상환경을 만든다(새로 받는 파이썬 없음)."""
    c = [os.environ.get("JJ_PY311")] + sorted(glob.glob(os.path.join(ART, "blender", "*", "python", "bin", "python.exe")), reverse=True)
    c += [r"C:\Program Files\Blender Foundation\Blender 4.2\4.2\python\bin\python.exe"]
    for p in c:
        if not p or not os.path.exists(p): continue
        try:
            v = subprocess.run([p, "-c", "import sys;print(sys.version_info[:2])"], capture_output=True, text=True, timeout=60, creationflags=NOWIN).stdout.strip()
            if v == "(3, 11)": return p
        except Exception: continue
    return None


def install():
    if os.path.exists(VPY) and ok_import(): log("이미 설치됨", VENV); return 0
    os.makedirs(LOGD, exist_ok=True)
    p = py311()
    if not p: log("실패: 파이썬 3.11 없음(블렌더 4.2 내장 파이썬도 못 찾음)"); return 2
    log("가상환경 만들기 —", p)
    code, s = run([p, "-m", "venv", VENV], os.path.join(LOGD, "설치_가상환경.txt"), 600)
    if code != 0 or not os.path.exists(VPY):
        log("가상환경 실패 → 「virtualenv」 꾸러미로 다시", code)
        code, _ = run([p, "-m", "pip", "install", "--target", os.path.join(IG, "도움꾸러미"), "virtualenv"], os.path.join(LOGD, "설치_virtualenv.txt"), 900)
        env_py = os.path.join(IG, "도움꾸러미")
        code, _ = run([p, "-c", f"import sys;sys.path.insert(0,r'{env_py}');import virtualenv;virtualenv.cli_run([r'{VENV}'])"], os.path.join(LOGD, "설치_가상환경2.txt"), 600)
        if not os.path.exists(VPY): log("실패: 가상환경을 못 만듦 — 설치_가상환경*.txt 참고"); return 3
    run([VPY, "-m", "pip", "install", "-U", "pip"], os.path.join(LOGD, "설치_pip.txt"), 900)
    log(f"꾸러미 받기 infinigen=={IGV} procfunc=={PFV} (bpy 4.2.0 윈도 바퀴 약 315MB 포함)")
    code, s = run([VPY, "-m", "pip", "install", f"infinigen=={IGV}", f"procfunc=={PFV}"], os.path.join(LOGD, "설치_꾸러미.txt"), 5400)
    if code != 0: log("실패: 꾸러미 설치 코드", code, "— 설치_꾸러미.txt 끝부분 확인"); return 4
    ok = ok_import(); size = dir_size(VENV)
    log("설치 끝", s, "초", "불러오기", "됨" if ok else "안 됨", f"용량 {size / 1e9:.2f}GB")
    B._dump(os.path.join(IG, "설치_기록.json"), {"판": IGV, "procfunc": PFV, "파이썬": p, "초": s, "용량GB": round(size / 1e9, 2), "불러오기": ok,
                                               "때": time.strftime("%Y-%m-%d %H:%M")})
    write_sources(); return 0 if ok else 5


def ok_import():
    if not os.path.exists(VPY): return False
    code, _ = run([VPY, "-c", "import bpy, infinigen2, procfunc; print(bpy.app.version_string)"], os.path.join(LOGD, "불러오기_점검.txt"), 600)
    return code == 0


def dir_size(p):
    n = 0
    for r, _, fs in os.walk(p):
        for f in fs:
            try: n += os.path.getsize(os.path.join(r, f))
            except OSError: pass
    return n


# ───────────────────────── 출처 대장 ─────────────────────────
def site_packages():
    g = glob.glob(os.path.join(VENV, "Lib", "site-packages")) + glob.glob(os.path.join(VENV, "lib", "python3*", "site-packages"))
    return g[0] if g else None


def write_sources(run_rec=None):
    """D:\art_train\자산\인피니젠_출처.md + 이용 허가 원문 사본. 처음 한 번 머리를 쓰고, 찍을 때마다 한 줄씩 더함."""
    os.makedirs(LIC_DIR, exist_ok=True)
    sp = site_packages(); copied = []
    if sp:
        for pat, name in (("infinigen-*.dist-info/licenses/LICENSE", "인피니젠_BSD3_LICENSE.txt"), ("procfunc-*.dist-info/licenses/*", "procfunc_BSD3_LICENSE.txt"),
                          ("infinigen/infinigen_gpl/LICENSE", "인피니젠_gpl하위_GPL3_LICENSE.txt"), ("bpy-*.dist-info/*LICENSE*", "bpy_GPL3_LICENSE.txt")):
            g = glob.glob(os.path.join(sp, pat))
            if g: shutil.copyfile(g[0], os.path.join(LIC_DIR, name)); copied.append(name)
    if not os.path.exists(SRC_MD):
        head = f"""# 인피니젠(Infinigen) 출처 대장

만든 때: {time.strftime('%Y-%m-%d')} · 만든 도구: tools/art/도구/인피니젠방.py

## 받은 것(이것뿐)

| 이름 | 판 | 어디서 | 이용 허가 | 상업 사용 |
|---|---|---|---|---|
| infinigen(인피니젠 2 미리보기 포함) | {IGV} | 파이썬 꾸러미 저장소(PyPI) · 원 저장소 github.com/princeton-vl/infinigen | BSD-3-Clause | 가능(고지문 유지) |
| procfunc(인피니젠 2 의 절차 생성 바탕) | {PFV} | PyPI | BSD-3-Clause | 가능 |
| bpy(블렌더를 파이썬 꾸러미로) | 4.2.0 | PyPI | GPL-3.0(블렌더와 같음) | 가능 — 결과 그림·.blend 는 우리 것, 프로그램을 남에게 나눠 줄 때만 소스 공개 의무 |
| infinigen/infinigen_gpl(꾸러미에 함께 들어옴) | {IGV} | 같은 꾸러미 | GPL-3.0 | 가능 — 인피니젠 2 방 생성은 이 부분을 부르지 않음(성능용 선택 기능) |
| 그 밖의 의존 꾸러미(numpy·scipy·trimesh·shapely·opencv 등) | 설치 기록 참고 | PyPI | 각자(BSD·MIT·아파치 계열) | 가능 |

## 외부 자산·질감

- 받지 않음. 인피니젠 2 의 가구·벽·바닥·질감·하늘은 전부 코드(절차식)로 만들어진다.
- 찍을 때마다 .blend 안의 「파일에서 읽은 그림」과 「연결 파일」을 세어 아래 표에 적는다(0 이 정상, 0 이 아니면 그 칸은 쓰지 말고 출처 확인).

## 이용 허가 원문 사본

{LIC_DIR}\\ — {', '.join(copied) or '(설치 뒤 다시 씀)'}

## 생성 기록

| 때 | 칸 | 생성기 | 씨앗 | 외부 그림 | 연결 파일 | 생성 초 | 찍기 초 |
|---|---|---|---|---|---|---|---|
"""
        os.makedirs(os.path.dirname(SRC_MD), exist_ok=True)
        with open(SRC_MD, "w", encoding="utf-8") as f: f.write(head)
    if run_rec:
        with open(SRC_MD, "a", encoding="utf-8") as f:
            f.write(f"| {time.strftime('%Y-%m-%d %H:%M')} | {run_rec['칸']} | {run_rec['생성기']} | {run_rec['씨앗']} | {run_rec.get('외부그림', '?')} | "
                    f"{run_rec.get('연결파일', '?')} | {run_rec.get('생성초', '')} | {run_rec.get('찍기초', '')} |\n")


# ───────────────────────── 한 칸 ─────────────────────────
def one(kind, seed=0, t="낮", first_only=False, order=False):
    if kind not in KINDS: log("모르는 방 종류", kind, "— 쓸 수 있는 것:", "·".join(KINDS)); return 2
    if not os.path.exists(VPY): log("설치 먼저 — 「설치」"); return 2
    gen = KINDS[kind]; tag = f"{kind}_s{seed}_{t}"; out = os.path.join(OUT, tag); gdir = os.path.join(out, "생성")
    os.makedirs(gdir, exist_ok=True)
    rec = {"칸": tag, "생성기": gen, "씨앗": seed, "때": time.strftime("%Y-%m-%d %H:%M")}
    blend = os.path.join(gdir, "scene.blend")
    if not os.path.exists(blend):
        code, s = run([VPY, "-m", "infinigen2.generate", gen, "--seed", str(seed), "--output", gdir, "--save_blend"],
                      os.path.join(out, "생성_출력.txt"), 3600)
        rec["생성초"] = s; log("생성", tag, "코드", code, s, "초")
        if code != 0 or not os.path.exists(blend):
            rec["실패"] = "생성"; B._dump(os.path.join(out, "인피니젠_기록.json"), rec); log("실패: 생성 — 생성_출력.txt 확인"); return 3
    else: rec["생성초"] = "(있던 것)"
    shoot = os.path.join(CODE, "infinigen_shoot.py")
    args = [blend, out, "--장소", kind, "--시간대", t] + (["--첫장만"] if first_only else []) + os.environ.get("JJ_IG_SHOOT_ARGS", "").split()   # 시험용 덮어쓰기(예: "--화면 384 288 --표본 8 --장치 CPU")
    bl = B.blender_exe()
    cmd = ([bl, "-b", "--factory-startup", "--disable-autoexec", "-P", shoot, "--"] + args) if bl else [VPY, shoot] + args
    code, s = run(cmd, os.path.join(out, "찍기_출력.txt"), 7200)
    rec["찍기초"] = s; rec["찍기엔진"] = "블렌더" if bl else "가상환경 bpy"; log("찍기", tag, "코드", code, s, "초")
    br = B._load(os.path.join(out, "블렌더_기록.json")) or {}
    room = br.get("방") or {}
    rec["외부그림"] = len(room.get("외부그림") or []); rec["연결파일"] = len(room.get("연결파일") or [])
    rec["방"] = {k: room.get(k) for k in ("가로", "세로", "높이")}; rec["장치"] = br.get("장치")
    if code != 0:
        rec["실패"] = "찍기(코드 3 = 식별·깊이 점검 실패)"; B._dump(os.path.join(out, "인피니젠_기록.json"), rec); write_sources(rec)
        log("실패: 찍기 — 찍기_출력.txt 확인"); return 4
    J = B._load(os.path.join(out, "촬영.json"))
    t1 = time.time(); rec["장"] = B.post(J, out, "블렌더", False); rec["모음"] = B.contact(J, out); rec["뒤처리초"] = round(time.time() - t1, 1)
    bad = [r for r in rec["장"] if r.get("경고")]
    if bad: log("경고 있음:", bad)
    if order:
        rn = f"인피니젠_{tag}"
        po = B.paint_order(J, f"입체/인피니젠/{tag}", rn, (0.35, 0.5))
        B._dump(os.path.join(ART, "주문", rn + ".json"), po); rec["주문"] = rn; log("칠 주문", rn, len(po["주문"]), "장(그리기 요청은 안 넣음)")
    B._dump(os.path.join(out, "인피니젠_기록.json"), rec); write_sources(rec)
    tp = os.path.join(IG, "시간표.json"); T = B._load(tp) or {}
    T.setdefault(kind, []).append({k: rec.get(k) for k in ("때", "씨앗", "생성초", "찍기초", "뒤처리초", "장치", "방")} | {"장수": len(rec["장"])})
    B._dump(tp, T)
    log("끝", tag, len(rec["장"]), "장 —", rec["모음"])
    return 0


def check():
    r = {"가상환경": os.path.exists(VPY), "불러오기": ok_import() if os.path.exists(VPY) else False, "블렌더": B.blender_exe(), "파이썬3.11": py311(),
         "출처대장": os.path.exists(SRC_MD)}
    log("점검", json.dumps(r, ensure_ascii=False)); return 0


def main(a):
    if not a or a[0] == "점검": return check()
    with Lock():
        if a[0] == "설치": return install()
        flags = [x for x in a if x.startswith("--")]; pos = [x for x in a if not x.startswith("--")]
        seed = int(pos[1]) if len(pos) > 1 and pos[1].isdigit() else 0
        t = pos[2] if len(pos) > 2 else "낮"
        if pos[0] == "묶음":   # 첫 장 먼저 점검 → 통과해야 전체
            if one("거실", seed, t, first_only=True) != 0: log("첫 장 점검 실패 — 묶음 멈춤"); return 3
            shutil.rmtree(os.path.join(OUT, f"거실_s{seed}_{t}", "생성"), ignore_errors=True)   # 같은 씨앗은 같은 방 — 다시 생성해 시간도 잼
            codes = {k: one(k, seed, t, order="--주문" in flags) for k in BATCH}
            log("묶음 결과", codes); return 0 if all(v == 0 for v in codes.values()) else 1
        return one(pos[0], seed, t, first_only="--첫장만" in flags, order="--주문" in flags)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
