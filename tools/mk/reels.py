#!/usr/bin/env python3
"""분투기 쇼츠 → 인스타 릴스 예약 (2026-12-11 대표 「릴스 영상은 쇼츠 영상하고 똑같이, 유튜브랑 같이 연동」
「기존에 만들었던 거 1화부터 완결까지 매일매일, 업로드된 것과 같이」).

따로 만들지 않는다: 유튜브에 올라간 쇼츠(mk/story/episodes.json 에 유튜브 번호가 있는 화)와 **같은 mp4** 를
mk/reels/sNN.mp4 (공개 주소 https://jipjini.com/mk/reels/sNN.mp4)에 두고, 표지 sNN.jpg 를 뽑아,
mk/queue/reels.json 에 형식 「릴스」 글로 하루 1편씩 화 순서대로 넣는다 → build_queue.py → 콘솔이 예약시각에 릴스로 올린다.

- 예약시각 12:10: 주간 마케팅 글(19:30)과 겹치지 않고, 유튜브 쇼츠 첫 예약 시각(12:10)과 같은 점심 시간대.
- 두 번 예약 막기: mk/reels/예약.json(장부)에 한 번 들어간 화는 다시 날짜를 받지 않는다. 같은 영상(sha1)도 한 번만.
- 영상이 저장소에 없거나 9:16이 아닌 화는 「빠짐」으로만 알린다.
- 캡션(인스타 기준 mk/채널기준.md): 「화 제목 | 신혼집 인테리어 분투기 N화」 + 다음 화 예고 한 줄 + 이야기용 예시 표기 + 해시태그 5개까지. 스레드 줄은 만들지 않는다.
쓰임: python3 tools/mk/reels.py [--src <영상 가지를 꺼낸 폴더>] [--start 2026-12-12]
  --src 가 있으면 그 폴더의 mk/episodes/sNN.json 「파일」로 mk/video/<파일> 을 찾아 mk/reels/sNN.mp4 로 복사한다
  (없으면 git 의 origin/video 가지에서 꺼내 본다)."""
import json, os, sys, subprocess, hashlib, datetime, pathlib, shutil

ROOT = pathlib.Path(__file__).resolve().parents[2]
R = ROOT / "mk" / "reels"; LEDGER = R / "예약.json"; QF = ROOT / "mk" / "queue" / "reels.json"
SITE = "https://jipjini.com/mk/reels/"
TIME = "12:10"
SERIES = "신혼집 인테리어 분투기"
BASE_TAGS = ["신혼집인테리어", "인테리어견적", "집지니"]
KST = datetime.timezone(datetime.timedelta(hours=9))


def arg(k, d=None):
    return sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d


def ep_meta(src, sid):
    """영상 가지의 화 정보(파일 이름·태그). --src 폴더 → 없으면 git origin/video."""
    if src and (pathlib.Path(src) / "mk" / "episodes" / f"{sid}.json").exists():
        return json.load(open(pathlib.Path(src) / "mk" / "episodes" / f"{sid}.json", encoding="utf-8"))
    r = subprocess.run(["git", "-C", str(ROOT), "show", f"origin/video:mk/episodes/{sid}.json"], capture_output=True)
    return json.loads(r.stdout) if r.returncode == 0 else None


def bring_mp4(src, meta, dst):
    if dst.exists() or not meta: return dst.exists()
    name = meta.get("파일", "")
    if src and (pathlib.Path(src) / "mk" / "video" / name).exists():
        shutil.copyfile(pathlib.Path(src) / "mk" / "video" / name, dst); return True
    r = subprocess.run(["git", "-C", str(ROOT), "show", f"origin/video:mk/video/{name}"], capture_output=True)
    if r.returncode == 0 and len(r.stdout) > 100000:
        dst.write_bytes(r.stdout); return True
    return False


def probe(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration", "-of", "json", str(p)], capture_output=True, text=True)
    j = json.loads(r.stdout or "{}"); s = (j.get("streams") or [{}])[0]
    return s.get("width"), s.get("height"), float(j.get("format", {}).get("duration") or 0)


def main():
    src = arg("--src")
    R.mkdir(parents=True, exist_ok=True)
    eps = json.load(open(ROOT / "mk" / "story" / "episodes.json", encoding="utf-8"))
    eps = eps if isinstance(eps, list) else eps.get("episodes", [])
    eps = sorted([e for e in eps if e.get("youtube")], key=lambda e: e["n"])   # 유튜브에 올라간 화만
    led = json.load(open(LEDGER, encoding="utf-8")) if LEDGER.exists() else {"화": {}}
    today = datetime.datetime.now(KST).date()
    start = datetime.date.fromisoformat(arg("--start", str(today + datetime.timedelta(days=1))))
    days = [datetime.date.fromisoformat(v["예약시각"][:10]) for v in led["화"].values()]
    nxt = max([start] + [d + datetime.timedelta(days=1) for d in days])
    hashes = {v.get("sha1") for v in led["화"].values()}
    miss = []
    for e in eps:
        sid = f"s{e['n']:02d}"
        if sid in led["화"]: continue   # 이미 예약 — 다시 날짜 주지 않음
        meta = ep_meta(src, sid); mp4 = R / f"{sid}.mp4"
        if not bring_mp4(src, meta, mp4): miss.append(f"{e['n']}화: 영상 파일이 저장소에 없음"); continue
        w, h, dur = probe(mp4)
        if not (w and h and abs(w / h - 9 / 16) < 0.01): miss.append(f"{e['n']}화: 9:16 아님({w}x{h})"); mp4.unlink(); continue
        if dur > 90: miss.append(f"{e['n']}화: {dur:.0f}초 — 릴스 90초 넘음"); mp4.unlink(); continue
        sha = hashlib.sha1(mp4.read_bytes()).hexdigest()
        if sha in hashes: miss.append(f"{e['n']}화: 이미 예약된 영상과 같은 파일"); continue
        cover = R / f"{sid}.jpg"
        if not cover.exists():
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", "1.0", "-i", str(mp4), "-frames:v", "1", "-q:v", "3", str(cover)], check=True)
        led["화"][sid] = {"n": e["n"], "예약시각": f"{nxt.isoformat()} {TIME}", "sha1": sha, "길이초": round(dur), "유튜브": e["youtube"]}
        hashes.add(sha); nxt += datetime.timedelta(days=1)
    json.dump(led, open(LEDGER, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    by_n = {e["n"]: e for e in eps}
    items = []
    for sid, v in sorted(led["화"].items(), key=lambda kv: kv[1]["예약시각"]):
        e = by_n.get(v["n"])
        if not e: continue
        meta = ep_meta(src, sid) or {}
        title = f"{e['title']} | {SERIES} {e['n']}화"
        nx = by_n.get(e["n"] + 1)
        tease = f"다음 화: {nx['title']}" if nx else "다음 화는 준비 중입니다"
        tags = []
        for t in BASE_TAGS[:1] + [t for t in meta.get("tags", []) if t not in BASE_TAGS] + BASE_TAGS[1:]:
            t = t.replace(" ", "")
            if t and all("가" <= ch <= "힣" or ch.isdigit() for ch in t) and t not in tags: tags.append(t)
        tags = tags[:4] + ["집지니"] if "집지니" not in tags[:5] else tags[:5]
        body = "\n".join([title, tease, "고객 여정을 재구성한 이야기이며 금액은 이야기용 예시입니다.", "", " ".join("#" + t for t in tags)])
        items.append({"id": f"reel-{sid}", "예약시각": v["예약시각"], "연속극": True, "소재": [], "링크": f"https://jipjini.com/story/{e['n']}/",
                      "제목": title, "카드": [], "본문": body, "스레드": "", "형식": "릴스",
                      "영상": SITE + f"{sid}.mp4", "표지": SITE + f"{sid}.jpg", "길이초": v["길이초"], "사진": [],
                      "근거": {"연속극": f"유튜브 쇼츠와 같은 영상 youtube.com/shorts/{e['youtube']}"}})
    json.dump({"주": "분투기 릴스(유튜브 쇼츠와 같은 영상)", "글": items}, open(QF, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"릴스 예약 {len(items)}편" + (f" · {items[0]['예약시각']} ~ {items[-1]['예약시각']}" if items else ""))
    for m in miss: print("빠짐 —", m)
    return 0


if __name__ == "__main__":
    sys.exit(main())
