# -*- coding: utf-8 -*-
"""
소품·동물·배경 그림체 학습(로라) — 클라우드(모달·캐글) 안에서 도는 핵심 (2026-11-30)

바탕 모델: 애니마진 4.0 (cagliostrolab/animagine-xl-4.0 의 animagine-xl-4.0.safetensors, 6.94GB)
  근거: tools/art/comfy.py CKPT, tools/art/train_style.py CK 가 같은 파일을 씀 → 집 학습판과 같은 바탕.
  허가: CreativeML Open RAIL++-M(상업 사용 허용). 바꾸려면 설정 base_repo / base_file 한 줄.
학습 도구: kohya-ss/sd-scripts (아파치 2.0), 커밋 고정.

자료 폴더 규칙(집 train_style.py 와 같음):
  <자료>/10_props/그림.png + 그림.txt   ← 폴더 앞 숫자 = 되풀이 수
설명 글(.txt) 맨 앞에 부름말(jjprop)이 없으면 붙여서 씀(글 미리 계산과 섞기는 함께 못 써서 섞기 없음).

2026-12-01 캐글 동시 학습(카드 두 장·묶음 여러 개)용으로 넓힘 — 모달 호출은 기본값 그대로라 바뀌는 것 없음:
  base_path      : 바탕 모델을 이미 받아 둔 경로(여러 프로세스가 같은 파일을 같이 읽음 — 받기 한 번)
  keep_work      : 작업 폴더를 지우지 않음(다시 돌릴 때 잠재값·글 조건 미리 계산분을 그대로 씀)
  te_cache_disk  : 글 조건 미리 계산을 디스크에 둠
  data_workers   : 자료 읽기 일꾼 수(잠재값을 디스크에 미리 계산하면 0~1이면 충분)
  fp8_base       : 바탕 모델 본체를 8비트로 올림(카드 한 장에 두 개 돌릴 때만, 실측 전 시험 설정)
  sample_size    : 시험 그림 크기(없으면 resolution)
  oom_first      : 일반 메모리가 모자라면 이 학습이 먼저 끊기게(주 프로세스 보호)
단독 실행: python lora_cloud_core.py <일감.json>  (캐글 주 프로세스가 묶음마다 따로 띄움)
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

DEFAULTS = {
    "name": "jjprop_props",
    "trigger": "jjprop",
    "sd_scripts_commit": "88ff6b5391e89822d0463df8769591273d0d28b1",   # 2026-11-23 main
    "base_repo": "cagliostrolab/animagine-xl-4.0",
    "base_file": "animagine-xl-4.0.safetensors",
    "resolution": 896,
    "batch_size": 2,
    "target_steps": 1200,            # 바퀴 수는 자료 양에 맞춰 이 걸음 수 근처로 자동 계산
    "save_every_n_epochs": 2,
    "network_dim": 32,
    "network_alpha": 16,
    "lr": 1e-4,
    "optimizer": "AdamW8bit",
    "scheduler": "cosine",
    "warmup_steps": 50,
    "mixed_precision": "bf16",       # L4 는 bf16 지원. 캐글 T4 는 bf16 이 없어 fp16 으로 덮어씀
    "seed": 42,
    "sample_steps": 28,
    "sample_prompts": [
        "{t}, retro 1990s anime, cel shading, pastel colors, a small red rice cooker on a kitchen table, simple background",
        "{t}, retro 1990s anime, cel shading, pastel colors, a fluffy white puppy sitting, simple background",
        "{t}, retro 1990s anime, cel shading, pastel colors, a bankbook and a ballpoint pen on a desk, simple background",
    ],
    "negative": "lowres, bad anatomy, text, watermark, signature, blurry, 3d, photo",
    "base_path": "",
    "keep_work": False,
    "te_cache_disk": False,
    "data_workers": 2,
    "fp8_base": False,
    "sample_size": 0,
    "oom_first": False,
}

IMG_EXT = {".png", ".jpg", ".jpeg", ".webp"}


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def _oom_first():
    """리눅스 메모리 부족 처리기가 이 프로세스부터 끊게(주 프로세스·다른 묶음 보호). 올리기만 하므로 권한 필요 없음."""
    try:
        with open("/proc/self/oom_score_adj", "w") as fh:
            fh.write("1000")
    except OSError:
        pass


def sh(cmd, cwd=None, timeout=None, oom_first=False):
    """명령 실행. timeout(초)을 넘기면 끊고 False(그때까지 저장된 중간 판은 남음). 정상 끝이면 True."""
    log("$ " + " ".join(map(str, cmd)))
    p = subprocess.Popen(list(map(str, cmd)), cwd=cwd, preexec_fn=_oom_first if oom_first else None)
    try:
        rc = p.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        log(f"시간 한도 {timeout:.0f}초 도달 — 학습을 끊음(중간 판은 남음)")
        p.terminate()
        try:
            p.wait(timeout=60)
        except subprocess.TimeoutExpired:
            p.kill()
        return False
    if rc != 0:
        raise subprocess.CalledProcessError(rc, cmd)
    return True


def prepare_data(src: Path, dst: Path, trigger: str):
    """자료를 작업 폴더로 복사하며 설명 글 맨 앞에 부름말을 보장. [(폴더, 되풀이, 장수)]"""
    shutil.rmtree(dst, ignore_errors=True)
    subsets = []
    for d in sorted([p for p in src.rglob("*") if p.is_dir()] + [src]):
        imgs = sorted(f for f in d.iterdir() if f.is_file() and f.suffix.lower() in IMG_EXT)
        if not imgs:
            continue
        m = re.match(r"^(\d+)_(.+)$", d.name)
        rep, label = (int(m.group(1)), m.group(2)) if m else (1, d.name)
        out = dst / f"{rep}_{label}"
        out.mkdir(parents=True, exist_ok=True)
        for f in imgs:
            shutil.copy2(f, out / f.name)
            cap = f.with_suffix(".txt")
            text = cap.read_text(encoding="utf-8").strip() if cap.exists() else label.replace("_", " ")
            if not text.lower().startswith(trigger.lower()):
                text = f"{trigger}, {text}"
            (out / f.with_suffix(".txt").name).write_text(text, encoding="utf-8")
        subsets.append((out, rep, len(imgs)))
        log(f"묶음 {label}: {len(imgs)}장 × {rep}회")
    if not subsets:
        raise SystemExit(f"그림이 없습니다: {src}")
    return subsets


def write_dataset_toml(cfg, subsets, path: Path):
    r = cfg["resolution"]
    lines = ["[general]", "caption_extension = '.txt'", "enable_bucket = true", "",
             "[[datasets]]", f"resolution = {r}", f"batch_size = {cfg['batch_size']}",
             "min_bucket_reso = 512", f"max_bucket_reso = {int(r * 1.3) // 64 * 64}", ""]
    for d, rep, _ in subsets:
        lines += ["  [[datasets.subsets]]", f"  image_dir = '{d.as_posix()}'", f"  num_repeats = {rep}", ""]
    path.write_text("\n".join(lines), encoding="utf-8")


def epochs_for(cfg, subsets):
    per_epoch = max(1, -(-sum(n * rep for _, rep, n in subsets) // cfg["batch_size"]))
    ep = max(1, round(cfg["target_steps"] / per_epoch))
    log(f"한 바퀴 {per_epoch}걸음 × {ep}바퀴 ≈ {per_epoch * ep}걸음")
    return ep


def write_prompts(cfg, path: Path):
    """같은 씨앗으로 부름말 있음/없음 한 쌍씩."""
    rows = []
    sz = int(cfg.get("sample_size") or cfg["resolution"])
    for i, p in enumerate(cfg["sample_prompts"]):
        seed = cfg["seed"] + i
        with_t = p.format(t=cfg["trigger"])
        without = p.replace("{t}, ", "").format(t="")
        for txt in (with_t, without):
            rows.append(f"{txt} --n {cfg['negative']} --w {sz} --h {sz} --s {cfg['sample_steps']} --l 6 --d {seed}")
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")


def run(cfg_in: dict, data_dir: str, work_dir: str, base_dir: str, sd_dir: str,
        out_dir: str = None, max_train_sec: float = None) -> Path:
    """out_dir: 결과 폴더(없으면 work_dir/output). 캐글은 저장되는 /kaggle/working 아래로 바로 씀.
    max_train_sec: 학습 명령이 이 초를 넘으면 끊음(캐글 한 번 최대 시간 안에서 스스로 끝내기)."""
    cfg = dict(DEFAULTS)
    cfg.update({k: v for k, v in cfg_in.items() if v not in (None, "")})
    work = Path(work_dir)
    if not cfg["keep_work"]:
        shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True, exist_ok=True)
    out_dir = Path(out_dir) if out_dir else work / "output"
    shutil.rmtree(out_dir, ignore_errors=True)
    out_dir.mkdir(parents=True)
    log("설정: " + json.dumps(cfg, ensure_ascii=False))

    if cfg["base_path"] and Path(cfg["base_path"]).is_file():
        base = cfg["base_path"]                      # 주 프로세스가 한 번 받아 둔 것을 같이 읽음
    else:
        from huggingface_hub import hf_hub_download
        base = hf_hub_download(cfg["base_repo"], cfg["base_file"], local_dir=base_dir,
                               token=os.environ.get("HF_TOKEN") or None)
    log(f"바탕 모델: {base}")

    if cfg["keep_work"] and (work / "data").is_dir():
        subsets = []                                 # 다시 돌리기: 이미 만든 자료·미리 계산분 그대로
        for d in sorted(p for p in (work / "data").iterdir() if p.is_dir()):
            m = re.match(r"^(\d+)_(.+)$", d.name)
            n = sum(1 for f in d.iterdir() if f.suffix.lower() in IMG_EXT)
            if m and n:
                subsets.append((d, int(m.group(1)), n))
    else:
        subsets = []
    if not subsets:
        subsets = prepare_data(Path(data_dir), work / "data", cfg["trigger"])
    toml = work / "dataset.toml"
    write_dataset_toml(cfg, subsets, toml)
    prompts = work / "prompts.txt"
    write_prompts(cfg, prompts)
    ep = int(cfg.get("epochs") or epochs_for(cfg, subsets))
    save_every = min(cfg["save_every_n_epochs"], ep)

    args = [sys.executable, "sdxl_train_network.py",
            f"--pretrained_model_name_or_path={base}", f"--dataset_config={toml}",
            f"--output_dir={out_dir}", f"--output_name={cfg['name']}", "--save_model_as=safetensors",
            "--network_module=networks.lora", f"--network_dim={cfg['network_dim']}",
            f"--network_alpha={cfg['network_alpha']}", "--network_train_unet_only",
            "--cache_text_encoder_outputs", "--cache_latents", "--cache_latents_to_disk",
            f"--learning_rate={cfg['lr']}", f"--unet_lr={cfg['lr']}",
            f"--optimizer_type={cfg['optimizer']}", f"--lr_scheduler={cfg['scheduler']}",
            f"--lr_warmup_steps={cfg['warmup_steps']}",
            f"--max_train_epochs={ep}", f"--save_every_n_epochs={save_every}",
            f"--mixed_precision={cfg['mixed_precision']}", "--save_precision=fp16", "--no_half_vae",
            "--gradient_checkpointing", "--sdpa", f"--seed={cfg['seed']}",
            f"--max_data_loader_n_workers={int(cfg['data_workers'])}",
            f"--sample_prompts={prompts}", f"--sample_every_n_epochs={save_every}",
            "--sample_at_first", "--sample_sampler=euler_a"]
    if cfg["te_cache_disk"]:
        args.append("--cache_text_encoder_outputs_to_disk")
    if cfg["keep_work"]:
        args.append("--skip_cache_check")            # 다시 돌릴 때 미리 계산분 검사 생략
    if cfg["fp8_base"]:
        args.append("--fp8_base")
    t0 = time.time()
    finished = sh(args, cwd=sd_dir, timeout=max_train_sec, oom_first=cfg["oom_first"])
    minutes = (time.time() - t0) / 60
    cfg["epochs"] = ep
    cfg["finished"] = finished          # False = 시간 한도로 끊김(마지막 중간 판까지만)
    (out_dir / "train_config.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    (out_dir / "train_minutes.txt").write_text(f"{minutes:.1f}\n")
    log(f"학습 끝: {minutes:.1f}분")
    return out_dir


def _main_cli():
    """캐글 주 프로세스가 묶음마다 띄우는 단독 실행. 일감 json: cfg·data_dir·work_dir·base_dir·sd_dir·out_dir·max_train_sec."""
    job = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    run(job["cfg"], data_dir=job["data_dir"], work_dir=job["work_dir"], base_dir=job["base_dir"],
        sd_dir=job["sd_dir"], out_dir=job.get("out_dir"), max_train_sec=job.get("max_train_sec"))


if __name__ == "__main__":
    _main_cli()
