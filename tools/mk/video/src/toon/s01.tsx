// 본편 1화 「집 계약한 날, 통장이 비명을 질렀다」 — 연속극의 시작
// 틀: ../Toon.tsx (끝 화면 큰 로고·jipjini.com 포함). 조사: mk/research/2026-11-28-스토리보드-짜는-법.md, mk/research/2026-11-28-효과-쓰는-법.md
// 기획: 12월 연속극 60편(셀인 카페 → 발품 → 셀프 포기 → 집지니 → 계약 → 시공 → 입주). 인물마다 다른 목소리, 병맛·대환장 개그.
// 스토리보드: ①계약한 날(감격) ②집주인! ③집이 27살 ④「천만 원이면 되겠지」 ⑤통장의 비명 ⑥통장 등판(병맛) ⑦집지니 검색 ⑧증거: 턴키 추정 4,001만 원
//  ⑨남편 경악 ⑩엄마 등판 ⑪복선(아는 사람이 제일 무섭다) ⑫다음 화 예고(셀인 카페)
// 숫자 근거: 4,001만 원은 사이트 실제 화면의 「턴키 업체에 맡기면 (추정)」(래미안위브 111A 예시). 인물·대사·통장은 꾸민 이야기.
import React from 'react';
import {Ep, ProofCut, Duo, Stamp} from '../Toon';
import {Panel, P, Bubble, Burst, WIFE, HUS, MOM, LINE, PW} from '../ToonKit';
import narr from './s01_narr.json';

const EX = '집지니 실제 화면 · 래미안위브 111A 예시 · 턴키 금액은 추정';
const ST = '고객 여정을 재구성한 이야기 · 인물과 대사는 이야기용 예시';
// 통장(병맛 인물): 얼굴 달린 통장
const Bank: React.FC<{lf: number}> = ({lf}) => <svg width={PW} height={900} style={{position: 'absolute'}}>
  <g transform={`translate(${300 + Math.sin(lf / 2) * 6},${250 + Math.cos(lf / 3) * 5}) rotate(-6)`}>
    <rect x={0} y={0} width={420} height={300} rx={14} fill="#CFE8D5" stroke={LINE} strokeWidth={8} />
    <rect x={0} y={0} width={420} height={70} rx={14} fill="#2F9E44" stroke={LINE} strokeWidth={8} />
    <text x={26} y={50} fontSize={38} fontWeight={700} fill="#fff" fontFamily="P">우리 통장</text>
    <circle cx={140} cy={160} r={16} fill={LINE} /><circle cx={280} cy={160} r={16} fill={LINE} />
    <path d="M120 120 l40 14 M300 120 l-40 14" stroke={LINE} strokeWidth={7} strokeLinecap="round" />
    <ellipse cx={210} cy={235} rx={46} ry={lf % 8 < 4 ? 30 : 20} fill="#7a1f1f" stroke={LINE} strokeWidth={6} />
    <path d="M118 185 q-8 26 0 44 M300 185 q8 26 0 44" stroke="#4DABF7" strokeWidth={10} strokeLinecap="round" fill="none" />
  </g></svg>;
export const s01: Ep = {id: 's01', series: '신혼집 인테리어 분투기 · 제1화', tag: ST, pre: 's01_', narr, turn: 7, next: '셀인 카페에 가입했다.\n근데 다들 외계어를 쓴다', cuts: [
  {gap: 4, sfx: [['applause', 8, 0.14]], render: (lf, f) => <Panel bg="#FBEBD0" f={f} lf={lf}><Burst c1="#FBEBD0" c2="#FFE08A" />
    <Duo wife="SmileBig" hus="SmileBig" lf={lf} bob={4} />
    <Stamp text="내 집 마련!" x={250} y={80} lf={lf} at={8} size={104} rot={-5} color="#2F9E44" /></Panel>},
  {gap: 6, render: (lf, f) => <Panel bg="#FFE1C4" f={f} lf={lf}>
    <P who={HUS} body="Hoodie" face="SmileLol" x={230} y={330 - Math.round(Math.abs(Math.sin(lf / 3)) * 30)} w={580} />
    <Bubble text={'우리 이제\n집주인이야!'} x={300} y={60} f={lf} at={2} size={64} shout /></Panel>},
  {gap: 5, say: 'm_ehhh', sfx: [['sad', 30, 0.35]], render: (lf, f) => <Panel bg="#D9D4C7" f={f} lf={lf}>
    <svg width={PW} height={900} style={{position: 'absolute'}}><rect x={90} y={120} width={380} height={520} fill="#EDE8DC" stroke={LINE} strokeWidth={8} />
      {[0, 1, 2, 3].map((r) => [0, 1, 2].map((c) => <rect key={r + '-' + c} x={120 + c * 110} y={150 + r * 115} width={80} height={85} fill={(r + c) % 3 ? '#B8C7D6' : '#8FA3B8'} stroke={LINE} strokeWidth={5} />))}
      <path d="M150 640 l40 -90 l-30 -60 l50 -110" stroke={LINE} strokeWidth={5} fill="none" /><path d="M400 640 l-30 -70 l20 -50" stroke={LINE} strokeWidth={5} fill="none" /></svg>
    <P who={WIFE} body="Sweater" face="Concerned" x={500} y={400} w={460} flip />
    <Stamp text="1999년생" x={110} y={40} lf={lf} at={10} size={78} rot={-6} color="#495057" />
    <Stamp text="(27살)" x={560} y={250} lf={lf} at={34} size={70} rot={8} /></Panel>},
  {gap: 5, sfx: [['m_hehe', 70, 0.45]], render: (lf, f) => <Panel bg="#FFE1C4" f={f} lf={lf}>
    <Duo wife="Suspicious" hus="SmileBig" lf={lf} />
    <Bubble text={'한 천만 원이면\n되겠지?'} x={430} y={80} f={lf} at={6} size={56} tail="r" />
    <Stamp text="(희망 사항)" x={80} y={250} lf={lf} at={40} size={60} rot={-8} color="#E03131" /></Panel>},
  {gap: 3, sfx: [['timp', 4, 0.22], ['m_gah', 72, 0.5]], render: (lf, f) => <Panel bg="#1B2238" f={f} lf={lf}>
    <Bank lf={lf} />
    <Stamp text="끼야아아악" x={170} y={640} lf={lf} at={66} size={110} rot={-4} color="#FF6B6B" /></Panel>},
  {gap: 6, say: 'm_oof', render: (lf, f) => <Panel bg="#1B2238" f={f} lf={lf}>
    <Bank lf={lf} />
    <Bubble text={'저… 잔고가…\n얼마 안 남았는데요…'} x={120} y={600} f={lf} at={4} size={52} />
    <Stamp text="잔고: 눈물" x={560} y={90} lf={lf} at={36} size={64} rot={8} color="#74C0FC" /></Panel>},
  {gap: 4, tag: EX, sfx: [['key3', 4, 0.3], ['key3', 12, 0.3], ['key3', 20, 0.3]], render: (lf, f) => <Panel bg="#F3EFE6" f={f} lf={lf}>
    <ProofCut a={{img: 'tut/cost/05.jpg', s: 2.5, mark: [27, 448, 378, 50], kind: 'box'}} dy={-18} lf={lf} wife="Concerned" hus="Smile" say="설마 사천은 아니겠지" sayAt={30} /></Panel>},
  {gap: 6, tag: EX, say: 'k_heok', sfx: [['thud', 14, 0.6]], render: (lf, f) => <Panel bg="#F3EFE6" f={f} lf={lf}>
    <ProofCut a={{img: 'tut/cost/09.jpg', s: 2.5, mark: [338, 168, 94, 26], kind: 'hl'}} dy={-146} lf={lf} wife="ConcernedFear" hus="Calm" /></Panel>},
  {gap: 5, say: 'm_lotofdamage', render: (lf, f) => <Panel bg="#FFD8D8" f={f} lf={lf}>
    <P who={HUS} body="Hoodie" face="ConcernedFear" x={230} y={330} w={580} bob={6} f={lf} />
    <Stamp text="사천?!" x={110} y={60} lf={lf} at={2} size={170} rot={-8} />
    <Stamp text="(천만 원 어디 갔어)" x={300} y={770} lf={lf} at={30} size={50} rot={3} color="#495057" /></Panel>},
  {gap: 5, say: 'k_aigo', sfx: [['ding', 2, 0.4]], render: (lf, f) => <Panel bg="#E3DDF2" f={f} lf={lf}>
    <P who={MOM} body="FurJacket" face="Serious" x={-20} y={300} w={580} bob={2} f={lf} />
    <P who={WIFE} body="Sweater" face="Tired" x={540} y={430} w={400} flip />
    <Bubble text={'아는 사람한테\n맡기라니까!'} x={330} y={70} f={lf} at={6} size={56} />
    <Stamp text="엄마 등판" x={560} y={300} lf={lf} at={4} size={64} rot={8} color="#7048E8" /></Panel>},
  {gap: 6, sfx: [['timp', 20, 0.4]], render: (lf, f) => <Panel bg="#243353" f={f} lf={lf}>
    <P who={WIFE} body="Sweater" face="Solemn" x={250} y={340} w={540} />
    <Stamp text="(복선)" x={640} y={120} lf={lf} at={26} size={70} rot={8} color="#FFD43B" /></Panel>},
  {gap: 10, say: 'k_gabojago', render: (lf, f) => <Panel bg="#FFE1C4" f={f} lf={lf}><Burst c1="#FFE1C4" c2="#FFD27A" />
    <P who={HUS} body="Hoodie" face="SmileTeeth" x={230} y={330} w={580} bob={4} f={lf} />
    <Bubble text={'셀인 카페라는\n데가 있대!'} x={300} y={60} f={lf} at={4} size={62} shout /></Panel>},
]};
