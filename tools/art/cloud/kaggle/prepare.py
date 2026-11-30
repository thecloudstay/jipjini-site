# -*- coding: utf-8 -*-
"""
캐글에 올릴 두 폴더를 만든다(깃허브 자동 작업 lora-kaggle.yml 이 부름).

  python3 -I prepare.py --user <캐글 사용자이름> --name <실행이름> --bundle props+bg+chars+illust
                        [--steps 0(묶음별 기본)] [--per-gpu 1|2] --deadline 14400 --data-dir <폴더> --out <폴더>
    <data-dir>/<묶음>.zip 을 묶음마다 하나씩 둔다(연결 시험 test 는 make_test_data.py 가 만든 test.zip 을 같이 씀).
    같은 묶음을 두 번 적으면(test+test) 둘째부터 test_2, test_3 … 으로 따로 돈다(동시 실행 실측용).
    옛 형식 --data-zip <자료.zip> 도 받음(묶음 하나).

  <폴더>/dataset/  dataset-metadata.json · run.json(설정) · lora_cloud_core.py · data_<묶음>.zip  → 비공개 데이터셋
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
STYLE = "retro 1990s anime, cel shading, pastel colors"

# 묶음별 부름말·기본 걸음·시험 그림(같은 씨앗으로 부름말 있음/없음 한 쌍씩). 작가·작품 이름은 넣지 않는다.
# 인물 묶음(chars): 공통 그림체 부름말 jjchar + 인물별 부름말(설명 글에 이미 들어 있음: saechar·rangchar·milchar·siljangchar·codichar).
BUNDLES = {
    "props": {"trigger": "jjprop", "steps": 1600, "prompts": [
        "{t}, " + STYLE + ", a small red rice cooker on a kitchen table, simple background",
        "{t}, " + STYLE + ", a fluffy white puppy sitting, simple background",
        "{t}, " + STYLE + ", a bankbook and a ballpoint pen on a desk, simple background"]},
    "bg": {"trigger": "jjbg", "steps": 1400, "prompts": [
        "{t}, " + STYLE + ", small apartment living room, sofa, window light, no humans, scenery",
        "{t}, " + STYLE + ", quiet residential street, small shops, afternoon, no humans, scenery",
        "{t}, " + STYLE + ", old kitchen with tiled wall, evening light, no humans, scenery"]},
    "chars": {"trigger": "jjchar", "steps": 2000, "prompts": [
        "{t}, saechar, 1girl, full body, standing, smile, " + STYLE + ", simple background",
        "{t}, rangchar, 1boy, round eyeglasses, full body, waving, " + STYLE + ", simple background",
        "{t}, milchar, 1woman, mature female, full body, sitting on chair, " + STYLE + ", simple background",
        "{t}, siljangchar, 1man, upper body, holding clipboard, " + STYLE + ", simple background",
        "{t}, codichar, 1girl, upper body, pointing, " + STYLE + ", simple background"]},
    "illust": {"trigger": "jjchibi", "steps": 1400, "prompts": [
        "{t}, chibi, 1girl, holding paint roller, " + STYLE + ", simple background",
        "{t}, chibi, 1boy, round eyeglasses, carrying box, " + STYLE + ", simple background",
        "{t}, decorative frame, leaves and small flowers, " + STYLE + ", white background"]},
    "test": {"trigger": "jjprop", "steps": 20, "prompts": TEST_PROMPTS},
}
MAX_BUNDLES = 4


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


def parse_bundles(text):
    """「props+bg+chars+illust」 → [(이름, 종류)]. 같은 종류가 또 나오면 이름에 _2, _3."""
    kinds = [b.strip() for b in re.split(r"[+,\s]+", text or "") if b.strip()]
    if not kinds:
        raise SystemExit("묶음이 비었음")
    if len(kinds) > MAX_BUNDLES:
        raise SystemExit(f"묶음은 한 번에 {MAX_BUNDLES}개까지: {text}")
    bad = [k for k in kinds if k not in BUNDLES]
    if bad:
        raise SystemExit(f"모르는 묶음: {bad} (props·bg·chars·illust·test)")
    if "test" in kinds and len(set(kinds)) > 1:
        raise SystemExit("연결 시험(test)은 다른 묶음과 섞지 않음")
    seen, out = {}, []
    for k in kinds:
        seen[k] = seen.get(k, 0) + 1
        out.append((k if seen[k] == 1 else f"{k}_{seen[k]}", k))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--user", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--bundle", required=True, help="props+bg+chars+illust 처럼 +로 묶음 여러 개(최대 4)")
    ap.add_argument("--steps", type=int, default=0, help="0 이면 묶음별 기본 걸음")
    ap.add_argument("--per-gpu", type=int, default=1, choices=[1, 2])
    ap.add_argument("--deadline", type=int, default=14400)
    ap.add_argument("--data-dir", help="<묶음>.zip 들이 있는 폴더")
    ap.add_argument("--data-zip", help="옛 형식: 묶음 하나의 자료")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{2,38}", a.user):
        raise SystemExit("캐글 사용자 이름 형식이 이상함")
    plan = parse_bundles(a.bundle)
    if a.data_zip and len(plan) == 1:
        zips = {plan[0][1]: Path(a.data_zip)}
    elif a.data_dir:
        zips = {k: Path(a.data_dir) / f"{k}.zip" for _, k in plan}
    else:
        raise SystemExit("--data-dir 또는 --data-zip 필요")
    counts = {}
    for k, z in zips.items():
        if not z.is_file():
            raise SystemExit(f"자료 없음: {z}")
        counts[k] = check_zip(z)

    out = Path(a.out)
    shutil.rmtree(out, ignore_errors=True)
    ds, kn = out / "dataset", out / "kernel"
    ds.mkdir(parents=True)
    kn.mkdir(parents=True)

    specs = []
    for key, kind in plan:
        b = BUNDLES[kind]
        cfg = {"trigger": b["trigger"], "sample_prompts": b["prompts"],
               "target_steps": 20 if kind == "test" else (a.steps or b["steps"])}
        if kind == "test":      # 연결 시험: 20걸음, 시험 그림 1쌍만, 짧게(해상도·한 번 장수는 본 학습과 같게 → 메모리 실측이 본 학습과 같음)
            cfg["sample_steps"] = 12
        specs.append({"key": key, "kind": kind, "zip": f"data_{kind}.zip", "images": counts[kind], "cfg": cfg})
    run = {"name": a.name, "bundle": a.bundle, "per_gpu": a.per_gpu, "test": plan[0][1] == "test",
           "images": sum(counts[k] for _, k in plan), "bundles": specs}
    (ds / "run.json").write_text(json.dumps(run, ensure_ascii=False, indent=2), encoding="utf-8")
    shutil.copy2(HERE.parent / "lora_cloud_core.py", ds / "lora_cloud_core.py")
    for k, z in zips.items():
        shutil.copy2(z, ds / f"data_{k}.zip")
    (ds / "dataset-metadata.json").write_text(json.dumps({
        "title": DATASET_SLUG, "id": f"{a.user}/{DATASET_SLUG}",
        "licenses": [{"name": "other"}]}, indent=2), encoding="utf-8")   # 2026-11-30: "copyright-authors" 는 캐글이 「Please select a valid license」로 거절 — 비공개 자체 자료는 other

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
    n = run["images"]
    print(f"묶음 {len(specs)}개({', '.join(s['key'] for s in specs)}) · 카드당 {a.per_gpu}개")
    print(f"준비됨: 그림 {n}장 · 데이터셋 {a.user}/{DATASET_SLUG} · 커널 {a.user}/{KERNEL_SLUG}")


if __name__ == "__main__":
    main()
