#!/usr/bin/env python3
"""90년대 TV 만화풍 효과음 합성 (파이썬만, 외부 소리 재료 없음).
규칙: 음향규칙90.md 「다」 15종 + 1화 각본의 추가 효과음. 음높이 소리는 바장조(F) 음에 맞춤.
낮은 음역·높은 삑 금지 -> 마무리 저역통과 4kHz(규칙 9kHz보다 엄격), 주음은 대부분 1.1kHz 아래.
사용: python3 tools/art/효과음만들기.py <출력폴더>  (같은 숫자 씨앗이라 매번 같은 소리)"""
import sys, os, json
import numpy as np
from scipy.signal import butter, sosfilt, fftconvolve
from scipy.io import wavfile
SR = 44100
rng = np.random.default_rng(1990)
OUT = sys.argv[1] if len(sys.argv) > 1 else '효과음90'
os.makedirs(OUT, exist_ok=True)
# 바장조 음 (Hz)
F3,A3,C4,F4,G4,A4,Bb4,C5,D5,F5,A5 = 174.6,220.0,261.6,349.2,392.0,440.0,466.2,523.3,587.3,698.5,880.0
T = lambda d: np.arange(int(SR*d))/SR
def lp(x, f, o=4): return sosfilt(butter(o, f, 'low', fs=SR, output='sos'), x)
def hp(x, f, o=2): return sosfilt(butter(o, f, 'high', fs=SR, output='sos'), x)
def bp(x, f0, f1): return sosfilt(butter(2, [max(20,f0), min(f1,SR/2-100)], 'band', fs=SR, output='sos'), x)
def noise(d): return rng.standard_normal(int(SR*d))
def ed(n, a=0.003, tau=0.1):  # 빠른 어택 + 지수 감쇠
    t = np.arange(n)/SR; return np.minimum(1, t/max(a,1e-4)) * np.exp(-t/tau)
def sweep(f0, f1, d, shape='sine', expo=True):
    t = T(d); f = f0*(f1/f0)**(t/d) if expo else f0+(f1-f0)*t/d
    ph = 2*np.pi*np.cumsum(f)/SR
    if shape=='sine': return np.sin(ph)
    if shape=='sq': return np.sign(np.sin(ph))
    if shape=='saw': return 2*((ph/(2*np.pi))%1)-1
    if shape=='tri': return 2*np.abs(2*((ph/(2*np.pi))%1)-1)-1
def tone(f, d, shape='sine'):
    return sweep(f, f, d, shape)
def at(base, snd, t0):
    i = int(t0*SR); n = max(len(base), i+len(snd))
    o = np.zeros(n); o[:len(base)] += base; o[i:i+len(snd)] += snd; return o
def pad(x, d):
    n = int(d*SR); return np.pad(x, (0, max(0, n-len(x))))[:n]
def reverb(x, tail, wet=0.25):
    n = int(tail*SR); ir = noise(tail)*np.exp(-np.arange(n)/SR*6.9/tail)  # 60dB 감쇠
    ir = lp(ir, 3500); ir[0]=0
    ir /= np.sqrt(np.sum(ir**2))
    y = fftconvolve(x, ir)[:len(x)+n]
    x = np.pad(x, (0, len(y)-len(x)))
    return x*(1-wet*0.5) + y*wet*1.4
def finish(x, rev=0.5, wet=0.2, peak=0.7, cut=4000, sat=1.3):
    x = hp(x, 40, 1); x = lp(x, cut)
    x = np.tanh(x/ (np.max(np.abs(x))+1e-9) * sat)  # 약한 포화
    if rev: x = reverb(x, rev, wet)
    # 끝 잡음 잘라냄
    env = np.abs(x); idx = np.where(env > env.max()*0.003)[0]; x = x[:idx[-1]+1]
    n = int(0.004*SR); x[:n] *= np.linspace(0,1,n); m = int(0.02*SR); x[-m:] *= np.linspace(1,0,m)
    return x/np.max(np.abs(x))*peak
S = {}  # 이름 -> (소리, 쓰임, 구분)
def add(name, x, use, kind): S[name] = (x, use, kind)

# ---------- 규칙 15종 ----------
# 1 삐질: 하행 + 끝 떨림 (주음 F5 -> 낮춤: 1050->520 근처 C5->F4)
t = T(0.3); f = np.concatenate([C5*(F4/C5)**(np.arange(int(.18*SR))/(.18*SR)), np.full(len(t)-int(.18*SR), F4)])
f = f*(1+0.02*np.sin(2*np.pi*6*t)*(t>0.18))
x = np.sin(2*np.pi*np.cumsum(f)/SR)*ed(len(t),0.004,0.15)
add('삐질', finish(x, 0.5, 0.2), '식은땀', 'r15')
# 2 가-앙: 낮은 타격 + 종 배음 (55Hz는 너무 낮음 -> 바음 F2 87+F3 174 위주) 
t = T(1.8); b = (tone(87.3,1.8,'tri')+0.7*tone(174.6,1.8,'tri'))*ed(len(t),0.002,0.5)
bell = sum(a*np.sin(2*np.pi*F4*r*t)*np.exp(-t/tau) for r,a,tau in [(1,1,0.9),(2.76,.6,.6),(5.4,.35,.4),(8.9,.2,.25)])
x = b*1.0 + bell*0.8 + noise(1.8)*np.exp(-t/0.01)*0.5
add('가-앙', finish(x, 0.8, 0.25, 0.9), '충격·절망', 'r15')
# 3 뿅: 상행
x = sweep(C4,F5*1.0,0.1)*ed(int(.22*SR),0.002,0.07)[:int(.1*SR)].mean()  # placeholder shape
y = sweep(F3*1.5,F5*1.0,0.12); y = np.pad(y,(0,int(.1*SR)))*ed(int(.22*SR),0.002,0.09)
add('뿅', finish(y, 0.3, 0.15), '등장·튀어나옴', 'r15')
# 4 핑: 맑은 타격음 (F5 + 옥타브, 높은 2.6k 대신 낮춤)
t = T(0.7); x = (np.sin(2*np.pi*F5*t)+0.4*np.sin(2*np.pi*F5*2*t)+0.15*np.sin(2*np.pi*F5*3.01*t))*ed(len(t),0.002,0.18)
add('핑', finish(x, 0.8, 0.25, cut=3600), '깨달음·반짝', 'r15')
# 5 다다다: 저역 잡음 타격, 12~14회/초, 두 단 음높이, 점점 크게
def step(f, d=0.04): return lp(noise(d), f)*ed(int(d*SR),0.001,0.012) + sweep(f/3,f/4,d)*ed(int(d*SR),0.001,0.015)*0.8
x = np.zeros(int(1.2*SR)); n=16
for i in range(n):
    x = at(x, step(900 if i%2==0 else 600)*(0.35+0.65*i/(n-1)), i/13.0)
add('다다다', finish(x, 0.3, 0.12, cut=2500), '달려가는 발 구르기', 'r15')
# 6 휘익: 2옥타브 상행(F3->F5), 약한 떨림
t = T(0.5); f = F3*4**(t/0.5); f = f*(1+0.01*np.sin(2*np.pi*7*t))
x = np.sin(2*np.pi*np.cumsum(f)/SR)*np.sin(np.pi*t/0.5)**0.6
add('휘익', finish(x, 0.35, 0.15), '날아감·미끄러짐(추락은 휘익_하행)', 'r15')
add('휘익_하행', finish(x[::-1].copy(), 0.35, 0.15), '추락·하강', 'r15')
# 7 슉
d=0.14; t=T(d); z=noise(d); out=np.zeros_like(z); seg=14
for i in range(seg):
    a,b_=int(i*len(z)/seg),int((i+1)*len(z)/seg); c=800*(6000/800)**(i/(seg-1))
    out[a:b_] = bp(z,c*0.7,c*1.4)[a:b_]
add('슉', finish(out*np.sin(np.pi*t/d)**0.7, 0.2, 0.1, cut=4500), '빠른 이동·컷', 'r15')
# 8 쿵: 120->45 하강 사인 + 잡음 타격 + 0.25초 뒤 작은 반동 (45Hz는 소형 스피커에서 안 들려 배음 보강)
def thump(g=1.0):
    t=T(0.35); k=sweep(130,52,0.35)*ed(len(t),0.002,0.09); k+=0.4*sweep(260,104,0.35)*ed(len(t),0.002,0.05)
    return (k+lp(noise(0.35),700)*ed(len(t),0.001,0.015)*0.8)*g
x = at(thump(1.0), thump(0.35), 0.25)
add('쿵', finish(x, 0.4, 0.15, cut=1800), '쓰러짐·무거운 쾅', 'r15')
# 9 번쩍: 앞에 역방향 리버브 + 잡음 타격 + 상승음
cr = noise(0.01)*ed(int(.01*SR),0.0005,0.003); sn = sweep(A4,A5*1.0,0.05)*ed(int(.15*SR),0.001,0.04)[:int(.05*SR)]
core = at(np.zeros(int(.3*SR)), cr*1.0, 0); core = at(core, sn*0.6, 0)
rv = reverb(np.pad(core, (0,int(.3*SR))), 0.3, 1.0)[:int(.35*SR)]
rev_front = rv[::-1]*np.linspace(0.2,1,len(rv))**1.5
x = np.concatenate([rev_front*0.5, core[:int(.12*SR)]*1.2])
add('번쩍', finish(x, 0.3, 0.12, cut=4200), '번개·아이디어', 'r15')
# 10 빠직: 사각파 180Hz를 30Hz 사각파로 진폭 변조 + 딱
t=T(0.3); x = tone(180,0.3,'sq')*(0.5+0.5*tone(30,0.3,'sq'))*ed(len(t),0.002,0.12)
x = x*0.7 + noise(0.3)*ed(len(t),0.0005,0.008)*0.9
add('빠직', finish(lp(x,3000), 0.25, 0.1, cut=3000), '화남 표시', 'r15')
# 11 깜빡: 우드블록풍 두 번 (F5 근처로 낮춤)
w = lambda: (np.sin(2*np.pi*G4*2*np.arange(int(.03*SR))/SR))*ed(int(.03*SR),0.0008,0.008)
x = at(w(), w()*0.85, 0.12)
add('깜빡', finish(x, 0.25, 0.1, cut=3000), '눈 깜빡', 'r15')
# 12 띠용: 톱니파 220 떨림 점점 줄며 0.6초
t=T(0.6); dep=0.06*np.exp(-t/0.2); f=A3*(1+0.15*t/0.6)*(1+dep*np.sin(2*np.pi*7*t)*8)
x = lp(2*((np.cumsum(f)/SR)%1)-1, 1800)*ed(len(t),0.005,0.5)
add('띠용', finish(x, 0.4, 0.15, cut=2600), '어이없음·튕김', 'r15')
# 13 뚜뚜뚜: 무작위 계단 음높이 사각파 16분음표(템포 120 -> 0.125초), 바장조 음에서 고름
scale=[F3*2,G4*0.5*2,A3*2,Bb4*0.5*2,C4*2,D5*0.5*2,F4]  # F G A Bb C D F 계열
x=np.zeros(int(1.0*SR))
for i in range(8):
    fr=float(rng.choice([F4,G4,A4,C5,D5,Bb4])); n=int(.1*SR)
    x=at(x, tone(fr,0.1,'sq')*ed(n,0.002,0.12)*0.6, i*0.125)
add('뚜뚜뚜', finish(lp(x,2600), 0.3, 0.1, cut=2600), '계산·머리 굴림', 'r15')
# 14 짜잔: 상행 아르페지오 4음 + 심벌 (사운드폰트 대신 가산합성: 금관 비슷한 톱니+글로켄)
def brass(f,d): 
    t=T(d); v=sum(np.sin(2*np.pi*f*k*t)/k**0.9 for k in range(1,7)); return v*np.minimum(1,t/0.02)*np.exp(-t/(d*0.7))
def glock(f,d): t=T(d); return (np.sin(2*np.pi*f*t)+0.3*np.sin(2*np.pi*f*2.76*t))*ed(len(t),0.002,0.35)
x=np.zeros(int(1.6*SR))
for i,fr in enumerate([F4,A4,C5,F5]):
    x=at(x, pad(brass(fr,0.5 if i<3 else 1.0),0.9)*0.7+glock(fr*1.0,0.9)*0.35, i*0.11)
x=at(x, hp(noise(1.0),3000)*ed(int(SR),0.002,0.25)*0.35, 0.33)
add('짜잔', finish(x, 0.7, 0.2), '공개·완성', 'r15')
# 15 푸슈: 분홍잡음 0.8초 저역통과 6000->400 + 사인 하행
d=0.8; z=noise(d); z=lp(z,1500,1)  # 근사 분홍
out=np.zeros_like(z); seg=24
for i in range(seg):
    a,b_=int(i*len(z)/seg),int((i+1)*len(z)/seg); c=4000*(400/4000)**(i/(seg-1)); out[a:b_]=lp(z,c,2)[a:b_]
t=T(d); x=out*np.exp(-t/0.35)*np.minimum(1,t/0.02)+0.3*sweep(C5,A3,d)*np.exp(-t/0.25)
add('푸슈', finish(x, 0.4, 0.15, cut=3500), '김 빠짐·허탈', 'r15')

# ---------- 1화 각본에서 추가 ----------
# 삑 정지음 (통장 비명 끝, 사 - 하다 끊김): F4 사각파 0.5초, 끝 칼같이 절단
x = lp(tone(F4,0.5,'sq'),2200)*np.minimum(1,T(0.5)/0.005)
add('삑정지', finish(x, 0, 0, 0.6, 2200), '통장 비명 뒤 삑- 정지음', 'x')
# 테이프 되감기: 하강 후 상승 흔들리는 잡음+톱니, 1.4초
t=T(1.4); f=(200+260*np.abs(np.sin(np.pi*t/1.4*3)))*(1+0.04*np.sin(2*np.pi*23*t))
x=lp(2*((np.cumsum(f)/SR)%1)-1,2200)*0.5+bp(noise(1.4),500,3200)*0.5*(1+0.5*np.sin(2*np.pi*31*t))
x*=np.minimum(1,t/0.05)*np.minimum(1,(1.4-t)/0.15)
add('테이프되감기', finish(x, 0.15, 0.08, cut=3200), '되감기 줄무늬', 'x')
# 박수·환호
def clap(): n=int(.06*SR); return bp(noise(.06),800,3500)*ed(n,0.0005,0.012)
def clapping(d, dens, seed=0):
    x=np.zeros(int(d*SR)); k=int(d*dens)
    for tt in rng.uniform(0,d-0.08,k): x=at(x, clap()*rng.uniform(.3,1), tt)[:len(x)]
    return x
x=clapping(2.4,55)*np.concatenate([np.linspace(.4,1,int(.3*SR)),np.ones(int(2.1*SR))*1.0])[:int(2.4*SR)]*np.linspace(1,0.35,int(2.4*SR))
# 「와~」 합창: 모음 형식(a) 근사 - 톱니파 3음 + 형식 필터
t=T(2.0); fr=np.array([F3,A3,C4]); v=sum(2*((np.cumsum(f_*(1+0.012*np.sin(2*np.pi*5.5*t)))/SR)%1)-1 for f_ in [np.full(len(t),q) for q in fr])
v=bp(v,650,1100)*1.0+bp(v,1100,1500)*0.5; v*=np.minimum(1,t/0.25)*np.minimum(1,(2-t)/0.5)
x=np.pad(x,(0,int(.1*SR)))[:int(2.4*SR)]; x[:len(v)]+=v*0.5*np.max(np.abs(x))/np.max(np.abs(v))
add('박수환호', finish(x, 0.6, 0.2, cut=3500), '박수·환호', 'x')
# 폴짝: 보잉 상행 후 하행 (F3~C4)
t=T(0.35); f=F3*2**(np.sin(np.pi*t/0.35)*1.3)*(1+0.03*np.sin(2*np.pi*14*t)*np.exp(-t/0.2))
x=np.sin(2*np.pi*np.cumsum(f)/SR)*ed(len(t),0.004,0.3)
add('폴짝', finish(x, 0.25, 0.1, cut=2400), '폴짝 뛰기', 'x')
# 종이 펄럭
t=T(0.7); env=np.abs(np.sin(2*np.pi*9*t))**2*np.exp(-t/0.35)*np.minimum(1,t/0.02)
x=bp(noise(0.7),1200,4000)*env + hp(noise(.7),1500)*ed(len(t),0.001,0.03)*0.4
add('종이펄럭', finish(x, 0.25, 0.1, cut=4000), '종이 펄럭', 'x')
# 로고 쾅: 쿵 + 금속 타격 + 꼬리 + 상승 슉
t=T(1.6); kick=sweep(110,42,1.6)*ed(len(t),0.002,0.25)+0.5*sweep(220,84,1.6)*ed(len(t),0.002,0.12)
met=sum(a*np.sin(2*np.pi*F3*r*t)*np.exp(-t/tau) for r,a,tau in [(1,1,.7),(2.01,.6,.5),(2.76,.4,.4),(4.1,.25,.25)])
x=kick+met*0.6+lp(noise(1.6),1500)*ed(len(t),0.001,0.04)
add('로고쾅', finish(x, 0.9, 0.25, 0.9, cut=3000), '제목 로고 쾅', 'x')
# 반짝: 바장조 펜타토닉 하강 반짝 4음 (F5 중심, 중간 음역)
x=np.zeros(int(1.2*SR))
for i,fr in enumerate([C5,A4*2*0.5*2/2*1.0, F5, A5]):  # C5, A4*... 정리: 아래서 덮어씀
    pass
x=np.zeros(int(1.2*SR))
for i,fr in enumerate([C5,F5,A5,C5*2]):
    x=at(x, glock(fr,0.6)*(0.9-0.15*i), i*0.07)
add('반짝', finish(x, 0.7, 0.25, 0.65, cut=4200), '반짝', 'x')
# 슬픈 뿌우: 낮은 금관 하행 와~ (F3 -> E3 -> 반음 아래로 처짐)
t=T(1.6); f=np.interp(t,[0,0.5,1.0,1.6],[F3*1.0,F3*1.0,F3*0.94,F3*0.8])*(1+0.01*np.sin(2*np.pi*5*t)*(t>0.5))
v=sum(np.sin(2*np.pi*np.cumsum(f)*k/SR)/k**0.8 for k in range(1,9))
x=lp(v,1100)*np.minimum(1,t/0.06)*np.minimum(1,(1.6-t)/0.3)
add('슬픈뿌우', finish(x, 0.5, 0.15, cut=1400), '슬픈 뿌우(트롬본풍)', 'x')
# 도장: 쿵 + 짧은 눌림 소리
t=T(0.3); x=sweep(150,70,0.3)*ed(len(t),0.002,0.06)+lp(noise(.3),900)*ed(len(t),0.001,0.02)*0.9
add('도장', finish(x, 0.2, 0.1, cut=1800), '도장 쾅', 'x')
# 바람: 천천히 오르내리는 대역 잡음
t=T(2.5); c=(500+350*np.sin(2*np.pi*0.5*t)); z=noise(2.5); out=np.zeros_like(z)
for i in range(0,len(z),2048):
    cc=float(c[min(i,len(c)-1)]); out[i:i+2048]=bp(z,cc*.6,cc*1.5)[i:i+2048]
x=out*(0.5+0.5*np.sin(2*np.pi*0.4*t-1))*np.minimum(1,t/0.4)*np.minimum(1,(2.5-t)/0.6)
add('바람', finish(x, 0.3, 0.1, 0.5, cut=1600), '쓸쓸한 바람', 'x')
# 문 끼익: 톱니파 느린 상하 (중음역)
t=T(1.2); f=170+90*np.sin(np.pi*t/1.2)**1.0+40*np.sin(2*np.pi*11*t); 
x=lp(2*((np.cumsum(f)/SR)%1)-1,1500)*np.minimum(1,t/0.05)*np.minimum(1,(1.2-t)/0.2)+bp(noise(1.2),400,1500)*0.15
add('문끼익', finish(x, 0.3, 0.1, 0.6, cut=1800), '문 열리는 끼익', 'x')
# 열쇠: 짤랑 2번 (금속 배음, 중음역)
def key(f): t=T(0.25); return sum(a*np.sin(2*np.pi*f*r*t)*np.exp(-t/tau) for r,a,tau in [(1,1,.08),(2.4,.6,.06),(3.9,.3,.04)])
x=at(key(A4*1.0)*0.9, key(F4*1.0)*0.7, 0.09); x=at(x, key(G4)*0.6, 0.2)
add('열쇠', finish(x, 0.3, 0.12, 0.6, cut=3500), '열쇠 짤랑', 'x')
# 띠잉: 길게 울리는 종 (F4), 해설 사이 마무리
t=T(2.0); x=sum(a*np.sin(2*np.pi*F4*r*t)*np.exp(-t/tau) for r,a,tau in [(1,1,1.0),(2.0,.4,.7),(3.0,.2,.5)])
add('띠잉', finish(x, 0.8, 0.2, 0.65, cut=3200), '빈 방 울림 띠잉', 'x')
# 훌쩍: 콧소리 훌쩍 (잡음 대역 + 짧은 하강)
t=T(0.5); x=bp(noise(.5),600,2200)*np.sin(np.pi*np.clip(t/0.25,0,1))**2*(t<0.25)+0.6*bp(noise(.5),500,1800)*(t>0.28)*np.sin(np.pi*np.clip((t-0.28)/0.2,0,1))
add('훌쩍', finish(x, 0.2, 0.08, 0.5, cut=2500), '훌쩍임', 'x')
# 띠리링: 상행 3음 (바장조 F4 A4 C5)
x=np.zeros(int(1.0*SR))
for i,fr in enumerate([F4,A4,C5]): x=at(x, glock(fr,0.5)*0.9, i*0.1)
add('띠리링', finish(x, 0.6, 0.2, 0.6, cut=3500), '화면글 전환 띠리링', 'x')
# 타닥(타자): 자판 소리 8번 불규칙
def key_t(): n=int(.04*SR); return (bp(noise(.04),500,2800)*ed(n,0.0005,0.01)+sweep(300,180,.04)*ed(n,.001,.012)*0.5)
x=np.zeros(int(1.3*SR))
for tt in np.cumsum(rng.uniform(.08,.17,8)): x=at(x, key_t()*rng.uniform(.6,1), tt-.08)[:len(x)]
add('타닥', finish(x, 0.2, 0.08, 0.55, cut=3000), '자판 타닥', 'x')
# 엔터: 조금 크고 낮은 딸각
t=T(0.15); x=sweep(240,150,.15)*ed(len(t),.001,.03)+bp(noise(.15),600,2800)*ed(len(t),.0005,.01)*1.2
add('엔터', finish(x, 0.15, 0.06, 0.6, cut=2600), '엔터 누름', 'x')
# 띠링: 짧은 알림 (G4->C5)
x=np.zeros(int(.9*SR)); x=at(x, glock(G4,0.5), 0); x=at(x, glock(C5,0.6), 0.12)
add('띠링', finish(x, 0.5, 0.18, 0.6, cut=3500), '알림 띠링', 'x')
# 침 삼킴: 꿀꺽 (대역 잡음 + 낮은 하강 톤)
t=T(0.35); x=sweep(260,110,.35)*np.sin(np.pi*np.clip(t/.3,0,1))**2*0.7+bp(noise(.35),300,1200)*np.sin(np.pi*np.clip(t/.3,0,1))**2*0.5
add('침삼킴', finish(x, 0.15, 0.06, 0.55, cut=1800), '꿀꺽 침 삼킴', 'x')
# 귀뚜라미: 중음역 짧은 삐삐삐 (A4*? 대신 낮은 약 1.2kHz 사인 펄스) 
x=np.zeros(int(2.4*SR))
for g in range(3):
    for k in range(3):
        n=int(.05*SR); tt=T(.05); x=at(x, np.sin(2*np.pi*1150*tt)*(1+0.3*np.sin(2*np.pi*80*tt))*np.sin(np.pi*tt/.05)*0.7, g*0.8+k*0.07)[:len(x)]
add('귀뚜라미', finish(x, 0.5, 0.2, 0.4, cut=2200), '귀뚜라미 (정적 장면)', 'x')
# 띵: 짧은 종 (F5 낮춤: C5)
t=T(1.2); x=(np.sin(2*np.pi*C5*t)+0.35*np.sin(2*np.pi*C5*2.4*t))*ed(len(t),0.002,0.35)
add('띵', finish(x, 0.6, 0.2, 0.6, cut=3400), '짧은 종 띵', 'x')
# 현관 벨: 딩-동 (A4 -> F4)
x=np.zeros(int(1.8*SR)); x=at(x, glock(A4,1.0)*0.9, 0); x=at(x, glock(F4,1.4), 0.5)
add('현관벨', finish(x, 0.5, 0.15, 0.65, cut=3200), '현관 벨 딩동', 'x')
# 시계 초침: 똑 소리 3번 (1초 간격)
def tick(): n=int(.05*SR); return (np.sin(2*np.pi*620*T(.05))*ed(n,.0006,.012)+bp(noise(.05),600,2500)*ed(n,.0003,.006)*.8)
x=np.zeros(int(3.0*SR)); 
for i in range(3): x=at(x, tick()*(1.0 if i%2==0 else 0.8), i*1.0)[:len(x)]
add('시계초침', finish(x, 0.3, 0.1, 0.5, cut=2500), '시계 초침 3번', 'x')
# 문 벌컥: 쿵 + 나무 소리
t=T(0.4); x=sweep(200,90,.4)*ed(len(t),.001,.07)+bp(noise(.4),300,1800)*ed(len(t),.001,.03)*1.1
x=at(x, (sweep(240,150,.2)*ed(int(.2*SR),.001,.05))*0.5, 0.17)
add('문벌컥', finish(x, 0.3, 0.12, 0.7, cut=2000), '문 벌컥 열림', 'x')
# 발소리: 쿵쿵 4번 (낮은 타격 + 뒤꿈치)
def step2(g): n=int(.12*SR); return (sweep(150,70,.12)*ed(n,.001,.03)+bp(noise(.12),300,1500)*ed(n,.001,.012)*.8)*g
x=np.zeros(int(1.6*SR))
for i,tt in enumerate([0,.3,.58,.84,1.08]): x=at(x, step2(0.7+0.06*i), tt)[:len(x)]
add('발소리', finish(x, 0.25, 0.1, 0.6, cut=1800), '발소리(바닥)', 'x')
# 새소리: 짹짹 (1.1~1.8kHz 상행 짧은 휘파람 3~4번, 높은 소리 피함)
x=np.zeros(int(1.6*SR))
for i,(t0,f0,f1) in enumerate([(0,1000,1500),(.18,1100,1600),(.5,1000,1400),(.7,1150,1700),(.9,950,1500)]):
    n=int(.1*SR); s=sweep(f0,f1,.1)*np.sin(np.pi*T(.1)/.1)**0.8*(1+0.2*np.sin(2*np.pi*40*T(.1))); x=at(x,s,t0)[:len(x)]
add('새소리', finish(x, 0.5, 0.2, 0.4, cut=2800), '새소리 짹짹(아침)', 'x')

# ---------- 저장 + 목록 + 검사 ----------
lst = []
for name,(x,use,kind) in S.items():
    x = x.astype(np.float32)
    wavfile.write(os.path.join(OUT, name+'.wav'), SR, (np.clip(x,-1,1)*32767).astype(np.int16))
    pk = float(np.max(np.abs(x))); lst.append({'이름':name,'길이초':round(len(x)/SR,3),'쓰임':use,'최대피크':round(pk,3),'최대피크_dB':round(20*np.log10(pk),2),'구분':'규칙15종' if kind=='r15' else '각본추가'})
json.dump(lst, open(os.path.join(OUT,'목록.json'),'w'), ensure_ascii=False, indent=1)
bad = [l['이름'] for l in lst if l['최대피크']<0.05 or l['최대피크']>0.95 or l['길이초']<0.1 or l['길이초']>4.5]
print(len(lst),'개 완료', '이상:', bad or '없음')
