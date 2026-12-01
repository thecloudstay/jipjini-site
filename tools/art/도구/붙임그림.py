# -*- coding: utf-8 -*-
r"""붙임 그림(처리 장치만) — 둘째 줄 「붙임그림」. 컷·그림을 한 장에 칸으로 붙여 한눈에 본다(조감독 검수·대표 고르기용).

  python 붙임그림.py <요청 json 파일 또는 json 글>      (둘째 줄은 요청 칸을 json 글로 넘김)
요청 칸
  "출력": "결과/붙임/s01L_64컷.png"                       (작업 폴더 기준)
  "폴더": "결과/설정_sae/완성" [+ "고름": "*_배치.png"]     → 그 폴더 그림 전부(이름 차례, 고름이 있으면 그 무늬만)
  또는 "컷": ["k01a", …] + "판들": [{"이름": "최신판", "폴더": ["결과/s01L본편4_화그림_평가용/완성", …]},
                                  {"이름": "검수판", "컷별": {"k01a": "결과/…/완성", …}, "폴더": [대신 찾을 곳]}]
     → 판마다 한 장(<출력>_<판이름>.png). 컷마다 앞 폴더부터 <컷>.png · <컷>_시점.png 를 찾아 첫 것을 씀. 없으면 빈 칸에 「없음」
  "칸수": 8 (가로 칸 수) · "칸크기": [288, 216]
칸 아래에 컷 이름과 가져온 폴더 꼬리표(어느 판인지)를 찍는다. 어떤 컷을 어디서 가져왔는지는 <출력>_<판이름>.json.
"""
import glob, json, os, sys
from PIL import Image, ImageDraw, ImageFont
ART = os.environ.get("JJ_ART", r"D:\art_train")


def _abs(p): return os.path.join(ART, *str(p).replace("\\", "/").split("/"))


def _font(n):
    for f in (r"C:\Windows\Fonts\malgun.ttf", "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
              os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "..", "..", "art", "글꼴", "NanumGothic-Regular.ttf")):
        try: return ImageFont.truetype(f, n)
        except Exception: pass
    return ImageFont.load_default()


def _tag(folder):
    b = folder.replace("\\", "/").split("/")
    return (b[-2] if len(b) >= 2 else b[-1]).replace("_화그림_평가용", "").replace("_평가용", "")[-22:]


def sheet(items, out, cols=8, cell=(288, 216)):
    """items: [(이름, 그림 경로|None, 꼬리표)] → 붙임 그림 저장."""
    cw, ch = cell; lab = 22; rows = max(1, (len(items) + cols - 1) // cols)
    S = Image.new("RGB", (cols * cw, rows * (ch + lab)), (250, 250, 248)); D = ImageDraw.Draw(S); F = _font(13)
    for i, (n, p, t) in enumerate(items):
        x, y = (i % cols) * cw, (i // cols) * (ch + lab)
        if p:
            try:
                im = Image.open(p).convert("RGB"); im.thumbnail((cw - 4, ch - 4))
                S.paste(im, (x + (cw - im.width) // 2, y + (ch - im.height) // 2))
            except Exception: D.text((x + 8, y + ch // 2), "열리지 않음", fill=(160, 30, 30), font=F)
        else:
            D.rectangle([x + 2, y + 2, x + cw - 3, y + ch - 3], outline=(200, 200, 196)); D.text((x + 8, y + ch // 2), "없음", fill=(150, 150, 146), font=F)
        D.text((x + 6, y + ch + 3), f"{n}  {t or ''}", fill=(28, 31, 27), font=F)
        D.line([x, y + ch + lab - 1, x + cw, y + ch + lab - 1], fill=(220, 223, 216))
    os.makedirs(os.path.dirname(out), exist_ok=True); S.save(out)
    return out


def find(cut, folders):
    for f in folders:
        for n in (cut, cut + "_시점"):
            p = os.path.join(_abs(f), n + ".png")
            if os.path.exists(p): return p, _tag(f)
    return None, None


def main(req):
    j = json.loads(req) if req.lstrip().startswith("{") else json.load(open(req, encoding="utf-8-sig"))
    out = _abs(j["출력"]); cols = int(j.get("칸수", 8)); cell = tuple(j.get("칸크기") or (288, 216))
    if j.get("폴더"):
        skip = ("_원본", "_인물자리", "_pose", "_depth", "_깊이", "_윤곽", "_따름", "_마스크", "_확대")
        ps = sorted(p for p in glob.glob(os.path.join(_abs(j["폴더"]), j.get("고름") or "*.png")) if not any(s in os.path.basename(p) for s in skip))
        print(sheet([(os.path.basename(p)[:-4], p, "") for p in ps], out, cols, cell), len(ps), "장"); return
    cuts = j.get("컷") or []
    base, ext = os.path.splitext(out)
    for v in j.get("판들") or []:
        items, used = [], {}
        for c in cuts:
            fs = ([v["컷별"][c]] if c in (v.get("컷별") or {}) else []) + list(v.get("폴더") or [])
            p, t = find(c, fs); items.append((c, p, t)); used[c] = p
        o = f"{base}_{v.get('이름', '판')}{ext or '.png'}"
        sheet(items, o, cols, cell)
        json.dump({"컷": used, "없음": [c for c, p in used.items() if not p]}, open(o[:-4] + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(o, f"{sum(1 for p in used.values() if p)}/{len(cuts)}컷", flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
