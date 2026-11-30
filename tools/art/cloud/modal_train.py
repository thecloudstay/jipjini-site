# -*- coding: utf-8 -*-
"""
모달(Modal) 로라 학습 — 깃허브 자동 작업(lora-modal.yml)이 부른다. 무료 30달러 안에서만.

  modal run tools/art/cloud/modal_train.py --data-dir <자료> --name <이름> [--steps 1200] [--test]

고정(비용 안전장치):
  카드 L4 한 장 · 처리기 4코어 · 메모리 32GiB · 동시 실행 1개 · 한 번 최대 3시간(시험은 20분)에서 강제 종료.
  요금 셈과 「시작해도 되나」 판정은 budget.py 가 이 파일의 앞뒤에서 한다.
결과: ./out/<이름>/ 에 학습 파일(중간 판 포함)·시험 그림·설정·걸린 분.
"""
from pathlib import Path

import modal

HERE = Path(__file__).resolve().parent
SD_COMMIT = "88ff6b5391e89822d0463df8769591273d0d28b1"
GPU, CPU, MEM_MB = "L4", 4.0, 32768          # budget.py 의 요금 셈과 같아야 함
MAX_SEC, TEST_SEC = 3 * 3600, 20 * 60

image = (
    modal.Image.debian_slim(python_version="3.11")
    .apt_install("git", "libgl1", "libglib2.0-0")
    .pip_install("torch==2.8.0", "torchvision==0.23.0",
                 extra_index_url="https://download.pytorch.org/whl/cu128")
    .run_commands(
        "git clone -q https://github.com/kohya-ss/sd-scripts /opt/sd-scripts",
        f"cd /opt/sd-scripts && git checkout -q {SD_COMMIT} && pip install -q -r requirements.txt",
    )
    .add_local_file(HERE / "lora_cloud_core.py", "/root/lora_cloud_core.py")
)

app = modal.App("jj-lora", image=image)
vol = modal.Volume.from_name("jj-lora", create_if_missing=True)   # 바탕 모델 보관·자료·결과(비공개)


@app.function(gpu=GPU, cpu=CPU, memory=MEM_MB, timeout=MAX_SEC, max_containers=1,
              volumes={"/vol": vol})
def train(cfg: dict) -> str:
    import shutil
    import lora_cloud_core as core

    vol.reload()
    name = cfg["name"]
    out = core.run(cfg, data_dir=f"/vol/data/{name}", work_dir="/tmp/work",
                   base_dir="/vol/base", sd_dir="/opt/sd-scripts")
    dest = Path(f"/vol/out/{name}")
    shutil.rmtree(dest, ignore_errors=True)
    dest.mkdir(parents=True)
    for f in out.rglob("*"):
        if f.is_file() and f.suffix in {".safetensors", ".png", ".json", ".txt"}:
            shutil.copy2(f, dest / f.name)
    vol.commit()
    return str(dest)


def _upload(local: Path, name: str):
    with vol.batch_upload(force=True) as b:
        b.put_directory(str(local), f"/data/{name}")


def _download(name: str, dest: Path):
    dest.mkdir(parents=True, exist_ok=True)
    for e in vol.listdir(f"/out/{name}"):
        with open(dest / Path(e.path).name, "wb") as fh:
            for chunk in vol.read_file(e.path):
                fh.write(chunk)
    print("받음:", sorted(p.name for p in dest.iterdir()))


@app.local_entrypoint()
def main(data_dir: str, name: str, steps: int = 1200, test: bool = False):
    _upload(Path(data_dir), name)
    cfg = {"name": name, "target_steps": steps}
    fn = train
    if test:   # 연결 시험: 20걸음, 짧은 강제 종료, 시험 그림은 1쌍만
        cfg.update({"target_steps": steps, "sample_steps": 12,
                    "sample_prompts": ["{t}, retro 1990s anime, cel shading, a red cup, simple background"]})
        fn = train.with_options(timeout=TEST_SEC)
    print("완료:", fn.remote(cfg))
    _download(name, Path("out") / name)
