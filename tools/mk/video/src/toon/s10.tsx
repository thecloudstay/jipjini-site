// 본편 10화 「오늘 계약하면 5% 할인, 내일은 없다」
// 조사: mk/research/2026-11-28-스토리보드-짜는-법.md, mk/research/2026-11-28-효과-쓰는-법.md · 스토리보드: mk/storyboard/s10.md
// 요약: 갈고리(영업 담당 「오늘만!」+조명 번쩍) → 곤란(샘플 한 아름·펜이 남편 손으로 끌려감·할인율 5→7→10%) → 전환(견적서 수량 칸이 비어 있다, 배경음 수상으로) → 질문(펜 대신 수량표) → 영업 담당 말더듬 → 「5%가 얼마의 5%예요?」로 11화에 넘김.
//  밈·효과음은 대사가 끝난 자리, 음량 0.35, 두 개(스톤크스·헉). 기획표의 곡 「병맛(comic)」은 빠른 금관이라 대사가 묻혀 느린 「수다(gossip)」로 바꿨다.
// 음성 나오면 길이 교체: s10_narr.json 의 dur 는 글자 수로 잡은 추정값. 밈 소리 자리는 dur 에서 따라 계산한다(gap 은 밈 길이 + 4프레임 이상).
// 틀: ../Toon.tsx (끝 화면 큰 로고·jipjini.com 포함). 규칙: .claude/skills/jj-marketing/SKILL.md, 진행: mk/분투기_진행상황.md
// 화자: 새댁 1인칭(Laomedeia) 중심 · 영업 담당(Fenrir, 새 인물) 1·5·7·10번 · 새신랑(Puck) 3·6·11번. 9화(새신랑 화자)와 다르게.
// 스토리보드: ①영업 담당 「오늘만! 5%」 ②샘플 한 아름 ③새신랑 신남 ④펜이 남편 손으로 끌려감(자석) ⑤7% ⑥「사실상 공짜?」 ⑦10%(스톤크스) ⑧수량 칸이 비어 있다(전환) ⑨펜 대신 수량표 ⑩영업 담당 말더듬 ⑪펜이 식음 ⑫「얼마의 5%예요?」 → 다음 화
// 숫자: 견적 금액·할인율은 전부 지어낸 이야기용 예시(견적서에 「이야기용 예시」 표기). 합계 = 줄 합 (욕실 2,200 + 주방 1,600 = 3,800 · 5% = 190 · 할인 뒤 3,610). 사이트 통계는 쓰지 않음.
// 수 맞춤: 5%·7%·10% 세 번 말하면 화면에도 세 숫자(⑦ 오르는 그래프 점 셋). 집지니는 아직 나오지 않는다(발품 단계).
import React from 'react';
import {interpolate} from 'remotion';
import {Ep, Duo, Stamp} from '../Toon';
import {Panel, P, Bubble, WIFE, HUS, SELLER, LINE, PW, PH, C} from '../ToonKit';
import narr from './s10_narr.json';

const ST = '고객 여정을 재구성한 이야기 · 견적·할인율은 이야기용 예시';
const D = (k: number) => (narr as Record<string, {dur: number}>)[String(k)].dur;   // 밈 소리는 대사가 끝난 자리에 놓는다
const TILE = ['#FFD6A5', '#CAFFBF', '#9BF6FF', '#BDB2FF', '#FFC6FF', '#FDFFB6'];

// 쇼룸 배경: 타일 벽 + 바닥 + 천장 조명. dim 이면 불이 꺼진 쇼룸
const Show: React.FC<{dim?: boolean}> = ({dim}) => <svg width={PW} height={PH} style={{position: 'absolute', left: 0, top: 0}}>
  <rect width={PW} height={PH} fill="#F3EBDD" />
  {Array.from({length: 24}, (_, i) => <rect key={i} x={(i % 6) * 170} y={Math.floor(i / 6) * 160} width={170} height={160} fill={TILE[(i * 5 + Math.floor(i / 6)) % 6]} stroke={LINE} strokeWidth={4} opacity={dim ? 0.45 : 0.85} />)}
  <rect y={640} width={PW} height={260} fill="#D9B98C" /><path d={`M0 640 H${PW}`} stroke={LINE} strokeWidth={6} />
  {!dim && [170, 510, 850].map((x) => <path key={x} d={`M${x - 40} 0 H${x + 40} L${x + 130} 560 H${x - 130} Z`} fill="#FFF3A3" opacity={0.35} />)}
  {dim && <rect width={PW} height={PH} fill="#1B2238" opacity={0.7} />}</svg>;
// 펜(몸통·촉·뚜껑). tint 가 있으면 식어 푸르스름해진 펜
const Pen: React.FC<{x: number; y: number; rot?: number; w?: number; tint?: string}> = ({x, y, rot = 0, w = 340, tint = '#2F6FDE'}) =>
  <svg style={{position: 'absolute', left: x, top: y}} width={w} height={w * 0.28} viewBox="0 0 340 95"><g transform={`rotate(${rot} 170 47)`}>
    <rect x={70} y={26} width={230} height={44} rx={12} fill={tint} stroke={LINE} strokeWidth={6} /><rect x={270} y={20} width={50} height={56} rx={10} fill="#FFD43B" stroke={LINE} strokeWidth={6} />
    <path d="M70 26 L14 48 L70 70 Z" fill="#fff" stroke={LINE} strokeWidth={6} strokeLinejoin="round" /><path d="M14 48 L30 48" stroke={LINE} strokeWidth={8} strokeLinecap="round" /></g></svg>;
// 타일 샘플 한 장
const Tile: React.FC<{x: number; y: number; s?: number; rot?: number; c: string}> = ({x, y, s = 150, rot = 0, c}) =>
  <div style={{position: 'absolute', left: x, top: y, width: s, height: s, background: c, border: `6px solid ${LINE}`, boxSizing: 'border-box', transform: `rotate(${rot}deg)`, boxShadow: '6px 8px 0 rgba(0,0,0,.2)'}}>
    <div style={{position: 'absolute', inset: s * 0.12, border: `4px solid ${LINE}`, opacity: 0.4}} /></div>;
// 땀방울
const Sweat: React.FC<{x: number; y: number; lf: number}> = ({x, y, lf}) => <svg style={{position: 'absolute', left: x, top: y + (lf % 24)}} width={60} height={80} viewBox="0 0 60 80">
  <path d="M30 6 C48 36 54 50 30 72 C6 50 12 36 30 6 Z" fill="#74C0FC" stroke={LINE} strokeWidth={5} /></svg>;
// 빈 수량 칸이 있는 견적서(실제 견적서처럼 항목·수량·금액)
const Est: React.FC<{x: number; y: number; w: number; lf: number}> = ({x, y, w, lf}) => {
  const rows: [string, string][] = [['욕실 일체', '2,200만'], ['주방 일체', '1,600만']], fs = 34;
  return <div style={{position: 'absolute', left: x, top: y, width: w, boxSizing: 'border-box', transform: 'rotate(-1.5deg)', background: '#FBFAF6', border: `5px solid ${LINE}`, padding: '18px 22px 12px', color: LINE, lineHeight: 1.25, boxShadow: '10px 12px 0 rgba(0,0,0,.18)'}}>
    <div style={{fontSize: fs * 1.3, fontWeight: 700, textAlign: 'center', letterSpacing: 6, borderBottom: `3px solid ${LINE}`, paddingBottom: 8}}>견 적 서</div>
    <div style={{display: 'flex', fontSize: fs * 0.7, fontWeight: 700, padding: '10px 6px 2px'}}><span style={{flex: 1}}>항목</span><span style={{width: 150, textAlign: 'center'}}>수량</span><span style={{width: 150, textAlign: 'right'}}>금액</span></div>
    {rows.map(([a, b]) => <div key={a} style={{display: 'flex', alignItems: 'center', fontSize: fs, fontWeight: 600, padding: '8px 6px', whiteSpace: 'nowrap'}}>
      <span style={{flex: 1}}>{a}</span>
      <span style={{width: 150, height: 40, background: '#FFE3E3', borderBottom: `3px dashed ${LINE}`, border: `4px solid ${lf % 10 < 5 ? '#E03131' : 'transparent'}`, borderRadius: 8, boxSizing: 'border-box'}} />
      <span style={{width: 150, textAlign: 'right'}}>{b}</span></div>)}
    <div style={{display: 'flex', justifyContent: 'space-between', fontSize: fs * 0.9, fontWeight: 600, borderTop: `2px solid ${LINE}`, padding: '8px 6px 0'}}><span>오늘만 할인 5%</span><span>-190만</span></div>
    <div style={{display: 'flex', justifyContent: 'space-between', fontSize: fs * 1.2, fontWeight: 700, padding: '6px 6px 0'}}><span>합계</span><span>3,610만</span></div>
    <div style={{fontSize: 20, color: '#7A3E00', textAlign: 'right', marginTop: 4}}>이야기용 예시</div></div>;
};

export const s10: Ep = {id: 's10', series: '신혼집 인테리어 분투기 · 제10화', tag: ST, pre: 's10_', narr, turn: 8, bgm: ['gossip', 'sneaky'], next: '전화 다섯 통,\n같은 질문, 다른 답 다섯', cuts: [
  // ① 갈고리: 영업 담당이 펜을 내밀며 「오늘만!」, 쇼룸 조명이 번쩍
  {gap: 5, render: (lf, f) => <Panel bg="#FFE9A8" f={f} lf={lf}>
    <Show />
    <P who={SELLER} body="BlazerBlackTee" face="Cheeky" x={-30} y={270} w={600} bob={3} f={lf} />
    <Pen x={540} y={430} rot={-14} w={400} />
    <Stamp text="오늘만!" x={510} y={60} lf={lf} at={3} size={130} rot={-6} />
    <Stamp text="5% 할인" x={540} y={250} lf={lf} at={14} size={96} rot={4} color="#2F9E44" />
    <Stamp text="(조명 번쩍)" x={30} y={50} lf={lf} at={26} size={46} rot={-3} color="#3d382f" />
    <div style={{position: 'absolute', inset: 0, background: '#fff', opacity: interpolate(lf, [0, 2, 14], [1, 0.9, 0], C)}} /></Panel>},
  // ② 타일 샘플이 한 아름
  {gap: 5, render: (lf, f) => <Panel bg="#FFF3D6" f={f} lf={lf}>
    <Show />
    <P who={WIFE} body="Sweater" face="ConcernedFear" x={30} y={250} w={520} bob={4} f={lf} />
    <P who={HUS} body="Hoodie" face="SmileBig" x={660} y={420} w={360} flip bob={3} f={lf + 4} />
    {[0, 1, 2, 3, 4].map((i) => <Tile key={i} x={40 + i * 95} y={690 - (i % 2) * 40} s={170} rot={-8 + i * 5} c={TILE[i]} />)}
    <Stamp text="샘플 한 아름" x={380} y={50} lf={lf} at={4} size={84} rot={-3} color="#E8590C" />
    <Stamp text="(팔 부들부들)" x={570} y={250} lf={lf} at={26} size={46} rot={4} color="#7048E8" /></Panel>},
  // ③ 새신랑 신남(화면 구석에서 펜이 다가옴)
  {gap: 5, render: (lf, f) => <Panel bg="#FFE1C4" f={f} lf={lf}>
    <Show />
    <P who={HUS} body="Hoodie" face="SmileBig" x={380} y={290} w={620} flip bob={4} f={lf} />
    <P who={WIFE} body="Sweater" face="Suspicious" x={-40} y={480} w={380} f={lf} />
    <Tile x={110} y={90} s={230} rot={-8} c="#9BF6FF" />
    <Stamp text="타일 영접" x={380} y={50} lf={lf} at={4} size={90} rot={4} color="#E8590C" />
    <Pen x={interpolate(lf, [20, 80], [980, 760], C)} y={800} w={260} rot={-4} />
    <Stamp text="(펜이 다가온다)" x={380} y={730} lf={lf} at={34} size={44} rot={-2} color="#C92A2A" /></Panel>},
  // ④ 자석 연출: 펜이 남편 손 쪽으로 슬금슬금
  {gap: 5, render: (lf, f) => <Panel bg="#FFF1E6" f={f} lf={lf}>
    <Show />
    <Duo wife="Suspicious" hus="LoveGrinTeeth" lf={lf} />
    <svg width={PW} height={PH} style={{position: 'absolute', left: 0, top: 0}}>
      <path d="M130 770 Q380 700 640 770" fill="none" stroke="#C92A2A" strokeWidth={8} strokeDasharray="22 16" />
      <g transform="translate(790,690)"><path d="M0 0 V80 A60 60 0 0 0 120 80 V0 H80 V80 A20 20 0 0 1 40 80 V0 Z" fill="#E03131" stroke={LINE} strokeWidth={6} /><rect x={0} y={-14} width={40} height={28} fill="#fff" stroke={LINE} strokeWidth={5} /><rect x={80} y={-14} width={40} height={28} fill="#fff" stroke={LINE} strokeWidth={5} /></g></svg>
    <Pen x={interpolate(lf, [4, D(4) + 4], [90, 600], C)} y={720 + Math.sin(lf / 2) * 6} w={300} />
    <Stamp text="슬금슬금" x={40} y={70} lf={lf} at={6} size={90} rot={-5} color="#E8590C" />
    <Stamp text="(자석 아님)" x={560} y={190} lf={lf} at={34} size={50} rot={4} color="#7048E8" /></Panel>},
  // ⑤ 7%: 「오늘만」 도장이 커진다
  {gap: 5, render: (lf, f) => <Panel bg="#FFD9D9" f={f} lf={lf} fx="rays">
    <P who={SELLER} body="BlazerBlackTee" face="SmileLol" x={-30} y={290} w={600} bob={4} f={lf} />
    <P who={HUS} body="Hoodie" face="LoveGrinTeeth" x={700} y={500} w={320} flip bob={3} f={lf + 3} />
    <Stamp text="오늘만!!" x={400} y={30} lf={lf} at={3} size={150} rot={-5} />
    <Stamp text="7%" x={640} y={210} lf={lf} at={16} size={190} rot={5} color="#2F9E44" />
    <Stamp text="(아까는 5%)" x={480} y={440} lf={lf} at={36} size={44} rot={-4} color="#7048E8" /></Panel>},
  // ⑥ 새신랑 「사실상 공짜?」
  {gap: 5, render: (lf, f) => <Panel bg="#E8F5E9" f={f} lf={lf}>
    <P who={HUS} body="Hoodie" face="LoveGrinTeeth" x={400} y={300} w={600} flip bob={4} f={lf} />
    <P who={WIFE} body="Sweater" face="Contempt" x={-30} y={520} w={380} f={lf} />
    <Stamp text="사실상 공짜?" x={40} y={60} lf={lf} at={4} size={92} rot={-3} color="#7048E8" />
    <Stamp text="(공짜 아님)" x={600} y={780} lf={lf} at={30} size={52} rot={3} /></Panel>},
  // ⑦ 10%: 오르는 그래프(5% → 7% → 10%, 점 셋). 대사 끝에 스톤크스
  {gap: 36, sfx: [['m_stonks', D(7) + 1, 0.35]], render: (lf, f) => <Panel bg="#FFF3BF" f={f} lf={lf} fx="dots">
    <svg width={PW} height={PH} style={{position: 'absolute', left: 0, top: 0}}>
      <path d="M50 880 V440 M50 880 H600" stroke={LINE} strokeWidth={6} fill="none" />
      <path d="M90 800 L260 690 L430 520 L530 470" fill="none" stroke="#2F9E44" strokeWidth={14} strokeLinecap="round" strokeLinejoin="round" />
      <path d="M470 440 L560 450 L525 520 Z" fill="#2F9E44" stroke="#2F9E44" strokeWidth={6} strokeLinejoin="round" />
      {[[90, 800, '5%'], [260, 690, '7%'], [430, 520, '10%']].map(([x, y, t]) => <g key={String(t)}><circle cx={x as number} cy={y as number} r={22} fill="#fff" stroke={LINE} strokeWidth={6} />
        <text x={x as number} y={(y as number) + 62} textAnchor="middle" fontSize={44} fontWeight={700} fill={LINE} fontFamily="P">{t}</text></g>)}</svg>
    <P who={SELLER} body="BlazerBlackTee" face="SmileLol" x={540} y={330} w={500} bob={4} f={lf} />
    <Stamp text="오늘만" x={30} y={20} lf={lf} at={3} size={170} rot={-4} />
    <Stamp text="10%" x={600} y={70} lf={lf} at={14} size={150} rot={5} color="#2F9E44" />
    <Stamp text="(어제도 오늘만)" x={60} y={270} lf={lf} at={34} size={44} rot={-3} color="#C2255C" /></Panel>},
  // ⑧ 전환: 견적서 수량 칸이 비어 있다. 대사 끝에 헉
  {gap: 30, sfx: [['k_heok', D(8) + 1, 0.35]], render: (lf, f) => <Panel bg="#F3EFE6" f={f} lf={lf}>
    <Est x={50} y={30} w={620} lf={lf} />
    <P who={WIFE} body="Sweater" face="ConcernedFear" x={640} y={500} w={380} flip bob={4} f={lf} />
    <P who={HUS} body="Hoodie" face="Blank" x={-30} y={580} w={320} />
    <Stamp text="수량: ???" x={690} y={330} lf={lf} at={10} size={66} rot={5} />
    <Stamp text={'(5%는 얼마의\n5%일까)'} x={50} y={450} lf={lf} at={38} size={42} rot={-2} color="#7048E8" /></Panel>},
  // ⑨ 펜 대신 수량표
  {gap: 5, render: (lf, f) => <Panel bg="#E3F2FD" f={f} lf={lf}>
    <P who={WIFE} body="Sweater" face="Driven" x={-20} y={300} w={560} bob={3} f={lf} />
    <Bubble text={'펜 말고\n수량표!'} x={430} y={40} f={lf} at={3} size={70} shout />
    <svg width={PW} height={PH} style={{position: 'absolute', left: 0, top: 0}}><g transform="translate(640,370) rotate(3)">
      <rect width={340} height={420} fill="#FBFAF6" stroke={LINE} strokeWidth={6} /><text x={170} y={62} textAnchor="middle" fontSize={50} fontWeight={700} fill={LINE} fontFamily="P">수량표</text>
      {[0, 1, 2, 3].map((i) => <g key={i}><rect x={24} y={90 + i * 78} width={190} height={50} fill="#fff" stroke={LINE} strokeWidth={4} /><rect x={226} y={90 + i * 78} width={90} height={50} fill="#FFE3E3" stroke={LINE} strokeWidth={4} /></g>)}</g></svg>
    <Stamp text="(펜은 대기 중)" x={40} y={780} lf={lf} at={30} size={46} rot={-2} color="#1971C2" /></Panel>},
  // ⑩ 영업 담당 말더듬(조명 꺼짐)
  {gap: 8, render: (lf, f) => <Panel bg="#3A3A48" f={f} lf={lf}>
    <Show dim />
    <P who={SELLER} body="BlazerBlackTee" face="ConcernedFear" x={200} y={300} w={640} bob={2} f={lf} />
    <Sweat x={760} y={330} lf={lf} /><Sweat x={210} y={420} lf={lf + 9} />
    <Bubble text="그, 그게요…" x={40} y={60} f={lf} at={2} size={64} />
    <Stamp text="(조명 꺼짐)" x={560} y={90} lf={lf} at={18} size={56} rot={5} color="#FFD43B" />
    <Stamp text="(영업 일시 정지)" x={250} y={790} lf={lf} at={34} size={50} rot={-2} color="#fff" /></Panel>},
  // ⑪ 펜이 식는다
  {gap: 5, render: (lf, f) => <Panel bg="#DFF1FF" f={f} lf={lf}>
    <P who={HUS} body="Hoodie" face="Tired" x={400} y={290} w={600} flip bob={3} f={lf} />
    <Pen x={70} y={560} w={520} rot={-6} tint={lf > 30 ? '#A5D8FF' : '#2F6FDE'} />
    <svg width={PW} height={PH} style={{position: 'absolute', left: 0, top: 0}} opacity={interpolate(lf, [0, 40], [1, 0], C)}>
      {[150, 220, 290].map((x, i) => <path key={x} d={`M${x} 450 q-22 -40 0 -80 q22 -40 0 -80`} stroke="#74C0FC" strokeWidth={8} fill="none" strokeLinecap="round" transform={`translate(0,${110 - lf * 0.8 - i * 8})`} />)}</svg>
    <Stamp text="펜 식는 중" x={40} y={60} lf={lf} at={4} size={88} rot={-4} color="#1971C2" />
    <Stamp text="사르르…" x={60} y={250} lf={lf} at={26} size={56} rot={3} color="#3d382f" /></Panel>},
  // ⑫ 끝: 얼마의 5%예요?
  {gap: 10, render: (lf, f) => <Panel bg="#1B2238" f={f} lf={lf}>
    <P who={WIFE} body="Sweater" face="Serious" x={-30} y={310} w={600} bob={2} f={lf} />
    <P who={SELLER} body="BlazerBlackTee" face="Blank" x={620} y={520} w={400} flip />
    <Stamp text="얼마의 5%?" x={40} y={50} lf={lf} at={6} size={118} rot={-3} color="#FFD43B" />
    <Stamp text="(수량: 없음)" x={470} y={260} lf={lf} at={30} size={54} rot={3} color="#fff" />
    <Stamp text="…" x={760} y={390} lf={lf} at={44} size={110} rot={0} color="#fff" /></Panel>},
]};
