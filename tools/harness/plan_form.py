# -*- coding: utf-8 -*-
r"""도면이 기본형으로 그려졌는지 확장형으로 그려졌는지 추정하고, 전용면적 방식 확장형의 축척 보정 배수를 정한다.
   까닭: 전용면적 방식은 (방 넓이 + 두꺼운 벽 화소의 40%)를 전용면적에 맞춘다. 확장형 도면은 발코니였던 자리까지 방으로 그려져 있어
   방 넓이 합이 전용면적보다 크고, 그대로 맞추면 도면이 작게 나온다.
   배수는 치수선이 있는 공개 주택형에서 잰 가운뎃값이다(만든 자료와 시험 자료를 단지로 나눔).
   form(…) -> (꼴, 근거) · multiplier(…) -> (배수, 보류 까닭 또는 믿음)   새 축척 = 옛 축척 x 배수의 제곱근
   실제로 축척을 바꾸는 일은 scale_ledger.py 한 곳에서만 한다
   치수선 방식과 기본형은 고치지 않는다."""
import re
import numpy as np, cv2
OUT = ('발코니', '실외기실', '피트', '공용')
FORM = {'기본형': '기본형으로 그려짐', '확장형': '확장형으로 그려짐', '판단 어려움': '알 수 없음'}
# 확장형 축척 보정 배수(넓이) = 목표 비율 ÷ 전용면적 방식 확장형의 지금 비율. 독립 감사에서 정한 값(만든 절반 1.264, 검증 절반 1.274)
WIDE = ((90, 1.27, '보통'), (9999, 1.17, '낮음'))     # (전용이 이보다 작으면, 배수, 믿음). 90㎡ 이상은 견줄 치수선 주택형이 적어 믿음이 낮다
SKIP = {'A10027817_84A-1': '같은 단지 다른 주택형과 비율이 어긋남(감사 지적)', 'A10027817_83A-2': '같은 단지 다른 주택형과 비율이 어긋남(감사 지적)',
        'A10025130_112B': '지금 비율이 이미 큼(감사 지적)', 'A10023897_143D': '지금 비율이 이미 큼(감사 지적)'}


def run(im,R,wins,W,H):
    if im.shape[1]!=W or im.shape[0]!=H: im=cv2.resize(im,(W,H),interpolation=cv2.INTER_AREA)
    a=im.astype(np.int16); r=a[:,:,2];g=a[:,:,1];b=a[:,:,0]; d=r-b; mx=a.max(2);mn=a.min(2)
    c=np.zeros((H,W),np.uint8)
    c[(d>33)&(d<=80)&(r>150)]=1   # 침실
    c[(d>80)]=2                    # 거실·주방 마루
    c[(d>=13)&(d<=31)&(r>222)]=3   # 발코니 타일
    c[(d<=-8)&(r>190)]=4           # 욕실
    c[(mx-mn<8)&(r>=200)&(r<=236)]=5 # 회색 바닥
    c[(mx<90)]=6                   # 벽
    K3=np.ones((3,3),np.uint8)
    k5=np.ones((5,5),np.uint8); cl={}
    for i in(1,2,3,4,5):
        m=(c==i).astype(np.uint8); m=cv2.morphologyEx(m,cv2.MORPH_OPEN,K3) if i!=3 else m
        cl[i]=cv2.morphologyEx(m,cv2.MORPH_CLOSE,np.ones((9,9),np.uint8))
    # 타일은 줄눈·글자 때문에 닫은 뒤 큰 덩어리만
    t=cl[3]; n,l,s,_=cv2.connectedComponentsWithStats(t,connectivity=4); bal=np.zeros((H,W),np.uint8); comps=[]
    for i in range(1,n):
        if s[i,4]<350: continue
        m=(l==i).astype(np.uint8); ct,_=cv2.findContours(m,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE); cv2.drawContours(bal,ct,-1,1,-1); comps.append([int(v) for v in s[i]])
    bal[(cl[1]>0)|(cl[2]>0)]=0
    # 바깥: 가장자리에서 이어진 흰 곳
    body=((c>0)&(c!=5)).astype(np.uint8); body[bal>0]=1; body=cv2.morphologyEx(body,cv2.MORPH_CLOSE,np.ones((9,9),np.uint8))
    ff=(1-body).astype(np.uint8); ff=cv2.copyMakeBorder(ff,1,1,1,1,cv2.BORDER_CONSTANT,value=1); mask=np.zeros((H+4,W+4),np.uint8); cv2.floodFill(ff,mask,(0,0),2); outm=ff[1:-1,1:-1]==2
    pol=np.zeros((H,W),np.uint8)
    for q in sorted(R,key=lambda q:-abs(cv2.contourArea(np.array(q[2],np.float32))) if len(q[2])>2 else 0):
        if len(q[2])>=3: cv2.fillPoly(pol,[np.array(q[2],np.int32)],2 if q[1] in OUT else 1)
    o=dict(tile=int(bal.sum()),tile_in=int(((bal>0)&(pol==1)).sum()),tile_out=int(((bal>0)&(pol==0)).sum()),bed=int(cl[1].sum()),wood=int(cl[2].sum()),bath=int(cl[4].sum()),gray=int(cl[5].sum()),bed_no=int(((cl[1]>0)&(pol!=1)).sum()),wood_no=int(((cl[2]>0)&(pol!=1)).sum()),comps=comps)
    lab=np.zeros((H,W),np.uint8); lab[outm]=9; lab[cl[5]>0]=5; lab[cl[4]>0]=4; lab[bal>0]=3; lab[cl[1]>0]=1; lab[cl[2]>0]=2
    res=[];seen=[]
    for s in sorted(wins or [],key=lambda s:-max(s[3]-s[1],s[4]-s[2])):
        h=s[0]=='h'; x1,y1,x2,y2=[int(v) for v in s[1:5]]; L=(x2-x1) if h else (y2-y1); lo,hi=(y1,y2) if h else (x1,x2); p=(lo+hi)/2; e0,e1=(x1,x2) if h else (y1,y2)
        if any(q[0]==h and abs(q[1]-p)<14 and min(q[3],e1)-max(q[2],e0)>.5*L for q in seen): continue
        seen.append((h,p,e0,e1)); side=[]
        for sg in(-1,1):
            v=[]
            for dd in range(5,15,2):
                pp=(lo-dd) if sg<0 else (hi+dd)
                if not 0<=pp<(H if h else W): v+= [9]*5; continue
                for fr in(.15,.3,.5,.7,.85):
                    ee=int(e0+(e1-e0)*fr); v.append(int(lab[pp,ee] if h else lab[ee,pp]))
            q=np.bincount(v,minlength=10); z=int(q.argmax()); 
            # 안쪽 방의 창 방향 너비
            wd=0
            if z in(1,2):
                pp=(lo-12) if sg<0 else (hi+12); m=(e0+e1)//2; line=(lab[pp,:] if h else lab[:,pp]) if 0<=pp<(H if h else W) else None
                if line is not None:
                    A=m
                    while A>0 and c[pp,A-1]!=6 if h else (A>0 and c[A-1,pp]!=6): A-=1
                    B=m;lim=(W if h else H)-1
                    while B<lim and (c[pp,B+1]!=6 if h else c[B+1,pp]!=6): B+=1
                    wd=B-A
            side.append([z,round(int(q[z])/len(v),2),wd])
        res.append(['h' if h else 'v',round(p),e0,e1,side[0],side[1]])
    o['win']=res; return o,lab


def judge(r):
    Le,Lb=r['Le']>0,r['Lb']>0; Re,Rb=len(r['Re']),len(r['Rb']); y=r['yr'] or 2010; A=r['A']; b=r['B2']/(r['I2']+.4*r['W'])
    fe=r['Le']+sum(r['Re']);fb=r['Lb']+sum(r['Rb']);s=fe/(fe+fb) if fe+fb else 0
    ne=Le+Re;nb=Lb+Rb
    if y<2003 and Le: return '판단 어려움','2003년 이전 단지인데 거실 창이 바로 바깥'
    if ne==0 and nb:
        if y>=2006 and A>=55 and b<.12: return '판단 어려움','발코니 쪽 창은 있으나 발코니가 아주 작음'
        return '기본형','원본 그림에서 읽힌 방 창 %d곳이 모두 발코니 쪽'%nb
    if ne==0 and nb==0:
        if A>=55 and y>=2006 and b<.10: return '확장형','발코니가 아주 작고 창 자리는 못 읽음'
        if b>=.17: return '기본형','발코니가 넓고 창 자리는 못 읽음'
        return '판단 어려움','창 자리를 못 읽음'
    if Le and not Lb:
        if A<40: return '판단 어려움','작은 집이라 처음부터 발코니가 없는 평면일 수 있음'
        if b<.20: return '확장형','거실 창이 바로 바깥'
        return '판단 어려움','거실 창은 바깥인데 발코니가 넓음'
    if Le and Lb:
        if b<.15 and s>=.45 and A>=40: return '확장형','거실 한쪽과 방 창이 바로 바깥'
        return '판단 어려움','거실에 바깥 창과 발코니 창이 함께 있음'
    # 거실에 바깥 창이 없는 평면
    if Lb:
        if y>=2006 and b<.15 and s>.5: return '판단 어려움','거실은 발코니, 방은 바깥'
        return '기본형','거실 창이 발코니 쪽'
    if y>=2006 and A>=55 and not Rb and b<.10: return '확장형','방 창이 바로 바깥이고 발코니가 아주 작음'
    if Rb and b>=.12: return '기본형','방 창이 발코니 쪽'
    return '판단 어려움','근거가 엇갈림'


def _uniq(L):
    o = []
    for q in sorted(L, key=lambda q: -q[1]):
        if not any(abs(q[1] - r[1]) < 4 and q[0] == r[0] for r in o): o.append(q)
    return o


def features(im, rooms, wins, wall, W, H, mm, area, year):
    R = [[q.get('name'), q['kind'], q['pts']] for q in rooms]; p = run(im, R, wins, W, H)[0]
    m = np.zeros((H, W), np.uint8); lab = np.zeros((H, W), np.uint8); px = {}
    for a, b, c, d in re.findall(r'M([\d.\-]+) ([\d.\-]+)H([\d.\-]+)V([\d.\-]+)H[\d.\-]+Z', wall or ''):
        x0, x1 = sorted((float(a), float(c))); y0, y1 = sorted((float(b), float(d))); cv2.rectangle(m, (int(round(x0)), int(round(y0))), (int(round(x1)) - 1, int(round(y1)) - 1), 1, -1)
    for _, k, P in R:
        if len(P) < 3: continue
        px[k] = px.get(k, 0) + abs(cv2.contourArea(np.array(P, np.float32))); cv2.fillPoly(lab, [np.array(P, np.int32)], 1)
    I = sum(round(v) for k, v in px.items() if k not in OUT); B = round(px.get('발코니', 0)) + round(px.get('실외기실', 0)); ew = []; bw = []
    for o, pos, a, b, s0, s1 in p['win']:
        for q, z in ((s0, s1), (s1, s0)):
            if q[0] in (1, 2) and q[1] >= .55:
                if z[0] == 9 and z[1] >= .7: ew.append([q[0], q[2], b - a])
                elif z[0] == 3: bw.append([q[0], q[2], b - a])
    ew, bw = _uniq(ew), _uniq(bw); g = lambda L, c, n: [w[1] for w in L if w[0] == c and w[2] * mm >= n]
    r = dict(A=area, yr=year or 0, I2=I - p['tile_in'], B2=B + p['tile_in'] + p['tile_out'], W=int(((m > 0) & (lab == 0)).sum()),
             Le=sum(g(ew, 2, 1500)), Lb=sum(g(bw, 2, 1300)), Re=g(ew, 1, 900), Rb=g(bw, 1, 900))
    r['y'] = (r['I2'] + .4 * r['W']) * mm * mm / 1e6 / area
    return r


def form(im, rooms, wins, wall, W, H, mm, area, year, kind):
    """(꼴, 근거). 축척은 건드리지 않는다"""
    r = features(im, rooms, wins, wall, W, H, mm, area, year); j, why = judge(r)
    if j == '판단 어려움' and kind == '치수' and area >= 40 and .85 < r['y'] < 1.5:      # 치수선이 있으면 넓이로도 검산
        b = r['B2'] / (r['I2'] + .4 * r['W'])
        if r['y'] >= 1.13 and b < .15 and not 0 < r['yr'] < 2003: j, why = '확장형', '치수로 잰 방 넓이가 전용면적의 %.2f배' % r['y']
        elif r['y'] <= 1.06 and b >= .12: j, why = '기본형', '치수로 잰 방 넓이가 전용면적과 맞음(%.2f배)' % r['y']
    if not any(q['kind'] in ('발코니', '실외기실') for q in rooms) and r['B2'] > 8000: why += ' · 우리 도면에는 발코니 칸이 빠져 있음'
    return FORM[j], why


def multiplier(key, r, j, kind):
    """장부를 만들 때만 쓴다. (배수 또는 None, 보류 까닭 또는 믿음). r = features 의 결과, j = 기본형|확장형|판단 어려움"""
    if kind != '면적' or j != '확장형': return None, ''
    b = r['B2'] / (r['I2'] + .4 * r['W']); w = []
    if key in SKIP: w.append(SKIP[key])
    if b < .02: w.append('발코니 몫 2% 미만')
    if b >= .12: w.append('발코니 몫 12% 이상')
    if r['A'] < 50: w.append('전용 50㎡ 미만')
    if not r['yr']: w.append('준공 연도 없음')
    if w: return None, ' · '.join(w)
    return next((k, c) for a, k, c in WIDE if r['A'] < a)
