// 체리몰딩 대소동 제4화 「어머님 통장에서 나간 돈」 — 구조 틀: 고백형(털어놓기 → 그때 사정 → 일이 커짐 → 결과 → 시청자에게 묻기)
// 조사: mk/research/2026-11-28-스토리보드-짜는-법.md, mk/research/2026-11-28-효과-쓰는-법.md · 밈은 mk/trends.json 에서만
// 스토리보드: mk/storyboard/sh4.md · 반전③: 어머님이 몰래 800 보탬(체리몰딩 = 어머님 신혼집) → 훈훈한 줄 알았는데 몰딩값을 두 번 냈을지도
// 밈: 블루투스캥(받아치기) · 호구 와졌어(「회사 와졌어」 변형). 밈 소리 둘(대사 끝, 0.35). 배경음 night → hope.
import React from 'react';
import {Ep, Duo, Stamp} from '../Toon';
import {Panel, P, Bubble, Burst, WIFE, HUS} from '../ToonKit';
import {MIL, MIL_CLOTH, SJ, SJ_CLOTH, SERIES, TAG, MoldingWall, Board, Paper} from './shKit';
import narr from './sh4_narr.json';

const D = (k: number) => (narr as Record<string, {dur: number}>)[String(k)].dur;
const Mom: React.FC<{face: string; x: number; y: number; w: number; flip?: boolean; lf: number; bob?: number}> = ({face, x, y, w, flip, lf, bob = 2}) =>
  <P who={MIL} body="FurJacket" face={face} x={x} y={y} w={w} flip={flip} bob={bob} f={lf} cloth={MIL_CLOTH} />;
const Sj: React.FC<{face: string; x: number; y: number; w: number; flip?: boolean; lf: number}> = ({face, x, y, w, flip, lf}) =>
  <P who={SJ} body="PoloSweater" face={face} x={x} y={y} w={w} flip={flip} bob={3} f={lf} cloth={SJ_CLOTH} />;
// 은행 송금 화면
const Transfer: React.FC<{lf: number; x: number; y: number}> = ({lf, x, y}) =>
  <div style={{position: 'absolute', left: x, top: y, width: 480, height: 560, background: '#fff', border: '10px solid #1c1c1c', borderRadius: 44, padding: '40px 30px', boxSizing: 'border-box', textAlign: 'center'}}>
    <div style={{fontSize: 34, fontWeight: 700}}>보내기 완료</div>
    <div style={{fontSize: 30, marginTop: 30}}>받는 분</div><div style={{fontSize: 44, fontWeight: 700}}>단골 실장님</div>
    <div style={{fontSize: 90, fontWeight: 700, color: '#C92A2A', marginTop: 30, transform: `scale(${Math.min(1, 0.6 + lf / 30)})`}}>800만 원</div>
    <div style={{fontSize: 22, color: '#7A3E00', marginTop: 16}}>이야기용 예시</div></div>;
// 빛바랜 사진 틀
const OldPhoto: React.FC<{lf: number}> = ({lf}) => <div style={{position: 'absolute', left: 150, top: 60, width: 720, height: 560, background: '#fff', border: '8px solid #1c1c1c', padding: 22, boxSizing: 'border-box', transform: `rotate(-3deg) scale(${Math.min(1, 0.85 + lf / 120)})`}}>
  <div style={{position: 'relative', width: '100%', height: '100%', overflow: 'hidden', filter: 'sepia(.7)'}}><div style={{transform: 'scale(.66)', transformOrigin: '0 0'}}><MoldingWall lf={99} on old /></div></div></div>;

export const sh4: Ep = {id: 'sh4', series: SERIES(4), tag: TAG, pre: 'sh4_', narr, turn: 12, bgm: ['night', 'hope'], next: '딸깍 한 번에\n우리 집 숫자가 나왔다', cuts: [
  // ① 할 말이 있다
  {gap: 8, render: (lf, f) => <Panel bg="#2B3556" f={f} lf={lf} scene="night">
    <Mom face="Solemn" x={260} y={300} w={520} lf={lf} bob={1} />
    <Stamp text="고백 타임" x={250} y={90} lf={lf} at={14} size={110} rot={-4} color="#FFD43B" /></Panel>},
  // ② 목소리가 떨렸다
  {gap: 10, render: (lf, f) => <Panel bg="#2B3556" f={f} lf={lf} scene="night">
    <P who={WIFE} body="Sweater" face="Concerned" x={30} y={380} w={420} bob={1} f={lf} />
    <Mom face="Solemn" x={560} y={380} w={420} flip lf={lf} bob={1} />
    <svg width={300} height={120} style={{position: 'absolute', left: 360, top: 140}}><path d={`M0 60 ${Array.from({length: 12}, (_, i) => `L${25 * (i + 1)} ${60 + Math.sin(i * 2 + lf / 2) * 34}`).join(' ')}`} fill="none" stroke="#FFD43B" strokeWidth={10} strokeLinecap="round" /></svg>
    <Stamp text="(떨림)" x={400} y={60} lf={lf} at={16} size={60} rot={-3} color="#fff" /></Panel>},
  // ③ 800만 원 송금
  {gap: 10, render: (lf, f) => <Panel bg="#FFF4E6" f={f} lf={lf}>
    <Transfer lf={lf} x={60} y={110} />
    <Mom face="Concerned" x={570} y={380} w={420} flip lf={lf} /></Panel>},
  // ④ 저희 몰래요? 대사 끝에 「뭐라고」
  {gap: 28, sfx: [['k_mworago', D(4) + 1, 0.35]], render: (lf, f) => <Panel bg="#FFD8D8" f={f} lf={lf} fx="rays" quake={6}><Burst c1="#FFD8D8" c2="#FFB3B3" />
    <P who={WIFE} body="Sweater" face="ConcernedFear" x={240} y={300} w={540} bob={4} f={lf} />
    <Stamp text="몰래?!" x={330} y={80} lf={lf} at={6} size={150} rot={-6} /></Panel>},
  // ⑤ 너희 힘들까 봐
  {gap: 10, render: (lf, f) => <Panel bg="#FFF0F6" f={f} lf={lf}>
    <Mom face="Smile" x={260} y={300} w={520} lf={lf} />
    {[0, 1, 2].map((i) => <svg key={i} width={90} height={80} style={{position: 'absolute', left: 140 + i * 300, top: 90 + (i % 2) * 60, transform: `translateY(${-((lf + i * 10) % 40)}px)`}}><path d="M45 75 C-15 35 15 -5 45 22 C75 -5 105 35 45 75 Z" fill="#F783AC" stroke="#1c1c1c" strokeWidth={5} /></svg>)}
    <Stamp text="(몰래 보태기)" x={560} y={240} lf={lf} at={24} size={56} rot={5} color="#C2255C" /></Panel>},
  // ⑥ 엄마가 연결해 줄게(블루투스캥 받아치기). 대사 끝에 「호호」 대신 웃음
  {gap: 28, sfx: [['m_ahaha', D(6) + 1, 0.3]], render: (lf, f) => <Panel bg="#E7F5FF" f={f} lf={lf}>
    <Mom face="SmileLol" x={30} y={360} w={440} lf={lf} />
    <svg width={300} height={300} style={{position: 'absolute', left: 600, top: 110}}><rect width={300} height={300} rx={60} fill="#1971C2" stroke="#1c1c1c" strokeWidth={8} /><path d="M110 90 L190 160 L150 200 V70 L190 110 L110 180" fill="none" stroke="#fff" strokeWidth={18} strokeLinejoin="round" /></svg>
    <Stamp text="연결 완료" x={560} y={460} lf={lf} at={18} size={96} rot={-4} color="#1971C2" /></Panel>},
  // ⑦ 그 몰딩은 내 신혼집 거실
  {gap: 10, render: (lf, f) => <Panel bg="#F3E3C3" f={f} lf={lf}>
    <OldPhoto lf={lf} />
    <Mom face="Calm" x={640} y={560} w={330} flip lf={lf} bob={1} /></Panel>},
  // ⑧ 30년 전 사진
  {gap: 10, render: (lf, f) => <Panel bg="#F3E3C3" f={f} lf={lf}>
    <OldPhoto lf={lf + 60} />
    <Board text="30년 전" x={60} y={660} w={380} size={80} bg="#7B1E2B" fg="#fff" />
    <P who={WIFE} body="Sweater" face="Concerned" x={650} y={580} w={320} bob={1} f={lf} /></Panel>},
  // ⑨ 눈물
  {gap: 10, render: (lf, f) => <Panel bg="#E7F5FF" f={f} lf={lf}>
    <P who={WIFE} body="Sweater" face="Concerned" x={260} y={300} w={520} bob={1} f={lf} />
    {[0, 1].map((i) => <div key={i} style={{position: 'absolute', left: 445 + i * 130, top: 470 + ((lf * 4 + i * 30) % 160), width: 26, height: 40, borderRadius: '50% 50% 50% 50% / 60% 60% 40% 40%', background: '#74C0FC', border: '4px solid #1c1c1c'}} />)}
    <Stamp text="(울컥)" x={120} y={100} lf={lf} at={10} size={90} rot={-5} color="#1971C2" /></Panel>},
  // ⑩ 엄마아…
  {gap: 10, render: (lf, f) => <Panel bg="#FFF0F6" f={f} lf={lf} fx="dots">
    <P who={HUS} body="Hoodie" face="Concerned" x={20} y={360} w={440} bob={4} f={lf} />
    <Mom face="Smile" x={560} y={360} w={440} flip lf={lf} />
    <Stamp text="오열" x={110} y={100} lf={lf} at={6} size={140} rot={-6} color="#1971C2" /></Panel>},
  // ⑪ 훈훈한 줄 알았다
  {gap: 10, render: (lf, f) => <Panel bg="#FFF9DB" f={f} lf={lf} scene="room">
    <Duo wife="SmileBig" hus="Smile" lf={lf} />
    <Stamp text="훈훈 엔딩?" x={260} y={80} lf={lf} at={8} size={110} rot={-4} color="#2F9E44" /></Panel>},
  // ⑫ 전환: 1,200 + 800?
  {gap: 10, render: (lf, f) => <Panel bg="#FFD8D8" f={f} lf={lf} fx="rays" quake={4}><Burst c1="#FFD8D8" c2="#FFB3B3" />
    <Board text={'1,200 + 800'} x={160} y={70} w={700} size={120} bg="#1B2238" fg="#FFD43B" />
    <Stamp text="잠깐." x={320} y={300} lf={lf} at={4} size={140} rot={-4} />
    <P who={WIFE} body="Sweater" face="Driven" x={360} y={520} w={320} bob={2} f={lf} /></Panel>},
  // ⑬ 몰딩값 두 번?
  {gap: 10, render: (lf, f) => <Panel bg="#F3EFE6" f={f} lf={lf}>
    <Paper x={60} y={120} rows={[['몰딩', '450만', true]]} title="추가금" w={420} rot={-4} lf={lf} />
    <Paper x={540} y={120} rows={[['몰딩', '?', true]]} title="어머님 송금" w={420} rot={4} lf={lf} />
    <Stamp text="두 번?" x={340} y={520} lf={lf} at={14} size={150} rot={-4} /></Panel>},
  // ⑭ 실장님 얼버무림
  {gap: 10, render: (lf, f) => <Panel bg="#FFF3BF" f={f} lf={lf}>
    <Sj face="ConcernedFear" x={260} y={300} w={520} lf={lf} />
    {[0, 1, 2].map((i) => <div key={i} style={{position: 'absolute', left: 300 + i * 190, top: 260 + ((lf * 3 + i * 40) % 120), width: 34, height: 50, borderRadius: '50% 50% 50% 50% / 60% 60% 40% 40%', background: '#A5D8FF', border: '4px solid #1c1c1c'}} />)}
    <Bubble text="아마도요?" x={80} y={70} f={lf} at={20} size={74} /></Panel>},
  // ⑮ 면적·수량 없는 견적서
  {gap: 10, render: (lf, f) => <Panel bg="#F1EDE4" f={f} lf={lf}>
    <Paper x={220} y={70} rows={[['인테리어 일식', '2,000만'], ['추가 공사', '1,200만']]} total="3,200만 원" w={580} rot={-2} lf={lf} />
    <Stamp text="면적 ✕  수량 ✕" x={150} y={560} lf={lf} at={18} size={96} rot={-3} /></Panel>},
  // ⑯ 호구 와졌어. 대사 끝에 「망했다」
  {gap: 28, sfx: [['k_manghaetda', D(16) + 1, 0.35]], render: (lf, f) => <Panel bg="#EDE7F6" f={f} lf={lf} fx="dots">
    <P who={HUS} body="Hoodie" face="Tired" x={260} y={320} w={500} bob={1} f={lf} />
    <Stamp text="호구 와졌어" x={170} y={90} lf={lf} at={12} size={120} rot={-5} color="#7048E8" /></Panel>},
  // ⑰ 또 전쟁? 아니면…
  {gap: 10, render: (lf, f) => <Panel bg="#2B3556" f={f} lf={lf} scene="night">
    <div style={{position: 'absolute', left: 60, top: 160, width: 400, height: 300, background: '#E03131', border: '8px solid #1c1c1c', borderRadius: 24, display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 64, fontWeight: 700, color: '#fff'}}>단톡방 전쟁</div>
    <div style={{position: 'absolute', left: 560, top: 160, width: 400, height: 300, background: '#2F9E44', border: '8px solid #1c1c1c', borderRadius: 24, display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 120, fontWeight: 700, color: '#fff'}}>?</div>
    <P who={WIFE} body="Sweater" face="Suspicious" x={360} y={520} w={300} bob={1} f={lf} /></Panel>},
  // ⑱ 끝: 여러분이라면?
  {gap: 12, accent: true, render: (lf, f) => <Panel bg="#FFF9DB" f={f} lf={lf} fx="rays">
    <P who={WIFE} body="Sweater" face="Serious" x={260} y={300} w={520} bob={2} f={lf} />
    <Stamp text="여러분이라면?" x={150} y={90} lf={lf} at={10} size={120} rot={-4} /></Panel>},
]};
