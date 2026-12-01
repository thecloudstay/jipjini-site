# -*- coding: utf-8 -*-
"""배달부 — 저장소(깃허브 main)의 최신 파일을 이 컴퓨터로 알아서 옮긴다. 감독이 손으로 옮길 일을 없앤다.

원리: 저장소 목록(파일마다 git 지문)과 이 컴퓨터 파일의 지문을 비교해서 다른 것만 가져온다.
  - 가져오기 전에 문법 검사(.py 컴파일, .json 읽기)를 통과해야 바꾼다. 통과 못 하면 옛 파일 그대로 두고 「실패」로 올린다.
  - 바꾸기 전에 옛 파일을 기록\\배포백업\\시각\\ 에 복사해 둔다.
  - 세트일괄이 도는 중에는 파이프라인 코드·자료를 바꾸지 않고 「보류」로 둔다(중간에 코드가 바뀌면 한 묶음 안에서 판이 섞임).
    관리 도구(순찰·관제창·배달부)는 언제든 바꾼다.
  - 순찰 프로그램이 새로 배달되면 순찰만 창 없이 다시 띄운다.
쓰는 법: 배달부.py            (옮기고 기록)
        배달부.py 점검만      (아무것도 안 바꾸고 무엇을 옮길지만 보여줌)
        배달부.py 자체검사
"""
import os, sys, json, time, base64, hashlib, subprocess, shutil

ART = r"D:\art_train"; REC = os.path.join(ART, "기록"); REQ = os.path.join(ART, "요청")
REPO = "thecloudstay/jipjini-site"; 가지 = "main"
# (저장소 폴더, 이 컴퓨터 폴더, 종류) — 종류 「코드」는 이미 이 컴퓨터에 있는 파일만 갱신, 「자료」는 새 파일도 받는다.
# 고침 2026-12-01(뼈대 원인 ②): art/입체 가 길에 없어 움직이는소품_예시.json 이 대표 컴퓨터에 없었고, 뼈대시험 --소품 의 경첩 시험이 말없이 빠져 0/8 이 0/7 로 셈 → art/입체 → D:\art_train\입체 추가.
#   (저장소 art/입체 에는 뼈대맵핑표.json 이 없으므로 D:\art_train\입체\뼈대맵핑표.json 을 덮지 않음)
길 = [("tools/art", r"D:\croll\코드", "코드"), ("art/세트", ART + r"\세트", "자료"), ("art/주문", ART + r"\주문", "자료"), ("art/입체", ART + r"\입체", "자료")]
# 낱개(저장소 경로 → 이 컴퓨터 경로): 길 폴더 밖 파일 하나. 고침 2026-12-01: 중간점검.py 는 바로 옆 합격선.json 을 먼저 읽는다 — 저장소 art/점검/합격선.json(판 2)이 배달되지 않으면 대표 컴퓨터는 옛 판으로 잰다
낱개 = {"art/점검/합격선.json": r"D:\croll\코드\도구\합격선.json"}
덤 = {"tools/art/도구/gwanje.py": ART + r"\gwanje.py", "tools/art/도구/gwanje.bat": ART + r"\gwanje.bat"}   # 시작 때 쓰는 사본
관리도구 = {"관제창.py", "관제창시작.bat", "gwanje.py", "gwanje.bat", "자원순찰.py", "배달부.py", "배포대조.py", "곁줄.py"}   # 세트일괄 중에도 바꿔도 되는 것
감시코드 = ("lanes.py", "art_jobs.py")   # 요청 처리기 본체: lanes.py 를 먼저 놓고, 도는 일이 없거나 상비 일감만 돌 때만 바꿈(바꾸면 감시가 스스로 물러났다 새로 섬)
NOWIN = 0x08000000
GH = shutil.which("gh") or r"C:\Program Files\GitHub CLI\gh.exe"


def 지문(b): return hashlib.sha1(b"blob %d\0" % len(b) + b).hexdigest()


def 파일지문(p):
    try:
        with open(p, "rb") as f: return 지문(f.read())
    except OSError: return None


def gh(args, 초=60):
    env = dict(os.environ, GH_PROMPT_DISABLED="1", NO_COLOR="1")
    r = subprocess.run([GH, "api"] + args, capture_output=True, timeout=초, creationflags=NOWIN, env=env)
    if r.returncode: raise RuntimeError((r.stderr or b"").decode("utf-8", "replace")[:200])
    return r.stdout.decode("utf-8", "replace")


def 나무(트리sha):
    return json.loads(gh([f"repos/{REPO}/git/trees/{트리sha}?recursive=1"]))["tree"]


def 폴더트리(루트sha, 경로):
    sha = 루트sha
    for 조각 in 경로.split("/"):
        t = json.loads(gh([f"repos/{REPO}/git/trees/{sha}"]))["tree"]
        sha = next(x["sha"] for x in t if x["path"] == 조각 and x["type"] == "tree")
    return sha


def 저장소목록():
    """{이 컴퓨터 경로: (지문, 저장소 경로, 종류)} — 커밋이 안 바뀌었으면 캐시를 쓴다."""
    br = json.loads(gh([f"repos/{REPO}/branches/{가지}"]))
    커밋 = br["commit"]["sha"]; 루트 = br["commit"]["commit"]["tree"]["sha"]
    cp = os.path.join(REC, "배달_캐시.json")
    try:
        c = json.load(open(cp, encoding="utf-8"))
        if c.get("커밋") == 커밋: return 커밋, {k: tuple(v) for k, v in c["목록"].items()}
    except Exception: pass
    out = {}
    for 저, 컴, 종 in 길:
        for e in 나무(폴더트리(루트, 저)):
            if e["type"] != "blob": continue
            rp = 저 + "/" + e["path"]
            out[os.path.join(컴, *e["path"].split("/"))] = (e["sha"], rp, 종)
            if rp in 덤: out[덤[rp]] = (e["sha"], rp, "코드")
    for rp, 컴 in 낱개.items():   # 종류 「낱개」: 처음 보는 파일도 받음(코드처럼 문법 검사·백업, 세트일괄 중엔 보류)
        try:
            폴더, 이름 = rp.rsplit("/", 1); e = next(x for x in json.loads(gh([f"repos/{REPO}/git/trees/{폴더트리(루트, 폴더)}"]))["tree"] if x["path"] == 이름 and x["type"] == "blob")
            out[컴] = (e["sha"], rp, "낱개")
        except StopIteration: pass
    json.dump({"커밋": 커밋, "목록": out}, open(cp, "w", encoding="utf-8"), ensure_ascii=False)
    return 커밋, out


def 세트일괄중():
    """돌고 있거나 줄에 선 일 중에 세트일괄이 있으면 참."""
    try:
        p = open(os.path.join(REQ, "진행중.json"), encoding="utf-8").read()
        if "세트일괄" in p: return True
    except OSError: pass
    try:
        return any("세트일괄" in n for n in os.listdir(REQ) if n.endswith(".json"))
    except OSError: return False


def 처리기한가():
    """요청 처리기 본체를 바꿔도 되는 때: 도는 일이 없거나, 도는 일이 상비 일감(낮은 순위)뿐일 때."""
    try:
        r = json.load(open(os.path.join(REQ, "진행중.json"), encoding="utf-8"))
        return str(r.get("이름", "")).startswith("상비_")
    except Exception: return True


def 가져오기(sha):
    b = base64.b64decode(gh([f"repos/{REPO}/git/blobs/{sha}", "--jq", ".content"]).replace("\\n", "").strip())
    if 지문(b) != sha: raise RuntimeError("받은 파일 지문 불일치")
    return b


def 문법(경로, b):
    if 경로.endswith(".py"): compile(b.decode("utf-8-sig"), 경로, "exec")
    elif 경로.endswith(".json"): json.loads(b.decode("utf-8-sig"))


def 바꾸기(경로, b, 백업칸):
    if os.path.exists(경로):
        os.makedirs(백업칸, exist_ok=True)
        shutil.copy2(경로, os.path.join(백업칸, 경로.replace(":", "").replace("\\", "_")))
    os.makedirs(os.path.dirname(경로), exist_ok=True)
    임 = 경로 + ".배달중"
    with open(임, "wb") as f: f.write(b)
    for _ in range(3):
        try: os.replace(임, 경로); return
        except PermissionError: time.sleep(1)
    # 다른 프로그램이 파일을 쥐고 있어 이름 바꾸기가 막힌 경우(열기는 되는데 교체만 거부됨): 그 자리에서 내용만 덮어쓴다. 옛 파일은 이미 백업해 둠.
    with open(경로, "r+b") as f: f.seek(0); f.write(b); f.truncate()
    try: os.remove(임)
    except OSError: pass


def 돌리기(점검만=False):
    os.makedirs(REC, exist_ok=True)
    커밋, 목록 = 저장소목록()
    허용 = set()
    try: 허용 = set(json.load(open(os.path.join(REC, "배포목록.json"), encoding="utf-8")).get("파일", {}))
    except Exception: pass
    기준경로 = os.path.join(REC, "배달_기준.json")
    try: 기준 = json.load(open(기준경로, encoding="utf-8"))
    except Exception: 기준 = {}
    잠금 = 세트일괄중()
    백업칸 = os.path.join(REC, "배포백업", time.strftime("%Y%m%d_%H%M%S"))
    배달, 보류, 실패, 충돌, 다름 = [], [], [], [], 0
    for 경로, (sha, rp, 종) in sorted(목록.items(), key=lambda kv: (0 if os.path.basename(kv[0]) == "lanes.py" else 1, kv[0])):
        지금 = 파일지문(경로)
        if 지금 == sha:
            기준[경로] = sha; continue
        if 지금 is None and 종 == "코드" and 경로 not in 허용 and os.path.basename(경로) not in 관리도구 and os.path.basename(경로) not in 감시코드: continue   # 처음 보는 코드 파일은 가져오지 않음(저장소 전체를 퍼 나르지 않게)
        다름 += 1
        # 자료(주문서·세트 명세)는 이 컴퓨터에서 먼저 고쳐 쓰는 일이 많다: 마지막으로 저장소와 같았던 뒤로 이 컴퓨터 쪽이 바뀌었으면 덮어쓰지 않고 「충돌」로 올린다.
        if 종 == "자료" and 지금 is not None and 기준.get(경로) != 지금:
            충돌.append(경로); continue
        if os.path.basename(경로) in 감시코드 and not 처리기한가():
            보류.append(경로); continue
        if 잠금 and os.path.basename(경로) not in 관리도구:
            보류.append(경로); continue
        if 점검만: 배달.append(경로); continue
        try:
            b = 가져오기(sha); 문법(경로, b); 바꾸기(경로, b, 백업칸); 배달.append(경로); 기준[경로] = sha
        except Exception as e:
            실패.append(f"{os.path.basename(경로)}: {str(e)[:80]}")
    합 = len(목록)
    남 = len(보류) + len(실패) + len(충돌) + (len(배달) if 점검만 else 0)
    상태 = {"잰때": time.strftime("%Y-%m-%d %H:%M:%S"), "커밋": 커밋[:7], "전체": 합, "없음": [], "다름": ([] if not 남 else (보류 + 실패 + 충돌)[:50]) if not 점검만 else 배달 + 보류 + 충돌,
            "보류": 보류, "충돌": 충돌, "배달": 배달 if not 점검만 else [], "실패": 실패, "세트일괄중": 잠금}
    if not 점검만:
        json.dump(기준, open(기준경로, "w", encoding="utf-8"), ensure_ascii=False)
        json.dump(상태, open(os.path.join(REC, "배포어긋남.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        if 배달 or 실패:
            with open(os.path.join(REC, "배달_기록.txt"), "a", encoding="utf-8") as f:
                f.write(f"{상태['잰때']} 커밋 {상태['커밋']} 배달 {len(배달)} 보류 {len(보류)} 충돌 {len(충돌)} 실패 {len(실패)}\n")
                for x in 배달: f.write("   배달 " + x + "\n")
                for x in 실패: f.write("   실패 " + x + "\n")
        if any(os.path.basename(x) == "자원순찰.py" for x in 배달):   # 순찰이 새 판으로 바뀌었으면 순찰만 다시 띄움
            hd = os.path.dirname(os.path.abspath(__file__))
            py = sys.executable.replace("pythonw.exe", "python.exe")
            subprocess.Popen([py, os.path.join(hd, "자원순찰.py"), "감시", "새로"], creationflags=NOWIN | 0x00000008, close_fds=True)
    return 상태


def 자체검사():
    ok = 지문(b"") == "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391" and 지문(b"hello\n") == "ce013625030ba8dba906f756967f9e9ca394464a"
    try: 문법("a.py", b"x=1"); 문법("a.json", b"{}"); bad = False
    except Exception: bad = True
    try: 문법("a.py", b"def ("); bad2 = False
    except SyntaxError: bad2 = True
    ok = ok and not bad and bad2 and "gwanje.py" in 관리도구
    ok = ok and ("art/입체", ART + r"\입체", "자료") in 길 and 낱개.get("art/점검/합격선.json", "").endswith(r"도구\합격선.json")   # 2026-12-01 추가 길
    print("자체검사", "통과" if ok else "실패"); return 0 if ok else 1


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "자체검사": sys.exit(자체검사())
    try: s = 돌리기(점검만=bool(a and a[0] == "점검만"))
    except Exception as e:
        print("배달부 오류", str(e)[:200]); sys.exit(1)
    print(json.dumps({k: (v if not isinstance(v, list) else [os.path.basename(x) if isinstance(x, str) and "\\" in x else x for x in v]) for k, v in s.items()}, ensure_ascii=False, indent=1))
