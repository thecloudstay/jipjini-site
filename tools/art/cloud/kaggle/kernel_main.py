# -*- coding: utf-8 -*-
"""
캐글 공책(스크립트형 커널) 안에서 도는 그림체 학습 시작점 — prepare.py 가 EXPECT_RUN 을 채워 올린다.

흐름: 그래픽 카드 확인 → 붙은 비공개 데이터셋에서 이번 실행 자료 찾기(run.json 이름 대조) → 자료 풀기
     → 학습 도구(kohya-ss/sd-scripts 고정 커밋) 설치 → lora_cloud_core.run → 결과 정리

저장 자리(캐글 규칙: /kaggle/working 만 20GB 까지 남고 나머지는 끝나면 지워짐):
  바탕 모델 6.94GB·학습 도구·자료·잠재값 임시 파일 → /kaggle/tmp (남지 않음)
  학습 파일(중간 판 포함)·시험 그림·설정·기록     → /kaggle/working/out (남음, 약 1~2GB)
카드: T4(16GB) 한 장만 씀. T4 는 bf16 이 없어 fp16 혼합 정밀도.
스스로 끝내기: 커널 시작부터 DEADLINE_SEC - 여유 10분에서 학습을 끊음(중간 판은 남음).
"""
import json
import os
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path

EXPECT_RUN = "__RUN_NAME__"        # prepare.py 가 채움 — 데이터셋 판이 이번 실행 것인지 대조
DEADLINE_SEC = 14400               # prepare.py 가 채움(본 학습 4시간, 시험 40분)
SD_COMMIT = "88ff6b5391e89822d0463df8769591273d0d28b1"
T0 = time.time()
ROOT = Path(os.environ.get("JJ_KAGGLE_ROOT", "/kaggle"))    # 시험할 때만 바꿈
WORK = ROOT / "working"
OUT = WORK / "out"
TMP = ROOT / "tmp"
MARGIN = 600


def log(msg):
    line = f"[{time.strftime('%H:%M:%S')}] {msg}"
    print(line, flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "kernel_log.txt", "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def result(state, **kw):
    d = {"run": EXPECT_RUN, "state": state, "minutes": round((time.time() - T0) / 60, 1)}
    d.update(kw)
    (OUT / "result.json").write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    log("결과: " + json.dumps(d, ensure_ascii=False))


def gpu_ok():
    try:
        q = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
                           capture_output=True, text=True, timeout=60)
        names = [x.strip() for x in q.stdout.splitlines() if x.strip()]
    except Exception:
        names = []
    log("그래픽 카드: " + (", ".join(names) if names else "없음"))
    return names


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


def unpack_data(src: Path, dst: Path):
    """data.zip 이면 풀고, 캐글이 미리 풀어 둔 data/ 폴더면 그대로 복사."""
    shutil.rmtree(dst, ignore_errors=True)
    dst.mkdir(parents=True)
    z = src / "data.zip"
    if z.is_file():
        with zipfile.ZipFile(z) as zf:
            for m in zf.namelist():          # 바깥으로 빠지는 경로 막기
                if m.startswith("/") or ".." in Path(m).parts:
                    raise SystemExit(f"압축 안 경로가 이상함: {m}")
            zf.extractall(dst)
        return dst
    for cand in (src / "data", src / "data.zip"):
        if cand.is_dir():
            shutil.copytree(cand, dst, dirs_exist_ok=True)
            return dst
    raise SystemExit("자료(data.zip 또는 data/)가 데이터셋에 없음")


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


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    TMP.mkdir(parents=True, exist_ok=True)
    log(f"시작: {EXPECT_RUN} · 스스로 끝내기 {DEADLINE_SEC // 60}분")
    names = gpu_ok()
    if not names:
        (OUT / "GPU_NONE.txt").write_text("그래픽 카드 없음 — 휴대폰 인증 필요 가능성\n", encoding="utf-8")
        result("그래픽카드없음")
        sys.exit(3)
    os.environ["CUDA_VISIBLE_DEVICES"] = "0"          # T4 두 장 중 한 장만
    os.environ["HF_HOME"] = str(TMP / "hf")
    os.environ["PYTHONUTF8"] = "1"

    free = shutil.disk_usage(TMP).free / 2**30
    log(f"임시 자리 남은 공간 {free:.0f}GB")
    if free < 20:
        result("공간부족", free_gb=round(free, 1))
        sys.exit(4)

    src, run = find_bundle()
    if src is None:
        result("자료판불일치")
        sys.exit(5)
    data = unpack_data(src, TMP / "data")
    sys.path.insert(0, str(TMP / "code"))
    (TMP / "code").mkdir(exist_ok=True)
    shutil.copy2(src / "lora_cloud_core.py", TMP / "code" / "lora_cloud_core.py")

    sd = TMP / "sd-scripts"
    install_sd_scripts(sd)

    import lora_cloud_core as core
    cfg = dict(run.get("cfg", {}))
    cfg["name"] = EXPECT_RUN
    cfg["mixed_precision"] = "fp16"                   # T4 에 bf16 없음
    left = DEADLINE_SEC - (time.time() - T0) - MARGIN
    if left < 300:
        result("시간부족")
        sys.exit(6)
    log(f"학습에 쓸 수 있는 시간 {left / 60:.0f}분")
    try:
        core.run(cfg, data_dir=str(data), work_dir=str(TMP / "work"), base_dir=str(TMP / "base"),
                 sd_dir=str(sd), out_dir=str(OUT / "model"), max_train_sec=left)
    except Exception as e:
        result("학습실패", error=str(e)[:500])
        raise
    conf = json.loads((OUT / "model" / "train_config.json").read_text(encoding="utf-8"))
    # 남는 자리 정리: out 말고는 지움(20GB 한도 보호)
    for p in WORK.iterdir():
        if p != OUT:
            shutil.rmtree(p, ignore_errors=True) if p.is_dir() else p.unlink(missing_ok=True)
    size = sum(f.stat().st_size for f in OUT.rglob("*") if f.is_file()) / 2**20
    result("끝" if conf.get("finished", True) else "시간한도로끊김", gpu=names[0], out_mb=round(size))


if __name__ == "__main__":
    main()
