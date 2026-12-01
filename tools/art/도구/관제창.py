# -*- coding: utf-8 -*-
r"""관제창 — 미술팀 작업 전체를 한 창에서 본다(읽기 전용, 5초마다 새로 그림). 2026-12-01.

  python 관제창.py          ← 계속 갱신
  python 관제창.py 한번     ← 한 번만 찍고 끝(시험용)

보는 것: 감시(줄 처리기) 살아 있음 · 지금 도는 일 · 대기 줄 · 방금 끝난 일 · 그래픽 카드·CPU·메모리 · 놀고 있는 자원 · 감시 기록의 최근 오류 · 오늘 만든 세트/그림 수.
읽기만 하고 아무것도 멈추거나 지우지 않는다. 일은 모두 창 없이 돌고, 이 창 하나만 보인다.
"""
import glob, json, os, subprocess, sys, time

ART = r"D:\art_train"; REQ = os.path.join(ART, "요청"); REC = os.path.join(ART, "기록")


def jl(p, d=None):
    try: return json.load(open(p, encoding="utf-8"))
    except Exception: return d


def tail(p, n):
    try:
        with open(p, encoding="utf-8", errors="ignore") as f: return f.read().splitlines()[-n:]
    except Exception: return []


def 막대(v, w=20):
    v = max(0.0, min(100.0, v or 0.0)); k = int(round(v / 100 * w)); return "█" * k + "░" * (w - k)


def 화면():
    L = []; 지금 = time.time(); L.append("미술팀 관제창   " + time.strftime("%Y-%m-%d %H:%M:%S") + "   (5초마다 갱신 · 닫아도 일은 계속 돎)"); L.append("=" * 78)
    w = jl(os.path.join(REQ, "감시중.json"), {}) or {}; 나이 = 지금 - os.path.getmtime(os.path.join(REQ, "감시중.json")) if os.path.exists(os.path.join(REQ, "감시중.json")) else None
    상태 = "없음" if 나이 is None else ("정상" if 나이 < 120 else "멈춤 의심")
    L.append(f"감시(줄 처리기): {상태}" + (f" · 마지막 갱신 {int(나이)}초 전" if 나이 is not None else "")); 
    r = jl(os.path.join(REQ, "진행중.json"))
    L.append("지금 도는 일: " + (str(r.get("이름") or r)[:60] + (" · " + str(r.get("시작", "")) if isinstance(r, dict) else "") if r else "없음"))
    대기 = [os.path.basename(p) for p in sorted(glob.glob(os.path.join(REQ, "*.json"))) if os.path.basename(p) not in ("진행중.json", "감시중.json")]
    L.append(f"대기 줄: {len(대기)}건" + (" — " + ", ".join(대기[:4]) if 대기 else ""))
    L.append("")
    놀 = jl(os.path.join(REC, "놀고있음.json"), {}) or {}; n = 놀.get("지금") or {}
    L.append("자원 (5분마다 잼, 마지막 " + str(놀.get("갱신", "-")) + ")")
    for g in n.get("그래픽", []): L.append(f"  그래픽 {g['번호']} {g['이름'][-8:]:<9} {막대(g['평균'])} {g['평균']:5.1f}%  메모리 {g['메모리%']}%")
    L.append(f"  CPU        {막대(n.get('CPU평균'))} {n.get('CPU평균', 0):5.1f}%"); L.append(f"  메모리     {막대(n.get('메모리%'))} {n.get('메모리%') or 0:5.1f}%")
    보 = 놀.get("보고") or []; L.append("  ▶ 놀고 있음(두 번 이어짐): " + ", ".join(보) if 보 else "  놀고 있는 자원 없음")
    for x in n.get("남는자리") or []: L.append("  + 더 얹을 수 있음: " + x[:62])
    for x in n.get("줄막힘") or []: L.append("  !! 줄 막힘: " + x[:64])
    b = jl(os.path.join(REC, "배포어긋남.json"), {}) or {}
    if b:
        남 = len(b.get('없음') or []) + len(b.get('다름') or []); 보 = len(b.get('보류') or [])
        L.append(""); L.append(f"배달부(저장소 → 이 컴퓨터): 전체 {b.get('전체')} · 남은 어긋남 {남} · 세트일괄 끝나길 기다리는 것 {보} · 이 컴퓨터가 먼저 고쳐진 것 {len(b.get('충돌') or [])} · 마지막 {str(b.get('잰때', '-'))[-8:]}" + ("  일치" if not 남 else ""))
        for x in (b.get('배달') or [])[-3:]: L.append("  방금 배달: " + os.path.basename(x))
        for x in (b.get('실패') or [])[-2:]: L.append("  !! 배달 실패: " + str(x)[:60])
    L.append("")
    끝 = tail(os.path.join(REQ, "기록", "끝난작업.jsonl"), 4); L.append("방금 끝난 일")
    for x in 끝:
        try: j = json.loads(x); L.append(f"  {str(next((v for k, v in j.items() if k.startswith('끝')), ''))[-8:]}  {str(j.get('이름'))[:60]}")
        except Exception: pass
    오 = [x for x in tail(os.path.join(REQ, "기록", "감시_기록.txt"), 3)]
    L.append(""); L.append("감시 기록(최근)" + (" — 오류 반복이면 줄이 막힌 것" if any("실패" in x or "Error" in x for x in 오) else ""))
    for x in 오: L.append("  " + x[:74])
    return "\n".join(L)


if __name__ == "__main__":
    try: sys.stdout.reconfigure(encoding="utf-8")
    except Exception: pass
    if len(sys.argv) > 1 and sys.argv[1] == "한번": print(화면()); sys.exit(0)
    try:   # 창을 눌러도 멈추지 않게(빠른 편집 끔) + 깜빡임 없이 덮어쓰기(글자 제어 켬). 2026-12-01: 창을 누르면 「선택」 상태가 되어 지운 뒤 검은 화면에서 멈췄음
        import ctypes
        k = ctypes.windll.kernel32; hi = k.GetStdHandle(-10); ho = k.GetStdHandle(-11); m = ctypes.c_uint()
        k.GetConsoleMode(hi, ctypes.byref(m)); k.SetConsoleMode(hi, (m.value & ~0x0040) | 0x0080)
        k.GetConsoleMode(ho, ctypes.byref(m)); k.SetConsoleMode(ho, m.value | 0x0004)
    except Exception: pass
    os.system("cls")
    while True:
        t = 화면(); sys.stdout.write("\x1b[H" + "\n".join(x + "\x1b[K" for x in t.split("\n")) + "\x1b[J"); sys.stdout.flush(); time.sleep(5)
