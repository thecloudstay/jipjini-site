# -*- coding: utf-8 -*-
r"""그림 모델·그림 프로그램을 새 반도체 디스크 E: 로 통째 이전 (2026-12-03 23:10 감독, 대표 「관련 이동하자 깔끔하게」)

① 복사: D:\comfy_models(진짜 폴더 + _하드보관 의 원본 5갈래) → E:\comfy_models / D:\comfy_app → E:\comfy_app (연결 폴더는 건너뜀)
② 바꿈: 그림 프로그램 파이썬을 쓰는 프로그램을 멈추고
   D:\comfy_models → D:\보관_1203\comfy_models (이름만, 지우지 않음) · 그 자리에 E:\comfy_models 연결
   D:\comfy_app    → D:\보관_1203\comfy_app · 그 자리에 E:\comfy_app 연결
   C:\comfy\ComfyUI_windows_portable(연결) → E:\comfy_app\ComfyUI_windows_portable 로 다시 걸기
   E:\comfy_app\...\ComfyUI\models → E:\comfy_models 연결
   C:\comfy_fast → C:\지울것_1203\comfy_fast (대표가 지움)
③ 확인: 꼭 있어야 할 파일을 옛 경로(C:\comfy\...\models\..., D:\comfy_models\...)로 열어 봄. 실패면 되돌림.
기록: D:\art_train\기록\모델E이전.json
"""
import json, os, shutil, subprocess, sys, time
LOG = r"D:\art_train\기록\모델E이전.json"; NOWIN = 0x08000000
S = {"시작": time.strftime("%H:%M:%S"), "단계": "시작", "복사": {}}
def 적기(**k):
    S.update(k); S["때"] = time.strftime("%H:%M:%S"); json.dump(S, open(LOG, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
def rc(src, dst, name, xd=()):
    t = time.time(); 적기(단계="복사 " + name)
    r = subprocess.run(["robocopy", src, dst, "/E", "/XJ", "/J", "/R:1", "/W:1", "/NP", "/NFL", "/NDL", "/XF", "*.만드는중", "*.part"] + (["/XD"] + list(xd) if xd else []),
                       capture_output=True, text=True, encoding="cp949", errors="replace", creationflags=NOWIN)
    S["복사"][name] = {"종료값": r.returncode, "초": round(time.time() - t), "끝줄": r.stdout.strip()[-260:]}
    if r.returncode >= 8: 적기(단계="복사 실패 " + name); sys.exit(1)
    적기()
def mk(link, target):
    r = subprocess.run(["cmd", "/c", "mklink", "/J", link, target], capture_output=True, text=True, encoding="cp949", errors="replace", creationflags=NOWIN)
    return r.returncode == 0, (r.stdout + r.stderr).strip()[:150]

M, A = r"D:\comfy_models", r"D:\comfy_app"; EM, EA = r"E:\comfy_models", r"E:\comfy_app"
CP = r"C:\comfy\ComfyUI_windows_portable"; B = r"D:\보관_1203"
꼭 = [r"text_encoders\qwen3vl_8b_int8_convrot.safetensors", r"diffusion_models\qwen_image_2.1_int8_convrot.safetensors",
     r"model_patches\Qwen-Image-2.1-Fun-Controlnet-Union_w4a8.safetensors", r"vae\qwen_image_2.1_vae_bf16.safetensors",
     r"loras\qwen21_lightning_4steps_comfy.safetensors", r"unet\qwen-image-2.1-Q5_K_M.gguf"]
if "복사만" in sys.argv or "전부" in sys.argv:
    rc(M, EM, "모델_진짜폴더", xd=[os.path.join(M, "_하드보관")])   # 연결 폴더(5갈래)는 /XJ 로 빠짐 — 원본은 _하드보관 에서
    for g in os.listdir(os.path.join(M, "_하드보관")):
        rc(os.path.join(M, "_하드보관", g), os.path.join(EM, g), "모델_" + g)
    rc(A, EA, "그림프로그램")
    없음 = [x for x in 꼭 if not os.path.exists(os.path.join(EM, x))]
    적기(단계="복사 끝", 복사확인_없음=없음, E빈GB=round(shutil.disk_usage("E:\\").free / 1e9, 1))
    if 없음: sys.exit(1)
if "바꿈" in sys.argv or "전부" in sys.argv:
    적기(단계="바꿈 — 그림 프로그램 파이썬 멈춤")
    out = subprocess.run('wmic process where "name like \'python%\'" get ProcessId,ExecutablePath /format:csv', capture_output=True, text=True, shell=True, encoding="cp949", errors="replace").stdout
    killed = []
    for l in out.splitlines():
        if "python_embeded" in l.lower() and l.strip().split(",")[-1].isdigit():
            pid = l.strip().split(",")[-1]; subprocess.run(["taskkill", "/PID", pid, "/T", "/F"], capture_output=True, creationflags=NOWIN); killed.append(pid)
    time.sleep(4); S["끈"] = killed
    os.makedirs(B, exist_ok=True); done = []
    try:
        os.rename(M, os.path.join(B, "comfy_models")); done.append("M"); ok, m1 = mk(M, EM); assert ok, m1
        os.rename(A, os.path.join(B, "comfy_app")); done.append("A"); ok, m2 = mk(A, EA); assert ok, m2
        os.rmdir(CP); done.append("CP"); ok, m3 = mk(CP, os.path.join(EA, "ComfyUI_windows_portable")); assert ok, m3
        em = os.path.join(EA, "ComfyUI_windows_portable", "ComfyUI", "models")
        if os.path.lexists(em) and not os.listdir(em): os.rmdir(em)
        if not os.path.exists(em): ok, m4 = mk(em, EM); assert ok, m4
    except Exception as e:
        적기(단계="바꿈 실패 — 되돌림", 오류=str(e)[:300], 한것=done)
        if "CP" in done and not os.path.exists(CP): mk(CP, os.path.join(A, "ComfyUI_windows_portable"))
        if "A" in done:
            if os.path.lexists(A): os.rmdir(A)
            os.rename(os.path.join(B, "comfy_app"), A)
        if "M" in done:
            if os.path.lexists(M): os.rmdir(M)
            os.rename(os.path.join(B, "comfy_models"), M)
        sys.exit(1)
    확인 = {x: [os.path.exists(os.path.join(CP, "ComfyUI", "models", x)), os.path.exists(os.path.join(M, x))] for x in 꼭}
    확인["파이썬"] = os.path.exists(os.path.join(CP, "python_embeded", "python.exe"))
    실경로 = {p: os.path.realpath(p) for p in (CP, os.path.join(CP, "ComfyUI", "models"), M, A)}
    if os.path.isdir(r"C:\comfy_fast"):
        os.makedirs(r"C:\지울것_1203", exist_ok=True)
        try: shutil.move(r"C:\comfy_fast", r"C:\지울것_1203\comfy_fast_E로옮긴뒤")
        except Exception as e: S["comfy_fast"] = str(e)[:100]
    적기(단계="바꿈 끝", 확인=확인, 실경로=실경로, C빈GB=round(shutil.disk_usage("C:\\").free / 1e9, 1), E빈GB=round(shutil.disk_usage("E:\\").free / 1e9, 1))
