// 본편 12화 「평당 120만 원인데 총액은 6,100만 원」
// 조사: mk/research/2026-11-28-스토리보드-짜는-법.md, mk/research/2026-11-28-효과-쓰는-법.md · 스토리보드: mk/storyboard/s12.md
// 요약: 갈고리(계산기 4,080 vs 견적서 6,100) → 곤란(「평당」 말만 믿고 만세) → 전환(개미 글씨 「별도」, 긴장) → 증거(욕실·주방·샷시 셋이 빠짐, 차액 2,020) → 끝(평당 얼마는 낚시 미끼) → 13화 예고.
//   밈은 대사가 끝난 자리, 음량 0.35 이하, 세 개(말도 안 돼·잠깐 계산기·보이 왓→있는 소리 m_what 으로 교체). 배경음 sneaky → tense(대사 많은 화라 느린 곡 위주).
// 음성 나오면 길이 교체: s12_narr.json 의 dur 는 글자 수로 잡은 추정값(4.1프레임×글자+6). 밈 자리는 dur 에서 따라 계산한다.
// 틀: ../Toon.tsx (끝 화면 큰 로고·jipjini.com 포함). 규칙: .claude/skills/jj-marketing/SKILL.md, 진행: mk/분투기_진행상황.md
// 화자: 새댁 1인칭(Laomedeia) 중심 · 새신랑(Puck) 4·6·9·11번. 11화(타일왕)와 다른 화자.
// 스토리보드: ①갈고리 계산기 4,080 / 견적서 6,100 ②상담 때 들은 「평당 120」 ③34평이니 4,080 만세 ④식기세척기 쇼핑 ⑤견적서 도착 6,100 쾅 ⑥차액 2,020 막대 ⑦개미 글씨 「별도」(전환) ⑧욕실·주방·샷시 셋이 빠짐 ⑨그 가격에 뭐가 ⑩도배와 마음의 준비 ⑪식기세척기는? ⑫낚시 미끼
// 숫자: 전부 지어낸 이야기용 예시. 평당 120만 × 34평 = 4,080만 · 견적서 줄 합: 철거·폐기물 480 + 목공·전기 1,500 + 도배·바닥 2,100 = 4,080(평당 포함분) · 욕실 1,100 + 주방 620 + 샷시 300 = 2,020(별도분) · 합계 6,100. 사이트 통계는 쓰지 않음.
import React from 'react';
import {interpolate} from 'remotion';
import {Ep, Duo, Stamp} from '../Toon';
import {Panel, P, Bubble, WIFE, HUS, LINE, C} from '../ToonKit';
import narr from './s12_narr.json';

const ST = '고객 여정을 재구성한 이야기 · 견적·금액은 이야기용 예시';
const D = (k: number) => (narr as Record<string, {dur: number}>)[String(k)].dur;   // 밈 소리는 대사가 끝난 자리에 놓는다
const BASE: [string, string][] = [['철거·폐기물', '480만'], ['목공·전기', '1,500만'], ['도배·바닥', '2,100만']];
const EXTRA: [string, string][] = [['욕실', '1,100만'], ['주방', '620만'], ['샷시', '300만']];

// 계산기(숫자 칸 + 단추)
const Calc: React.FC<{x: number; y: number; w: number; text: string; rot?: number; lf?: number; at?: number}> = ({x, y, w, text, rot = 0, lf = 99, at = 0}) => lf < at ? null :
  <div style={{position: 'absolute', left: x, top: y, width: w, height: w * 1.3, background: '#3A3F4B', border: `6px solid ${LINE}`, borderRadius: w * 0.07, padding: w * 0.06, boxSizing: 'border-box', transform: `rotate(${rot}deg)`, boxShadow: '10px 12px 0 rgba(0,0,0,.18)'}}>
    <div style={{height: w * 0.25, background: '#D8F0C8', border: `4px solid ${LINE}`, borderRadius: 8, display: 'flex', alignItems: 'center', justifyContent: 'flex-end', padding: '0 14px', fontSize: w * 0.17, fontWeight: 700, color: LINE}}>{text}</div>
    <div style={{display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: w * 0.035, marginTop: w * 0.06}}>
      {Array.from({length: 16}, (_, i) => <div key={i} style={{height: w * 0.12, borderRadius: 8, background: i % 4 === 3 ? '#FFD43B' : '#E9ECEF', border: `3px solid ${LINE}`}} />)}</div>
  </div>;
// 견적서(총액 6,100). foot 은 맨 밑 작은 글씨
const Est: React.FC<{x: number; y: number; w: number; fs: number; rot?: number; lf: number; at?: number; h?: number; foot?: string; footFs?: number; hlExtra?: boolean}> = ({x, y, w, fs, rot = 0, lf, at = 0, h, foot, footFs = 13, hlExtra}) => lf < at ? null :
  <div style={{position: 'absolute', left: x, top: y, width: w, height: h, boxSizing: 'border-box', transform: `rotate(${rot}deg)`, transformOrigin: '0 0', background: '#FBFAF6', border: `5px solid ${LINE}`, padding: `${fs * 0.6}px ${fs * 0.7}px ${fs * 0.4}px`, color: LINE, lineHeight: 1.25, display: 'flex', flexDirection: 'column', boxShadow: '10px 12px 0 rgba(0,0,0,.18)'}}>
    <div style={{fontSize: fs * 1.3, fontWeight: 700, textAlign: 'center', letterSpacing: 6, borderBottom: `3px solid ${LINE}`, paddingBottom: fs * 0.3}}>견 적 서</div>
    {[...BASE, ...EXTRA].map(([a, b], i) => <div key={a} style={{display: 'flex', fontSize: fs, fontWeight: 600, whiteSpace: 'nowrap', padding: `${fs * 0.18}px ${fs * 0.2}px`, background: hlExtra && i >= 3 ? '#FFE3E3' : 'transparent'}}><span style={{flex: 1}}>{a}</span><span>{b}</span></div>)}
    <div style={{display: 'flex', justifyContent: 'space-between', fontSize: fs * 1.5, fontWeight: 700, paddingTop: fs * 0.3, marginTop: 6, borderTop: `2px solid ${LINE}`, color: '#D9342B'}}><span>총액</span><span>6,100만</span></div>
    {foot && <div style={{fontSize: footFs, fontWeight: 600, marginTop: 8}}>{foot}</div>}
    <div style={{fontSize: Math.max(16, fs * 0.7), color: '#7A3E00', textAlign: 'right', marginTop: 'auto', paddingTop: 4}}>이야기용 예시</div>
  </div>;
// 식기세척기
const Dish: React.FC<{x: number; y: number; w?: number; x2?: boolean}> = ({x, y, w = 360, x2}) => <svg style={{position: 'absolute', left: x, top: y}} width={w} height={w * 1.1} viewBox="0 0 360 400">
  <rect x={10} y={10} width={340} height={380} rx={16} fill="#E9ECEF" stroke={LINE} strokeWidth={8} /><rect x={30} y={30} width={300} height={60} rx={8} fill="#CED4DA" stroke={LINE} strokeWidth={5} />
  <circle cx={70} cy={60} r={14} fill="#FFD43B" stroke={LINE} strokeWidth={4} /><circle cx={120} cy={60} r={14} fill="#8FD19E" stroke={LINE} strokeWidth={4} />
  <rect x={40} y={120} width={280} height={230} rx={14} fill="#BFE3F5" stroke={LINE} strokeWidth={6} /><circle cx={180} cy={235} r={70} fill="#fff" stroke={LINE} strokeWidth={6} /><path d="M140 235 q20 -30 40 0 t40 0" fill="none" stroke="#4DABF7" strokeWidth={8} strokeLinecap="round" />
  {x2 && <path d="M30 110 L330 360 M330 110 L30 360" stroke="#E03131" strokeWidth={22} strokeLinecap="round" />}</svg>;
const Check: React.FC<{x: number; y: number}> = ({x, y}) => <svg style={{position: 'absolute', left: x, top: y}} width={70} height={70} viewBox="0 0 70 70"><rect x={4} y={4} width={62} height={62} rx={10} fill="#fff" stroke={LINE} strokeWidth={6} /><path d="M16 36 L30 50 L56 18" fill="none" stroke="#2F9E44" strokeWidth={10} strokeLinecap="round" strokeLinejoin="round" /></svg>;
const Tile: React.FC<{x: number; label: string; lf: number; at: number; icon: React.ReactNode}> = ({x, label, lf, at, icon}) => lf < at ? null :
  <div style={{position: 'absolute', left: x, top: 50, width: 290, height: 360, background: '#fff', border: `6px solid ${LINE}`, borderRadius: 16, boxShadow: '8px 10px 0 rgba(0,0,0,.18)', transform: `scale(${interpolate(lf - at, [0, 5], [0.7, 1], C)})`}}>
    <div style={{height: 220, display: 'flex', alignItems: 'center', justifyContent: 'center'}}>{icon}</div>
    <div style={{textAlign: 'center', fontSize: 62, fontWeight: 700, color: LINE}}>{label}</div>
    <div style={{position: 'absolute', right: -14, top: -22, background: '#E03131', color: '#fff', border: `5px solid ${LINE}`, borderRadius: 10, padding: '2px 18px', fontSize: 46, fontWeight: 700, transform: 'rotate(8deg)'}}>별도</div>
  </div>;

export const s12: Ep = {id: 's12', series: '신혼집 인테리어 분투기 · 제12화', tag: ST, pre: 's12_', narr, turn: 7, bgm: ['sneaky', 'tense'], next: '공사 중 추가금이\n740만 원 튀어나왔다', cuts: [
  // ① 갈고리: 계산기 4,080 / 견적서 6,100
  {gap: 5, render: (lf, f) => <Panel bg="#FBEBD0" f={f} lf={lf}>
    <Calc x={50} y={50} w={380} text="4,080" rot={-3} lf={lf} at={0} />
    <Est x={500} y={40} w={470} fs={26} rot={2} lf={lf} at={4} />
    <Stamp text="2,020만 원 차이" x={250} y={620} lf={lf} at={16} size={72} rot={-3} />
    <P who={WIFE} body="Sweater" face="ConcernedFear" x={20} y={650} w={240} bob={4} f={lf} />
    <P who={HUS} body="Hoodie" face="Blank" x={780} y={650} w={240} flip />
    <Stamp text="(평당 120만 원 × 34평)" x={300} y={770} lf={lf} at={36} size={44} rot={2} color="#3d382f" /></Panel>},
  // ② 상담 때 들은 말
  {gap: 5, render: (lf, f) => <Panel bg="#DDF3E4" f={f} lf={lf} scene="room">
    <Bubble text={'평당 120만 원이면\n됩니다'} x={330} y={50} f={lf} at={2} size={60} tail="r" />
    <P who={WIFE} body="Sweater" face="Smile" x={40} y={420} w={440} bob={3} f={lf} />
    <P who={HUS} body="Hoodie" face="SmileTeeth" x={560} y={430} w={420} flip bob={3} f={lf + 4} />
    <Stamp text="분명히 들음" x={60} y={290} lf={lf} at={22} size={64} rot={-5} color="#2F9E44" />
    <Stamp text="(녹음은 안 함)" x={560} y={310} lf={lf} at={44} size={48} rot={4} color="#7048E8" /></Panel>},
  // ③ 34평이면 4,080 만세
  {gap: 5, render: (lf, f) => <Panel bg="#FFE9B8" f={f} lf={lf} fx="rays">
    <Calc x={50} y={60} w={380} text="4,080" rot={-4} lf={lf} at={0} />
    <Stamp text="120 × 34 =" x={60} y={600} lf={lf} at={6} size={80} rot={-3} color="#3d382f" />
    <P who={WIFE} body="Sweater" face="SmileBig" x={500} y={320} w={500} bob={7} f={lf} />
    <Stamp text="만세!" x={560} y={60} lf={lf} at={18} size={130} rot={6} color="#2F9E44" /></Panel>},
  // ④ 식기세척기 쇼핑
  {gap: 5, render: (lf, f) => <Panel bg="#E3F1FF" f={f} lf={lf}>
    <Dish x={60} y={50} w={380} />
    <P who={HUS} body="Hoodie" face="SmileLol" x={500} y={340} w={500} flip bob={5} f={lf} />
    <Stamp text="장바구니 담음" x={480} y={70} lf={lf} at={14} size={64} rot={5} color="#1971C2" />
    <Stamp text="(견적서 오기 전)" x={80} y={730} lf={lf} at={36} size={50} rot={-3} color="#3d382f" /></Panel>},
  // ⑤ 견적서 도착, 6,100 쾅. 대사 끝에 「말도 안 돼」
  {gap: 43, sfx: [['k_maldoandwae', D(5) + 1, 0.35]], render: (lf, f) => <Panel bg="#FFE3E3" f={f} lf={lf} quake={14}>
    <Est x={250} y={interpolate(lf, [0, 12], [-560, 20], C)} w={520} fs={25} rot={-2} lf={lf} />
    <Stamp text="6,100" x={290} y={530} lf={lf} at={14} size={190} rot={-4} />
    <P who={WIFE} body="Sweater" face="ConcernedFear" x={20} y={690} w={210} bob={4} f={lf} />
    <P who={HUS} body="Hoodie" face="Blank" x={790} y={690} w={210} flip /></Panel>},
  // ⑥ 차액 2,020: 막대 두 개. 대사 끝에 「잠깐, 계산기 좀」
  {gap: 46, sfx: [['k_jamkkan', D(6) + 1, 0.35]], render: (lf, f) => {
    const hA = interpolate(lf, [0, 10], [0, 348], C), hB = interpolate(lf, [6, 16], [0, 520], C);
    return <Panel bg="#FFF6D6" f={f} lf={lf}>
      <div style={{position: 'absolute', left: 60, top: 720 - hA, width: 230, height: hA, background: '#8FD19E', border: `6px solid ${LINE}`, boxSizing: 'border-box'}} />
      <div style={{position: 'absolute', left: 340, top: 720 - hB, width: 230, height: hB, background: '#FF8787', border: `6px solid ${LINE}`, boxSizing: 'border-box'}} />
      {lf >= 18 && <div style={{position: 'absolute', left: 346, top: 200, width: 218, height: 172, background: 'repeating-linear-gradient(45deg, #FFE066, #FFE066 12px, #fff 12px, #fff 24px)', border: `5px dashed ${LINE}`, boxSizing: 'border-box'}} />}
      <div style={{position: 'absolute', left: 60, top: 735, width: 230, textAlign: 'center', fontSize: 44, fontWeight: 700, color: LINE}}>계산기 4,080</div>
      <div style={{position: 'absolute', left: 340, top: 735, width: 230, textAlign: 'center', fontSize: 44, fontWeight: 700, color: LINE}}>견적서 6,100</div>
      <Stamp text="2,020?" x={600} y={200} lf={lf} at={22} size={110} rot={-5} />
      <P who={HUS} body="Hoodie" face="Concerned" x={650} y={450} w={340} flip bob={3} f={lf} />
      <Stamp text="(단위: 만 원)" x={640} y={780} lf={lf} at={40} size={40} rot={0} color="#3d382f" /></Panel>;}},
  // ⑦ 전환: 개미 글씨 「별도」(배경음 sneaky → tense)
  {gap: 5, render: (lf, f) => <Panel bg="#F3EFE6" f={f} lf={lf}>
    <Est x={40} y={30} w={500} h={600} fs={24} rot={-1} lf={lf} foot="※ 욕실·주방·샷시 별도" footFs={13} />
    <div style={{position: 'absolute', left: 545, top: 360, width: 420, height: 250, borderRadius: 125, background: '#fff', border: `10px solid ${LINE}`, boxSizing: 'border-box', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 50, fontWeight: 700, color: '#C92A2A', textAlign: 'center', lineHeight: 1.25, transform: `scale(${interpolate(lf, [6, 12], [0.6, 1], C)})`, opacity: lf >= 6 ? 1 : 0}}>※ 욕실·주방·샷시{'\n'}별도</div>
    <Stamp text="개미 글씨" x={560} y={30} lf={lf} at={22} size={84} rot={5} />
    <P who={WIFE} body="Sweater" face="Concerned" x={30} y={660} w={240} bob={3} f={lf} />
    <Calc x={230} y={690} w={120} text="?" rot={-8} lf={lf} at={4} />
    <P who={HUS} body="Hoodie" face="Blank" x={780} y={660} w={240} flip /></Panel>},
  // ⑧ 욕실·주방·샷시 셋이 빠짐(화면에도 셋)
  {gap: 5, render: (lf, f) => <Panel bg="#FFE8CC" f={f} lf={lf}>
    <Tile x={25} label="욕실" lf={lf} at={0} icon={<svg width={200} height={150} viewBox="0 0 200 150"><rect x={10} y={40} width={180} height={80} rx={30} fill="#BFE3F5" stroke={LINE} strokeWidth={7} /><path d="M30 120 v18 M170 120 v18" stroke={LINE} strokeWidth={8} /><path d="M40 40 v-30 q0 -8 10 -8 h20" fill="none" stroke={LINE} strokeWidth={7} /></svg>} />
    <Tile x={355} label="주방" lf={lf} at={6} icon={<svg width={200} height={150} viewBox="0 0 200 150"><rect x={10} y={60} width={180} height={80} fill="#D9A566" stroke={LINE} strokeWidth={7} /><rect x={10} y={46} width={180} height={18} fill="#CED4DA" stroke={LINE} strokeWidth={6} /><path d="M100 46 v-30 q0 -10 14 -10 h12" fill="none" stroke={LINE} strokeWidth={8} /><path d="M100 60 v80" stroke={LINE} strokeWidth={5} /></svg>} />
    <Tile x={685} label="샷시" lf={lf} at={12} icon={<svg width={200} height={150} viewBox="0 0 200 150"><rect x={20} y={6} width={160} height={138} fill="#BFE3F5" stroke={LINE} strokeWidth={8} /><path d="M100 6 V144 M20 75 H180" stroke={LINE} strokeWidth={7} /></svg>} />
    <Stamp text="전부 쏙 빠짐" x={140} y={470} lf={lf} at={26} size={96} rot={-4} />
    <P who={WIFE} body="Sweater" face="Concerned" x={40} y={650} w={250} bob={3} f={lf} />
    <P who={HUS} body="Hoodie" face="ConcernedFear" x={740} y={650} w={250} flip bob={3} f={lf + 4} />
    <Stamp text="(평당 가격 밖)" x={330} y={770} lf={lf} at={46} size={48} rot={2} color="#3d382f" /></Panel>},
  // ⑨ 그 가격에 뭐가 들어 있는데?
  {gap: 5, render: (lf, f) => <Panel bg="#E8E4F5" f={f} lf={lf} scene="room">
    <div style={{position: 'absolute', left: 120, top: 60, width: 520, height: 260, background: '#E5C79A', border: `8px solid ${LINE}`, boxSizing: 'border-box', transform: 'rotate(-3deg)', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', boxShadow: '10px 12px 0 rgba(0,0,0,.18)'}}>
      <div style={{fontSize: 54, fontWeight: 700, color: LINE}}>평당 120만 원 안에는</div><div style={{fontSize: 130, fontWeight: 700, color: '#7048E8', lineHeight: 1, WebkitTextStroke: '8px #fff', paintOrder: 'stroke fill'}}>???</div></div>
    <P who={HUS} body="Hoodie" face="Suspicious" x={560} y={330} w={440} flip bob={3} f={lf} />
    <P who={WIFE} body="Sweater" face="Tired" x={40} y={440} w={420} bob={2} f={lf} />
    <Stamp text={'(열어 보기\n무서움)'} x={700} y={160} lf={lf} at={34} size={46} rot={-2} color="#3d382f" /></Panel>},
  // ⑩ 도배와 마음의 준비: 확인표 두 줄. 대사 끝에 「보이 왓」(있는 소리 m_what)
  {gap: 53, sfx: [['m_what', D(10) + 1, 0.35]], render: (lf, f) => <Panel bg="#FFF6D6" f={f} lf={lf}>
    <div style={{position: 'absolute', left: 60, top: 50, width: 560, height: 480, background: '#fff', border: `7px solid ${LINE}`, borderRadius: 16, boxShadow: '10px 12px 0 rgba(0,0,0,.18)', transform: 'rotate(-2deg)'}}>
      <div style={{fontSize: 46, fontWeight: 700, color: LINE, textAlign: 'center', padding: '22px 0 14px', borderBottom: `4px solid ${LINE}`}}>평당 120만 원에 포함</div>
      {lf >= 6 && <><Check x={34} y={150} /><div style={{position: 'absolute', left: 130, top: 150, fontSize: 64, fontWeight: 700, color: LINE}}>도배</div></>}
      {lf >= 18 && <><Check x={34} y={290} /><div style={{position: 'absolute', left: 130, top: 290, fontSize: 64, fontWeight: 700, color: LINE}}>마음의 준비</div></>}
      <div style={{position: 'absolute', right: 20, bottom: 12, fontSize: 24, fontWeight: 600, color: '#7A3E00'}}>이야기용 예시</div></div>
    <P who={WIFE} body="Sweater" face="Tired" x={600} y={400} w={400} flip bob={2} f={lf} />
    <Stamp text="이게 전부" x={80} y={600} lf={lf} at={30} size={96} rot={-4} />
    <Stamp text="(0개 안 됨)" x={110} y={760} lf={lf} at={46} size={44} rot={2} color="#3d382f" /></Panel>},
  // ⑪ 식기세척기는? (퇴근)
  {gap: 5, render: (lf, f) => <Panel bg="#E3F1FF" f={f} lf={lf}>
    <Dish x={60} y={50} w={380} x2={lf >= 14} />
    <P who={HUS} body="Hoodie" face="ConcernedFear" x={500} y={340} w={500} flip bob={4} f={lf} />
    <Stamp text="배송 취소" x={470} y={70} lf={lf} at={24} size={90} rot={5} />
    <Stamp text="(장바구니에서 퇴근)" x={60} y={730} lf={lf} at={44} size={50} rot={-3} color="#3d382f" /></Panel>},
  // ⑫ 끝: 평당 얼마는 낚시 미끼
  {gap: 10, render: (lf, f) => <Panel bg="#BFE3F5" f={f} lf={lf}>
    <div style={{position: 'absolute', left: 508, top: 0, width: 8, height: interpolate(lf, [0, 10], [0, 200], C), background: LINE}} />
    {lf >= 10 && <svg style={{position: 'absolute', left: 420, top: 190}} width={190} height={170} viewBox="0 0 190 170"><path d="M94 10 V90 q0 40 -34 40 q-30 0 -30 -26 l16 6" fill="none" stroke={LINE} strokeWidth={9} strokeLinecap="round" /><path d="M94 90 q0 40 34 40" fill="none" stroke={LINE} strokeWidth={0} /></svg>}
    {lf >= 12 && <div style={{position: 'absolute', left: 560, top: 190, background: '#FFD43B', border: `6px solid ${LINE}`, borderRadius: 60, padding: '10px 28px', fontSize: 50, fontWeight: 700, color: LINE, transform: `rotate(${Math.sin(lf / 4) * 4}deg)`}}>평당 120만 원</div>}
    <Duo wife="Solemn" hus="ConcernedFear" lf={lf} bob={2} />
    <Stamp text="낚였다" x={50} y={60} lf={lf} at={24} size={130} rot={-6} />
    <Stamp text="(미끼 상품)" x={70} y={228} lf={lf} at={44} size={50} rot={3} color="#3d382f" /></Panel>},
]};
