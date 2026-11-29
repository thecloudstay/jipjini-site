// 체리몰딩 대소동 제5화(끝) 「딸깍 한 번에 우리 집 숫자가 나왔다」 — 구조 틀: 대결형(견적서 1줄 對 우리 집 숫자 → 1회전 도면 → 2회전 물량 → 뒤집기: 두 번 든 몰딩 → 판정: 모두 이김)
// 조사: mk/research/2026-11-28-스토리보드-짜는-법.md, mk/research/2026-11-28-효과-쓰는-법.md · 밈은 mk/trends.json 에서만
// 스토리보드: mk/storyboard/sh5.md · 증거 컷은 집지니 실제 화면(public/tut/cad2 — 예시 평면: 공간 17곳·실내 75.5㎡·도배 232㎡·작업지시 124건)
// 밈: 딸깍 · 아자스. 밈 소리 셋(대사 끝, 0.35). 배경음 talk → win. 집지니 기능: 평면도 다시 그리기 · 물량 · 작업지시서 · 공정별 비교 · 고객 페이지
import React from 'react';
import {Ep, Duo, Stamp, ProofCut} from '../Toon';
import {Panel, P, Bubble, Burst, WIFE, HUS, GUIDE} from '../ToonKit';
import {MIL, MIL_CLOTH, SJ, SJ_CLOTH, GUIDE_CLOTH, SERIES, TAG, Paper, Compare, Board} from './shKit';
import narr from './sh5_narr.json';

const D = (k: number) => (narr as Record<string, {dur: number}>)[String(k)].dur;
const EX = '집지니 실제 화면 · 예시 평면';
const Mom: React.FC<{face: string; x: number; y: number; w: number; flip?: boolean; lf: number}> = ({face, x, y, w, flip, lf}) =>
  <P who={MIL} body="FurJacket" face={face} x={x} y={y} w={w} flip={flip} bob={3} f={lf} cloth={MIL_CLOTH} />;
const Sj: React.FC<{face: string; x: number; y: number; w: number; flip?: boolean; lf: number}> = ({face, x, y, w, flip, lf}) =>
  <P who={SJ} body="PoloSweater" face={face} x={x} y={y} w={w} flip={flip} bob={3} f={lf} cloth={SJ_CLOTH} />;
const Codi: React.FC<{face: string; x: number; y: number; w: number; flip?: boolean; lf: number}> = ({face, x, y, w, flip, lf}) =>
  <P who={GUIDE} body="ButtonShirt" face={face} x={x} y={y} w={w} flip={flip} bob={2} f={lf} cloth={GUIDE_CLOTH} />;
// 고객 페이지(진행 단계) — 실제 화면이 아닌 설명 그림이라 「그림 설명」 표기
const Steps: React.FC<{lf: number}> = ({lf}) => <div style={{position: 'absolute', left: 470, top: 70, width: 500, background: '#fff', border: '8px solid #1c1c1c', borderRadius: 36, padding: '26px 28px'}}>
  <div style={{fontSize: 36, fontWeight: 700, borderBottom: '4px solid #1c1c1c', paddingBottom: 10}}>우리 집 공사 진행</div>
  {['철거', '설비·전기', '목공', '도배', '바닥'].map((t, i) => <div key={t} style={{display: 'flex', alignItems: 'center', gap: 16, fontSize: 38, fontWeight: 600, padding: '12px 0'}}>
    <span style={{width: 34, height: 34, borderRadius: '50%', background: i < 2 || (i === 2 && lf > 30) ? '#1F5E2E' : '#DCDFD8', border: '4px solid #1c1c1c'}} />{t}</div>)}
  <div style={{fontSize: 22, color: '#7A3E00', textAlign: 'right'}}>그림 설명</div></div>;

export const sh5: Ep = {id: 'sh5', series: SERIES(5), tag: TAG, pre: 'sh5_', narr, turn: 8, bgm: ['talk', 'win'], next: '우리 집 숫자도\n딸깍 한 번이면', cuts: [
  // ① 대결 화면: 견적서 1줄 對 우리 집 숫자
  {gap: 8, render: (lf, f) => <Panel bg="#F3EFE6" f={f} lf={lf}>
    <div style={{position: 'absolute', left: 0, top: 0, width: 505, height: 900, background: '#FFE3E3'}} /><div style={{position: 'absolute', left: 505, top: 0, width: 10, height: 900, background: '#1c1c1c'}} />
    <Paper x={40} y={140} rows={[['인테리어 일식', '2,000만']]} w={420} rot={-4} lf={lf} />
    <div style={{position: 'absolute', left: 560, top: 120, width: 420}}>{Array.from({length: 9}, (_, i) => lf >= i * 2 && <div key={i} style={{height: 30, margin: '10px 0', width: `${60 + ((i * 37) % 40)}%`, background: i % 3 ? '#C3E6CB' : '#1F5E2E', borderRadius: 6}} />)}</div>
    <Stamp text="對" x={430} y={330} lf={lf} at={8} size={190} rot={0} />
    <Stamp text="1줄" x={140} y={600} lf={lf} at={14} size={110} rot={-6} /><Stamp text="수백 줄" x={600} y={600} lf={lf} at={20} size={100} rot={5} color="#2F9E44" /></Panel>},
  // ② 친구 한마디
  {gap: 10, render: (lf, f) => <Panel bg="#E3F4E1" f={f} lf={lf} scene="cafe">
    <P who={WIFE} body="Sweater" face="Driven" x={260} y={320} w={500} bob={3} f={lf} />
    <Bubble text={'싸우지 말고\n숫자부터!'} x={90} y={130} f={lf} at={8} size={70} shout /></Panel>},
  // ③ 평면도 → 집지니가 다시 그림(실제 화면)
  {gap: 10, tag: EX, render: (lf, f) => <Panel bg="#F3EFE6" f={f} lf={lf}>
    <ProofCut a={{img: 'tut/cad2/03.jpg', s: 1, mark: [935, 475, 110, 62], kind: 'circle'}} lf={lf} wife="SmileBig" hus="SmileBig" /></Panel>},
  // ④ 공간 17곳 · 실내 75.5㎡(실제 화면)
  {gap: 10, tag: EX, render: (lf, f) => <Panel bg="#F3EFE6" f={f} lf={lf}>
    <ProofCut a={{img: 'tut/cad2/03.jpg', s: 1, mark: [880, 1002, 165, 64], kind: 'box'}} lf={lf} wife="SmileBig" hus="SmileTeeth" say="75.5㎡!" sayAt={30} /></Panel>},
  // ⑤ 벽지 232㎡ 딸깍(실제 화면). 대사 끝에 「딸깍」 자리에 짧은 박수
  {gap: 28, tag: EX, sfx: [['clap_small', D(5) + 1, 0.35]], render: (lf, f) => <Panel bg="#F3EFE6" f={f} lf={lf}>
    <ProofCut a={{img: 'tut/cad2/10.jpg', s: 1, mark: [920, 1268, 135, 58], kind: 'hl'}} lf={lf} wife="SmileTeeth" hus="Smile" say="딸깍" sayAt={20} /></Panel>},
  // ⑥ 작업지시 124건(실제 화면)
  {gap: 10, tag: EX, render: (lf, f) => <Panel bg="#F3EFE6" f={f} lf={lf}>
    <ProofCut a={{img: 'tut/cad2/12.jpg', s: 1, mark: [212, 1126, 100, 58], kind: 'circle'}} lf={lf} wife="Smile" hus="SmileBig" /></Panel>},
  // ⑦ 코디: 공정별로 줄 세우기
  {gap: 10, render: (lf, f) => <Panel bg="#EAF6EE" f={f} lf={lf}>
    <Codi face="Explaining" x={30} y={360} w={440} lf={lf} />
    <div style={{position: 'absolute', left: 520, top: 90}}>{['철거', '설비', '목공·몰딩', '도배', '바닥'].map((t, i) => lf >= 6 + i * 5 && <div key={t} style={{width: 420, margin: '0 0 18px', padding: '14px 22px', background: '#fff', border: '6px solid #1c1c1c', borderRadius: 12, fontSize: 44, fontWeight: 700}}>{i + 1}. {t}</div>)}</div></Panel>},
  // ⑧ 전환: 몰딩이 두 번
  {gap: 10, render: (lf, f) => <Panel bg="#F3EFE6" f={f} lf={lf}>
    <Compare lf={lf} rows={[['철거', '포함', '—'], ['몰딩', '450만', '450만', true], ['자개장 자리', '380만', '—'], ['꽃무늬 벽지', '370만', '350만', true]]} />
    <Stamp text="두 번 냄!" x={250} y={640} lf={lf} at={44} size={120} rot={-4} />
    <Codi face="Serious" x={800} y={620} w={200} flip lf={lf} /></Panel>},
  // ⑨ 실장님 진땀. 대사 끝에 「어」
  {gap: 28, sfx: [['m_huh', D(9) + 1, 0.35]], render: (lf, f) => <Panel bg="#FFF3BF" f={f} lf={lf} fx="dots">
    <Sj face="ConcernedFear" x={260} y={300} w={520} lf={lf} />
    {[0, 1, 2].map((i) => <div key={i} style={{position: 'absolute', left: 300 + i * 190, top: 260 + ((lf * 3 + i * 40) % 120), width: 34, height: 50, borderRadius: '50% 50% 50% 50% / 60% 60% 40% 40%', background: '#A5D8FF', border: '4px solid #1c1c1c'}} />)}
    <Stamp text="착각…" x={130} y={90} lf={lf} at={18} size={120} rot={-5} color="#7048E8" /></Panel>},
  // ⑩ 숫자 앞에선 「원래 그래요」 안 통함
  {gap: 10, render: (lf, f) => <Panel bg="#E3F4E1" f={f} lf={lf} fx="rays">
    <div style={{position: 'absolute', left: 120, top: 110, width: 780, padding: '24px 0', background: '#fff', border: '8px solid #1c1c1c', borderRadius: 30, fontSize: 80, fontWeight: 700, textAlign: 'center'}}>원래 그래요~</div>
    {lf > 14 && <svg width={820} height={260} style={{position: 'absolute', left: 100, top: 80}}><path d="M20 20 L800 240 M800 20 L20 240" stroke="#E03131" strokeWidth={24} strokeLinecap="round" /></svg>}
    <P who={WIFE} body="Sweater" face="SmileTeeth" x={330} y={440} w={380} bob={3} f={lf} /></Panel>},
  // ⑪ 800만 원 돌려받음
  {gap: 10, render: (lf, f) => <Panel bg="#FFF9DB" f={f} lf={lf} fx="rays"><Burst c1="#FFF9DB" c2="#FFE8A3" />
    <Board text="+800만 원" x={210} y={80} w={600} size={120} bg="#1F5E2E" fg="#fff" />
    <Stamp text="(이야기용 예시)" x={330} y={290} lf={lf} at={18} size={44} rot={0} color="#7A3E00" />
    <Duo wife="SmileBig" hus="LoveGrinTeeth" lf={lf} bob={5} /></Panel>},
  // ⑫ 고객 페이지로 같이 보기
  {gap: 10, render: (lf, f) => <Panel bg="#EAF6EE" f={f} lf={lf}>
    <Codi face="Smile" x={20} y={420} w={380} lf={lf} />
    <Steps lf={lf} /></Panel>},
  // ⑬ 집지니 아자스. 대사 끝에 「오예」
  {gap: 28, sfx: [['k_oye', D(13) + 1, 0.35]], render: (lf, f) => <Panel bg="#FFE3EC" f={f} lf={lf} scene="room">
    <Mom face="SmileBig" x={260} y={300} w={520} lf={lf} />
    <Stamp text="아자스" x={300} y={80} lf={lf} at={10} size={140} rot={-5} color="#C2255C" />
    <Stamp text="단톡방 평화" x={560} y={250} lf={lf} at={30} size={60} rot={5} color="#2F9E44" /></Panel>},
  // ⑭ 체리몰딩은 안방에만 = 어머님 존
  {gap: 10, render: (lf, f) => <Panel bg="#F7F5F0" f={f} lf={lf}>
    <div style={{position: 'absolute', left: 60, top: 100, width: 420, height: 560, background: '#F7F5F0', border: '8px solid #1c1c1c', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 60, fontWeight: 700}}>거실</div>
    <div style={{position: 'absolute', left: 540, top: 100, width: 420, height: 560, background: '#F7F5F0', border: '22px solid #7B1E2B', boxSizing: 'border-box', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 60, fontWeight: 700}}>안방</div>
    <Stamp text="어머님 존" x={520} y={700} lf={lf} at={16} size={110} rot={-4} color="#7B1E2B" />
    <Stamp text="화이트 우드" x={70} y={700} lf={lf} at={8} size={70} rot={3} color="#2F9E44" /></Panel>},
  // ⑮ 자개장도 놓는다?
  {gap: 10, render: (lf, f) => <Panel bg="#FFF0F6" f={f} lf={lf}>
    <Mom face="Cheeky" x={30} y={360} w={440} lf={lf} />
    <div style={{position: 'absolute', left: 560, top: 140, width: 380, height: 500, background: '#2B1B12', border: '8px solid #1c1c1c', borderRadius: 10}}>
      {[0, 1, 2, 3].map((i) => <div key={i} style={{position: 'absolute', left: 40 + (i % 2) * 160, top: 60 + Math.floor(i / 2) * 200, width: 130, height: 150, borderRadius: '40% 60% 50% 50%', background: 'linear-gradient(135deg,#E6FCF5,#D0BFFF,#FFE3E3)', border: '4px solid #1c1c1c', opacity: 0.9}} />)}</div>
    <Stamp text="자개장?" x={540} y={680} lf={lf} at={14} size={90} rot={-4} color="#7048E8" /></Panel>},
  // ⑯ 딱 거기까지만요
  {gap: 10, render: (lf, f) => <Panel bg="#E7F5FF" f={f} lf={lf}>
    <P who={WIFE} body="Sweater" face="SmileLol" x={30} y={360} w={440} bob={3} f={lf} />
    <Mom face="SmileLol" x={560} y={360} w={440} flip lf={lf} />
    <Stamp text="협상 타결" x={280} y={90} lf={lf} at={14} size={120} rot={-4} color="#1971C2" /></Panel>},
  // ⑰ 판정: 모두 이김
  {gap: 10, render: (lf, f) => <Panel bg="#FFF9DB" f={f} lf={lf} fx="rays">
    <P who={WIFE} body="Sweater" face="SmileBig" x={10} y={420} w={340} bob={5} f={lf} />
    <Mom face="SmileBig" x={340} y={400} w={340} lf={lf} />
    <P who={HUS} body="Hoodie" face="LoveGrinTeeth" x={670} y={420} w={340} flip bob={5} f={lf + 4} />
    <Board text="판정: 전원 승리" x={130} y={70} w={760} size={96} bg="#1F5E2E" fg="#fff" />
    <Stamp text="+ 통장" x={680} y={260} lf={lf} at={26} size={80} rot={6} color="#2F9E44" /></Panel>},
  // ⑱ 끝: 견적서가 한 줄이면 집지니부터 딸깍
  {gap: 12, accent: true, render: (lf, f) => <Panel bg="#1F5E2E" f={f} lf={lf}>
    <Paper x={80} y={120} rows={[['인테리어 일식', '2,000만']]} w={420} rot={-5} lf={lf} />
    <Stamp text="한 줄이면?" x={560} y={150} lf={lf} at={8} size={90} rot={4} color="#FFD43B" />
    <Stamp text="집지니부터 딸깍" x={120} y={560} lf={lf} at={22} size={110} rot={-3} color="#fff" /></Panel>},
]};
