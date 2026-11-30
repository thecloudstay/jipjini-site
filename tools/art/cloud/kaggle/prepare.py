# -*- coding: utf-8 -*-
"""
캐글에 올릴 두 폴더를 만든다(깃허브 자동 작업 lora-kaggle.yml 이 부름).

  python3 -I prepare.py --user <캐글 사용자이름> --name <실행이름> --bundle props|bg|test
                        --steps 1200 --deadline 14400 --data-zip <자료.zip> --out <폴더>

  <폴더>/dataset/  dataset-metadata.json · run.json(설정) · lora_cloud_core.py · data.zip  → 비공개 데이터셋
  <폴더>/kernel/   kernel-metadata.json(비공개·카드 켬·인터넷 켬) · kernel_main.py      → 커널

자료 검사(우리가 만든 그림만 올리기 위한 문지기):
  압축 안은 「숫자_영문이름/」 폴더 아래 그림(.png .jpg .jpeg .webp)과 설명 글(.txt)만.
  폴더·파일 이름에 수집·참고·연구용 표시가 있으면 거절.
"""
import argparse
import json
import re
import shutil
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATASET_SLUG = "jj-lora-data"
KERNEL_SLUG = "jj-lora-train"
IMG = {".png", ".jpg", ".jpeg", ".webp"}
BANNED = re.compile(r"(수집|참고|연구|레퍼런스|reference|research|scrap|crawl|ref_)", re.I)
TEST_PROMPTS = ["{t}, retro 1990s anime, cel shading, a red cup, simple background"]


def check_zip(z: Path):
    n_img = 0
    with zipfile.ZipFile(z) as zf:
        for m in zf.namelist():
            m = m.replace("\\", "/")          # 윈도 압축의 뒤빗금 경로
            if m.endswith("/"):
                continue
            parts = Path(m).parts
            if m.startswith("/") or ".." in parts:
                raise SystemExit(f"압축 안 경로가 이상함: {m}")
            if BANNED.search(m):
                raise SystemExit(f"수집·참고·연구 자료로 보이는 이름은 올리지 않음: {m}")
            if len(parts) != 2 or not re.fullmatch(r"\d+_[A-Za-z0-9_]+", parts[0]):
                raise SystemExit(f"「숫자_영문이름/파일」 구조가 아님: {m}")
            ext = Path(m).suffix.lower()
            if ext in IMG:
                n_img += 1
            elif ext != ".txt":
                raise SystemExit(f"그림·설명 글 말고 다른 파일: {m}")
    if n_img < 5:
        raise SystemExit(f"그림이 너무 적음: {n_img}장")
    return n_img


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--user", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--bundle", required=True, choices=["props", "bg", "test"])
    ap.add_argument("--steps", type=int, default=1200)
    ap.add_argument("--deadline", type=int, default=14400)
    ap.add_argument("--data-zip", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{2,38}", a.user):
        raise SystemExit("캐글 사용자 이름 형식이 이상함")

    n = check_zip(Path(a.data_zip))
    out = Path(a.out)
    shutil.rmtree(out, ignore_errors=True)
    ds, kn = out / "dataset", out / "kernel"
    ds.mkdir(parents=True)
    kn.mkdir(parents=True)

    cfg = {"target_steps": a.steps}
    if a.bundle == "test":      # 연결 시험: 20걸음, 시험 그림 1쌍만, 짧게
        cfg.update({"target_steps": a.steps, "sample_steps": 12, "sample_prompts": TEST_PROMPTS})
    run = {"name": a.name, "bundle": a.bundle, "images": n, "cfg": cfg}
    (ds / "run.json").write_text(json.dumps(run, ensure_ascii=False, indent=2), encoding="utf-8")
    shutil.copy2(HERE.parent / "lora_cloud_core.py", ds / "lora_cloud_core.py")
    shutil.copy2(a.data_zip, ds / "data.zip")
    (ds / "dataset-metadata.json").write_text(json.dumps({
        "title": DATASET_SLUG, "id": f"{a.user}/{DATASET_SLUG}",
        "licenses": [{"name": "other"}   # 2026-11-30: "copyright-authors" 는 캐글이 「Please select a valid license」로 거절 — 비공개 자체 자료는 other]}, indent=2), encoding="utf-8")

    src = (HERE / "kernel_main.py").read_text(encoding="utf-8")
    assert src.count('"__RUN_NAME__"') == 1 and src.count("DEADLINE_SEC = 14400") == 1
    src = src.replace('"__RUN_NAME__"', json.dumps(a.name)).replace(
        "DEADLINE_SEC = 14400", f"DEADLINE_SEC = {int(a.deadline)}")
    (kn / "kernel_main.py").write_text(src, encoding="utf-8")
    (kn / "kernel-metadata.json").write_text(json.dumps({
        "id": f"{a.user}/{KERNEL_SLUG}", "title": KERNEL_SLUG, "code_file": "kernel_main.py",
        "language": "python", "kernel_type": "script",
        "is_private": True, "enable_gpu": True, "enable_tpu": False, "enable_internet": True,
        "machine_shape": "NvidiaTeslaT4",
        "dataset_sources": [f"{a.user}/{DATASET_SLUG}"],
        "competition_sources": [], "kernel_sources": [], "model_sources": []}, indent=2), encoding="utf-8")
    print(f"준비됨: 그림 {n}장 · 데이터셋 {a.user}/{DATASET_SLUG} · 커널 {a.user}/{KERNEL_SLUG}")


if __name__ == "__main__":
    main()
