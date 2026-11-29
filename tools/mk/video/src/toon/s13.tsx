// 본편 13화 「공사 중 추가금 740만 원이 튀어나왔다」
// 조사: mk/research/2026-11-28-스토리보드-짜는-법.md, mk/research/2026-11-28-효과-쓰는-법.md · 스토리보드: mk/storyboard/s13.md
// 요약: 갈고리(속보처럼 온 엄마 전화, 추가금 740만 원) → 곤란(벽 속 물 자국·낡은 배관 괴담, 통장 이불행) → 전환(괴담 시작, 긴장) → 증거(추가금 목록이 한 줄도 안 써짐) → 끝(엄마 「아는 사람한테」 / 새신랑 「그 아는 사람이…」) → 14화 예고.
//   밈은 대사가 끝난 자리, 음량 0.35 이하, 네 개(속보 알림→낮은 소리 drop_low 로 교체 · 어머나 · 오마이갓 둘). 배경음 gossip → tense(대사 많은 화라 느린 곡 위주).
// 음성 나오면 길이 교체: s13_narr.json 의 dur 는 글자 수로 잡은 추정값(4.1프레임×글자+6). 밈 자리는 dur 에서 따라 계산한다.
// 틀: ../Toon.tsx (끝 화면 큰 로고·jipjini.com 포함). 규칙: .claude/skills/jj-marketing/SKILL.md, 진행: mk/분투기_진행상황.md
// 화자: 엄마 1·2·4·5·6·11번(Gacrux, 문장마다 한 단계씩 낮아짐) · 새댁(Laomedeia) 3·9번 · 통장(Charon) 7·10번 · 새신랑(Puck) 8·12번. 12화(새댁 화자)와 다르게.
// 스토리보드: ①속보 전화 ②이웃집 추가금 740(숫자가 올라감) ③철거만 했는데? ④손전등 아래 물 자국 ⑤낡은 배관(전환) ⑥통장이 누움 ⑦통장 이불행 ⑧목록 만들기 ⑨한 줄도 못 씀 ⑩목록 맨 위 통장 ⑪엄마 「아는 사람」 ⑫새신랑 「그 아는 사람이…」 → 다음 화
// 숫자: 740만 원은 지어낸 이야기용 예시(「이야기용, 실화 아님」 도장). 사이트 통계는 쓰지 않음. 집지니는 아직 나오지 않는다.
import React from 'react';
import {interpolate} from 'remotion';
import {Ep, Duo, Stamp} from '../Toon';
import {Panel, P, Bubble, WIFE, HUS, MOM, LINE, PW, C} from '../ToonKit';
import narr from './s13_narr.json';

const ST = '고객 여정을 재구성한 이야기 · 이웃 이야기·금액은 이야기용 예시(실화 아님)';
const D = (k: number) => (narr as Record<string, {dur: number}>)[String(k)].dur;   // 밈 소리는 대사가 끝난 자리에 놓는다

// 통장(병맛 인물): 얼굴 달린 통장. amp 가 크면 더 떤다
const Bank: React.FC<{lf: number; amp?: number; x?: number; y?: number; rot?: number; s?: number}> = ({lf, amp = 6, x = 300, y = 250, rot = -6, s = 1}) => <svg width={PW} height={900} style={{position: 'absolute', left: 0, top: 0}}>
  <g transform={`translate(${x + Math.sin(lf / 2) * amp},${y + Math.cos(lf / 3) * amp * 0.8}) rotate(${rot}) scale(${s})`}>
    <rect x={0} y={0} width={420} height={300} rx={14} fill="#CFE8D5" stroke={LINE} strokeWidth={8} />
    <rect x={0} y={0} width={420} height={70} rx={14} fill="#2F9E44" stroke={LINE} strokeWidth={8} />
    <text x={26} y={50} fontSize={38} fontWeight={700} fill="#fff" fontFamily="P">우리 통장</text>
    <circle cx={140} cy={160} r={16} fill={LINE} /><circle cx={280} cy={160} r={16} fill={LINE} />
    <path d="M120 120 l40 14 M300 120 l-40 14" stroke={LINE} strokeWidth={7} strokeLinecap="round" />
    <ellipse cx={210} cy={235} rx={46} ry={lf % 8 < 4 ? 30 : 20} fill="#7a1f1f" stroke={LINE} strokeWidth={6} />
    <path d="M118 185 q-8 26 0 44 M300 185 q8 26 0 44" stroke="#4DABF7" strokeWidth={10} strokeLinecap="round" fill="none" /></g></svg>;
// 손전등 빛(아래에서 위로 비추는 얼굴 괴담 연출)
const Beam: React.FC<{x: number; y: number}> = ({x, y}) => <svg width={PW} height={900} style={{position: 'absolute', left: 0, top: 0}}><defs><radialGradient id="jjbeam" cx="50%" cy="100%" r="100%"><stop offset="0" stopColor="#FFF3A3" stopOpacity="0.85" /><stop offset="1" stopColor="#FFF3A3" stopOpacity="0" /></radialGradient></defs>
  <path d={`M${x} ${y} L${x - 330} ${y - 620} L${x + 330} ${y - 620} Z`} fill="url(#jjbeam)" /></svg>;
// 추가금 목록 종이
const List: React.FC<{x: number; y: number; w: number; rot?: number; lf: number; lines: (string | null)[]; at?: number[]}> = ({x, y, w, rot = 0, lf, lines, at = []}) =>
  <div style={{position: 'absolute', left: x, top: y, width: w, boxSizing: 'border-box', transform: `rotate(${rot}deg)`, transformOrigin: '0 0', background: '#FBFAF6', border: `6px solid ${LINE}`, padding: '20px 30px 16px', boxShadow: '10px 12px 0 rgba(0,0,0,.18)', color: LINE}}>
    <div style={{fontSize: 54, fontWeight: 700, borderBottom: `4px solid ${LINE}`, paddingBottom: 8, textAlign: 'center'}}>추가금 나올 만한 것</div>
    {lines.map((t, i) => <div key={i} style={{display: 'flex', alignItems: 'center', gap: 16, height: 84, borderBottom: `2px solid #B8B2A2`, fontSize: 56, fontWeight: 700}}><span style={{width: 56}}>{i + 1}.</span><span style={{color: t === '???' ? '#C92A2A' : LINE}}>{lf >= (at[i] ?? 0) ? t : ''}</span></div>)}
    <div style={{fontSize: 22, fontWeight: 600, color: '#7A3E00', textAlign: 'right', paddingTop: 6}}>이야기용 예시</div></div>;

export const s13: Ep = {id: 's13', series: '신혼집 인테리어 분투기 · 제13화', tag: ST, pre: 's13_', narr, turn: 5, bgm: ['gossip', 'tense'], next: '통장 일기:\n한 달에 비명 세 번', cuts: [
  // ① 갈고리: 속보 알림처럼 온 엄마 전화. 대사 끝에 낮은 알림음(drop_low)
  {gap: 20, sfx: [['drop_low', D(1) + 1, 0.35]], render: (lf, f) => <Panel bg="#FBEBD0" f={f} lf={lf} scene="room">
    <div style={{position: 'absolute', left: 250, top: 40, width: 520, height: 560, background: '#2B2F3A', border: `8px solid ${LINE}`, borderRadius: 50, boxShadow: '10px 12px 0 rgba(0,0,0,.2)', transform: `rotate(${Math.sin(lf) * 1.5}deg)`}}>
      <div style={{margin: '70px 26px 0', background: '#fff', border: `5px solid ${LINE}`, borderRadius: 18, overflow: 'hidden'}}>
        <div style={{background: '#E03131', color: '#fff', fontSize: 50, fontWeight: 700, padding: '8px 22px', letterSpacing: 6}}>속보</div>
        <div style={{padding: '18px 22px 22px', fontSize: 52, fontWeight: 700, color: LINE, lineHeight: 1.3}}>철거 뒤 추가금{'\n'}<span style={{color: '#E03131', fontSize: 84}}>740만 원</span></div></div>
      <div style={{margin: '24px 26px 0', background: '#fff', border: `5px solid ${LINE}`, borderRadius: 18, padding: '14px 22px', fontSize: 44, fontWeight: 700, color: LINE}}>엄마 전화 (받는 중)</div></div>
    <P who={MOM} body="FurJacket" face="ConcernedFear" x={600} y={580} w={360} bob={5} f={lf} />
    <Stamp text="(이야기용, 실화 아님)" x={30} y={780} lf={lf} at={10} size={46} rot={-2} color="#3d382f" /></Panel>},
  // ② 이웃집 추가금: 숫자가 올라간다. 대사 끝에 「어머나」
  {gap: 50, sfx: [['k_eomeona', D(2) + 1, 0.35]], render: (lf, f) => <Panel bg="#FFE3E3" f={f} lf={lf} scene="site">
    <div style={{position: 'absolute', left: 90, top: 70, width: 840, background: '#fff', border: `8px solid ${LINE}`, borderRadius: 24, textAlign: 'center', padding: '18px 0 26px', boxShadow: '10px 12px 0 rgba(0,0,0,.18)'}}>
      <div style={{fontSize: 50, fontWeight: 700, color: LINE}}>이웃집 추가금</div>
      <div style={{fontSize: 190, fontWeight: 700, color: '#E03131', lineHeight: 1.05}}>{Math.round(interpolate(lf, [2, 26], [0, 740], C))}<span style={{fontSize: 80}}>만 원</span></div></div>
    <P who={MOM} body="FurJacket" face="Serious" x={30} y={480} w={420} bob={3} f={lf} />
    <Stamp text="(소문 출처: 엄마)" x={500} y={560} lf={lf} at={34} size={52} rot={4} color="#7048E8" />
    <Stamp text="(이야기용, 실화 아님)" x={500} y={700} lf={lf} at={44} size={42} rot={-2} color="#3d382f" /></Panel>},
  // ③ 철거만 했는데 벌써요?
  {gap: 5, render: (lf, f) => <Panel bg="#E8E4F5" f={f} lf={lf} scene="site" fx="dots">
    <Duo wife="ConcernedFear" hus="Blank" lf={lf} />
    <Stamp text="철거만 했는데?" x={90} y={60} lf={lf} at={4} size={96} rot={-4} color="#7048E8" />
    <Stamp text="(아직 시작도 안 함)" x={540} y={190} lf={lf} at={30} size={48} rot={4} color="#3d382f" /></Panel>},
  // ④ 손전등 아래 벽 속 물 자국(괴담, 목소리 한 단계 낮게). 전환 앞이라 쉼을 길게
  {gap: 12, render: (lf, f) => <Panel bg="#171A24" f={f} lf={lf}>
    <div style={{position: 'absolute', left: 120, top: 40, width: 780, height: 420, background: '#2E3446', border: `8px solid ${LINE}`}} />
    <Beam x={510} y={720} />
    {lf >= 6 && <svg style={{position: 'absolute', left: 250, top: 120}} width={520} height={300} viewBox="0 0 520 300"><path d="M260 20 C340 10 440 60 430 140 C425 230 330 280 250 270 C150 280 70 220 90 140 C100 60 170 30 260 20 Z" fill="#6FA8D6" stroke={LINE} strokeWidth={7} /><path d="M200 120 q60 -40 120 0 M190 180 q70 40 140 0" fill="none" stroke="#fff" strokeWidth={8} strokeLinecap="round" /></svg>}
    <Stamp text="물 샌 자국" x={110} y={470} lf={lf} at={14} size={96} rot={-3} color="#74C0FC" />
    <P who={MOM} body="FurJacket" face="Serious" x={330} y={560} w={380} bob={2} f={lf} />
    <Stamp text="(이야기용, 실화 아님)" x={30} y={800} lf={lf} at={34} size={40} rot={0} color="#FFD43B" /></Panel>},
  // ⑤ 전환: 낡은 배관(배경음 gossip → tense)
  {gap: 5, render: (lf, f) => <Panel bg="#2B2F3A" f={f} lf={lf}>
    <svg style={{position: 'absolute', left: 0, top: 0}} width={PW} height={560}><rect x={40} y={200} width={940} height={90} fill="#B08968" stroke={LINE} strokeWidth={8} /><rect x={380} y={186} width={40} height={118} fill="#8D6E52" stroke={LINE} strokeWidth={6} /><rect x={700} y={186} width={40} height={118} fill="#8D6E52" stroke={LINE} strokeWidth={6} />
      <path d="M180 220 l20 30 l-12 20 M520 215 l-16 36 l22 18 M860 225 l14 28" fill="none" stroke="#7A3E00" strokeWidth={7} strokeLinecap="round" />
      {[0, 1, 2].map((i) => <ellipse key={i} cx={560} cy={310 + ((lf * 7 + i * 60) % 180)} rx={14} ry={22} fill="#74C0FC" stroke={LINE} strokeWidth={5} />)}</svg>
    <Stamp text="배관도 낡음" x={110} y={50} lf={lf} at={4} size={110} rot={-4} color="#FFD43B" />
    <Stamp text="싹 교체" x={560} y={440} lf={lf} at={20} size={100} rot={5} />
    <P who={MOM} body="FurJacket" face="Serious" x={50} y={540} w={360} bob={2} f={lf} />
    <Stamp text="(이야기용, 실화 아님)" x={470} y={780} lf={lf} at={36} size={42} rot={0} color="#fff" /></Panel>},
  // ⑥ 통장이 누웠다. 대사 끝에 「오마이갓」
  {gap: 45, sfx: [['k_omg', D(6) + 1, 0.35]], render: (lf, f) => <Panel bg="#1B2238" f={f} lf={lf} scene="night">
    <Bank lf={lf} amp={2} x={200} y={700} rot={-82} s={0.9} />
    <div style={{position: 'absolute', left: 560, top: 420, width: 340, height: 130, background: '#fff', border: `7px solid ${LINE}`, borderRadius: 18, transform: 'rotate(-6deg)', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 48, fontWeight: 700, color: LINE}}>냉찜질 중</div>
    <Stamp text="며칠째 누워 있음" x={80} y={60} lf={lf} at={6} size={86} rot={-3} color="#74C0FC" />
    <Stamp text="(이야기용, 실화 아님)" x={140} y={780} lf={lf} at={30} size={42} rot={0} color="#fff" /></Panel>},
  // ⑦ 통장 이불행
  {gap: 5, render: (lf, f) => <Panel bg="#243353" f={f} lf={lf}>
    <Bank lf={lf} amp={5} x={300} y={150} rot={-4} />
    <div style={{position: 'absolute', left: 60, top: 330, width: 900, height: 600, background: '#FFC9C9', border: `8px solid ${LINE}`, borderRadius: '90px 90px 0 0', transform: 'rotate(-1.5deg)'}}>
      <div style={{position: 'absolute', left: 80, top: 80, width: 740, height: 20, background: '#FFA8A8', borderRadius: 10}} /><div style={{position: 'absolute', left: 80, top: 190, width: 740, height: 20, background: '#FFA8A8', borderRadius: 10}} /></div>
    <Bubble text={'(이불 속 입주 완료)'} x={250} y={620} f={lf} at={4} size={46} />
    <Stamp text="이불행" x={600} y={50} lf={lf} at={18} size={110} rot={-5} color="#74C0FC" /></Panel>},
  // ⑧ 목록 만들기: 번호만 있는 목록
  {gap: 5, render: (lf, f) => <Panel bg="#FFF6D6" f={f} lf={lf}>
    <List x={40} y={40} w={560} rot={-2} lf={lf} lines={['', '', '']} />
    <P who={HUS} body="Hoodie" face="Driven" x={620} y={300} w={380} flip bob={4} f={lf} />
    <P who={WIFE} body="Sweater" face="Concerned" x={60} y={560} w={300} bob={2} f={lf} />
    <Stamp text={'목록\n작성 시작'} x={640} y={70} lf={lf} at={10} size={56} rot={5} color="#E8590C" /></Panel>},
  // ⑨ 한 줄도 못 씀(0줄). 대사 끝에 두 번째 「오마이갓」
  {gap: 56, sfx: [['m_omg', D(9) + 1, 0.35]], render: (lf, f) => <Panel bg="#F3EFE6" f={f} lf={lf}>
    <List x={50} y={40} w={520} rot={2} lf={lf} lines={['???', '???', '???']} at={4} />
    <Stamp text="0줄" x={620} y={90} lf={lf} at={16} size={170} rot={6} />
    <P who={WIFE} body="Sweater" face="Tired" x={620} y={430} w={380} flip bob={3} f={lf} />
    <Stamp text="(뭐가 나올지 모름)" x={50} y={700} lf={lf} at={30} size={54} rot={-3} color="#7048E8" /></Panel>},
  // ⑩ 목록 맨 위에 통장 이름
  {gap: 5, render: (lf, f) => <Panel bg="#243353" f={f} lf={lf}>
    <List x={50} y={40} w={520} rot={-2} lf={lf} lines={['통장', '', '']} at={8} />
    <Bank lf={lf} amp={7} x={600} y={440} rot={6} s={0.55} />
    <Stamp text="1순위" x={620} y={90} lf={lf} at={18} size={110} rot={5} color="#FFD43B" />
    <Stamp text="(제일 먼저 떨 사람)" x={80} y={620} lf={lf} at={36} size={52} rot={-3} color="#74C0FC" /></Panel>},
  // ⑪ 엄마의 결론
  {gap: 5, render: (lf, f) => <Panel bg="#FFE1C4" f={f} lf={lf} fx="rays">
    <P who={MOM} body="FurJacket" face="Serious" x={200} y={310} w={620} bob={3} f={lf} />
    <Bubble text={'아는 사람!'} x={60} y={60} f={lf} at={4} size={84} shout />
    <Stamp text="엄마의 결론" x={560} y={120} lf={lf} at={20} size={70} rot={6} color="#E8590C" />
    <Stamp text="(1화부터 같은 말)" x={560} y={250} lf={lf} at={38} size={44} rot={-3} color="#3d382f" /></Panel>},
  // ⑫ 끝: 그 아는 사람이 문제일 수도
  {gap: 10, render: (lf, f) => <Panel bg="#1B2238" f={f} lf={lf} scene="night">
    <P who={HUS} body="Hoodie" face="Suspicious" x={230} y={320} w={560} bob={2} f={lf} />
    <Stamp text="아는 사람?" x={90} y={50} lf={lf} at={6} size={130} rot={-4} color="#FFD43B" />
    <Stamp text="(그게 문제일 수도)" x={430} y={260} lf={lf} at={34} size={52} rot={3} color="#fff" /></Panel>},
]};
