// 체리몰딩 대소동 제3화 「추가금 1,200의 진짜 범인」 — 구조 틀: 오해형(실장님이 범인인 줄 → 잠입 → 일이 커짐 → 범인은 어머님 주문서 → 민망한 가족회의)
// 조사: mk/research/2026-11-28-스토리보드-짜는-법.md, mk/research/2026-11-28-효과-쓰는-법.md · 밈은 mk/trends.json 에서만
// 스토리보드: mk/storyboard/sh3.md · 반전②: 추가금은 어머님이 몰래 넣은 주문(체리몰딩·자개장 자리·꽃무늬 벽지). 4화 복선: 「블루투스캥」
// 밈: 실화? · 체리몰딩 · 블루투스캥 · 소파 당첨. 밈 소리 셋(대사 끝, 0.35). 배경음 sneaky → gossip.
import React from 'react';
import {Ep, Duo, Stamp} from '../Toon';
import {Panel, P, Bubble, Burst, WIFE, HUS} from '../ToonKit';
import {MIL, MIL_CLOTH, SJ, SJ_CLOTH, SERIES, TAG, MoldingWall, Tally, Board} from './shKit';
import narr from './sh3_narr.json';

const D = (k: number) => (narr as Record<string, {dur: number}>)[String(k)].dur;
const Mom: React.FC<{face: string; x: number; y: number; w: number; flip?: boolean; lf: number}> = ({face, x, y, w, flip, lf}) =>
  <P who={MIL} body="FurJacket" face={face} x={x} y={y} w={w} flip={flip} bob={3} f={lf} cloth={MIL_CLOTH} />;
const Sj: React.FC<{face: string; x: number; y: number; w: number; flip?: boolean; lf: number}> = ({face, x, y, w, flip, lf}) =>
  <P who={SJ} body="PoloSweater" face={face} x={x} y={y} w={w} flip={flip} bob={3} f={lf} cloth={SJ_CLOTH} />;
// 모자·마스크 쓴 새댁(잠입)
const Spy: React.FC<{lf: number; x: number; y: number; w: number}> = ({lf, x, y, w}) => <>
  <P who={WIFE} body="Sweater" face="Suspicious" x={x} y={y} w={w} bob={1} f={lf} />
  <div style={{position: 'absolute', left: x + w * 0.27, top: y + w * 0.02, width: w * 0.5, height: w * 0.17, background: '#343A40', border: '7px solid #1c1c1c', borderRadius: '50% 50% 10px 10px'}} />
  <div style={{position: 'absolute', left: x + w * 0.33, top: y + w * 0.42, width: w * 0.36, height: w * 0.17, background: '#F8F9FA', border: '6px solid #1c1c1c', borderRadius: 18}} /></>;

export const sh3: Ep = {id: 'sh3', series: SERIES(3), tag: TAG, pre: 'sh3_', narr, turn: 10, bgm: ['sneaky', 'gossip'], next: '어머님 통장에서\n나간 돈', cuts: [
  // ① 직접 보러 간다
  {gap: 8, render: (lf, f) => <Panel bg="#2B3556" f={f} lf={lf} scene="night">
    <P who={WIFE} body="Sweater" face="Driven" x={260} y={300} w={520} bob={3} f={lf} />
    <Stamp text="탐정 모드" x={200} y={90} lf={lf} at={10} size={120} rot={-5} color="#FFD43B" /></Panel>},
  // ② 잠입(모자·마스크)
  {gap: 10, render: (lf, f) => <Panel bg="#2B3556" f={f} lf={lf} scene="site">
    <div style={{position: 'absolute', inset: 0, background: 'rgba(20,24,48,.55)'}} />
    <Spy lf={lf} x={300 + Math.sin(lf / 4) * 20} y={320} w={440} />
    <Stamp text="잠입" x={80} y={90} lf={lf} at={8} size={140} rot={-6} color="#74C0FC" /></Panel>},
  // ③ 벽은 멀쩡
  {gap: 10, render: (lf, f) => <Panel bg="#F1EDE4" f={f} lf={lf}>
    <div style={{position: 'absolute', left: 140, top: 60, width: 740, height: 560, background: '#F7F5F0', border: '8px solid #1c1c1c'}} />
    <Stamp text="멀쩡" x={330} y={220} lf={lf} at={6} size={160} rot={-4} color="#2F9E44" />
    <Stamp text="(너무 멀쩡)" x={520} y={430} lf={lf} at={26} size={64} rot={5} color="#3d382f" />
    <Spy lf={lf} x={30} y={600} w={260} /></Panel>},
  // ④ 못 보던 것
  {gap: 10, render: (lf, f) => <Panel bg="#F7F5F0" f={f} lf={lf} fx="dots">
    <MoldingWall lf={lf} on at={14} />
    <Stamp text="…?" x={420} y={300} lf={lf} at={4} size={160} rot={0} /></Panel>},
  // ⑤ 체리몰딩 실화? 대사 끝에 「실화」
  {gap: 28, sfx: [['k_silhwa', D(5) + 1, 0.35]], render: (lf, f) => <Panel bg="#F7F5F0" f={f} lf={lf} quake={8}>
    <MoldingWall lf={lf} on />
    <Stamp text="체리몰딩" x={180} y={250} lf={lf} at={4} size={140} rot={-6} color="#7B1E2B" />
    <Spy lf={lf} x={640} y={560} w={330} /></Panel>},
  // ⑥ 화이트 우드 → 체리 하우스
  {gap: 10, render: (lf, f) => <Panel bg="#FFE3E3" f={f} lf={lf}>
    <div style={{position: 'absolute', left: 50, top: 80, width: 420, height: 420, background: '#F7F5F0', border: '8px solid #1c1c1c', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 64, fontWeight: 700, textAlign: 'center', whiteSpace: 'pre-line'}}>화이트{'\n'}우드</div>
    <div style={{position: 'absolute', left: 550, top: 80, width: 420, height: 420, background: '#7B1E2B', border: '8px solid #1c1c1c', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 64, fontWeight: 700, color: '#fff', textAlign: 'center', whiteSpace: 'pre-line'}}>체리{'\n'}하우스</div>
    <Stamp text="→" x={440} y={220} lf={lf} at={6} size={130} rot={0} />
    <Stamp text="기대 / 현실" x={270} y={600} lf={lf} at={20} size={96} rot={-3} /></Panel>},
  // ⑦ 실장님: 어머님이 꼭 넣으라고
  {gap: 10, render: (lf, f) => <Panel bg="#FFF3BF" f={f} lf={lf} scene="site">
    <Sj face="SmileLol" x={280} y={300} w={500} lf={lf} />
    <Bubble text="어머님이 꼭…" x={70} y={70} f={lf} at={6} size={72} /></Panel>},
  // ⑧ 자개장 자리·꽃무늬 벽지
  {gap: 10, render: (lf, f) => <Panel bg="#FFF3BF" f={f} lf={lf}>
    <Sj face="Cheeky" x={30} y={380} w={420} lf={lf} />
    <div style={{position: 'absolute', left: 500, top: 80, width: 440, height: 600, background: 'repeating-radial-gradient(circle at 30px 30px, #F783AC 0 14px, #FFF0F6 15px 60px)', border: '8px solid #1c1c1c'}} />
    <Stamp text="꽃무늬" x={560} y={300} lf={lf} at={14} size={110} rot={-6} />
    <Stamp text="+자개장 자리" x={40} y={120} lf={lf} at={26} size={80} rot={-4} color="#7048E8" /></Panel>},
  // ⑨ 몰딩 450 + 자개장 380 + 벽지 370
  {gap: 10, render: (lf, f) => <Panel bg="#F3EFE6" f={f} lf={lf}>
    <Tally lf={lf} items={[['몰딩', 450], ['자개장 자리', 380], ['꽃무늬 벽지', 370]]} x={260} y={90} step={14} />
    <P who={WIFE} body="Sweater" face="Driven" x={20} y={640} w={250} bob={2} f={lf} /></Panel>},
  // ⑩ 전환: 추가금 = 어머님 주문서. 대사 끝에 「말도 안 돼」
  {gap: 30, sfx: [['k_maldoandwae', D(10) + 1, 0.35]], render: (lf, f) => <Panel bg="#FFD8D8" f={f} lf={lf} fx="rays"><Burst c1="#FFD8D8" c2="#FFB3B3" />
    <div style={{position: 'absolute', left: 230, top: 90, width: 560, background: '#FBFAF6', border: '7px solid #1c1c1c', padding: '20px 30px', transform: 'rotate(-3deg)'}}>
      <div style={{fontSize: 52, fontWeight: 700, textAlign: 'center', borderBottom: '4px solid #1c1c1c', paddingBottom: 10}}>주 문 서</div>
      {['체리몰딩', '자개장 자리', '꽃무늬 벽지'].map((t) => <div key={t} style={{fontSize: 44, fontWeight: 600, padding: '10px 0'}}>☑ {t}</div>)}
      <div style={{fontSize: 40, fontWeight: 700, textAlign: 'right', color: '#C2255C'}}>주문인: 어머님</div></div>
    <Stamp text="범인 2" x={60} y={600} lf={lf} at={16} size={140} rot={-6} /></Panel>},
  // ⑪ 가족회의, 공기 얼음
  {gap: 10, render: (lf, f) => <Panel bg="#2B3556" f={f} lf={lf} scene="night">
    <P who={WIFE} body="Sweater" face="Serious" x={20} y={420} w={330} bob={1} f={lf} />
    <Mom face="Serious" x={360} y={360} w={330} lf={lf} />
    <P who={HUS} body="Hoodie" face="ConcernedFear" x={690} y={430} w={320} flip bob={1} f={lf} />
    <Stamp text="가족회의" x={300} y={90} lf={lf} at={8} size={110} rot={-3} color="#fff" /></Panel>},
  // ⑫ 몰딩은 집의 품격
  {gap: 10, render: (lf, f) => <Panel bg="#FFE3EC" f={f} lf={lf} fx="dots">
    <Mom face="Angry" x={260} y={300} w={520} lf={lf} />
    <Stamp text="집의 품격" x={180} y={80} lf={lf} at={8} size={130} rot={-5} color="#7B1E2B" /></Panel>},
  // ⑬ 저희 집이에요
  {gap: 10, render: (lf, f) => <Panel bg="#E7F5FF" f={f} lf={lf} fx="rays">
    <P who={WIFE} body="Sweater" face="Driven" x={260} y={300} w={520} bob={3} f={lf} />
    <Bubble text="저희가 정할게요" x={150} y={70} f={lf} at={20} size={76} shout /></Panel>},
  // ⑭ 블루투스캥
  {gap: 10, render: (lf, f) => <Panel bg="#EDE7F6" f={f} lf={lf}>
    <Mom face="Cheeky" x={30} y={360} w={440} lf={lf} />
    <svg width={300} height={300} style={{position: 'absolute', left: 600, top: 120}}><rect width={300} height={300} rx={60} fill="#1971C2" stroke="#1c1c1c" strokeWidth={8} /><path d="M110 90 L190 160 L150 200 V70 L190 110 L110 180" fill="none" stroke="#fff" strokeWidth={18} strokeLinejoin="round" /></svg>
    <Stamp text="블루투스캥" x={500} y={470} lf={lf} at={16} size={96} rot={-4} color="#1971C2" /></Panel>},
  // ⑮ 남편은 통장 편
  {gap: 10, render: (lf, f) => <Panel bg="#E3F4E1" f={f} lf={lf}>
    <P who={HUS} body="Hoodie" face="Tired" x={300} y={330} w={460} bob={1} f={lf} />
    <svg width={260} height={190} style={{position: 'absolute', left: 60, top: 100}}><rect width={260} height={190} rx={14} fill="#CFE8D5" stroke="#1c1c1c" strokeWidth={8} /><rect width={260} height={50} rx={14} fill="#2F9E44" stroke="#1c1c1c" strokeWidth={8} /></svg>
    <Stamp text="통장 편" x={420} y={120} lf={lf} at={14} size={120} rot={-4} color="#2F9E44" /></Panel>},
  // ⑯ 소파 당첨. 대사 끝에 「아이고」
  {gap: 28, sfx: [['k_aigo', D(16) + 1, 0.35]], render: (lf, f) => <Panel bg="#2B3556" f={f} lf={lf} scene="night">
    <div style={{position: 'absolute', left: 120, top: 520, width: 780, height: 220, background: '#8DB9DD', border: '8px solid #1c1c1c', borderRadius: 40}} />
    <P who={HUS} body="Hoodie" face="Tired" x={360} y={300} w={300} bob={1} f={lf} />
    <Stamp text="소파 당첨" x={250} y={90} lf={lf} at={10} size={130} rot={-5} color="#FFD43B" /></Panel>},
  // ⑰ 왜 하필 블루투스캥?
  {gap: 10, render: (lf, f) => <Panel bg="#F3F0FF" f={f} lf={lf}>
    <P who={WIFE} body="Sweater" face="Suspicious" x={260} y={320} w={500} bob={2} f={lf} />
    <Stamp text="블루투스캥?" x={150} y={90} lf={lf} at={8} size={120} rot={-4} color="#1971C2" /></Panel>},
  // ⑱ 끝: 그 한마디의 이유
  {gap: 12, accent: true, render: (lf, f) => <Panel bg="#1B2238" f={f} lf={lf}>
    <Mom face="Solemn" x={300} y={300} w={440} lf={lf} />
    <Stamp text="다 이유가 있었다" x={130} y={90} lf={lf} at={16} size={100} rot={-3} color="#FFD43B" /></Panel>},
]};
