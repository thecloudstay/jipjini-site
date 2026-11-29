// 본편 5화 「줄자 하나로 욕실을 재다가 싸웠다」
// 조사: mk/research/2026-11-28-스토리보드-짜는-법.md, mk/research/2026-11-28-효과-쓰는-법.md · 스토리보드: mk/storyboard/s05.md
// 요약: 갈고리(줄자가 튕겨 이마를 「타악」, 「첫 부상」) → 가로 1.6·세로 2.1 순조 → 높이에서 2.3 대 2.4 「10센티미터의 전쟁」(전환) → 통장 한 줄 → 원인은 기준점(바닥 대 문턱 위) → 끝 문장 「적은 숫자는 열한 개, 베란다만 세 번 다르게」로 6화에 넘김.
// 밈·효과음: 대사가 끝난 자리, 음량 0.35, 세 개(브루·허·브루2). 배경음 up → gossip(대사가 많아 빠른 금관 곡 대신 느린 병맛 곡). 「뭘 기준으로」 대신 「기준점」을 이번 화의 깨달음으로.
// 음성 나오면 길이 교체: s05_narr.json 의 dur 는 글자 수로 잡은 추정값(3.45프레임×글자+10). 밈 소리 자리는 dur 에서 따라 계산하므로 dur 만 바꾸면 된다.
// 화자: 새신랑(Puck) 1인칭 중심 · 새댁(Laomedeia) · 통장(Charon) 한 줄. 4화(새댁 화자)와 다르게.
// 스토리보드: ①줄자 타악(갈고리) ②이마 혹 ③가로 1.6 ④세로 2.1 ⑤순조 ⑥새댁 2.3(전환) ⑦새신랑 2.4 ⑧「2.3이라니까」 ⑨30분 싸움 ⑩통장 참견 ⑪기준점(바닥 대 문턱) ⑫열한 개 숫자·베란다 셋 → 6화
// 숫자: 치수·싸운 시간·열한 개 숫자는 전부 지어낸 이야기용 예시(화면에 표기). 실제 통계는 쓰지 않음. 집지니는 아직 나오지 않는다.
import React from 'react';
import {Ep, Duo, Stamp} from '../Toon';
import {Panel, P, Bubble, Burst, WIFE, HUS, LINE, PW} from '../ToonKit';
import narr from './s05_narr.json';

const ST = '고객 여정을 재구성한 이야기 · 치수는 이야기용 예시';
const D = (k: number) => (narr as Record<string, {dur: number}>)[String(k)].dur;   // 밈 소리는 대사가 끝난 자리에 놓는다

// 줄자: 몸통 + 뽑힌 줄(눈금). len 은 뽑힌 길이
const Tape: React.FC<{x: number; y: number; len: number; rot?: number; scale?: number; flip?: boolean}> = ({x, y, len, rot = 0, scale = 1, flip}) =>
  <svg style={{position: 'absolute', left: x, top: y, overflow: 'visible', transform: `rotate(${rot}deg) scale(${flip ? -scale : scale}, ${scale})`, transformOrigin: '0 50%'}} width={len + 160} height={120} viewBox={`0 0 ${len + 160} 120`}>
    <rect x={len} y={14} width={34} height={46} fill="#FFD43B" stroke={LINE} strokeWidth={5} />
    {Array.from({length: Math.floor(len / 24)}, (_, i) => <path key={i} d={`M${24 * i + 12} 22 v${i % 5 === 0 ? 30 : 16}`} stroke={LINE} strokeWidth={3} />)}
    <rect x={10} y={14} width={len - 10} height={46} fill="#FFE066" stroke={LINE} strokeWidth={5} />
    {Array.from({length: Math.floor(len / 24)}, (_, i) => <path key={i} d={`M${24 * i + 22} 14 v${i % 5 === 0 ? 30 : 16}`} stroke={LINE} strokeWidth={3} />)}
    <rect x={len + 30} y={0} width={110} height={100} rx={22} fill="#E8590C" stroke={LINE} strokeWidth={7} /><circle cx={len + 85} cy={50} r={22} fill="#FBFAF6" stroke={LINE} strokeWidth={5} /></svg>;
// 이마 혹
const Bump: React.FC<{x: number; y: number; lf: number; at: number}> = ({x, y, lf, at}) => lf < at ? null :
  <div style={{position: 'absolute', left: x, top: y, width: 70, height: 56, borderRadius: '50%', background: '#FF8787', border: `5px solid ${LINE}`}} />;
// 욕실 바닥 위에서 본 그림 + 치수선
const Floor: React.FC<{lf: number; w?: boolean; h?: boolean}> = ({lf, w, h}) => <>
  <div style={{position: 'absolute', left: 190, top: 170, width: 640, height: 490, background: '#CFE6EE', border: `8px solid ${LINE}`, borderRadius: 8}} />
  {[1, 2, 3].map((i) => <div key={i} style={{position: 'absolute', left: 190 + i * 160, top: 170, width: 3, height: 490, background: '#9CC3D0'}} />)}
  {w && <><div style={{position: 'absolute', left: 190, top: 700, width: 640, height: 8, background: '#2F9E44'}} /><div style={{position: 'absolute', left: 190, top: 680, width: 8, height: 48, background: '#2F9E44'}} /><div style={{position: 'absolute', left: 822, top: 680, width: 8, height: 48, background: '#2F9E44'}} />
    <div style={{position: 'absolute', left: 250, top: 735, width: 520, textAlign: 'center', fontSize: 58, fontWeight: 700, color: '#1B6B2E', WebkitTextStroke: '8px #fff', paintOrder: 'stroke fill'}}>가로 1.6미터</div></>}
  {h && <><div style={{position: 'absolute', left: 870, top: 170, width: 8, height: 490, background: '#E8590C'}} /><div style={{position: 'absolute', left: 850, top: 170, width: 48, height: 8, background: '#E8590C'}} /><div style={{position: 'absolute', left: 850, top: 652, width: 48, height: 8, background: '#E8590C'}} />
    <div style={{position: 'absolute', left: 892, top: 320, width: 120, fontSize: 52, fontWeight: 700, color: '#C2410C', lineHeight: 1.1, WebkitTextStroke: '8px #fff', paintOrder: 'stroke fill'}}>세로{'\n'}2.1</div></>}
</>;
// 벽 단면: 바닥선, 문턱 높이(10센티미터 가로선), 두 사람의 화살표
const Wall: React.FC<{lf: number; wife?: boolean; hus?: boolean; sill?: boolean}> = ({lf, wife, hus, sill}) => <>
  <div style={{position: 'absolute', left: 300, top: 60, width: 420, height: 640, background: '#F3E9D8', border: `8px solid ${LINE}`}} />
  <div style={{position: 'absolute', left: 300, top: 700, width: 420, height: 90, background: '#B9B4A8', border: `8px solid ${LINE}`}} />
  {sill && <><div style={{position: 'absolute', left: 300, top: 630, width: 420, height: 6, background: '#E03131'}} /><div style={{position: 'absolute', left: 740, top: 625, fontSize: 44, fontWeight: 700, color: '#E03131', WebkitTextStroke: '8px #fff', paintOrder: 'stroke fill'}}>문턱{'\n'}10센티미터</div></>}
  {wife && <><div style={{position: 'absolute', left: 230, top: 60, width: 8, height: sill ? 570 : 640, background: '#E8590C'}} /><div style={{position: 'absolute', left: 14, top: 280, fontSize: 50, fontWeight: 700, color: '#C2410C', WebkitTextStroke: '8px #fff', paintOrder: 'stroke fill'}}>새댁{'\n'}2.3</div></>}
  {hus && <><div style={{position: 'absolute', left: 780, top: 60, width: 8, height: 640, background: '#2F9E44'}} /><div style={{position: 'absolute', left: 810, top: 230, fontSize: 60, fontWeight: 700, color: '#1B6B2E', WebkitTextStroke: '8px #fff', paintOrder: 'stroke fill'}}>새신랑{'\n'}2.4</div></>}
</>;
// 통장(1화·3화와 같은 얼굴 달린 통장)
const Bank: React.FC<{lf: number; amp?: number}> = ({lf, amp = 6}) => <svg width={PW} height={900} style={{position: 'absolute'}}>
  <g transform={`translate(${300 + Math.sin(lf / 2) * amp},${210 + Math.cos(lf / 3) * amp * 0.8}) rotate(-6)`}>
    <rect x={0} y={0} width={420} height={300} rx={14} fill="#CFE8D5" stroke={LINE} strokeWidth={8} /><rect x={0} y={0} width={420} height={70} rx={14} fill="#2F9E44" stroke={LINE} strokeWidth={8} />
    <text x={26} y={50} fontSize={38} fontWeight={700} fill="#fff" fontFamily="P">우리 통장</text>
    <circle cx={140} cy={160} r={16} fill={LINE} /><circle cx={280} cy={160} r={16} fill={LINE} /><path d="M120 120 l40 14 M300 120 l-40 14" stroke={LINE} strokeWidth={7} strokeLinecap="round" />
    <ellipse cx={210} cy={235} rx={36} ry={lf % 12 < 6 ? 22 : 14} fill="#7a1f1f" stroke={LINE} strokeWidth={6} /></g></svg>;
// 수첩 숫자 카드
const Num: React.FC<{x: number; y: number; t: string; hot?: boolean; lf: number; at: number}> = ({x, y, t, hot, lf, at}) => lf < at ? null :
  <div style={{position: 'absolute', left: x, top: y, width: 210, height: 110, background: hot ? '#FFE3E3' : '#FBFAF6', border: `6px solid ${hot ? '#E03131' : LINE}`, borderRadius: 14, display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 62, fontWeight: 700, color: hot ? '#C92A2A' : LINE}}>{t}</div>;
const NUMS = ['1.6', '2.1', '2.3', '2.7', '1.2', '0.9', '3.0', '1.8'], HOT = ['4.1', '4.3', '4.0'];

export const s05: Ep = {id: 's05', series: '신혼집 인테리어 분투기 · 제5화', tag: ST, pre: 's05_', narr, turn: 6, bgm: ['up', 'gossip'], next: '문자 석 통 보냈더니\n숫자 답은 0개', cuts: [
  // ① 갈고리: 줄자가 튕겨 이마를 때림 + 첫 부상
  {gap: 8, render: (lf, f) => <Panel bg="#FBEBD0" f={f} lf={lf} scene="room" fx="rays">
    <P who={WIFE} body="Sweater" face="Driven" x={30} y={330} w={420} bob={3} f={lf} />
    <P who={HUS} body="Hoodie" face={lf < 12 ? 'SmileBig' : 'ConcernedFear'} x={560} y={340} w={420} flip bob={lf < 12 ? 3 : 0} f={lf} />
    <Tape x={700} y={440} len={Math.min(lf * 22, 230)} rot={-4} flip />
    <Stamp text="타악!" x={560} y={120} lf={lf} at={12} size={150} rot={8} />
    <Stamp text="(첫 부상)" x={40} y={160} lf={lf} at={30} size={70} rot={-5} color="#3d382f" /></Panel>},
  // ② 이마 혹. 대사 끝에 「브루」(음량 0.35)
  {gap: 29, sfx: [['m_bruh', D(2) + 1, 0.35]], render: (lf, f) => <Panel bg="#FFE9D6" f={f} lf={lf} fx="dots">
    <P who={HUS} body="Hoodie" face="Blank" x={250} y={300} w={560} bob={2} f={lf} />
    <Bump x={470} y={330} lf={lf} at={4} />
    <Stamp text="혹 1개" x={60} y={90} lf={lf} at={14} size={100} rot={-6} />
    <Stamp text="(줄자 1 대 새신랑 0)" x={330} y={760} lf={lf} at={36} size={54} rot={3} color="#7048E8" /></Panel>},
  // ③ 가로 1.6
  {gap: 12, render: (lf, f) => <Panel bg="#F3EFE6" f={f} lf={lf}>
    <Floor lf={lf} w />
    <Tape x={150} y={110} len={Math.min(lf * 30, 640)} />
    <P who={HUS} body="Hoodie" face="Smile" x={20} y={650} w={240} bob={3} f={lf} />
    <Stamp text="(이야기용 예시)" x={640} y={30} lf={lf} at={16} size={36} rot={0} color="#7A3E00" /></Panel>},
  // ④ 세로 2.1
  {gap: 12, render: (lf, f) => <Panel bg="#F3EFE6" f={f} lf={lf}>
    <Floor lf={lf} w h />
    <P who={WIFE} body="Sweater" face="SmileTeeth" x={10} y={690} w={220} bob={3} f={lf} />
    <Stamp text="순조롭다" x={540} y={40} lf={lf} at={14} size={84} rot={-4} color="#2F9E44" /></Panel>},
  // ⑤ 부부 사이도 순조
  {gap: 12, render: (lf, f) => <Panel bg="#FFE8EE" f={f} lf={lf} scene="room">
    <Duo wife="SmileBig" hus="Cute" lf={lf} />
    <Stamp text="사이 최고" x={300} y={90} lf={lf} at={6} size={110} rot={-4} color="#C2255C" />
    <Stamp text="(이때까지만)" x={560} y={250} lf={lf} at={36} size={56} rot={5} color="#3d382f" /></Panel>},
  // ⑥ 전환: 새댁 높이 2.3
  {gap: 10, render: (lf, f) => <Panel bg="#FFE1C4" f={f} lf={lf} fx="rays"><Burst c1="#FFE1C4" c2="#FFD27A" />
    <Wall lf={lf} wife />
    <P who={WIFE} body="Sweater" face="Driven" x={740} y={520} w={280} flip bob={3} f={lf} />
    <Bubble text={'2.3!'} x={60} y={60} f={lf} at={4} size={80} shout />
    <Stamp text="(자신만만)" x={440} y={780} lf={lf} at={30} size={50} rot={-3} color="#E8590C" /></Panel>},
  // ⑦ 새신랑 2.4
  {gap: 10, render: (lf, f) => <Panel bg="#E3F4E1" f={f} lf={lf}>
    <Wall lf={lf} wife hus />
    <P who={HUS} body="Hoodie" face="Suspicious" x={20} y={560} w={260} bob={3} f={lf} />
    <Stamp text="어?" x={420} y={20} lf={lf} at={6} size={110} rot={-5} />
    <Stamp text="(눈금 재확인)" x={400} y={790} lf={lf} at={34} size={50} rot={3} color="#7048E8" /></Panel>},
  // ⑧ 「2.3이라니까」 점수판. 대사 끝에 「허」
  {gap: 30, sfx: [['k_heok', D(8) + 1, 0.35]], render: (lf, f) => <Panel bg="#FFD8D8" f={f} lf={lf} fx="both">
    <P who={WIFE} body="Sweater" face="Angry" x={20} y={440} w={440} bob={4} f={lf} /><P who={HUS} body="Hoodie" face="Contempt" x={560} y={450} w={440} flip bob={4} f={lf + 6} />
    <div style={{position: 'absolute', left: 250, top: 60, width: 520, background: '#1B2238', border: `8px solid ${LINE}`, borderRadius: 18, padding: '16px 0', textAlign: 'center', fontSize: 110, fontWeight: 700, color: '#FFD43B'}}>2.3 : 2.4</div>
    <Stamp text="(10센티미터의 전쟁)" x={150} y={250} lf={lf} at={18} size={64} rot={-3} color="#E03131" /></Panel>},
  // ⑨ 30분. 대사 끝에 「브루」 둘째
  {gap: 24, sfx: [['m_bruh2', D(9) + 1, 0.35]], render: (lf, f) => <Panel bg="#EDE7F6" f={f} lf={lf}>
    <P who={WIFE} body="Sweater" face="Contempt" x={20} y={400} w={430} bob={2} f={lf} /><P who={HUS} body="Hoodie" face="Contempt" x={570} y={400} w={430} flip bob={2} f={lf + 5} />
    <div style={{position: 'absolute', left: 300, top: 60, width: 420, background: '#fff', border: `8px solid ${LINE}`, borderRadius: 26, padding: '14px 0', textAlign: 'center', fontSize: 120, fontWeight: 700, color: LINE}}>{`00:${String(Math.min(30, Math.floor(lf * 0.6))).padStart(2, '0')}`}</div>
    <Stamp text="싸운 시간 30분" x={130} y={250} lf={lf} at={26} size={90} rot={-3} /></Panel>},
  // ⑩ 통장 한 줄
  {gap: 10, render: (lf, f) => <Panel bg="#1B2238" f={f} lf={lf}>
    <Bank lf={lf} amp={7} />
    <Stamp text={'줄자 추가 구매\n금지'} x={170} y={600} lf={lf} at={12} size={78} rot={-3} color="#FFD43B" />
    <Stamp text="(통장 참견)" x={560} y={60} lf={lf} at={30} size={60} rot={6} color="#74C0FC" /></Panel>},
  // ⑪ 원인: 기준점이 달랐다 (바닥 대 문턱 위)
  {gap: 10, render: (lf, f) => <Panel bg="#FFF6D6" f={f} lf={lf}>
    <Wall lf={lf} wife hus sill />
    <Stamp text="기준점이 달랐다" x={100} y={735} lf={lf} at={24} size={80} rot={-2} color="#E03131" />
    <Stamp text="(욕실 문턱 높이)" x={690} y={470} lf={lf} at={46} size={40} rot={3} color="#7048E8" /></Panel>},
  // ⑫ 끝: 열한 개 숫자, 베란다만 세 가지
  {gap: 12, render: (lf, f) => <Panel bg="#F3EFE6" f={f} lf={lf}>
    {NUMS.map((t, i) => <Num key={t} x={30 + (i % 4) * 240} y={40 + Math.floor(i / 4) * 130} t={t} lf={lf} at={i * 2} />)}
    {HOT.map((t, i) => <Num key={t} x={30 + i * 240} y={310} t={t} hot lf={lf} at={22 + i * 5} />)}
    <Stamp text="베란다만 세 가지 답" x={90} y={450} lf={lf} at={40} size={80} rot={-3} />
    <Stamp text="(숫자 열한 개, 이야기용 예시)" x={90} y={570} lf={lf} at={52} size={44} rot={0} color="#7A3E00" />
    <P who={WIFE} body="Sweater" face="Concerned" x={20} y={690} w={230} bob={2} f={lf} /><P who={HUS} body="Hoodie" face="Tired" x={770} y={690} w={230} flip bob={2} f={lf + 3} /></Panel>},
]};
