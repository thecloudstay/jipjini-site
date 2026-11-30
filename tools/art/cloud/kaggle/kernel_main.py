# -*- coding: utf-8 -*-
"""
캐글 공책(스크립트형 커널) 안에서 도는 그림체 학습 관리자 — prepare.py 가 EXPECT_RUN·DEADLINE_SEC 를 채워 올린다.

2026-12-01 대표 「캐글 자원 최대치로 — 학습 두 개 이상」: 한 번의 실행에서 묶음 여러 개를 카드 두 장에 나눠 동시에 돌린다.

흐름: ① 자원 기록(카드 이름·카드 메모리·일반 메모리·처리기 수·남은 저장 공간) → ② 이번 실행 자료 찾기(run.json 이름 대조)
     → ③ 학습 도구 설치·바탕 모델 받기(한 번만, 모든 묶음이 같은 파일을 같이 읽음)
     → ④ 묶음마다 lora_cloud_core.py 를 따로 띄움(CUDA_VISIBLE_DEVICES 로 카드 지정) → ⑤ 묶음별 결과·최대 메모리 정리

동시 실행 규칙(근거는 docs: art/학습/캐글_동시학습.md):
  · 카드 한 장에 per_gpu 개(기본 1 → 카드 두 장에 동시 2개). per_gpu=2 는 가벼운 설정(768·1장·바탕 8비트)으로만, 실측 시험용.
  · 새 프로세스는 앞 프로세스 시작 뒤 STAGGER 초가 지나고, 일반 메모리 여유가 RAM_GATE_GB 이상일 때만 띄움
    (모델을 올리는 순간 일반 메모리를 약 14GB 쓰므로 그 순간이 겹치지 않게).
  · 같은 카드에 둘째를 띄울 때는 첫째가 2분 넘게 돌고 그 카드 빈 메모리가 VRAM_GATE_GB 이상일 때만.
  · 학습 프로세스는 메모리 부족 처리기가 먼저 끊게 표시(oom_score_adj 1000) → 주 프로세스와 다른 묶음은 계속.
  · 죽은 묶음은 남은 시간에 「혼자」(다른 학습이 하나도 없을 때) 한 번 더 돌림. 카드 메모리 부족이었으면 한 번 2장 → 1장.
  · 커널 시작부터 DEADLINE_SEC - 10분에서 모든 학습을 끊음(중간 판은 남음) → 결과 정리 후 스스로 끝냄.

저장 자리(캐글 규칙: /kaggle/working 만 20GB 까지 남음):
  바탕 모델·학습 도구·자료·미리 계산분 → /kaggle/tmp (남지 않음)
  묶음별 학습 파일·시험 그림·기록       → /kaggle/working/out/<묶음>/ (남음)
  자원.json · 자원기록.csv · result.json · kernel_log.txt → /kaggle/working/out/
"""
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import zipfile
from pathlib import Path

EXPECT_RUN = "__RUN_NAME__"        # prepare.py 가 채움 — 데이터셋 판이 이번 실행 것인지 대조
DEADLINE_SEC = 14400               # prepare.py 가 채움
SD_COMMIT = "88ff6b5391e89822d0463df8769591273d0d28b1"
BASE_REPO, BASE_FILE = "cagliostrolab/animagine-xl-4.0", "animagine-xl-4.0.safetensors"
T0 = time.time()
ROOT = Path(os.environ.get("JJ_KAGGLE_ROOT", "/kaggle"))    # 시험할 때만 바꿈
DRY = os.environ.get("JJ_DRYRUN") == "1"                    # 시험: 설치·받기 없이 가짜 학습(잠깐 쉬고 끝)으로 관리 흐름만 확인
WORK = ROOT / "working"
OUT = WORK / "out"
TMP = ROOT / "tmp"
MARGIN = 600                       # 끝 10분 전 학습 끊기
STAGGER = int(os.environ.get("JJ_STAGGER", "45"))   # 프로세스 시작 사이 최소 간격(초) — 모델 올리는 순간이 겹치지 않게
RAM_GATE_GB = 15.0                 # 새 프로세스를 띄울 때 필요한 일반 메모리 여유(모델 올리는 순간 최대치 + 여유)
VRAM_GATE_GB = 7.0                 # 같은 카드에 둘째를 띄울 때 필요한 카드 빈 메모리
MIN_START = 900                    # 남은 시간이 이보다 적으면 새로 시작 안 함(시험은 120)
POLL = 5

# 카드 한 장에 두 개 돌릴 때의 가벼운 설정(공개 자료 추정 한 개 약 6~7GB — 실측으로 확정할 것)
LIGHT = {"resolution": 768, "batch_size": 1, "fp8_base": True, "sample_size": 768}


def log(msg):
    line = f"[{time.strftime('%H:%M:%S')}] {msg}"
    print(line, flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "kernel_log.txt", "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


# ───────────── 자원 재기 ─────────────
def _read(p, default=""):
    try:
        return Path(p).read_text().strip()
    except OSError:
        return default


def gpus():
    """[(번호, 이름, 전체MB, 사용MB)]"""
    if DRY:
        n = int(os.environ.get("JJ_DRY_GPUS", "2"))
        return [(i, "가짜 카드", 15360, 0) for i in range(n)]
    try:
        q = subprocess.run(["nvidia-smi", "--query-gpu=index,name,memory.total,memory.used",
                            "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=60)
        rows = []
        for line in q.stdout.splitlines():
            parts = [x.strip() for x in line.split(",")]
            if len(parts) == 4:
                rows.append((int(parts[0]), parts[1], int(float(parts[2])), int(float(parts[3]))))
        return rows
    except Exception:
        return []


def gpu_apps():
    """{pid: 사용MB} — 컨테이너에서는 번호가 안 맞을 수 있어 보조로만 씀."""
    if DRY:
        return {}
    try:
        q = subprocess.run(["nvidia-smi", "--query-compute-apps=pid,used_memory", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=30)
        d = {}
        for line in q.stdout.splitlines():
            a = [x.strip() for x in line.split(",")]
            if len(a) == 2 and a[0].isdigit():
                d[int(a[0])] = int(float(a[1]))
        return d
    except Exception:
        return {}


def meminfo():
    d = {}
    for line in _read("/proc/meminfo").splitlines():
        k, _, v = line.partition(":")
        m = re.match(r"\s*(\d+)", v)
        if m:
            d[k] = int(m.group(1)) / 2**20          # GB
    return d


def cgroup_mem():
    """(한도GB, 사용GB 중 되찾을 수 없는 몫) — 컨테이너 한도가 /proc/meminfo 보다 작을 수 있음."""
    lim = _read("/sys/fs/cgroup/memory.max") or _read("/sys/fs/cgroup/memory/memory.limit_in_bytes")
    cur = _read("/sys/fs/cgroup/memory.current") or _read("/sys/fs/cgroup/memory/memory.usage_in_bytes")
    stat = _read("/sys/fs/cgroup/memory.stat") or _read("/sys/fs/cgroup/memory/memory.stat")
    try:
        lim_b = int(lim)
        cur_b = int(cur)
    except ValueError:
        return None, None
    if lim_b > 2**50:                                   # 한도 없음
        return None, None
    m = re.search(r"^(?:total_)?inactive_file (\d+)", stat, re.M)
    cur_b -= int(m.group(1)) if m else 0
    return lim_b / 2**30, max(0, cur_b) / 2**30


def ram_state():
    """(전체GB, 사용GB, 여유GB) — /proc/meminfo 와 컨테이너 한도 중 빡빡한 쪽."""
    mi = meminfo()
    total, avail = mi.get("MemTotal", 0), mi.get("MemAvailable", 0)
    lim, used_cg = cgroup_mem()
    if lim and lim < total:
        total, avail = lim, min(avail, lim - used_cg)
    return total, total - avail, avail


def cpus():
    n = os.cpu_count() or 0
    q = _read("/sys/fs/cgroup/cpu.max").split()
    if len(q) == 2 and q[0] != "max":
        n = min(n, max(1, round(int(q[0]) / int(q[1]))))
    try:
        n = min(n, len(os.sched_getaffinity(0)))
    except AttributeError:
        pass
    return n


def disk(p):
    try:
        u = shutil.disk_usage(p)
        return round(u.total / 2**30, 1), round(u.free / 2**30, 1)
    except OSError:
        return None, None


def resources_header():
    """대표 질문 「정확히 몇 기가」 — 실행 기록 맨 앞에 찍는다."""
    g = gpus()
    total, used, avail = ram_state()
    lim, _ = cgroup_mem()
    r = {
        "카드": [{"번호": i, "이름": n, "메모리GB": round(t / 1024, 1)} for i, n, t, _ in g],
        "카드수": len(g),
        "일반메모리GB": {"전체": round(total, 1), "여유": round(avail, 1),
                     "meminfo전체": round(meminfo().get("MemTotal", 0), 1),
                     "컨테이너한도": round(lim, 1) if lim else None},
        "처리기수": cpus(),
        "저장GB": {"working(남는 자리 20GB 한도)": disk(WORK), "tmp(임시)": disk(TMP)},
        "파이썬": sys.version.split()[0],
    }
    try:
        import torch
        r["torch"] = torch.__version__
    except Exception:
        pass
    (OUT / "자원.json").write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
    log("━━ 자원 ━━")
    for c in r["카드"]:
        log(f"카드 {c['번호']}: {c['이름']} · {c['메모리GB']}GB")
    log(f"일반 메모리: 전체 {r['일반메모리GB']['전체']}GB · 여유 {r['일반메모리GB']['여유']}GB"
        f" (meminfo {r['일반메모리GB']['meminfo전체']}GB · 컨테이너 한도 {r['일반메모리GB']['컨테이너한도']})")
    log(f"처리기: {r['처리기수']}개")
    for k, (t, f) in r["저장GB"].items():
        log(f"저장 {k}: 전체 {t}GB · 남음 {f}GB")
    log("━━━━━━━━")
    return r


def proc_tree_mem(root_pid):
    """프로세스와 그 자식들의 (익명 메모리 합 GB, 프로세스 번호들). 익명 = 실제로 차지한 몫(공유 바탕 모델 파일 쪽 제외)."""
    kids = {}
    for d in Path("/proc").iterdir():
        if not d.name.isdigit():
            continue
        st = _read(d / "stat")
        m = re.match(r"^\d+ \(.*\) \S (\d+)", st)
        if m:
            kids.setdefault(int(m.group(1)), []).append(int(d.name))
    pids, todo = [], [root_pid]
    while todo:
        p = todo.pop()
        pids.append(p)
        todo += kids.get(p, [])
    kb = 0
    for p in pids:
        m = re.search(r"^RssAnon:\s+(\d+)", _read(f"/proc/{p}/status"), re.M)
        kb += int(m.group(1)) if m else 0
    return kb / 2**20, pids


# ───────────── 준비 ─────────────
def result(state, **kw):
    d = {"run": EXPECT_RUN, "state": state, "minutes": round((time.time() - T0) / 60, 1)}
    d.update(kw)
    (OUT / "result.json").write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    log("결과: " + json.dumps({k: v for k, v in d.items() if k != "bundles"}, ensure_ascii=False))


def find_bundle():
    """/kaggle/input 아래(붙는 위치가 판마다 달라 통째로 찾음)에서 run.json 이 있는 폴더."""
    for rj in sorted((ROOT / "input").rglob("run.json")):
        try:
            d = json.loads(rj.read_text(encoding="utf-8"))
        except Exception:
            continue
        if d.get("name") == EXPECT_RUN:
            return rj.parent, d
        log(f"다른 실행의 자료 판: {d.get('name')} ({rj})")
    return None, None


def unpack(z: Path, dst: Path):
    shutil.rmtree(dst, ignore_errors=True)
    dst.mkdir(parents=True)
    if z.is_dir():                                     # 캐글이 압축을 미리 풀어 둔 경우
        shutil.copytree(z, dst, dirs_exist_ok=True)
        return dst
    with zipfile.ZipFile(z) as zf:
        for m in zf.namelist():                        # 바깥으로 빠지는 경로 막기
            if m.startswith("/") or ".." in Path(m).parts:
                raise SystemExit(f"압축 안 경로가 이상함: {m}")
        zf.extractall(dst)
    return dst


def install_sd_scripts(sd: Path):
    if not (sd / ".git").exists():
        subprocess.run(["git", "clone", "-q", "https://github.com/kohya-ss/sd-scripts", str(sd)], check=True)
    subprocess.run(["git", "-C", str(sd), "checkout", "-q", SD_COMMIT], check=True)
    # 캐글 기본 torch(카드 드라이버에 맞춘 판)를 바꾸지 않게 묶어 둠
    import importlib.metadata as md
    pins = []
    for pkg in ("torch", "torchvision", "torchaudio"):
        try:
            pins.append(f"{pkg}=={md.version(pkg)}")
        except md.PackageNotFoundError:
            pass
    cons = TMP / "constraints.txt"
    cons.write_text("\n".join(pins) + "\n", encoding="utf-8")
    log("묶은 판: " + ", ".join(pins))
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-c", str(cons), "-r", "requirements.txt"],
                   cwd=sd, check=True)


def fetch_base():
    """바탕 모델 6.94GB 를 한 번만 받음 — 모든 묶음 프로세스가 같은 파일을 읽음(파일 쪽 메모리는 운영체제가 같이 씀)."""
    if DRY:
        p = TMP / "base" / BASE_FILE
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"0")
        return str(p)
    from huggingface_hub import hf_hub_download
    return hf_hub_download(BASE_REPO, BASE_FILE, local_dir=str(TMP / "base"), token=os.environ.get("HF_TOKEN") or None)


def load_plan(run, src):
    """run.json → 묶음 목록. 옛 형식(묶음 하나·data.zip)도 받음."""
    if "bundles" in run:
        return int(run.get("per_gpu", 1)), run["bundles"]
    return 1, [{"key": run.get("bundle", "props"), "zip": "data.zip", "cfg": run.get("cfg", {})}]


# ───────────── 묶음 일감 ─────────────
class Job:
    def __init__(self, spec, data_dir, per_gpu):
        self.key = spec["key"]
        self.cfg = dict(spec.get("cfg", {}))
        if per_gpu >= 2:
            self.cfg.update(LIGHT)
        self.light = per_gpu >= 2
        self.data_dir = data_dir
        self.state = "대기"
        self.tries = 0
        self.solo = False
        self.proc = None
        self.gpu = None
        self.t_start = None
        self.history = []                 # 시도마다 {시도, 카드, 분, 상태, 최대카드MB, 최대일반GB, 설정}
        self.peak_vram = 0
        self.peak_ram = 0.0

    @property
    def out(self):
        return OUT / self.key

    def log_path(self):
        return self.out / "학습기록.txt"


def classify(job, rc):
    tail = ""
    try:
        tail = job.log_path().read_text(encoding="utf-8", errors="ignore")[-6000:]
    except OSError:
        pass
    low = tail.lower()
    if "out of memory" in low or "outofmemoryerror" in low or "cuda error: out of memory" in low:
        return "카드메모리부족"
    if rc in (-9, 137) or "killed" in low[-300:]:
        return "일반메모리부족"
    return "실패"


def start(job, gpu, base, sd, left):
    job.tries += 1
    job.gpu = gpu
    job.out.mkdir(parents=True, exist_ok=True)
    cfg = dict(job.cfg)
    cfg.update({"name": f"{EXPECT_RUN}_{job.key}", "mixed_precision": "fp16",   # T4 에 bf16 없음
                "base_path": base, "keep_work": True, "te_cache_disk": True,
                "data_workers": 1, "oom_first": True})
    spec = {"cfg": cfg, "data_dir": str(job.data_dir), "work_dir": str(TMP / "work" / job.key),
            "base_dir": str(TMP / "base"), "sd_dir": str(sd), "out_dir": str(job.out / "model"),
            "max_train_sec": max(60, left)}
    jf = TMP / "jobs" / f"{job.key}_{job.tries}.json"
    jf.parent.mkdir(parents=True, exist_ok=True)
    jf.write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")
    env = dict(os.environ, CUDA_VISIBLE_DEVICES=str(gpu), PYTHONUTF8="1", HF_HOME=str(TMP / "hf"))
    if DRY:
        secs = float(os.environ.get("JJ_DRY_SEC", "3"))
        fail = os.environ.get("JJ_DRY_FAIL", "")       # 예: props:1 → props 첫 시도는 카드 메모리 부족으로 죽음
        code = ("import sys,time,json,pathlib;time.sleep(%r);" % secs)
        if f"{job.key}:{job.tries}" in fail.split(","):
            code += "print('torch.OutOfMemoryError: CUDA out of memory');sys.exit(1)"
        else:
            code += ("s=json.load(open(sys.argv[1]));o=pathlib.Path(s['out_dir']);o.mkdir(parents=True,exist_ok=True);"
                     "(o/'train_config.json').write_text(json.dumps({'finished':True}));print('가짜 학습 끝')")
        cmd = [sys.executable, "-c", code, str(jf)]
    else:
        cmd = [sys.executable, str(TMP / "code" / "lora_cloud_core.py"), str(jf)]
    fh = open(job.log_path(), "a", encoding="utf-8")
    fh.write(f"\n===== 시도 {job.tries} · 카드 {gpu} · {time.strftime('%H:%M:%S')} =====\n")
    fh.flush()
    job.proc = subprocess.Popen(cmd, cwd=str(TMP / "code"), env=env, stdout=fh, stderr=subprocess.STDOUT,
                                start_new_session=True)
    job.fh = fh
    job.t_start = time.time()
    job.state = "도는중"
    job.try_vram = 0
    job.try_ram = 0.0
    log(f"시작 {job.key} · 카드 {gpu} · 시도 {job.tries}{' (혼자)' if job.solo else ''}"
        f" · 해상도 {cfg.get('resolution', 896)} · 한 번 {cfg.get('batch_size', 2)}장"
        f"{' · 바탕 8비트' if cfg.get('fp8_base') else ''} · 학습 한도 {spec['max_train_sec'] / 60:.0f}분")


def finish(job, rc, left):
    job.fh.close()
    mins = (time.time() - job.t_start) / 60
    if rc == 0:
        conf = {}
        try:
            conf = json.loads((job.out / "model" / "train_config.json").read_text(encoding="utf-8"))
        except Exception:
            pass
        st = "끝" if conf.get("finished", True) else "시간한도로끊김"
    else:
        st = classify(job, rc)
    job.history.append({"시도": job.tries, "카드": job.gpu, "분": round(mins, 1), "상태": st, "종료값": rc,
                        "최대카드MB": job.try_vram, "최대일반메모리GB": round(job.try_ram, 2),
                        "혼자": job.solo, "가벼운설정": bool(job.cfg.get("fp8_base"))})
    log(f"끝 {job.key} · {st} · {mins:.1f}분 · 최대 카드 {job.try_vram}MB · 최대 일반 {job.try_ram:.1f}GB")
    job.proc = None
    if st in ("끝", "시간한도로끊김"):
        job.state = st
        return
    if job.tries < 2 and left > MIN_START:
        job.solo = True                                  # 남은 시간에 혼자 다시
        if job.light:                                    # 가벼운 설정이 실패했으면 보통 설정으로 혼자
            for k in LIGHT:
                job.cfg.pop(k, None)
            job.light = False
        if st == "카드메모리부족" and int(job.cfg.get("batch_size", 2)) > 1:
            job.cfg["batch_size"] = 1
        job.state = "대기"
        log(f"다시 줄 세움 {job.key}: 혼자 · 한 번 {job.cfg.get('batch_size', 2)}장")
    else:
        job.state = st


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    TMP.mkdir(parents=True, exist_ok=True)
    global MIN_START
    log(f"시작: {EXPECT_RUN} · 스스로 끝내기 {DEADLINE_SEC // 60}분")
    res = resources_header()
    if not res["카드"]:
        (OUT / "GPU_NONE.txt").write_text("그래픽 카드 없음 — 휴대폰 인증 필요 가능성\n", encoding="utf-8")
        result("그래픽카드없음", resources=res)
        sys.exit(3)
    free = shutil.disk_usage(TMP).free / 2**30
    if free < 20 and not DRY:
        result("공간부족", free_gb=round(free, 1), resources=res)
        sys.exit(4)

    src, run = find_bundle()
    if src is None:
        result("자료판불일치", resources=res)
        sys.exit(5)
    per_gpu, specs = load_plan(run, src)
    if run.get("test"):
        MIN_START = 120
    jobs = []
    for sp in specs:
        jobs.append(Job(sp, unpack(src / sp.get("zip", "data.zip"), TMP / "data" / sp["key"]), per_gpu))
    jobs.sort(key=lambda j: -int(j.cfg.get("target_steps", 0)))   # 긴 묶음 먼저 → 두 판째가 짧은 것끼리라 전체가 일찍 끝남
    log(f"묶음 {len(jobs)}개: {', '.join(j.key for j in jobs)} · 카드 {len(res['카드'])}장 × 카드당 {per_gpu}개")

    (TMP / "code").mkdir(exist_ok=True)
    shutil.copy2(src / "lora_cloud_core.py", TMP / "code" / "lora_cloud_core.py")
    sd = TMP / "sd-scripts"
    if not DRY:
        install_sd_scripts(sd)
    base = fetch_base()
    log(f"바탕 모델 한 번 받음: {base}")

    n_gpu = len(res["카드"])
    peaks = {"카드MB": {i: 0 for i in range(n_gpu)}, "일반메모리GB": 0.0}
    csv = open(OUT / "자원기록.csv", "a", encoding="utf-8")
    csv.write("경과초," + ",".join(f"카드{i}MB" for i in range(n_gpu)) + ",일반메모리사용GB,일반메모리여유GB,도는묶음\n")
    last_start, last_csv, killed = 0.0, 0.0, False

    while True:
        now = time.time()
        left = DEADLINE_SEC - (now - T0) - MARGIN
        running = [j for j in jobs if j.state == "도는중"]
        # ① 끝난 것 거두기
        for j in running:
            rc = j.proc.poll()
            if rc is not None:
                finish(j, rc, left)
        running = [j for j in jobs if j.state == "도는중"]
        # ② 재기(카드별 사용량·일반 메모리·묶음별 최대치)
        g = gpus()
        used = {i: u for i, _, _, u in g}
        _, ram_used, ram_avail = ram_state()
        peaks["일반메모리GB"] = max(peaks["일반메모리GB"], ram_used)
        apps = gpu_apps()
        for i in used:
            peaks["카드MB"][i] = max(peaks["카드MB"].get(i, 0), used[i])
        for j in running:
            rss, pids = proc_tree_mem(j.proc.pid)
            j.try_ram = max(j.try_ram, rss)
            mine = sum(apps.get(p, 0) for p in pids)
            if not mine and sum(1 for k in running if k.gpu == j.gpu) == 1:
                mine = used.get(j.gpu, 0)                 # 그 카드에 혼자면 카드 사용량 = 이 묶음
            j.try_vram = max(j.try_vram, mine)
            j.peak_vram = max(j.peak_vram, j.try_vram)
            j.peak_ram = max(j.peak_ram, j.try_ram)
        if now - last_csv >= 15:
            csv.write(f"{now - T0:.0f}," + ",".join(str(used.get(i, 0)) for i in range(n_gpu))
                      + f",{ram_used:.2f},{ram_avail:.2f},{'+'.join(j.key for j in running)}\n")
            csv.flush()
            last_csv = now
        # ③ 시간 한도: 각 학습은 스스로 끊지만, 넘기면 강제로
        if left < -240 and running and not killed:
            log("전체 시간 한도 — 남은 학습을 강제로 끊음")
            for j in running:
                try:
                    os.killpg(j.proc.pid, signal.SIGTERM)
                except OSError:
                    pass
            killed = True
        pending = [j for j in jobs if j.state == "대기"]
        if not pending and not running:
            break
        if not running and (not pending or left < MIN_START):
            for j in pending:
                j.state = "시간부족으로못함"
            break
        # ④ 새로 띄우기
        if pending and left >= MIN_START and now - last_start >= STAGGER:
            j = pending[0]
            busy = {i: [k for k in running if k.gpu == i] for i in range(n_gpu)}
            cand = None
            if j.solo:
                if not running:
                    cand = 0
            else:
                for i in range(n_gpu):
                    if not busy[i]:
                        cand = i
                        break
                if cand is None and per_gpu >= 2:
                    for i in range(n_gpu):
                        if len(busy[i]) < per_gpu and all(now - k.t_start >= 120 for k in busy[i]) \
                                and (g[i][2] - used.get(i, 0)) / 1024 >= VRAM_GATE_GB:
                            cand = i
                            break
            if cand is not None and (ram_avail >= RAM_GATE_GB or not running or DRY):
                start(j, cand, base, sd, left)
                last_start = now
            elif cand is not None and int(now) % 60 < POLL:
                log(f"대기 {j.key}: 일반 메모리 여유 {ram_avail:.1f}GB < {RAM_GATE_GB}GB")
        time.sleep(POLL if not DRY else 0.2)
    csv.close()

    # ⑤ 정리
    bundles = []
    for j in jobs:
        files = sorted(p.name for p in (j.out / "model").glob("*.safetensors")) if (j.out / "model").is_dir() else []
        b = {"key": j.key, "state": j.state, "tries": j.tries, "gpu_last": j.gpu,
             "minutes": round(sum(h["분"] for h in j.history), 1),
             "peak_vram_mb": j.peak_vram, "peak_ram_gb": round(j.peak_ram, 2),
             "files": files, "history": j.history}
        (j.out).mkdir(parents=True, exist_ok=True)
        (j.out / "묶음결과.json").write_text(json.dumps(b, ensure_ascii=False, indent=2), encoding="utf-8")
        bundles.append(b)
    for p in WORK.iterdir():                            # 남는 자리 정리: out 말고는 지움(20GB 한도 보호)
        if p != OUT:
            shutil.rmtree(p, ignore_errors=True) if p.is_dir() else p.unlink(missing_ok=True)
    ok = [b for b in bundles if b["state"] in ("끝", "시간한도로끊김")]
    if len(ok) == len(bundles):
        st = "끝" if all(b["state"] == "끝" for b in bundles) else "시간한도로끊김"
    elif ok:
        st = "일부실패"
    else:
        st = "학습실패"
    size = sum(f.stat().st_size for f in OUT.rglob("*") if f.is_file()) / 2**20
    log("━━ 묶음별 ━━")
    for b in bundles:
        log(f"{b['key']}: {b['state']} · {b['minutes']}분 · 시도 {b['tries']} · 최대 카드 {b['peak_vram_mb']}MB"
            f" · 최대 일반 {b['peak_ram_gb']}GB")
    log(f"전체 최대: 카드 {peaks['카드MB']}MB · 일반 메모리 {peaks['일반메모리GB']:.1f}GB")
    result(st, gpu=res["카드"][0]["이름"], per_gpu=per_gpu, out_mb=round(size), resources=res,
           peaks={"카드MB": peaks["카드MB"], "일반메모리GB": round(peaks["일반메모리GB"], 2)}, bundles=bundles)


if __name__ == "__main__":
    main()
