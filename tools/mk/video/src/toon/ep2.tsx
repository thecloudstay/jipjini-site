// 2화 「넉넉히가 몇 제곱미터인데요?」 — 우리 집 도면 열고 물량 뽑기 (약 1분)
// 틀: ../Toon.tsx (끝 화면 큰 로고·jipjini.com 포함). 조사: mk/research/2026-11-28-스토리보드-짜는-법.md, mk/research/2026-11-28-효과-쓰는-법.md
// 스토리보드(2026-11-29 대표 「1분, 내용 더 풍부하게, 실제 물량 뽑아서 공사 잘했다, 개그 좀 과하게」):
//  ①갈고리 「넉넉히 350은 잡아야죠」 ②갈등 「원래 다 그래요」 ③개그(남편 끄덕끄덕) ④바닥(줄자 30분 포기)
//  ⑤전환(도면 열기) ⑥증거(우리 집 그대로) ⑦증거(올수리 124곳) ⑧증거(도배 232㎡) ⑨증거(둘레×높이−창문)
//  ⑩보상(350 → 232, 118 차이) ⑪반격(작업지시서 내밀기) ⑫개그(사장님 표정) ⑬결말(232㎡ 주문, 공사 깔끔) ⑭끝 문장
// 숫자 근거: 124곳·232㎡·둘레 22.48m×2.3m−창·문 6.57㎡ 는 사이트 실제 화면(래미안위브 예시 평형). 업체가 부른 350, 공사 결말은 이야기용 예시.
import React from 'react';
import {Ep, ProofCut, Duo, Stamp} from '../Toon';
import {Panel, P, Bubble, Burst, WIFE, HUS, SELLER, YEL} from '../ToonKit';
import {INK} from '../Maru';
import {punchZ} from '../fx';
import narr from './t2_narr.json';

const EX = '집지니 실제 화면 · 래미안위브 예시 평형';
const ST = '고객 여정을 재구성한 이야기 · 대사와 업체 숫자는 이야기용 예시';
export const ep2: Ep = {id: 'ep2', series: '신혼집 인테리어 분투기 · 2화', tag: ST, pre: 't2_', narr, turn: 5, cuts: [
  {gap: 4, say: 'k_eolma', sfx: [['m_vine', 26, 0.5]], render: (lf, f) => <Panel bg="#E3DDF2" f={f} lf={lf}>
    <P who={SELLER} body="BlazerBlackTee" face="Cheeky" x={-10} y={300} w={560} bob={2} f={lf} />
    <P who={WIFE} body="Sweater" face="Concerned" x={520} y={420} w={420} flip />
    <Bubble text={'벽지요? 넉넉~히\n350은 잡아야죠!'} x={300} y={80} f={lf} at={6} size={54} />
    <Stamp text="350?!" x={620} y={300} lf={lf} at={26} size={110} rot={10} /></Panel>},
  {gap: 4, say: 'm_bruh', render: (lf, f) => <Panel bg="#E3DDF2" f={f} lf={lf}>
    <P who={SELLER} body="BlazerBlackTee" face="SmileLol" x={-10} y={300} w={560} bob={3} f={lf} />
    <P who={WIFE} body="Sweater" face="Contempt" x={520} y={420} w={420} flip />
    <Bubble text={'원래~ 다~\n그렇게 해요~'} x={330} y={90} f={lf} at={6} size={56} />
    <Stamp text="(근거 없음)" x={560} y={330} lf={lf} at={30} size={56} rot={-6} color="#495057" /></Panel>},
  {gap: 4, say: 'm_disappoint', sfx: [['sad', 30, 0.4]], render: (lf, f) => <Panel bg="#FFE1C4" f={f} lf={lf}>
    <P who={HUS} body="Hoodie" face="Smile" x={40} y={330 + Math.round(Math.abs(Math.sin(lf / 4)) * 26)} w={520} />
    <P who={WIFE} body="Sweater" face="Angry" x={500} y={350} w={480} flip />
    <Bubble text="아… 네네… 그렇죠…" x={40} y={110} f={lf} at={6} size={48} />
    <Bubble text="(이 인간이…)" x={580} y={250} f={lf} at={30} size={44} tail="r" />
    <Stamp text="끄덕끄덕" x={90} y={250} lf={lf} at={14} size={64} rot={-10} color="#1971C2" /></Panel>},
  {gap: 6, say: 'k_manghaetda', sfx: [['tapestop', 20, 0.4]], render: (lf, f) => <Panel bg="#DDE7F0" f={f} lf={lf}>
    <Duo wife="Tired" hus="Tired" lf={lf} bob={1} />
    <svg width={1020} height={900} style={{position: 'absolute'}}><path d="M120 250 C 300 180, 520 320, 900 220" fill="none" stroke="#F2C200" strokeWidth={26} strokeLinecap="round" /><path d="M120 250 C 300 180, 520 320, 900 220" fill="none" stroke="#1c1c1c" strokeWidth={3} strokeDasharray="4 22" /></svg>
    <Bubble text={'천장은…\n어떻게 재?'} x={60} y={60} f={lf} at={8} size={52} />
    <Stamp text="30분 뒤 포기" x={470} y={90} lf={lf} at={34} size={70} rot={6} /></Panel>},
  {gap: 4, tag: EX, sfx: [['tok', 14, 0.4]], render: (lf, f) => <Panel bg="#F3EFE6" f={f} lf={lf}>
    <ProofCut a={{img: 'tut/cad/02.jpg', s: 2.5, mark: [197, 171, 218, 50], kind: 'box'}} lf={lf} wife="Driven" hus="Calm" say="우리 평형 도면 열기" sayAt={20} /></Panel>},
  {gap: 5, tag: EX, say: 'k_ige_doene', sfx: [['tada', 2, 0.45]], render: (lf, f) => <Panel bg="#F3EFE6" f={f} lf={lf}>
    <ProofCut a={{img: 'tut/cad/05.jpg', s: 2.5}} zoom={0.52} dy={-250} lf={lf} wife="SmileBig" hus="SmileTeeth" say="어? 우리 집이네?!" sayAt={10} /></Panel>},
  {gap: 5, tag: EX, say: 'm_wow', sfx: [['mk1', 14, 0.5]], render: (lf, f) => <Panel bg="#F3EFE6" f={f} lf={lf}>
    <ProofCut a={{img: 'tut/cad2/08.jpg', s: 2.5, mark: [8, 52, 330, 50], kind: 'box'}} lf={lf} wife="SmileTeeth" hus="SmileBig" say="124곳이 한 번에?!" sayAt={22} /></Panel>},
  {gap: 5, tag: EX, say: 'k_heok', sfx: [['mk2', 14, 0.5]], render: (lf, f) => <Panel bg="#F3EFE6" f={f} lf={lf}>
    <ProofCut a={{img: 'tut/cad2/11.jpg', s: 2.5, mark: [366, 510, 58, 24], kind: 'box'}} zoom={0.93} dy={-48} lf={lf} wife="Driven" hus="SmileTeeth" say="도배 232㎡!" sayAt={18} /></Panel>},
  {gap: 5, tag: EX, sfx: [['mk3', 16, 0.5]], render: (lf, f) => <Panel bg="#F3EFE6" f={f} lf={lf}>
    <ProofCut a={{img: 'tut/cad2/11.jpg', s: 2.5, mark: [10, 533, 346, 22], kind: 'box'}} zoom={0.93} dy={-48} lf={lf} wife="Cheeky" hus="Smile" say="창문까지 뺐어…" sayAt={24} /></Panel>},
  {gap: 8, say: 'm_lotofdamage', accent: true, tag: '업체 350은 이야기용 예시 · 232㎡는 집지니 화면(예시 평형)', sfx: [['drumroll', 3, 0.4], ['thud', 34, 0.65]], render: (lf, f) => <Panel bg={INK} f={f} lf={lf}>
    <div style={{position: 'absolute', left: 50, top: 60, fontSize: 52, fontWeight: 700, color: '#adb5bd'}}>업체가 부른 벽지</div>
    <div style={{position: 'absolute', left: 50, top: 130, fontSize: 120, fontWeight: 700, color: '#868e96', textDecoration: lf > 22 ? 'line-through' : 'none', textDecorationColor: '#E03131'}}>350㎡</div>
    {lf >= 34 && <><div style={{position: 'absolute', left: 50, top: 300, fontSize: 52, fontWeight: 700, color: '#fff'}}>집지니 물량표</div>
      <div style={{position: 'absolute', left: 46, top: 360, fontSize: 190, fontWeight: 700, color: YEL, letterSpacing: -8, lineHeight: 1.1, transform: `scale(${punchZ(lf - 34, 1.08)})`, transformOrigin: 'left center'}}>232<span style={{fontSize: 90}}>㎡</span></div></>}
    {lf >= 52 && <Stamp text="118㎡ 차이" x={470} y={640} lf={lf} at={52} size={96} rot={-6} color="#FF6B6B" />}
    <P who={WIFE} body="Sweater" face="LoveGrinTeeth" x={610} y={150} w={400} bob={3} f={lf} /></Panel>},
  {gap: 5, tag: EX, say: 'k_gabojago', sfx: [['paper', 8, 0.5]], render: (lf, f) => <Panel bg="#F3EFE6" f={f} lf={lf}>
    <ProofCut a={{img: 'tut/cad2/12.jpg', s: 2.5, mark: [16, 448, 150, 30], kind: 'box'}} dy={44} lf={lf} wife="Cheeky" hus="SmileBig" say="이거 보시죠, 사장님" sayAt={16} /></Panel>},
  {gap: 6, say: 'm_huh', sfx: [['scratch', 4, 0.45], ['m_oof', 40, 0.6]], render: (lf, f) => <Panel bg="#E3DDF2" f={f} lf={lf}>
    <P who={SELLER} body="BlazerBlackTee" face="ConcernedFear" x={220} y={300} w={600} bob={1} f={lf} />
    <Bubble text={'어… 이건…\n어디서 나셨…?'} x={80} y={70} f={lf} at={10} size={54} />
    <Stamp text="동공 지진" x={560} y={250} lf={lf} at={24} size={84} rot={8} />
    <Stamp text="(사장님 로그아웃)" x={300} y={770} lf={lf} at={44} size={50} rot={-3} color="#495057" /></Panel>},
  {gap: 6, say: 'k_kkalkkeum', tag: '고객 여정을 재구성한 이야기 · 공사 결과는 이야기용 예시', sfx: [['applause', 20, 0.4]], render: (lf, f) => <Panel bg="#FBEBD0" f={f} lf={lf}><Burst c1="#FBEBD0" c2="#FFE08A" />
    <Duo wife="SmileBig" hus="SmileBig" lf={lf} bob={4} />
    <Bubble text={'232㎡ 주문,\n도배 끝!'} x={300} y={80} f={lf} at={8} size={58} shout />
    <Stamp text="깔끔" x={90} y={250} lf={lf} at={26} size={110} rot={-12} color="#2F9E44" /></Panel>},
  {gap: 10, say: 'm_yesmilord', sfx: [['cheer', 18, 0.35]], render: (lf, f) => <Panel bg="#FFE1C4" f={f} lf={lf}>
    <P who={WIFE} body="Sweater" face="Cheeky" x={250} y={330} w={560} bob={3} f={lf} />
    <Bubble text={'넉넉히요?\n몇 제곱미터요?'} x={260} y={70} f={lf} at={6} size={60} shout /></Panel>},
]};
