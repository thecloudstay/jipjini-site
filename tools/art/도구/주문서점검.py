# -*- coding: utf-8 -*-
r"""주문서 점검 — 그림 주문서(art/주문/*.json, D:\art_train\주문\*.json)를 대기열에 올리기 전에 기계로 잰다.
2026-12-01 소품 13종 통과 0/13 의 원인(주문 문구 「가는 윤곽선」·개수 말 없음·색 번호가 메모란에만·숫자 금지 없음·크기 칸 빔·학습파일 칸 빔)을
그대로 규칙으로 옮김. 모델에게 묻지 않고 코드로만 잰다(시간·토큰 줄이기).

쓰는 법: python 주문서점검.py <주문서.json …>   (오류가 있으면 종료코드 1, 경고만이면 0)
        python 주문서점검.py 자체검사
주문서 한 파일은 {…} 한 장 또는 […] 여러 장. 읽기만 하고 고치지 않는다.
규칙을 더할 때는 아래 「규칙」 에 (이름, 종류들, 검사함수) 한 줄을 넣는다. 기계가 잴 수 있는 것만."""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # 큐원허용목록 을 옆에서 읽음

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


# ── 고정 공정 순서(2026-12-02 09:12 대표 지시, 기록\큐원_전면_지시.md): 3D 배경 → 뼈대 → 큐원 4걸음 → 덧칠. 예외 없음.
# 주문서 한 파일 통째로 잰다(장 하나가 아니라). 초당 장수·순서는 규격서\움직임.json 한 곳에서만 읽는다(여기에 숫자를 두지 않음).
규격_움직임 = os.environ.get("주문서점검_움직임") or r"D:\art_train\규격서\움직임.json"


def 움직임규격(경로=None):
    try: return json.load(open(경로 or 규격_움직임, encoding="utf-8"))
    except Exception: return None


def 공정점검(d, 규격=None):
    """주문서 통째(d) → [(등급, 이름, 까닭)]. 큐원 4걸음 아님 / 뼈대 없음 / 3D 배경 없음 / 덧칠 없음 / 초당 장수 초과(근거 없음) → 오류(줄에 올리지 않음)."""
    out = []
    규격 = 규격 if 규격 is not None else 움직임규격()
    if not 규격: return [(오류, "공정", f"규격서 움직임 값을 못 읽음({규격_움직임}) — 초당 장수·공정 순서를 잴 수 없음")]
    그림 = d.get("그림") if isinstance(d, dict) else None
    if not (isinstance(그림, list) and isinstance(d, dict) and str(d.get("걸음")) == "4"):
        return [(오류, "공정", "큐원 4걸음 아님 — 큐원 화그림 주문(「그림」 목록 + 「걸음」 4)이 아님(자체 모델·공개 그림체 원본 주문)")]
    장 = [x for x in 그림 if isinstance(x, dict)]
    뼈 = [x.get("id", "?") for x in 장 if not any(x.get(k) for k in ("뼈대", "배치캔버스", "인형층", "입체"))]
    if 뼈: out.append((오류, "공정", f"뼈대 없음({len(뼈)}장: {', '.join(map(str, 뼈[:5]))})"))
    입체 = [x.get("id", "?") for x in 장 if not any(x.get(k) for k in ("3D배경", "배경판", "입체"))]
    if 입체: out.append((오류, "공정", f"3D 배경 없음({len(입체)}장: {', '.join(map(str, 입체[:5]))})"))
    배경만 = bool(장) and all(x.get("인물") == "배경" for x in 장 if isinstance(x, dict))   # 규칙 18(12-02 19:18): 배경 층은 덧칠 안 함 — 덧칠 없음이 맞음
    if not d.get("덧칠"):
        if not 배경만: out.append((오류, "공정", "덧칠 없음 — 큐원 4걸음 뒤 자체 모델 덧칠(「덧칠」 칸)이 있어야 함"))
    elif not isinstance(d["덧칠"], dict) or not ("소품도" in d["덧칠"] or any(x.get("인물") not in (None, "", "소품") for x in 장)):
        out.append((오류, "공정", "덧칠 없음 — 사물 그림인데 「덧칠」.「소품도」가 없어 덧칠이 건너뛰어짐"))
    초당 = d.get("초당") or d.get("프레임율")
    if 초당 is not None and float(초당) > float(규격["초당"]) and not d.get("3단계근거"):
        out.append((오류, "공정", f"초당 {초당}장 — 규격 {규격['초당']}장 초과(근거 없음, 「3단계근거」 칸 필요)"))
    return out


# ── 큐원제작 허용목록 대조(대표 12-02 09:47 절대 규칙): 컷 주문에 쓰는 모든 그림(기준 그림·배치 그림·배경판·참고)이
# 규격서\큐원제작_허용목록.json 에 있어야 한다. 3D 밑작업·뼈대 지도(입체\·뼈대\·자세\·세트\ 아래)는 그림이 아니라 밑작업이라 통과.
# 인물 기준 그림은 규격서\인물\<인물>_큐원기준.png(큐원 인물표에서 올린 것)만 인정 — 옛 <인물>_기준.png(자체 모델 단독)로는 컷을 그리지 않는다.
# 설정표 주문(화 「큐원인물표」·「상비소품」 등, 또는 「설정표」: true)은 그 큐원 기준을 처음 만드는 일이라 옛 기준을 얼굴·옷 참고로만 쓰는 것을 경고로 둔다.
설정표화 = ("큐원인물표", "상비소품", "소품표", "소품벌크", "큐원소품표")
그림끝 = (".png", ".jpg", ".jpeg", ".webp")


def _그림경로들(x, 건너뛸=()):
    if isinstance(x, str): return [x] if x.lower().endswith(그림끝) else []
    if isinstance(x, list): return [p for v in x for p in _그림경로들(v)]
    if isinstance(x, dict): return [p for k, v in x.items() if k not in 건너뛸 for p in _그림경로들(v)]
    return []


def 허용목록점검(d, 목록=None, art=None):
    """큐원 화그림 주문서 통째(d) → [(등급, 이름, 까닭)]. 목록=None 이면 규격서\\큐원제작_허용목록.json 을 읽음."""
    if not (isinstance(d, dict) and isinstance(d.get("그림"), list)): return []   # 자체 모델 주문은 공정점검이 「큐원 4걸음 아님」으로 막음
    try:
        import 큐원허용목록 as QA
    except Exception as e:
        return [(오류, "허용목록", f"허용목록 도구를 못 읽음({e}) — 대조할 수 없어 올리지 않음")]
    art = art or QA.ART
    목록 = 목록 if 목록 is not None else QA.읽기()
    if not 목록.get("그림"): return [(오류, "허용목록", f"허용목록이 비었거나 없음({QA.목록파일}) — 큐원허용목록.py 갱신 먼저")]
    설정표 = bool(d.get("설정표")) or str(d.get("화") or "") in 설정표화
    out, 빠진인물, 빠진그림 = [], {}, {}
    def 봐(p, 누구):
        if QA.밑작업인가(p, art) or QA.허용(p, 목록, art): return
        빠진그림.setdefault(QA.상대(p, art), []).append(누구)
    for p in _그림경로들(d, 건너뛸=("그림",)): 봐(p, "(주문서 전체)")
    for g in d["그림"]:
        if not isinstance(g, dict): continue
        gid = str(g.get("id", "?"))
        for p in _그림경로들(g): 봐(p, gid)
        f = g.get("함께"); f = [f] if isinstance(f, str) else list(f or [])
        for who in [g.get("인물")] + f:
            if not who or who in ("소품", "배경"): continue   # 사람 아닌 장(qwen_edit.EP_NOPERSON)
            q = os.path.join(art, "규격서", "인물", f"{who}_큐원기준.png")
            if not (os.path.exists(q) and QA.허용(q, 목록, art)): 빠진인물.setdefault(str(who), []).append(gid)
    for who, ids in 빠진인물.items():
        if 설정표: out.append((경고, "허용목록", f"인물 {who}: 큐원 기준 없음 — 설정표 주문이라 옛 기준은 얼굴·옷 참고로만 씀({len(ids)}장)"))
        else: out.append((오류, "허용목록", f"인물 {who}: 규격서\\인물\\{who}_큐원기준.png(큐원 인물표) 없음 — 자체 모델 기준으로는 컷을 그리지 않음({len(ids)}장: {', '.join(ids[:4])})"))
    for p, ids in 빠진그림.items():
        out.append((오류, "허용목록", f"허용목록에 없는 그림 {p}({len(ids)}곳: {', '.join(ids[:3])}) — 큐원 4걸음으로 만든 것만 씀"))
    return out


def 파일점검(경로):
    """한 파일 → (장 점검 오류·경고 목록, 공정 점검 목록(허용목록 대조 포함)). 다른 도구가 줄에 올리기 전에 부른다."""
    d = json.load(open(경로, encoding="utf-8"))
    장목록 = 장들(경로) if not (isinstance(d, dict) and isinstance(d.get("그림"), list)) else [x for x in d["그림"] if isinstance(x, dict)]
    return [(lv, x.get("id", "?"), n, m) for x in 장목록 for lv, n, m in 점검(x)], 공정점검(d) + 허용목록점검(d)


def 갈래점검(회차, d):
    """큐원 화그림 주문(「그림」 목록)인데 회차 이름이 qwen_edit 의 화그림 갈래(main_episode)로 가지 않으면 오류.
    2026-12-02 14시: 「큐원소품_2_4화_첫장」(이름에 「화그림」 없음)이 qwen_edit 맨 끝 갈래 고르기에서 기본 갈래(새댁 표정 시험)로 빠져
    소품 대신 새댁 그림 10장이 나옴. qwen_edit 는 「덧칠」·「검수_」로 시작하면 그쪽이 먼저라 그런 이름도 막는다."""
    if not (isinstance(d, dict) and isinstance(d.get("그림"), list)): return []
    rn = str(회차)
    if rn.startswith(("덧칠", "검수_")): return [(오류, "갈래", f"주문 이름 「{rn}」이 「덧칠」·「검수_」로 시작함 — qwen_edit 가 화그림 대신 덧칠·검수 갈래로 감")]
    if "화그림" not in rn: return [(오류, "갈래", f"주문 이름 「{rn}」에 「화그림」 없음 — qwen_edit 가 소품·컷 그리기 대신 새댁 표정 시험으로 빠짐. 주문·요청 이름 끝에 「_화그림」을 붙일 것")]
    return []


def 배경덧칠점검(d):
    """규칙 18(대표 12-02 19:18 「배경 덧칠 하지 말자」): 배경 층은 큐원 4걸음 그대로 — 덧칠하면 선이 끊기고 얼룩·돌 질감이 생김. → [(등급, 이름, 까닭)]"""
    장 = [x for x in (d.get("그림") or []) if isinstance(x, dict)]
    if not 장 or any(x.get("인물") != "배경" for x in 장): return []
    if d.get("덧칠"): return [(오류, "배경덧칠", f"배경 층 {len(장)}장 주문에 「덧칠」 칸이 있음 — 배경은 덧칠하지 않음(규칙 18). 「덧칠」 칸을 빼고 올릴 것")]
    return []


def 벌크점검(d):
    """절대 규칙(대표 12-02 17:36): 소품 등은 벌크 그리기(여러 개를 한 판에 모아 그려 잘라 씀). 낱장 소품 주문은 벌크에서 실패한 것만(「벌크실패다시」: 참).
    → [(등급, 이름, 까닭)]"""
    장 = [x for x in (d.get("그림") or []) if isinstance(x, dict)]
    if not 장 or any(x.get("인물") != "소품" for x in 장): return []
    if d.get("벌크판") or d.get("벌크실패다시"): return []
    return [(오류, "벌크", f"소품 낱장 주문 {len(장)}장 — 소품은 벌크 그리기(도구\\소품판.py 만들기)로만. 낱장은 벌크에서 실패한 것만(「벌크실패다시」: 참)")]


폐기방식 = ("영상째", "큐원핵심")   # 대표 12-02 09:30 「03-5 작업 전면중지 실패작 방법을 버린다」


def 입구점검(회차, art=None):
    """요청 입구(art_jobs)가 「큐원」 요청을 받기 전에 부름 → 막는 까닭 글(통과면 ""). 주문\\<회차>.json 의 갈래·공정·허용목록 오류만 막음."""
    p = os.path.join(art or r"D:\art_train", "주문", str(회차) + ".json")
    if any(x in str(회차) for x in 폐기방식): return f"폐기한 방식 — 「{회차}」(영상째 변환·03-5 방식은 12-02 09:30 대표 지시로 전면 중지). 다시 넣지 말 것"
    if not os.path.exists(p): return f"주문서 없음(주문\\{회차}.json)"
    try: d = json.load(open(p, encoding="utf-8"))
    except Exception as e: return f"주문서를 못 읽음({e})"
    bad = [f"{n}: {m}" for lv, n, m in 갈래점검(회차, d) + 공정점검(d) + 허용목록점검(d) + 벌크점검(d) + 배경덧칠점검(d) if lv == 오류]
    return " / ".join(bad[:4])


def main(경로들):
    n_오류 = n_경고 = n_장 = 0
    for p in 경로들:
        try:
            _d = json.load(open(p, encoding="utf-8"))
            for 등급, 이름, 까닭 in 갈래점검(os.path.splitext(os.path.basename(p))[0], _d) + 공정점검(_d) + 허용목록점검(_d):
                print(f"[{등급}] {os.path.basename(p)} · (주문서 전체) · {이름}: {까닭}")
                if 등급 == 오류: n_오류 += 1
                else: n_경고 += 1
        except Exception as e:
            print(f"[읽기 실패] {p}: {e}"); n_오류 += 1; continue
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
    # 공정 순서(3D 배경 → 뼈대 → 큐원 4걸음 → 덧칠, 초당 장수는 규격 값)
    규 = {"초당": 8}
    좋은공정 = {"걸음": 4, "덧칠": {"세기": 0.45}, "그림": [{"id": "g1", "인물": "sae", "배치캔버스": True, "배경판": "a.png"}]}
    c1 = 공정점검(좋은공정, 규) == []
    c2 = "큐원 4걸음 아님" in str(공정점검([나쁜], 규)) and "큐원 4걸음 아님" in str(공정점검(dict(좋은공정, 걸음=20), 규))
    c3 = "뼈대 없음" in str(공정점검(dict(좋은공정, 그림=[{"id": "g2", "인물": "sae", "배경판": "a.png"}]), 규))
    c4 = "3D 배경 없음" in str(공정점검(dict(좋은공정, 그림=[{"id": "g3", "인물": "sae", "배치캔버스": True}]), 규))
    c5 = "덧칠 없음" in str(공정점검({k: v for k, v in 좋은공정.items() if k != "덧칠"}, 규))
    c6 = "덧칠 없음" in str(공정점검(dict(좋은공정, 그림=[{"id": "p1", "인물": "소품", "뼈대": "b.png", "3D배경": "c.png"}]), 규))
    c7 = "초당" in str(공정점검(dict(좋은공정, 프레임율=30), 규)) and 공정점검(dict(좋은공정, **{"프레임율": 30, "3단계근거": "충격 컷"}), 규) == []
    c8 = "못 읽음" in str(공정점검(좋은공정, {}))
    ok2 = all((c1, c2, c3, c4, c5, c6, c7, c8))
    print("자체검사(공정 순서):", "통과" if ok2 else f"실패 {[c1, c2, c3, c4, c5, c6, c7, c8]}")
    ok = ok and ok2
    # 허용목록 대조(대표 12-02 09:47): 컷 주문은 큐원 기준·허용 그림만, 설정표 주문은 옛 기준을 경고로만
    import tempfile, shutil
    t = tempfile.mkdtemp()
    try:
        os.makedirs(os.path.join(t, "규격서", "인물")); os.makedirs(os.path.join(t, "결과", "판17_큐원_평가용", "완성"))
        ok_png = "결과/판17_큐원_평가용/완성/a.png"
        목 = {"그림": [ok_png], "기준": {}, "손추가": []}
        컷 = {"걸음": 4, "덧칠": {"세기": 0.45}, "그림": [{"id": "k1", "인물": "sae", "배치": "입체/x/k1_배치.png", "3D배경": "입체/x/k1_색.png", "배치캔버스": True}]}
        h1 = 허용목록점검(컷, 목, t)
        open(os.path.join(t, "규격서", "인물", "sae_큐원기준.png"), "wb").write(b"x"); 목["기준"]["sae"] = "규격서/인물/sae_큐원기준.png"
        h2 = 허용목록점검(컷, 목, t)
        h3 = 허용목록점검(dict(컷, 그림=[dict(컷["그림"][0], 배경판="결과/설정_sae/완성/b.png")]), 목, t)
        h4 = 허용목록점검(dict(컷, 그림=[dict(컷["그림"][0], 배경판=ok_png)]), 목, t)
        h5 = 허용목록점검(dict(컷, 화="큐원인물표", 그림=[dict(컷["그림"][0], 인물="sin")]), 목, t)
        h7 = 허용목록점검(dict(컷, 그림=[dict(컷["그림"][0], 인물="배경")]), {"그림": [ok_png], "기준": {}}, t)
        h6 = 허용목록점검(dict(컷, 기준가져오기=[{"그림": "결과/설정_eomma/완성/x.png", "이름": "eomma_기준.png"}]), 목, t)
        d1 = "큐원기준" in str(h1) and any(l == 오류 for l, _, _ in h1)
        d2 = h2 == [] and h4 == []
        d3 = "허용목록에 없는 그림" in str(h3)
        d4 = h5 and all(l == 경고 for l, _, _ in h5)
        d5 = "허용목록에 없는 그림" in str(h6)
        d6 = "비었거나" in str(허용목록점검(컷, {"그림": []}, t)) and h7 == []
        ok3 = all((d1, d2, d3, d4, d5, d6))
        print("자체검사(허용목록):", "통과" if ok3 else f"실패 {[d1, d2, d3, d4, d5, d6]} {h1} {h3} {h5}")
    finally: shutil.rmtree(t, ignore_errors=True)
    ok = ok and ok3
    # 갈래(2026-12-02 14시 엉뚱한 그림 10장): 큐원 화그림 주문은 이름에 「화그림」이 있어야 qwen_edit 화그림 갈래로 감
    e1 = "화그림」 없음" in str(갈래점검("큐원소품_2_4화_첫장", 좋은공정))
    e2 = 갈래점검("큐원소품_2_4화_첫장_화그림", 좋은공정) == [] and 갈래점검("상비a_소품_1_화그림", 좋은공정) == []
    e3 = "덧칠" in str(갈래점검("덧칠_화그림", 좋은공정)) and 갈래점검("아무이름", [나쁜]) == []   # 그림 목록이 아닌 주문은 공정점검이 따로 막음
    t = tempfile.mkdtemp()
    try:
        os.makedirs(os.path.join(t, "주문")); json.dump(좋은공정, open(os.path.join(t, "주문", "큐원소품_x_첫장.json"), "w", encoding="utf-8"))
        e4 = "화그림」 없음" in 입구점검("큐원소품_x_첫장", t)
    finally: shutil.rmtree(t, ignore_errors=True)
    ok4 = all((e1, e2, e3, e4))
    print("자체검사(갈래):", "통과" if ok4 else f"실패 {[e1, e2, e3, e4]}")
    ok = ok and ok4
    return 0 if ok else 1


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "자체검사":
        sys.exit(자체검사())
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(2)
    sys.exit(main(sys.argv[1:]))
