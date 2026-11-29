// 본편 8화 「주말 이틀, 업체 6곳. 발품 선언」
// 조사: mk/research/2026-11-28-스토리보드-짜는-법.md, mk/research/2026-11-28-효과-쓰는-법.md · 스토리보드: mk/storyboard/s08.md
// 요약: 갈고리(주말 이틀·업체 여섯 곳) → 곤란(체력 걱정) → 준비(종이 지도·질문 한 줄) → 질문 공개(수량은 얼마로 보셨나요) → 전환(형광펜 영정 묵념 뒤 줄자 출정, 배경음 hope → up) → 체력 게이지 → 「문을 열었더니」로 9화에 넘김(1막 끝).
//  밈·효과음은 대사가 끝난 자리, 음량 0.35, 한 편에 2개(와우 계열 m_ohwao · 가보자고 k_gabojago). 기획표의 「와우」는 m_wow 가 2.6초로 길어 같은 뜻의 짧은 m_ohwao 로 바꿈.
// 음성 나오면 길이 교체: s08_narr.json 의 dur 는 추정값(자동 작업이 실제 음성 길이로 바꾼다). 밈 자리는 dur 에서 따라 계산.
// 화자: 새댁(Laomedeia) 중심 · 새신랑(Puck) 2·5·9·11번. 7화(엄마)와 다르게. 영정은 3화 형광펜 세 자루(8·16·24·28화 영정 복선).
// 숫자: 업체 6곳·이틀·체력 100% 외에 지어낸 금액은 없음. 6곳은 화면에도 6칸·동그라미 6개·게이지 6칸.
import React from 'react';
import {Ep, Duo, Stamp} from '../Toon';
import {Panel, P, Bubble, Burst, WIFE, HUS, LINE, PW} from '../ToonKit';
import narr from './s08_narr.json';

const ST = '고객 여정을 재구성한 이야기 · 업체·대사는 이야기용 예시';
const D = (k: number) => (narr as Record<string, {dur: number}>)[String(k)].dur;   // 밈 소리는 대사가 끝난 자리에 놓는다
const PENS = ['#FFE066', '#FF8FB8', '#8CE99A'];

// 큰 종이 한 장(제목 + 안쪽)
const Sheet2: React.FC<{x: number; y: number; w: number; h: number; rot?: number; title: string; lf: number; at?: number; children?: React.ReactNode}> = ({x, y, w, h, rot = 0, title, lf, at = 0, children}) => lf < at ? null :
  <div style={{position: 'absolute', left: x, top: y, width: w, height: h, boxSizing: 'border-box', transform: `rotate(${rot}deg)`, background: '#FBFAF6', border: `5px solid ${LINE}`, boxShadow: '10px 12px 0 rgba(0,0,0,.18)', padding: '22px 30px', color: LINE}}>
    <div style={{fontSize: 64, fontWeight: 700, textAlign: 'center', letterSpacing: 4, borderBottom: `4px solid ${LINE}`, paddingBottom: 8}}>{title}</div>{children}</div>;
// 종이 지도: 업체 위치 동그라미 6개가 차례로 찍힌다
const MAP: [number, number][] = [[150, 150], [430, 100], [760, 200], [200, 440], [520, 380], [800, 470]];
const PaperMap: React.FC<{lf: number}> = ({lf}) => <svg width={PW} height={760} style={{position: 'absolute', left: 0, top: 20}}>
  <rect x={40} y={30} width={940} height={640} fill="#F3E7C7" stroke={LINE} strokeWidth={7} />
  <path d="M40 330 H980 M330 30 V670 M660 30 V670" stroke="#D9C79B" strokeWidth={22} />
  <path d={MAP.map(([x, y], i) => `${i ? 'L' : 'M'}${x + 40} ${y + 60}`).join(' ')} fill="none" stroke="#E03131" strokeWidth={6} strokeDasharray="4 18" strokeLinecap="round" />
  {MAP.map(([x, y], i) => lf < 4 + i * 7 ? null : <g key={i}><circle cx={x + 40} cy={y + 60} r={46} fill="none" stroke="#E03131" strokeWidth={9} />
    <text x={x + 40} y={y + 80} textAnchor="middle" fontSize={56} fontWeight={700} fill={LINE} fontFamily="P">{i + 1}</text></g>)}</svg>;
// 체력 게이지: 여섯 칸. left 칸이 남는다
const Gauge: React.FC<{left: number; x?: number; y?: number}> = ({left, x = 60, y = 40}) => <div style={{position: 'absolute', left: x, top: y, width: 900}}>
  <div style={{display: 'flex', gap: 10, border: `7px solid ${LINE}`, borderRadius: 16, padding: 10, background: '#fff'}}>
    {[0, 1, 2, 3, 4, 5].map((i) => <div key={i} style={{flex: 1, height: 90, borderRadius: 8, background: i < left ? '#40C057' : '#E9ECEF', border: `4px solid ${LINE}`}} />)}</div>
  <div style={{display: 'flex', gap: 10, padding: '0 10px', marginTop: 8}}>{[1, 2, 3, 4, 5, 6].map((n) => <div key={n} style={{flex: 1, textAlign: 'center', fontSize: 40, fontWeight: 700, color: LINE}}>{n}곳</div>)}</div></div>;
// 영정(검은 띠를 두른 액자 속 쓰러진 형광펜)
const Portrait: React.FC<{x: number; y: number; c: string; lf: number; at: number}> = ({x, y, c, lf, at}) => lf < at ? null :
  <svg style={{position: 'absolute', left: x, top: y}} width={260} height={330} viewBox="0 0 260 330">
    <rect x={10} y={10} width={240} height={290} fill="#3a2a1a" stroke={LINE} strokeWidth={7} /><rect x={36} y={36} width={188} height={220} fill="#F4EFE2" stroke={LINE} strokeWidth={5} />
    <g transform="rotate(-24 130 146)"><rect x={72} y={122} width={130} height={44} rx={10} fill={c} stroke={LINE} strokeWidth={5} /><rect x={40} y={130} width={40} height={30} rx={6} fill="#fff" stroke={LINE} strokeWidth={5} />
      <path d="M118 134 l14 14 M132 134 l-14 14 M154 134 l14 14 M168 134 l-14 14" stroke={LINE} strokeWidth={5} strokeLinecap="round" /></g>
    <path d="M10 10 L96 10 L10 96 Z M250 10 L250 96 L164 10 Z" fill="#111" /><path d="M96 300 h68 v26 h-68 z" fill="#111" /></svg>;
// 줄자
const Tape: React.FC<{x: number; y: number; lf: number}> = ({x, y, lf}) => <svg style={{position: 'absolute', left: x, top: y}} width={300} height={260} viewBox="0 0 300 260">
  <g transform={`rotate(${Math.sin(lf / 4) * 5} 150 130)`}><rect x={30} y={30} width={170} height={170} rx={34} fill="#FFD43B" stroke={LINE} strokeWidth={8} /><circle cx={115} cy={115} r={42} fill="#fff" stroke={LINE} strokeWidth={7} />
    <rect x={190} y={150} width={90} height={34} fill="#FFF3A3" stroke={LINE} strokeWidth={6} /><path d="M205 150 v16 M225 150 v22 M245 150 v16 M265 150 v22" stroke={LINE} strokeWidth={5} /></g></svg>;
// 가게 문(조금 열림)
const Door: React.FC<{lf: number}> = ({lf}) => { const open = Math.min(1, lf / 40) * 90; return <svg width={PW} height={900} style={{position: 'absolute', left: 0, top: 0}}>
  <rect x={0} y={0} width={PW} height={900} fill="#C9B79C" /><rect x={250} y={80} width={520} height={720} fill="#FFF3B0" stroke={LINE} strokeWidth={8} />
  {open > 6 && <path d={`M${510} 440 L${510 - 260} ${160} L${510 - 260} ${760} Z`} fill="#fff" opacity={0.35} />}
  <path d={`M250 80 L${250 + 300 - open * 2.4} ${80 + open * 0.3} L${250 + 300 - open * 2.4} ${800 - open * 0.3} L250 800 Z`} fill="#7A5230" stroke={LINE} strokeWidth={8} />
  <circle cx={250 + 270 - open * 2.4} cy={440} r={16} fill="#FFD43B" stroke={LINE} strokeWidth={5} />
  <rect x={300} y={20} width={420} height={56} rx={10} fill="#2F9E44" stroke={LINE} strokeWidth={6} /><text x={510} y={62} textAnchor="middle" fontSize={40} fontWeight={700} fill="#fff" fontFamily="P">인테리어 상담 (영업 중)</text></svg>; };

export const s08: Ep = {id: 's08', series: '신혼집 인테리어 분투기 · 제8화', tag: ST, pre: 's08_', narr, turn: 9, bgm: ['hope', 'up'], next: '상담 30분,\n숫자는 평수 하나뿐', cuts: [
  // ① 갈고리: 주말 이틀 · 업체 여섯 곳(화면에도 여섯 칸)
  {gap: 5, render: (lf, f) => <Panel bg="#FFF1D6" f={f} lf={lf}>
    <Sheet2 x={90} y={30} w={840} h={560} rot={-1.5} title="발품 작전" lf={lf} at={0}>
      <div style={{display: 'flex', gap: 24, justifyContent: 'center', marginTop: 24, fontSize: 46, fontWeight: 700}}><span style={{background: '#FFF3A3', padding: '2px 18px', borderRadius: 10}}>토요일</span><span style={{background: '#FFC9E0', padding: '2px 18px', borderRadius: 10}}>일요일</span></div>
      <div style={{display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 22, marginTop: 28}}>
        {[1, 2, 3, 4, 5, 6].map((n) => lf < 4 + n * 4 ? <div key={n} style={{height: 150}} /> : <div key={n} style={{height: 150, border: `5px solid ${LINE}`, borderRadius: 16, background: '#fff', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 58, fontWeight: 700}}>{n}곳째</div>)}</div></Sheet2>
    <Stamp text="6곳 / 이틀" x={285} y={610} lf={lf} at={34} size={92} rot={-4} />
    <P who={WIFE} body="Sweater" face="Driven" x={20} y={620} w={250} bob={3} f={lf} /><P who={HUS} body="Hoodie" face="Concerned" x={750} y={640} w={240} flip bob={3} f={lf + 3} /></Panel>},
  // ② 체력 걱정(새신랑)
  {gap: 5, render: (lf, f) => <Panel bg="#DDF3E4" f={f} lf={lf} scene="room">
    <P who={HUS} body="Hoodie" face="ConcernedFear" x={250} y={320} w={540} bob={5} f={lf} />
    <Bubble text={'여섯 곳?!'} x={80} y={60} f={lf} at={2} size={74} shout />
    <Stamp text="(헉헉)" x={50} y={420} lf={lf} at={20} size={80} rot={6} color="#1971C2" />
    <Stamp text="(체력: 계단 두 층)" x={430} y={780} lf={lf} at={38} size={52} rot={-3} /></Panel>},
  // ③ 종이 지도 · 동그라미 여섯 개(화면에도 여섯 개)
  {gap: 5, render: (lf, f) => <Panel bg="#E8E4F5" f={f} lf={lf}>
    <PaperMap lf={lf} />
    <Stamp text="(내비 말고 종이)" x={330} y={770} lf={lf} at={52} size={56} rot={-3} color="#7048E8" /></Panel>},
  // ④ 질문 목록은 한 줄(내용은 가림). 대사 끝에 와우 계열
  {gap: 36, sfx: [['m_ohwao', D(4) + 1, 0.35]], render: (lf, f) => <Panel bg="#FFF6D6" f={f} lf={lf}>
    <Sheet2 x={110} y={50} w={800} h={560} rot={1} title="질문 목록" lf={lf} at={0}>
      <div style={{display: 'flex', alignItems: 'center', gap: 20, marginTop: 36, fontSize: 56, fontWeight: 700}}><span>1.</span>{lf >= 8 ? <span style={{flex: 1, height: 70, background: LINE, borderRadius: 8}} /> : <span style={{flex: 1}} />}</div>
      {[0, 1, 2, 3].map((i) => <div key={i} style={{height: 4, background: '#DCDFD8', margin: '52px 0 0'}} />)}</Sheet2>
    <Stamp text="딱 한 줄" x={520} y={540} lf={lf} at={26} size={110} rot={-6} />
    <P who={WIFE} body="Sweater" face="Smile" x={20} y={650} w={240} bob={3} f={lf} />
    <Stamp text="(나머지는 비워 둠)" x={300} y={790} lf={lf} at={44} size={48} rot={2} color="#7048E8" /></Panel>},
  // ⑤ 새신랑 「그게 다야?」
  {gap: 5, render: (lf, f) => <Panel bg="#FFE1C4" f={f} lf={lf} fx="dots">
    <Duo wife="Smile" hus="Concerned" lf={lf} />
    <Bubble text={'한 줄?!'} x={600} y={60} f={lf} at={2} size={80} shout tail="r" />
    <Stamp text="(체크리스트가 허전)" x={40} y={80} lf={lf} at={26} size={50} rot={-4} /></Panel>},
  // ⑥ 질문 공개
  {gap: 5, render: (lf, f) => <Panel bg="#FFF3A3" f={f} lf={lf} fx="rays">
    <div style={{position: 'absolute', left: 60, top: 80, width: 900, background: '#fff', border: `8px solid ${LINE}`, borderRadius: 24, padding: '40px 30px', fontSize: 96, fontWeight: 700, color: LINE, textAlign: 'center', lineHeight: 1.25, whiteSpace: 'pre-line', transform: `rotate(-2deg) scale(${lf < 4 ? 0.9 : 1})`}}>{'수량은\n얼마로 보셨나요?'}</div>
    <P who={WIFE} body="Sweater" face="Driven" x={330} y={540} w={380} bob={3} f={lf} />
    <Stamp text="(이것이 전부)" x={40} y={790} lf={lf} at={34} size={56} rot={-4} color="#E8590C" /></Panel>},
  // ⑦ 구분법: 계산한 사람 vs 안 한 사람(두 칸)
  {gap: 5, render: (lf, f) => <Panel bg="#F3EFE6" f={f} lf={lf}>
    <div style={{position: 'absolute', left: 30, top: 40, width: 460, height: 560, background: '#D3F9D8', border: `7px solid ${LINE}`, borderRadius: 20}}>
      <div style={{fontSize: 52, fontWeight: 700, textAlign: 'center', marginTop: 24, color: LINE}}>계산한 사람</div>
      {lf >= 6 && <Bubble text={'여기는 이만큼요.'} x={40} y={200} f={lf} at={6} size={44} />}
      {lf >= 14 && <div style={{fontSize: 100, textAlign: 'center', marginTop: 300, fontWeight: 700, color: '#2F9E44', lineHeight: 1}}>바로 답</div>}</div>
    <div style={{position: 'absolute', left: 530, top: 40, width: 460, height: 560, background: '#FFE3E3', border: `7px solid ${LINE}`, borderRadius: 20}}>
      <div style={{fontSize: 52, fontWeight: 700, textAlign: 'center', marginTop: 24, color: LINE}}>안 한 사람</div>
      {lf >= 22 && <Bubble text={'그건 현장 보고요~'} x={30} y={200} f={lf} at={22} size={44} tail="r" />}
      {lf >= 30 && <div style={{fontSize: 100, textAlign: 'center', marginTop: 300, fontWeight: 700, color: '#E03131', lineHeight: 1, transform: `rotate(${Math.sin(lf / 3) * 6}deg)`}}>빙글빙글</div>}</div>
    <P who={WIFE} body="Sweater" face="Smile" x={380} y={650} w={260} bob={3} f={lf} />
    <Stamp text="(구분법 한 줄)" x={640} y={780} lf={lf} at={44} size={50} rot={3} /></Panel>},
  // ⑧ 영정 묵념(형광펜 세 자루 = 영정 세 개)
  {gap: 5, render: (lf, f) => <Panel bg="#EDE6F2" f={f} lf={lf} scene="night">
    {PENS.map((c, i) => <Portrait key={i} x={70 + i * 310} y={40} c={c} lf={lf} at={4 + i * 8} />)}
    <svg width={PW} height={60} style={{position: 'absolute', left: 0, top: 385}}><rect x={30} y={10} width={960} height={40} fill="#8B5E34" stroke={LINE} strokeWidth={6} /></svg>
    <P who={WIFE} body="Sweater" face="Solemn" x={180} y={520} w={330} bob={0} f={lf} cloth="#F4A259" /><P who={HUS} body="Hoodie" face="Solemn" x={560} y={520} w={330} flip />
    <Stamp text="묵념" x={330} y={385} lf={lf} at={26} size={90} rot={-3} color="#fff" />
    <Stamp text="(3화 순직)" x={640} y={405} lf={lf} at={44} size={42} rot={3} color="#fff" /></Panel>},
  // ⑨ 전환: 줄자 출정. 대사 끝에 「가보자고」
  {gap: 50, sfx: [['k_gabojago', D(9) + 1, 0.35]], render: (lf, f) => <Panel bg="#FFE1C4" f={f} lf={lf}><Burst c1="#FFE1C4" c2="#FFD27A" />
    <P who={HUS} body="Hoodie" face="SmileBig" x={120} y={300} w={520} bob={5} f={lf} />
    <Tape x={600} y={400} lf={lf} />
    <Bubble text={'이번엔 줄자다!'} x={90} y={50} f={lf} at={2} size={70} shout />
    <Stamp text="(출정)" x={640} y={170} lf={lf} at={22} size={80} rot={6} color="#E8590C" /></Panel>},
  // ⑩ 토요일 아침 · 체력 백 퍼센트(게이지 여섯 칸 가득)
  {gap: 5, render: (lf, f) => <Panel bg="#DDF3E4" f={f} lf={lf}>
    <Gauge left={6} />
    <Duo wife="SmileBig" hus="SmileBig" lf={lf} />
    <Stamp text="체력 100%" x={290} y={225} lf={lf} at={10} size={96} rot={-3} color="#2F9E44" />
    <Stamp text="(토요일 아침 9:00)" x={450} y={780} lf={lf} at={34} size={50} rot={3} color="#1971C2" /></Panel>},
  // ⑪ 게이지가 한 칸씩 줄어든다(여섯 칸 → 0)
  {gap: 5, render: (lf, f) => <Panel bg="#E3DDF2" f={f} lf={lf}>
    <Gauge left={Math.max(0, 6 - Math.floor(lf / 9))} />
    <Duo wife="Tired" hus="Tired" lf={lf} bob={2} />
    <Stamp text={'체력 100% → 0%'} x={150} y={225} lf={lf} at={6} size={80} rot={-3} color="#C2255C" />
    <Stamp text="(한 곳 = 한 칸)" x={500} y={780} lf={lf} at={46} size={50} rot={3} color="#7048E8" /></Panel>},
  // ⑫ 끝: 첫 번째 업체 문이 열린다 → 9화
  {gap: 10, render: (lf, f) => <Panel bg="#1B2238" f={f} lf={lf}>
    <Door lf={lf} />
    <P who={WIFE} body="Sweater" face="ConcernedFear" x={30} y={560} w={300} bob={3} f={lf} /><P who={HUS} body="Hoodie" face="Concerned" x={700} y={580} w={290} flip bob={3} f={lf + 4} />
    <Stamp text="끼익…" x={380} y={380} lf={lf} at={10} size={110} rot={-4} color="#fff" />
    <Stamp text="(1곳째)" x={410} y={700} lf={lf} at={34} size={50} rot={2} color="#fff" /></Panel>},
]};
