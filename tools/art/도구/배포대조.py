# -*- coding: utf-8 -*-
r"""배포 대조 — 저장소(본 가지)에 있는 것과 대표 컴퓨터에 실제로 있는 것이 같은지 잰다(2026-12-01 조감독).

까닭: 세트 명세 5곳이 저장소에는 있는데 대표 컴퓨터로 안 옮겨져 가장 중요한 공정이 멈춰 있었다(같은 날 뼈대 코드·점검 도구도 같은 꼴).
  python 배포대조.py            ← D:\art_train\기록\배포목록.json(저장소 쪽 파일 지문)과 견주어 배포어긋남.json 을 씀
  python 배포대조.py 자체검사
배포목록.json 은 감독이 합칠 때마다 다시 넣는다: {"만든때": "...", "파일": {"D:\\...경로": "깃 지문(blob sha1)"}}
읽기 전용 — 파일을 옮기거나 고치지 않는다(옮기는 것은 감독).
"""
import hashlib, json, os, sys, time

REC = r"D:\art_train\기록"


def 지문(p):
    b = open(p, "rb").read(); return hashlib.sha1(b"blob %d\0" % len(b) + b).hexdigest()


def 대조(목록):
    없음, 다름 = [], []
    for p, h in sorted(목록.items()):
        if not os.path.exists(p): 없음.append(p)
        elif 지문(p) != h: 다름.append(p)
    return 없음, 다름


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "자체검사":
        import tempfile
        d = tempfile.mkdtemp(); a = os.path.join(d, "a.txt"); open(a, "wb").write(b"hello\n")
        ok = 지문(a) == "ce013625030ba8dba906f756967f9e9ca394464a" and 대조({a: "x", os.path.join(d, "b"): "y"}) == ([os.path.join(d, "b")], [a])
        print("자체검사", "통과" if ok else "실패"); sys.exit(0 if ok else 1)
    j = json.load(open(os.path.join(REC, "배포목록.json"), encoding="utf-8")); 없음, 다름 = 대조(j["파일"])
    out = {"잰때": time.strftime("%Y-%m-%d %H:%M:%S"), "목록만든때": j.get("만든때"), "전체": len(j["파일"]), "없음": 없음, "다름": 다름}
    json.dump(out, open(os.path.join(REC, "배포어긋남.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    try: sys.stdout.reconfigure(encoding="utf-8")
    except Exception: pass
    print(f"전체 {out['전체']} · 없음 {len(없음)} · 다름 {len(다름)}")
