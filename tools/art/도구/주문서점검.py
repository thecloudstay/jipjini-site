# -*- coding: utf-8 -*-
r"""주문서 점검 — 그림 주문서(art/주문/*.json, D:\art_train\주문\*.json)를 대기열에 올리기 전에 기계로 잰다.
2026-12-01 소품 13종 통과 0/13 의 원인(주문 문구 「가는 윤곽선」·개수 말 없음·색 번호가 메모란에만·숫자 금지 없음·크기 칸 빔·학습파일 칸 빔)을
그대로 규칙으로 옮김. 모델에게 묻지 않고 코드로만 잰다(시간·토큰 줄이기).

쓰는 법: python 주문서점검.py <주문서.json …>   (오류가 있으면 종료코드 1, 경고만이면 0)
        python 주문서점검.py 자체검사
주문서 한 파일은 {…} 한 장 또는 […] 여러 장. 읽기만 하고 고치지 않는다.
규칙을 더할 때는 아래 「규칙」 에 (이름, 종류들, 검사함수) 한 줄을 넣는다. 기계가 잴 수 있는 것만."""
import json, os, re, sys

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    try: sys.stdout.reconfigure(encoding="utf-8")
    except Exception: pass

HEX = re.compile(r"#[0-9A-Fa-f]{6}\b")
오류, 경고 = "오류", "경고"
사물종류 = ("소품설정", "소품", "배경", "세트")   # 인물 아닌 것(셀 채색 학습파일을 쓰기로 한 갈래)


def 글(x, k):
    v = x.get(k)
    return v if isinstance(v, str) else ""


def 낱말(s):
    return [t.strip().lower() for t in re.split(r"[,\n]", s) if t.strip()]


def r_가는선(x):
    t = (글(x, "공통") + "," + 글(x, "지시어_추가")).lower()
    if re.search(r"\bthin\b[^,]*outline|\bthin lines?\b|\bthin lineart\b", t):
        return 오류, "「가는 윤곽선(thin outline)」이 들어 있음 — 우리 그림체는 두꺼운 갈색 윤곽"
    return None


def r_두꺼운(x):
    t = (글(x, "공통") + "," + 글(x, "지시어_추가")).lower()
    if x.get("종류") in 사물종류 and not re.search(r"thick[^,]*outline|bold[^,]*outline", t):
        return 경고, "두꺼운 윤곽(thick … outline)을 지시하는 말이 없음"
    return None


def r_개수(x):
    if x.get("종류") != "소품설정":
        return None
    t = (글(x, "공통") + "," + 글(x, "지시어_추가")).lower()
    if not re.search(r"\b(single|only one|one \w+ only|a single)\b|\b1(?:\s)?(?:pen|item|object)\b", t):
        return 오류, "개수 말이 없음 — 「a single …, only one」 로 한 개만 시킬 것(같은 물건이 늘어남)"
    return None


def r_색번호(x):
    비고 = 글(x, "비고")
    지시 = 글(x, "지시어_추가") + "," + 글(x, "공통")
    if HEX.search(비고) and not HEX.search(지시):
        # 번호는 그림 모델이 못 읽음 → 지시어에 색 이름(예: pale yellow)이 있어야 함
        색이름 = re.search(r"\b(red|blue|green|yellow|pink|purple|orange|brown|black|white|gray|grey|beige|cream|teal|navy|gold|silver|cyan|ivory)\b", 글(x, "지시어_추가").lower())   # 공통의 「white background」 는 물건 색이 아님
        if not 색이름:
            return 오류, "설정표 색 번호(#…)가 비고에만 있고 지시어에 색 이름이 없음 — 그림 모델은 번호를 못 읽음"
    return None


def r_숫자글자(x):
    if x.get("종류") not in 사물종류:
        return None
    n = 낱말(글(x, "빼는말_통째"))
    빠짐 = [k for k in ("text", "number") if not any(k in t for t in n)]
    if 빠짐:
        return 오류, "빼는 말에 " + "·".join(빠짐) + " 없음 — 글자·숫자가 생김(간판·시계)"
    return None


def r_빼는말묶음(x):
    if x.get("종류") not in 사물종류:
        return None
    t = 글(x, "빼는말_통째").lower()
    빠짐 = [k for k in ("cropped", "multiple", "gray background", "black background") if k not in t]
    if 빠짐:
        return 경고, "빼는 말에 없음: " + ", ".join(빠짐)
    return None


def r_크기(x):
    if x.get("종류") == "소품설정" and not x.get("크기"):
        return 경고, "크기 칸이 빔 — 틀보다 크게 확대되어 잘리는 일이 반복됨(전체가 틀 안에 보이게 멀리서)"
    return None


def r_구도말(x):
    if x.get("종류") != "소품설정":
        return None
    t = (글(x, "공통") + "," + 글(x, "지시어_추가")).lower()
    if not re.search(r"full (?:view|body|shot)|entire|whole|distant|from a distance|small in frame|wide margin", t):
        return 경고, "「전체가 보이게 멀리서(full view, small in frame)」 말이 없음"
    return None


def r_학습파일(x):
    if x.get("종류") in 사물종류 and not x.get("학습파일"):
        return 경고, "학습파일 칸이 빔 — 사물·배경은 「셀 채색」 학습파일로 간다고 정함(레트로 풍 상실 12/13)"
    return None


def r_흰바탕(x):
    if x.get("종류") == "소품설정":
        t = (글(x, "공통") + "," + 글(x, "지시어_추가")).lower()
        if "white background" not in t:
            return 오류, "흰 바탕(white background) 지시 없음 — 오려 쓰기 어려움"
    return None


규칙 = [("가는선", r_가는선), ("두꺼운윤곽", r_두꺼운), ("개수", r_개수), ("색번호", r_색번호),
        ("숫자글자", r_숫자글자), ("빼는말묶음", r_빼는말묶음), ("크기", r_크기), ("구도말", r_구도말),
        ("학습파일", r_학습파일), ("흰바탕", r_흰바탕)]


def 장들(경로):
    d = json.load(open(경로, encoding="utf-8"))
    if isinstance(d, dict):
        d = d.get("주문") if isinstance(d.get("주문"), list) else [d]
    return [x for x in d if isinstance(x, dict)]


def 점검(x):
    out = []
    for 이름, f in 규칙:
        try: r = f(x)
        except Exception as e: r = (경고, f"규칙 {이름} 이 못 읽음: {e}")
        if r: out.append((r[0], 이름, r[1]))
    return out


def main(경로들):
    n_오류 = n_경고 = n_장 = 0
    for p in 경로들:
        try: 목록 = 장들(p)
        except Exception as e:
            print(f"[읽기 실패] {p}: {e}"); n_오류 += 1; continue
        for x in 목록:
            n_장 += 1
            for 등급, 이름, 까닭 in 점검(x):
                print(f"[{등급}] {os.path.basename(p)} · {x.get('id', '?')} · {이름}: {까닭}")
                if 등급 == 오류: n_오류 += 1
                else: n_경고 += 1
    print(f"주문 {n_장}장 점검 — 오류 {n_오류} · 경고 {n_경고}" + (" → 올려도 됨" if n_오류 == 0 else " → 고친 뒤 올릴 것"))
    return 1 if n_오류 else 0


def 자체검사():
    나쁜 = {"id": "t-1", "종류": "소품설정", "공통": "object focus, solo, white background, thin outlines, muted colors",
          "지시어_추가": "highlighter pen, chisel tip", "크기": "", "학습파일": "", "빼는말_통째": "lowres, text, cropped",
          "비고": "몸통 #F2E15C"}
    좋은 = {"id": "t-2", "종류": "소품설정",
          "공통": "object focus, white background, thick dark brown outlines, flat color, one tone shadow, pastel colors",
          "지시어_추가": "a single pale yellow highlighter pen, only one, full view, small in frame, wide margin",
          "크기": "작게", "학습파일": "셀채색.safetensors",
          "빼는말_통째": "lowres, text, numbers, cropped, multiple views, gray background, black background",
          "비고": "몸통 #F2E15C"}
    a = {n for _, n, _ in 점검(나쁜)}
    b = 점검(좋은)
    ok = {"가는선", "개수", "색번호", "숫자글자", "크기", "학습파일"} <= a and not [t for t in b if t[0] == 오류]
    print("자체검사:", "통과" if ok else f"실패 — 나쁜 주문에서 잡힌 것 {sorted(a)} · 좋은 주문 {b}")
    return 0 if ok else 1


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "자체검사":
        sys.exit(자체검사())
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(2)
    sys.exit(main(sys.argv[1:]))
