# -*- coding: utf-8 -*-
"""전 부서 자산 점검 — 한 화의 각본·주문·배치를 읽어 갈래별 「필요 / 있음 / 빠짐」 표를 낸다.

읽는 것
  art/자산점검표.json                     갈래 체계와 갈래마다 「찾기」 규칙
  tools/art/애니*/<화>_각본.json           장면·인물·연기·동작·효과음·음악·화면메모 (art/각본/ 도 찾음)
  tools/art/애니*/<화>_성우연출.json, <화>_효과음배치.json
  art/주문/<화>_배경.json, art/주문/<화>동작_화그림.json
  art/배치_동작/<화>_*.json, art/배치_동작/동작사용대장.json
  art/인물/*.json, art/배경/*.md, art/음악/<화앞3자>.md, tools/art/소품목록.json
  art/점검/<대장>.json                     갈래별 담당이 채우는 대장(없으면 「대장 없음」)

쓰는 것(--저장)
  art/점검/_결과/<화>_자산점검.json, .md

쓰기
  python 자산점검.py s01L            표만 찍음
  python 자산점검.py s01L --저장     결과 파일도 씀
  python 자산점검.py 자체검사
"""
import glob
import json
import os
import re
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
해설류 = {"해설", "내레이션"}


# ── 읽기 ────────────────────────────────────────────────────────────────────
def 읽기(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def 첫파일(root, 틀들):
    for t in 틀들:
        hit = sorted(glob.glob(os.path.join(root, t)))
        if hit:
            return hit[0]
    return None


def 컷장면(컷):
    m = re.match(r"k(\d{2})", str(컷))
    return int(m.group(1)) if m else None


class 화자료:
    def __init__(self, 화, root=ROOT):
        self.화, self.root = 화, root
        self.못찾음 = []
        p = 첫파일(root, [f"tools/art/애니*/{화}_각본.json", f"art/각본/{화}_각본.json"])
        self.각본 = 읽기(p) if p else None
        self.각본경로 = p
        if not p:
            self.못찾음.append(f"{화}_각본.json")
        self.장면 = (self.각본 or {}).get("장면", [])
        p = 첫파일(root, [f"art/주문/{화}_배경.json"])
        self.배경주문 = 읽기(p).get("주문", []) if p else []
        if not p:
            self.못찾음.append(f"art/주문/{화}_배경.json")
        p = 첫파일(root, [f"art/주문/{화}동작_화그림.json"])
        self.동작주문 = 읽기(p).get("그림", []) if p else []
        self.배치 = {}
        for p in sorted(glob.glob(os.path.join(root, f"art/배치_동작/{화}_*.json"))):
            self.배치[os.path.basename(p)[len(화) + 1:-5]] = 읽기(p)
        p = os.path.join(root, "art/배치_동작/동작사용대장.json")
        self.동작대장 = 읽기(p) if os.path.exists(p) else {}
        p = 첫파일(root, [f"tools/art/애니*/{화}_성우연출.json"])
        self.성우 = 읽기(p) if p else {}
        p = 첫파일(root, [f"tools/art/애니*/{화}_효과음배치.json"])
        self.효과음배치 = 읽기(p) if p else {}
        self.인물들 = []
        for p in sorted(glob.glob(os.path.join(root, "art/인물/*.json"))):
            try:
                self.인물들.append(읽기(p))
            except Exception:
                pass
        self.배경설정 = [os.path.basename(p)[:-3] for p in glob.glob(os.path.join(root, "art/배경/*.md")) if not os.path.basename(p).startswith("_")]
        p = os.path.join(root, f"art/음악/{화[:3]}.md")
        self.음악글 = open(p, encoding="utf-8").read() if os.path.exists(p) else ""
        p = os.path.join(root, "tools/art/소품목록.json")
        self.소품목록 = 읽기(p).get("대상", []) if os.path.exists(p) else []

    # 장면 하나의 모든 글
    def 장면글(self, s):
        쪽 = [s.get("장소", ""), s.get("시간대", ""), s.get("연기", ""), s.get("음악", "")]
        쪽 += [str(x) for x in s.get("동작", [])] + [str(x) for x in s.get("효과음", [])]
        쪽 += [m.get("컷", "") for m in s.get("화면메모", []) if isinstance(m, dict)]
        return " ".join(쪽)

    def 인물파일(self, 이름):
        for d in self.인물들:
            if 이름 in (d.get("id"), d.get("그림id"), d.get("이름")) or 이름 in d.get("별칭", []):
                return d
        return None

    def 등장인물(self):
        """이름 → 등장 장면 번호 목록"""
        out = {}
        for s in self.장면:
            for n in s.get("인물", []):
                if n not in 해설류:
                    out.setdefault(n, set()).add(s["번호"])
        for 장소, d in self.배치.items():
            for 장 in d.get("장", []):
                for p in 장.get("인물", []):
                    n = p.get("누구")
                    if n and n not in 해설류:
                        out.setdefault(n, set()).add(컷장면(장.get("id")))
        return {k: sorted(x for x in v if x is not None) for k, v in out.items()}

    def 대사수(self):
        out = {}
        for s in self.장면:
            for 줄 in s.get("줄", []):
                n = 줄.get("누가")
                if n:
                    out[n] = out.get(n, 0) + 1
        return out


# ── 필요 찾기 방식들: 각 방식은 [항목] 을 돌려줌. 항목 = {이름, 어디, 있음(bool), 근거} ─────────────
def 항목(이름, 어디, 있음, 근거=""):
    return {"이름": 이름, "어디": 어디, "있음": bool(있음), "근거": 근거}


def _부품있음(root, 지정):
    if not 지정:
        return False, ""
    경로, _, 이름 = 지정.partition(":")
    p = os.path.join(root, 경로)
    if not os.path.exists(p):
        return False, ""
    글 = open(p, encoding="utf-8").read()
    ok = (not 이름) or re.search(r"(const|function|let)\s+" + re.escape(이름) + r"\b", 글) is not None
    return ok, (지정 if ok else "")


def 찾기_낱말(C, 규칙, 주의):
    out = []
    부품 = 규칙.get("부품", {})
    주문낱말 = 규칙.get("주문낱말", {})
    for s in C.장면:
        글 = C.장면글(s)
        for 표시, 낱말들 in 규칙["낱말"].items():
            if any(w in 글 for w in 낱말들):
                ok, 근거 = _부품있음(C.root, 부품.get(표시))
                if not ok and 표시 in 주문낱말:
                    hits = [o["id"] for o in C.배경주문 if 컷장면(o.get("컷", [""])[0]) == s["번호"] and 주문낱말[표시] in o.get("지시어_추가", "")]
                    if hits:
                        ok, 근거 = True, f"배경 주문 문장({len(hits)}컷)"
                out.append(항목(표시, f"장면{s['번호']}", ok, 근거))
    return out


def 찾기_인물(C, 규칙, 주의):
    out = []
    for n, 장면들 in C.등장인물().items():
        d = C.인물파일(n)
        out.append(항목(n, "장면" + ",".join(map(str, 장면들)), d is not None, f"art/인물/{d['id']}.json" if d else ""))
        if d and d.get("상태") == "초안":
            주의.append(f"{n}: 설정표가 「초안」")
    return out


def 찾기_인물칸(C, 규칙, 주의):
    out = []
    for n, 장면들 in C.등장인물().items():
        d = C.인물파일(n)
        이름 = f"{n} {규칙['칸이름']}"
        if not d:
            out.append(항목(이름, "장면" + ",".join(map(str, 장면들)), False, "설정표 없음"))
            continue
        칸 = [k for k in 규칙["칸"] if k in d]
        if 칸:
            out.append(항목(이름, "설정표", True, f"칸 {칸[0]}"))
            continue
        글 = (d.get("지시어", "") + " " + d.get("그림고정", "")).lower()
        hit = [w for w in 규칙["낱말"] if w in 글]
        out.append(항목(이름, "설정표", bool(hit), ("지시어 낱말 " + ",".join(hit[:3])) if hit else ""))
        if hit:
            주의.append(f"{n}: {규칙['칸이름']} — 지시어 안에만 있음(따로 된 칸 없음)")
    return out


def _장소들(C):
    out = {}
    for o in C.배경주문:
        쪽 = o.get("id", "").split("-")
        if len(쪽) >= 4:
            out.setdefault(쪽[2], []).append(o)
    return out


def 찾기_장소(C, 규칙, 주의):
    out = []
    설정 = {re.sub(r"[_\s]", "", x): x for x in C.배경설정}
    덮은장면 = set()
    for 장소, 주문들 in _장소들(C).items():
        hit = [v for k, v in 설정.items() if 장소 in k]
        컷수 = sum(len(o.get("컷", [])) for o in 주문들)
        for o in 주문들:
            for k in o.get("컷", []):
                덮은장면.add(컷장면(k))
        out.append(항목(장소, f"주문 {len(주문들)}판·{컷수}컷", bool(hit), f"art/배경/{hit[0]}.md + 주문" if hit else "주문만(설정 없음)"))
        시험 = sum(1 for o in 주문들 if o.get("_시험"))
        if 시험:
            주의.append(f"{장소}: 주문 {시험}판이 「시험」(학습 파일 허가 확인 전)")
    주의.append("완성 배경 그림은 대표 컴퓨터(저장소 밖)라 이 도구로 확인 못 함")
    for s in C.장면:
        if s["번호"] not in 덮은장면 and s.get("종류") not in ("징글", "예고"):
            out.append(항목(f"장면{s['번호']} {s.get('장소', '')[:20]}", f"장면{s['번호']}", False, "배경 주문 컷 없음"))
    return out


def 찾기_소품(C, 규칙, 주의):
    필요 = {}
    가구 = {g.get("종류") for d in C.배치.values() for g in d.get("공통", {}).get("가구", [])}
    if 가구:
        주의.append(f"배치 가구·건물 부품 {len(가구)}종은 배경판에 함께 그림(배경 갈래) — 여기선 따로 얹는 물건만 셈")
    for o in C.배경주문:
        for b in o.get("배경에서_뺀_상자", []):
            필요.setdefault(b, set()).add(o["id"].split("-")[2])
    for s in C.장면:
        글 = C.장면글(s)
        for w in 규칙.get("낱말", []):
            if w in 글:
                필요.setdefault(w, set()).add(f"장면{s['번호']}")
    목록 = [(x.get("이름", ""), x.get("키", "")) for x in C.소품목록]
    out = []
    for n, 어디 in sorted(필요.items(), key=lambda x: str(x[0])):
        if not n:
            continue
        hit = [a for a, k in 목록 if n in a or (len(n) >= 2 and a.startswith(n)) or a in n]
        out.append(항목(n, ",".join(sorted(map(str, 어디)))[:40], bool(hit), f"소품목록 「{hit[0]}」(학습 대상)" if hit else ""))
    if any(i["있음"] for i in out):
        주의.append("있음은 소품목록(학습 대상) 기준 — 완성 소품 그림 확인 아님")
    return out


def _인물추정(글):
    표 = {"새신랑": "sin", "새댁": "sae", "엄마": "엄마", "통장": "통장"}
    for k, v in 표.items():
        if 글.startswith(k) or k in 글[:6]:
            return v
    return None


def 찾기_동작(C, 규칙, 주의):
    된것 = {}
    for g in C.동작주문:
        if g.get("동작"):
            된것.setdefault((컷장면(g["id"]), g.get("인물")), []).append(g["id"])
    for r in C.동작대장.get("컷", []):
        된것.setdefault((컷장면(r.get("컷")), r.get("인물")), []).append(r.get("컷"))
    out = []
    for s in C.장면:
        for x in s.get("동작", []):
            누구 = _인물추정(str(x))
            hit = 된것.get((s["번호"], 누구), [])
            out.append(항목(str(x).split(":")[0], f"장면{s['번호']}", bool(hit), "컷 " + ",".join(sorted(set(hit))) if hit else ""))
    return out


def 찾기_표정입(C, 규칙, 주의):
    out = []
    대사 = C.대사수()
    for n in C.등장인물():
        d = C.인물파일(n)
        표정 = d.get("표정") if d else None
        out.append(항목(f"{n} 표정", "설정표", bool(표정), f"표정 {len(표정)}가지" if 표정 else ""))
        if 대사.get(n):
            입 = d and any(k in d for k in ("입모양", "입 모양", "입"))
            입파일 = glob.glob(os.path.join(C.root, f"art/인물/{(d or {}).get('id', n)}_입*")) if d else []
            out.append(항목(f"{n} 입 모양({대사[n]}줄)", "대사", bool(입 or 입파일), "입 모양 칸/파일" if (입 or 입파일) else ""))
    return out


def 찾기_효과음(C, 규칙, 주의):
    환경낱말 = ("바람", "초침", "냉장고", "새소리", "귀뚜라미", "차 소리", "윙")
    표 = C.효과음배치.get("표", [])
    out, 뺀 = [], 0
    for s in C.장면:
        for x in s.get("효과음", []):
            환경 = any(w in x for w in 환경낱말)
            if 환경 != 규칙.get("환경음", False):
                continue
            row = next((r for r in 표 if r.get("장면") == s["번호"] and r.get("각본표기") == x), None)
            if row and row.get("판정") == "뺄것":
                뺀 += 1
                continue
            파일 = row.get("파일") if row else None
            out.append(항목(x, f"장면{s['번호']}", bool(파일), os.path.basename(파일) if 파일 else ("배치표에 없음" if not row else "")))
            if 파일 and not os.path.exists(파일 if os.path.isabs(파일) else os.path.join(C.root, 파일)):
                주의.append(f"{os.path.basename(파일)}: 파일이 이 작업 환경에 없음(저장소 밖)")
    if 뺀:
        주의.append(f"각본 표기 중 {뺀}개는 효과음배치에서 「뺄것」(필요에서 제외)")
    if not 표:
        주의.append("효과음배치 파일 없음")
    # 같은 주의 줄 겹침 정리
    return out


def 찾기_음악(C, 규칙, 주의):
    있는장면 = {int(m) for m in re.findall(r"^\|\s*(\d+)\s", C.음악글, re.M)}
    out = []
    for s in C.장면:
        m = s.get("음악", "")
        if not m or m.startswith("없음"):
            continue
        out.append(항목(m.split("(")[0].strip()[:24], f"장면{s['번호']}", s["번호"] in 있는장면, "곡 목록 표" if s["번호"] in 있는장면 else ""))
    if out:
        주의.append("곡 파일은 저장소 밖(곡 목록 문서 기준)")
    return out


def 찾기_목소리(C, 규칙, 주의):
    out = []
    지시 = {}
    for s in C.성우.get("장면", []):
        for 줄 in s.get("줄", []):
            지시[줄.get("누가")] = 지시.get(줄.get("누가"), 0) + 1
    for n, 수 in sorted(C.대사수().items(), key=lambda x: -x[1]):
        d = C.인물파일(n)
        설정 = bool(d and d.get("목소리"))
        if n in 해설류:
            설정 = bool(C.성우.get("해설자", {}).get("확정"))
        out.append(항목(f"{n}({수}줄)", "각본", 설정, "목소리 칸" if 설정 else ""))
        if 지시.get(n):
            주의.append(f"{n}: 줄별 연기 지시 {지시[n]}줄은 있음(목소리 설정은 없음)")
    return out


def 찾기_시간대(C, 규칙, 주의):
    out = []
    for 장소, 주문들 in _장소들(C).items():
        for 시간 in sorted({o["id"].split("-")[3] for o in 주문들}):
            os_ = [o for o in 주문들 if o["id"].split("-")[3] == 시간]
            hit = [o for o in os_ if any(w in o.get("지시어_추가", "").lower() for w in 규칙["주문낱말"])]
            out.append(항목(f"{장소}·{시간}", f"{len(os_)}판", len(hit) == len(os_), f"빛 문장 {len(hit)}/{len(os_)}판"))
    return out


def 찾기_재질(C, 규칙, 주의):
    out = []
    for 장소, d in C.배치.items():
        재질 = d.get("공통", {}).get("재질", {})
        ok = bool(재질.get("벽")) and bool(재질.get("바닥"))
        out.append(항목(장소, "배치", ok, "벽·바닥 재질·색값" if ok else ""))
    if not C.배치:
        주의.append("배치 파일 없음")
    return out


def 찾기_카메라(C, 규칙, 주의):
    배치카메라 = {}
    for 장소, d in C.배치.items():
        for 장 in d.get("장", []):
            if 장.get("카메라"):
                배치카메라[장.get("id")] = 장소
    out = []
    for o in C.배경주문:
        for k in o.get("컷", []):
            out.append(항목(k, o["id"].split("-")[2], k in 배치카메라, "배치 카메라" if k in 배치카메라 else ""))
    return out


def 찾기_화면글(C, 규칙, 주의):
    글들 = []
    for s in C.장면:
        for m in re.findall(r"(?:화면글|자막|도장|꼬리표)\s*「([^」]+)」", s.get("연기", "")):
            글들.append((m, s["번호"]))
        for mm in s.get("화면메모", []):
            for m in re.findall(r"자막\s*「([^」]+)」", mm.get("컷", "") if isinstance(mm, dict) else ""):
                글들.append((m, s["번호"]))
        for m in s.get("제작자막", []):
            글들.append((m, s["번호"]))
    글꼴 = []
    for t in 규칙.get("글꼴경로", []):
        글꼴 += glob.glob(os.path.join(C.root, t))
    if 글꼴:
        주의.append(f"글꼴 {len(글꼴)}개 파일(현대 글꼴뿐인지 확인 필요)")
    return [항목(g[:24], f"장면{n}", bool(글꼴), "글꼴 있음" if 글꼴 else "") for g, n in 글들]


def 찾기_파일들(C, 규칙, 주의):
    out = []
    for x in 규칙["목록"]:
        hit = []
        for t in x["경로"]:
            hit += glob.glob(os.path.join(C.root, t.replace("{화}", C.화)))
        out.append(항목(x["이름"], "파일", bool(hit), os.path.relpath(hit[0], C.root) if hit else ""))
    return out


def 찾기_권리(C, 규칙, 주의):
    out = []
    대장 = os.path.exists(os.path.join(C.root, "art/허가대장.md"))
    out.append(항목("허가대장", "art/허가대장.md", 대장, "있음" if 대장 else ""))
    시험 = [o for o in C.배경주문 if o.get("_시험")]
    out.append(항목(f"배경 주문 허가 확인({len(C.배경주문)}판)", "주문", not 시험, "" if 시험 else "시험 표시 없음"))
    if 시험:
        주의.append(f"배경 주문 {len(시험)}판이 「시험」 — {시험[0].get('_시험_까닭', '')[:50]}")
    for s in C.장면:
        if "실제 화면" in C.장면글(s):
            out.append(항목("실제 화면 사진 사용 확인", f"장면{s['번호']}", False, ""))
        if "간판" in C.장면글(s):
            out.append(항목("간판 글자(실제 상호 아님) 확인", f"장면{s['번호']}", False, ""))
    return out


def 찾기_대장만(C, 규칙, 주의):
    return None  # 대장으로만 판정


방식표 = {"낱말": 찾기_낱말, "인물": 찾기_인물, "인물칸": 찾기_인물칸, "장소": 찾기_장소, "소품": 찾기_소품,
        "동작": 찾기_동작, "표정입": 찾기_표정입, "효과음": 찾기_효과음, "음악": 찾기_음악, "목소리": 찾기_목소리,
        "시간대": 찾기_시간대, "재질": 찾기_재질, "카메라": 찾기_카메라, "화면글": 찾기_화면글,
        "파일들": 찾기_파일들, "권리": 찾기_권리, "대장만": 찾기_대장만}


# ── 대장 ───────────────────────────────────────────────────────────────────
def 대장읽기(root, 이름, 화):
    p = os.path.join(root, "art/점검", 이름 + ".json")
    if not os.path.exists(p):
        return None
    try:
        d = 읽기(p)
    except Exception as e:
        return {"경로": os.path.relpath(p, root), "요약글": f"읽기 실패: {e}", "수": {}}
    if d.get("화") and d["화"] != 화:
        return {"경로": os.path.relpath(p, root), "요약글": f"다른 화({d['화']}) 대장", "수": {}}
    수 = {}
    요약 = d.get("요약")
    if isinstance(요약, dict):
        수 = {k: v for k, v in 요약.items() if isinstance(v, (int, float))}
    for k in ("필요", "있음", "빠짐"):
        if not isinstance(요약, dict) and k not in 수 and isinstance(d.get(k), list):
            수[k] = len(d[k])
    if isinstance(d.get("필요"), list) and "빠짐" not in 수:
        수["빠짐"] = sum(1 for x in d["필요"] if isinstance(x, dict) and str(x.get("상태", "")).startswith("빠짐"))
    글 = " · ".join(f"{k} {v}" for k, v in 수.items())
    return {"경로": os.path.relpath(p, root), "요약글": 글 or "숫자 요약 없음", "수": 수}


def _대장필요빠짐(수):
    필요 = 수.get("필요")
    빠짐 = 수.get("빠짐")
    return 필요, 빠짐


# ── 판정 ──────────────────────────────────────────────────────────────────
def 판정(필요수, 있음수, 주의):
    if 필요수 == 0:
        return "해당 없음"
    if 있음수 == 0:
        return "없음"
    if 있음수 < 필요수 or 주의:
        return "일부"
    return "있음"


def 점검(화, root=ROOT, 표=None):
    표 = 표 or 읽기(os.path.join(root, "art/자산점검표.json"))
    C = 화자료(화, root)
    결과 = []
    for g in 표["갈래"]:
        규칙 = g.get("찾기", {}).get("필요", {"방식": "대장만"})
        주의 = []
        fn = 방식표.get(규칙.get("방식"))
        if fn is None:
            항목들 = None
            주의.append(f"모르는 방식 {규칙.get('방식')}")
        else:
            try:
                항목들 = fn(C, 규칙, 주의)
            except Exception as e:  # 한 갈래가 깨져도 나머지는 계속
                항목들, 주의 = [], 주의 + [f"찾기 실패: {type(e).__name__} {e}"]
        대장 = 대장읽기(root, g.get("대장", g["키"]), 화)
        주의 = list(dict.fromkeys(주의))
        if 항목들 is None:  # 대장만
            if 대장 and 대장["수"]:
                필요, 빠짐 = _대장필요빠짐(대장["수"])
                필요수 = int(필요 or 0)
                빠짐수 = int(빠짐 or 0)
                있음수 = int(대장["수"].get("있음_완성자산", 대장["수"].get("있음", max(필요수 - 빠짐수, 0))))
                빠진것 = [f"대장 기준 빠짐 {빠짐수}건"] if 빠짐수 else []
            else:
                필요수, 있음수, 빠진것 = 0, 0, []
                주의.append("대장이 없어 필요를 알 수 없음")
            상태 = 판정(필요수, 있음수, 주의) if 필요수 or 대장 else "모름"
        else:
            필요수 = len(항목들)
            있음수 = sum(1 for i in 항목들 if i["있음"])
            빠진것 = [f"{i['이름']}({i['어디']})" for i in 항목들 if not i["있음"]]
            상태 = 판정(필요수, 있음수, 주의)
        결과.append({"키": g["키"], "갈래": g["이름"], "담당": g.get("담당", ""), "필요": 필요수, "있음": 있음수,
                   "빠짐": len(빠진것) if 항목들 is not None else (필요수 - 있음수), "상태": 상태, "빠진것": 빠진것,
                   "주의": 주의, "대장": 대장["요약글"] if 대장 else "대장 없음",
                   "대장경로": 대장["경로"] if 대장 else "", "항목": 항목들 or []})
    return {"화": 화, "각본": os.path.relpath(C.각본경로, root) if C.각본경로 else "", "못찾은자료": C.못찾음, "갈래": 결과}


# ── 출력 ──────────────────────────────────────────────────────────────────
def 표글(R, 빠짐최대=6):
    줄 = [f"# {R['화']} 자산 점검", "", f"각본: {R['각본'] or '못 찾음'}", ""]
    if R["못찾은자료"]:
        줄 += ["못 찾은 자료: " + ", ".join(R["못찾은자료"]), ""]
    세기 = {}
    for g in R["갈래"]:
        세기[g["상태"]] = 세기.get(g["상태"], 0) + 1
    줄 += ["상태 집계: " + " · ".join(f"{k} {v}" for k, v in 세기.items()), ""]
    줄 += ["| 갈래 | 상태 | 필요 | 있음 | 빠짐 | 대장 | 담당 |", "|---|---|---:|---:|---:|---|---|"]
    for g in R["갈래"]:
        줄.append(f"| {g['갈래']} | {g['상태']} | {g['필요']} | {g['있음']} | {g['빠짐']} | {g['대장']} | {g['담당']} |")
    줄 += ["", "## 빠진 것과 주의", ""]
    for g in R["갈래"]:
        if not g["빠진것"] and not g["주의"]:
            continue
        줄.append(f"### {g['갈래']} ({g['상태']})")
        줄.append("")
        if g["빠진것"]:
            보일것 = g["빠진것"][:빠짐최대]
            남음 = len(g["빠진것"]) - len(보일것)
            줄.append("- 빠짐: " + ", ".join(보일것) + (f" 외 {남음}건" if 남음 > 0 else ""))
        for w in g["주의"]:
            줄.append(f"- 주의: {w}")
        줄.append("")
    return "\n".join(줄)


def 저장(R, root=ROOT):
    d = os.path.join(root, "art/점검/_결과")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, f"{R['화']}_자산점검.json"), "w", encoding="utf-8") as f:
        json.dump(R, f, ensure_ascii=False, indent=1)
    with open(os.path.join(d, f"{R['화']}_자산점검.md"), "w", encoding="utf-8") as f:
        f.write(표글(R, 빠짐최대=40) + "\n")
    return d


# ── 자체 검사 ──────────────────────────────────────────────────────────────
def 자체검사():
    with tempfile.TemporaryDirectory() as t:
        def 쓰기(rel, obj):
            p = os.path.join(t, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf-8") as f:
                if isinstance(obj, str):
                    f.write(obj)
                else:
                    json.dump(obj, f, ensure_ascii=False)
        쓰기("tools/art/애니9화/x09_각본.json", {"장면": [
            {"번호": 1, "종류": "본편", "장소": "거실", "시간대": "밤", "인물": ["sae", "엄마", "해설"],
             "줄": [{"누가": "sae", "글": "a"}, {"누가": "해설", "글": "b"}],
             "연기": "땀 한 방울, 집중선. 화면글 「잔고: 0」", "동작": ["새댁 손뼉: 손"], "효과음": ["쿵", "바람 소리"], "음악": "긴장"},
            {"번호": 2, "종류": "본편", "장소": "길", "시간대": "낮", "인물": ["sae"], "줄": [], "연기": "", "동작": [], "효과음": [], "음악": "없음"}]})
        쓰기("tools/art/애니9화/x09_효과음배치.json", {"표": [{"장면": 1, "각본표기": "쿵", "판정": "쓸것", "파일": "sfx/쿵.wav"},
                                                       {"장면": 1, "각본표기": "바람 소리", "판정": "뺄것"}]})
        쓰기("sfx/쿵.wav", "x")
        쓰기("art/주문/x09_배경.json", {"주문": [{"id": "x09-배경-거실-밤-k01a", "컷": ["k01a"], "지시어_추가": "lamp light", "_시험": True, "배경에서_뺀_상자": ["소파"]}]})
        쓰기("art/주문/x09동작_화그림.json", {"그림": [{"id": "k01a", "인물": "sae", "동작": [{"동작": "손뼉"}]}]})
        쓰기("art/배치_동작/x09_거실.json", {"공통": {"가구": [{"종류": "소파"}], "재질": {"벽": {"색값": [1, 2, 3]}, "바닥": {"색값": [1, 1, 1]}}},
                                         "장": [{"id": "k01a", "인물": [{"누구": "sae"}], "카메라": {"크기": "가슴"}}]})
        쓰기("art/인물/sae.json", {"id": "sae", "이름": "새댁", "지시어": "bob cut, cream cardigan", "표정": {"기본": "x"}})
        쓰기("art/배경/거실.md", "#")
        쓰기("art/음악/x09.md", "| 1 긴장 | 0 | 1 |\n")
        쓰기("tools/art/소품목록.json", {"대상": [{"이름": "2인용 소파", "키": "sofa"}]})
        쓰기("tools/mk/video/src/ToonKit.tsx", "export const Rays = 1;")
        쓰기("art/점검/군중.json", {"화": "x09", "요약": {"필요": 3, "빠짐": 2, "있음_완성자산": 1}})
        표 = {"갈래": [
            {"키": "인물", "이름": "인물", "대장": "인물", "찾기": {"필요": {"방식": "인물"}}},
            {"키": "의상", "이름": "의상", "찾기": {"필요": {"방식": "인물칸", "칸이름": "의상", "칸": ["의상"], "낱말": ["cardigan"]}}},
            {"키": "이펙트", "이름": "이펙트", "찾기": {"필요": {"방식": "낱말", "낱말": {"집중선": ["집중선"], "땀": ["땀"]},
                                                      "부품": {"집중선": "tools/mk/video/src/ToonKit.tsx:Rays"}}}},
            {"키": "효과음", "이름": "효과음", "찾기": {"필요": {"방식": "효과음", "환경음": False}}},
            {"키": "환경음", "이름": "환경음", "찾기": {"필요": {"방식": "효과음", "환경음": True}}},
            {"키": "배경", "이름": "배경", "찾기": {"필요": {"방식": "장소"}}},
            {"키": "소품", "이름": "소품", "찾기": {"필요": {"방식": "소품", "낱말": []}}},
            {"키": "동작", "이름": "동작", "찾기": {"필요": {"방식": "동작"}}},
            {"키": "음악", "이름": "음악", "찾기": {"필요": {"방식": "음악"}}},
            {"키": "카메라", "이름": "카메라", "찾기": {"필요": {"방식": "카메라"}}},
            {"키": "재질", "이름": "재질", "찾기": {"필요": {"방식": "재질"}}},
            {"키": "조명", "이름": "조명", "찾기": {"필요": {"방식": "시간대", "주문낱말": ["light"]}}},
            {"키": "화면글자", "이름": "화면글자", "찾기": {"필요": {"방식": "화면글", "글꼴경로": []}}},
            {"키": "목소리", "이름": "목소리", "찾기": {"필요": {"방식": "목소리"}}},
            {"키": "군중", "이름": "군중", "대장": "군중", "찾기": {"필요": {"방식": "대장만"}}},
            {"키": "현지화", "이름": "현지화", "찾기": {"필요": {"방식": "파일들", "목록": [{"이름": "원문", "경로": ["tools/art/애니*/{화}_각본.json"]}, {"이름": "영어", "경로": ["art/현지화/{화}*"]}]}}},
            {"키": "이상", "이름": "이상", "찾기": {"필요": {"방식": "없는방식"}}}]}
        R = 점검("x09", t, 표)
        G = {g["키"]: g for g in R["갈래"]}
        검사 = [
            ("인물: sae 있음·엄마 없음 → 일부", G["인물"]["상태"] == "일부" and G["인물"]["빠짐"] == 1 and "엄마" in G["인물"]["빠진것"][0]),
            ("인물: 대장 없음 표시", G["인물"]["대장"] == "대장 없음"),
            ("의상: 지시어 낱말로 있음, 엄마는 설정표 없음", G["의상"]["있음"] == 1 and G["의상"]["빠짐"] == 1),
            ("이펙트: 집중선은 부품 있음, 땀은 빠짐", G["이펙트"]["있음"] == 1 and any("땀" in x for x in G["이펙트"]["빠진것"])),
            ("효과음: 쿵 파일 지정, 환경음은 뺄것이라 해당 없음", G["효과음"]["상태"] == "있음" and G["환경음"]["상태"] == "해당 없음"),
            ("배경: 시험 주문 → 일부, 장면2 배경 빠짐", G["배경"]["상태"] == "일부" and any("장면2" in x for x in G["배경"]["빠진것"])),
            ("소품: 소파가 소품목록과 맞음", G["소품"]["있음"] == 1),
            ("동작: 장면1 새댁 동작이 컷 k01a 로 잡힘", G["동작"]["있음"] == 1 and G["동작"]["필요"] == 1),
            ("음악: 장면1 곡 목록 있음(곡 파일 저장소 밖 주의로 일부)", G["음악"]["있음"] == 1 and G["음악"]["상태"] == "일부"),
            ("카메라: k01a 배치 카메라", G["카메라"]["상태"] == "있음"),
            ("재질: 거실 있음", G["재질"]["상태"] == "있음"),
            ("조명: 빛 문장 1/1", G["조명"]["있음"] == 1),
            ("화면글: 글꼴 없으면 없음", G["화면글자"]["상태"] == "없음" and G["화면글자"]["필요"] == 1),
            ("목소리: 목소리 칸 없음 → 없음", G["목소리"]["상태"] == "없음" and G["목소리"]["필요"] == 2),
            ("군중: 대장 숫자 읽기(필요3·있음1)", G["군중"]["필요"] == 3 and G["군중"]["있음"] == 1 and G["군중"]["대장경로"].endswith("군중.json")),
            ("현지화: 원문 있음·영어 없음 → 일부", G["현지화"]["상태"] == "일부"),
            ("모르는 방식도 멈추지 않음", "모르는 방식" in " ".join(G["이상"]["주의"])),
            ("표 글에 모든 갈래 줄", 표글(R).count("\n| ") >= len(표["갈래"])),
        ]
        # 실제 점검표 파일 형식 검사
        진짜 = 읽기(os.path.join(ROOT, "art/자산점검표.json"))
        필수칸 = ("키", "이름", "필요한것", "지금있는것", "받아올창구", "이용조건", "상태", "담당", "찾기")
        검사.append(("점검표: 갈래마다 필수 칸", all(all(k in g for k in 필수칸) for g in 진짜["갈래"])))
        검사.append(("점검표: 방식이 모두 알려진 것", all(g["찾기"]["필요"]["방식"] in 방식표 for g in 진짜["갈래"])))
        검사.append(("점검표: 상태 값이 정해진 것", all(g["상태"] in ("있음", "일부", "없음", "해당 없음") for g in 진짜["갈래"])))
        검사.append(("점검표: 키 겹침 없음", len({g["키"] for g in 진짜["갈래"]}) == len(진짜["갈래"])))
        실패 = [n for n, ok in 검사 if not ok]
        for n, ok in 검사:
            print(("통과 " if ok else "실패 ") + n)
        if 실패:
            print(json.dumps(G, ensure_ascii=False, indent=1)[:3000])
        print(f"자체 검사 {len(검사) - len(실패)}/{len(검사)}")
        return not 실패


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    if argv[0] == "자체검사":
        return 0 if 자체검사() else 1
    R = 점검(argv[0])
    print(표글(R))
    if "--저장" in argv:
        print("저장:", 저장(R))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
