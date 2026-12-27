# -*- coding: utf-8 -*-
r"""승인된 보정을 장부에 적고 공개 자료에 한꺼번에 넣는다. --적용 이 없으면 세기만 한다.
   python3 apply_scale.py <보정표.csv> <저장소 폴더> [--확장형만] [--적용 --백업 <저장소 밖 폴더>]
   python3 apply_scale.py --걷어내기 <저장소 폴더> [--적용]     넣은 보정 값만 걷어내고 장부에서도 지운다(언제든 쓸 수 있음)
   백업 폴더는 바뀌는 단지 파일 원본이다. 통째로 덮으면 그 뒤에 올라온 도면까지 옛것이 되므로, 적용 직후가 아니면 --걷어내기 를 쓴다
   장부 줄이 하나라도 어긋나면(자료에 없음·축척이 다름 등) 까닭별로 세어 보여 주고 그 줄은 장부에도 적지 않는다."""
import collections, copy, csv, glob, json, os, shutil, sys
import scale_ledger as L


def dump(o, f):
    s = json.dumps(o, ensure_ascii=False, separators=(',', ':')); open(f + '.t', 'w', encoding='utf-8').write(s); os.replace(f + '.t', f)


def main(a):
    go = '--적용' in a; ext = '--확장형만' in a; bk = a[a.index('--백업') + 1] if '--백업' in a else None
    if a and a[0] == '--걷어내기':
        PL = os.path.join(a[1], 'data', 'plans'); LF = os.path.join(a[1], 'tools', 'harness', 'scale_ledger.json'); led = L.load(LF); n = 0
        for f in sorted(glob.glob(os.path.join(PL, 'A*.json'))):
            P = json.load(open(f, encoding='utf-8')); c = os.path.basename(f)[:-5]; m = sum(L.lift(t, led.get(c + '_' + t['이름'])) == '걷어냄' for t in P['평형']); n += m
            if m and go: dump(P, f)
        if go: dump({}, LF)
        print('걷어낸 주택형', n, '· 적용함' if go else '· 세기만 함'); return 0
    rows = list(csv.DictReader(open(a[0], encoding='utf-8-sig'))); repo = a[1]; PL = os.path.join(repo, 'data', 'plans'); LF = os.path.join(repo, 'tools', 'harness', 'scale_ledger.json')
    if go and not bk: print('멈춤: --적용 에는 --백업 <폴더> 가 있어야 한다'); return 2
    if go and os.path.abspath(bk).startswith(os.path.abspath(repo) + os.sep): print('멈춤: 백업 폴더는 저장소 밖이어야 한다'); return 2
    if go and os.path.exists(bk) and os.listdir(bk): print('멈춤: 백업 폴더가 비어 있지 않다', bk); return 2
    why = collections.Counter(); T = {}
    for r in rows:
        if ext and r['그려진 꼴'] != '확장형으로 그려짐': why['확장형이 아님(고르지 않음)'] += 1; continue
        T[r['열쇠']] = {'배수': float(r['넓이 보정 배수']), '원래축척': float(r['원래 축척(mm/화소)']), '믿음': r.get('믿음', '')}
    led = L.load(LF); new = dict(led); out = []; seen = set()
    for f in sorted(glob.glob(os.path.join(PL, 'A*.json'))):
        P = json.load(open(f, encoding='utf-8')); c = os.path.basename(f)[:-5]; hit = 0
        for t in P['평형']:
            k = c + '_' + t['이름']
            if k not in T: continue
            seen.add(k); was = L.numbers(t['plan']); full = json.dumps(t, ensure_ascii=False, sort_keys=True); w = L.put(t, T[k]); why[w] += 1
            if w != '넣음': continue
            u = copy.deepcopy(t); L.lift(u)
            if L.numbers(u['plan']) != was: T[k]['원래값'] = was; u = copy.deepcopy(t); L.lift(u, T[k])      # 다시 재서 처음 값이 안 나오는 옛 도면은 처음 값을 장부에 둔다
            if json.dumps(u, ensure_ascii=False, sort_keys=True) != full: raise SystemExit('멈춤: 걷어내도 처음과 같지 않음 ' + k)
            new[k] = T[k]; hit = 1
        if hit: out.append((f, P))
    why['자료에 없음'] += len(set(T) - seen)
    print('표 줄', len(rows), '· 고른 줄', len(T), '· 바뀔 단지 파일', len(out)); [print('  %s: %d' % x) for x in why.items() if x[1]]
    if not go: print('세기만 함'); return 0
    os.makedirs(os.path.join(bk, 'plans'))
    for f, _ in out: shutil.copy2(f, os.path.join(bk, 'plans'))
    if os.path.exists(LF): shutil.copy2(LF, bk)
    dump(new, LF)      # 장부를 먼저: 중간에 끊겨도 다시 돌리면 이어진다
    for f, P in out: dump(P, f)
    print('적용함 · 장부', len(new), '줄 · 백업', bk); return 0


if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
