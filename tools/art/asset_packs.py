# -*- coding: utf-8 -*-
r"""묶음 받기 — 공개 자산 창고의 통짜 묶음(zip)을 받아 풀고 자산창고 대장에 올린다(2026-12-01 대표 「판타지 묶음 지금 받아 둔다」).

목록: tools/art/자산묶음_목록.json (묶음마다 창고·이름·갈래·꼬리표·방식·주소·이용조건·조건주소·조건근거·확인날짜·예상MB·상태)
  방식  자동     내려받기 주소로 바로 받음(이어 받기)
        쪽찾기   공식 쪽(로그인 없음)을 읽어 zip 주소를 찾음 — 그 쪽의 robots.txt 가 막으면 읽지 않고, 쪽 글자에 조건(CC0 등)이 안 보이면 받지 않음 → 손으로 받기로
        손으로   단추를 눌러야 받는 곳(itch.io·quaternius.com). 대표나 총감독이 브라우저로 받아
                 D:\art_train\자산창고\_손으로받기\<묶음id>\ 에 zip 을 그대로 두면(파일 이름 상관없음) 다음 실행 때 풀고 대장에 올림
        창구     Poly Haven 연결 창구(asset_fetch.py 의 받기를 자산마다 부름)
  상태  받기 | 보류(조건 불분명 — 받지 않음)

결과
  D:\art_train\자산창고\<창고>\<갈래>\<묶음id>\         풀린 파일(모형·그림·동작·설명 글만 — 실행 파일·스크립트는 풀지 않음)
  D:\art_train\자산창고\자산창고_대장.json               묶음마다 한 줄(종류 「묶음」): 크기·파일 수·모형 수·부품(모형 상대 경로)·뺀 파일·해시
  D:\art_train\자산창고\손으로받기_목록.txt               아직 손으로 받아야 할 묶음(주소·받는 법·둘 곳)
  D:\art_train\자산창고\묶음받기_결과.json                마지막 실행 결과(묶음마다 상태·사유)
  기록: D:\art_train\자산창고\묶음받기기록.txt · 잠금: D:\art_train\자산창고\.묶음받기.lock

안전
  - 받기 전 D 드라이브 남은 공간 20GB 미만이면 멈춤(묶음마다 다시 확인, 풀기 전에도 풀린 크기를 더해 확인)
  - 압축 풀 때: 절대 경로·위로 올라가는 경로(..)·드라이브 글자·연결(심볼릭) 항목은 버림, 풀린 크기가 압축의 200배 넘거나 8GB 넘으면 풀지 않음
  - 실행 파일·스크립트(.exe .dll .bat .ps1 .vbs .js .py .gd .sh .msi 등)는 풀지 않고 대장 「뺀파일」·기록에 남김. 받은 파일은 절대 실행하지 않음
  - 깃허브 큰 파일 저장(LFS) 포인터만 들어 있으면 실패로 보고 손으로 받기로 돌림
  - 이용 조건은 asset_fetch.judge_license 문지기(CC0·공공영역·QAL·CC BY 허용 / NC·ND·SA·불명 거절)를 그대로 씀. CC BY 면 대장 「표기필요」=참

  python asset_packs.py 받기 [--묶음 id,id] [--갈래 판타지] [--목록 경로]
  python asset_packs.py 손목록            (손으로 받기 목록만 새로 씀)
  python asset_packs.py 상태              (받은 묶음·남은 묶음·용량)
  python asset_packs.py 동작뽑기 [--묶음 id]   (받은 동작 묶음의 glb·fbx → 블렌더 anim_export.py → 동작 JSON, 창 없이)
  python asset_packs.py 자체검사          (망 없이 가짜 묶음으로)
창 없이 뒤에서 도는 작업 줄(art_jobs 「실행」 → 도구\묶음받기.py)이 부르는 것을 전제로 한다. 인증 키·비밀값은 다루지 않는다.
"""
import fnmatch, glob, hashlib, json, os, re, shutil, stat, subprocess, sys, time, urllib.parse, urllib.request, urllib.robotparser, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import asset_fetch as AF

ART = AF.ART
ROOT = AF.ROOT
LIST = os.path.join(HERE, "자산묶음_목록.json")
UA = "jj-art-asset-packs/1.0"
MIN_FREE = 20 * 1024 ** 3          # D 드라이브 20GB 미만이면 멈춤
MAX_RATIO, MAX_UNPACK = 200, 8 * 1024 ** 3
INBOX = "_손으로받기"
PART = "_받는중"
NOWIN = 0x08000000 if os.name == "nt" else 0   # CREATE_NO_WINDOW

DATA_EXT = {   # 풀어도 되는 것(모형·그림·동작·재질·설명 글)
    ".glb", ".gltf", ".bin", ".fbx", ".obj", ".mtl", ".dae", ".blend", ".stl", ".ply", ".3ds", ".bvh", ".usd", ".usda", ".usdz", ".vox",
    ".png", ".jpg", ".jpeg", ".webp", ".tga", ".bmp", ".tif", ".tiff", ".exr", ".hdr", ".gif", ".svg", ".psd", ".ktx2", ".dds",
    ".txt", ".md", ".pdf", ".json", ".csv", ".xml", ".html", ".htm", ".url", ".license", ".mp4", ".webm", ".wav", ".ogg", ".mp3", ""}
EXEC_EXT = {".exe", ".dll", ".bat", ".cmd", ".ps1", ".psm1", ".vbs", ".vbe", ".js", ".jse", ".wsf", ".wsh", ".hta", ".msi", ".msp", ".com", ".scr",
            ".cpl", ".jar", ".py", ".pyc", ".pyw", ".gd", ".cs", ".sh", ".bash", ".so", ".dylib", ".app", ".apk", ".lnk", ".reg", ".inf", ".sys", ".ocx"}
MODEL_EXT = (".glb", ".gltf", ".fbx", ".obj", ".dae", ".blend", ".bvh")
IMG_EXT = (".png", ".jpg", ".jpeg", ".webp", ".tga", ".bmp", ".tif", ".tiff")

_LOGDIR = [None]
def log(*a):
    s = time.strftime("%Y-%m-%d %H:%M:%S ") + " ".join(str(x) for x in a)
    print(s, flush=True)
    d = _LOGDIR[0] or ROOT
    if os.name != "nt" and d == ROOT: return     # 대표 컴퓨터가 아니면 D:\ 경로에 쓰지 않음
    try:
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "묶음받기기록.txt"), "a", encoding="utf-8") as f: f.write(s + "\n")
    except Exception: pass

class RunLock:
    """묶음 받기는 하나만. 긴 받기 도중에도 잠금 파일을 계속 건드려(touch) 살아 있음을 표시, 6시간 넘게 그대로면 죽은 잠금으로 보고 치움."""
    def __init__(self, root, stale=6 * 3600): self.p = os.path.join(root, ".묶음받기.lock"); self.stale = stale
    def __enter__(self):
        os.makedirs(os.path.dirname(self.p), exist_ok=True)
        if os.path.exists(self.p) and time.time() - os.path.getmtime(self.p) > self.stale: os.remove(self.p)
        fd = os.open(self.p, os.O_CREAT | os.O_EXCL | os.O_WRONLY); os.write(fd, str(os.getpid()).encode()); os.close(fd)
        return self
    def touch(self):
        try: os.utime(self.p, None)
        except Exception: pass
    def __exit__(self, *a):
        try: os.remove(self.p)
        except Exception: pass

def ledger_edit(root, fn, wait=900):
    """대장 고치기는 asset_fetch 수집기와 같은 잠금(.수집.lock) 안에서 짧게 — 둘이 동시에 쓰다 한쪽 기록이 사라지는 일 막음."""
    t0 = time.time()
    while True:
        try:
            with AF.Lock(root):
                L = AF.load_ledger(root); out = fn(L); AF.save_ledger(L, root); AF.write_credits(L, root); return out
        except FileExistsError:
            if time.time() - t0 > wait: raise RuntimeError("대장 잠금을 15분 넘게 못 얻음(수집기가 도는 중)")
            time.sleep(3)

# ── 공간 ─────────────────────────────────────────────────────────────────────────
def free_bytes(path):
    p = path
    while p and not os.path.exists(p): p = os.path.dirname(p.rstrip("\\/")) if os.path.dirname(p.rstrip("\\/")) != p else ""
    return shutil.disk_usage(p or ".").free

def enough_space(root, need=0, min_free=MIN_FREE):
    f = free_bytes(root)
    return f - need >= min_free, f

# ── 받기(이어 받기) ────────────────────────────────────────────────────────────────
def _open(url, start=0, timeout=60):
    h = {"User-Agent": UA, "Accept": "*/*"}
    if start: h["Range"] = f"bytes={start}-"
    return urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout)

def download(url, dst, lock=None, opener=_open, tries=4, root=None, min_free=MIN_FREE):
    """dst.part 에 이어 받아 끝나면 dst 로. 서버가 이어 받기(206)를 안 하면 처음부터. 받는 도중에도 남은 공간을 봄."""
    part = dst + ".part"; os.makedirs(os.path.dirname(dst), exist_ok=True)
    for k in range(tries):
        have = os.path.getsize(part) if os.path.exists(part) else 0
        try:
            r = opener(url, have)
            code = getattr(r, "status", None) or r.getcode()
            if have and code != 206: have = 0; mode = "wb"; log("  이어 받기 안 됨 → 처음부터")
            else: mode = "ab" if have else "wb"
            total = r.headers.get("Content-Length"); total = int(total) + have if total and total.isdigit() else None
            if total and root:
                ok, f = enough_space(root, total - have, min_free)
                if not ok: r.close(); raise OSError(f"남은 공간 부족(남은 {f / 1024 ** 3:.1f}GB, 받을 {(total - have) / 1024 ** 2:.0f}MB)")
            with open(part, mode) as f:
                n = 0
                while True:
                    b = r.read(1 << 20)
                    if not b: break
                    f.write(b); n += 1
                    if lock and n % 64 == 0: lock.touch()
            r.close()
            got = os.path.getsize(part)
            if total and got < total: raise IOError(f"덜 받음 {got}/{total}")
            os.replace(part, dst); return dst
        except OSError as e:
            if "남은 공간" in str(e): raise
            log(f"  받기 끊김({k + 1}/{tries})", str(e)[:150]); time.sleep(min(30, 3 * (k + 1)))
        except Exception as e:
            log(f"  받기 실패({k + 1}/{tries})", repr(e)[:150]); time.sleep(min(30, 3 * (k + 1)))
    raise IOError("여러 번 시도했지만 못 받음")

# ── 쪽찾기(공식 쪽에서 zip 주소 찾기, robots·조건 재확인) ─────────────────────────────
def robots_ok(page, get_text):
    u = urllib.parse.urlparse(page); rp = urllib.robotparser.RobotFileParser()
    try: rp.parse(get_text(f"{u.scheme}://{u.netloc}/robots.txt").splitlines())
    except Exception: return True   # robots.txt 가 없으면 허용(표준)
    return rp.can_fetch(UA, page)

def _get_text(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60) as r:
        return r.read().decode("utf-8", "replace")

def find_on_page(p, get_text=_get_text):
    """돌려줌: (주소 또는 None, 사유)."""
    page = p.get("쪽주소")
    if not robots_ok(page, get_text): return None, "쪽의 robots.txt 가 자동 읽기를 막음 → 손으로 받기"
    html = get_text(page)
    if p.get("조건확인무늬") and not re.search(p["조건확인무늬"], html, re.I): return None, "쪽 글자에서 조건(CC0 등) 표기를 못 찾음 → 받지 않음(손으로 확인)"
    m = re.findall(p.get("무늬") or r"https?://[^\"'\s]+?\.zip", html)
    if not m: return None, "쪽에서 zip 주소를 못 찾음 → 손으로 받기"
    return urllib.parse.urljoin(page, m[0]), "쪽에서 찾음(조건 표기 확인)"

# ── 풀기(안전) ───────────────────────────────────────────────────────────────────
def _bad_name(n):
    n = n.replace("\\", "/")
    if n.startswith("/") or re.match(r"^[A-Za-z]:", n) or "\x00" in n: return True
    return any(x == ".." for x in n.split("/"))

def _is_link(zi):
    return stat.S_ISLNK((zi.external_attr >> 16) & 0xFFFF)

def plan_zip(zpath):
    """압축 안을 미리 훑어 (풀 것, 뺀 것[(이름, 사유)], 풀린 크기 합)."""
    take, skip, total = [], [], 0
    with zipfile.ZipFile(zpath) as zf:
        for zi in zf.infolist():
            n = zi.filename
            if zi.is_dir(): continue
            if _bad_name(n): skip.append((n, "경로 벗어남")); continue
            if _is_link(zi): skip.append((n, "연결(심볼릭)")); continue
            ext = os.path.splitext(n)[1].lower()
            if ext in EXEC_EXT: skip.append((n, "실행 파일·스크립트")); continue
            if ext == ".zip": take.append(zi); total += zi.file_size; continue   # 안쪽 압축은 한 겹만 다시 검사하며 풂
            if ext not in DATA_EXT and not os.path.basename(n).upper().startswith(("LICENSE", "LICENCE", "README", "COPYING")):
                skip.append((n, f"모르는 형식({ext})")); continue
            take.append(zi); total += zi.file_size
    return take, skip, total

def safe_extract(zpath, dst, depth=0):
    """dst 안으로만 풂. 돌려줌: (풀린 파일 목록(dst 기준), 뺀 것)."""
    take, skip, total = plan_zip(zpath)
    csize = max(1, os.path.getsize(zpath))
    if total > MAX_UNPACK or total / csize > MAX_RATIO: raise RuntimeError(f"풀린 크기가 비정상(압축 {csize}B → {total}B) — 풀지 않음")
    out = []; base = os.path.realpath(dst)
    with zipfile.ZipFile(zpath) as zf:
        for zi in take:
            parts = [AF.safe_name(x, 120) for x in zi.filename.replace("\\", "/").split("/") if x not in ("", ".")]
            fp = os.path.join(dst, *parts)
            if not os.path.realpath(fp).startswith(base + os.sep): skip.append((zi.filename, "경로 벗어남")); continue
            os.makedirs(os.path.dirname(fp), exist_ok=True)
            with zf.open(zi) as src, open(fp, "wb") as f: shutil.copyfileobj(src, f, 1 << 20)
            if fp.lower().endswith(".zip"):
                if depth >= 1: skip.append((zi.filename, "세 겹 이상 압축")); os.remove(fp); continue
                inner = fp[:-4]
                try:
                    o2, s2 = safe_extract(fp, inner, depth + 1)
                    out += [os.path.relpath(os.path.join(inner, x), dst) for x in o2]; skip += [(zi.filename + "!" + a, b) for a, b in s2]
                finally:
                    try: os.remove(fp)
                    except Exception: pass
                continue
            out.append(os.path.relpath(fp, dst))
    return out, skip

def lfs_pointers(dst, files):
    bad = []
    for f in files:
        p = os.path.join(dst, f)
        if f.lower().endswith(MODEL_EXT + IMG_EXT) and os.path.getsize(p) < 300:
            try:
                if open(p, "rb").read(40).startswith(b"version https://git-lfs"): bad.append(f)
            except Exception: pass
    return bad

def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()

# ── 목록 ─────────────────────────────────────────────────────────────────────────
def load_list(path=None):
    L = json.load(open(path or LIST, encoding="utf-8"))
    for p in L["묶음"]:
        if not re.match(r"^[0-9A-Za-z_\-]+$", p["id"]): raise ValueError(f"묶음 id 에 쓸 수 없는 글자: {p['id']}")
    return L

def pack_dir(p, root):
    g = p.get("갈래") if p.get("갈래") in AF.GROUPS + ("동작",) else "기타"
    return os.path.join(root, AF.safe_name(p["창고"].lower()), g, p["id"])

def inbox_files(p, root):
    d = os.path.join(root, INBOX, p["id"])
    fs = sorted(glob.glob(os.path.join(d, "*.zip")))
    if not fs and p.get("손파일") and p["손파일"] != "*.zip":   # 묶음 폴더를 안 만들고 _손으로받기 바로 아래 둔 경우: 이름 무늬로
        fs = sorted(f for f in glob.glob(os.path.join(root, INBOX, "*.zip")) if fnmatch.fnmatch(os.path.basename(f).lower(), p["손파일"].lower()))
    return fs

def manual_text(packs, root, done_ids):
    rows = [p for p in packs if p.get("상태") != "보류" and p["id"] not in done_ids and p.get("_손으로")]
    hold = [p for p in packs if p.get("상태") == "보류"]
    L = ["# 손으로 받기 목록 — 브라우저로 받아 아래 폴더에 zip 을 그대로 두면 다음 묶음 받기 때 풀고 대장에 올림",
         f"# 둘 곳: {os.path.join(root, INBOX)}\\<묶음id>\\  (파일 이름은 그대로, 압축 풀지 말 것)", f"# 만든 때: {time.strftime('%Y-%m-%d %H:%M')}", ""]
    for p in rows:
        L += [f"[{p['id']}] {p['창고']} · {p['이름']} · 갈래 {p.get('갈래')} · 약 {p.get('예상MB', '?')}MB · {p.get('이용조건')}",
              f"  받을 쪽: {p.get('쪽주소')}", f"  받는 법: {p.get('받는법') or '쪽의 내려받기 단추(무료판)'}",
              f"  둘 곳: {os.path.join(root, INBOX, p['id'])}\\", f"  왜 손으로: {p.get('_손으로')}", ""]
    if not rows: L.append("(지금 손으로 받을 것 없음)")
    if hold:
        L += ["", "# 보류(조건 불분명 — 쪽에서 조건을 확인한 뒤 목록의 「상태」를 「받기」로 바꿔야 받음)"]
        L += [f"[{p['id']}] {p['이름']} · {p.get('쪽주소')} · {p.get('보류사유', '')}" for p in hold]
    return "\n".join(L) + "\n"

# ── 한 묶음 ───────────────────────────────────────────────────────────────────────
def do_pack(p, root, lock, opener=_open, get_text=_get_text, ph_get=None, min_free=MIN_FREE):
    """돌려줌: {상태: 받음|이미있음|손으로|보류|거절|실패|멈춤, 사유, ...}"""
    pid = p["id"]
    if p.get("상태") == "보류": return {"상태": "보류", "사유": p.get("보류사유", "조건 불분명")}
    okk, need, why = AF.judge_license(p.get("이용조건"))
    if not okk:
        AF.reject_log(p["창고"], pid, p.get("이용조건"), why, root, {"묶음": True}); return {"상태": "거절", "사유": why}
    if p.get("방식") == "창구": return do_api_pack(p, root, ph_get, min_free, lock)
    L = AF.load_ledger(root)
    old = AF.find_rec(L, p["창고"].lower(), pid)
    if old and old.get("종류") == "묶음": return {"상태": "이미있음", "사유": old.get("받은때")}
    ok, f = enough_space(root, int(float(p.get("예상MB") or 0) * 1024 ** 2 * 3), min_free)   # 압축 + 풀린 것 ≈ 3배
    if not ok: return {"상태": "멈춤", "사유": f"D 드라이브 남은 공간 {f / 1024 ** 3:.1f}GB — 20GB 미만이면 멈춤"}
    src, via = None, p.get("방식")
    files = inbox_files(p, root)
    if files: src, via = files[0], "손으로 받은 파일"
    elif p.get("방식") == "자동":
        url = p["주소"]
    elif p.get("방식") == "쪽찾기":
        try: url, why2 = find_on_page(p, get_text)
        except Exception as e: url, why2 = None, f"쪽 읽기 실패({str(e)[:80]}) → 손으로 받기"
        log("  쪽찾기:", why2)
        if not url: p["_손으로"] = why2; return {"상태": "손으로", "사유": why2}
        p["_찾은주소"] = url
    else:
        p["_손으로"] = "단추를 눌러야 받는 곳(자동으로 우회하지 않음)"; return {"상태": "손으로", "사유": "zip 아직 없음 — 손으로 받기 목록에 올림"}
    if not src:
        name = AF.safe_name(urllib.parse.unquote(os.path.basename(urllib.parse.urlparse(url).path)) or pid + ".zip")
        src = os.path.join(root, PART, pid + "__" + name)
        try: download(url, src, lock, opener, root=root, min_free=min_free)
        except Exception as e:
            if "남은 공간" in str(e): return {"상태": "멈춤", "사유": str(e)}
            p["_손으로"] = f"자동 받기 실패({str(e)[:80]})"; return {"상태": "손으로", "사유": f"자동 받기 실패 → 손으로 받기 목록에 올림: {str(e)[:120]}"}
    auto = src.startswith(os.path.join(root, PART))
    def drop():
        if auto:
            try: os.remove(src)
            except Exception: pass
    if not zipfile.is_zipfile(src):
        drop(); return {"상태": "실패", "사유": f"zip 이 아님({os.path.basename(src)}) — " + ("받은 것은 지움(로그인 쪽 등)" if auto else "손으로 둔 파일 확인 필요") + ", 실행하지 않음"}
    dst = pack_dir(p, root)
    if os.path.exists(dst): shutil.rmtree(dst)   # 반쯤 풀린 흔적은 지우고 다시
    _, _, total = plan_zip(src)
    ok, f = enough_space(root, total, min_free)
    if not ok: return {"상태": "멈춤", "사유": f"풀면 남은 공간이 20GB 아래로 내려감(남은 {f / 1024 ** 3:.1f}GB, 풀 크기 {total / 1024 ** 2:.0f}MB)"}
    try: got, skip = safe_extract(src, dst)
    except Exception as e:
        shutil.rmtree(dst, ignore_errors=True); return {"상태": "실패", "사유": str(e)[:200]}
    lfs = lfs_pointers(dst, got)
    if lfs and len(lfs) >= max(1, len([g for g in got if g.lower().endswith(MODEL_EXT)]) // 2):
        shutil.rmtree(dst, ignore_errors=True); drop(); p["_손으로"] = "깃허브 큰 파일 저장(LFS) 포인터만 들어 있음 — 저장소 쪽 「Download」 단추로 받아야 함"
        return {"상태": "손으로", "사유": p["_손으로"]}
    for n, r in skip: log("  풀지 않음", r, n[:160])
    models = sorted(g for g in got if g.lower().endswith(MODEL_EXT))
    size = sum(os.path.getsize(os.path.join(dst, g)) for g in got)
    rec = {"창고": p["창고"].lower(), "id": pid, "종류": "묶음", "이름": p["이름"], "갈래": p.get("갈래"), "작품": p.get("작품") or ["공통"],
           "꼬리표": p.get("꼬리표") or [], "이용조건": p.get("이용조건"), "조건주소": p.get("조건주소"), "조건근거": p.get("조건근거", ""),
           "조건확인날짜": p.get("확인날짜"), "조건판정": why, "상업": True, "변형": True, "표기필요": bool(need),
           "지은이": p.get("지은이") or p["창고"], "출처주소": p.get("쪽주소"), "내려받은주소": p.get("_찾은주소") or p.get("주소") or via,
           "받은방법": via, "폴더": os.path.relpath(dst, root), "압축크기": os.path.getsize(src), "압축해시": sha256(src),
           "크기바이트": size, "파일수": len(got), "모형수": len(models), "그림수": sum(1 for g in got if g.lower().endswith(IMG_EXT)),
           "부품": models, "뺀파일": [{"이름": n[:200], "사유": r} for n, r in skip][:300], "LFS포인터": lfs[:50],
           "받은때": time.strftime("%Y-%m-%d %H:%M:%S"), "학습금지조항": "없음(조건 원문 기준, 확인 " + str(p.get("확인날짜")) + ")"}
    if need: rec["표기문"] = p.get("표기문") or f"\"{p['이름']}\" by {p.get('지은이') or p['창고']} ({p.get('이용조건')}) — {p.get('쪽주소')}"
    def put(Lg):
        Lg["자산"] = [r for r in Lg["자산"] if not (r.get("창고") == rec["창고"] and r.get("id") == pid)]; Lg["자산"].append(rec)
    ledger_edit(root, put)
    if src.startswith(os.path.join(root, PART)):   # 자동으로 받은 압축은 풀었으면 지움(손으로 둔 것은 그대로 두고 「끝남」 표시)
        try: os.remove(src)
        except Exception: pass
    else:
        try: open(os.path.join(os.path.dirname(src), "_풀림.txt"), "w", encoding="utf-8").write(time.strftime("%Y-%m-%d %H:%M ") + os.path.basename(src) + "\n")
        except Exception: pass
    log(f"  받음 {pid} · {rec['이용조건']} · 파일 {len(got)}개(모형 {len(models)}) · {size / 1024 ** 2:.1f}MB · 뺀 것 {len(skip)}개")
    return {"상태": "받음", "사유": via, "파일수": len(got), "모형수": len(models), "크기MB": round(size / 1024 ** 2, 1), "뺀것": len(skip)}

# 2026-12-01 고침(decorative_book_set_01 「glTF 파일 없음」 뒤 멈춘 듯 보임). 원인: ① 실패한 자산을 어디에도 적지 않아 실행마다 같은 자산부터 다시 시도하고
# 「남은 개수」에서도 영영 안 빠져 상태가 늘 「이어감」 ② 받은 자산은 기록에 한 줄도 안 남겨(실패만 찍음) 실패 줄 뒤로 기록이 끊겨 멈춘 것처럼 보임
# ③ 실패해도 빈 폴더·덜 받은 파일이 남음 ④ 긴 받기 동안 잠금 시각을 갱신하지 않음.
# → 형식이 다른 자산(FormatMissing)은 바로 「건너뜀」으로 적고 다시 시도하지 않음, 일시 오류는 PH_RETRY 번까지 다음 실행에서 다시,
#   자산마다 받음·건너뜀을 기록에 찍고, 실패한 폴더는 지우고, 자산마다 잠금 시각을 갱신.
PH_SKIP_FILE = "polyhaven_건너뜀.json"   # {자산 id: {"사유", "때", "번", "영구"}}
PH_RETRY = 3

def _ph_skip_load(root):
    try:
        with open(os.path.join(root, PH_SKIP_FILE), encoding="utf-8") as f: d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception: return {}

def _ph_skip_save(root, d):
    p = os.path.join(root, PH_SKIP_FILE); t = p + ".쓰는중"
    try:
        with open(t, "w", encoding="utf-8") as f: json.dump(d, f, ensure_ascii=False, indent=1)
        os.replace(t, p)
    except Exception as e: log("  건너뜀 기록 못 씀", repr(e)[:120])

def _ph_skipped(s): return bool(s) and (bool(s.get("영구")) or int(s.get("번") or 0) >= PH_RETRY)

def do_api_pack(p, root, get=None, min_free=MIN_FREE, lock=None):
    """Poly Haven 전체 입체 — asset_fetch 의 ph_fetch 를 자산마다(이미 있는 것·건너뜀 기록에 오른 것은 건너뜀). 한 번에 「한번에」 개수까지만(기본 60) 받고 다음 실행 때 이어 감.
    한 자산이 실패해도 전체는 멈추지 않는다: 형식이 다른 자산은 건너뜀 기록(polyhaven_건너뜀.json)에 영구로, 일시 오류는 3번까지 다음 실행에서 다시."""
    get = get or AF.http_get
    if p["창고"] != "polyhaven": return {"상태": "실패", "사유": "창구 방식은 polyhaven 만"}
    try: models = get(f"{AF.PH}/assets?type=models")
    except Exception as e: return {"상태": "실패", "사유": f"목록 못 받음 {repr(e)[:120]}"}
    n_new = n_skip = 0; lim = int(p.get("한번에") or 60); maxf = int(p.get("최대면수") or 400000)
    have = {r.get("id") for r in AF.load_ledger(root)["자산"] if r.get("창고") == "polyhaven"}
    skip = _ph_skip_load(root)
    for aid, info in sorted(models.items()):
        aid_s = AF.safe_name(aid)
        if aid_s in have or _ph_skipped(skip.get(aid_s)): continue
        if info.get("polycount") and int(info["polycount"]) > maxf: continue
        if n_new >= lim: break
        ok, f = enough_space(root, 200 * 1024 ** 2, min_free)
        if not ok: return {"상태": "멈춤", "사유": f"남은 공간 {f / 1024 ** 3:.1f}GB"}
        if lock is not None:
            try: lock.touch()
            except Exception: pass
        g = AF.classify([aid, info.get("name") or ""] + list(info.get("categories") or []) + list(info.get("tags") or []))
        dst = os.path.join(root, "polyhaven", g, aid_s); new_dir = not os.path.isdir(dst); os.makedirs(dst, exist_ok=True)
        try: rec, files = AF.ph_fetch(aid, info, dst, get=get, res="1k", textures=False)
        except Exception as e:
            perm = isinstance(e, AF.FormatMissing) or "glTF 파일 없음" in str(e)
            s = dict(skip.get(aid_s) or {}); s.update({"사유": str(e)[:200] or repr(e)[:200], "때": time.strftime("%Y-%m-%d %H:%M:%S"), "번": int(s.get("번") or 0) + 1, "영구": bool(perm or s.get("영구"))})
            skip[aid_s] = s; _ph_skip_save(root, skip); n_skip += 1
            if new_dir: shutil.rmtree(dst, ignore_errors=True)   # 빈 폴더·덜 받은 파일을 남기지 않음(이번에 만든 폴더만)
            log(("  건너뜀(형식 다름)" if perm else f"  받기 실패(다음 실행에서 다시 {s['번']}/{PH_RETRY})"), aid_s, s["사유"][:120]); continue
        json.dump(info, open(os.path.join(dst, "정보.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        okk, need, why = AF.judge_license(rec.get("이용조건"))
        rec = dict(rec, 창고="polyhaven", id=aid_s, 갈래=g, 작품=["공통"], 찾은낱말="(전체 받기)", 표기필요=bool(need), 조건판정=why,
                   꼬리표=sorted({str(w).lower() for w in [aid] + list(info.get("categories") or []) + list(info.get("tags") or []) if w})[:40],
                   폴더=os.path.relpath(dst, root), 파일=[os.path.relpath(f, dst) for f in files],
                   크기바이트=sum(os.path.getsize(f) for f in files), 받은때=time.strftime("%Y-%m-%d %H:%M:%S"))
        ledger_edit(root, lambda Lg, rec=rec: Lg["자산"].append(rec) if not AF.find_rec(Lg, "polyhaven", rec["id"]) else None)
        n_new += 1; log(f"  받음 {n_new}/{lim}", aid_s, g)
    left = sum(1 for k, v in models.items() if AF.safe_name(k) not in have and not _ph_skipped(skip.get(AF.safe_name(k)))
               and not (v.get("polycount") and int(v["polycount"]) > maxf)) - n_new
    perm = sum(1 for v in skip.values() if v.get("영구"))
    return {"상태": "받음" if left <= 0 else "이어감", "사유": f"이번에 {n_new}개, 이번 건너뜀·실패 {n_skip}개(누적 형식 다름 {perm}개 — {PH_SKIP_FILE}), 남은 {max(0, left)}개"}

# ── 전체 ─────────────────────────────────────────────────────────────────────────
def run(list_path=None, only=None, group=None, root=None, opener=_open, get_text=_get_text, ph_get=None, min_free=MIN_FREE):
    root = root or ROOT; _LOGDIR[0] = root
    L = load_list(list_path); packs = L["묶음"]
    if only: packs = [p for p in packs if p["id"] in only]
    if group: packs = [p for p in packs if p.get("갈래") == group]
    res = {}
    with RunLock(root) as lock:
        ok, f = enough_space(root, 0, min_free)
        log(f"묶음 받기 시작 · {len(packs)}묶음 · D 남은 공간 {f / 1024 ** 3:.1f}GB")
        if not ok:
            log("  남은 공간이 20GB 미만이라 멈춤"); res["_전체"] = {"상태": "멈춤", "사유": f"남은 {f / 1024 ** 3:.1f}GB"}
        else:
            for p in packs:
                lock.touch(); log(f"[{p['id']}] {p['창고']} · {p['이름']} · {p.get('방식')}")
                try: r = do_pack(p, root, lock, opener, get_text, ph_get, min_free)
                except Exception as e: r = {"상태": "실패", "사유": repr(e)[:200]}
                res[p["id"]] = dict(r, 창고=p["창고"], 이름=p["이름"], 갈래=p.get("갈래"), 방식=p.get("방식"), 이용조건=p.get("이용조건"), 예상MB=p.get("예상MB"))
                if r["상태"] not in ("받음", "이미있음"): log("  →", r["상태"], r.get("사유", ""))
                if r["상태"] == "멈춤": log("남은 공간 부족으로 여기서 멈춤"); break
        done = {r.get("id") for r in AF.load_ledger(root)["자산"] if r.get("종류") == "묶음"}
        for p in L["묶음"]:
            if p.get("방식") == "손으로" and p["id"] not in done and not p.get("_손으로"): p["_손으로"] = "단추를 눌러야 받는 곳(자동으로 우회하지 않음)"
            if p["id"] in res and res[p["id"]]["상태"] == "손으로" and not p.get("_손으로"): p["_손으로"] = res[p["id"]]["사유"]
        for p in packs:   # 이번 실행에서 손으로 넘어간 것 반영
            q = next(x for x in L["묶음"] if x["id"] == p["id"])
            if p.get("_손으로"): q["_손으로"] = p["_손으로"]
        open(os.path.join(root, "손으로받기_목록.txt"), "w", encoding="utf-8").write(manual_text(L["묶음"], root, done))
        json.dump({"때": time.strftime("%Y-%m-%d %H:%M:%S"), "결과": res}, open(os.path.join(root, "묶음받기_결과.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        from collections import Counter
        log("끝 ·", dict(Counter(r["상태"] for r in res.values())))
    return res

def write_manual_list(list_path=None, root=None):
    root = root or ROOT; L = load_list(list_path); done = {r.get("id") for r in AF.load_ledger(root)["자산"] if r.get("종류") == "묶음"}
    for p in L["묶음"]:
        if p.get("방식") in ("손으로", "쪽찾기"): p["_손으로"] = "단추를 눌러야 받는 곳(자동으로 우회하지 않음)" if p["방식"] == "손으로" else "공식 쪽에서 자동으로 못 찾으면 손으로"
    os.makedirs(root, exist_ok=True); path = os.path.join(root, "손으로받기_목록.txt")
    open(path, "w", encoding="utf-8").write(manual_text(L["묶음"], root, done)); print("씀", path, flush=True); return path

def status(root=None, list_path=None):
    root = root or ROOT; L = load_list(list_path); led = AF.load_ledger(root)
    got = {r["id"]: r for r in led["자산"] if r.get("종류") == "묶음"}
    print(f"묶음 {len(L['묶음'])}개 · 받음 {len(got)}개 · 남은 공간 {free_bytes(root) / 1024 ** 3:.1f}GB", flush=True)
    for p in L["묶음"]:
        r = got.get(p["id"])
        print(f"  {'받음' if r else p.get('상태', '받기'):4} {p['id']:44} {p.get('방식'):4} {p.get('예상MB')}MB" + (f" → {r['크기바이트'] / 1024 ** 2:.0f}MB 파일 {r['파일수']} 모형 {r['모형수']}" if r else ""), flush=True)

# ── 동작 JSON 뽑기(블렌더, 창 없이) ────────────────────────────────────────────────
def blender_exe():
    for c in (os.environ.get("JJ_BLENDER"), os.path.join(ART, "blender", "blender.exe"), r"C:\Program Files\Blender Foundation\Blender 4.2\blender.exe"):
        if c and os.path.exists(c): return c
    hits = glob.glob(os.path.join(ART, "**", "blender.exe"), recursive=True)
    return hits[0] if hits else None

def export_motions(root=None, only=None, nf=12):
    r"""동작 묶음(갈래 「동작」 또는 꼬리표 「동작」)의 glb·fbx 를 블렌더 -b 로 열어 anim_export.py 로 관절 JSON → D:\art_train\동작자료\칸\<묶음id>\.
    블렌더는 받은 파일을 「가져오기」만 함(.blend 는 열지 않음 — 안에 든 스크립트가 돌 수 있어서)."""
    root = root or ROOT; _LOGDIR[0] = root; bl = blender_exe()
    if not bl: log("블렌더 없음 — art_jobs 「동작도구설치」 먼저"); return False
    sc = os.path.join(HERE, "anim_export.py"); outroot = os.path.join(ART, "동작자료", "칸"); n = 0
    for r in AF.load_ledger(root)["자산"]:
        if r.get("종류") != "묶음" or (only and r["id"] not in only): continue
        if r.get("갈래") != "동작" and "동작" not in (r.get("꼬리표") or []): continue
        od = os.path.join(outroot, r["id"]); os.makedirs(od, exist_ok=True)
        for f in r.get("부품") or []:
            if not f.lower().endswith((".glb", ".fbx")): continue
            try:
                subprocess.run([bl, "-b", "--factory-startup", "--disable-autoexec", "-P", sc, "--", os.path.join(root, r["폴더"], f), od, str(nf)],
                               timeout=900, capture_output=True, creationflags=NOWIN); n += 1
            except Exception as e: log("  동작 뽑기 실패", f, str(e)[:120])
        log(f"  {r['id']} 동작 JSON {len(glob.glob(os.path.join(od, '*.json')))}개")
    log(f"동작 뽑기 끝 · 파일 {n}개 처리")
    return True

# ── 자체 검사(망 없이 가짜 묶음) ───────────────────────────────────────────────────
def self_test():
    import io, tempfile
    ok = True
    def must(c, m):
        nonlocal ok; print(("  통과 " if c else "  실패 ") + m, flush=True); ok = ok and bool(c)
    tmp = tempfile.mkdtemp(prefix="묶음시험_"); root = os.path.join(tmp, "자산창고"); os.makedirs(root)
    def mkzip(entries, link=None):
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            for n, d in entries: z.writestr(n, d)
            if link:
                zi = zipfile.ZipInfo(link); zi.external_attr = (stat.S_IFLNK | 0o777) << 16; z.writestr(zi, "/etc/passwd")
        return b.getvalue()
    inner = mkzip([("Sword.glb", b"g" * 500)])
    Z = {"https://x/pack.zip": mkzip([("Pack/Models/Knight.glb", b"k" * 4000), ("Pack/Models/Castle.fbx", b"c" * 3000), ("Pack/Textures/atlas.png", b"p" * 900),
                                       ("Pack/License.txt", b"CC0"), ("Pack/tools/setup.exe", b"MZ"), ("Pack/addons/plugin.gd", b"extends"),
                                       ("../../탈출.glb", b"x"), ("C:/Windows/x.glb", b"x"), ("Pack/inner.zip", inner)], link="Pack/link.glb"),
         "https://x/lfs.zip": mkzip([("m/a.glb", b"version https://git-lfs.github.com/spec/v1\noid sha256:abc\nsize 1000\n"), ("m/b.glb", b"version https://git-lfs.github.com/spec/v1\n")]),
         "https://kenney.example/media/pages/assets/town/abc/kenney_town.zip": mkzip([("town/house.glb", b"h" * 2000)]),
         "https://x/notzip.zip": b"<html>login</html>"}
    calls = []
    class R:
        def __init__(s, data, code): s.data, s.status, s.pos = data, code, 0; s.headers = {"Content-Length": str(len(data))}
        def read(s, n=-1):
            b = s.data[s.pos:s.pos + n] if n > 0 else s.data[s.pos:]; s.pos += len(b); return b
        def getcode(s): return s.status
        def close(s): pass
    def opener(url, start=0, **_):
        calls.append((url, start))
        if url not in Z: raise IOError("404")
        d = Z[url]; return R(d[start:], 206 if start else 200)
    PAGES = {"https://kenney.example/robots.txt": "User-agent: *\nDisallow: /secret\n",
             "https://kenney.example/assets/town": '<a href="https://kenney.example/media/pages/assets/town/abc/kenney_town.zip">Download</a> License: Creative Commons CC0',
             "https://blocked.example/robots.txt": "User-agent: *\nDisallow: /\n",
             "https://nolic.example/robots.txt": "", "https://nolic.example/assets/a": '<a href="https://nolic.example/a.zip">x</a> all rights reserved'}
    def get_text(u):
        if u in PAGES: return PAGES[u]
        raise IOError("404")
    lst = {"묶음": [
        {"id": "t_auto", "창고": "Quaternius", "이름": "가짜 판타지", "갈래": "판타지", "꼬리표": ["기사"], "방식": "자동", "주소": "https://x/pack.zip", "쪽주소": "https://x/page",
         "이용조건": "CC0 1.0", "조건주소": "https://cc0", "확인날짜": "2026-12-01", "예상MB": 1, "상태": "받기"},
        {"id": "t_by", "창고": "Someone", "이름": "가짜 BY", "갈래": "자연", "방식": "자동", "주소": "https://kenney.example/media/pages/assets/town/abc/kenney_town.zip",
         "쪽주소": "https://by/page", "이용조건": "CC BY 4.0", "지은이": "홍길동", "확인날짜": "2026-12-01", "예상MB": 1, "상태": "받기"},
        {"id": "t_nc", "창고": "Bad", "이름": "비상업", "갈래": "자연", "방식": "자동", "주소": "https://x/pack.zip", "이용조건": "CC BY-NC 4.0", "예상MB": 1, "상태": "받기"},
        {"id": "t_hold", "창고": "Q", "이름": "보류", "갈래": "판타지", "방식": "손으로", "쪽주소": "https://q/p", "이용조건": "미확인", "상태": "보류", "보류사유": "조건 미확인"},
        {"id": "t_manual", "창고": "KayKit", "이름": "손으로 받을 것", "갈래": "동작", "방식": "손으로", "쪽주소": "https://itch/p", "손파일": "*nim*.zip",
         "이용조건": "CC0 1.0", "예상MB": 1, "상태": "받기", "받는법": "Download Now"},
        {"id": "t_page", "창고": "Kenney", "이름": "쪽찾기", "갈래": "건물", "방식": "쪽찾기", "쪽주소": "https://kenney.example/assets/town",
         "무늬": r"https?://kenney\.example/media/[^\"'\s]+?\.zip", "조건확인무늬": "CC0", "이용조건": "CC0 1.0", "예상MB": 1, "상태": "받기"},
        {"id": "t_blocked", "창고": "Kenney", "이름": "막힌 쪽", "갈래": "건물", "방식": "쪽찾기", "쪽주소": "https://blocked.example/assets/a", "이용조건": "CC0 1.0", "예상MB": 1, "상태": "받기"},
        {"id": "t_nolic", "창고": "Kenney", "이름": "조건 표기 없는 쪽", "갈래": "건물", "방식": "쪽찾기", "쪽주소": "https://nolic.example/assets/a", "조건확인무늬": "CC0", "이용조건": "CC0 1.0", "예상MB": 1, "상태": "받기"},
        {"id": "t_lfs", "창고": "KayKit", "이름": "LFS", "갈래": "인물", "방식": "자동", "주소": "https://x/lfs.zip", "이용조건": "CC0 1.0", "예상MB": 1, "상태": "받기"},
        {"id": "t_404", "창고": "KayKit", "이름": "없는 주소", "갈래": "인물", "방식": "자동", "주소": "https://x/none.zip", "쪽주소": "https://x/none", "이용조건": "CC0 1.0", "예상MB": 1, "상태": "받기"},
        {"id": "t_html", "창고": "KayKit", "이름": "zip 아님", "갈래": "인물", "방식": "자동", "주소": "https://x/notzip.zip", "이용조건": "CC0 1.0", "예상MB": 1, "상태": "받기"}]}
    lp = os.path.join(tmp, "목록.json"); json.dump(lst, open(lp, "w", encoding="utf-8"), ensure_ascii=False)
    # 공간 부족이면 아무것도 받지 않음
    r0 = run(lp, root=root, opener=opener, get_text=get_text, min_free=10 ** 18)
    must(r0.get("_전체", {}).get("상태") == "멈춤" and not calls, "남은 공간이 기준 미만이면 받기 전에 멈춤")
    # 이어 받기: 앞부분이 .part 로 남아 있으면 그 뒤부터
    pp = os.path.join(root, PART, "t_auto__pack.zip.part"); os.makedirs(os.path.dirname(pp), exist_ok=True)
    open(pp, "wb").write(Z["https://x/pack.zip"][:100])
    import time as _t; sleep0 = _t.sleep; _t.sleep = lambda s: None   # 시험에서는 다시 시도 기다림 없앰
    try: res = run(lp, root=root, opener=opener, get_text=get_text, min_free=0)
    finally: _t.sleep = sleep0
    must(("https://x/pack.zip", 100) in calls, "이어 받기: 받다 만 100바이트 뒤부터 요청(Range)")
    must(res["t_auto"]["상태"] == "받음", "자동 묶음 받음·풂")
    d = os.path.join(root, "quaternius", "판타지", "t_auto")
    must(os.path.exists(os.path.join(d, "Pack", "Models", "Knight.glb")) and os.path.exists(os.path.join(d, "Pack", "inner", "Sword.glb")), "모형·안쪽 압축(한 겹)까지 풂")
    must(not os.path.exists(os.path.join(d, "Pack", "tools", "setup.exe")) and not os.path.exists(os.path.join(d, "Pack", "addons", "plugin.gd")), "실행 파일·스크립트는 풀지 않음")
    must(not any("탈출" in f for f in os.listdir(tmp)) and not os.path.exists(os.path.join(root, "quaternius", "탈출.glb")) and not os.path.exists(os.path.join(d, "link.glb")) and not os.path.exists(os.path.join(d, "Pack", "link.glb")),
         "경로 벗어남(../ · C:/)·연결 항목 버림")
    L = AF.load_ledger(root); rec = AF.find_rec(L, "quaternius", "t_auto")
    must(rec and rec["종류"] == "묶음" and rec["모형수"] == 3 and rec["파일수"] == 5 and rec["압축해시"] and rec["조건주소"] == "https://cc0" and rec["조건확인날짜"] == "2026-12-01",
         "대장: 묶음 한 줄(모형 수·파일 수·해시·조건 주소·확인 날짜)")
    must({x["사유"] for x in rec["뺀파일"]} >= {"실행 파일·스크립트", "경로 벗어남", "연결(심볼릭)"}, "대장 「뺀파일」에 뺀 사유 기록")
    must(not os.path.exists(pp) and not os.listdir(os.path.join(root, PART)), "자동으로 받은 압축은 풀고 지움(LFS·zip 아닌 응답도 지움)")
    rb = AF.find_rec(L, "someone", "t_by")
    must(rb and rb["표기필요"] is True and "홍길동" in rb["표기문"], "CC BY 묶음은 표기 의무로 대장에")
    must(res["t_nc"]["상태"] == "거절" and "NC" in res["t_nc"]["사유"] and not os.path.exists(os.path.join(root, "bad")), "비상업 묶음은 받지 않고 거절")
    must(res["t_hold"]["상태"] == "보류", "보류 묶음은 받지 않음")
    must(res["t_manual"]["상태"] == "손으로", "손으로 받을 묶음은 손으로 받기 목록으로")
    must(res["t_page"]["상태"] == "받음" and AF.find_rec(L, "kenney", "t_page")["내려받은주소"].endswith("kenney_town.zip"), "쪽찾기: robots 허용·조건 표기 확인 뒤 zip 주소 찾아 받음")
    must(res["t_blocked"]["상태"] == "손으로" and "robots" in res["t_blocked"]["사유"], "쪽찾기: robots 가 막으면 읽지 않고 손으로")
    must(res["t_nolic"]["상태"] == "손으로" and "조건" in res["t_nolic"]["사유"], "쪽찾기: 쪽에 조건 표기가 없으면 받지 않음")
    must(res["t_lfs"]["상태"] == "손으로" and "LFS" in res["t_lfs"]["사유"] and not os.path.exists(os.path.join(root, "kaykit", "인물", "t_lfs")), "깃허브 LFS 포인터만 있으면 지우고 손으로")
    must(res["t_404"]["상태"] == "손으로" and res["t_html"]["상태"] == "실패", "주소가 죽으면 손으로, zip 아닌 응답은 실패(실행하지 않음)")
    mt = open(os.path.join(root, "손으로받기_목록.txt"), encoding="utf-8").read()
    must("t_manual" in mt and "_손으로받기" in mt and "https://itch/p" in mt and "t_hold" in mt and "t_auto" not in mt, "손으로 받기 목록: 받을 쪽·둘 곳·보류 따로")
    # 손으로 둔 zip → 다음 실행에서 풂
    ib = os.path.join(root, INBOX, "t_manual"); os.makedirs(ib)
    open(os.path.join(ib, "KayKit Animations Free.zip"), "wb").write(mkzip([("Anim/Rig_Medium_General.glb", b"a" * 800), ("Anim/Rig_Medium_CombatMelee.fbx", b"b" * 900)]))
    r2 = run(lp, only={"t_manual", "t_auto"}, root=root, opener=opener, get_text=get_text, min_free=0)
    must(r2["t_manual"]["상태"] == "받음" and r2["t_auto"]["상태"] == "이미있음", "손으로 둔 zip 을 풀어 대장에 올림 · 이미 받은 묶음은 건너뜀")
    must(os.path.exists(os.path.join(ib, "_풀림.txt")) and os.path.exists(os.path.join(ib, "KayKit Animations Free.zip")), "손으로 둔 원본은 지우지 않고 「풀림」 표시")
    with RunLock(root):
        try: RunLock(root).__enter__(); must(False, "잠금")
        except FileExistsError: must(True, "잠금: 동시에 두 번 돌지 않음")
    # 묶음 부품을 컷에 쓰면 쓰임·크레딧
    AF.record_use("someone", "t_by", "1화", "c007", "배경 나무", root=root, 부품="town/house.glb")
    cr = AF.credits_for("1화", root=root)
    must(len(cr) == 1 and cr[0]["컷"] == ["c007"] and "홍길동" in cr[0]["문구"], "묶음 자산도 화·컷 쓰임 → 화별 크레딧에 뜸")
    # Poly Haven 창구 묶음(가짜 창구): 큰 면 수는 빼고, 한 번에 개수만큼, 다음 실행에서 이어 감
    PHF = {f"{AF.PH}/assets?type=models": {"chair_a": {"name": "Chair A", "categories": ["furniture"], "tags": ["chair"], "polycount": 900},
                                            "big_tree": {"name": "Big Tree", "categories": ["nature"], "tags": ["tree"], "polycount": 900000},
                                            "sword_b": {"name": "Sword B", "categories": ["props"], "tags": ["sword", "medieval"], "polycount": 500}},
           f"{AF.PH}/files/chair_a": {"gltf": {"1k": {"gltf": {"url": "https://dl/c.gltf", "include": {"c.bin": {"url": "https://dl/c.bin"}}}}}},
           f"{AF.PH}/files/sword_b": {"gltf": {"1k": {"gltf": {"url": "https://dl/s.gltf", "include": {"s.bin": {"url": "https://dl/s.bin"}}}}}},
           f"{AF.PH}/files/book_c": {"blend": {"1k": {"blend": {"url": "https://dl/b.blend"}}}, "fbx": {}},
           f"{AF.PH}/files/lamp_d": "망가진 응답"}
    PHF[f"{AF.PH}/assets?type=models"].update({"book_c": {"name": "Book C", "categories": ["props"], "tags": ["book"], "polycount": 300},
                                                "lamp_d": {"name": "Lamp D", "categories": ["props"], "tags": ["lamp"], "polycount": 300}})
    def phget(u, binary=False, **_):
        if binary: return b"\0" * 20
        if u.endswith("/files/lamp_d"): raise IOError("잠깐 끊김")
        return PHF[u]
    api = {"id": "ph_all", "창고": "polyhaven", "이름": "전체", "방식": "창구", "이용조건": "CC0 1.0", "한번에": 1}
    a1, a2, a2b, a3 = [do_api_pack(api, root, phget, 0) for _ in range(4)]   # 일시 오류 자산(lamp_d)이 3번 실패해 건너뜀이 될 때까지
    L = AF.load_ledger(root)
    must(a1["상태"] == "이어감" and a2["상태"] == "이어감" and a2b["상태"] == "이어감" and a3["상태"] == "받음" and AF.find_rec(L, "polyhaven", "chair_a")["갈래"] == "생활" and AF.find_rec(L, "polyhaven", "sword_b")["갈래"] == "판타지"
         and not AF.find_rec(L, "polyhaven", "big_tree") and "0개" in a3["사유"], "Poly Haven 전체: 한 번에 정한 개수씩 이어 받고, 40만 면 넘는 것은 뺌, 갈래 자동")
    sk = _ph_skip_load(root)
    must(sk.get("book_c", {}).get("영구") is True and not os.path.exists(os.path.join(root, "polyhaven", "판타지", "book_c")) and not AF.find_rec(L, "polyhaven", "book_c"),
         f"Poly Haven: glTF 없는 자산(형식 다름)은 멈추지 않고 건너뛰고 영구 기록·빈 폴더 안 남김 {sk.get('book_c')}")
    must(sk.get("lamp_d", {}).get("번") == PH_RETRY and not sk["lamp_d"].get("영구") and a1["상태"] == "이어감",
         f"Poly Haven: 일시 오류는 실행마다 다시(3번까지) 뒤 건너뜀, 그동안 다른 자산은 계속 받음 {sk.get('lamp_d')}")
    # 실제 목록 파일 형식
    real = load_list()
    must(all(p.get("이용조건") and p.get("조건주소") and p.get("확인날짜") and p.get("쪽주소") for p in real["묶음"]), "실제 목록: 묶음마다 조건·조건 주소·확인 날짜·쪽 주소")
    must(all(p["상태"] == "보류" or AF.judge_license(p["이용조건"])[0] for p in real["묶음"]), "실제 목록: 받기 묶음은 모두 문지기 통과(나머지는 보류)")
    must(all((p["방식"] != "자동") or p.get("주소", "").startswith("https://") for p in real["묶음"]), "실제 목록: 자동 묶음은 https 주소")
    shutil.rmtree(tmp, ignore_errors=True)
    print("자체 검사 통과" if ok else "자체 검사 실패", flush=True)
    return ok

def _opt(a, k, d=None):
    if k in a:
        i = a.index(k); return a[i + 1] if i + 1 < len(a) else d
    return d

if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] == "자체검사": sys.exit(0 if self_test() else 1)
    lp = _opt(a, "--목록"); only = set(str(_opt(a, "--묶음", "")).split(",")) - {""} or None
    if a[0] == "받기":
        r = run(lp, only=only, group=_opt(a, "--갈래")); sys.exit(0)
    if a[0] == "손목록": write_manual_list(lp)
    elif a[0] == "상태": status(list_path=lp)
    elif a[0] == "동작뽑기": export_motions(only=only)
    else: print(__doc__)
