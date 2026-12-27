# -*- coding: utf-8 -*-
"""자료 쪽에 싣는 실물 예시 그림의 밑 화면을 만든다. 실제 판매본·견본 파일만 읽는다. 금액·단지 이름은 가린 글자로 바꿔 그린다.
   판매본은 저장소에 없으므로 그 파일이 있는 곳에서 손으로 돌린다: python3 tools/goods_shots.py <나올 폴더> <외벽 판매본 폴더> <방별 면적표 견본.csv> <외벽 견본 번호> <그 단지 견본 글.txt> <관리비 견본 번호>
   견본 단지의 번호와 이름은 저장소에 적지 않는다. 머리줄은 시·도, 준공 연대, 세대수 범위로만, 공고일은 달까지만 적는다.
   나온 쪽(.html)마다 #x 를 1.5배로 찍어 assets/data/ex-*.webp 로 줄인다."""
import csv, json, os, re, sys, collections as C
from html import escape as e
O,F,V,CA,TA,CF=sys.argv[1:7]; F+='/'; os.makedirs(O,exist_ok=True); S=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))+'/'; sys.path.insert(0,S+'tools')
import price_table as P, data_words as W, goods_count as GC
G=json.load(open(S+'data/catalog/goods.json')); rd=lambda f:list(csv.reader(open(f,encoding='utf-8-sig')))
CSS='''*{box-sizing:border-box;margin:0;padding:0}body{background:#fff;color:#1C1F1B;font:400 15px/1.65 "IBM Plex Sans KR";font-variant-numeric:tabular-nums;word-break:keep-all}
.doc{width:840px;padding:44px 52px 40px;border:1px solid #DCDFD8}.top{display:flex;justify-content:space-between;align-items:center;padding-bottom:14px;border-bottom:1px solid #DCDFD8;color:#6B7067;font-size:14px}.br{display:flex;gap:8px;align-items:center;font-weight:700;font-size:18px;color:#1C1F1B}.br i{font-style:normal;width:28px;height:28px;border-radius:4px;background:#1F5E2E;color:#fff;display:grid;place-items:center;font-size:14px}
h1{font-size:30px;line-height:1.35;margin:26px 0 4px;letter-spacing:-.6px}h2{font-size:18px;font-weight:600;margin:26px 0 6px}.g{color:#6B7067}table{width:100%;border-collapse:collapse}th{font-weight:500;font-size:13.5px;color:#6B7067;text-align:left;border-bottom:1px solid #1C1F1B;padding:7px 8px 7px 0}td{border-bottom:1px solid #DCDFD8;padding:7px 8px 7px 0;vertical-align:top}.r{text-align:right}td b{font-weight:600}.n{font-size:13.5px;color:#6B7067;margin-top:9px;line-height:1.7}.ft{margin-top:28px;padding-top:12px;border-top:1px solid #DCDFD8;font-size:13px;color:#6B7067}
.bx{display:inline-block;width:13px;height:13px;border:1px solid #1C1F1B;margin-right:6px;vertical-align:-1px}.on{background:#1C1F1B}
.xl{width:1080px;border:1px solid #C9CDC4;overflow:hidden}.xl .nm{padding:9px 14px;font-size:14px;border-bottom:1px solid #C9CDC4}.xl table{table-layout:auto;font-size:14px}.xl th,.xl td{border:1px solid #DCDFD8;padding:6px 9px;white-space:nowrap;color:#1C1F1B}.xl th,.xl td:first-child{background:#F3F4F1;color:#6B7067;text-align:center;font-weight:400}.xl tr.h td:not(:first-child){font-weight:600}.xl .r{text-align:right}'''
page=lambda n,b:open(f'{O}/{n}.html','w',encoding='utf-8').write(f'<!DOCTYPE html><html lang="ko"><meta charset="UTF-8"><style>{CSS}</style><body><div id="x" style="display:inline-block">{b}</div></body></html>')
doc=lambda k,b,f='집지니 · 대표 박찬영 · 사업자등록번호 874-10-00088<br>인천광역시 강화군 동문로 33 · thecloudstay@gmail.com':f'<div class="doc"><div class="top"><div class="br"><i>집</i>집지니</div><div>{k}</div></div>{b}<div class="ft">{f}</div></div>'
tb=lambda h,R,r=():'<table>'+('<tr>'+''.join(f'<th{" class=r" if i in r else ""}>{x}</th>' for i,x in enumerate(h))+'</tr>' if h else '')+''.join('<tr>'+''.join(f'<td{" class=r" if i in r else ""}>{x}</td>' for i,x in enumerate(q))+'</tr>' for q in R)+'</table>'
def sheet(name,R,w=1080):
    n=max(map(len,R)); num=lambda v:bool(re.fullmatch(r'[\d,.]+',v))
    return f'<div class="xl" style="width:{w}px"><div class="nm">{e(name)}</div><table><tr><th></th>'+''.join(f'<th>{chr(65+i)}</th>' for i in range(n))+'</tr>'+''.join(f'<tr{" class=h" if i==0 else ""}><td>{i+1}</td>'+''.join(f'<td{" class=r" if i and num(v) else ""}>{e(v)}</td>' for v in q)+'</tr>' for i,q in enumerate(R))+'</table></div>'
# 1 방별 면적표를 연 모습(벽 칸 앞에서 화면이 끝남)
R=rd(V); H=R[0]; ix=[H.index(k) for k in ('단지 번호','단지 이름','주택형 이름','전용면적(㎡)','등급','공간 번호','공간 이름','공간 종류','넓이(㎡)','둘레(m)')]
page('rooms',sheet('01_방별_면적표_견본.csv',[[q[i] for i in ix] for q in R[:14]]))
# 2 단지 대장 열 줄
R=rd(S+'files/data-samples/03-complex-base-sample.csv'); H=R[0]; ix=[H.index(k) for k in ('단지 번호','단지','시·군·구','세대수','동수','사용승인일','난방 방식','승강기 대수','주차 대수','감시 카메라 대수','관리 업체')]
page('base',sheet('단지 대장_견본.csv',[[q[i] for i in ix] for q in R[:11]],1180))
# 3 외벽 물량표 동별을 연 모습(이름 가림)
D=[q for q in csv.reader(open(F+'물량표_동별.csv',encoding='utf-8-sig'))]; H=[re.sub(r'\(.*','',h) for h in D[0]]; two=lambda s:s.replace(' ','')[:2]+'■■■'
rows=[q for q in D[1:] if q[0]==CA]; rows.sort(key=lambda q:q[5]); 
page('dong',sheet('물량표_동별.csv',[H[1:12]]+[['■■■',q[2],'■■구',GC.era(q[4])]+q[5:12] for q in rows],1180))
# 4 건물 외곽
B=json.load(open(S+f'data/acb/d3/{CA}.json')); pts=[p for b in B for p in b['p']]; x0,x1=min(p[0] for p in pts),max(p[0] for p in pts); y0,y1=min(p[1] for p in pts),max(p[1] for p in pts); k=900/(x1-x0); wh=(900+80,(y1-y0)*k+110); X=lambda x:40+(x-x0)*k; Y=lambda y:30+(y1-y)*k
M={q[5]:q for q in rows}; s=''
for b in B:
    q=M.get(b['n']) or M.get(b['n'].rstrip('동')); a=b['n'].rstrip('동')+'동' if re.match(r'\d',b['n']) else '부대동'; main=bool(q) and q[6]=='주거동' and a!='부대동'
    n=len(b['p'])-1; ar=sum(b['p'][i][0]*b['p'][i+1][1]-b['p'][i+1][0]*b['p'][i][1] for i in range(n))/2 or 1; cx=sum((b['p'][i][0]+b['p'][i+1][0])*(b['p'][i][0]*b['p'][i+1][1]-b['p'][i+1][0]*b['p'][i][1]) for i in range(n))/(6*ar); cy=sum((b['p'][i][1]+b['p'][i+1][1])*(b['p'][i][0]*b['p'][i+1][1]-b['p'][i+1][0]*b['p'][i][1]) for i in range(n))/(6*ar)
    s+=f'<polygon points="{" ".join(f"{X(p[0]):.1f},{Y(p[1]):.1f}" for p in b["p"])}" fill="{"#E4EADF" if main else "#F0F1EE"}" stroke="{"#1F5E2E" if main else "#8E9489"}" stroke-width="2"/>'+(f'<text x="{X(cx):.0f}" y="{Y(cy)-3:.0f}" text-anchor="middle" font-size="19" font-weight="600" stroke="#E4EADF" stroke-width="6" paint-order="stroke">{a}</text><text x="{X(cx):.0f}" y="{Y(cy)+18:.0f}" text-anchor="middle" font-size="16" fill="#4c514a" stroke="#E4EADF" stroke-width="6" paint-order="stroke">{int(float(q[10])):,}㎡</text>' if main else f'<text x="{X(cx):.0f}" y="{Y(cy)+6:.0f}" text-anchor="middle" font-size="15" fill="#6B7067">{a}</text>')
yb=wh[1]-34; s+=f'<path d="M40 {yb}h{50*k:.0f}M40 {yb-7}v14M{40+50*k:.0f} {yb-7}v14" stroke="#1C1F1B" stroke-width="2" fill="none"/><text x="{52+50*k:.0f}" y="{yb+6}" font-size="17">50m</text>'
page('site',f'<svg width="{wh[0]:.0f}" height="{wh[1]:.0f}" font-family="IBM Plex Sans KR" fill="#1C1F1B" style="display:block">{s}</svg>')
# 5 우리 단지 공사비 미리 계산 첫 장
T=open(TA,encoding='utf-8-sig').read(); a=G['견본단지'][0]; c=lambda v:f'{v:,}'
hide=lambda m:(lambda v:v[0]+re.sub(r'\d','■',v[1:])+'원')(m)
past=[(d,hide(v),re.search(r'범위: (.*)',t)[1]) for d,v,t in re.findall(r'(\d{4}-\d\d-\d\d)\s+([\d,]+)원(.*?)(?=\n   \d{4}-|\n\n\n)',T,re.S)]; assert len(past)==3
page('est',doc('우리 단지 공사비 미리 계산',f'<h1>외벽·옥상 요약</h1><p class="g">{a["시도"]}의 한 단지 · {a["준공"]} 준공 · {a["세대"]}</p><h2>1. 동별 물량</h2>'+tb(['동','층수','높이 m','둘레 m','외벽 겉넓이 ㎡','옥상 자리 ㎡'],[(d[0],d[1],d[2],d[3],c(d[4]),c(d[5])) for d in a['동']]+[('<b>합계</b>','','','',f'<b>{c(a["겉넓이"])}</b>',f'<b>{c(a["옥상"])}</b>')],(1,2,3,4,5))+'<p class="n">'+W.FACADE[0]+'</p><h2>2. 이 단지 지난 낙찰</h2>'+tb(['공고한 달','범위','낙찰 금액'],[(d[:7],z.replace('제목에 다른 공종 안 보임','단독'),v) for d,v,z in past],(2,))+'<h2>3. 비슷한 단지의 외벽 재도장 낙찰 참고값</h2>'+tb(['37건. 서울, 준공 앞뒤 7년, 세대수 0.5~2배','가운데','가운데 절반'],[('겉넓이 1㎡당','■,■■■원','■,■■■~■,■■■원'),('1세대당','■■■,■■■원','■■■,■■■~■■■,■■■원')],(1,2))+f'<p class="n">{W.EST}</p>'))
# 6 주문서
A=P.AREA_GOODS; bx='<span class="bx"></span>'; won=P.won
page('order',doc('주문서','<h1>자료 주문서</h1><p class="g">값의 단위는 만 원이며 부가세는 별도입니다.</p><h2>1. 주문하시는 분</h2>'+tb(None,[('회사·기관','','담당자',''),('사업자등록번호','','전자우편','')])+'<h2>2. 상품과 범위</h2>'+tb(['범위로 고르는 자료',*P.REG],[(f'{A[k][0]} <span class="g">{A[k][2]}</span>',*(bx+str(v) for v in P.line(A[k][1]))) for k in A],(1,2,3,4))+'<p class="n">쓰는 방식 (연 자료만): &nbsp;'+bx+'연 이용 &emsp;'+bx+f'구입형, 연 값의 {P.BUY}배를 한 번 &emsp;'+bx+f'혼합형, 구입형에 2년째부터 연 값의 {P.KEEP*100:.0f}%</p>'+tb(['묶음 <span class="g">연</span>',*P.REG],[(n,*(bx+str(v) for v in P.pack(ks))) for n,ks,_ in P.PACKS]+[('자재 유통·인테리어용','','','',bx+str(P.STUFF[1]))],(1,2,3,4))+tb(['그 밖의 자료','값'],[(bx+'공용부 입찰 대장',f'월 {P.w1(P.MONTH["입찰"])}, 연간 선결제 {won(P.year(P.MONTH["입찰"]))}'),(bx+'공정별 공사비 기준표',f'월 {P.w1(P.MONTH["공사비"])}, 연간 선결제 {won(P.year(P.MONTH["공사비"]))}'),(bx+'시방 규칙 묶음',f'월 {P.w1(P.MONTH["시방"])}, 연간 선결제 {won(P.year(P.MONTH["시방"]))}'),(bx+'우리 단지 공사비 미리 계산',f'1곳 {won(P.EST_ONE/1e4)}'),(bx+'입주자대표회의 보고서',f'1곳 {won(P.MTG_ONE/1e4)}'),(bx+'캐드 도면 <span class="g">주택형과 개수: &emsp;&emsp;&emsp;&emsp;&emsp;</span>',f'1개 {won(P.CAD_ONE/1e4)}')],(1,))+tb(None,[(bx+f'한 달 시범 <span class="g">외벽 도장, 승강기 교체, 묶음만. 시·군·구 한 곳분. 연 값의 {P.TRY*100:.0f}%, 최소 {won(P.TRY_MIN)}. 구독이 아닌 한 달 한정 이용입니다</span>',)])+'<h2>3. 결제</h2>'+tb(None,[('공급가액','원','부가세 10%','원','합계','원')])+f'<p class="n">입금을 확인한 뒤 가격표에 적힌 날수 안에 파일과 설명서를 드립니다. 공사비 기준표와 시방 규칙 묶음의 최소 이용 기간은 {P.MONTH_MIN}개월입니다. 공용부 공사와 관리비·운영 자료는 {W.PUB}</p><h2>4. 확인</h2>'+tb(None,[('주문일','년&emsp;월&emsp;일','주문하시는 분 서명','')])))
# 7 설명서 첫 장
X7=open(F+'설명.txt',encoding='utf-8-sig').read(); f1=re.findall(r'^   (\S+\.csv|견본_\S+)\s{2,}(.+)$',X7.split('2. 계산식')[0],re.M); f1=[q for q in f1 if '옥상' not in q[0]]; f2=[l.strip().split(' = ',1) for l in X7.split('2. 계산식')[1].split('3. 외벽')[0].splitlines() if ' = ' in l]
page('guide',doc('설명서','<h1>단지별 외벽·옥상 물량표와 외벽 재도장 낙찰 참고값</h1><p class="g">만든 날 2026-12-27</p><h2>1. 파일</h2>'+tb(['파일','내용'],[(e(p),e(q)) for p,q in f1])+'<h2>2. 계산식</h2>'+tb(['값','셈'],[(e(p),e(q)) for p,q in f2])+'<h2>3. 한계</h2>'+tb(None,[(str(i+1),x) for i,x in enumerate(W.FACADE[0:2])])))
# 8 입주자대표회의 보고서 첫 장: 관리비 견본 단지의 실제 자료
import glob,gzip
s=G['관리비']['견본']
code=CF; bids=[]
for y in (2024,2025,2026):
    L=json.load(gzip.open(S+f'data/acb/bid/all_{y}.json.gz')); bids+=[b for b in L if b['aptCode']==code and str(b['bidState'])=='5' and str(b.get('amount') or '').isdigit() and int(b['amount'])>0]; del L
import goods_count as GC
kd=lambda t:next((k for k,rx in GC.KIND if re.search(rx,t,re.I)),'그 밖'); bids.sort(key=lambda b:b['bidRegdate'],reverse=True); bids=[b for b in bids if kd(b['bidTitle'])!='그 밖'][:5]
U=[q for q in csv.DictReader(open(F+'물량표_단지별.csv',encoding='utf-8-sig')) if q['단지부호']==code]; assert len(bids)>=3 and U
mx=max(v for _,v in s['지수']); bar=lambda v:f'<i style="display:block;height:9px;margin-top:8px;width:{v/mx*100:.0f}%;background:{"#1F5E2E" if v>100 else "#B4BAAF"}"></i>'
body=f'<h1>입주자대표회의 보고서</h1><p class="g">서울의 한 단지 · {s["준공"]} 준공 · {s["세대"]}</p><h2>1. 관리비 비교</h2><p class="n" style="margin:0 0 4px">비슷한 단지 10곳의 값을 100으로 놓았습니다. 2026년 1~9월분입니다.</p>'+tb(['항목','','지수'],[({'수선유지':'수선유지비','장충금':'장기수선충당금'}.get(k,k),bar(v),v) for k,v in s['지수']],(2,)).replace('<td>'+'<i','<td style="width:62%"><i')+'<h2>2. 공용부 공사와 용역 이력</h2>'+tb(['공고한 달','종류','낙찰 금액'],[(b['bidRegdate'][:7],kd(b['bidTitle']),GC.hide(b['amount'])) for b in bids],(2,))
if U: u=U[0]; g=lambda k:next(v for q,v in u.items() if q.startswith(k)); body+='<h2>3. 외벽과 옥상 물량</h2>'+tb(None,[('외벽 겉넓이',f'약 {float(g("주거동외벽"))/1e4:.1f}만㎡','옥상 자리',f'약 {round(float(g("주거동옥상")),-3):,.0f}㎡')])
page('mtg',doc('입주자대표회의 보고서',body+f'<p class="n">{W.MTG}</p>'))
