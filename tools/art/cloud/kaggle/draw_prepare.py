# -*- coding: utf-8 -*-
r"""캐글 그림 일꾼 — 준비 대본(대표 컴퓨터 쪽 묶기·풀기, 깃허브 자동 작업 쪽 캐글 폴더 만들기).

  ① 올릴목록  (대표 컴퓨터, 가장 먼저 한 번)
     python draw_prepare.py 올릴목록 --art D:\art_train --comfy C:\comfy\ComfyUI_windows_portable\ComfyUI --code D:\croll\코드 --out <폴더> [--지문]
     → <폴더>\올릴파일목록.json · .txt : 그리는 데 쓰는 모델·학습 파일 하나하나의 「대표 컴퓨터 경로 · 크기 · 받는 곳(공개 주소 / 올려야 함) · 허가」
       <폴더>\lora.zip : 대표 컴퓨터에만 있는 우리 학습 파일(.safetensors)과 지문.json(파일별 sha256) → 초안 릴리스 draw-lora → 캐글 비공개 데이터셋 jj-draw-lora
       --지문 : 바탕 모델·조건 모델도 sha256 을 재 둠(캐글이 공개 저장소에서 받은 것이 대표 컴퓨터 것과 같은 파일인지 커널이 대조)
  ② 묶기      (대표 컴퓨터, 회차마다)
     python draw_prepare.py 묶기 --회차 <이름> --art D:\art_train --code D:\croll\코드 --out <압축.zip> [--단계 완성] [--ids <id목록.txt>] [--다시]
     → 작업.json(주문·규격서·채택 판·그림 프로그램 판) + art\<조건 그림·입체 파일·설정표·인물 설정> 를 한 압축으로.
       이미 그린 장(D:\art_train\결과\<회차>\<단계>\<id>.png)은 빼므로, 다시 묶으면 못 그린 장만 이어 그림.
  ③ 캐글      (깃허브 자동 작업 draw-kaggle.yml)
     python3 -I draw_prepare.py 캐글 --user <캐글 사용자> --name <실행이름> --zip <묶음.zip> --out <폴더> --deadline <초> [--학습파일 그대로|우리것끔|모두끔] [--lora-dataset <슬러그>]
     → <폴더>/dataset (run.json · bundle.zip · 그리기 코드) · <폴더>/kernel (draw_main.py · kernel-metadata.json)
  ④ 학습파일  (깃허브 자동 작업, 우리 학습 파일 올릴 때만)  python3 -I draw_prepare.py 학습파일 --user <캐글 사용자> --zip lora.zip --out <폴더>
  ⑤ 풀기      (대표 컴퓨터)  python draw_prepare.py 풀기 --zip result.zip --요약 결과.json --art D:\art_train
     → D:\art_train\결과\<회차>\<단계>\ (art_jobs·painter 와 같은 결과 자리. 이미 있는 그림은 덮지 않고 결과\<회차>\캐글_겹침\ 으로)
  ⑥ 가짜      (점검용)  python3 draw_prepare.py 가짜 --out <폴더>  → 가짜 ART 폴더와 주문(작은 배경판 2장)

문지기(우리가 만든 것만 올림): 경로·이름에 수집·참고·연구 표시가 있는 파일은 싣지 않고 그 주문은 「집」으로 돌림.
연구용 학습 파일(연구:)·3D 인형(인형) 주문도 캐글로 보내지 않음. 압축 안 파일 종류는 그림·json·md·txt 만.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import time
import zipfile
from pathlib import Path, PurePosixPath, PureWindowsPath

HERE = Path(__file__).resolve().parent
ART_CODE = HERE.parent.parent                     # tools/art
DATA_SLUG = "jj-draw-data"
KERNEL_SLUG = "jj-draw"
LORA_SLUG = "jj-draw-lora"
BANNED = re.compile(r"(수집|참고|연구|레퍼런스|reference|research|scrap|crawl|ref_)", re.I)
FILE_EXT = (".png", ".jpg", ".jpeg", ".webp", ".json", ".md", ".txt")
ZIP_EXT = set(FILE_EXT)
# 캐글 데이터셋에 함께 싣는 그리기 코드(대표 컴퓨터와 같은 작업도를 만들기 위해 painter 를 그대로 씀)
CODE_FILES = ("painter.py", "comfy.py", "bg_orders.py", "mocap45.py", "pose45.py", "qwen_edit.py", "jj_ref_node.py")
# 허가대장 13·14번 「확인 필요」 — 써도 되지만 결과에 표시(시험 결과로만)
CHECK_LIC = {"open_cel_shaded.safetensors": "공개:셀채색(허가대장 13 확인 필요)",
             "open_90s_retro.safetensors": "공개:90년대레트로(허가대장 14 확인 필요)"}
MAX_ZIP = 1900 * 2**20                            # 릴리스 자산 한도(2GB) 아래


# ───────────────────────── 공통 ─────────────────────────
def jload(p, d=None):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8-sig"))
    except Exception:
        return d


def sha256(p, chunk=8 << 20):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def safetensors_ok(p):
    """학습 파일 머리(8바이트 길이 + '{')만 확인."""
    try:
        with open(p, "rb") as f:
            n = int.from_bytes(f.read(8), "little")
            return 0 < n < 100_000_000 and f.read(1) == b"{"
    except Exception:
        return False


def import_code(code_dir):
    """painter·comfy·bg_orders 를 불러온다(대표 컴퓨터 코드 폴더 → 없으면 저장소 tools/art)."""
    for d in (code_dir, str(ART_CODE)):
        if d and Path(d, "painter.py").exists():
            if d not in sys.path:
                sys.path.insert(0, d)
            break
    import comfy  # noqa
    import painter  # noqa
    try:
        import bg_orders  # noqa
    except Exception:
        bg_orders = None
    return comfy, painter, bg_orders


# ───────────────────────── ① 올릴목록 ─────────────────────────
PUBLIC_MODELS = [   # (종류, 그림 프로그램 안 경로, 공개 주소, 허가) — comfy.py·art_setup.py 상수와 같은 이름
    ("바탕 모델", "checkpoints/{CKPT}", "https://huggingface.co/cagliostrolab/animagine-xl-4.0/resolve/main/animagine-xl-4.0.safetensors",
     "CreativeML Open RAIL++-M(상업 가능, 허가대장 1)"),
    ("깊이·윤곽·자세 제어(유니온 프로맥스)", "controlnet/{UNION}",
     "https://huggingface.co/xinsir/controlnet-union-sdxl-1.0/resolve/main/diffusion_pytorch_model_promax.safetensors", "아파치 2.0(허가대장 2)"),
    ("참고 어댑터 그림 인코더(인물 주문만)", "clip_vision/CLIP-ViT-H-14-laion2B-s32B-b79K.safetensors",
     "https://huggingface.co/h94/IP-Adapter/resolve/main/models/image_encoder/model.safetensors", "아파치 2.0(허가대장 3)"),
    ("참고 어댑터 전신(인물 주문만)", "ipadapter/ip-adapter-plus_sdxl_vit-h.safetensors",
     "https://huggingface.co/h94/IP-Adapter/resolve/main/sdxl_models/ip-adapter-plus_sdxl_vit-h.safetensors", "아파치 2.0(허가대장 3)"),
    ("참고 어댑터 얼굴(인물 주문만)", "ipadapter/ip-adapter-plus-face_sdxl_vit-h.safetensors",
     "https://huggingface.co/h94/IP-Adapter/resolve/main/sdxl_models/ip-adapter-plus-face_sdxl_vit-h.safetensors", "아파치 2.0(허가대장 3)"),
    ("얼굴 찾기(인물 주문 얼굴 고침)", "ultralytics/bbox/face_yolov8m.pt",
     "https://huggingface.co/Bingsu/adetailer/resolve/main/face_yolov8m.pt", "아파치 2.0(허가대장 4)"),
]


def cmd_list(a):
    comfy, painter, _ = import_code(a.code)
    cui = Path(a.comfy or comfy.COMFY)
    M = cui / "models"
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rows, own = [], []

    def size(p):
        return p.stat().st_size if p.exists() else None

    for kind, rel, url, lic in PUBLIC_MODELS:
        p = M / rel.format(CKPT=comfy.CKPT, UNION=comfy.UNION)
        r = {"종류": kind, "대표컴퓨터경로": str(p), "있음": p.exists(), "크기MB": round(size(p) / 2**20) if p.exists() else None,
             "받는곳": "공개 주소(커널이 직접 받음)", "주소": url, "허가": lic, "캐글이름": p.name}
        if a.지문 and p.exists() and p.suffix == ".safetensors":
            r["sha256"] = sha256(p)
        rows.append(r)
    open_files = {}
    for key, (url, fn, trig, lic, w) in painter.OPEN.items():
        open_files[fn] = key
        p = M / "loras" / fn
        rows.append({"종류": f"공개 학습 파일 「{key}」", "대표컴퓨터경로": str(p), "있음": p.exists(),
                     "크기MB": round(size(p) / 2**20, 1) if p.exists() else None, "받는곳": "공개 주소(커널이 직접 받음)",
                     "주소": url, "허가": lic + (" — " + CHECK_LIC[fn] if fn in CHECK_LIC else ""), "캐글이름": fn})
    # 우리 학습 파일: 그림 프로그램 loras 폴더 맨 위 + D:\art_train\학습 아래(채택 판·소품 판 등) — 공개 판·연구용은 뺌
    cands = {}
    for d in (M / "loras", Path(a.art) / "학습"):
        if d.exists():
            for p in (d.glob("*.safetensors") if d.name == "loras" else d.rglob("*.safetensors")):
                if p.name in open_files or "연구" in str(p):
                    continue
                cands.setdefault(p.name, p)
    chosen = (Path(a.art) / "학습" / "채택.txt")
    adopted = chosen.read_text(encoding="utf-8").strip() if chosen.exists() else ""
    for name, p in sorted(cands.items()):
        bad = BANNED.search(name) or not safetensors_ok(p)
        r = {"종류": "우리 학습 파일" + (" (채택 판)" if adopted and Path(PureWindowsPath(adopted)).name == name else ""),
             "대표컴퓨터경로": str(p), "있음": True, "크기MB": round(p.stat().st_size / 2**20, 1),
             "받는곳": "못 올림(이름 문지기·파일 형식)" if bad else "올려야 함 → 캐글 비공개 데이터셋 " + LORA_SLUG,
             "허가": "우리가 만든 학습 파일", "캐글이름": name}
        rows.append(r)
        if not bad:
            own.append(p)
    rows.append({"종류": "애니 얼굴 찾기(얼굴 크기 재기)", "대표컴퓨터경로": str(Path(a.art) / "학습" / "lbpcascade_animeface.xml"),
                 "받는곳": "공개 주소(커널이 직접 받음)", "주소": "https://raw.githubusercontent.com/nagadomi/lbpcascade_animeface/master/lbpcascade_animeface.xml",
                 "허가": "확인 못 함(허가대장 10, 그림에 들어가지 않음)"})
    fp = {"만든때": time.strftime("%Y-%m-%d %H:%M"), "채택": adopted,
          "공개": {r["캐글이름"]: r["sha256"] for r in rows if r.get("sha256")}, "우리": {}}
    total = 0
    if own:
        z = out / "lora.zip"
        with zipfile.ZipFile(z, "w", zipfile.ZIP_STORED) as zf:
            for p in own:
                fp["우리"][p.name] = sha256(p)
                zf.write(p, p.name)
                total += p.stat().st_size
            zf.writestr("지문.json", json.dumps(fp, ensure_ascii=False, indent=1))
        if z.stat().st_size > MAX_ZIP:
            print(f"주의: lora.zip {z.stat().st_size / 2**30:.2f}GB — 릴리스 자산 한도(2GB) 넘음. 채택 판·쓰는 판만 남기고 다시")
    (out / "지문.json").write_text(json.dumps(fp, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "올릴파일목록.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    lines = [f"{r['종류']}\t{r.get('크기MB')}MB\t{r['받는곳']}\t{r.get('허가', '')}\t{r['대표컴퓨터경로']}" for r in rows]
    (out / "올릴파일목록.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    miss = [r["종류"] for r in rows if r.get("있음") is False and "공개 학습" not in r["종류"]]
    print(f"목록 {len(rows)}줄 · 올릴 우리 학습 파일 {len(own)}개 {total / 2**20:.0f}MB · 대표 컴퓨터에 없는 모델 {miss or '없음'}")
    return 0


# ───────────────────────── ② 묶기 ─────────────────────────
WIN_ART = re.compile(r"^[A-Za-z]:[\\/]+art_train[\\/]+", re.I)


class Packer:
    def __init__(self, art, place_md=None):
        self.art = Path(art)
        self.files = {}          # 압축 안 상대 경로 → 실제 파일
        self.place_md = place_md or {}
        self.reject = []

    def rel_of(self, s):
        """주문 안 경로 → (ART 기준 상대 경로, 실제 파일) 또는 (None, None)."""
        s = str(s).strip()
        if not s.lower().endswith(FILE_EXT):
            return None, None
        if WIN_ART.match(s):
            rel = WIN_ART.sub("", s)
        elif re.match(r"^[A-Za-z]:[\\/]", s) or s.startswith("/"):
            real = Path(s)
            if not real.exists():
                return None, None
            return "외부/" + real.name, real
        else:
            rel = s
        rel = rel.replace("\\", "/").lstrip("/")
        if ".." in PurePosixPath(rel).parts:
            return None, None
        real = self.art.joinpath(*PurePosixPath(rel).parts)
        return (rel, real) if real.exists() else (None, None)

    def add(self, rel, real):
        if BANNED.search(rel):
            raise ValueError(f"수집·참고·연구 표시 이름: {rel}")
        self.files[rel] = real

    def walk(self, v, key=""):
        """주문 값 안의 파일 경로를 모두 찾아 싣고 상대 경로로 바꾼 값을 돌려준다. 학습 파일(.safetensors)은 이름만 남김."""
        if isinstance(v, dict):
            return {k: self.walk(x, k) for k, x in v.items()}
        if isinstance(v, list):
            return [self.walk(x, key) for x in v]
        if isinstance(v, str):
            if v.lower().endswith(".safetensors"):
                return PureWindowsPath(v).name if ("\\" in v or ":" in v) else Path(v).name
            rel, real = self.rel_of(v)
            if rel:
                self.add(rel, real)
                for suf_from, sufs in (("_배경깊이.png", ("_배경카메라.json", "_바닥마스크.png", "_벽바닥경계.png")),):
                    if rel.endswith(suf_from):
                        for s2 in sufs:
                            r2 = rel[: -len(suf_from)] + s2
                            p2 = self.art.joinpath(*PurePosixPath(r2).parts)
                            if p2.exists():
                                self.add(r2, p2)
                if key == "자세" and rel.endswith(".png"):
                    r2 = rel[:-4] + "_깊이.png"
                    p2 = self.art.joinpath(*PurePosixPath(r2).parts)
                    if p2.exists():
                        self.add(r2, p2)
                return rel
        return v

    def person(self, pid):
        base = self.art / "규격서" / "인물"
        for suf in (".json", "_기준.png", "_색견본.png"):
            p = base / (pid + suf)
            if p.exists():
                self.add(f"규격서/인물/{pid}{suf}", p)
        pj = jload(base / (pid + ".json"), {}) or {}
        self.walk(pj)          # 인물 설정 안 참고 그림 경로

    def poses(self):
        d = self.art / "자세"
        if d.exists():
            for p in d.glob("*_45*.png"):
                self.add("자세/" + p.name, p)

    def place(self, o):
        pl = o.get("장소") or (o.get("id", "").split("-")[2] if o.get("id", "").count("-") >= 3 else None)
        nm = self.place_md.get(pl, pl)
        if not nm:
            return
        for sub in ("배경", "규격서/배경"):
            p = self.art.joinpath(*sub.split("/"), nm + ".md")
            if p.exists():
                self.add(f"{sub}/{nm}.md", p)
                return


def home_only(o):
    """캐글로 보내지 않는 주문의 까닭(없으면 None)."""
    s = json.dumps(o, ensure_ascii=False)
    if o.get("인형"):
        return "3D 인형 주문(동작 기록·블렌더 필요)"
    if "연구:" in s or o.get("연구자료"):
        return "연구용 자료"
    if str(o.get("어디서", "")).strip() == "집":
        return "주문서 「어디서」=집"
    return None


def comfy_version():
    try:
        import urllib.request
        with urllib.request.urlopen("http://127.0.0.1:8188/system_stats", timeout=3) as r:
            return (json.loads(r.read()).get("system") or {}).get("comfyui_version")
    except Exception:
        return None


def cmd_pack(a):
    _, painter, bg = import_code(a.code)
    art = Path(a.art)
    src = Path(a.주문) if a.주문 else art / "주문" / (a.회차 + ".json")
    raw = jload(src)
    if raw is None:
        raise SystemExit(f"주문 파일을 읽지 못함: {src}")
    pk = Packer(art, getattr(bg, "PLACE_MD", {}) if bg else {})
    ids = set(Path(a.ids).read_text(encoding="utf-8").split()) if a.ids else None
    R = jload(art / "규격서" / "지시어.json", {}) or {}
    pk.add("규격서/지시어.json", art / "규격서" / "지시어.json") if (art / "규격서" / "지시어.json").exists() else None
    adopted = ""
    if (art / "학습" / "채택.txt").exists():
        adopted = (art / "학습" / "채택.txt").read_text(encoding="utf-8").strip()
    job = {"회차": a.회차, "단계": a.단계, "만든때": time.strftime("%Y-%m-%d %H:%M"), "comfy판": comfy_version(),
           "채택": PureWindowsPath(adopted).name if adopted else "", "집으로": [], "우리학습파일": []}
    own = set()

    def note_lora(v):
        for it in (v if isinstance(v, list) else [v]):
            n = it if isinstance(it, str) else (it[0] if it else "")
            if n and not str(n).startswith(("공개:", "연구:")):
                own.add(PureWindowsPath(str(n)).name)

    if isinstance(raw, dict) and raw.get("그림") and raw.get("세기") is not None and not raw.get("주문"):
        # 덧칠 주문(qwen_edit.main_retouch 형식): {"그림": [입력 그림], "세기": [...], ...}
        o = dict(raw)
        try:
            o2 = pk.walk(o)
        except ValueError as e:
            raise SystemExit(f"덧칠 주문 거절: {e}")
        got = [g for g in o2["그림"] if g in pk.files]          # 실린 입력만(못 찾은 경로는 그대로 남아 있음)
        if len(got) < len(o2["그림"]):
            print(f"입력 그림 없음 {len(o2['그림']) - len(got)}장 — 빼고 묶음")
        o2["그림"] = got
        done_dir = art / "결과" / (a.회차 + "_평가용") / a.단계
        if not a.다시:
            def left(g):
                b = Path(g).stem
                return any(not (done_dir / f"{b}_세기{int(round(float(s) * 100)):02d}.png").exists() for s in o2["세기"])
            o2["그림"] = [g for g in o2["그림"] if left(g)]
        if "학습파일" in o2:
            note_lora(o2["학습파일"])
        elif job["채택"]:
            own.add(job["채택"])
        job.update({"종류": "덧칠", "덧칠": o2, "결과자리": f"결과/{a.회차}_평가용/{a.단계}",
                    "장수": len(o2["그림"]) * len(o2["세기"])})
    else:
        orders = raw.get("주문", []) if isinstance(raw, dict) else raw
        done_dir = art / "결과" / a.회차 / a.단계
        keep = []
        for o in orders:
            oid = o.get("id")
            if not oid or (ids is not None and oid not in ids):
                continue
            if not a.다시 and (done_dir / f"{oid}.png").exists():
                continue
            why = home_only(o)
            if why:
                job["집으로"].append({"id": oid, "까닭": why})
                continue
            snap = dict(pk.files)
            try:
                o2 = pk.walk(o)
                for pid in o.get("인물") or []:
                    pk.person(pid)
                if o.get("인물"):
                    pk.poses()
                pk.place(o)
            except ValueError as e:
                pk.files = snap
                job["집으로"].append({"id": oid, "까닭": str(e)})
                continue
            v = o.get("학습파일")
            if v is None:
                v = R.get("기본학습파일_인물" if o.get("인물") else "기본학습파일_사물") or None
                if v is None and job["채택"]:
                    own.add(job["채택"])
            if v:
                note_lora(v)
            keep.append(o2)
        job.update({"종류": "그리기", "주문": keep, "결과자리": f"결과/{a.회차}/{a.단계}", "장수": len(keep)})
    job["우리학습파일"] = sorted(own)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("작업.json", json.dumps(job, ensure_ascii=False, indent=1))
        for rel, real in sorted(pk.files.items()):
            zf.write(real, "art/" + rel)
    mb = out.stat().st_size / 2**20
    print(f"묶음 {out.name}: {job['종류']} {job['장수']}장 · 파일 {len(pk.files)}개 {mb:.1f}MB · 집으로 {len(job['집으로'])}건"
          f" · 우리 학습 파일 {job['우리학습파일'] or '없음'} · 그림 프로그램 판 {job['comfy판'] or '모름(꺼져 있음)'}")
    for h in job["집으로"]:
        print(f"  집으로: {h['id']} — {h['까닭']}")
    if out.stat().st_size > MAX_ZIP:
        raise SystemExit("묶음이 2GB 를 넘음 — 회차를 나눌 것")
    return 0 if job["장수"] else 3          # 3: 그릴 장 없음(올리지 않음)


# ───────────────────────── ③ 캐글 ─────────────────────────
def check_bundle(z):
    """묶음 압축 문지기. 작업.json 을 돌려줌."""
    with zipfile.ZipFile(z) as zf:
        names = zf.namelist()
        if "작업.json" not in names:
            raise SystemExit("작업.json 없음")
        total = 0
        for info in zf.infolist():
            m = info.filename.replace("\\", "/")
            if m.endswith("/"):
                continue
            pp = PurePosixPath(m)
            if pp.is_absolute() or ".." in pp.parts:
                raise SystemExit(f"압축 안 경로가 이상함: {m}")
            if m != "작업.json" and pp.parts[0] != "art":
                raise SystemExit(f"art/ 밖 파일: {m}")
            if BANNED.search(m):
                raise SystemExit(f"수집·참고·연구 자료로 보이는 이름은 올리지 않음: {m}")
            if pp.suffix.lower() not in ZIP_EXT:
                raise SystemExit(f"그림·json·md·txt 말고 다른 파일: {m}")
            total += info.file_size
        if total > 4 * 2**30:
            raise SystemExit("풀면 4GB 넘음")
        job = json.loads(zf.read("작업.json").decode("utf-8"))
    s = json.dumps(job, ensure_ascii=False)
    if "연구:" in s or '"인형"' in s:
        raise SystemExit("연구용 자료·3D 인형 주문은 캐글로 보내지 않음")
    if job.get("종류") not in ("그리기", "덧칠"):
        raise SystemExit("작업 종류 오류")
    if not job.get("장수"):
        raise SystemExit("그릴 장이 없음(이미 다 그렸거나 모두 집으로 돌림)")
    return job


def cmd_kaggle(a):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{2,38}", a.user):
        raise SystemExit("캐글 사용자 이름 형식이 이상함")
    if not re.fullmatch(r"jjdraw_[A-Za-z0-9_-]{1,60}", a.name):
        raise SystemExit("실행 이름 형식 오류(jjdraw_…)")
    job = check_bundle(a.zip)
    out = Path(a.out)
    shutil.rmtree(out, ignore_errors=True)
    ds, kn = out / "dataset", out / "kernel"
    ds.mkdir(parents=True)
    kn.mkdir(parents=True)
    run = {"name": a.name, "회차": job["회차"], "단계": job["단계"], "종류": job["종류"], "장수": job["장수"],
           "학습파일모드": a.학습파일, "lora_dataset": a.lora_dataset or ""}
    (ds / "run.json").write_text(json.dumps(run, ensure_ascii=False, indent=2), encoding="utf-8")
    shutil.copy2(a.zip, ds / "bundle.zip")
    for f in CODE_FILES:
        shutil.copy2(ART_CODE / f, ds / f)
    (ds / "dataset-metadata.json").write_text(json.dumps({
        "title": DATA_SLUG, "id": f"{a.user}/{DATA_SLUG}", "licenses": [{"name": "other"}]}, indent=2), encoding="utf-8")
    src = (HERE / "draw_main.py").read_text(encoding="utf-8")
    assert src.count('"__RUN_NAME__"') == 1 and src.count("DEADLINE_SEC = 10800") == 1
    src = src.replace('"__RUN_NAME__"', json.dumps(a.name)).replace("DEADLINE_SEC = 10800", f"DEADLINE_SEC = {int(a.deadline)}")
    (kn / "draw_main.py").write_text(src, encoding="utf-8")
    sources = [f"{a.user}/{DATA_SLUG}"] + ([f"{a.user}/{a.lora_dataset}"] if a.lora_dataset else [])
    (kn / "kernel-metadata.json").write_text(json.dumps({
        "id": f"{a.user}/{KERNEL_SLUG}", "title": KERNEL_SLUG, "code_file": "draw_main.py",
        "language": "python", "kernel_type": "script",
        "is_private": True, "enable_gpu": True, "enable_tpu": False, "enable_internet": True,
        "machine_shape": "NvidiaTeslaT4",
        "dataset_sources": sources, "competition_sources": [], "kernel_sources": [], "model_sources": []}, indent=2), encoding="utf-8")
    print(f"준비됨: {job['회차']} {job['종류']} {job['장수']}장 · 학습 파일 {a.학습파일} · 데이터셋 {sources}")
    return 0


def cmd_lora(a):
    out = Path(a.out)
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    n = 0
    with zipfile.ZipFile(a.zip) as zf:
        for info in zf.infolist():
            m = info.filename.replace("\\", "/")
            if m.endswith("/"):
                continue
            if "/" in m or m.startswith("."):
                raise SystemExit(f"하위 폴더·숨김 파일 거절: {m}")
            if m == "지문.json":
                (out / m).write_bytes(zf.read(info))
                continue
            if not m.endswith(".safetensors") or BANNED.search(m) or not re.fullmatch(r"[0-9A-Za-z가-힣_.\-]{1,120}", m):
                raise SystemExit(f"학습 파일 이름·형식 거절: {m}")
            (out / m).write_bytes(zf.read(info))
            if not safetensors_ok(out / m):
                raise SystemExit(f"학습 파일 형식 아님: {m}")
            n += 1
    if not n:
        raise SystemExit("학습 파일 없음")
    (out / "dataset-metadata.json").write_text(json.dumps({
        "title": LORA_SLUG, "id": f"{a.user}/{LORA_SLUG}", "licenses": [{"name": "other"}]}, indent=2), encoding="utf-8")
    print(f"학습 파일 데이터셋 준비: {n}개")
    return 0


# ───────────────────────── ⑤ 풀기 ─────────────────────────
def cmd_unpack(a):
    art = Path(a.art)
    summ = jload(a.요약, {}) or {}
    n = dup = 0
    with zipfile.ZipFile(a.zip) as zf:
        for info in zf.infolist():
            m = info.filename.replace("\\", "/")
            pp = PurePosixPath(m)
            if m.endswith("/") or pp.is_absolute() or ".." in pp.parts or pp.parts[0] != "결과":
                continue
            if pp.suffix.lower() not in (".png", ".json", ".jpg"):
                continue
            dst = art.joinpath(*pp.parts)
            if dst.exists():
                dst = art / "결과" / pp.parts[1] / "캐글_겹침" / pp.name
                dup += 1
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(zf.read(info))
            n += 1
    rn = summ.get("회차") or "알수없음"
    left = summ.get("못그림") or []
    fail = [f.get("id") for f in summ.get("실패") or []]
    if left or fail:
        p = art / "주문" / f"{rn}_캐글못그림ids.txt"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("\n".join(x for x in left + fail if x) + "\n", encoding="utf-8")
    msg = f"{time.strftime('%Y-%m-%d %H:%M:%S')} 캐글 그림 받음 {rn}: {n}개 · 겹침 {dup} · 못 그림 {len(left)} · 실패 {len(fail)}"
    print(msg)
    log = art / "결과" / rn / "캐글_받기기록.txt"
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "a", encoding="utf-8") as f:
        f.write(msg + "\n")
    return 0


# ───────────────────────── ⑦ 나란히(연결 시험 비교) ─────────────────────────
def cmd_side(a):
    """위: 대표 컴퓨터 결과(가로로 붙은 한 장이면 장수만큼 나눔), 아래: 캐글 결과 — 같은 순서로 한 장에."""
    from PIL import Image, ImageDraw
    ref = Image.open(a.기준).convert("RGB")
    kag = [Image.open(p).convert("RGB") for p in a.캐글]
    n = len(kag)
    w = ref.width // n
    tops = [ref.crop((i * w, 0, (i + 1) * w, ref.height)) for i in range(n)]
    cw = 900
    rows = []
    for row in (tops, kag):
        rows.append([im.resize((cw, round(im.height * cw / im.width))) for im in row])
    hh = [max(im.height for im in r) for r in rows]
    out = Image.new("RGB", (cw * n + 10 * (n - 1), sum(hh) + 10), "white")
    y = 0
    for r, h in zip(rows, hh):
        for i, im in enumerate(r):
            out.paste(im, (i * (cw + 10), y))
        y += h + 10
    out.save(a.out, quality=90)
    print("나란히:", a.out, "(위 대표 컴퓨터 · 아래 캐글)")
    return 0


# ───────────────────────── ⑥ 가짜 ─────────────────────────
def cmd_fake(a):
    import numpy as np
    from PIL import Image
    art = Path(a.out)
    shutil.rmtree(art, ignore_errors=True)
    W, H = 512, 384
    d = art / "입체" / "가짜" / "식탁"
    d.mkdir(parents=True)
    (art / "규격서").mkdir(parents=True)
    (art / "주문").mkdir(parents=True)
    R = jload(ART_CODE.parent.parent / "art" / "규격서_지시어.json", {}) or {}
    R["단계"] = {"초안": {"w": 512, "h": 384, "steps": 6, "cfg": 5.0}, "완성": {"w": 512, "h": 384, "steps": 8, "cfg": 5.0}}
    (art / "규격서" / "지시어.json").write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding="utf-8")
    orders = []
    for k in ("f01a", "f02b"):
        y = np.linspace(0, 255, H, dtype=np.uint8)[:, None].repeat(W, 1)
        Image.fromarray(y).save(d / f"{k}_배경깊이.png")
        e = np.zeros((H, W), np.uint8)
        e[200, :] = 255
        e[:, 256] = 255
        Image.fromarray(e).save(d / f"{k}_배경윤곽.png")
        m = np.zeros((H, W), np.uint8)
        m[220:] = 255
        Image.fromarray(m).save(d / f"{k}_바닥마스크.png")
        (d / f"{k}_배경카메라.json").write_text(json.dumps({"재질": {
            "벽": {"재질": "크림색 벽지", "색": "크림", "색값": [222, 210, 180]},
            "바닥": {"재질": "누런 장판", "색": "황갈색", "색값": [196, 158, 98]}}}, ensure_ascii=False), encoding="utf-8")
        orders.append({"종류": "배경", "id": f"가짜-배경-식탁-낮-{k}", "인물": [], "씨앗": 1000 + len(orders), "크기": [W, H],
                       "공통": "scenery, no humans, retro artstyle", "지시어_추가": "a small kitchen, wooden table.",
                       "빼는말_통째": "people, text", "학습파일": "",
                       "깊이": {"그림": f"입체/가짜/식탁/{k}_배경깊이.png", "세기": 0.7, "끝": 0.75},
                       "윤곽": {"그림": f"입체/가짜/식탁/{k}_배경윤곽.png", "세기": 0.35, "끝": 0.5}, "장소": "식탁"})
    orders.append({"id": "가짜-인형", "인형": {"동작기록": "13_01"}, "인물": []})                       # 집으로 가야 함
    orders.append({"id": "가짜-연구", "인물": [], "학습파일": [["연구:x", 0.5]], "공통": "x"})          # 집으로 가야 함
    (art / "주문" / "가짜회차.json").write_text(json.dumps({"회차": "가짜회차", "주문": orders}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"가짜 ART: {art} (주문 4건: 캐글 2 · 집 2)")
    return 0


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("올릴목록")
    p.add_argument("--art", default=r"D:\art_train")
    p.add_argument("--comfy", default="")
    p.add_argument("--code", default="")
    p.add_argument("--out", required=True)
    p.add_argument("--지문", action="store_true")
    p = sub.add_parser("묶기")
    p.add_argument("--회차", required=True)
    p.add_argument("--주문", default="")
    p.add_argument("--art", default=r"D:\art_train")
    p.add_argument("--code", default="")
    p.add_argument("--단계", default="완성", choices=["초안", "완성"])
    p.add_argument("--ids", default="")
    p.add_argument("--다시", action="store_true")
    p.add_argument("--out", required=True)
    p = sub.add_parser("캐글")
    p.add_argument("--user", required=True)
    p.add_argument("--name", required=True)
    p.add_argument("--zip", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--deadline", type=int, default=10800)
    p.add_argument("--학습파일", default="그대로", choices=["그대로", "우리것끔", "모두끔"])
    p.add_argument("--lora-dataset", default="")
    p = sub.add_parser("학습파일")
    p.add_argument("--user", required=True)
    p.add_argument("--zip", required=True)
    p.add_argument("--out", required=True)
    p = sub.add_parser("풀기")
    p.add_argument("--zip", required=True)
    p.add_argument("--요약", default="")
    p.add_argument("--art", default=r"D:\art_train")
    p = sub.add_parser("가짜")
    p.add_argument("--out", required=True)
    p = sub.add_parser("나란히")
    p.add_argument("--기준", required=True)
    p.add_argument("--캐글", nargs="+", required=True)
    p.add_argument("--out", required=True)
    a = ap.parse_args()
    fn = {"나란히": cmd_side, "올릴목록": cmd_list, "묶기": cmd_pack, "캐글": cmd_kaggle, "학습파일": cmd_lora, "풀기": cmd_unpack, "가짜": cmd_fake}[a.cmd]
    sys.exit(fn(a) or 0)


if __name__ == "__main__":
    main()
