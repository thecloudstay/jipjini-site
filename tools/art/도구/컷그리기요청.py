# -*- coding: utf-8 -*-
r"""컷 그리기 요청 — 합격한 3D 뼈대 컷(뼈대·깊이·윤곽 지도)을 1화 컷표 순서대로 「그리기 요청」으로 바꿔 요청 줄에 넣는다(2026-12-01 기술 감독).

요청(미술팀 요청 처리기 「실행」이 창 없이 부름 — 인자는 글자·숫자·「-」·「_」만, 8개까지)
  {"작업": "실행", "파일": "컷그리기요청", "인자": []}                              ← 컷표 차례 첫 컷(03-1)부터 끝까지, 뼈대가 합격한 컷만
  {"작업": "실행", "파일": "컷그리기요청", "인자": ["--컷", "03-1", "--끝컷", "04-1"]}  ← 범위(컷표 차례 기준, 양 끝 포함)
  {"작업": "실행", "파일": "컷그리기요청", "인자": ["계획"]}                         ← 요청 없이 컷별 계획표만(칸단위·층·뼈대·건너뛴 까닭)
  {"작업": "실행", "파일": "컷그리기요청", "인자": ["상태"]}
  선택: --화 s01L · --조정도(등급 「조정」 컷도 다시 그림) · --참고끔(세트일괄 각도 그림을 칠 결 참고로 걸지 않음) · --새로
        · --씨앗더 N(재작업 차수 — 모든 주문 씨앗을 N×7919×3 만큼 옮김. 본편공급.py 가 앞 묶음에서 합격 못 한 조각을 다시 넣을 때 씀)
  아래는 이 프로그램이 스스로 요청\ 에 넣는다(사람이 넣지 않음)
  {"작업": "실행", "파일": "컷그리기요청", "인자": ["판정", "<묶음>", "첫장|1|2"]}
  python 컷그리기요청.py 자체검사                                                   ← 임시 폴더에서 가짜 뼈대 컷·가짜 그리기로 전 과정을 흉내(대표 폴더 안 건드림)

읽는 것(모두 대표 컴퓨터 D:\art_train 기준, 저장소 코드에서 확인한 자리)
  컷표   : 시사\s01L_시사_컷표.json (없으면 저장소 art\편집\ 같은 이름) — 차례는 공정우선순위.cut_order 와 똑같이(03-1 이 0번, 갈고리·오프닝은 맨 뒤)
  구성   : 도구\공정우선순위_구성.json — 그림(k03a…)마다 장소·배치 인물·얼굴·검수 대상
  검수표 : 점검\검수_s01L_컷별.json (있으면 구성 안 검수보다 우선) — 등급·대상(바꿀 층: 배경만·인물만·둘 다)
  뼈대 컷: 입체\뼈대시험\<장소>_<시간>\시험기록.json 의 「전체」.「컷」(뼈대시험 --전체 결과, 컷 id = <장소>_컷<그림>) 중 통과한 것,
           지도는 같은 폴더 전체\<컷id>_{셀,깊이8,윤곽,배우A,배우B,배우깊이8,배우윤곽}.png (set_build.post·rig_controls 가 씀)
  배경만 지도(있으면 먼저): 입체\세트\s01L_<장소>_<시간>\<컷id>_{셀,깊이8,윤곽}.png — 세트찍기의 덧붙인 컷 카메라(배우 인형 없이 찍힘)
  칠 결 참고: 기록\세트일괄\<묶음>\상태.json 의 채택 그림(없으면 결과\s01L_세트일괄*\완성\s01L_세트<장소><시간>-<장소>_<각도>-칠35.png)

규칙
  ① 그리기 3단계(옛 TV 애니 칸 단위): 기본 3칸에 한 장 · 눈에 띄는 움직임 2칸 · 번쩍임·충격·빠른 카메라 1칸.
     판정은 시사조립.decide_unit 을 그대로 부름(편집목록 효과 부품·카메라 속도·갈래). 컷마다 칸단위·까닭·층이 바뀌는 칸 수를 계획표와 주문에 적음.
  ② 배우 움직임은 그림 한 장을 층으로 나눠 움직임(눈입합성): 컷마다 새로 그리는 그림은 「배경 층 한 장」과(필요하면) 「배우 층 한 장」뿐.
     카메라 이동은 시사조립이 한 장 위에서, 눈·입은 눈입합성이 층을 바꿔 끼워 만든다. 칸단위만큼 그림을 더 그리지 않는다.
     배경 층: 배우 인형이 찍히지 않은 지도를 씀(세트찍기 컷 카메라 지도 → 뼈대 컷 원지도(블렌더가 인형 세우기 전에 찍음 — 그림결함검사.base_is_set_only 로
     확인되면 그대로 복사) → 셀에 인형이 찍혀 있을 때만 인형 자리를 지우고 둘레 색으로 메움 + 「세트찍기부터」 걸림).
     배우 층: 인형 깊이·인형 윤곽을 조건으로 흰 바탕에 그리고, 인형이 보이는 자리(배우A)로 오려 투명 층(<id>_층.png)을 만듦.
     두 층이 모두 이 도구에서 합격하면 합성 그림과 눈입합성 설정 초안(눈입\<그림>_설정.json, 없을 때만)을 씀.
     어느 층을 다시 그릴지는 검수 「대상」을 따름(배경만 → 배경 층만, 인물만 → 배우 층만, 둘 다·모름 → 둘 다).
  ③ 판정은 세트일괄과 같음: 같은카메라검사.background(선따름, 거리 6화소) ≥ 0.7(세트일괄.NEED·DIST 를 그대로 가져옴).
     첫 그리기는 배경 층 세기 0.35 한 장만, 미달일 때만 세기 0.5 로 한 번 다시(씨앗 바꿈). 배우 층은 색 밑그림이 없어 세기 대신
     윤곽·깊이 조건을 0.6·0.7 → 0.8·0.8 로 올려 한 번 다시. 그래도 미달이면 「미달」로 남기고 더 그리지 않음.
     결함(2026-12-01): 선따름 통과 장도 그림결함검사.check_order(메움 흔적·뭉갬·뜯김·세 번째 형체·인형 밖 덩어리)로 잼. 걸림 → 미달(다시 그리기).
     경계 → 눈 검수 요청서(기록\눈검수대기\<id>.json + 비교판)만 쓰고 층은 「눈검수대기」(다시 그리지 않고, 연속 미달에도 안 셈).
     결함검사 도구·합격선 「결함」이 없으면 선따름만으로 통과시키지 않고 층 「보류」 + 기록\공정_판단필요.json(감독요약 판단필요). 첫 장이면 멈춤.
     라마(2026-12-01, 합격선 결함.라마): 배경 층이 구멍·테두리 항목으로 걸리면 인형 자리만 라마로 메워(1050 → DML → CPU) 다시 재고, 풀리면 그 그림을 씀.
     요원이 <그림>_눈검수.json 에 답하고 요청서의 「답한뒤」(판정 <묶음> 눈 · 첫 장이면 판정 <묶음> 첫장)를 넣으면 반영. 답이 걸림이면 한 번 다시.
     첫 장은 합격선 결함.눈검수.첫장도 가 참이면 통과여도 눈 검수 한 번(참고, 흐름은 안 막음). 대기 층은 기록\컷그리기\눈검수대기층.json(24시간).
     작업방식 표준 2절: 첫 장(차례 첫 컷의 첫 층)만 먼저 그려 조건 적용·선따름을 잼 → 통과해야 나머지. 첫 장이 0.35 미달이면 0.5 한 번,
     그래도 미달이면 전체 보류. 판정 때 컷 차례로 같은 층 미달이 3장 이어지면 다시 그리기를 하지 않고 멈춤(원인부터 짚을 것).
  ③-2 걸음(2026-12-01 속도시험 채택): 배경 층 주문에만 「걸음」: 세트일괄.SET_STEPS(20). 배우 층(인물)은 넣지 않아 단계 걸음 28 그대로.
  ④ 컷표 차례(03-1 → 03-4 → … → 04-1 …). 주문서 안 차례도 같음(painter 는 주문서 차례대로 그림).
  ⑤ 이미 합격한 그림은 건너뜀: 컷 등급 「통과」·「조정」(공정우선순위와 같은 기준 — 다시 그리기·교체 예정만 그림),
     이 도구의 합격 장부(기록\컷그리기\합격장부.json)에 있는 층, 결과 파일이 이미 있는 주문(painter 가 건너뜀).
  ⑥ 공정 우선순위표와 충돌 없게: 차례·「다시 그릴 컷」 기준을 공정우선순위.py 에서 가져와 씀. 상비요청\ 에는 아무것도 넣지 않고,
     요청 이름에 「상비_」·「0_」을 쓰지 않음(상비 줄 옮기기는 요청\ 이 비어야 움직이므로 1화 컷 그리기가 늘 먼저).
     판정 요청은 「줄」을 선언하지 않아 그림 줄에서 그리기 뒤에 차례로 돎(그리기가 끝나기 전에 판정하지 않게).
  ⑦ 자동 이음·기다림(2026-12-01): 뼈대 기록이 아직 없는 장소(뼈대시험 --전체 전)·지도가 덜 생긴 컷은 「뼈대 기다림」 — 그릴 컷 0 으로 끝내지 않고
     그 장소의 뼈대시험 요청(첫 장이 합격했으면 --전체)을 넣고 기다림(기록\컷그리기\뼈대대기.json, 3번 넘으면 멈추고 알림).
     「시작 --이음」(뼈대시험 --전체 끝·공정표가 넣음)이 묶음 도중에 오면 지금.json 「다음시작」 목록에 적고, 묶음이 끝나면 다시 넣음.
     묶음이 끝나면 계획에 든 장면마다 기록\컷그리기\조각끝_<장면>.json(공정표 조립 단계의 준비됨)을 쓰고,
     합격 층이 있는 장면마다 시사조립 「조각 <장면>」 요청(계산 줄)을 넣음 — 같은 요청이 이미 있으면 안 넣음.
기록: <기록>\컷그리기\<묶음>\상태.json·계획.json · <기록>\컷그리기\<묶음>.json·.md · 컷그리기_최근.md · 실행 기록 <기록>\컷그리기.txt(2000줄)
      텔레그램은 보내지 않고 <기록>\알림대기\컷그리기_<묶음>.json 에 짧은 글과 「보낼때이후」(아침 8시 전이면 그날 08:00)만 남김.
창 없음: 자식 프로세스를 띄우지 않는다(파이썬 안에서만 계산). 잠금 <기록>\컷그리기.lock(띄운 프로세스가 죽었으면 죽은 잠금).
인증 키·비밀값은 다루지 않는다. 작가·작품·캐릭터 이름을 지시어에 쓰지 않는다.
"""
import glob, json, os, re, shutil, sys, time, zlib

HERE = os.path.dirname(os.path.abspath(__file__)); CODE = os.path.dirname(HERE)
sys.path.insert(0, HERE); sys.path.insert(1, CODE)

import 세트일괄 as SI          # 같은 판정 기준·잠금·알림 시각 규칙을 그대로 씀

EP = "s01L"
NEED, DIST = SI.NEED, SI.DIST  # 선따름 0.7 · 거리 6화소(세트일괄과 같은 값)
FIRST, RETRY = 0.35, 0.5        # 배경 층: 첫 그리기 세기 · 미달일 때만 다시 세기
ACT_CTRL = ((0.6, 0.7), (0.8, 0.8))   # 배우 층: (윤곽, 깊이) 조건 세기 — 첫 · 다시
SEED_BG, SEED_ACT, SEED_STEP = 52001, 53001, 7919   # 배경은 세트 주문과 같은 씨앗(같은 세트 칠 결), 다시는 씨앗을 바꿈
STREAK_STOP = 3                 # 같은 층 미달이 이만큼 이어지면 멈춤(작업방식 표준 2절)
BG_STEPS = SI.SET_STEPS         # 배경 층 걸음 수 — 값은 세트일괄.SET_STEPS 한 곳(2026-12-01 속도시험: 28 → 20, 28% 빨라짐·선따름 1.0·색 차 0.9)
                                # 배우 층은 넣지 않음: 인물 주문이라 painter 가 얼굴 고침을 붙이고 걸음도 단계 값(28) 그대로(painter.order_steps)
LOCK_STALE = 6 * 3600
REDRAW_DEFAULT = ("다시 그리기", "교체 예정")
FLAT_STD = 4.0   # 배경 밑그림 밝기 표준편차가 이보다 작으면 민무늬(한 색 면)
WAIT_RIG = "뼈대 기다림"         # 뼈대 기록·지도가 아직 없음 → 그릴 컷 0 으로 끝내지 않고 뼈대시험을 넣고 기다림(2026-12-01)
EYE_WAIT_MAX = 24 * 3600        # 눈 검수 답을 이만큼 넘게 못 받은 층은 다음 묶음에서 다시 그림(요원이 멈춰도 공정이 서지 않게)
WAIT_MAX = 3                    # 같은 뼈대를 이만큼 기다려도 안 생기면 멈추고 알림(무한 반복 막기)
RIG_FILES = ("_셀.png", "_깊이8.png", "_윤곽.png", "_배우A.png", "_배우B.png", "_배우깊이8.png", "_배우윤곽.png")
FACE_PART = 6                   # set_rig_core.PID["얼굴"]
HAIR_PART = 7                   # set_rig_core.PID["머리카락"]
ARM_PART = (2, 3)               # set_rig_core.PID 「오른팔」·「왼팔」
# 컷 카메라 크기 → 세트일괄 여섯 각도 중 칠 결 참고로 가장 가까운 것
SIZE_TO_ANGLE = {"원경": "대원경", "대원경": "대원경", "전신": "전경", "끼워 넣기": "가까이", "무릎": "중간", "허리": "중간", "가슴": "가까이", "얼굴": "가까이"}
TILT_TO_ANGLE = {"내려보기": "부감", "올려보기": "낮은앙각"}
BG_WORDS = "Keep every object exactly where it is in the base image; only repaint it as hand-painted poster color with brush texture."
ACT_STYLE = "white background, simple background, retro artstyle, 1990s (style), cel animation, thick black outlines, flat color, round face, big round eyes"
FAR_STYLE = "small figure, distant, full body"   # 먼 인물 층 — art/인물/점경_명단.json 「공통_지시어」의 몸 크기 낱말
# 고침 2026-12-02(03-6): 배치(콘티) 자세 이름 → 배우 층 몸짓 낱말. 뼈대 그림에서 잰 팔 듦과 합쳐 씀(배치에 없던 자세도 뼈대가 말해 줌)
POSE_WORDS = {"두팔들기": "arms up, both arms raised above head", "만세": "arms up, both arms raised above head", "손흔들기": "waving, one arm raised",
              "앉기": "sitting", "걷기": "walking", "두손모으기": "hands together, own hands clasped", "엎드림": "lying on stomach", "달리기": "running"}
ARM_BUSY = ("hands in pockets", "arms at sides", "relaxed hands")   # 팔을 든 사람이면 인물 기본 지시어에서 이 낱말을 이 주문에서만 뺌(rang 「hands in pockets」)
CROWD_NEG = "crowd, background people, extra person, doll, mannequin, figurine"   # 배우 층 인원 밖 사람 막기(빼는말_추가)

try:
    import 공정우선순위 as PR
    cut_order, REDRAW = PR.cut_order, tuple(PR.REDRAW)
except Exception:   # 우선순위 도구가 없을 때도 같은 규칙(공정우선순위.cut_order 사본)
    PR = None; REDRAW = REDRAW_DEFAULT

    def cut_order(cuts):
        cs = [c for c in cuts if c.get("그림")]
        last_op = max([i for i, c in enumerate(cs) if c.get("갈래") == "오프닝"], default=-1)
        return cs[last_op + 1:] + cs[:last_op + 1]


# ───────────────────────── 바탕 ─────────────────────────
_load, _dump, _arg, now = SI._load, SI._dump, SI._arg, SI.now


def art(): return SI.art()


def P():
    a = art(); rec = os.path.join(a, "기록")
    return {"art": a, "요청": os.path.join(a, "요청"), "보류": os.path.join(a, "보류"), "결과": os.path.join(a, "결과"),
            "주문": os.path.join(a, "주문"), "입체": os.path.join(a, "입체"), "뼈대": os.path.join(a, "입체", "뼈대시험"),
            "판": os.path.join(a, "입체", "컷그리기"), "세트": os.path.join(a, "세트"), "눈입": os.path.join(a, "눈입"),
            "기록": rec, "일": os.path.join(rec, "컷그리기"), "글": os.path.join(rec, "컷그리기.txt"),
            "잠금": os.path.join(rec, "컷그리기.lock"), "지금": os.path.join(rec, "컷그리기", "지금.json"),
            "장부": os.path.join(rec, "컷그리기", "합격장부.json"), "알림": os.path.join(rec, "알림대기"),
            "눈대기": os.path.join(rec, "컷그리기", "눈검수대기층.json")}


def log(msg):
    p = P()["글"]
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "a", encoding="utf-8") as f: f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
        if os.path.getsize(p) > 400_000:
            with open(p, encoding="utf-8") as f: ls = f.readlines()
            with open(p, "w", encoding="utf-8") as f: f.writelines(ls[-2000:])
    except Exception: pass
    try: print(msg, flush=True)
    except Exception: pass


def rel(p):
    """대표 폴더 안 경로 → painter 가 읽는 「/」 상대 경로."""
    return os.path.relpath(p, P()["art"]).replace(os.sep, "/")


class Lock(SI.Lock):
    def __init__(self): self.p = P()["잠금"]


Busy = SI.Busy


def put_requests(items):
    r"""요청\ 에 차례대로(수정 시각을 1초씩 벌림 · 임시 이름 → 바꿔 달기). 이름에 「상비_」·「0_」 금지(상비 줄과 섞이지 않게)."""
    rq = P()["요청"]; os.makedirs(rq, exist_ok=True); t = time.time(); out = []
    for i, (name, body) in enumerate(items):
        assert not name.startswith(("상비_", "0_")), name
        p = os.path.join(rq, name + ".json"); tmp = p + ".쓰는중"
        with open(tmp, "w", encoding="utf-8") as f: json.dump(body, f, ensure_ascii=False)
        os.replace(tmp, p); os.utime(p, (t + i, t + i)); out.append(name)
    log("요청 넣음: " + ", ".join(out))
    return out


def pending_requests():
    r"""기다리는 요청(요청\*.json)과 도는 요청(진행중.json · 줄\*.json 의 「요청」) → [(이름, 본문)]."""
    rq = P()["요청"]; out = []
    for f in sorted(glob.glob(os.path.join(rq, "*.json"))):
        j = _load(f, {}) or {}
        if isinstance(j, dict) and j.get("작업"): out.append((os.path.basename(f)[:-5], j))
    for f in [os.path.join(rq, "진행중.json")] + sorted(glob.glob(os.path.join(rq, "줄", "*.json"))):
        rec = _load(f, {}) or {}
        if isinstance(rec, dict) and isinstance(rec.get("요청"), dict): out.append((rec.get("이름") or "", rec["요청"]))
    return out


def put_unique(name, body):
    """같은 작업·파일·인자의 요청이 기다리거나 도는 중이면 넣지 않음(자동 이음이 같은 요청을 겹쳐 넣지 않게)."""
    for n, j in pending_requests():
        if j.get("작업") == body.get("작업") and j.get("파일") == body.get("파일") and list(j.get("인자") or []) == list(body.get("인자") or []):
            log(f"같은 요청이 이미 있음({n}) — 안 넣음"); return None
    return put_requests([(name, body)])[0]


def piece_body(scene):
    """시사조립 조각 조립 요청(계산 줄 — 그림 줄의 그리기를 막지 않음). 시사조립.piece_request 와 같은 꼴."""
    return {"작업": "실행", "파일": "시사조립", "인자": ["조각", scene], "줄": "계산", "메모리MB": 4000, "3060MB": 1}


def rig_kick(waiting, ep):
    r"""뼈대를 기다리는 장소마다 뼈대시험 요청이 없으면 넣음 — 첫 장이 이미 합격했으면 --전체, 아니면 첫 장(뼈대시험이 끝나면 스스로 다음을 넣음)."""
    out = []
    for place in sorted({r["장소"] for r in waiting if r.get("장소")}):
        if any(j.get("파일") == "뼈대시험" and ((j.get("인자") or ["식탁"])[0] == place) for _, j in pending_requests()):
            out.append(f"{place}: 뼈대시험 요청이 이미 있음"); continue
        dirs = sorted(glob.glob(os.path.join(P()["뼈대"], f"{place}_*")), key=os.path.getmtime)
        if dirs: t = os.path.basename(dirs[-1])[len(place) + 1:]
        else: t = ((_load(os.path.join(P()["세트"], f"{ep}_{place}.json"), {}) or {}).get("시간대") or ["낮"])[0]
        first_ok = (_load(os.path.join(P()["뼈대"], f"{place}_{t}", "뼈대", "합격판정.json"), {}) or {}).get("통과")
        args = [place, t] + (["--전체"] if first_ok else [])
        n = put_unique(f"9_뼈대{'전체' if first_ok else '첫장'}_{place}_{t}", {"작업": "실행", "파일": "뼈대시험", "인자": args})
        out.append(f"{place}_{t}: " + ("뼈대시험 " + " ".join(args) if n else "같은 요청 있음"))
    return out


# ───────────────────────── 읽기 ─────────────────────────
def cuts_path(ep):
    a = art(); p = os.path.join(a, "시사", f"{ep}_시사_컷표.json")
    if os.path.exists(p): return p
    if PR is not None:
        q = PR.default_cuts(a)
        if os.path.exists(q): return q
    for q in (os.path.join(HERE, "..", "..", "..", "art", "편집", f"{ep}_시사_컷표.json"), os.path.join(HERE, f"{ep}_시사_컷표.json")):
        if os.path.exists(q): return os.path.abspath(q)
    return p


def guseong():
    p = os.environ.get("JJ_컷그리기_구성") or (PR.GUSEONG if PR is not None else os.path.join(HERE, "공정우선순위_구성.json"))
    return _load(p, {}) or {}, p


def review(ep):
    r"""검수표 → {그림: {"등급", "대상"}} (대표 폴더 점검\ 우선, 없으면 빈 것)."""
    d = _load(os.path.join(art(), "점검", f"검수_{ep}_컷별.json"), {}) or {}
    return {k: {"등급": v.get("등급"), "대상": v.get("대상"), "최종검수때": v.get("최종검수때")} for k, v in (d.get("컷") or {}).items()}


def place_of(pic, G, ep):
    g = (G.get("그림") or {}).get(pic) or {}
    if g.get("장소"): return g["장소"]
    for p in sorted(glob.glob(os.path.join(P()["세트"], f"{ep}_*.json"))):
        S = _load(p, {}) or {}
        if pic in (S.get("컷카메라") or {}): return os.path.basename(p)[len(ep) + 1:-5]
    return None


def cam_of(place, pic, ep):
    S = _load(os.path.join(P()["세트"], f"{ep}_{place}.json"), {}) or {}
    return (S.get("컷카메라") or {}).get(pic) or {}


BG_FILES = ("_셀.png", "_깊이8.png", "_윤곽.png")   # 배경 층만 그릴 때 필요한 지도


def find_rig(place, pic, want=None, ep=None):
    """합격한 뼈대 컷 → ({장소, 시간, 폴더, cid}, None) 또는 (None, 까닭).
    고침 2026-12-02(1화가 하루 종일 한 장도 못 나간 뿌리): 배경 층만 다시 그리는 컷(want == ["배경"])은 배우 쪽 검사(뼈 색·배우 지도·조종 세트)로
    불합격한 뼈대 컷이어도 배경 지도(셀·깊이8·윤곽)가 있으면 그린다 — 사람이 없는 컷(외벽 확대·난간·소품)은 배우 지도가 없는 게 정상인데
    「뼈대 컷 불합격」으로 영영 건너뛰었다. 배경 지도조차 없으면 불합격으로 끝내지 않고 「뼈대 기다림」(뼈대시험 --전체를 다시 넣음)."""
    cid = f"{place}_컷{pic}"; cands = []
    for d in sorted(glob.glob(os.path.join(P()["뼈대"], f"{place}_*"))):
        rp = os.path.join(d, "시험기록.json"); rec = _load(rp, {}) or {}
        row = next((r for r in ((rec.get("전체") or {}).get("컷") or []) if r.get("컷") == cid), None)
        if row is None: continue
        cands.append((bool(row.get("통과")), os.path.getmtime(rp), os.path.basename(d)[len(place) + 1:], d, row))
    if not cands:
        if not any((_load(os.path.join(d, "시험기록.json"), {}) or {}).get("전체") for d in glob.glob(os.path.join(P()["뼈대"], f"{place}_*"))):
            return None, WAIT_RIG + f"({place} 뼈대시험 --전체 기록이 아직 없음)"   # 고침 2026-12-01: 기록이 생기면 다시 시작(그릴 컷 0 으로 끝내지 않음)
        return None, "뼈대 컷 없음(뼈대시험 --전체 기록에 이 컷이 없음)"
    ok = [c for c in cands if c[0]]
    if not ok:
        _, _, t, d, r = max(cands, key=lambda c: c[1])
        if want and set(want) == {"배경"}:
            folder = os.path.join(d, "전체")
            sd = os.path.join(P()["입체"], "세트", f"{ep}_{place}_{t}", cid) if ep else None
            if all(os.path.exists(os.path.join(folder, cid + s)) for s in BG_FILES) or (sd and all(os.path.exists(sd + s) for s in BG_FILES)):
                return {"장소": place, "시간": t, "폴더": folder, "cid": cid, "행": r, "배경만": True}, None
            return None, WAIT_RIG + f"(배경 지도 없음 — {place} {t} 뼈대시험 --전체 다시)"
        return None, "뼈대 컷 불합격: " + "; ".join(str(x) for x in (r.get("실패") or [])[:2])
    _, _, t, d, _ = max(ok, key=lambda c: c[1]); folder = os.path.join(d, "전체")
    miss = [s for s in RIG_FILES if not os.path.exists(os.path.join(folder, cid + s))]
    if miss: return None, WAIT_RIG + "(뼈대 컷 지도 없음: " + " ".join(miss) + ")"
    row = next((c[4] for c in ok if c[3] == d), {}) or {}
    return {"장소": place, "시간": t, "폴더": folder, "cid": cid, "행": row}, None


def must_people(SB, must_see, cast=(), names=None):
    """카메라 「보는대상」 중 사람만(한 이름으로 맞춰, 차례대로·겹침 없이). 고침 2026-12-02(긴급 A1_03 부동산앞 k03c):
    「보는대상」에는 사람 말고 소품(계약서·휴대폰)·좌표([x, y, z])도 온다 — set_build.cast_census 는 그것까지 「안 보이는 사람」으로 세어
    끼워 넣기 컷이 「인형 수 2 ≠ 콘티 2 — 안 보이는 보는대상: 계약서」로 불합격했다(그리기 쪽은 「배우걸림」으로 배우 층을 뺌).
    사람 = 그 컷 콘티 인물 · 찍힌 인형 이름 · set_build.SAME 의 이름 · 뼈대 맵핑표 「키」.「인물별」. 「누구.부위」는 「누구」. (도구\뼈대시험.py 에 같은 함수)"""
    known = {SB.same_who(x) for x in cast or []} | {SB.same_who(x) for x in (names or {}).values() if x} | set(SB.SAME) | set(SB.SAME.values())
    try:
        import set_rig_core as _RC
        known |= {SB.same_who(x) for x in ((_RC.load_map()[0].get("키") or {}).get("인물별") or {})}
    except Exception: pass
    out = []
    for x in must_see or []:
        if not isinstance(x, str): continue
        w = SB.same_who(x.split(".")[0])
        if w in known and w not in out: out.append(w)
    return out


def cut_cast(ep, place, pic, row=None, fallback=None):
    r"""고침 2026-12-02(03-6): 컷의 콘티 인물 — 배치_동작\<화>_<장소>.json 그 컷 → 뼈대 기록 행 「콘티인물」 → 구성 「배치인물」 차례.
    → {"이름": [...], "자세": {이름: 자세}, "보는대상": [...], "출처": …} 또는 None(콘티를 모름 — 대조 없이 예전대로)."""
    act = _load(os.path.join(P()["art"], "배치_동작", f"{ep}_{place}.json"), {}) or {}
    s = next((x for x in act.get("장") or [] if x.get("id") == pic), None)
    if s and s.get("인물"):
        return {"이름": [p.get("누구") for p in s["인물"] if p.get("누구")], "자세": {p.get("누구"): p.get("자세") for p in s["인물"]},
                "보는대상": list((s.get("카메라") or {}).get("보는대상") or []), "출처": f"배치_동작 {ep}_{place} {pic}"}
    if row and row.get("콘티인물"): return {"이름": list(row["콘티인물"]), "자세": {}, "보는대상": [], "출처": "뼈대 기록 콘티인물"}
    if fallback: return {"이름": list(fallback), "자세": {}, "보는대상": [], "출처": "구성 배치인물"}
    return None


def load_fx():
    try:
        import 시사조립 as SJ
        if hasattr(SJ, "set_art"): SJ.ART = art()
        return SJ.load_edit(), SJ.decide_unit
    except Exception as e:
        log(f"시사조립을 못 불러옴 — 칸단위를 갈래·카메라로만 정함 ({type(e).__name__} {str(e)[:80]})"); return None, _decide_unit_copy


def _decide_unit_copy(c, fx, force=None):
    """시사조립.decide_unit 사본(시사조립을 못 불러올 때만)."""
    cam = c.get("카메라") or {"종류": "고정"}; k = cam.get("종류", "고정")
    sp = 0.0
    if k == "밀기": sp = abs(cam.get("s1", 1.0) - cam.get("s0", 1.0))
    elif k == "훑기": p0, p1 = cam["path"]; sp = (abs(p1[0] - p0[0]) + abs(p1[1] - p0[1])) * max(0.0, 1.0 - 1.0 / max(float(cam.get("s", 1.06) or 1.06), 1e-6))   # 실제 이동량(2026-12-02, 시사조립.cam_speed 와 같게)
    sp /= max(0.5, c["길이초"])
    if fx is None and c.get("갈래") == "개그터짐": return 1, "갈래 개그터짐(편집목록 없음)"
    if k != "고정" and (cam.get("kind") == "단계" or sp >= 0.08): return 1, f"빠른 카메라 {cam.get('kind') or k} 속도 {sp:.3f}"
    if k != "고정": return 2, f"카메라 {k} 속도 {sp:.3f}"
    if c.get("갈래") in ("감정", "반응"): return 2, f"갈래 {c['갈래']}(표정)"
    return 3, "정지·일반"


# ───────────────────────── 계획 ─────────────────────────
def plan(ep, a):
    """컷표 차례 → 컷별 계획 [{컷, 그림, …, 층: [배경|배우], 건너뜀}]."""
    cp = cuts_path(ep); ct = _load(cp)
    if not isinstance(ct, dict) or not ct.get("컷"): raise RuntimeError(f"컷표를 읽을 수 없음: {cp}")
    G, gp = guseong(); RV = review(ep); fx_all, decide = load_fx()
    order = cut_order(ct["컷"]); ids = [c["컷"] for c in order]
    s0, s1 = _arg(a, "--컷"), _arg(a, "--끝컷")
    i0 = ids.index(s0) if s0 in ids else 0
    i1 = ids.index(s1) if s1 in ids else len(ids) - 1
    if s0 and s0 not in ids: log(f"--컷 {s0} 이 컷표에 없음 — 첫 컷부터")
    redo = REDRAW + (("조정",) if "--조정도" in a else ())
    book = _load(P()["장부"], {}) or {}
    eyes = {k: v for k, v in (_load(P()["눈대기"], {}) or {}).items() if time.time() - float(v.get("초") or 0) < EYE_WAIT_MAX}
    rows = []
    for i, c in enumerate(order[i0:i1 + 1], start=i0):
        pic = c["그림"]; g = (G.get("그림") or {}).get(pic) or {}
        rv = RV.get(pic) or g.get("검수") or {}
        grade = rv.get("등급") or c.get("등급"); tgt = rv.get("대상") or "모름"
        fx = fx_all.get(c["컷"]) if fx_all is not None else None
        unit, why = decide(c, fx)
        frames = int(round(float(c["길이초"]) * 24))
        r = {"차례": i, "컷": c["컷"], "그림": pic, "갈래": c.get("갈래"), "등급": grade, "대상": tgt, "길이초": c["길이초"],
             "카메라": (c.get("카메라") or {}).get("종류", "고정"), "칸단위": unit, "칸단위까닭": why, "영상칸": frames,
             "층바뀜칸": -(-frames // unit), "그릴장수": 0, "층": [], "건너뜀": None, "얼굴": g.get("얼굴") or [], "배치인물": g.get("배치인물") or []}
        rows.append(r)
        if grade not in redo:
            r["건너뜀"] = f"이미 합격·조정(등급 {grade}) — 다시 그릴 컷 아님"; continue
        want = (["배경"] if tgt in ("배경만", "둘 다", "모름") else []) + (["배우"] if tgt in ("인물만", "둘 다", "모름") else [])
        if not want: r["건너뜀"] = f"검수 대상 「{tgt}」 — 그릴 층 없음"; continue
        done = [L for L in want if f"{pic}|{L}" in book and os.path.exists(book[f"{pic}|{L}"].get("그림", ""))]
        # 고침 2026-12-02(최종 검수 돌림): 최종 검수가 걸어 돌려보낸 컷은 그 뒤에 새로 그린 층만 합격으로 침(옛 장부 층은 다시 그림)
        fk = rv.get("최종검수때")
        if fk:
            try: t0 = time.mktime(time.strptime(fk, "%Y-%m-%d %H:%M:%S"))
            except Exception: t0 = 0
            done = [L for L in done if os.path.getmtime(book[f"{pic}|{L}"]["그림"]) > t0]
        want = [L for L in want if L not in done]
        r["이미합격층"] = done
        if not want: r["건너뜀"] = "이미 합격(이 도구의 합격 장부: " + "·".join(done) + ")"; continue
        ew = [L for L in want if f"{pic}|{L}" in eyes]   # 다른 묶음에서 눈 검수 답을 기다리는 층은 다시 그리지 않음(답이 오면 그 묶음이 처리)
        want = [L for L in want if L not in ew]
        if ew: r["눈검수대기층"] = ew
        if not want: r["건너뜀"] = "눈 검수 답 기다림(묶음 " + "·".join(sorted({eyes[f'{pic}|{L}']['묶음'] for L in ew})) + ")"; continue
        place = place_of(pic, G, ep); r["장소"] = place
        if not place: r["건너뜀"] = "장소 모름(구성·세트 컷카메라에 없음)"; continue
        rig, err = find_rig(place, pic, want, ep)
        if err and "배우" in want and "배경" in want and not r["배치인물"] and not r["얼굴"]:
            # 고침 2026-12-02(13-2): 구성에 인물이 없는 컷(소품·정경)은 배우 층이 없다 — 대상이 「둘 다·모름」이어도 배경만 그림(배우 뼈대 불합격에 막히지 않게)
            rig2, err2 = find_rig(place, pic, ["배경"], ep)
            if not err2 or err2.startswith(WAIT_RIG): rig, err, want = rig2, err2, ["배경"]; r["배우층뺌"] = "구성에 인물 없음"
        elif err and want == ["배우"] and done and not r["배치인물"] and not r["얼굴"]:
            # 고침 2026-12-02(13-2 두 번째): 배경이 합격한 뒤 남은 「배우」 층 — 인물 없는 컷에는 배우 층이 없으니 끝난 컷
            r["배우층뺌"] = "구성에 인물 없음"; r["건너뜀"] = "이미 합격(이 도구의 합격 장부: " + "·".join(done) + " · 배우 층 없음 — 구성에 인물 없음)"; continue
        if err:
            r["건너뜀"] = err; r["앞공정"] = f"뼈대시험 {place} <시간> 첫 장 → --전체"
            if err.startswith(WAIT_RIG): r["뼈대대기"] = True
            continue
        if rig.get("배경만"): r["배경만뼈대"] = True
        r.update(시간=rig["시간"], 뼈대=rig["폴더"], cid=rig["cid"], 층=want, 그릴장수=len(want))
        r["콘티"] = cut_cast(ep, place, pic, rig.get("행"), r.get("배치인물"))
        if tgt == "배경만": r["합성"] = "기존 인물 층 + 새 배경 층(합성은 시사조립·조정 몫)"
        elif tgt == "인물만": r["합성"] = "새 배우 층 + 기존 배경(합성은 시사조립·조정 몫)"
    pull_ahead(rows)
    return rows, {"컷표": cp, "구성": gp, "편집목록": fx_all is not None}


def pull_ahead(rows):
    """컷 순서(2026-12-02, 03 조각보다 10-1 이 먼저 그려진 일 뒤): 컷표 순서(03 → 04 → …)를 지키되, 앞 컷이 뼈대를 기다리는 동안에만
    그 뒤의 「그릴 수 있는 첫 조각」 하나를 당겨 그린다. 그 뒤 조각의 컷은 「미룸」 — 이 묶음이 끝나면 다시 시작하고(cmd_start 「다음시작」),
    그때 앞 조각의 뼈대가 준비됐으면 컷표 순서대로 앞 조각이 먼저 그려진다(조각 경계에서 새치기)."""
    wait = next((r["차례"] for r in rows if r.get("뼈대대기")), None)
    if wait is None: return rows
    scene = lambda r: str(r["컷"]).split("-")[0]
    w_scene = scene(next(r for r in rows if r["차례"] == wait))
    ready = [r for r in rows if r["차례"] > wait and not r["건너뜀"] and r.get("층")]
    # 기다리는 조각 안에 그릴 수 있는 컷이 있으면 그것만(다른 조각은 안 당김), 없으면 뒤 조각 하나만 당김
    pulled = None if any(scene(r) == w_scene for r in ready) else next((scene(r) for r in ready), None)
    for r in ready:
        if scene(r) in (w_scene, pulled): continue
        r["건너뜀"] = f"미룸: 앞 조각 {w_scene} 이 뼈대를 기다리는 동안 조각 {pulled} 만 당겨 그림 — 다음 묶음에서 컷표 순서대로"
        r["미룸"] = True; r["층"] = []; r["그릴장수"] = 0
    return rows


def write_plan(rows, meta, path_base):
    _dump(path_base + ".json", {"만든때": now(), **meta, "컷": rows})
    L = ["# 컷 그리기 계획", "", f"컷표 {meta['컷표']}", "",
         "칸단위 = 그림 3단계 규칙(3칸 기본 · 2칸 눈에 띄는 움직임 · 1칸 번쩍임·충격·빠른 카메라). 새로 그리는 그림은 층마다 한 장, 움직임은 층으로.", "",
         "| 차례 | 컷 | 그림 | 갈래 | 등급 | 대상 | 칸단위 | 층 바뀜 칸 | 그릴 층 | 건너뜀·까닭 |", "|---:|---|---|---|---|---|---:|---:|---|---|"]
    for r in rows:
        L.append(f"| {r['차례']} | {r['컷']} | {r['그림']} | {r['갈래']} | {r['등급']} | {r['대상']} | {r['칸단위']} | {r['층바뀜칸']} | "
                 f"{'·'.join(r['층']) or '-'} | {(r['건너뜀'] or r['칸단위까닭']).replace('|', '/')} |")
    with open(path_base + ".md", "w", encoding="utf-8") as f: f.write("\n".join(L) + "\n")


# ───────────────────────── 지도 준비(넘기기 전 검사) ─────────────────────────
def _img(p, mode=None):
    import numpy as np
    from PIL import Image
    im = Image.open(p); return np.asarray(im.convert(mode) if mode else im)


def _save(a, p):
    from PIL import Image
    os.makedirs(os.path.dirname(p), exist_ok=True); Image.fromarray(a).save(p)


def _grow(m, n):
    m = m.copy()
    for _ in range(n):
        g = m.copy(); g[1:, :] |= m[:-1, :]; g[:-1, :] |= m[1:, :]; g[:, 1:] |= m[:, :-1]; g[:, :-1] |= m[:, 1:]; m = g
    return m


def fill_holes(arr, mask, k=4):
    """mask 자리를 둘레 색으로 메움(작게 줄여 바깥에서 안으로 번지게 채운 뒤 키워서 붙임). 배우 인형 뒤 배경 밑그림용."""
    import numpy as np
    from PIL import Image
    a = arr.astype(np.float32); two = a.ndim == 2
    if two: a = a[..., None]
    if not mask.any(): return arr
    H, W = mask.shape; h, w = max(1, H // k), max(1, W // k)
    sm = np.asarray(Image.fromarray(mask.astype(np.uint8) * 255).resize((w, h), Image.BOX)) > 0
    sa = np.stack([np.asarray(Image.fromarray(a[..., c].astype(np.uint8)).resize((w, h), Image.BOX)).astype(np.float32) for c in range(a.shape[2])], -1)
    known = ~sm
    if not known.any(): return arr
    for _ in range(h + w):
        if known.all(): break
        acc = np.zeros_like(sa); cnt = np.zeros((h, w), np.float32)
        for sl_dst, sl_src in (((slice(1, None), slice(None)), (slice(None, -1), slice(None))), ((slice(None, -1), slice(None)), (slice(1, None), slice(None))),
                               ((slice(None), slice(1, None)), (slice(None), slice(None, -1))), ((slice(None), slice(None, -1)), (slice(None), slice(1, None)))):
            kk = known[sl_src].astype(np.float32); acc[sl_dst] += sa[sl_src] * kk[..., None]; cnt[sl_dst] += kk
        new = (~known) & (cnt > 0)
        sa[new] = acc[new] / cnt[new][:, None]; known |= new
    big = np.stack([np.asarray(Image.fromarray(np.clip(sa[..., c], 0, 255).astype(np.uint8)).resize((W, H), Image.BILINEAR)) for c in range(sa.shape[2])], -1).astype(np.float32)
    out = np.where(mask[..., None], big, a)
    out = np.clip(out, 0, 255).astype(np.uint8)
    return out[..., 0] if two else out


def _df():
    """그림결함검사(이미 합쳐진 도구) — 없으면 None(결함 검사를 건너뛰고 선따름만, 기록에 남김)."""
    try:
        import 그림결함검사 as DF
        return DF
    except Exception as e:
        log(f"그림결함검사 못 부름 {type(e).__name__} {e} — 선따름만 씀"); return None


def _lama():
    """라마메우기(합격선 결함.라마 로 켬) — 없거나 못 부르면 None(예전 둘레 색 메우기·다시 그리기 그대로)."""
    try:
        import 라마메우기 as LM
        return LM
    except Exception as e:
        log(f"라마메우기 못 부름 {type(e).__name__} {e} — 예전 메우기"); return None


def _set_only(pre):
    """뼈대 컷 셀이 인형 없는 세트인가(그림결함검사.base_is_set_only). 못 재면 세트만 거짓 → 기존 메우기 갈래."""
    DF = _df()
    if DF is None: return {"세트만": False, "못잼": "그림결함검사 없음"}
    try: return DF.base_is_set_only(pre)
    except Exception as e: return {"세트만": False, "못잼": f"{type(e).__name__} {e}"[:120]}


def prep(rig, ep):
    r"""뼈대 컷 → 배경 층·배우 층 조건 지도(입체\컷그리기\<화>_<장소>_<시간>\). 반환 정보 + 걸림."""
    import numpy as np
    place, t, src, cid = rig["장소"], rig["시간"], rig["폴더"], rig["cid"]
    out = os.path.join(P()["판"], f"{ep}_{place}_{t}"); os.makedirs(out, exist_ok=True)
    pre = os.path.join(src, cid); sb, sa = f"{cid}_배경", f"{cid}_배우"
    sd = os.path.join(P()["입체"], "세트", f"{ep}_{place}_{t}", cid)
    bg_only = bool(rig.get("배경만")); Ap = pre + "_배우A.png"
    if bg_only and not os.path.exists(Ap):   # 사람 없는 컷 — 배우 지도가 없는 게 정상(2026-12-02)
        A = np.zeros_like(_img((sd if os.path.exists(sd + "_셀.png") else pre) + "_셀.png", "RGB"))
    else: A = _img(Ap, "RGB")
    vis = (A[..., 0].astype(int) - 1) >= 0
    H, W = vis.shape; info = {"폴더": out, "배경": sb, "배우": sa, "크기": [W, H], "걸림": []}
    # 배경 층: 배우 없는 세트 컷 지도가 있으면 그것, 없으면 인형 자리를 지움
    if all(os.path.exists(sd + s) for s in ("_셀.png", "_깊이8.png", "_윤곽.png")):
        for s in ("_셀.png", "_깊이8.png", "_윤곽.png"): shutil.copyfile(sd + s, os.path.join(out, sb + s))
        info["배경출처"] = "세트찍기 컷 카메라(배우 없음)"; info["지운비율"] = 0.0
    elif (chk := _set_only(pre)).get("세트만"):
        # 2026-12-01 결함 처방 ①: set_blender 는 색·깊이·식별을 먼저 찍고 doll_passes 에서 인형을 세웠다 지움 → 뼈대 컷 원지도가 이미 「배우 없는 세트」.
        # 예전엔 여기서 멀쩡한 건물·가로수를 지우고 둘레 색으로 메워 03-4·03-5 메움 흔적·뭉갬이 생겼다(뿌리). 그림으로 확인되면 그대로 복사.
        for s in ("_셀.png", "_깊이8.png", "_윤곽.png"): shutil.copyfile(pre + s, os.path.join(out, sb + s))
        info["배경출처"] = "뼈대 컷 지도(블렌더가 인형 세우기 전에 찍음 — 인형 없음)"; info["지운비율"] = 0.0; info["밑그림확인"] = chk
    else:
        info["밑그림확인"] = chk
        info["걸림"].append(f"셀에 인형이 찍혀 있을 수 있음({chk.get('판정') or chk.get('못잼')}) — 세트찍기 {place} {t} --그리기끔 으로 컷 카메라 지도부터")
        hole = _grow(vis, 3)
        # 2026-12-01 라마 메우기: 셀에 인형이 찍힌 이 갈래에서만 둘레 색 대신 결·선을 이어 메움(1050 → DML → CPU). 꺼져 있거나 실패하면 예전 둘레 색.
        LM = _lama(); lam = None
        if LM is not None and LM.enabled("밑그림메우기"):
            import tempfile
            td = tempfile.mkdtemp(prefix="컷메움_"); hp = os.path.join(td, "가림.png"); _save((hole * 255).astype(np.uint8), hp)
            try: lam = LM.fill_file(pre + "_셀.png", hp, os.path.join(out, sb + "_셀.png"), "밑그림메우기", grow_n=0)
            except Exception as ex: lam = {"됨": False, "까닭": f"{type(ex).__name__} {ex}"[:160]}
            shutil.rmtree(td, ignore_errors=True)
            info["라마"] = {k: lam.get(k) for k in ("됨", "장치", "초", "까닭", "물러남") if lam.get(k) is not None}
        if not (lam and lam.get("됨")):
            _save(fill_holes(_img(pre + "_셀.png", "RGB"), hole), os.path.join(out, sb + "_셀.png"))
        _save(fill_holes(_img(pre + "_깊이8.png", "RGB"), hole), os.path.join(out, sb + "_깊이8.png"))   # 깊이는 매끈해도 됨 — 둘레 값
        e = _img(pre + "_윤곽.png", "L").copy(); e[_grow(hole, 2)] = 0; _save(e, os.path.join(out, sb + "_윤곽.png"))
        info["배경출처"] = ("뼈대 컷 지도에서 인형 자리를 라마로 메움(" + str(lam.get("장치")) + ")") if lam and lam.get("됨") else \
            "뼈대 컷 지도에서 인형 자리를 지우고 둘레 색으로 메움"
        info["지운비율"] = round(float(hole.mean()), 4)
        if info["지운비율"] > 0.6: info["걸림"].append(f"인형이 화면의 {round(info['지운비율'] * 100)}% — 배경 밑그림 대부분이 메운 색(배우 층이 덮음)")
    e = _img(os.path.join(out, sb + "_윤곽.png"), "L") > 0; info["배경선비율"] = round(float(e.mean()), 4)
    try: info["셀표준편차"] = round(float(_img(os.path.join(out, sb + "_셀.png"), "L").astype(float).std()), 2)
    except Exception: info["셀표준편차"] = None
    if info["배경선비율"] > 0.35: info["걸림"].append(f"배경 윤곽 선 화소 {info['배경선비율']} > 0.35(소음 의심)")
    if info["배경선비율"] < 0.002: info["걸림"].append("배경 윤곽 선이 거의 없음 — 선따름을 잴 수 없음")
    if bg_only:   # 배경 층만 — 배우 지도는 건드리지 않음(불합격·없음일 수 있음)
        info.update(인형비율=0.0, 사람=[], 얼굴상자={}, 배경만뼈대=True); return info
    # 배우 층 — 고침 2026-12-02(03-6): 콘티 인물과 대조해 콘티 밖 인형은 조건 그림에서 빼고, 먼 콘티 인물은 「먼배우」 층으로 가름
    act_layers(pre, out, sa, A, rig.get("콘티"), info)
    # 얼굴 상자(사람마다) — 눈입합성 설정 초안용
    who, part = A[..., 0].astype(int) - 1, A[..., 1].astype(int) - 1; faces = {}
    for pn in sorted(set(np.unique(who[who >= 0]).tolist())):
        if info.get("배우번호") is not None and pn + 1 not in info["배우번호"]: continue
        ys, xs = np.nonzero((who == pn) & (part == FACE_PART))
        if len(ys) > 30: faces[int(pn)] = [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())]
    info["얼굴상자"] = faces
    if info.get("사람") is None:
        mj = _load(pre + "_배우뼈대.json", {}) or {}
        info["사람"] = [str(m.get("누구")) for m in (mj.get("사람") or [])]
    return info


def _far_ratio():
    DF = _df()
    try: L = (DF.limits()[0] or {}) if DF is not None else {}
    except Exception: L = {}
    v = (L.get("먼인물") or {}).get("키비")
    return float(v) if v else None


def arm_words(B, v):
    """뼈대 인형만 찍은 부위 그림(배우B: R = 사람+1, G = 부위+1)에서 사람 v 의 팔이 머리 꼭대기보다 높은지 → 든 팔 수(0·1·2)."""
    import numpy as np
    R, G = B[..., 0].astype(int), B[..., 1].astype(int) - 1; me = R == v
    head = me & ((G == FACE_PART) | (G == HAIR_PART))
    if not head.any(): return 0
    top = int(np.nonzero(head)[0].min()); up = 0
    for part in ARM_PART:
        am = me & (G == part)
        if int(am.sum()) >= 20 and int(np.nonzero(am)[0].min()) < top: up += 1
    return up


def pose_say(name, pose, up):
    """배치 자세 + 뼈대에서 잰 팔 → (몸짓 낱말 목록, 인물 지시어에서 뺄 낱말 목록)."""
    key = pose.get("동작") if isinstance(pose, dict) else pose
    words = [POSE_WORDS[key]] if key in POSE_WORDS else []
    if up >= 2 and not any("arms up" in w for w in words): words.append(POSE_WORDS["두팔들기"])
    elif up == 1 and not any("raised" in w for w in words): words.append("one arm raised")
    drop = list(ARM_BUSY) if (up or any(("raised" in w or "waving" in w or "arms up" in w) for w in words)) else []
    return words, drop


def act_layers(pre, out, sa, A, cast, info):
    r"""뼈대 컷 배우 지도 → 이 컷의 배우 층(과 먼배우 층) 조건 그림. 고침 2026-12-02(03-6 세 번째 인형):
    예전엔 뼈대 컷에 찍힌 인형을 모두 배우 층 조건으로 넘겨, 콘티에 없는 broker 덩어리 인형(8.7m 뒤)이 윤곽·깊이·가림에 남았고
    결함검사도 그 자리를 「인형 안」으로 봐 세 번째 형체를 통과시켰다.
    규칙 ① 콘티 밖 인형 → 배우 조건 그림(윤곽·깊이·가림)에서 지움(「뺀인형」)
         ② 콘티 인물이 보는대상인데 안 보임 → 「배우걸림」(그리기 전에 뺌)
         ③ 콘티 인물 중 화면 키가 먼인물 문턱(점경 1/6) 미만 → 「먼배우」 층으로 따로(조건 그림 <컷id>_먼배우_*)
    콘티를 모르면(배치·기록·구성 모두 없음) 예전대로 전부 배우 층, 「인형대조」에 까닭을 남김."""
    import numpy as np
    import set_build as SB
    vis_all = (A[..., 0].astype(int) - 1) >= 0
    E = _img(pre + "_배우윤곽.png", "L"); D = _img(pre + "_배우깊이8.png", "RGB")
    Bp = pre + "_배우B.png"; B = _img(Bp, "RGB") if os.path.exists(Bp) else A
    RA, RB = A[..., 0].astype(int), B[..., 0].astype(int)
    allv = sorted(set(np.unique(RB[RB >= 1]).tolist()) | set(np.unique(RA[RA >= 1]).tolist()))
    near, far, drop, cen = list(allv), [], [], None
    if cast and cast.get("이름"):
        try: cen = SB.cast_census(pre, cast["이름"], must_people(SB, cast.get("보는대상"), cast["이름"], SB.doll_names(pre)), _far_ratio())
        except Exception as e: cen = {"못잼": f"{type(e).__name__} {e}"[:160]}
    if cen and not cen.get("못잼"):
        near, far, drop = [], [], []
        for row in cen["인형"]:
            v = row["번호"] + 1
            (drop if row["콘티"] is False else far if row["누구"] in cen["먼"] else near).append(v)   # 이름 모르는 인형은 예전대로 배우 층
        if cen["빠짐"]: info["배우걸림"] = "보는대상이 뼈대 컷에 안 보임: " + "·".join(cen["빠짐"])
        info["인형대조"] = {k: cen.get(k) for k in ("콘티", "보인인형수", "더", "빠짐", "먼", "먼문턱", "모름")}; info["인형대조"]["출처"] = cast.get("출처")
    else:
        info["인형대조"] = {"못잼": (cen or {}).get("못잼") or "콘티 인물을 모름(배치_동작·뼈대 기록·구성 모두 없음) — 대조 없이 전부 배우 층"}
    names = SB.doll_names(pre)
    nm = lambda vs: [SB.same_who(names.get(v) or f"p{v - 1}") for v in vs]
    info["뺀인형"] = nm(drop)

    def layer(keep, tag):
        km = np.isin(RB, keep) | np.isin(RA, keep); other = np.isin(RB, [v for v in allv if v not in keep]) | np.isin(RA, [v for v in allv if v not in keep])
        e = E.copy(); e[_grow(other, 3) & ~_grow(km, 1)] = 0
        d = D.copy(); d[_grow(other, 1) & ~km] = 0
        _save(e, os.path.join(out, tag + "_윤곽.png")); _save(d, os.path.join(out, tag + "_깊이8.png"))
        vk = vis_all & np.isin(RA, keep); _save((_grow(vk, 4) * 255).astype(np.uint8), os.path.join(out, tag + "_가림.png"))
        return vk
    if drop or far: vis = layer(near, sa)
    else:
        shutil.copyfile(pre + "_배우윤곽.png", os.path.join(out, sa + "_윤곽.png"))
        shutil.copyfile(pre + "_배우깊이8.png", os.path.join(out, sa + "_깊이8.png"))
        vis = vis_all; _save((_grow(vis, 4) * 255).astype(np.uint8), os.path.join(out, sa + "_가림.png"))
    info["인형비율"] = round(float(vis.mean()), 4); info["배우번호"] = list(near)
    poses = (cast or {}).get("자세") or {}; say, dropw = {}, set()
    for v in near + far:
        who = nm([v])[0]; w, dw = pose_say(who, poses.get(who), arm_words(B, v))
        if w: say[who] = w
        dropw |= set(dw)
    info["자세말"] = say; info["인물지시어_뺌"] = sorted(dropw)
    if cen and not cen.get("못잼"): info["사람"] = nm(near)
    if far:
        sf = sa.rsplit("_", 1)[0] + "_먼배우"; vf = layer(far, sf)
        info.update(먼배우=sf, 먼사람=nm(far), 먼배우번호=list(far), 먼인형비율=round(float(vf.mean()), 4))


# ───────────────────────── 주문 ─────────────────────────
def _style():
    try:
        import set_build as B
        return B.STYLE, B.NEG
    except Exception: return None, None


def ref_painting(ep, place, t, cam):
    """같은 세트를 세트일괄이 칠한 그림 중 이 컷 카메라와 가장 가까운 각도(칠 결 참고)."""
    ang = TILT_TO_ANGLE.get(cam.get("각도")) or SIZE_TO_ANGLE.get(cam.get("크기")) or "중간"
    cid = f"{place}_{ang}"; root = os.path.join(P()["기록"], "세트일괄"); best = None
    for sp in glob.glob(os.path.join(root, "*", "상태.json")):
        st = _load(sp, {}) or {}
        a = (((st.get("장면") or {}).get(f"{place}|{t}") or {}).get("각도") or {}).get(cid) or {}
        if a.get("판정") == "통과" and a.get("채택"):
            png = os.path.join(P()["결과"], st.get("회차", ""), "완성", a["채택"] + ".png")
            if os.path.exists(png) and (best is None or os.path.getmtime(png) > os.path.getmtime(best)): best = png
    if best: return best, ang
    c = sorted(glob.glob(os.path.join(P()["결과"], f"{ep}_세트일괄*", "완성", f"{ep}_세트{place}{t}-{cid}-칠35.png")), key=os.path.getmtime)
    return (c[-1], ang) if c else (None, ang)


def make_orders(R, rows, info_by, a, ep):
    STYLE, NEG = _style(); out = []
    G, _ = guseong(); WHO = getattr(PR, "WHO", {}) if PR is not None else {}
    for r in rows:
        if r.get("건너뜀") or not r["층"]: continue
        inf = info_by[r["컷"]]; base = f"{R}-{r['컷']}-{r['그림']}"; cam = cam_of(r["장소"], r["그림"], ep)
        meta = {"컷": r["컷"], "그림": r["그림"], "차례": r["차례"], "칸단위": r["칸단위"], "장소": r["장소"], "시간": r["시간"], "폴더": rel(inf["폴더"]), "차수": 0}
        if "배경" in r["층"]:
            f = os.path.join(inf["폴더"], inf["배경"])
            o = {"id": f"{base}-배경-칠{int(FIRST * 100):02d}", "종류": "배경", "단계": "완성", "씨앗": SEED_BG, "배경": "꽉 채움", "인물": [], "걸음": BG_STEPS,
                 "장면": f"{r['컷']} {r['그림']} 배경 층 — 뼈대 컷 카메라, 칠 얹기(세기 {FIRST})", "학습파일": [], "크기": inf["크기"],
                 "지시어_추가": BG_WORDS, "색밑그림": {"그림": rel(f + "_셀.png"), "세기": FIRST},
                 "깊이": {"그림": rel(f + "_깊이8.png"), "세기": 0.7, "끝": 0.8}, "윤곽": {"그림": rel(f + "_윤곽.png"), "세기": 0.5, "끝": 0.6},
                 "먼저": False, "쓰는곳": "1화 컷 그리기(뼈대 컷 → 배경 층)", "_컷": dict(meta, 층="배경", 각도=inf["배경"], 세기=FIRST)}
            if STYLE: o["공통"], o["빼는말_통째"] = STYLE, NEG
            if "--참고끔" not in a:
                rp, ang = ref_painting(ep, r["장소"], r["시간"], cam)
                if rp: o["참고들"] = [{"그림": rp, "방식": "전신", "세기": 0.3, "끝": 0.6}]; o["_컷"]["참고"] = f"세트일괄 {ang} 채택 그림"
            out.append(o)
        if "배우" in r["층"]:
            if inf["인형비율"] < 0.002:
                r.setdefault("빠진층", []).append("배우(인형이 화면에 거의 없음)")
            else:
                out.append(act_order(base, r, inf, meta, inf.get("사람"), inf["배우"], inf["인형비율"], inf.get("배우번호"), WHO, far=False))
        if "먼배우" in r["층"] and inf.get("먼배우"):
            out.append(act_order(base, r, inf, meta, inf.get("먼사람"), inf["먼배우"], inf.get("먼인형비율"), inf.get("먼배우번호"), WHO, far=True))
    k = str(_arg(a, "--씨앗더") or "")
    if k.isdigit() and int(k) > 0:   # 2026-12-02 본편공급 재작업: 씨앗이 고정이라 같은 묶음을 다시 넣으면 같은 미달 그림이 또 나옴 → 차수만큼 씨앗을 옮김
        for o in out: o["씨앗"] = int(o.get("씨앗") or 0) + int(k) * SEED_STEP * 3; o["_컷"]["씨앗더"] = int(k)
    return out


def count_tags(people):
    r"""고침 2026-12-02(03-6): 인물 수 꼬리표 — 인물 설정(규격서\인물\<id>.json 「지시어」)의 1girl·1boy 를 세어 「2girls」 「1girl, 1boy」 꼴로. 한 사람이면 solo."""
    if len(people) == 1: return "solo"
    g = b = 0
    for pid in people:
        t = str((_load(os.path.join(P()["art"], "규격서", "인물", pid + ".json"), {}) or {}).get("지시어") or "")
        g += "1girl" in t; b += "1boy" in t
    tags = ([f"{g}girl" + ("s" if g > 1 else "")] if g else []) + ([f"{b}boy" + ("s" if b > 1 else "")] if b else [])
    return ", ".join(tags + ([f"{len(people)} people"] if len(people) > 1 else []))


def act_order(base, r, inf, meta, names, tag, ratio, keep, WHO, far=False):
    """배우 층(또는 먼배우 층) 주문 한 장. 「인원」 = 콘티 인물 수(결함검사 기대 인원의 1순위) · 몸짓 꼬리표 = 배치 자세 + 뼈대에서 잰 팔."""
    f = os.path.join(inf["폴더"], tag); e, d = ACT_CTRL[0]
    people = [WHO.get(x, x) for x in names or []] or ([] if far else list(r.get("배치인물") or []))
    people = [p for i, p in enumerate(people) if p and p not in people[:i]]
    say = inf.get("자세말") or {}
    words = [w for x in names or [] for w in say.get(x, [])]
    words = [w for i, w in enumerate(words) if w not in words[:i]]
    layer = "먼배우" if far else "배우"
    o = {"id": f"{base}-{layer}-1차", "종류": "인물층", "단계": "완성", "씨앗": SEED_ACT + (101 if far else 0), "인물": people, "자세": "없음",
         "인원": len(people), "구도_꼬리표": count_tags(people), "빼는말_추가": CROWD_NEG,
         "배경": "흰 바탕", "공통": ACT_STYLE + (", " + FAR_STYLE if far else ""), "등신검사": False, "크기": inf["크기"],
         "장면": f"{r['컷']} {r['그림']} {layer} 층 — 뼈대 인형 깊이·윤곽(흰 바탕, 인형 자리로 오려 층으로)" + (" · 먼 인물(화면 키 1/6 미만)" if far else ""),
         "깊이": {"그림": rel(f + "_깊이8.png"), "세기": d, "끝": 0.8}, "윤곽": {"그림": rel(f + "_윤곽.png"), "세기": e, "끝": 0.7},
         "먼저": False, "쓰는곳": f"1화 컷 그리기(뼈대 컷 → {layer} 층)", "_컷": dict(meta, 층=layer, 각도=tag, 세기=e, 배우번호=keep)}
    if words: o["몸짓_꼬리표"] = ", ".join(words); o["_컷"]["자세말"] = words
    if inf.get("인물지시어_뺌") and words: o["인물지시어_뺌"] = list(inf["인물지시어_뺌"])
    return o


def retry_order(o):
    """미달 층의 다시 그리기 주문 한 장(배경: 세기 0.5 · 배우: 조건 0.8·0.8). 씨앗을 바꿈."""
    g = o["_컷"]; x = dict(o); x["씨앗"] = int(o.get("씨앗") or 0) + SEED_STEP
    if g["층"] == "배경":
        x["id"] = re.sub(r"-칠\d+$", "", o["id"]) + f"-다시-칠{int(RETRY * 100):02d}"
        x["색밑그림"] = dict(o["색밑그림"], 세기=RETRY); x["_컷"] = dict(g, 세기=RETRY, 차수=1)
        x["장면"] = o["장면"].replace(f"세기 {FIRST}", f"세기 {RETRY}") + " · 선따름 미달 다시"
    else:
        e, d = ACT_CTRL[1]
        x["id"] = re.sub(r"-1차$", "", o["id"]) + "-2차"
        x["윤곽"] = dict(o["윤곽"], 세기=e); x["깊이"] = dict(o["깊이"], 세기=d); x["_컷"] = dict(g, 세기=e, 차수=1)
        x["장면"] = o["장면"] + " · 선따름 미달 다시(조건 0.8)"
    return x


# ───────────────────────── 판정 ─────────────────────────
def judge_one(o, png, bid=None, first=False):
    import 같은카메라검사 as C
    g = o["_컷"]; folder = os.path.join(P()["art"], g["폴더"].replace("/", os.sep))
    r = {"id": o["id"], "그림": png, "컷": g["컷"], "그림번호": g["그림"], "층": g["층"], "세기": g["세기"], "차수": g["차수"], "차례": g["차례"]}
    if not os.path.exists(png): r.update(그려짐=False, 통과=False, 걸림=["안 그려짐"]); return r
    try:
        b = C.background(folder, g["각도"], png, DIST, NEED)
        r.update(그려짐=True, 선따름=b["세트선따름"], 통과=bool(b["통과"]), 걸림=b["걸림"])
    except Exception as e: r.update(그려짐=True, 통과=False, 걸림=[f"선따름 못 잼 {type(e).__name__} {e}"])
    if g["층"] == "배경":
        try: r["색이탈"] = SI.color_drift(png, os.path.join(folder, g["각도"] + "_셀.png"))
        except Exception: r["색이탈"] = None
    side = _load(png[:-4] + ".json", {}) or {}
    r["걸린초"] = side.get("걸린초"); r["배경조건"] = side.get("배경조건"); r["색밑그림적용"] = side.get("색밑그림")
    defects(o, png, r, bid, first)
    return r


def defects(o, png, r, bid=None, first=False):
    r"""결함 처방 ②(2026-12-01): 선따름이 못 잡는 결함(메움 흔적·뭉갬·뜯김·세 번째 형체)을 그림결함검사로 재서 판정에 넣음.
    걸림 → 통과 거짓(다시 그리기 대상). 경계 → 눈 검수 요청을 내고 답이 올 때까지 「대기」(다시 그리지 않고 기다림, 통과도 아님).
    첫 장(묶음 전체를 여는 관문)은 합격선 결함.눈검수.첫장도 가 참이면 통과여도 눈 검수를 한 번 받음(참고 — 흐름은 막지 않음, 답이 걸림이면 그때 미달).
    답은 요원이 <그림>_눈검수.json 에 쓰고 요청서의 「답한뒤」 요청을 넣음 → 이 판정이 다시 돌아 eye_answer 로 풀림."""
    if not r.get("그려짐"): return r
    DF = _df()
    if DF is None: return _no_check(r, "그림결함검사 없음", bid)
    try: d = DF.check_order(o, png, P()["art"])
    except SystemExit as e: return _no_check(r, str(e), bid)   # 합격선에 「결함」이 없음 — 선따름만으로 통과시키지 않음
    if d.get("판정") == "걸림" and o["_컷"]["층"] == "배경":
        d = lama_fix(o, png, d, r, DF)
    r["결함"] = {k: d.get(k) for k in ("판정", "수치", "걸림", "경계", "사람수", "원지도")}
    L = DF.limits()[0] or {}; eye = L.get("눈검수") or {}
    if d["판정"] == "걸림":
        r["통과"] = False; r["걸림"] = list(r.get("걸림") or []) + ["결함: " + x for x in d["걸림"]]; return r
    if not r.get("통과"): return r                                         # 선따름 미달은 그대로 다시 그리기(눈 검수에 토큰을 쓰지 않음)
    ask = d["판정"] in (eye.get("보낼판정") or ["경계"])
    ref = bool(first and eye.get("첫장도") and not ask)
    if not (ask or ref): return r
    ans = DF.eye_answer(png)
    if ans is not None:
        r["눈검수"] = ans; r["통과"] = ans == "통과"
        if ans != "통과": r["걸림"] = list(r.get("걸림") or []) + ["눈검수 걸림"]
        return r
    rid = o.get("id") or os.path.splitext(os.path.basename(png))[0]
    q = os.path.join(DF.rec_dir(), "눈검수대기", rid + ".json")
    if not os.path.exists(q):
        folder = os.path.join(P()["art"], o["_컷"]["폴더"].replace("/", os.sep)); cpre = os.path.join(folder, o["_컷"]["각도"].rsplit("_", 1)[0])
        doll = cpre + "_배우_가림.png" if o["_컷"]["층"] == "배경" else os.path.join(folder, o["_컷"]["각도"] + "_가림.png")
        q = DF.eye_request(dict(d, id=rid), bid or o["_컷"]["컷"], cpre + "_배경_셀.png", doll)
        if q:   # 답한 뒤 이 판정을 다시 부르는 요청(요원·배달부가 답을 쓰고 그대로 요청\ 에 넣음)
            req = _load(q, {}) or {}
            req["답한뒤"] = {"작업": "실행", "파일": "컷그리기요청", "인자": ["판정", bid, "첫장" if first and ask else "눈"]} if bid else None
            _dump(q, req)
    if q is None:   # 묶음당 상한을 넘음 → 요원을 더 부르지 않음. 경계는 미달로(한 번 다시 그림·연속 미달이면 멈춤), 첫 장 참고는 그냥 통과
        if ask: r["통과"] = False; r["걸림"] = list(r.get("걸림") or []) + ["결함 경계 — 눈검수 상한 넘음"]
        return r
    r["눈검수요청"] = q
    if ask: r["통과"] = False; r["눈검수"] = "대기"
    else: r["눈검수"] = "참고대기"
    return r


def _flag_judge(msg, name):
    """감독요약 「판단필요」(art_jobs._flag 와 같은 파일·꼴: 기록\공정_판단필요.json). 같은 이름은 한 번만."""
    p = os.path.join(P()["기록"], "공정_판단필요.json"); d = _load(p, {}) or {}
    d.setdefault("항목", [])
    if any(x.get("요청") == name for x in d["항목"]): return
    d["항목"].append({"때": now(), "요청": name, "글": msg[:160]}); d["항목"] = d["항목"][-30:]; _dump(p, d); log("판단필요: " + msg)


def _no_check(r, why, bid=None):
    r"""2026-12-01 전수 점검: 결함검사 도구나 합격선 「결함」 칸이 없으면 예전엔 말없이 선따름만으로 통과시켰다(03-4·03-5 가 선따름 0.989 로 통과한 그 구멍).
    이제는 그 층을 「보류」(다시 그리지도 채택하지도 않음, 연속 미달에도 안 셈)로 두고 판단필요에 올린다. 도구·합격선을 되살린 뒤 「판정 <묶음>」을 다시 돌리면 풀림."""
    r["결함"] = {"판정": "못 잼", "까닭": why}
    if not r.get("통과"): return r                                  # 선따름 미달은 그대로 미달(다시 그리기)
    r["통과"] = False; r["보류"] = f"결함검사 못 함({why[:60]})"
    r["걸림"] = list(r.get("걸림") or []) + [f"결함검사 못 함 — 보류(판단필요): {why[:60]}"]
    _flag_judge(f"컷그리기 결함검사 못 함 — {why[:80]}. 층 보류(선따름만으로 통과시키지 않음). 그림결함검사.py·합격선 「결함」 확인 뒤 판정 다시",
                f"컷그리기_결함검사없음_{bid or '묶음없음'}")
    return r


def lama_fix(o, png, d, r, DF):
    r"""배경 층 결함 고치기(2026-12-01): 구멍·테두리 항목으로 걸린 배경 층의 인형 자리(배우_가림 + 여유)만 라마로 메운 뒤 다시 잰다.
    걸림이 풀리면 고친 그림을 그 자리에 두고(원본은 기록\라마전\<경로표>_<id>_라마전.png) 선따름도 다시 잰다. 안 풀리면 원본으로 되돌리고 예전처럼 다시 그리기.
    한 그림에 한 번만(같은 자리 _라마.json 표시). 스위치(결함.라마.켬·배경고치기)가 꺼져 있거나 모델·장치가 안 되면 d 를 그대로 돌려줌."""
    LM = _lama()
    if LM is None: return d
    S = LM.settings()
    if not LM.enabled("배경고치기", S): return d
    want = set(S.get("고치기_항목") or [])
    hit = [x for x in (d.get("걸림") or []) if x.split(" ")[0] in want]
    if not hit: return d
    bk = os.path.join(P()["기록"], "라마전", f"{zlib.crc32(os.path.abspath(png).encode('utf-8')):08x}_{os.path.basename(png)[:-4]}")   # 결과 폴더 밖(다른 도구의 그림 모으기에 안 섞임)
    os.makedirs(os.path.dirname(bk), exist_ok=True); mark = bk + "_라마.json"
    if os.path.exists(mark): r["라마고침"] = _load(mark, {}); return d
    g = o["_컷"]; folder = os.path.join(P()["art"], g["폴더"].replace("/", os.sep)); doll = os.path.join(folder, g["각도"].rsplit("_", 1)[0] + "_배우_가림.png")
    if not os.path.exists(doll): return d
    keep = bk + "_라마전.png"; shutil.copyfile(png, keep)
    res = LM.fill_file(keep, doll, png, "배경고치기", S=S, grow_n=int(S.get("고치기_넓힘", 6)))
    rec = {"때": now(), "까닭": hit, "장치": res.get("장치"), "초": res.get("초"), "물러남": res.get("물러남")}
    if not res.get("됨"):
        shutil.copyfile(keep, png); os.remove(keep); rec.update(결과="못 메움", 까닭_실패=res.get("까닭")); _dump(mark, rec); r["라마고침"] = rec; return d
    try: d2 = DF.check_order(o, png, P()["art"])
    except Exception as e: d2 = {"판정": "걸림", "걸림": [f"다시 재기 실패 {type(e).__name__}"]}
    if d2.get("판정") == "걸림":
        shutil.copyfile(keep, png); os.remove(keep); rec.update(결과="고쳐도 걸림 — 원본으로 되돌림", 고친뒤=d2.get("걸림")); _dump(mark, rec)
        r["라마고침"] = rec; log(f"라마 고치기 실패 {os.path.basename(png)} {d2.get('걸림')}"); return d
    try:   # 고친 그림으로 선따름도 다시(인형 자리 선이 바뀌므로)
        import 같은카메라검사 as C
        b = C.background(folder, g["각도"], png, DIST, NEED); r.update(선따름=b["세트선따름"], 통과=bool(b["통과"]), 걸림=b["걸림"])
    except Exception as e: r.update(통과=False, 걸림=[f"선따름 못 잼(라마 뒤) {type(e).__name__} {e}"])
    rec.update(결과=f"고침 — {d2.get('판정')}", 원본=os.path.basename(keep)); _dump(mark, rec); r["라마고침"] = rec
    log(f"라마 고치기 {os.path.basename(png)} 걸림 {hit} → {d2.get('판정')} ({res.get('장치')} {res.get('초')}초)")
    return d2


def sane(r):
    """조건이 실제로 걸렸나(세트일괄 첫 장 점검과 같은 뜻): 윤곽 조건 + 배경 층은 색 밑그림."""
    cond = r.get("배경조건") or []
    ok = "윤곽" in cond and (r["층"] != "배경" or r.get("색밑그림적용") is not None)
    return ok, ([] if ok else [f"조건이 안 걸림(배경조건 {cond}, 색밑그림 {r.get('색밑그림적용')})"])


def sdir(bid): return os.path.join(P()["일"], bid)
def spath(bid): return os.path.join(sdir(bid), "상태.json")
def load_state(bid): return _load(spath(bid))
def save_state(st): st["고친때"] = now(); _dump(spath(st["묶음"]), st)
def lkey(o): return f"{o['_컷']['그림']}|{o['_컷']['층']}"


def _round(st, k): return st["회차"] if k <= 1 else f"{st['회차']}_다시{k - 1}"


def _orders(rn):
    d = _load(os.path.join(P()["주문"], rn + ".json"), {}) or {}
    return d.get("주문", []) if isinstance(d, dict) else d


def judge_round(st, rn):
    out = os.path.join(P()["결과"], rn, "완성"); res = []
    for o in _orders(rn):
        if "_컷" not in o: continue
        first = st.get("단계") == "첫그림" or o["id"] == st.get("첫그림")   # 첫 장은 1차 판정에서 다시 재도 관문 몫(눈 검수 참고)을 잃지 않게
        r = judge_one(o, os.path.join(out, o["id"] + ".png"), st["묶음"], first); r["회차"] = rn; res.append(r)
        st["그림"][o["id"]] = r
        L = st["층"].setdefault(lkey(o), {"그림": [], "판정": None, "차례": o["_컷"]["차례"], "컷": o["_컷"]["컷"]})
        if o["id"] not in L["그림"]: L["그림"].append(o["id"])
    return res


def layer_status(st):
    """층마다 통과·채택 갱신 → 미달 층 열쇠 목록(차례 순)."""
    bad = []
    for k, L in sorted(st["층"].items(), key=lambda kv: kv[1]["차례"]):
        rs = [st["그림"][i] for i in L["그림"] if i in st["그림"]]
        ok = [r for r in rs if r.get("통과")]
        if ok:
            best = max(ok, key=lambda r: (r["세기"], r.get("선따름") or 0))   # 세트일괄과 같음: 통과한 것 중 세기가 큰 장
            L.update(판정="통과", 채택=best["id"], 선따름=best.get("선따름"), 채택세기=best["세기"])
        elif rs and all(not r.get("그려짐") for r in rs): L.update(판정="안 그려짐", 채택=None)
        elif any(r.get("눈검수") == "대기" for r in rs):   # 결함 경계 → 눈 검수 답을 기다림: 미달로 세지 않아 다시 그리기·연속 미달에 안 들어감
            L.update(판정="눈검수대기", 채택=None)
        elif any(r.get("보류") for r in rs):               # 결함검사를 못 함 → 다시 그리지도 채택하지도 않음(판단필요에 올라감)
            L.update(판정="보류", 채택=None, 보류=next(r["보류"] for r in rs if r.get("보류")))
        elif rs:
            top = max((r for r in rs if r.get("선따름") is not None), key=lambda r: r["선따름"], default=None)
            L.update(판정="미달", 채택=None, 선따름=(top or {}).get("선따름")); bad.append(k)
    mark_eye_wait(st)
    return bad


def mark_eye_wait(st):
    """눈 검수 대기 층을 기록\컷그리기\눈검수대기층.json 에 적고, 풀린 층은 지움(다른 묶음의 계획이 같은 층을 겹쳐 그리지 않게)."""
    reg = _load(P()["눈대기"], {}) or {}; old = json.dumps(reg, sort_keys=True, ensure_ascii=False)
    for k, L in st["층"].items():
        if L.get("판정") == "눈검수대기":
            if (reg.get(k) or {}).get("묶음") != st["묶음"]: reg[k] = {"묶음": st["묶음"], "때": now(), "초": time.time()}
        elif (reg.get(k) or {}).get("묶음") == st["묶음"]: del reg[k]
    if json.dumps(reg, sort_keys=True, ensure_ascii=False) != old: _dump(P()["눈대기"], reg)


def streak(st):
    """차례 순으로 같은 층 미달이 이어진 가장 긴 길이와 그 층."""
    best = (0, None)
    for layer in ("배경", "배우", "먼배우"):
        n = 0
        for k, L in sorted(st["층"].items(), key=lambda kv: kv[1]["차례"]):
            if not k.endswith("|" + layer) or L.get("판정") in (None, "눈검수대기", "보류"): continue   # 눈 검수 대기·보류는 아직 모름 — 잇지도 끊지도 않음
            n = n + 1 if L["판정"] == "미달" else 0
            if n > best[0]: best = (n, layer)
    return best


def _halted(rn): return os.path.exists(os.path.join(P()["보류"], f"멈춤_{rn}.json"))


def actor_alpha(png, cover, size):
    r"""배우 층 알파 = 인형 가림 AND 그린 몸(흰 바탕과의 차 > 흰바탕_차, 흰 옷·눈 흰자 구멍은 닫아 메움 — 그림결함검사.body_mask 와 같은 기준).
    예전엔 가림만 써서, 그린 몸이 인형보다 가늘면 흰 바탕이 불투명하게 남았다. 몸이 거의 안 잡히면(가림의 5% 미만) 가림만 씀."""
    import numpy as np
    DF = _df(); G = ((DF.limits()[0] or {}).get("공통") if DF else None) or {"흰바탕_차": 24, "닫기": 2}
    try:
        if DF is None: raise RuntimeError("그림결함검사 없음")
        body, _ = DF.body_mask(png, size, G); n = int(G.get("닫기", 2))
        body = DF.fill_holes(DF.shrink(DF.grow(body, n), n))
    except Exception as e:
        log(f"배우 층 몸 떼기 못 함 {type(e).__name__} {e} — 가림만 씀"); body = None
    a = cover if body is None or (body & cover).sum() < 0.05 * max(1, cover.sum()) else (cover & body)
    return (a * 255).astype(np.uint8)


def after_pass(st):
    """합격 층 → 장부 · 배우 층 오리기 · 두 층 합성 · 눈입 설정 초안."""
    import numpy as np
    from PIL import Image
    book = _load(P()["장부"], {}) or {}; full = {o["id"]: o for o in (_load(os.path.join(sdir(st["묶음"]), "전체주문.json"), {}) or {}).get("주문", [])}
    for k, L in st["층"].items():
        if L.get("판정") != "통과" or not L.get("채택"): continue
        r = st["그림"][L["채택"]]; o = full.get(L["채택"]) or next((x for x in _orders(r["회차"]) if x["id"] == L["채택"]), None)
        if o is None: continue
        g = o["_컷"]; png = r["그림"]
        if g["층"] in ("배우", "먼배우"):
            mk = os.path.join(P()["art"], g["폴더"].replace("/", os.sep), g["각도"] + "_가림.png")
            im = Image.open(png).convert("RGB"); m = Image.open(mk).convert("L").resize(im.size, Image.NEAREST)
            m = Image.fromarray(actor_alpha(png, np.asarray(m) > 0, im.size))   # 결함 처방 ⑥: 가림 AND 그린 몸
            lay = png[:-4] + "_층.png"; rgba = im.copy(); rgba.putalpha(m); rgba.save(lay); L["층그림"] = lay; png = lay
        book[k] = {"그림": png, "선따름": r.get("선따름"), "세기": r.get("세기"), "묶음": st["묶음"], "컷": g["컷"], "때": now()}
    _dump(P()["장부"], book)
    rows_ = {r["그림"]: r for r in st.get("계획") or []}
    def wants(pic, L):   # 이 컷이 그 층을 가져야 하나(계획에 없으면 예전대로 배우 층만)
        r = rows_.get(pic)
        return L == "배우" if r is None else (L in (r.get("층") or []) and not any(str(x).startswith(L + "(") for x in r.get("빠진층") or []))
    for pic, cut in {(v["그림번호"], v["컷"]) for v in st["그림"].values()}:
        b, a, fa = book.get(f"{pic}|배경"), book.get(f"{pic}|배우"), book.get(f"{pic}|먼배우")
        if (wants(pic, "배우") and not a) or (wants(pic, "먼배우") and not fa): continue   # 고침 2026-12-02: 먼 인물 층이 있는 컷은 그 층까지 합격해야 합성
        if not b or not (a or fa): continue
        ups = [x for x in (fa, a) if x]          # 합성 차례: 배경 → 먼배우 → 배우
        if st["묶음"] not in [b.get("묶음")] + [x.get("묶음") for x in ups]: continue   # 모든 층이 이 도구가 합격시킨 것 · 적어도 하나는 이번 묶음
        if not all(os.path.exists(x["그림"]) for x in [b] + ups): continue
        bg = Image.open(b["그림"]).convert("RGBA")
        for x in ups: bg = Image.alpha_composite(bg, Image.open(x["그림"]).convert("RGBA").resize(bg.size))
        comp = os.path.join(P()["결과"], st["회차"], "합성", pic + ".png"); os.makedirs(os.path.dirname(comp), exist_ok=True)
        bg.convert("RGB").save(comp); st.setdefault("합성", {})[pic] = comp
        eyes_draft(st, pic, cut, comp)


def eyes_draft(st, pic, cut, comp):
    r"""눈입합성 설정 초안(눈입\<그림>_설정.json) — 없을 때만. 얼굴 상자는 인형 얼굴 부위에서 어림(그림을 보고 고칠 것)."""
    p = os.path.join(P()["눈입"], pic + "_설정.json")
    if os.path.exists(p): return
    info = (st.get("지도") or {}).get(cut) or {}; faces = info.get("얼굴상자") or {}
    if not faces: return
    pn, (x0, y0, x1, y1) = max(faces.items(), key=lambda kv: (kv[1][2] - kv[1][0]) * (kv[1][3] - kv[1][1]))
    w, h = x1 - x0, y1 - y0
    row = next((r for r in st["계획"] if r["컷"] == cut), {})
    kind = {"대사": "대사", "감정": "감정", "반응": "감정"}.get(row.get("갈래"), "보통")
    _dump(p, {"초안": True, "근거": f"컷그리기요청 {st['묶음']} — 인형 얼굴 부위 상자(사람 {pn})에서 어림. 그림을 보고 고칠 것",
              "그림": comp, "길이초": row.get("길이초"), "씨앗": zlib.crc32(pic.encode()) % 1000, "성격": kind, "입칸": max(2, int(row.get("칸단위") or 2)),
              "눈마스크": {"박스": [int(x0 + 0.1 * w), int(y0 + 0.4 * h), max(4, int(0.8 * w)), max(4, int(0.25 * h))]},
              "입위치": {"중심": [int((x0 + x1) / 2), int(y0 + 0.8 * h)], "배율": round(max(0.2, w / 300.0), 2)}})
    st.setdefault("눈입초안", []).append(p)


# ───────────────────────── 시작 ─────────────────────────
def cmd_plan(a):
    ep = _arg(a, "--화", EP); rows, meta = plan(ep, a)
    base = os.path.join(P()["일"], "계획_최근"); os.makedirs(P()["일"], exist_ok=True); write_plan(rows, meta, base)
    n = sum(1 for r in rows if not r["건너뜀"])
    log(f"계획: 컷 {len(rows)} · 그릴 컷 {n} · 층 {sum(len(r['층']) for r in rows)} — {base}.md"); return 0


def cmd_start(a):
    ep = _arg(a, "--화", EP)
    cur = _load(P()["지금"])
    if cur and "--새로" not in a:
        st0 = load_state(cur.get("묶음", ""))
        if st0 and st0.get("단계") != "끝":
            if "--이음" in a:   # 자동 이음(뼈대시험 --전체 끝)으로 온 시작 → 지금 묶음이 끝나면 finish 가 다시 넣음(요청을 잃지 않게)
                nx = ["시작"] + [x for x in a if x != "--새로"]; q = [x for x in (cur.get("다음시작") or []) if isinstance(x, list)]
                if nx not in q: q.append(nx)
                cur["다음시작"] = q; _dump(P()["지금"], cur)   # 여러 조각의 자동 시작이 겹쳐도 하나도 잃지 않게 목록으로
                log(f"끝나지 않은 묶음 {cur['묶음']}(단계 {st0.get('단계')}) — 끝나면 스스로 다시 시작(「다음시작」 적어 둠)"); return 0
            log(f"끝나지 않은 묶음 {cur['묶음']}(단계 {st0.get('단계')}) — 새로 시작하지 않음(「--새로」로만)"); return 0
    rows, meta = plan(ep, a)
    # 고침 2026-12-01: 뼈대 기록이 아직 없는 컷은 「그릴 컷 0」으로 끝내지 않고 뼈대시험을 넣고 기다림(뼈대시험 --전체가 끝나면 이 시작을 스스로 다시 넣음)
    waiting = [r for r in rows if r.get("뼈대대기")]; wp = os.path.join(P()["일"], "뼈대대기.json"); wait_note = None; wait_ok = False
    if waiting:
        w = _load(wp, {}) or {}; n = int(w.get("횟수") or 0) + 1; places = sorted({r["장소"] for r in waiting})
        if n > WAIT_MAX:
            kicked = []; wait_note = f"뼈대 기다림 {n - 1}번째에도 기록 없음 — 더 기다리지 않음(뼈대시험 기록·배치 파일을 볼 것, 고친 뒤 뼈대대기.json 을 지움): " + "·".join(places)
        else:
            kicked = rig_kick(waiting, ep); wait_ok = True
            wait_note = f"뼈대 기다림 {len(waiting)}컷({'·'.join(places)}) — 뼈대시험이 끝나면 스스로 다시 시작({n}/{WAIT_MAX}번째)"
        os.makedirs(P()["일"], exist_ok=True)
        _dump(wp, {"횟수": n, "때": now(), "컷": [r["컷"] for r in waiting], "장소": places, "넣은요청": kicked, "인자": a})
        log(wait_note + (" · " + " / ".join(kicked) if kicked else ""))
    elif os.path.exists(wp):
        try: os.remove(wp)
        except OSError: pass
    bid = time.strftime("%m%d_%H%M%S")
    for i in range(1, 30):
        if not os.path.exists(sdir(bid)): break
        bid = time.strftime("%m%d_%H%M%S") + f"_{i}"
    R = f"{ep}_컷그리기{bid}"; os.makedirs(sdir(bid), exist_ok=True)
    info_by = {}; flat_scenes = set()
    for r in rows:   # 넘기기 전 검사: 지도를 만들고 잼 — 걸리면 그 컷은 뺌
        if r["건너뜀"] or not r["층"]: continue
        try: inf = prep({"장소": r["장소"], "시간": r["시간"], "폴더": r["뼈대"], "cid": r["cid"], "콘티": r.get("콘티"), "배경만": r.get("배경만뼈대")}, ep)
        except Exception as e: r["건너뜀"] = f"지도 준비 실패 {type(e).__name__} {str(e)[:80]}"; continue
        hard = [w for w in inf["걸림"] if "잴 수 없음" in w or "소음" in w]
        if "배경" in r["층"] and any("잴 수 없음" in w for w in hard) and inf.get("지운비율") == 0.0 and inf.get("셀표준편차") is not None and inf["셀표준편차"] < FLAT_STD:
            # 감독 결정 2026-12-02(09-3 안경 번쩍 — 카메라가 얼굴 49cm, 인물이 화면 86%): 초근접 컷의 배경은 무늬 없는 한 색 면이다.
            # 선이 없어 선따름을 못 재는 것은 결함이 아니라 컷의 성질 — 새로 그리지 않고 세트 밑그림(한 색)을 그대로 배경 층으로 채택(90년대 셀: 초근접 개그 컷은 단색 배경).
            flat = os.path.join(P()["결과"], R, "민무늬", r["그림"] + "_배경.png"); os.makedirs(os.path.dirname(flat), exist_ok=True)
            shutil.copyfile(os.path.join(inf["폴더"], inf["배경"] + "_셀.png"), flat)
            bk = _load(P()["장부"], {}) or {}
            bk[f"{r['그림']}|배경"] = {"그림": flat, "선따름": None, "세기": 0, "묶음": bid, "컷": r["컷"], "때": now(), "민무늬": True}
            _dump(P()["장부"], bk); r["층"].remove("배경"); r["민무늬배경"] = flat; flat_scenes.add(str(r["컷"]).split("-")[0]); hard = []
            if not r["층"]: r["건너뜀"] = "이미 합격(민무늬 배경 채택 — 초근접 컷, 선 없는 한 색 면)"; info_by[r["컷"]] = dict(inf); continue
        if hard and "배경" in r["층"]:
            r["층"].remove("배경"); r.setdefault("빠진층", []).append("배경(" + "; ".join(hard) + ")")
        if inf.get("배우걸림") and "배우" in r["층"]:   # 고침 2026-12-02(03-6): 뼈대 인형 ≠ 콘티(보는대상이 안 보임 등) — 그리기 전에 뺌
            r["층"].remove("배우"); r.setdefault("빠진층", []).append("배우(" + inf["배우걸림"] + " — 뼈대시험 --전체 다시)")
        if inf.get("먼사람") and not inf.get("배우걸림") and "배우" in r["층"]:
            r["층"].append("먼배우")   # 먼 인물은 배우 층과 따로 그리고 따로 판정(합성 차례: 배경 → 먼배우 → 배우)
        info_by[r["컷"]] = {k: v for k, v in inf.items()}; r["지도"] = {k: inf[k] for k in ("배경출처", "지운비율", "배경선비율", "인형비율", "걸림")}
        if not r["층"]: r["건너뜀"] = "지도 검사에서 모든 층이 빠짐"
    write_plan(rows, meta, os.path.join(sdir(bid), "계획"))
    orders = make_orders(R, rows, info_by, a, ep)
    st = {"묶음": bid, "화": ep, "회차": R, "시작": now(), "시작초": time.time(), "단계": "준비", "계획": rows, "지도": info_by,
          "그림": {}, "층": {}, "요청": [], "다시": None, "그리기재시도": {}, "첫장차수": 0, "옵션": [x for x in a if x.startswith("--")], "뼈대대기": wait_note}
    for sc in sorted(flat_scenes): put_unique(f"9_조각조립_{sc}_민무늬", piece_body(sc))   # 민무늬 배경을 채택한 장면은 조각 조립을 다시
    if not orders:
        st["단계"] = "끝"; st["끝난때"] = now(); save_state(st)
        # 고침 2026-12-02(가짜 경보): 종료 값 1 은 「손봐야 그릴 수 있는 컷이 남았을 때」만. 남은 것이 합격·눈 검수 답 기다림·교체 예정(인물 교체 선행)뿐이면 할 일이 없는 것이지 실패가 아니다.
        real = [r["컷"] for r in rows if r.get("건너뜀") and r.get("등급") != "교체 예정"
                and not str(r["건너뜀"]).startswith(("이미 합격", "눈 검수 답 기다림", "검수 대상", "미룸"))]
        if not real and not wait_ok:
            finish(st, ("민무늬 배경 채택 " + "·".join(sorted(flat_scenes)) + " · " if flat_scenes else "") + "그릴 것 없음 — 남은 컷은 눈 검수 답·인물 교체 기다림(실패 아님)"); return 0
        if wait_ok: st["_대기끝"] = True; finish(st, wait_note); return 0
        finish(st, wait_note or "그릴 것 없음(모두 건너뜀 — 계획.md 의 까닭)"); return 1
    _dump(os.path.join(sdir(bid), "전체주문.json"), {"회차": R, "주문": orders})
    first = orders[0]; st["첫그림"] = first["id"]; st["주문수"] = len(orders)
    _dump(os.path.join(P()["주문"], R + ".json"), {"회차": R, "설명": f"컷 그리기 {bid} — 첫 장만(통과하면 나머지를 같은 회차에)", "주문": [first]})
    st["요청"] += put_requests([(f"9_{R}", {"작업": "그리기", "회차": R, "단계": "완성"}),
                               (f"9_컷그리기판정_{bid}_첫장", {"작업": "실행", "파일": "컷그리기요청", "인자": ["판정", bid, "첫장"]})])
    nxt0 = [["시작"] + [x for x in a if x != "--새로"]] if any(r.get("미룸") for r in rows) else []   # 미룬 뒤 조각은 이 묶음이 끝나면 다시 시작(pull_ahead)
    st["단계"] = "첫그림"; _dump(P()["지금"], {"묶음": bid, "회차": R, "시작": st["시작"], **({"다음시작": nxt0} if nxt0 else {})}); save_state(st); write_summary(st)
    log(f"묶음 {bid}: 그릴 컷 {len({o['_컷']['컷'] for o in orders})} · 주문 {len(orders)}장 · 첫 장 {first['id']} 그리기 요청")
    return 0


# ───────────────────────── 판정 고리 ─────────────────────────
def cmd_judge(a):
    bid, which = a[1], (a[2] if len(a) > 2 else "1")
    st = load_state(bid)
    if not st: log(f"묶음 {bid} 상태 없음"); return 2
    if which == "눈": return cmd_eye(st)
    if st.get("단계") == "끝": log(f"묶음 {bid} 이미 끝"); return 0
    R = st["회차"]; full = (_load(os.path.join(sdir(bid), "전체주문.json"), {}) or {}).get("주문", [])
    if which == "첫장":
        judge_round(st, R); r = st["그림"].get(st["첫그림"]) or {}
        mine = [st["그림"][o["id"]] for o in _orders(R) if o["id"] in st["그림"]]
        if not any(x.get("그려짐") for x in mine):
            n = st["그리기재시도"].get("첫장", 0)
            if n < 1 and not _halted(R):
                st["그리기재시도"]["첫장"] = n + 1
                st["요청"] += put_requests([(f"9_{R}_첫장다시", {"작업": "그리기", "회차": R, "단계": "완성"}),
                                           (f"9_컷그리기판정_{bid}_첫장다시", {"작업": "실행", "파일": "컷그리기요청", "인자": ["판정", bid, "첫장"]})])
                save_state(st); log("첫 그림이 안 그려짐 — 한 번 다시 넣음"); return 0
            st["단계"] = "끝"; st["끝난때"] = now(); save_state(st); finish(st, "첫 그림이 안 그려짐(그림 프로그램·painter 기록을 볼 것)"); return 1
        good = [x for x in mine if x.get("그려짐") and sane(x)[0] and x.get("통과")]
        if not good and any(x.get("눈검수") == "대기" for x in mine):   # 첫 장이 결함 「경계」 → 눈 검수 답을 기다림(요원이 답을 쓰고 「판정 <묶음> 첫장」을 다시 넣음)
            st["단계"] = "첫그림"; save_state(st); write_summary(st, "첫 장 눈 검수 대기")
            log("첫 장 결함 경계 — 눈 검수 답을 기다림(다시 그리지 않음)"); return 0
        if not good and any(x.get("보류") for x in mine):   # 결함검사를 못 함 → 다시 그리지 않고 멈춰 판단필요(도구·합격선을 살린 뒤 「판정 <묶음> 첫장」)
            st["단계"] = "첫그림"; layer_status(st); save_state(st); write_summary(st, "첫 장 결함검사 못 함 — 보류(판단필요)")
            log("첫 장 결함검사 못 함 — 보류, 판단필요에 올림(다시 그리지 않음)"); return 0
        if not good:
            last = max((x for x in mine if x.get("그려짐")), key=lambda x: x["차수"])
            ok_c, why_c = sane(last)
            if ok_c and st["첫장차수"] < 1:   # 조건은 걸렸고 선따름만 미달 → 0.5(배우는 조건 0.8) 로 한 번
                st["첫장차수"] = 1; x = retry_order(next(o for o in full if o["id"] == st["첫그림"]))
                full.append(x); _dump(os.path.join(sdir(bid), "전체주문.json"), {"회차": R, "주문": full})
                _dump(os.path.join(P()["주문"], R + ".json"), {"회차": R, "설명": f"컷 그리기 {bid} — 첫 장 다시(세기 {RETRY})", "주문": _orders(R) + [x]})
                st["요청"] += put_requests([(f"9_{R}_첫장0{int(RETRY * 10)}", {"작업": "그리기", "회차": R, "단계": "완성"}),
                                           (f"9_컷그리기판정_{bid}_첫장2", {"작업": "실행", "파일": "컷그리기요청", "인자": ["판정", bid, "첫장"]})])
                save_state(st); log(f"첫 장 미달(선따름 {last.get('선따름')}, {'; '.join(last.get('걸림') or [])}) — 한 장만 다시({x['id']})"); return 0
            why = why_c + ([] if last.get("통과") else (last.get("걸림") or [f"선따름 {last.get('선따름')} < {NEED}"]))
            st["단계"] = "끝"; st["끝난때"] = now(); layer_status(st); save_state(st)
            finish(st, "첫 장 탈락 — 전체 보류: " + "; ".join(why)); return 1
        _dump(os.path.join(P()["주문"], R + ".json"), {"회차": R, "설명": f"컷 그리기 {bid} — 컷표 차례 전부(첫 장은 이미 그려 건너뜀)", "주문": full})
        st["요청"] += put_requests([(f"9_{R}_전체", {"작업": "그리기", "회차": R, "단계": "완성"}),
                                   (f"9_컷그리기판정_{bid}_1", {"작업": "실행", "파일": "컷그리기요청", "인자": ["판정", bid, "1"]})])
        st["단계"] = "그리기"; save_state(st); write_summary(st)
        log(f"첫 장 통과(선따름 {good[0].get('선따름')}) — 나머지 {len(full) - len(mine)}장 그리기 요청"); return 0
    k = int(which); rn = _round(st, k)
    res = judge_round(st, rn); miss = [r for r in res if not r.get("그려짐")]
    if miss and not _halted(rn) and st["그리기재시도"].get(rn, 0) < 1:
        st["그리기재시도"][rn] = st["그리기재시도"].get(rn, 0) + 1
        st["요청"] += put_requests([(f"9_{rn}_빠진장", {"작업": "그리기", "회차": rn, "단계": "완성"}),
                                   (f"9_컷그리기판정_{bid}_{k}_빠진장", {"작업": "실행", "파일": "컷그리기요청", "인자": ["판정", bid, str(k)]})])
        save_state(st); write_summary(st); log(f"판정 {k}: 안 그려진 {len(miss)}장 — 한 번 다시 넣음"); return 0
    refresh_eyes(st)   # 앞 회차의 눈 검수 대기 중 답이 온 것
    bad = layer_status(st); after_pass(st)
    log(f"판정 {k}({rn}): {len(res)}장 · 통과 {sum(1 for r in res if r.get('통과'))} · 안 그려짐 {len(miss)} · 미달 층 {len(bad)}")
    n, lay = streak(st)
    if k == 1 and n >= STREAK_STOP:
        st["단계"] = "끝"; st["끝난때"] = now(); save_state(st)
        finish(st, f"{lay} 층 미달이 컷 차례로 {n}장 이어짐 — 다시 그리기 멈춤(원인부터: 조건 지도·세기·지시어)"); return 1
    if bad and k == 1:
        src = {lkey(o): o for o in full if o["_컷"]["차수"] == 0}
        new = [retry_order(src[b]) for b in bad if b in src and not any(st["그림"].get(i, {}).get("차수") == 1 for i in st["층"][b]["그림"])]
        if new:
            nrn = _round(st, 2)
            _dump(os.path.join(P()["주문"], nrn + ".json"), {"회차": nrn, "설명": f"컷 그리기 {bid} 다시 — 선따름 {NEED} 미달 층(배경 세기 {RETRY} · 배우 조건 0.8)", "주문": new})
            st["다시"] = {"회차": nrn, "장수": len(new), "층": bad}
            st["요청"] += put_requests([(f"9_{nrn}", {"작업": "그리기", "회차": nrn, "단계": "완성"}),
                                       (f"9_컷그리기판정_{bid}_2", {"작업": "실행", "파일": "컷그리기요청", "인자": ["판정", bid, "2"]})])
            st["단계"] = "다시"; save_state(st); write_summary(st); return 0
    st["단계"] = "끝"; st["끝난때"] = now(); save_state(st); finish(st); return 0


def _order_of(st, iid, rn):
    full = (_load(os.path.join(sdir(st["묶음"]), "전체주문.json"), {}) or {}).get("주문", [])
    return next((o for o in full + _orders(rn) if o.get("id") == iid), None)


def refresh_eyes(st):
    """눈 검수 대기(경계)·참고대기(첫 장) 그림 가운데 답이 온 것만 다시 판정. 첫 장 참고가 「걸림」이면 장부·합성에서 뺌. → 바뀐 그림 id 목록."""
    DF = _df(); changed = []
    if DF is None: return changed
    for iid, r in list(st["그림"].items()):
        was = r.get("눈검수")
        if was not in ("대기", "참고대기") or DF.eye_answer(r["그림"]) is None: continue
        o = _order_of(st, iid, r["회차"])
        if o is None: continue
        r2 = judge_one(o, r["그림"], st["묶음"], was == "참고대기"); r2["회차"] = r["회차"]; st["그림"][iid] = r2; changed.append(iid)
        if was == "참고대기" and not r2.get("통과"):
            book = _load(P()["장부"], {}) or {}; stem = r["그림"][:-4]
            for k in [k for k, v in book.items() if v.get("묶음") == st["묶음"] and str(v.get("그림", "")).startswith(stem)]: del book[k]
            _dump(P()["장부"], book); (st.get("합성") or {}).pop(r["그림번호"], None)
    if changed: log(f"눈 검수 답 반영 {len(changed)}장: " + ", ".join(f"{i[-24:]} {st['그림'][i].get('눈검수')}" for i in changed))
    return changed


def cmd_eye(st):
    r"""「판정 <묶음> 눈」 — 눈 검수 요원이 답(<그림>_눈검수.json)을 쓴 뒤 넣는 요청. 답을 반영하고,
    걸림이 된 층은 아직 다시 그린 적이 없으면 한 번 다시 그림(묶음이 이미 끝났으면 새 회차, 도는 중이면 남은 판정이 맡음)."""
    bid = st["묶음"]; ch = refresh_eyes(st)
    if not ch: save_state(st); log(f"눈 검수: 묶음 {bid} 반영할 답 없음"); return 0
    bad = layer_status(st); after_pass(st)
    wait = [k for k, L in st["층"].items() if L.get("판정") == "눈검수대기"]
    if st.get("단계") != "끝":   # 판정 고리가 아직 돎 — 상태만 고쳐 두면 남은 판정(1차의 미달 다시 그리기·끝내기)이 맡음
        save_state(st); write_summary(st); return 0
    full = (_load(os.path.join(sdir(bid), "전체주문.json"), {}) or {}).get("주문", [])
    src = {lkey(o): o for o in full if o["_컷"]["차수"] == 0}
    new = [retry_order(src[b]) for b in bad if b in src and not any(st["그림"].get(i, {}).get("차수") == 1 for i in st["층"][b]["그림"])]
    if new:
        k = 2
        while os.path.exists(os.path.join(P()["주문"], _round(st, k) + ".json")): k += 1
        nrn = _round(st, k)
        _dump(os.path.join(P()["주문"], nrn + ".json"), {"회차": nrn, "설명": f"컷 그리기 {bid} 다시 — 눈 검수 걸림 층", "주문": new})
        st["다시"] = {"회차": nrn, "장수": len(new), "층": bad, "까닭": "눈 검수"}
        st["요청"] += put_requests([(f"9_{nrn}", {"작업": "그리기", "회차": nrn, "단계": "완성"}),
                                   (f"9_컷그리기판정_{bid}_{k}", {"작업": "실행", "파일": "컷그리기요청", "인자": ["판정", bid, str(k)]})])
        st["단계"] = "다시"; save_state(st); write_summary(st); return 0
    save_state(st)
    if not wait: finish(st, "눈 검수 반영")   # 합격 층이 새로 생겼으면 조각 조립을 다시 넣음(같은 요청이 있으면 안 넣음)
    else: write_summary(st)
    return 0


# ───────────────────────── 요약 ─────────────────────────
def _defect_of(st, L):
    """층의 결함 한 줄: 채택 그림(없으면 마지막 그림)의 결함 판정 + 눈 검수 + 걸린 항목 앞 둘."""
    ids = [L["채택"]] if L.get("채택") else list(L.get("그림") or [])[-1:]
    r = st["그림"].get(ids[0]) if ids else None
    if not r or not r.get("결함"): return None
    d = r["결함"]; s = d.get("판정") or "-"
    if r.get("눈검수"): s += f"·눈 {r['눈검수']}"
    if d.get("걸림"): s += " " + ", ".join(d["걸림"][:2])
    elif d.get("경계"): s += " " + ", ".join(d["경계"][:2])
    return s


def summarize(st):
    rows = []
    for r in st["계획"]:
        Ls = {L: st["층"].get(f"{r['그림']}|{L}") for L in r["층"]}
        rows.append({"차례": r["차례"], "컷": r["컷"], "그림": r["그림"], "칸단위": r["칸단위"], "층": r["층"],
                     "판정": {L: (v or {}).get("판정") or "대기" for L, v in Ls.items()},
                     "선따름": {L: (v or {}).get("선따름") for L, v in Ls.items()},
                     "채택": {L: (v or {}).get("채택") for L, v in Ls.items() if v and v.get("채택")},
                     "결함": {L: _defect_of(st, v) for L, v in Ls.items() if v},
                     "건너뜀": r["건너뜀"], "빠진층": r.get("빠진층")})
    drawn = [x for x in st["그림"].values() if x.get("그려짐")]
    secs = [float(x["걸린초"]) for x in drawn if x.get("걸린초")]
    lay = list(st["층"].values())
    tot = {"컷": len(rows), "그릴컷": sum(1 for r in rows if r["층"] and not r["건너뜀"]), "건너뜀": sum(1 for r in rows if r["건너뜀"]),
           "층": len(lay), "통과층": sum(1 for v in lay if v.get("판정") == "통과"), "미달층": sum(1 for v in lay if v.get("판정") == "미달"),
           "눈검수대기층": sum(1 for v in lay if v.get("판정") == "눈검수대기"),
           "결함걸림장수": sum(1 for x in drawn if (x.get("결함") or {}).get("판정") == "걸림"),
           "그린장수": len(drawn), "다시그린장수": sum(1 for x in drawn if x.get("차수")), "그리기초": round(sum(secs), 1)}
    return rows, tot


def _limits_name():
    DF = _df()
    if DF is None: return "그림결함검사 없음 — 선따름만"
    L, src = DF.limits(); return f"합격선 결함 판 {(_load(src, {}) or {}).get('판', '?')}" if L else "합격선에 결함 없음 — 선따름만"


def write_summary(st, note=None):
    rows, tot = summarize(st); base = os.path.join(P()["일"], st["묶음"])
    J = {"묶음": st["묶음"], "회차": st["회차"], "단계": st.get("단계"), "시작": st.get("시작"), "끝난때": st.get("끝난때"), "알림": note,
         "기준": {"선따름": NEED, "거리": DIST, "배경첫세기": FIRST, "배경다시세기": RETRY, "배우조건": ACT_CTRL, "연속미달멈춤": STREAK_STOP,
                "결함": _limits_name()},
         "합계": tot, "컷": rows, "다시": st.get("다시"), "합성": st.get("합성"), "눈입초안": st.get("눈입초안")}
    _dump(base + ".json", J)
    L = [f"# 컷 그리기 {st['묶음']} — {st.get('단계')}", "", f"회차 {st['회차']} · 시작 {st.get('시작')} · 끝 {st.get('끝난때') or '-'}", ""]
    if note: L += [f"알림: {note}", ""]
    L += [f"컷 {tot['컷']} = 그릴 컷 {tot['그릴컷']} · 건너뜀 {tot['건너뜀']} · 층 {tot['층']}(통과 {tot['통과층']} · 미달 {tot['미달층']} · 눈 검수 대기 {tot['눈검수대기층']})", "",
          f"그린 장 {tot['그린장수']}(다시 {tot['다시그린장수']}) · 그리기 {tot['그리기초']}초", "",
          f"선따름 기준 {NEED}(거리 {DIST}화소) · 배경 세기 {FIRST} 한 장 → 미달만 {RETRY} · 배우 조건 0.6 → 미달만 0.8", "",
          f"결함 검사 {J['기준']['결함']} · 결함 걸림 {tot['결함걸림장수']}장", "",
          "| 차례 | 컷 | 그림 | 칸단위 | 층 | 판정 | 선따름 | 결함 | 건너뜀·빠짐 |", "|---:|---|---|---:|---|---|---|---|---|"]
    for r in rows:
        L.append(f"| {r['차례']} | {r['컷']} | {r['그림']} | {r['칸단위']} | {'·'.join(r['층']) or '-'} | "
                 f"{' '.join(f'{k} {v}' for k, v in r['판정'].items()) or '-'} | {' '.join(f'{k} {v}' for k, v in r['선따름'].items()) or '-'} | "
                 f"{'; '.join(f'{k} {v}' for k, v in r['결함'].items() if v).replace('|', '/') or '-'} | "
                 f"{(r['건너뜀'] or '; '.join(r['빠진층'] or []) or '-').replace('|', '/')} |")
    L += ["", f"계획: {os.path.join(sdir(st['묶음']), '계획.md')}", f"자세한 값: {base}.json"]
    with open(base + ".md", "w", encoding="utf-8") as f: f.write("\n".join(L) + "\n")
    shutil.copyfile(base + ".md", os.path.join(P()["기록"], "컷그리기_최근.md"))
    return J


def finish(st, note=None):
    J = write_summary(st, note); tot = J["합계"]
    lines = [f"컷 그리기 {st['묶음']} 끝", f"그릴 컷 {tot['그릴컷']} · 층 통과 {tot['통과층']}/{tot['층']} · 미달 {tot['미달층']}",
             f"그림 {tot['그린장수']}장(다시 {tot['다시그린장수']}) · {round((tot['그리기초'] or 0) / 60)}분"]
    if note: lines.append(note[:80])
    lines.append(f"표: {os.path.join(P()['일'], st['묶음'])}.md")
    _dump(os.path.join(P()["알림"], f"컷그리기_{st['묶음']}.json"), {"종류": "컷그리기", "보낼때이후": SI.not_before(), "만든때": now(), "글": "\n".join(lines)})
    cur = _load(P()["지금"], {}) or {}
    if cur.get("묶음") == st["묶음"]:
        try: os.remove(P()["지금"])
        except OSError: pass
    log(f"묶음 {st['묶음']} 끝 — " + " · ".join(lines[1:3]))
    chain_after(st, cur if cur.get("묶음") == st["묶음"] else {})


def piece_tally(st, sc):
    """조각끝 표시에 넣을 층 셈(2026-12-02 정6): 공정표는 「남음」이 0 일 때만 그 조각 그리기를 「끝」으로 본다.
    남음 = 미달·눈검수대기·보류·안 그려짐 층 + 다시 그려야 하는데 이 묶음에서 못 그린 컷(뼈대 불합격·뼈대 기다림·지도 실패 등)."""
    lay = [L for L in (st.get("층") or {}).values() if str(L.get("컷", "")).startswith(sc + "-")]
    n = lambda v: sum(1 for L in lay if L.get("판정") == v)
    done_skip = ("이미 합격", "검수 대상")   # 다시 그릴 필요가 없는 건너뜀
    miss = [r["컷"] for r in st.get("계획") or [] if str(r["컷"]).startswith(sc + "-") and r.get("건너뜀")
            and not str(r["건너뜀"]).startswith(done_skip) and not str(r["건너뜀"]).startswith("눈 검수 답 기다림")]
    eyes = [r["컷"] for r in st.get("계획") or [] if str(r["컷"]).startswith(sc + "-") and str(r.get("건너뜀") or "").startswith("눈 검수 답 기다림")]
    t = {"통과층": n("통과"), "미달층": n("미달"), "눈검수대기층": n("눈검수대기") + len(eyes), "보류층": n("보류"), "안그려짐층": n("안 그려짐"), "못그린컷": miss}
    t["남음"] = t["미달층"] + t["눈검수대기층"] + t["보류층"] + t["안그려짐층"] + len(miss)
    return t


def chain_after(st, cur):
    """자동 이음(2026-12-01): ① 이 묶음에서 합격한 층이 있는 장면마다 시사조립 조각 조립 요청 ② 묶음 도중 들어온 자동 시작(「다음시작」)을 다시 넣음."""
    try:
        if not st.get("_대기끝"):   # 공정표 「조립」 단계의 준비됨 표시: 이 묶음 계획에 든 장면마다(그릴 것이 없었어도) 끝났다고 적음
            for sc in sorted({str(r["컷"]).split("-")[0] for r in st.get("계획") or []}):
                if any(r.get("미룸") and str(r["컷"]).startswith(sc + "-") for r in st.get("계획") or []): continue   # 미룬 조각은 아직 안 그림(pull_ahead)
                _dump(os.path.join(P()["일"], f"조각끝_{sc}.json"), dict({"묶음": st["묶음"], "때": now()}, **piece_tally(st, sc)))
        scenes = sorted({str(L.get("컷", "")).split("-")[0] for L in (st.get("층") or {}).values() if L.get("판정") == "통과" and L.get("컷")})
        made = [n for n in (put_unique(f"9_조각조립_{sc}_{st['묶음']}", piece_body(sc)) for sc in scenes) if n]
        for i, nxt in enumerate([x for x in (cur.get("다음시작") or []) if isinstance(x, list)]):
            n = put_unique(f"9_컷그리기시작_이음_{st['묶음']}_{i}", {"작업": "실행", "파일": "컷그리기요청", "인자": list(nxt), "새치기": True})
            if n: made.append(n)
        st["이음"] = made
        if made: save_state(st); log("자동 이음: " + ", ".join(made))
    except Exception as e: log(f"자동 이음 실패 {type(e).__name__} {e}")


def cmd_status(a):
    cur = _load(P()["지금"], {}) or {}; bid = (a[1] if len(a) > 1 else None) or cur.get("묶음")
    if not bid:
        p = os.path.join(P()["기록"], "컷그리기_최근.md")
        print(open(p, encoding="utf-8").read() if os.path.exists(p) else "묶음 없음"); return 0
    st = load_state(bid)
    if not st: print("상태 없음", bid); return 2
    rows, tot = summarize(st); print(f"묶음 {bid} 단계 {st.get('단계')} · 그린 {tot['그린장수']}장 · 층 통과 {tot['통과층']}/{tot['층']}")
    for r in rows: print(f"  {r['컷']} {r['그림']}: {r['판정'] or r['건너뜀']}")
    return 0


# ───────────────────────── 자체 검사 ─────────────────────────
def cast_selftest(d, must):
    """03-6 재현(2026-12-02): 뼈대 컷에 sae·sin(두 팔 듦) + 콘티 밖 broker(사이 먼 곳 작은 덩어리) → 배우 층 조건에서 broker 를 지우고,
    주문에 인원 2·인물 수 꼬리표·팔 든 몸짓·「hands in pockets」 빼기가 들어가는지. 먼 콘티 인물은 「먼배우」 층으로 가르는지."""
    import numpy as np
    from PIL import Image
    H, W = 240, 320; full = os.path.join(d, "입체", "뼈대시험", "부동산앞_낮", "전체"); os.makedirs(full, exist_ok=True)
    pre = os.path.join(full, "부동산앞_컷k03f"); out = os.path.join(d, "입체", "컷그리기", "s01L_부동산앞_낮"); os.makedirs(out, exist_ok=True)
    A = np.zeros((H, W, 3), np.uint8)
    def doll(v, y0, y1, x0, x1, arms_up=False):
        A[y0:y1, x0:x1, 0] = v; A[y0:y1, x0:x1, 1] = 1; hy = y0 + (y1 - y0) // 6
        A[y0:hy, x0 + 4:x1 - 4, 1] = HAIR_PART + 1; A[hy:hy + 10, x0 + 4:x1 - 4, 1] = FACE_PART + 1
        if arms_up:   # 팔을 머리 위로(뼈대 「두팔들기」)
            A[y0 - 40:y0 + 30, x0 - 6:x0, 0] = v; A[y0 - 40:y0 + 30, x0 - 6:x0, 1] = ARM_PART[0] + 1
            A[y0 - 40:y0 + 30, x1:x1 + 6, 0] = v; A[y0 - 40:y0 + 30, x1:x1 + 6, 1] = ARM_PART[1] + 1
        else:
            A[y0 + 30:y0 + 90, x0:x0 + 6, 1] = ARM_PART[0] + 1; A[y0 + 30:y0 + 90, x1 - 6:x1, 1] = ARM_PART[1] + 1
    doll(1, 60, 230, 40, 90); doll(2, 70, 230, 220, 270, arms_up=True); doll(4, 120, 150, 150, 158)   # sae · sin · broker(키비 0.125)
    Image.fromarray(A).save(pre + "_배우A.png"); Image.fromarray(A).save(pre + "_배우B.png")
    e = np.zeros((H, W), np.uint8); e[(A[..., 0] > 0) & ~np.roll(A[..., 0] > 0, 1, 1)] = 255; Image.fromarray(e).save(pre + "_배우윤곽.png")
    dep = np.zeros((H, W, 3), np.uint8); dep[A[..., 0] == 1] = 200; dep[A[..., 0] == 2] = 190; dep[A[..., 0] == 4] = 30; Image.fromarray(dep).save(pre + "_배우깊이8.png")
    _dump(pre + "_배우뼈대.json", {"사람": [{"번호": 0, "누구": "sae"}, {"번호": 1, "누구": "sin"}]})
    _dump(os.path.join(full, "배우_모양.json"), {"각도": {"부동산앞_컷k03f": {"사람": [{"번호": i, "누구": n} for i, n in enumerate(["sae", "delivery", "seller", "broker"])]}}})
    for pid, t in (("sae", "1girl, adult woman"), ("rang", "1boy, adult man, hands in pockets")): _dump(os.path.join(d, "규격서", "인물", pid + ".json"), {"지시어": t})
    _dump(os.path.join(d, "배치_동작", "s01L_부동산앞.json"), {"장": [{"id": "k03f", "인물": [{"누구": "sae", "자세": "서기"}, {"누구": "sin", "자세": "두팔들기"}], "카메라": {"보는대상": ["sin"]}}]})
    cast = cut_cast("s01L", "부동산앞", "k03f")
    info = {"폴더": out, "크기": [W, H], "걸림": []}
    act_layers(pre, out, "부동산앞_컷k03f_배우", A, cast, info)
    g = _img(os.path.join(out, "부동산앞_컷k03f_배우_가림.png"), "L") > 0; dd = _img(os.path.join(out, "부동산앞_컷k03f_배우_깊이8.png"), "L")
    ee = _img(os.path.join(out, "부동산앞_컷k03f_배우_윤곽.png"), "L")
    must(cast and cast["이름"] == ["sae", "sin"] and info["뺀인형"] == ["broker"] and not g[120:150, 150:158].any() and not dd[120:150, 150:158].any() and not ee[115:155, 148:160].any()
         and g[100, 60] and g[100, 240], f"03-6: 콘티 밖 broker 인형을 배우 층 가림·깊이·윤곽에서 지움 (뺀인형 {info.get('뺀인형')} · 대조 {info.get('인형대조')})")
    must(info["사람"] == ["sae", "sin"] and "arms up" in " ".join(info["자세말"].get("sin", [])) and "hands in pockets" in info["인물지시어_뺌"] and not info.get("먼사람"),
         f"03-6: 사람 2 · sin 팔 듦 낱말(배치 「두팔들기」 + 뼈대 팔 높이) · 인물 낱말 빼기 ({info['자세말']} {info['인물지시어_뺌']})")
    WHO = getattr(PR, "WHO", {}) if PR is not None else {"sin": "rang"}
    r = {"컷": "03-6", "그림": "k03f", "배치인물": []}
    o = act_order("R-03-6-k03f", r, info, {"컷": "03-6", "그림": "k03f", "차수": 0}, info["사람"], "부동산앞_컷k03f_배우", info["인형비율"], info["배우번호"], WHO)
    must(o["인원"] == 2 and o["인물"] == ["sae", WHO.get("sin", "sin")] and o["구도_꼬리표"] == "1girl, 1boy, 2 people" and "arms up" in o.get("몸짓_꼬리표", "")
         and o.get("인물지시어_뺌") and o["_컷"]["배우번호"] == [1, 2] and "solo" not in o["공통"], f"03-6 배우 층 주문: 인원·인물 수 꼬리표·몸짓·배우번호 ({o['구도_꼬리표']} · {o.get('몸짓_꼬리표')})")
    # 먼 콘티 인물: broker 를 콘티에 넣으면 지우지 않고 「먼배우」 층으로 가름(키비 0.125 < 1/6)
    info2 = {"폴더": out, "크기": [W, H], "걸림": []}
    act_layers(pre, out, "부동산앞_컷k03f_배우", A, dict(cast, 이름=["sae", "sin", "broker"]), info2)
    gf = _img(os.path.join(out, "부동산앞_컷k03f_먼배우_가림.png"), "L") > 0
    must(info2.get("먼사람") == ["broker"] and info2["사람"] == ["sae", "sin"] and gf[130, 154] and not gf[100, 60] and info2["먼배우번호"] == [4] and not info2["뺀인형"],
         f"먼 콘티 인물은 배우 층과 따로 「먼배우」 층(조건 그림·번호 따로) ({info2.get('먼사람')} {info2.get('먼배우번호')})")
    # 보는대상이 안 보이면 그리기 전에 걸림
    info3 = {"폴더": out, "크기": [W, H], "걸림": []}
    act_layers(pre, out, "부동산앞_컷k03f_배우", A, dict(cast, 보는대상=["sin", "eomma"]), info3)
    must(str(info3.get("배우걸림", "")).startswith("보는대상이 뼈대 컷에 안 보임"), f"보는대상 안 보임 → 배우걸림 ({info3.get('배우걸림')})")
    info4 = {"폴더": out, "크기": [W, H], "걸림": []}   # 긴급 A1_03(k03c): 소품·좌표 보는대상은 사람이 아님 — 배우걸림 없음
    act_layers(pre, out, "부동산앞_컷k03f_배우", A, dict(cast, 보는대상=["계약서", [2.6, 3.1, 0.9], "sae.손가락"]), info4)
    must(not info4.get("배우걸림") and info4["인형대조"]["빠짐"] == [], f"소품·좌표 보는대상 → 배우걸림 없음 ({info4.get('배우걸림')} · {info4.get('인형대조')})")


def selftest():
    import ast, tempfile
    import numpy as np
    from PIL import Image
    bad = []
    def must(c, m): print(("통과 " if c else "실패 ") + m, flush=True); c or bad.append(m)
    d = tempfile.mkdtemp(prefix="컷그리기_"); old = dict(os.environ)
    os.environ.update(JJ_ART=d)
    W, H = 192, 144
    try:
        # 컷표(저장소 컷표의 앞부분 꼴 그대로 — 02-4 오프닝, 03-1 정경 훑기 …)
        def cut(c, g, kind, grade, t0, ln, cam=None): return {"컷": c, "갈래": kind, "그림": g, "등급": grade, "시작초": t0, "길이초": ln, "카메라": cam or {"종류": "고정"}}
        cuts = [cut("02-4", "k02d", "오프닝", "조정", 21.79, 3.59),
                cut("03-1", "k03a", "정경", "다시 그리기", 25.38, 9.38, {"종류": "훑기", "path": [[0.5, 0.0], [0.5, 1.0]], "s": 1.06, "step": 2, "ease": "양쪽"}),
                cut("03-4", "k03d", "감정", "다시 그리기", 34.75, 9.79), cut("03-5", "k03e", "대사", "다시 그리기", 44.54, 3.38),
                cut("03-6", "k03f", "해설", "다시 그리기", 47.92, 4.92), cut("03-7", "k03h", "감정", "다시 그리기", 52.83, 4.12),
                cut("03-8", "k03i", "해설", "다시 그리기", 56.96, 5.58, {"종류": "밀기", "to": [0.5, 0.5], "s0": 1.0, "s1": 1.04, "kind": "천천히"}),
                cut("04-1", "k04a", "정경", "조정", 62.54, 5.0)]
        _dump(os.path.join(d, "시사", "s01L_시사_컷표.json"), {"화": "s01L", "총초": 70, "컷": cuts, "자막": [], "효과음": []})
        _dump(os.path.join(d, "시사", "s01L_편집목록.json"), {"컷": [{"컷": c["컷"], "효과": [{"부품": "번쩍"}] if c["컷"] == "03-5" else []} for c in cuts]})
        pics = {c["그림"]: {"장소": "아파트앞" if c["그림"] == "k04a" else "부동산앞", "배치인물": ["sae", "rang"], "얼굴": ["sae"]} for c in cuts}
        gp = os.path.join(d, "구성.json"); _dump(gp, {"그림": pics}); os.environ["JJ_컷그리기_구성"] = gp
        rv = {"k03a": "배경만", "k03d": "배경만", "k03e": "배경만", "k03f": "인물만", "k03h": "배경만"}   # k03i 는 대상 없음 → 모름(둘 다)
        _dump(os.path.join(d, "점검", "검수_s01L_컷별.json"), {"컷": {k: {"등급": "다시 그리기", "대상": v} for k, v in rv.items()}})
        _dump(os.path.join(d, "세트", "s01L_부동산앞.json"), {"방": {}, "시간대": ["낮"], "컷카메라": {k: {"크기": "원경" if k == "k03a" else "허리", "각도": "눈높이"} for k in rv}})
        # 가짜 뼈대 컷(뼈대시험 --전체 꼴): k03a·k03d·k03f·k03i 통과, k03e 불합격, k03h 없음
        root = os.path.join(d, "입체", "뼈대시험", "부동산앞_낮"); full = os.path.join(root, "전체"); os.makedirs(full)
        rows_ = []
        for pic in ("k03a", "k03d", "k03e", "k03f", "k03i"):
            cid = f"부동산앞_컷{pic}"; pre = os.path.join(full, cid)
            e = np.zeros((H, W), np.uint8); e[::12, :] = 255; e[:, ::16] = 255
            cel = np.full((H, W, 3), 200, np.uint8); cel[e > 0] = (30, 30, 30)
            A = np.zeros((H, W, 3), np.uint8); A[40:130, 80:120, 0] = 1; A[40:130, 80:120, 1] = 1; A[40:62, 86:114, 1] = FACE_PART + 1   # 사람 0, 얼굴 부위
            # 셀은 블렌더가 인형을 세우기 전에 찍음(set_blender.main → doll_passes 순서) → 인형 없는 세트. 인형 색(분홍)은 배우B 에만.
            B = np.zeros((H, W, 3), np.uint8); B[40:130, 80:120] = (250, 30, 200)
            ae = np.zeros((H, W), np.uint8); ae[40, 80:120] = ae[129, 80:120] = 255; ae[40:130, 80] = ae[40:130, 119] = 255
            dep = np.zeros((H, W, 3), np.uint8); dep[40:130, 80:120] = 180
            for s, im in (("_셀.png", cel), ("_깊이8.png", np.full((H, W, 3), 90, np.uint8)), ("_윤곽.png", e), ("_배우A.png", A), ("_배우B.png", B),
                          ("_배우깊이8.png", dep), ("_배우윤곽.png", ae)):
                Image.fromarray(im).save(pre + s)
            _dump(pre + "_배우뼈대.json", {"사람": [{"누구": "sae"}]})
            rows_.append({"컷": cid, "통과": pic != "k03e", "실패": [] if pic != "k03e" else ["sae: 발바닥 닿음"]})
        _dump(os.path.join(root, "시험기록.json"), {"전체": {"컷": rows_}})
        # 세트일괄이 칠한 부동산앞 각도 그림(칠 결 참고)
        ref = os.path.join(d, "결과", "s01L_세트일괄1201_211127", "완성", "s01L_세트부동산앞낮-부동산앞_대원경-칠35.png"); os.makedirs(os.path.dirname(ref))
        Image.new("RGB", (W, H), (120, 160, 200)).save(ref)
        os.makedirs(os.path.join(d, "요청", "끝"), exist_ok=True); os.makedirs(os.path.join(d, "상비요청"), exist_ok=True)
        mode = {"배경실패": set(), "배우실패": set(), "첫장실패": False, "세번째": set(), "경계": set()}
        DF = _df(); real_check = DF.check_order

        def check_forced(o, png, ART=None, L=None):   # 경계 갈래 시험: 숫자로 경계 그림을 만들기 어려워 판정만 억지로 경계(나머지는 진짜 검사)
            r_ = real_check(o, png, ART, L); g_ = o["_컷"]
            if (g_["그림"], g_["층"], g_["차수"]) in mode["경계"]: r_ = dict(r_, 판정="경계", 경계=["(시험) 억지 경계"], 걸림=[], 통과=False, 항목=[])
            return r_
        DF.check_order = check_forced
        eyeq = lambda iid: os.path.join(d, "기록", "눈검수대기", iid + ".json")

        def answer(r_, verdict):   # 눈 검수 요원 흉내: 답을 쓰고 요청서의 「답한뒤」를 요청 줄에 넣음
            _dump(os.path.splitext(r_["그림"])[0] + "_눈검수.json", {"판정": verdict, "결함": [], "한줄": "시험"})
            nxt = (_load(eyeq(r_["id"])) or {}).get("답한뒤"); put_requests([(f"9_눈검수답_{r_['id'][-20:]}", nxt)]); return nxt

        def fake_painter(rn):
            od = _load(os.path.join(d, "주문", rn + ".json"), {}); out = os.path.join(d, "결과", rn, "완성"); os.makedirs(out, exist_ok=True)
            for o in od.get("주문", []):
                dst = os.path.join(out, o["id"] + ".png")
                if os.path.exists(dst): continue
                g = o["_컷"]; f = os.path.join(d, g["폴더"].replace("/", os.sep), g["각도"])
                lose = (g["그림"] in mode[g["층"] + "실패"] and (g["차수"] == 0 or mode.get("다시도실패"))) or (mode["첫장실패"] and g["그림"] == "k03a" and g["차수"] == 0)
                if lose: Image.new("RGB", (W, H), (180, 180, 180)).save(dst)
                elif g["층"] == "배경": shutil.copyfile(f + "_셀.png", dst)
                else:
                    a_ = np.full((H, W, 3), 255, np.uint8); a_[40:130, 80:120] = (230, 180, 150); a_[np.asarray(Image.open(f + "_윤곽.png").convert("L")) > 0] = 0
                    a_[40:46, 80:84] = 255   # 몸이 인형 가림보다 조금 작음(모서리 흰 바탕) — 알파는 그린 몸만
                    if (g["그림"], g["차수"]) in mode["세번째"]: a_[20:70, 20:50] = (120, 90, 60)   # 인형 밖 세 번째 형체(03-6 꼴)
                    Image.fromarray(a_).save(dst)
                _dump(dst[:-4] + ".json", {"걸린초": 30.0, "배경조건": ["깊이", "윤곽"], "색밑그림": g["세기"] if g["층"] == "배경" else None})

        def pump(limit=40):
            ran = []
            for _ in range(limit):
                q = sorted(glob.glob(os.path.join(d, "요청", "*.json")), key=os.path.getmtime)
                if not q: break
                p = q[0]; j = _load(p); shutil.move(p, os.path.join(d, "요청", "끝", os.path.basename(p))); ran.append(os.path.basename(p)[:-5])
                if j.get("작업") == "그리기": fake_painter(j["회차"])
                elif j.get("파일") == "컷그리기요청": main(j["인자"])
            return ran

        # 계획
        rows, meta = plan("s01L", [])
        must([r["컷"] for r in rows] == ["03-1", "03-4", "03-5", "03-6", "03-7", "03-8", "04-1", "02-4"], f"컷표 차례 03-1 → … → 04-1, 오프닝은 맨 뒤 {[r['컷'] for r in rows]}")
        R_ = {r["컷"]: r for r in rows}
        must(R_["03-1"]["칸단위"] == 2 and "카메라 훑기" in R_["03-1"]["칸단위까닭"] and R_["03-1"]["층"] == ["배경"], f"03-1 정경 훑기: 2칸(실제 이동량 0.057 ÷ 9.38초 — 느린 카메라)·배경 층만 ({R_['03-1']['칸단위까닭']})")
        # 컷 순서(2026-12-02): 앞 조각이 뼈대를 기다리는 동안에만 뒤 조각 하나를 당겨 그림 · 그 뒤 조각은 미뤄 앞 조각이 준비되면 먼저 그려지게
        pr_ = [{"차례": 0, "컷": "03-1", "건너뜀": WAIT_RIG + "(x)", "뼈대대기": True, "층": []}, {"차례": 1, "컷": "03-4", "건너뜀": None, "층": ["배경"], "그릴장수": 1},
               {"차례": 2, "컷": "10-1", "건너뜀": None, "층": ["배경"], "그릴장수": 1}, {"차례": 3, "컷": "11-1", "건너뜀": None, "층": ["배우"], "그릴장수": 1}]
        pull_ahead(pr_)
        must(not pr_[1]["건너뜀"] and pr_[2]["층"] == [] and pr_[2].get("미룸") and pr_[3].get("미룸"),
             "앞 컷(03-1)이 뼈대 기다림 → 같은 조각 03 은 그리고, 뒤 조각(10·11)은 미룸(03 이 준비되면 먼저)")
        pr_ = [{"차례": 0, "컷": "03-1", "건너뜀": WAIT_RIG + "(x)", "뼈대대기": True, "층": []}, {"차례": 2, "컷": "10-1", "건너뜀": None, "층": ["배경"], "그릴장수": 1},
               {"차례": 3, "컷": "10-2", "건너뜀": None, "층": ["배경"], "그릴장수": 1}, {"차례": 4, "컷": "11-1", "건너뜀": None, "층": ["배경"], "그릴장수": 1}]
        pull_ahead(pr_)
        must(pr_[1]["층"] and pr_[2]["층"] and pr_[3].get("미룸"), "앞 조각이 기다리면 뒤 조각은 하나(10)만 당겨 그림 — 11 은 다음 묶음")
        pr_ = [{"차례": 0, "컷": "03-1", "건너뜀": None, "층": ["배경"]}, {"차례": 1, "컷": "10-1", "건너뜀": None, "층": ["배경"]}]
        pull_ahead(pr_); must(not any(r.get("미룸") for r in pr_), "기다리는 앞 컷이 없으면 컷표 순서 그대로 모두")
        must(R_["03-4"]["칸단위"] == 2 and R_["03-6"]["칸단위"] == 3 and R_["03-8"]["칸단위"] == 2, "칸단위: 감정 2 · 정지 해설 3 · 천천히 밀기 2")
        must((R_["03-5"].get("배경만뼈대") and R_["03-5"]["층"] == ["배경"] or str(R_["03-5"]["건너뜀"] or "").startswith(("뼈대 컷 불합격", WAIT_RIG))) and R_["03-7"]["건너뜀"].startswith("뼈대 컷 없음"),
             "뼈대 불합격 컷: 배경만 그리는 컷은 배경 지도가 있으면 그림(2026-12-02) · 아니면 까닭을 남기고 건너뜀 · 없음 컷은 건너뜀")
        must(R_["04-1"]["건너뜀"].startswith("이미 합격·조정") and R_["02-4"]["건너뜀"].startswith("이미 합격·조정"), "등급 조정 컷은 건너뜀(공정우선순위와 같은 기준)")
        must(R_["03-6"]["층"] == ["배우"] and R_["03-8"]["층"] == ["배경", "배우"], "검수 대상 → 층(인물만 → 배우 · 대상 모름 → 둘 다)")
        must(all(r["그릴장수"] <= 2 for r in rows), "새로 그리는 그림은 컷마다 층당 한 장(칸단위만큼 더 그리지 않음)")
        # 지도 준비 ①: 뼈대 컷 셀에 인형이 없으면(코드상 늘 그럼) 메우지 않고 그대로 복사 — 건물·가로수 선이 인형 뒤에도 남음
        inf = prep({"장소": "부동산앞", "시간": "낮", "폴더": full, "cid": "부동산앞_컷k03a"}, "s01L")
        src_cel = np.asarray(Image.open(os.path.join(full, "부동산앞_컷k03a_셀.png")).convert("RGB"))
        bc = np.asarray(Image.open(os.path.join(inf["폴더"], inf["배경"] + "_셀.png")).convert("RGB"))
        be = np.asarray(Image.open(os.path.join(inf["폴더"], inf["배경"] + "_윤곽.png")).convert("L"))
        must(inf["지운비율"] == 0.0 and (bc == src_cel).all() and be[40:130, 80:120].any() and "인형 없음" in inf["배경출처"] and not inf["걸림"],
             f"인형 없는 원지도는 메우지 않고 복사(인형 뒤 세트 선 살아 있음) — {inf['배경출처']}")
        # 셀에 인형이 찍힌 원지도(옛 꼴)는 예전처럼 둘레 색으로 메우고 「세트찍기부터」 걸림을 적음
        orig = os.path.join(d, "입체", "옛뼈대"); os.makedirs(orig)
        for s_ in RIG_FILES: shutil.copyfile(os.path.join(full, "부동산앞_컷k03a" + s_), os.path.join(orig, "부동산앞_컷k03a" + s_))
        oc = src_cel.copy(); oc[40:130, 80:120] = (250, 30, 200); Image.fromarray(oc).save(os.path.join(orig, "부동산앞_컷k03a_셀.png"))
        inf2 = prep({"장소": "부동산앞", "시간": "옛", "폴더": orig, "cid": "부동산앞_컷k03a"}, "s01L")
        bc2 = np.asarray(Image.open(os.path.join(inf2["폴더"], inf2["배경"] + "_셀.png")).convert("RGB"))
        must(not ((bc2[60:110, 90:110] == (250, 30, 200)).all(-1)).any() and inf2["지운비율"] > 0 and any("세트찍기" in w for w in inf2["걸림"]),
             f"인형이 찍힌 셀만 메움 + 걸림(지운 비율 {inf2['지운비율']})")
        # 결함검사를 못 함(도구·합격선 「결함」 없음) → 선따름 통과여도 보류 + 판단필요, 층은 다시 그리지도 채택하지도 않음
        r0 = {"그려짐": True, "통과": True, "걸림": [], "id": "보류시험", "세기": 0.35, "선따름": 0.95}; _no_check(r0, "합격선.json 에 「결함」 항목 없음", "시험묶음")
        jd0 = _load(os.path.join(d, "기록", "공정_판단필요.json"), {}) or {}
        st0 = {"묶음": "시험묶음", "층": {"k9|배경": {"그림": ["보류시험"], "차례": 0}}, "그림": {"보류시험": r0}}
        must(not r0["통과"] and r0.get("보류") and any(x["요청"] == "컷그리기_결함검사없음_시험묶음" for x in jd0.get("항목", []))
             and layer_status(st0) == [] and st0["층"]["k9|배경"]["판정"] == "보류", "결함검사 못 함 → 통과 아님·층 보류·판단필요(말없이 선따름만으로 통과시키지 않음)")
        r1 = {"그려짐": True, "통과": False, "걸림": ["선따름 0.5"]}; _no_check(r1, "x", "시험묶음")
        must(not r1.get("보류"), "선따름 미달은 그대로 미달(다시 그리기)")
        # 라마 메우기(2026-12-01): 스위치를 켜면 인형이 찍힌 셀 갈래만 라마로, 실패하면 예전 둘레 색. 모델·장치 대신 가짜 메우기(자식 흐름은 라마메우기 자체검사·재기 몫)
        LM = _lama()
        if LM is not None:
            real_lm = (LM.enabled, LM.fill_file, LM.settings); calls = []
            def fake_fill(img, msk, out, use="밑그림메우기", S=None, grow_n=None, rep=1, only=None):
                calls.append(use)
                if not mode.get("라마됨", True): return {"됨": False, "까닭": "(시험) 1050·DML·CPU 모두 실패"}
                a_ = np.asarray(Image.open(img).convert("RGB")); m_ = np.asarray(Image.open(msk).convert("L").resize(a_.shape[1::-1])) > 127
                o_ = LM.run_lama(LM._FakeSess(), a_, m_); Image.fromarray(o_).save(out); return {"됨": True, "장치": "CPU(시험)", "초": 0.1, "물러남": "CPU 로 물러남 — (시험)"}
            LM.enabled = lambda use, S=None: True; LM.fill_file = fake_fill; LM.settings = lambda path=None: dict(LM.DEFAULT, 켬=True)
            try:
                inf3 = prep({"장소": "부동산앞", "시간": "옛", "폴더": orig, "cid": "부동산앞_컷k03a"}, "s01L")
                bc3 = np.asarray(Image.open(os.path.join(inf3["폴더"], inf3["배경"] + "_셀.png")).convert("RGB"))
                must((inf3.get("라마") or {}).get("됨") and "라마로 메움" in inf3["배경출처"] and not ((bc3[60:110, 90:110] == (250, 30, 200)).all(-1)).any()
                     and any("세트찍기" in w for w in inf3["걸림"]), f"라마 켬: 인형 찍힌 셀은 라마로 메움 ({inf3['배경출처']} · {inf3.get('라마')})")
                n0 = len(calls); inf4 = prep({"장소": "부동산앞", "시간": "낮", "폴더": full, "cid": "부동산앞_컷k03a"}, "s01L")
                must(len(calls) == n0 and inf4["지운비율"] == 0.0, "라마 켬이어도 인형 없는 원지도 갈래는 라마를 안 부름(지금 처방 우선)")
                mode["라마됨"] = False; inf5 = prep({"장소": "부동산앞", "시간": "옛", "폴더": orig, "cid": "부동산앞_컷k03a"}, "s01L")
                must("둘레 색" in inf5["배경출처"] and not (inf5.get("라마") or {}).get("됨"), f"라마 실패 → 예전 둘레 색으로 물러남 ({inf5.get('라마')})")
                mode["라마됨"] = True
                # 배경 층 고치기: 구멍 항목 걸림 → 메우고 다시 잼. 풀리면 고친 그림, 안 풀리면 원본 되돌림
                pngf = os.path.join(d, "결과", "라마시험", "완성", "s01L-k03a-배경.png"); os.makedirs(os.path.dirname(pngf), exist_ok=True)
                pa_ = np.asarray(Image.open(os.path.join(inf["폴더"], inf["배경"] + "_셀.png")).convert("RGB")).copy(); pa_[40:130, 80:120] = (90, 90, 90)
                Image.fromarray(pa_).save(pngf); raw = open(pngf, "rb").read()
                o_ = {"id": "s01L-k03a-배경", "_컷": {"폴더": os.path.relpath(inf["폴더"], d).replace(os.sep, "/"), "각도": inf["배경"], "층": "배경", "그림": "k03a", "컷": "03-1"}}
                seq = {"n": 0, "after": "통과"}
                def chk_seq(o, png, ART=None, L=None):
                    seq["n"] += 1
                    return {"판정": "걸림", "걸림": ["구멍_결무늬비 0.1"], "경계": []} if seq["n"] == 1 else {"판정": seq["after"], "걸림": ["구멍_결무늬비 0.2"] if seq["after"] == "걸림" else [], "경계": []}
                DF.check_order = chk_seq; r_ = {"그려짐": True, "통과": True, "걸림": []}
                d_ = lama_fix(o_, pngf, chk_seq(o_, pngf), r_, DF)
                must(d_["판정"] == "통과" and str(r_.get("라마고침", {}).get("결과", "")).startswith("고침") and open(pngf, "rb").read() != raw
                     and glob.glob(os.path.join(d, "기록", "라마전", "*_라마전.png")), f"배경 고치기: 걸림 → 라마 → 다시 재서 통과면 고친 그림 씀 ({r_.get('라마고침')})")
                d2_ = lama_fix(o_, pngf, {"판정": "걸림", "걸림": ["구멍_결무늬비 0.1"]}, {}, DF)
                must(d2_["판정"] == "걸림", "한 그림에 한 번만(표시 파일이 있으면 다시 안 고침)")
                png2 = pngf.replace("k03a", "k03b"); Image.fromarray(pa_).save(png2); raw2 = open(png2, "rb").read(); seq.update(n=0, after="걸림"); r2_ = {}
                d3_ = lama_fix(dict(o_, id="s01L-k03b-배경"), png2, chk_seq(o_, png2), r2_, DF)
                must(d3_["판정"] == "걸림" and open(png2, "rb").read() == raw2 and "되돌림" in r2_["라마고침"]["결과"], "고쳐도 걸림이면 원본 그대로 되돌리고 예전처럼 다시 그리기")
                seq.update(n=0, after="통과"); png3 = pngf.replace("k03a", "k03c"); Image.fromarray(pa_).save(png3); r3_ = {}
                d4_ = lama_fix(dict(o_, id="x"), png3, {"판정": "걸림", "걸림": ["뭉갬면적 0.2"]}, r3_, DF)
                must(d4_["판정"] == "걸림" and "라마고침" not in r3_, "고치기 항목(구멍·테두리)이 아닌 걸림은 손대지 않음")
                shutil.rmtree(os.path.join(d, "결과", "라마시험"))   # inf3 폴더는 inf2 와 같은 자리 — 아래에서 지움; shutil.rmtree(os.path.join(d, "기록", "라마전"), ignore_errors=True)
            finally:
                LM.enabled, LM.fill_file, LM.settings = real_lm; DF.check_order = check_forced; mode.pop("라마됨", None)
        shutil.rmtree(orig); shutil.rmtree(inf2["폴더"])
        must(inf["얼굴상자"].get(0) == [86, 40, 113, 61], f"얼굴 상자(눈입 초안용) {inf['얼굴상자']}")
        # 시작 → 첫 장
        must(main([]) == 0, "시작")
        st = load_state((_load(P()["지금"]) or {}).get("묶음"))
        o1 = _orders(st["회차"])
        must(st["단계"] == "첫그림" and len(o1) == 1 and o1[0]["_컷"]["컷"] == "03-1" and o1[0]["색밑그림"]["세기"] == 0.35, "첫 장: 03-1 배경 층 세기 0.35 한 장만")
        must(o1[0].get("참고들") and o1[0]["참고들"][0]["그림"] == ref, "03-1(원경): 세트일괄 대원경 그림을 칠 결 참고로")
        fullo = (_load(os.path.join(sdir(st["묶음"]), "전체주문.json")) or {})["주문"]
        must([o["_컷"]["컷"] for o in fullo] == ["03-1", "03-4", "03-5", "03-6", "03-8", "03-8"] and all(o["_컷"]["세기"] in (0.35, 0.6) for o in fullo),
             f"전체 주문: 컷표 차례·층마다 한 장·0.5 없음 {[o['id'][-14:] for o in fullo]}")
        must(all(o.get("걸음") == BG_STEPS == 20 for o in fullo if o["_컷"]["층"] == "배경") and all("걸음" not in o for o in fullo if o["_컷"]["층"] == "배우"),
             "배경 층만 걸음 20(세트일괄.SET_STEPS), 배우 층은 걸음 없음(단계 28 유지)")
        must(not os.listdir(os.path.join(d, "상비요청")) and not any(os.path.basename(p).startswith(("상비_", "0_")) for p in glob.glob(os.path.join(d, "요청", "*.json"))),
             "상비요청 안 건드림 · 요청 이름에 상비_·0_ 없음")
        must(not any(_load(p).get("줄") for p in glob.glob(os.path.join(d, "요청", "*.json"))), "판정 요청은 줄 선언 없음(그림 줄에서 그리기 뒤)")
        must(main([]) == 0 and "끝나지 않은 묶음" in open(P()["글"], encoding="utf-8").read(), "끝나지 않은 묶음이 있으면 새로 시작 안 함")
        must(main(["시작", "--이음"]) == 0 and (_load(P()["지금"]) or {}).get("다음시작") == [["시작", "--이음"]], "자동 시작(--이음)이 묶음 도중에 오면 「다음시작」으로 적어 둠")
        mode["배경실패"] = {"k03d"}; mode["세번째"] = {("k03f", 0)}; mode["경계"] = {("k03i", "배경", 0)}
        ran = pump(); st = load_state(st["묶음"])
        G_ = {v["id"].split("-", 1)[1][-22:]: v for v in st["그림"].values()}
        f1 = next(v for v in st["그림"].values() if v["그림번호"] == "k03f" and v["차수"] == 0)
        must(f1.get("선따름") is not None and (f1.get("결함") or {}).get("판정") == "걸림" and not f1["통과"] and any("인물수초과" in w for w in f1["걸림"])
             and st["층"]["k03f|배우"]["판정"] == "통과" and st["층"]["k03f|배우"]["채택"].endswith("-2차"),
             f"걸림 갈래: 세 번째 형체(선따름은 통과) → 결함 걸림 → 조건 0.8 로 다시 그려 통과 {f1.get('걸림')}")
        a1 = next(v for v in st["그림"].values() if v["그림번호"] == "k03a")
        good_ = [v for v in st["그림"].values() if v["그림번호"] in ("k03a", "k03i") and (v.get("결함") or {}).get("판정") == "통과"]
        must(good_ and all(v["통과"] for v in good_ if v["그림번호"] == "k03a"), "통과 갈래: 멀쩡한 배경(인형 뒤 세트 선 그대로)은 결함 통과")
        must(a1.get("눈검수") == "참고대기" and a1["통과"] and (_load(eyeq(a1["id"])) or {}).get("답한뒤", {}).get("인자") == ["판정", st["묶음"], "눈"],
             "첫 장 관문: 통과여도 눈 검수 한 번(참고 — 흐름은 안 막음, 답한 뒤 「판정 눈」)")
        i1 = next(v for v in st["그림"].values() if v["그림번호"] == "k03i" and v["층"] == "배경")
        must(i1.get("눈검수") == "대기" and st["층"]["k03i|배경"]["판정"] == "눈검수대기" and not any(v["그림번호"] == "k03i" and v["층"] == "배경" and v["차수"] for v in st["그림"].values())
             and os.path.exists(eyeq(i1["id"])) and os.path.exists(eyeq(i1["id"])[:-5] + ".jpg"),
             "경계 갈래: 눈 검수 요청서·비교판만 쓰고 다시 그리지 않음(층 판정 「눈검수대기」)")
        must(st["단계"] == "끝" and st["층"]["k03d|배경"]["판정"] == "통과", "눈 검수 대기가 다른 층의 다시 그리기·묶음 끝내기를 막지 않음")
        must("k03i|배경" in (_load(P()["눈대기"]) or {}) and not any("k03i-배경" in i for b_ in os.listdir(P()["일"]) if b_ != st["묶음"] and os.path.isdir(os.path.join(P()["일"], b_))
             for i in (load_state(b_) or {}).get("그림", {})), "눈 검수 대기 층은 이어 시작한 묶음이 겹쳐 그리지 않음(눈검수대기층.json)")
        answer(a1, "통과"); answer(i1, "통과"); ran2 = pump(); st = load_state(st["묶음"])
        must(any("_눈검수답_" in r for r in ran2) and st["층"]["k03i|배경"]["판정"] == "통과" and (st.get("합성") or {}).get("k03i")
             and st["그림"][a1["id"]].get("눈검수") == "통과" and "k03i|배경" not in (_load(P()["눈대기"]) or {}), f"눈 검수 답(통과) → 「판정 눈」이 반영 → 합성까지 {ran2}")
        must(any(r.startswith("9_조각조립_03_") for r in ran) and (_load(glob.glob(os.path.join(d, "요청", "끝", "9_조각조립_03_*.json"))[0]) or {}).get("인자") == ["조각", "03"],
             f"판정이 끝나면 합격 층이 있는 장면(03)의 조각 조립 요청을 스스로 넣음 {[r for r in ran if '조각' in r]}")
        must(any(r.startswith("9_컷그리기시작_이음_") for r in ran), "묶음이 끝나면 적어 둔 자동 시작을 다시 넣음")
        ce_ = _load(os.path.join(P()["일"], "조각끝_03.json")) or {}
        must(ce_.get("묶음") and "남음" in ce_ and ce_.get("못그린컷") and "03-7" in ce_["못그린컷"] and "03-5" not in ce_["못그린컷"], f"공정표 조립 단계의 준비됨 표시(조각끝_03.json) — 층 셈·못 그린 컷(뼈대 없음 03-7) 포함 · 배경만 그리는 03-5 는 뼈대 불합격이어도 그림(2026-12-02) {ce_}")
        must(st["단계"] == "끝", f"요청 흐름 끝까지: {ran}")
        must(any(r.endswith("_다시1") for r in ran), "미달 층만 다시 한 번")
        Ld = st["층"]["k03d|배경"]
        must(Ld["판정"] == "통과" and Ld["채택"].endswith("다시-칠50"), f"03-4 배경: 0.35 미달 → 0.5 다시에서 통과 ({Ld.get('채택')})")
        must(st["층"]["k03a|배경"]["채택세기"] == 0.35 and not any("k03a" in i and "다시" in i for i in st["그림"]), "03-1: 0.35 통과 → 0.5 안 그림")
        lay = st["층"]["k03f|배우"].get("층그림")
        must(lay and Image.open(lay).mode == "RGBA" and Image.open(lay).getchannel("A").getextrema() == (0, 255), "배우 층: 인형 자리로 오린 투명 층")
        al_ = np.asarray(Image.open(lay).getchannel("A"))
        must(al_[42, 81] == 0 and al_[37, 100] == 0 and al_[80, 100] == 255, "배우 층 알파 = 가림 AND 그린 몸(가림 안 흰 바탕은 투명)")
        comp = (st.get("합성") or {}).get("k03i")
        must(comp and os.path.exists(comp) and not (st.get("합성") or {}).get("k03f"), "두 층 모두 이 묶음에서 합격한 컷(03-8)만 합성")
        ed = _load(os.path.join(d, "눈입", "k03i_설정.json"))
        must(ed and ed["초안"] and ed["눈마스크"]["박스"][2] > 0 and ed["입칸"] == 2, f"눈입 설정 초안(없을 때만) {ed and ed['눈마스크']}")
        book = _load(P()["장부"]); must({"k03a|배경", "k03d|배경", "k03f|배우", "k03i|배경", "k03i|배우"} <= set(book), "합격 장부")
        al = _load(os.path.join(d, "기록", "알림대기", f"컷그리기_{st['묶음']}.json"))
        must(al and al["보낼때이후"] >= time.strftime("%Y-%m-%d 08:00:00") and len(al["글"].splitlines()) <= 6, "알림 대기 글(8시 이후·6줄 이내)")
        must(os.path.exists(os.path.join(d, "기록", "컷그리기_최근.md")) and os.path.exists(os.path.join(sdir(st["묶음"]), "계획.md")), "요약표·계획표")
        # 이미 합격 → 건너뜀
        must(main([]) == 1 and "그릴 것 없음" in (_load(os.path.join(P()["일"], max(b for b in os.listdir(P()["일"]) if os.path.isdir(os.path.join(P()["일"], b))) + ".json")) or {}).get("알림", ""),
             "다시 돌리면 이미 합격한 층은 모두 건너뜀")
        # 연속 미달 3장 → 다시 그리기 멈춤
        os.remove(P()["장부"]); mode.update(배경실패={"k03a", "k03d", "k03i"}, 첫장실패=False)
        mode["배경실패"] = {"k03d", "k03i"}; _dump(os.path.join(d, "점검", "검수_s01L_컷별.json"), {"컷": {k: {"등급": "다시 그리기", "대상": "배경만"} for k in ("k03a", "k03d", "k03f", "k03i")}})
        mode["배경실패"] = {"k03d", "k03f", "k03i"}
        main(["--새로"]); ran = pump()
        bids = sorted(b for b in os.listdir(P()["일"]) if os.path.isdir(os.path.join(P()["일"], b))); st3 = load_state(bids[-1])
        must(not any("_다시1" in r for r in ran) and "이어짐" in ((_load(os.path.join(P()["일"], bids[-1] + ".json")) or {}).get("알림") or ""),
             f"배경 층 미달 3장 연속 → 다시 그리기 없이 멈춤({ran[-1]})")
        # 첫 장 0.35 미달 → 0.5 한 장 → 통과하면 나머지
        os.remove(P()["장부"]); mode.update(배경실패=set(), 첫장실패=True)
        main(["--새로", "--끝컷", "03-4"]); ran = pump()
        bids = sorted(b for b in os.listdir(P()["일"]) if os.path.isdir(os.path.join(P()["일"], b))); st4 = load_state(bids[-1])
        must(st4["층"]["k03a|배경"]["채택"].endswith("다시-칠50") and st4["층"]["k03d|배경"]["판정"] == "통과" and any(r.endswith("_전체") for r in ran),
             f"첫 장 0.35 미달 → 0.5 한 장 통과 → 나머지 진행 ({st4['층']['k03a|배경'].get('채택')})")
        # 첫 장이 0.5 도 미달 → 전체 보류
        os.remove(P()["장부"]); mode.update(첫장실패=False, 배경실패={"k03a"}, 다시도실패=True)
        main(["--새로", "--끝컷", "03-4"]); ran = pump()
        bids = sorted(b for b in os.listdir(P()["일"]) if os.path.isdir(os.path.join(P()["일"], b)))
        must("전체 보류" in ((_load(os.path.join(P()["일"], bids[-1] + ".json")) or {}).get("알림") or "") and not any(r.endswith("_전체") for r in ran), "첫 장이 0.5 도 미달 → 전체 보류")
        # 첫 장이 결함 경계 → 0.5 로 다시 그리지 않고 눈 검수 답을 기다림 → 답 통과면 나머지 → 다른 층 경계 → 답 걸림이면 끝난 묶음에 새 회차로 한 번 다시
        if os.path.exists(P()["장부"]): os.remove(P()["장부"])
        mode.update(배경실패=set(), 다시도실패=False, 첫장실패=False, 세번째=set(), 경계={("k03a", "배경", 0), ("k03d", "배경", 0)})
        main(["--새로", "--끝컷", "03-4"]); ran = pump()
        bid5 = (_load(P()["지금"]) or {}).get("묶음"); st5 = load_state(bid5)
        a5 = st5["그림"].get(st5["첫그림"]) or {}
        must(st5["단계"] == "첫그림" and a5.get("눈검수") == "대기" and not any("첫장0" in r or r.endswith("_전체") for r in ran)
             and (_load(eyeq(a5["id"])) or {}).get("답한뒤", {}).get("인자") == ["판정", bid5, "첫장"], f"첫 장 경계 → 다시 그리지 않고 눈 검수 대기 {ran}")
        answer(a5, "통과"); ran = pump(); st5 = load_state(bid5)
        d5 = next(v for v in st5["그림"].values() if v["그림번호"] == "k03d")
        must(any(r.endswith("_전체") for r in ran) and st5["단계"] == "끝" and st5["층"]["k03d|배경"]["판정"] == "눈검수대기", f"첫 장 답 통과 → 나머지 그림 · 03-4 는 눈 검수 대기 {ran}")
        answer(d5, "걸림"); ran = pump(); st5 = load_state(bid5)
        must(any(r.endswith("_다시1") for r in ran) and st5["층"]["k03d|배경"]["판정"] == "통과" and st5["층"]["k03d|배경"]["채택"].endswith("다시-칠50") and st5["단계"] == "끝",
             f"눈 검수 답 걸림 → 새 회차로 0.5 한 번 다시 → 통과 {ran}")
        s5 = open(os.path.join(P()["일"], bid5 + ".md"), encoding="utf-8").read()
        j5 = next(r for r in (_load(os.path.join(P()["일"], bid5 + ".json")) or {})["컷"] if r["컷"] == "03-4")
        must("| 결함 |" in s5 and "합격선 결함 판 3" in s5 and str(j5["결함"].get("배경")).startswith("통과"), f"요약표에 결함 열·결함 판 {j5['결함']}")
        mode["경계"] = set()
        # 뼈대 기록이 아직 없는 장소 → 「그릴 컷 0」으로 끝내지 않고 뼈대시험을 넣고 기다림(2026-12-01)
        if os.path.exists(P()["장부"]): os.remove(P()["장부"])
        mode.update(배경실패=set(), 다시도실패=False, 첫장실패=False)
        _dump(os.path.join(d, "점검", "검수_s01L_컷별.json"), {"컷": {"k04a": {"등급": "다시 그리기", "대상": "배경만"}}})
        _dump(os.path.join(d, "세트", "s01L_아파트앞.json"), {"방": {}, "시간대": ["낮"], "컷카메라": {"k04a": {"크기": "원경", "각도": "눈높이"}}})
        for f_ in glob.glob(os.path.join(d, "요청", "*.json")): os.remove(f_)
        rng = ["--새로", "--컷", "04-1", "--끝컷", "04-1"]
        bones = lambda: [os.path.basename(f_) for f_ in glob.glob(os.path.join(d, "요청", "*.json")) if (_load(f_) or {}).get("파일") == "뼈대시험"]
        rc = main(rng); last = lambda: _load(os.path.join(P()["일"], max(b for b in os.listdir(P()["일"]) if os.path.isdir(os.path.join(P()["일"], b))) + ".json")) or {}
        must(rc == 0 and "뼈대 기다림" in (last().get("알림") or "") and "그릴 것 없음" not in (last().get("알림") or ""), f"뼈대 기록 없음 → 기다림(그릴 컷 0 으로 안 끝냄) {last().get('알림')}")
        must(bones() == ["9_뼈대첫장_아파트앞_낮.json"] and _load(os.path.join(d, "요청", bones()[0]))["인자"] == ["아파트앞", "낮"], f"뼈대시험 첫 장 요청을 넣음 {bones()}")
        main(rng); must(len(bones()) == 1 and _load(os.path.join(P()["일"], "뼈대대기.json"))["횟수"] == 2, "같은 뼈대 요청을 겹쳐 넣지 않음(횟수 2)")
        os.remove(os.path.join(d, "요청", bones()[0])); _dump(os.path.join(d, "입체", "뼈대시험", "아파트앞_낮", "뼈대", "합격판정.json"), {"통과": True})
        main(rng); must(bones() == ["9_뼈대전체_아파트앞_낮.json"] and _load(os.path.join(d, "요청", bones()[0]))["인자"] == ["아파트앞", "낮", "--전체"], f"첫 장이 합격했으면 --전체 요청 {bones()}")
        os.remove(os.path.join(d, "요청", bones()[0]))
        must(main(rng) == 1 and "더 기다리지 않음" in (last().get("알림") or "") and not bones(), "네 번째에도 기록이 없으면 멈추고 알림(무한 반복 막기)")
        # 뼈대 기록이 생기면(뼈대시험 --전체 끝) 그림
        rp = os.path.join(d, "입체", "뼈대시험", "아파트앞_낮"); fp = os.path.join(rp, "전체"); os.makedirs(fp, exist_ok=True)
        for s_ in RIG_FILES: shutil.copyfile(os.path.join(full, "부동산앞_컷k03a" + s_), os.path.join(fp, "아파트앞_컷k04a" + s_))
        _dump(os.path.join(rp, "시험기록.json"), {"전체": {"컷": [{"컷": "아파트앞_컷k04a", "통과": True, "실패": []}]}})
        must(main(["시작", "--이음", "--컷", "04-1", "--끝컷", "04-1"]) == 0 and not os.path.exists(os.path.join(P()["일"], "뼈대대기.json")), "기록이 생기면 시작 · 뼈대대기 표시 지움")
        ran = pump(); must(any(r.startswith("9_조각조립_04_") for r in ran), f"04-1 그린 뒤 조각 04 조립 요청 {ran[-3:]}")
        # 잠금
        with Lock():
            try:
                with Lock(): must(False, "잠금 두 번")
            except Busy: must(True, "같은 때 두 번 못 돎(잠금)")
        open(P()["잠금"], "w").write(json.dumps({"pid": 999999, "때": time.time()}))
        with Lock(): must(True, "죽은 프로세스의 잠금은 치우고 잡음")
        # 창 없음: 자식 프로세스를 띄우지 않음
        tree = ast.parse(open(os.path.abspath(__file__), encoding="utf-8").read())
        names = {n.names[0].name for n in ast.walk(tree) if isinstance(n, ast.Import)} | {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        calls = {f"{n.func.value.id}.{n.func.attr}" for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name)}
        must("subprocess" not in names and not ({"os.system", "os.startfile", "os.popen"} & calls), "자식 프로세스·창을 띄우지 않음")
        cast_selftest(d, must)
    finally:
        try: DF.check_order = real_check
        except NameError: pass
        os.environ.clear(); os.environ.update(old)
        print("임시 폴더", d); shutil.rmtree(d, ignore_errors=True)
    print("시험", "전부 통과" if not bad else f"실패 {len(bad)}: {bad}"); return 1 if bad else 0


# ───────────────────────── 입구 ─────────────────────────
def main(a):
    a = list(a)
    c = a[0] if a and not a[0].startswith("--") else "시작"
    if c == "자체검사": return selftest()
    if c == "상태": return cmd_status(a)
    if c not in ("시작", "판정", "계획"): print(__doc__); return 2
    try:
        with Lock():
            if c == "판정": return cmd_judge(a)
            if c == "계획": return cmd_plan(a[1:])
            return cmd_start(a[1:] if a and a[0] == "시작" else a)
    except Busy as e:
        if c == "판정" and len(a) > 1:   # 고리가 끊기지 않게 같은 요청을 다시 넣음
            put_requests([(f"9_컷그리기판정_{a[1]}_다시넣음_{int(time.time()) % 100000}", {"작업": "실행", "파일": "컷그리기요청", "인자": a})])
        log(f"{c}: {e} — 건너뜀"); return 0
    except Exception as e:
        import traceback
        log(f"{c} 실패: {type(e).__name__} {e}"); traceback.print_exc(); return 4


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
