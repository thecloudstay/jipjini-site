# -*- coding: utf-8 -*-
r"""잘림 검사 (2026-12-03 19:35 감독, 21:15 고침) — 배우 층 합성에서 그린 인물이 인형 자리(인물자리 가림판) 밖으로 넘쳐 잘려 나간 그림을 잡는다.

까닭: 합성은 흰 바탕에 그린 인물을 「인형 자리」 모양으로 오려 배경판에 붙인다. 그림 모델이 인형 크기·자리를 안 따르면
머리·상체가 가림판 밖으로 나가 잘린다. 기존 배경판 대조는 「인물 밖 배경이 같은가」만 봐서 잘린 그림도 통과시켰다(19:28 라짧 8/8 통과).

재는 것: ① 흰 바탕 그림의 인물 화소 중 가림판 밖 비율(잘린 면적) ② 가림판을 4화소 넓혀도 밖에 남는 비율(확실한 넘침 — 네모나게 베인 자국)
        ③ 머리 찾기(onnx, 처리 장치)로 흰 바탕 머리 수와 완성 그림 머리 수.
판정: 잘린 면적 > 5% 이거나, 확실한 넘침 > 0.15% 이거나, 완성 그림 머리 수 < 흰 바탕 머리 수 → 탈락.
21:15 고침(대표 지적 「검수 제대로 안 하니」): ㉠ 탈락은 표만 하고 「완성」 폴더에 그대로 둬서 대표 눈에 못 쓸 그림이 완성으로 보였다
  → 탈락 그림은 같은 결과 폴더의 「탈락」 폴더로 옮긴다(지우지 않음). ㉡ 5% 문턱이 네모나게 베인 작은 자국(2~3%)을 놓쳤다 → ② 추가.
  ㉢ 머리 찾기가 실패하면 조용히 넘어가 머리 검사가 통째로 빠졌다 → 실패를 결과에 「머리검사_못함」으로 적는다.
쓰기: python 잘림검사.py <완성 폴더> [그대로]   (그대로 = 옮기지 않고 표만)
"""
import glob, json, os, shutil, sys
import numpy as np
from PIL import Image, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

문턱 = 0.05
넘침문턱 = 0.0015
_머리오류 = []


def 머리수(path):
    try:
        import 등신선별 as D
        return len(D.머리찾기(Image.open(path).convert("RGB")) or [])
    except Exception as e:
        if not _머리오류: _머리오류.append(f"{type(e).__name__}: {e}"[:200])
        return None


def 검사(폴더, 옮김=True):
    out = []
    for wb in sorted(glob.glob(os.path.join(폴더, "*_흰바탕.png"))):
        base = wb[:-len("_흰바탕.png")]; fin = base + ".png"; mk = base + "_인물자리.png"
        if not (os.path.exists(fin) and os.path.exists(mk)): continue
        a = np.asarray(Image.open(wb).convert("RGB")).astype(int)
        사람 = (np.abs(a - 255).max(axis=2) > 30)
        mi = Image.open(mk).convert("L").resize((a.shape[1], a.shape[0]))
        m = np.asarray(mi) > 127
        m넓 = np.asarray(mi.filter(ImageFilter.MaxFilter(9))) > 127
        tot = int(사람.sum()) or 1
        cut = float((사람 & ~m).sum()) / tot
        cut2 = float((사람 & ~m넓).sum()) / tot
        h0, h1 = 머리수(wb), 머리수(fin)
        why = []
        if cut > 문턱: why.append(f"인물 {cut * 100:.0f}% 가 인형 자리 밖이라 잘림")
        if cut2 > 넘침문턱: why.append(f"인형 자리를 넉넉히 넓혀도 {cut2 * 100:.1f}% 가 밖(베인 자국)")
        if h0 is not None and h1 is not None and h1 < h0: why.append(f"머리 {h0}→{h1} (머리 잘림)")
        out.append({"id": os.path.basename(base), "잘린면적": round(cut, 3), "확실한넘침": round(cut2, 4), "머리_흰바탕": h0, "머리_완성": h1,
                    "판정": "탈락" if why else "통과", "까닭": why})
    s = {"검사": len(out), "탈락": [o["id"] for o in out if o["판정"] == "탈락"], "장": out}
    if _머리오류: s["머리검사_못함"] = _머리오류[0]
    if 옮김 and s["탈락"]:
        dst = os.path.join(폴더, "..", "탈락"); os.makedirs(dst, exist_ok=True)
        for i in s["탈락"]:
            for f in glob.glob(os.path.join(폴더, glob.escape(i) + "*")):
                rest = os.path.basename(f)[len(i):]
                if rest[:1] in (".", "_"): shutil.move(f, os.path.join(dst, os.path.basename(f)))
        s["옮긴곳"] = os.path.abspath(dst)
    json.dump(s, open(os.path.join(폴더, "..", "잘림검사.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return s


if __name__ == "__main__":
    s = 검사(sys.argv[1], 옮김="그대로" not in sys.argv[2:])
    print(json.dumps({k: s.get(k) for k in ("검사", "탈락", "머리검사_못함")}, ensure_ascii=False))
