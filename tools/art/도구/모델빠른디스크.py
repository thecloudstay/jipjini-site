# -*- coding: utf-8 -*-
r"""모델을 반도체 디스크로 (2026-12-03 21:25 감독, 대표 「C: 쓰면 엄청 빠르지 않아?」)

까닭: 모델이 전부 하드디스크(D:\comfy_models)에 있어 한 번 올리는 데 70초 안팎이고, 다른 프로그램이 D: 를 읽으면 몇 분씩 밀린다.
      파일 하나짜리 연결은 권한이 없어 못 만든다(21:20 확인). 폴더 연결(정션)은 된다 → 갈래 폴더째로 바꾼다.
하는 일:
 ① 「복사」 — C:\comfy_fast\<갈래>\ 로 복사하고 크기를 확인한다(원본 그대로).
      통째 갈래(안의 파일 전부): diffusion_models · model_patches · vae · loras
      골라 갈래(지금 공정이 쓰는 것만): unet(큐원 4·5비트) · text_encoders(가벼운 읽기 모델)
 ② 「바꿈」 — 그림 줄이 쉴 때만. D:\comfy_models\<갈래> 를 D:\comfy_models\_하드보관\<갈래> 로 이름만 옮기고(지우지 않음, 같은 디스크라 즉시)
      그 자리에 C:\comfy_fast\<갈래> 를 가리키는 폴더 연결을 만든다. 경로·파일 이름이 그대로라 코드·주문은 안 고친다.
      골라 갈래는 C: 쪽에 「하드」 폴더 연결을 하나 넣어 안 옮긴 모델(영상 모델 등)을 「하드\이름」으로 계속 볼 수 있게 한다
      (★ 그 모델들은 이름 앞에 「하드\」가 붙는다 — 영상 공정을 돌릴 때 주의. 새 반도체 디스크를 달면 전부 한곳으로 모은다).
 ③ 「되돌림」 — 연결을 풀고 보관한 폴더를 제자리로.
C: 여유가 25기가 밑으로 내려가면 복사를 멈춘다. 기록: D:\art_train\기록\모델빠른디스크.json
"""
import json, os, shutil, subprocess, sys, time
SRC = r"D:\comfy_models"; DST = r"C:\comfy_fast"; KEEP = os.path.join(SRC, "_하드보관"); LOG = r"D:\art_train\기록\모델빠른디스크.json"
# 21:38 대표 지시로 안 쓰는 모델은 C: 에서 뺌(C:\\지울것_1203) → 그림 모델·보조 파일 갈래도 「골라」로.
통째 = ["model_patches", "vae"]
# 21:36 C: 여유가 모자라 순서를 바꿈: 가벼운 읽기 모델 먼저, 4비트 그림 모델 다음. 5비트는 채택되면 그때.
골라 = {"diffusion_models": ["qwen_image_2.1_int8_convrot.safetensors"], "loras": ["qwen21_lightning_4steps_comfy.safetensors", "qwen21_lightning_4steps_raw.safetensors"],
      # 22:10 그림 서버 기록으로 확인: 실제 글 읽기 모델은 int8_convrot(9.35기가). 가벼운 w4a8 도 이름으로 찾으므로 같이 둔다. unet(경량판)은 채택 전이라 D: 그대로.
      "text_encoders": ["qwen3vl_8b_int8_convrot.safetensors", "qwen3vl_8b_w4a8.safetensors"]}
꼭있어야 = [r"text_encoders\qwen3vl_8b_int8_convrot.safetensors", r"diffusion_models\qwen_image_2.1_int8_convrot.safetensors", r"model_patches\Qwen-Image-2.1-Fun-Controlnet-Union.safetensors",
        r"vae\qwen_image_2.1_vae_bf16.safetensors", r"loras\qwen21_lightning_4steps_comfy.safetensors"]
건너뜀 = (".만드는중", ".part", ".복사중")


def 적기(s):
    s["때"] = time.strftime("%H:%M:%S"); json.dump(s, open(LOG, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def 대상():
    out = []
    for g in 통째:
        for root, ds, fs in os.walk(os.path.join(SRC, g)):
            out += [os.path.relpath(os.path.join(root, f), SRC) for f in fs if not f.endswith(건너뜀)]
    for g, fs in 골라.items(): out += [os.path.join(g, f) for f in fs]
    return out


def 연결인가(p):
    return os.path.isdir(p) and os.path.realpath(p).lower() != os.path.abspath(p).lower()


def 복사():
    s = {"단계": "복사", "끝": [], "없음": [], "초": {}}
    for g in 통째 + list(골라):
        if 연결인가(os.path.join(SRC, g)): s["단계"] = "이미 바꿈"; 적기(s); return s
    for rel in 대상():
        a, b = os.path.join(SRC, rel), os.path.join(DST, rel)
        if not os.path.exists(a): s["없음"].append(rel); continue
        if os.path.exists(b) and os.path.getsize(b) == os.path.getsize(a): s["끝"].append(rel); continue
        if shutil.disk_usage("C:\\").free - os.path.getsize(a) < 12e9: s["멈춤"] = "C: 여유 12기가 밑 — " + rel; break
        os.makedirs(os.path.dirname(b), exist_ok=True); t = time.time(); s["지금"] = rel; 적기(s)
        shutil.copyfile(a, b + ".복사중"); os.replace(b + ".복사중", b)
        s["초"][rel] = round(time.time() - t); s["끝"].append(rel); 적기(s)
    s.pop("지금", None); s["단계"] = "복사 끝" if "멈춤" not in s else "복사 멈춤"; s["C빈GB"] = round(shutil.disk_usage("C:\\").free / 1e9, 1); 적기(s); return s


def 정션(link, target):
    r = subprocess.run(["cmd", "/c", "mklink", "/J", link, target], capture_output=True, text=True, encoding="cp949", errors="replace", creationflags=0x08000000)
    return r.returncode == 0, (r.stdout + r.stderr).strip()[:120]


def 바꿈(줄안=False):
    s = {"단계": "바꿈", "바꿈": [], "남음": []}
    try:
        if not 줄안 and json.load(open(r"D:\art_train\요청\진행중.json", encoding="utf-8")).get("이름"): s["단계"] = "그림 줄이 도는 중이라 안 바꿈"; 적기(s); return s
    except Exception: pass
    for g in 통째 + list(골라):
        a, b, k = os.path.join(SRC, g), os.path.join(DST, g), os.path.join(KEEP, g)
        if 연결인가(a): s["바꿈"].append(g); continue
        need = [os.path.relpath(os.path.join(r_, f), a) for r_, _, fs in os.walk(a) for f in fs if not f.endswith(건너뜀)] if g in 통째 else 골라[g]
        miss = [f for f in need if not (os.path.exists(os.path.join(b, f)) and os.path.getsize(os.path.join(b, f)) == os.path.getsize(os.path.join(a, f)))]
        if miss: s["남음"].append((g, "복사 덜 됨 " + miss[0])); continue
        try:
            os.makedirs(KEEP, exist_ok=True); os.rename(a, k)
        except Exception as e: s["남음"].append((g, "쓰는 중 " + str(e)[:70])); continue
        ok, msg = 정션(a, b)
        if not ok:
            os.rename(k, a); s["남음"].append((g, "연결 못 만듦 " + msg)); continue
        if g in 골라 and not os.path.exists(os.path.join(b, "하드")): 정션(os.path.join(b, "하드"), k)
        s["바꿈"].append(g)
    s["단계"] = "바꿈 끝"; 적기(s); return s


def 되돌림():
    s = {"단계": "되돌림", "되돌림": []}
    for g in 통째 + list(골라):
        a, k = os.path.join(SRC, g), os.path.join(KEEP, g)
        if 연결인가(a) and os.path.isdir(k): os.rmdir(a); os.rename(k, a); s["되돌림"].append(g)
    적기(s); return s


def 이어서바꿈():
    """그림 줄 안에서 도는 판: 앞서 돌던 복사가 끝나길 기다리고(최대 6분) → 남은 것 복사 → 바꿈. 줄이 이 일을 하는 동안은 아무도 모델을 안 쓴다."""
    t0 = time.time()
    while time.time() - t0 < 360:
        try:
            if json.load(open(LOG, encoding="utf-8")).get("단계", "").startswith(("복사 끝", "복사 멈춤", "이미", "바꿈")): break
        except Exception: pass
        time.sleep(5)
    c = 복사(); b = 바꿈(줄안=True); b["복사"] = {k: c.get(k) for k in ("단계", "멈춤", "C빈GB")}; b["기다린초"] = round(time.time() - t0); 적기(b); return b


def 서버내리고바꿈():
    """그림 줄 안에서: 남은 복사 → 그림 서버 내림 → 폴더 연결 → 꼭 있어야 할 파일 확인(없으면 되돌림) → 서버 다시 켬."""
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import 깊이제어시험 as D
    Q = D.Q; t0 = time.time(); c = 복사()
    r = subprocess.run(["powershell", "-NoProfile", "-Command", "Get-CimInstance Win32_Process | ? { $_.CommandLine -match 'ComfyUI\\\\main.py' -and $_.CommandLine -match '8188' } | % { $_.ProcessId }"],
                       capture_output=True, text=True, timeout=60, creationflags=0x08000000).stdout.split()
    for pid in r: subprocess.run(["taskkill", "/PID", pid, "/T", "/F"], capture_output=True, creationflags=0x08000000)
    t1 = time.time()
    while Q.comfy.alive() and time.time() - t1 < 60: time.sleep(1)
    time.sleep(3); b = 바꿈(줄안=True)
    없음 = [x for x in 꼭있어야 if not os.path.exists(os.path.join(SRC, x))]
    if 없음: b["되돌림"] = 되돌림().get("되돌림"); b["확인실패"] = 없음
    ok = Q.comfy.start(wait=300)
    b.update({"단계": "서버내리고바꿈 끝", "복사": {k: c.get(k) for k in ("단계", "멈춤", "C빈GB")}, "서버끔": r, "서버켬": bool(ok), "전체초": round(time.time() - t0)}); 적기(b); return b


if __name__ == "__main__":
    print(json.dumps({"복사": 복사, "바꿈": 바꿈, "되돌림": 되돌림, "이어서바꿈": 이어서바꿈, "서버내리고바꿈": 서버내리고바꿈}[sys.argv[1]](), ensure_ascii=False))
