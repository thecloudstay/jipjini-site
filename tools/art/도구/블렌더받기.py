# 블렌더 4.2 장기지원판만 받는다(완 2.2 등 다른 것은 받지 않음). 2026-12-01 대표 승인.
import os, sys, shutil, zipfile, time
sys.path.insert(0, r"D:\art_train\코드")
import art_setup as S
ART = r"D:\art_train"; bz = os.path.join(ART, "blender.zip"); bd = os.path.join(ART, "blender")
LOG = os.path.join(ART, "기록", "블렌더받기.txt"); os.makedirs(os.path.dirname(LOG), exist_ok=True)
def say(*a):
    with open(LOG, "a", encoding="utf-8") as f: f.write(time.strftime("%H:%M:%S ") + " ".join(map(str, a)) + "\n")
try:
    if os.path.exists(os.path.join(bd, "blender.exe")): say("이미 있음"); sys.exit(0)
    say("받기 시작"); S.fetch("https://download.blender.org/release/Blender4.2/blender-4.2.0-windows-x64.zip", bz)
    say("받음", round(os.path.getsize(bz) / 1e9, 2), "GB — 푸는 중")
    with zipfile.ZipFile(bz) as zf: zf.extractall(ART)
    if os.path.exists(bd): shutil.rmtree(bd)
    os.rename(os.path.join(ART, "blender-4.2.0-windows-x64"), bd); os.remove(bz)
    say("끝", os.path.exists(os.path.join(bd, "blender.exe")))
except Exception as e:
    say("실패", repr(e)[:300]); sys.exit(1)
