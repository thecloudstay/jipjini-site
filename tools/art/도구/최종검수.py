# -*- coding: utf-8 -*-
r"""최종 검수 — 최종 조립(완성본 후보) 뒤에 오퍼스 이상이 영상을 보고 듣는 마지막 관문(2026-12-02 대표 「최종조립 후 검수과정 오퍼스 이상이 수행해서 완성물 만들어야지」).

흐름(시사판 금지 규칙과 함께): 조각 단위 검수 → 다시 그릴 컷 0 → 최종 조립(시사조립 돌기) → 이 도구 → 통과면 완성본
  1단 기계 검사(토큰 0): 길이(컷표 총초 ±0.5초) · 영상 크기 1440×1080 · 소리 줄 · 10초 구간별 소리 크기(−35데시벨 아래로 3초 넘게 빈 곳은 편집목록 「무음구간」만 허용)
       · 컷마다 가운데 칸 한 장을 뽑아 모아 보기 판(컷 24장씩) · 자막·대사·음악·효과음 건수
  2단 오퍼스 검수: 이 컴퓨터의 클로드 명령줄(--model opus)이 모아 보기 판과 기계 검사표를 직접 보고
       인물 일관성·손·얼굴·소품·배경 원근·90년대 레트로 감성·자막·컷 흐름을 컷마다 판정 → <기록>\최종검수\<때>.json
  3단 결과: 통과 → 결과\s01L_완성\s01L_완성본.mp4 로 복사 · 걸림 → 걸린 컷과 그 컷이 든 조각을 적고 문제 글(텔레그램) — 조각만 고쳐 다시 조립
요청: {"작업": "실행", "파일": "최종검수", "인자": ["s01L"]}  ← 시사조립 「돌기」가 끝나면 스스로 넣음
      python 최종검수.py 자체검사
창 없음. 삭제하지 않음(복사만). 인증 키·비밀값은 다루지 않는다.
"""
import glob, json, os, re, shutil, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(1, os.path.dirname(HERE))
NOWIN = 0x08000000 if os.name == "nt" else 0
MODEL = "opus"            # 대표 규칙: 시간·퀄리티에 영향을 주는 일은 오퍼스 이상
LIMIT_S = 1800
QUIET_DB, QUIET_S = -35.0, 3.0
PROMPT = """너는 집지니 애니 「신혼집 인테리어 분투기」 1화 최종 검수 감독이다. 모든 글은 한국어만(영어 단어·약자 금지).
완성본 후보 영상의 기계 검사표와 모아 보기 판(컷마다 가운데 칸 한 장)을 직접 열어 보고 컷마다 판정하라.
- 기계 검사표: {report}
- 모아 보기 판(그림 파일, 하나씩 열어 볼 것): {sheets}
- 컷표: {table}   검수 기준: D:\\art_train\\점검\\검수_s01L_컷별.json · 저장소 art\\작업방식_표준.md
판정 기준: ① 같은 인물이 컷마다 같은 얼굴·옷·안경·머리색(새신랑 둥근 테 안경, 새댁 크림 니트·민트 바지, 엄마 검은 올림머리·연보라 겉옷)
② 손가락·팔·발 잘림·뭉갬·세 번째 형체 ③ 소품이 각본과 맞고 엉뚱한 얼굴이 없음 ④ 인물이 바닥에 섬·원근 ⑤ 90년대 레트로·파스텔 그림체 유지
⑥ 자막이 화면 밖으로 나가지 않음 ⑦ 기계 검사표의 소리 빈 곳·길이 어긋남.
결과를 {out} 에 JSON 한 개로 써라: {{"판정": "통과" 또는 "걸림", "요약": "한 줄", "걸림": [{{"컷": "03-1", "까닭": "...", "고칠곳": "배경 층|배우 층|인물|소품|소리|자막|컷 흐름|각본"}}], "참고": ["..."]}}
고칠곳은 위 여덟 가지 중 하나만 쓴다(담당에게 그대로 넘어가 다시 공정을 탄다).
걸림이 하나라도 있으면 판정은 「걸림」. 고치지 말고 판정만 한다."""


def _now(): return time.strftime("%Y-%m-%d %H:%M:%S")
def _load(p, d=None):
    try: return json.load(open(p, encoding="utf-8"))
    except Exception: return d
def _dump(p, d):
    os.makedirs(os.path.dirname(p), exist_ok=True); tmp = p + ".tmp"
    json.dump(d, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1); os.replace(tmp, p)


def SJ():
    import 시사조립 as m; return m


def ffmpeg():
    try: return SJ().ffmpeg()
    except Exception: return shutil.which("ffmpeg")


def probe(path):
    r = subprocess.run([ffmpeg(), "-hide_banner", "-i", path], capture_output=True, text=True, errors="replace", creationflags=NOWIN)
    s = r.stderr; d = re.search(r"Duration: (\d+):(\d+):([\d.]+)", s); v = re.search(r"Video:.*?(\d{3,5})x(\d{3,5})", s)
    dur = int(d.group(1)) * 3600 + int(d.group(2)) * 60 + float(d.group(3)) if d else 0.0
    return {"길이": round(dur, 2), "크기": [int(v.group(1)), int(v.group(2))] if v else None, "소리": "Audio:" in s}


def loudness(path, dur, step=10.0):
    out = []; t = 0.0
    while t < dur:
        r = subprocess.run([ffmpeg(), "-hide_banner", "-ss", f"{t:.2f}", "-t", f"{min(step, dur - t):.2f}", "-i", path, "-vn", "-af", "volumedetect", "-f", "null", "-"],
                           capture_output=True, text=True, errors="replace", creationflags=NOWIN)
        m = re.search(r"mean_volume: (-?[\d.]+) dB", r.stderr); out.append({"초": round(t, 1), "평균dB": float(m.group(1)) if m else -91.0}); t += step
    return out


def quiet_spans(path, allowed):
    r = subprocess.run([ffmpeg(), "-hide_banner", "-i", path, "-vn", "-af", f"silencedetect=noise={QUIET_DB}dB:d={QUIET_S}", "-f", "null", "-"],
                       capture_output=True, text=True, errors="replace", creationflags=NOWIN)
    st = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", r.stderr)]; en = [float(x) for x in re.findall(r"silence_end: (-?[\d.]+)", r.stderr)]
    bad = []
    for a, b in zip(st, en + [1e9] * (len(st) - len(en))):
        if not any(x.get("시작초", 0) - 0.5 <= a and b <= x.get("끝초", 0) + 0.5 for x in allowed): bad.append([round(a, 2), round(min(b, 1e6), 2)])
    return bad


def sheets(path, cuts, outdir, per=24):
    os.makedirs(outdir, exist_ok=True); frames = []
    for c in cuts:
        t = float(c["시작초"]) + float(c["길이초"]) / 2; fp = os.path.join(outdir, f"_{c['컷']}.jpg")
        subprocess.run([ffmpeg(), "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", path, "-frames:v", "1", "-vf", "scale=480:-2", fp], creationflags=NOWIN)
        if os.path.isfile(fp): frames.append((c["컷"], fp))
    from PIL import Image, ImageDraw
    out = []
    for k in range(0, len(frames), per):
        part = frames[k:k + per]; cols = 6; rows = (len(part) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * 480, rows * 380), "white"); dr = ImageDraw.Draw(sheet)
        for i, (cid, fp) in enumerate(part):
            im = Image.open(fp).convert("RGB"); x, y = (i % cols) * 480, (i // cols) * 380
            sheet.paste(im, (x, y + 20)); dr.rectangle([x, y, x + 120, y + 20], fill="black"); dr.text((x + 6, y + 4), cid, fill="white")
        p = os.path.join(outdir, f"모아보기_{k // per + 1}.png"); sheet.save(p); out.append(p)
    for _, fp in frames:
        try: os.remove(fp)
        except Exception: pass
    return out


def machine(video, t, edit, outdir, qwen=True):
    pr = probe(video); bad = []
    if abs(pr["길이"] - float(t["총초"])) > 0.5: bad.append(f"길이 {pr['길이']}초 ≠ 컷표 {t['총초']}초")
    if pr["크기"] != [1440, 1080]: bad.append(f"크기 {pr['크기']}")
    if not pr["소리"]: bad.append("소리 줄 없음")
    q = quiet_spans(video, (edit or {}).get("무음구간", [])) if pr["소리"] else []
    if q: bad.append(f"허용 안 된 빈 소리 {len(q)}곳: {q[:5]}")
    try:
        qb = SJ().qwen_bad(SJ().plan(t)) if qwen else []
        if qb: bad.append(f"큐원 아닌 그림 {len(qb)}컷(화면 배치 금지): " + ", ".join(str(x[0]) for x in qb[:10]))
    except Exception as e: bad.append(f"큐원 대조 실패 {type(e).__name__}")
    rep = {"때": _now(), "영상": video, "재기": pr, "걸림": bad, "빈소리": q, "소리크기": loudness(video, pr["길이"]) if pr["소리"] else [],
           "건수": {"컷": len(t.get("컷", [])), "자막": len(t.get("자막", [])), "효과음": len(t.get("효과음", [])), "음악": len((edit or {}).get("음악", []))},
           "모아보기": sheets(video, t.get("컷", []), outdir)}
    return rep


def api_env():
    """2026-12-02 대표 「200달러 토큰」: 구독 주간 한도 대신 개발용 크레딧(API)으로 돌리게.
    D:\\art_train\\규격서\\비밀\\api키.txt 가 있으면 그 키를 이 작업의 클로드에만 넘김(컴퓨터 전체 설정은 건드리지 않음). 없으면 예전처럼 구독."""
    e = dict(os.environ, PYTHONUTF8="1")
    try:
        k = open(r"D:\art_train\규격서\비밀\api키.txt", encoding="utf-8").read().strip()
        if k.startswith("sk-ant-"): e["ANTHROPIC_API_KEY"] = k
    except OSError: pass
    return e


def claude_exe():
    c = shutil.which("claude")
    if c: return c
    g = glob.glob(os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\WinGet\Packages\Anthropic.ClaudeCode_*\claude.exe"))
    return g[0] if g else None


def ask_opus(prompt, cwd, runner=None):
    if runner: return runner(prompt)
    exe = claude_exe()
    if not exe: return "클로드 명령줄 없음", 127
    cmd = [exe, "-p", prompt, "--model", MODEL, "--permission-mode", "acceptEdits", "--add-dir", r"D:\art_train",
           "--allowedTools", "Read", "Write", "Glob", "Grep", "--disallowedTools", "Bash", "Edit", "WebFetch", "WebSearch"]
    try:
        r = subprocess.run(cmd, cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, timeout=LIMIT_S, creationflags=NOWIN, env=api_env())
        return r.stdout.decode("utf-8", "replace") + "\n" + r.stderr.decode("utf-8", "replace")[-1500:], r.returncode
    except subprocess.TimeoutExpired: return f"시간 넘음({LIMIT_S}초)", 124
    except Exception as e: return f"{type(e).__name__} {e}", 1


# 걸림 → 담당 → 다시 공정(대표 12-02 17:29 「수정보완 발생시 각 담당에게 수정보완 요구 후 다시 공정흐름 타는 걸로」)
담당표 = {   # 고칠곳 → (담당, 자동으로 다시 도는 길)
    "배경 층": ("컷 그리기(배경)", "검수표"), "배우 층": ("컷 그리기(배우)", "검수표"),
    "인물": ("캐릭터 디자이너", "검수표"), "소품": ("소품 설계", "검수표"),
    "소리": ("음향 감독", "조각"), "자막": ("촬영·편집 감독", "조각"),
    "컷 흐름": ("콘티·연출", "감독"), "각본": ("시리즈 구성·각본", "감독"), "조립": ("기술 감독", "감독")}
LAYER = {"배경 층": "배경만", "배우 층": "인물만", "인물": "인물만", "소품": "배경만"}
MAX_ROUND = 2   # 같은 화가 최종 검수에서 두 번 넘게 걸리면 감독에게(무한 고리 방지)


def route(v, A, d, ep="s01L"):
    """걸림을 담당별 수정 요구서로 나누고, 그림은 검수표 등급을 「다시 그리기」로 돌려 공정표가 다시 줄 세우게 한다.
    소리·자막은 그 조각만 다시 조립, 각본·콘티·조립은 감독 표(판단필요). → 돌림 요약."""
    if v.get("판정") == "통과": return {}
    ks = os.path.join(A, "점검", "검수_s01L_컷별.json"); kv = _load(ks, {"컷": {}}) or {"컷": {}}
    cut2pic = {c["컷"]: c.get("그림") for c in SJ().load_table().get("컷", [])}
    st = _load(os.path.join(A, "기록", "최종검수", "회차.json"), {}) or {}; rnd = int(st.get(ep, 0)) + 1; st[ep] = rnd
    _dump(os.path.join(A, "기록", "최종검수", "회차.json"), st)
    out = {"회차": rnd, "담당": {}, "다시그림": [], "다시조립": [], "감독": []}
    for x in v.get("걸림", []):
        where = x.get("고칠곳") or "조립"; who, path = 담당표.get(where, ("감독", "감독")); cut = x.get("컷") or "-"
        req = {"때": _now(), "화": ep, "컷": cut, "까닭": x.get("까닭"), "고칠곳": where, "담당": who, "최종검수": d, "회차": rnd}
        _dump(os.path.join(A, "기록", "수정요구", who.replace("·", "_").replace("(", "_").replace(")", ""), f"{cut}_{time.strftime('%m%d%H%M%S')}.json"), req)
        out["담당"].setdefault(who, []).append(cut)
        if rnd > MAX_ROUND: out["감독"].append(f"{cut} {where}"); continue
        if path == "검수표" and cut2pic.get(cut):
            g = cut2pic[cut]; kv["컷"].setdefault(g, {}); kv["컷"][g].update({"등급": "다시 그리기", "대상": LAYER.get(where, "둘 다"), "최종검수": x.get("까닭"), "최종검수때": _now()})
            out["다시그림"].append(cut)
        elif path == "조각": out["다시조립"].append(piece_of(cut))
        else: out["감독"].append(f"{cut} {where}")
    if out["다시그림"]:
        _dump(ks, kv)   # 검수표가 바뀌면 컷 그리기 계획이 그 컷을 다시 그림(합격 장부보다 최종 검수가 우선 — 등급만 고침)
        scenes = sorted({piece_of(c) for c in out["다시그림"]})
        put_req(A, f"5_최종검수돌림_공정표_{rnd}", {"작업": "실행", "파일": "공정표", "인자": ["세우기"] + scenes[:1] + scenes[-1:]})
    for sc in sorted(set(out["다시조립"]) - {piece_of(c) for c in out["다시그림"]}):
        put_req(A, f"5_최종검수돌림_조각{sc}_{rnd}", {"작업": "실행", "파일": "시사조립", "인자": ["조각", sc], "줄": "계산"})
    if out["감독"]:
        _dump(os.path.join(A, "기록", "공정_판단필요.json"), {"때": _now(), "까닭": f"최종 검수 {rnd}회차 — 사람(감독) 판단 필요: " + "; ".join(out["감독"][:8])})
    return out


def put_req(A, name, body):
    rq = os.path.join(A, "요청"); os.makedirs(rq, exist_ok=True); p = os.path.join(rq, name + ".json"); tmp = p + ".쓰는중"
    json.dump(body, open(tmp, "w", encoding="utf-8"), ensure_ascii=False); os.replace(tmp, p)


def piece_of(cut):
    return str(cut).split("-")[0]


def run(ep="s01L", art=None, video=None, runner=None):
    sj = SJ()
    if art: sj.set_art(art)
    A = sj.ART; t = sj.load_table(); edit = _load(os.path.join(A, "시사", "s01L_편집목록.json")) or _load(os.path.join(HERE, "..", "..", "..", "art", "편집", "s01L_편집목록.json"))
    video = video or os.path.join(A, "결과", "s01L_시사용", "s01L_시사용_3단.mp4")
    stamp = time.strftime("%m%d_%H%M%S"); d = os.path.join(A, "기록", "최종검수", stamp); os.makedirs(d, exist_ok=True)
    if not os.path.isfile(video): _dump(os.path.join(d, "판정.json"), {"판정": "걸림", "요약": "완성본 후보 영상 없음"}); return 1
    rep = machine(video, t, edit, d); _dump(os.path.join(d, "기계검사.json"), rep)
    out = os.path.join(d, "판정.json")
    txt, rc = ask_opus(PROMPT.format(report=os.path.join(d, "기계검사.json"), sheets=", ".join(rep["모아보기"]), table=t.get("_경로", ""), out=out), HERE, runner)
    open(os.path.join(d, "오퍼스답.txt"), "w", encoding="utf-8").write(f"종료 값 {rc}\n{txt}")
    v = _load(out) or {"판정": "걸림", "요약": f"오퍼스 판정 파일 없음(종료 값 {rc})", "걸림": []}
    if rep["걸림"]: v["판정"] = "걸림"; v.setdefault("걸림", []).extend({"컷": "-", "까닭": b, "고칠곳": "조립"} for b in rep["걸림"])
    v["조각"] = sorted({piece_of(x.get("컷")) for x in v.get("걸림", []) if x.get("컷") not in (None, "-")})
    _dump(out, v); _dump(os.path.join(A, "기록", "최종검수", "최근.json"), dict(v, 폴더=d, 영상=video, 때=_now()))
    v["돌림"] = route(v, A, d, ep)
    _dump(out, v)
    if v["판정"] == "통과":
        dst = os.path.join(A, "결과", f"{ep}_완성", f"{ep}_완성본.mp4"); os.makedirs(os.path.dirname(dst), exist_ok=True); shutil.copy2(video, dst)
        note = {"종류": "보고", "글": f"1화 최종 검수 통과 — 완성본 {dst}"}
    else:
        note = {"종류": "문제", "문제": True, "열쇠": "최종검수", "글": f"1화 최종 검수 걸림 {len(v.get('걸림', []))}건 — 조각 {', '.join(v['조각']) or '조립'}\n조치: 걸린 조각만 고쳐 다시 조립 → 최종 검수 다시({d})"}
    n = time.localtime(); after = time.strftime("%Y-%m-%d 08:00:00", n) if n.tm_hour < 8 else _now()
    _dump(os.path.join(A, "기록", "알림대기", f"최종검수_{stamp}.json"), dict(note, 만든때=_now(), 보낼때이후=after))
    return 0 if v["판정"] == "통과" else 1


def selftest():
    import tempfile
    bad = []
    def must(c, m): print(("통과 " if c else "실패 ") + m, flush=True); c or bad.append(m)
    tmp = tempfile.mkdtemp(prefix="최종검수시험_"); ex = ffmpeg()
    if not ex: print("ffmpeg 없음 — 건너뜀"); return 0
    v = os.path.join(tmp, "v.mp4")
    subprocess.run([ex, "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=1440x1080:rate=24:d=6", "-f", "lavfi", "-i", "sine=f=440:d=6",
                    "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", v], creationflags=NOWIN)
    t = {"총초": 6.0, "컷": [{"컷": "03-1", "시작초": 0, "길이초": 3}, {"컷": "03-2", "시작초": 3, "길이초": 3}], "자막": [], "효과음": []}
    rep = machine(v, t, {"무음구간": [], "음악": []}, os.path.join(tmp, "r"), qwen=False)
    must(not rep["걸림"] and rep["재기"]["소리"] and len(rep["모아보기"]) == 1, f"기계 검사: 걸림 없음·소리·모아보기 1장 ({rep['걸림']})")
    must(machine(v, dict(t, 총초=9.0), {}, os.path.join(tmp, "r2"), qwen=False)["걸림"][0].startswith("길이"), "길이 어긋남을 잡음")
    must(piece_of("10-4") == "10", "컷 → 조각")
    # 걸림 → 담당 → 다시 공정
    os.makedirs(os.path.join(tmp, "점검"), exist_ok=True); os.makedirs(os.path.join(tmp, "시사"), exist_ok=True)
    json.dump({"총초": 6.0, "컷": [{"컷": "03-1", "그림": "k03a", "시작초": 0, "길이초": 3}, {"컷": "04-2", "그림": "k04b", "시작초": 3, "길이초": 3}], "자막": [], "효과음": [], "검수": {}},
              open(os.path.join(tmp, "시사", "s01L_시사_컷표.json"), "w", encoding="utf-8"), ensure_ascii=False)
    json.dump({"컷": {"k03a": {"등급": "조정"}}}, open(os.path.join(tmp, "점검", "검수_s01L_컷별.json"), "w", encoding="utf-8"), ensure_ascii=False)
    SJ().set_art(tmp)
    r = route({"판정": "걸림", "걸림": [{"컷": "03-1", "까닭": "손가락 여섯", "고칠곳": "배우 층"}, {"컷": "04-2", "까닭": "대사 늦음", "고칠곳": "소리"},
                                     {"컷": "05-1", "까닭": "농담이 안 웃김", "고칠곳": "각본"}]}, tmp, tmp)
    kv = json.load(open(os.path.join(tmp, "점검", "검수_s01L_컷별.json"), encoding="utf-8"))
    rq = sorted(os.listdir(os.path.join(tmp, "요청")))
    must(kv["컷"]["k03a"]["등급"] == "다시 그리기" and kv["컷"]["k03a"]["대상"] == "인물만", "배우 층 걸림 → 검수표 다시 그리기(인물만)")
    must(any("공정표" in x for x in rq) and any("조각04" in x for x in rq), f"공정표 다시 세움 + 소리 걸린 조각만 다시 조립 {rq}")
    must(r["감독"] == ["05-1 각본"] and os.path.isdir(os.path.join(tmp, "기록", "수정요구", "시리즈 구성_각본")), f"각본은 담당 요구서 + 감독 판단 {r['감독']}")
    print("자체검사", "통과" if not bad else "걸림"); return 0 if not bad else 1


def main(a):
    if not a or a[0] == "자체검사": return selftest()
    return run(a[0])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
