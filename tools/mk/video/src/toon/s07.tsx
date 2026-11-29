// 본편 7화 「엄마가 말했다. 평당 백만 원이면 된다」
// 조사: mk/research/2026-11-28-스토리보드-짜는-법.md, mk/research/2026-11-28-효과-쓰는-법.md · 스토리보드: mk/storyboard/s07.md
// 요약: 갈고리(영상통화 가득 찬 엄마 「엄마가 뭐랬니!」) → 평당 백 되풀이(글자가 컷마다 커짐) → 새신랑 몰래 음소거 → 새댁 계산 34평×100만=3,400만 → 욕실·베란다는? 「가 봐야 알지」 → 수량 없는 숫자는 기분 → 「우리가 먼저 돌아다녀 볼게요」로 8화에 넘김.
//   밈 소리는 뭐라고(1번 끝)·에이 설마(6번 끝)·왓(8번 끝) 셋, 대사가 끝난 자리·음량 0.35. 배경음 gossip → talk(대사가 많아 빠른 금관 곡은 쓰지 않음).
// 음성 나오면 길이 교체: s07_narr.json 의 dur 는 글자 수로 잡은 추정값(4.6프레임×글자+12). mk/tts_out 소리가 나오면 s07_01.wav… 길이로 바꾼다. 밈 자리는 dur 에서 따라 계산한다.
// 틀: ../Toon.tsx (끝 화면 큰 로고·jipjini.com 포함). 규칙: .claude/skills/jj-marketing/SKILL.md, 진행: mk/분투기_진행상황.md
// 화자: 엄마(Gacrux) 1·2·4·6·8·11번, 새댁(Laomedeia) 5·9·10·12번, 새신랑(Puck) 3·7번. 6화(통장 화자)와 다르게 엄마가 이끈다.
// 숫자: 서른네 평·평당 백만 원·3,400만 원은 전부 이야기용 예시(34 × 100만 = 3,400만 줄 합과 맞음). 사이트 통계는 쓰지 않음. 「아는 집 사람」은 이름 없는 인물.
import React from 'react';
import {Ep, Stamp} from '../Toon';
import {Panel, P, Bubble, WIFE, HUS, MOM, LINE, PW} from '../ToonKit';
import narr from './s07_narr.json';

const ST = '고객 여정을 재구성한 이야기 · 숫자는 이야기용 예시';
const D = (k: number) => (narr as Record<string, {dur: number}>)[String(k)].dur;   // 밈 소리는 대사가 끝난 자리에 놓는다

// 영상통화 틀: 위에 「엄마 · 영상통화」 막대와 빨간 점
const CallBar: React.FC<{lf: number}> = ({lf}) => <div style={{position: 'absolute', left: 0, top: 0, width: PW, height: 70, background: '#2B2B33', borderBottom: `6px solid ${LINE}`, color: '#fff', fontSize: 38, fontWeight: 700, display: 'flex', alignItems: 'center', gap: 18, padding: '0 28px', boxSizing: 'border-box', zIndex: 5}}>
  <span style={{width: 24, height: 24, borderRadius: 12, background: lf % 30 < 18 ? '#FF4D4D' : '#7A2A2A'}} /><span>엄마 · 영상통화</span></div>;
// 명함(아는 집 사람). 전화번호 칸은 비어 있다
const Card: React.FC<{x: number; y: number; w?: number; rot?: number; lf: number; at?: number}> = ({x, y, w = 380, rot = 4, lf, at = 0}) => lf < at ? null :
  <div style={{position: 'absolute', left: x, top: y, width: w, boxSizing: 'border-box', transform: `rotate(${rot}deg) scale(${Math.min(1, 0.6 + (lf - at) * 0.1)})`, background: '#FBFAF6', border: `6px solid ${LINE}`, padding: '18px 24px', fontSize: 40, fontWeight: 700, color: LINE, lineHeight: 1.4, boxShadow: '10px 12px 0 rgba(0,0,0,.18)'}}>
    <div style={{fontSize: 46}}>아는 집 사람</div><div>인테리어 다 함</div><div style={{display: 'flex', gap: 12, alignItems: 'center'}}><span>전화</span><span style={{flex: 1, height: 34, background: '#FFE3E3', borderBottom: `4px dashed ${LINE}`}} /></div></div>;
// 집 칸(서른네 평 → 34칸). 줄마다 17칸
const Tiles: React.FC<{lf: number}> = ({lf}) => <div style={{position: 'absolute', left: 24, top: 36, width: 972, display: 'flex', flexWrap: 'wrap', gap: 6}}>
  {Array.from({length: 34}, (_, i) => <span key={i} style={{width: 50, height: 50, background: i < Math.floor(lf * 1.6) ? '#FFD43B' : '#fff', border: `4px solid ${LINE}`, borderRadius: 6, boxSizing: 'border-box'}} />)}</div>;

export const s07: Ep = {id: 's07', series: '신혼집 인테리어 분투기 · 제7화', tag: ST, pre: 's07_', narr, turn: 7, bgm: ['gossip', 'talk'], next: '주말 이틀, 업체 여섯 곳\n발품 선언', cuts: [
  // ① 갈고리: 엄마 얼굴이 화면 가득, 「엄마가 뭐랬니!」. 대사 끝에 「뭐라고」(음량 0.35)
  {gap: 36, sfx: [['k_mworago', D(1) + 1, 0.35]], render: (lf, f) => <Panel bg="#E5D0F2" f={f} lf={lf} fx="rays">
    <CallBar lf={lf} />
    <P who={MOM} body="FurJacket" face="Angry" x={150} y={130} w={720} bob={4} f={lf} />
    <Bubble text={'엄마가\n뭐랬니!'} x={30} y={560} f={lf} at={2} size={86} shout />
    <Stamp text="(영상통화 1분째)" x={440} y={780} lf={lf} at={26} size={50} rot={-3} color="#7048E8" /></Panel>},
  // ② 평당 백 되풀이(글자가 한 문장씩 커진다: 컷 2 가 첫 번째)
  {gap: 8, render: (lf, f) => <Panel bg="#F3E5FA" f={f} lf={lf}>
    <CallBar lf={lf} />
    <P who={MOM} body="FurJacket" face="Serious" x={-30} y={280} w={560} bob={3} f={lf} />
    <Bubble text={'평당\n백!'} x={470} y={110} f={lf} at={4} size={100} shout />
    <Stamp text="(되풀이 1회차)" x={440} y={640} lf={lf} at={30} size={54} rot={4} color="#7048E8" /></Panel>},
  // ③ 새신랑 몰래 음소거: 엄마는 입만 뻐끔, 글자는 더 커졌는데 소리는 없다
  {gap: 8, render: (lf, f) => <Panel bg="#E3F1FB" f={f} lf={lf} scene="room">
    <CallBar lf={lf} />
    <P who={MOM} body="FurJacket" face="Angry" x={600} y={310} w={400} bob={5} f={lf} />
    <Bubble text={'평당\n백!!!'} x={50} y={100} f={lf} at={2} size={118} shout />
    <svg width={160} height={160} style={{position: 'absolute', left: 400, top: 470}}><circle cx={80} cy={80} r={70} fill="#FF4D4D" stroke={LINE} strokeWidth={8} /><path d="M80 36 v52 M56 70 a24 24 0 0 0 48 0 M80 94 v22 M62 118 h36" stroke="#fff" strokeWidth={9} strokeLinecap="round" fill="none" /><path d="M30 130 L130 30" stroke={LINE} strokeWidth={12} strokeLinecap="round" /></svg>
    <P who={HUS} body="Hoodie" face="Cheeky" x={20} y={520} w={310} bob={2} f={lf} />
    <Stamp text="(음소거 중)" x={330} y={700} lf={lf} at={14} size={72} rot={-4} color="#E03131" /></Panel>},
  // ④ 아는 집 사람 소개: 명함은 있는데 전화번호가 비었다
  {gap: 8, render: (lf, f) => <Panel bg="#FFF0C2" f={f} lf={lf}>
    <CallBar lf={lf} />
    <P who={MOM} body="FurJacket" face="SmileBig" x={-30} y={300} w={560} bob={3} f={lf} />
    <Bubble text={'엄마 믿고\n맡겨!'} x={430} y={110} f={lf} at={2} size={74} shout />
    <Card x={560} y={430} lf={lf} at={14} />
    <Stamp text="(번호는 없음)" x={470} y={760} lf={lf} at={34} size={50} rot={-3} color="#E03131" /></Panel>},
  // ⑤ 새댁 계산: 서른네 평 → 34칸, 34 × 100만 = 3,400만
  {gap: 8, render: (lf, f) => <Panel bg="#DDF3E4" f={f} lf={lf}>
    <Tiles lf={lf} />
    <div style={{position: 'absolute', left: 50, top: 210, width: 920, height: 190, boxSizing: 'border-box', background: '#C9F0C9', border: `8px solid ${LINE}`, borderRadius: 18, fontSize: 70, fontWeight: 700, color: LINE, display: 'flex', alignItems: 'center', justifyContent: 'center'}}>{lf < 18 ? '34평 × 100만' : '34평 × 100만 = 3,400만'}</div>
    <P who={WIFE} body="Sweater" face="Cute" x={30} y={490} w={330} bob={3} f={lf} />
    <P who={HUS} body="Hoodie" face="Suspicious" x={700} y={500} w={290} flip bob={3} f={lf + 4} />
    <Bubble text={'삼천사백만\n원이요?'} x={380} y={500} f={lf} at={22} size={56} />
    <Stamp text="(서른네 칸 = 34평)" x={90} y={425} lf={lf} at={8} size={40} rot={0} color="#2F9E44" /></Panel>},
  // ⑥ 엄마 「간단하지?」. 대사 끝에 「에이 설마」(음량 0.35)
  {gap: 40, sfx: [['k_seolma', D(6) + 1, 0.35]], render: (lf, f) => <Panel bg="#FFE9F3" f={f} lf={lf} fx="dots">
    <CallBar lf={lf} />
    <P who={MOM} body="FurJacket" face="SmileTeeth" x={170} y={220} w={680} bob={3} f={lf} />
    <Bubble text={'간단하지?'} x={560} y={600} f={lf} at={4} size={84} shout />
    <Stamp text="(자신감 100%)" x={40} y={760} lf={lf} at={26} size={52} rot={-3} color="#C2255C" /></Panel>},
  // ⑦ 새신랑 질문: 욕실이랑 베란다는? 두 칸이 물음표
  {gap: 8, render: (lf, f) => <Panel bg="#E8E4F5" f={f} lf={lf}>
    <P who={HUS} body="Hoodie" face="Concerned" x={20} y={290} w={480} bob={3} f={lf} />
    {['욕실', '베란다'].map((t, i) => lf >= 6 + i * 10 && <div key={t} style={{position: 'absolute', left: 540, top: 90 + i * 250, width: 440, height: 200, boxSizing: 'border-box', background: '#fff', border: `7px dashed ${LINE}`, borderRadius: 20, fontSize: 70, fontWeight: 700, color: LINE, display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 22, transform: `rotate(${i ? 2 : -2}deg)`}}><span>{t}</span><span style={{color: '#E03131', fontSize: 110}}>?</span></div>)}
    <Stamp text={'(그 안에\n들어가나)'} x={540} y={620} lf={lf} at={30} size={56} rot={3} color="#7048E8" /></Panel>},
  // ⑧ 엄마 「가 봐야 알지」: 간단하다더니. 대사 끝에 「왓」(음량 0.35)
  {gap: 54, sfx: [['m_what', D(8) + 1, 0.35]], render: (lf, f) => <Panel bg="#FFF6D6" f={f} lf={lf}>
    <CallBar lf={lf} />
    <P who={MOM} body="FurJacket" face="Calm" x={-20} y={270} w={600} bob={2} f={lf} />
    <div style={{position: 'absolute', left: 520, top: 110, fontSize: 96, fontWeight: 700, color: '#C2255C', WebkitTextStroke: '10px #fff', paintOrder: 'stroke fill', transform: 'rotate(-4deg)'}}>
      <span style={{position: 'relative'}}>간단!<span style={{position: 'absolute', left: -10, right: -10, top: '52%', height: 14, background: '#E03131'}} /></span></div>
    <Stamp text="(간단하다더니)" x={470} y={330} lf={lf} at={14} size={64} rot={5} />
    <Stamp text={'가 봐야\n알지'} x={600} y={580} lf={lf} at={34} size={78} rot={-4} color="#1971C2" /></Panel>},
  // ⑨ 새댁 깨달음: 평당 백만 원에는 면적도 개수도 없다(칸이 빈 칠판)
  {gap: 8, render: (lf, f) => <Panel bg="#DDEBF7" f={f} lf={lf} scene="room">
    <div style={{position: 'absolute', left: 90, top: 60, width: 840, height: 400, boxSizing: 'border-box', background: '#2F5D46', border: '8px solid #8B5E3C', outline: `4px solid ${LINE}`, color: '#fff', fontSize: 62, fontWeight: 700, padding: '30px 44px', lineHeight: 1.6}}>
      <div style={{color: '#FFE066'}}>평당 백만 원</div>
      <div style={{display: 'flex', alignItems: 'center', gap: 20}}><span>면적</span><span style={{flex: 1, borderBottom: '6px dashed #fff', height: 50}} /><span>?</span></div>
      <div style={{display: 'flex', alignItems: 'center', gap: 20}}><span>개수</span><span style={{flex: 1, borderBottom: '6px dashed #fff', height: 50}} /><span>?</span></div></div>
    <P who={WIFE} body="Sweater" face="Concerned" x={40} y={510} w={330} bob={3} f={lf} />
    <Stamp text="(칸이 비었다)" x={430} y={640} lf={lf} at={24} size={66} rot={-4} color="#E03131" /></Panel>},
  // ⑩ 수량 없는 숫자는 기분: 평당 백만 원 = 기분
  {gap: 8, render: (lf, f) => <Panel bg="#FFE1C4" f={f} lf={lf} fx="rays">
    <Stamp text="평당 백만 원" x={110} y={110} lf={lf} at={2} size={104} rot={-3} color="#1971C2" />
    <Stamp text="=" x={450} y={290} lf={lf} at={14} size={110} rot={0} color="#3d382f" />
    <Stamp text="기분" x={330} y={430} lf={lf} at={24} size={160} rot={4} color="#E03131" />
    <P who={WIFE} body="Sweater" face="Solemn" x={20} y={620} w={260} bob={2} f={lf} />
    <Stamp text="(숫자 아님)" x={450} y={720} lf={lf} at={40} size={56} rot={-4} /></Panel>},
  // ⑪ 엄마 「그러니까 소개해 준다니까」: 명함이 커져서 돌아온다
  {gap: 8, render: (lf, f) => <Panel bg="#E5D0F2" f={f} lf={lf}>
    <CallBar lf={lf} />
    <P who={MOM} body="FurJacket" face="Serious" x={-30} y={290} w={560} bob={3} f={lf} />
    <Bubble text={'소개!\n소개!'} x={440} y={100} f={lf} at={2} size={96} shout />
    <Card x={540} y={420} w={430} rot={-5} lf={lf} at={10} />
    <Stamp text="(명함 돌아옴)" x={500} y={760} lf={lf} at={34} size={52} rot={3} color="#7048E8" /></Panel>},
  // ⑫ 끝: 우리가 먼저 돌아다녀 볼게요. 통화 종료
  {gap: 10, render: (lf, f) => <Panel bg="#FFE1C4" f={f} lf={lf} fx="rays">
    <P who={WIFE} body="Sweater" face="Driven" x={80} y={290} w={440} bob={3} f={lf} /><P who={HUS} body="Hoodie" face="SmileBig" x={500} y={300} w={440} flip bob={3} f={lf + 5} />
    <div style={{position: 'absolute', left: 250, top: 40, width: 520, height: 130, boxSizing: 'border-box', background: '#2B2B33', border: `6px solid ${LINE}`, borderRadius: 20, color: '#fff', fontSize: 56, fontWeight: 700, display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 18}}><span style={{width: 28, height: 28, borderRadius: 14, background: '#FF4D4D'}} /><span>통화 종료</span></div>
    <Stamp text="(평당 백… 메아리)" x={190} y={775} lf={lf} at={30} size={58} rot={-3} color="#7048E8" /></Panel>},
]};
