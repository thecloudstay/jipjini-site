// 체리몰딩 대소동 제1화 「시어머니가 비밀번호를 알고 계셨다」 — 구조 틀: 회상(결과 장면 먼저 → 한 달 전 → 어쩌다 → 다시 결과로)
// 조사: mk/research/2026-11-28-스토리보드-짜는-법.md, mk/research/2026-11-28-효과-쓰는-법.md · 밈은 mk/trends.json 에서만 꺼내 씀(2026-11-30 대표 「매번 조사 말고 모아 두고 쓰자」)
// 스토리보드: mk/storyboard/sh1.md · 5화 전체 줄거리: 반전① 추가금 1,200(2화) → 반전② 범인은 어머님 주문서(3화) → 반전③ 어머님 몰래 800 + 두 번 낸 몰딩값(4화) → 집지니로 해결(5화)
// 밈: 난리자베스 · 순삭 · 플래그. 밈 소리 셋(대사 끝난 자리, 0.35). 배경음 warm → sneaky.
// 숫자: 금액·사진 수는 이야기용 예시(화면 표기).
import React from 'react';
import {Ep, Duo, Stamp} from '../Toon';
import {Panel, P, Bubble, Burst, WIFE, HUS} from '../ToonKit';
import {MIL, MIL_CLOTH, SERIES, TAG, DoorLock, Banchan, MoldingWall, Board} from './shKit';
import narr from './sh1_narr.json';

const D = (k: number) => (narr as Record<string, {dur: number}>)[String(k)].dur;
const Mom: React.FC<{face: string; x: number; y: number; w: number; flip?: boolean; lf: number; bob?: number}> = ({face, x, y, w, flip, lf, bob = 3}) =>
  <P who={MIL} body="FurJacket" face={face} x={x} y={y} w={w} flip={flip} bob={bob} f={lf} cloth={MIL_CLOTH} />;

export const sh1: Ep = {id: 'sh1', series: SERIES(1), tag: TAG, pre: 'sh1_', narr, turn: 14, bgm: ['warm', 'sneaky'], next: '견적서가\n딱 한 줄이었다', cuts: [
  // ① 결과 먼저: 뜯긴 벽 앞의 부부
  {gap: 8, render: (lf, f) => <Panel bg="#E4E1DA" f={f} lf={lf} scene="site" fx="dots">
    <Duo wife="Tired" hus="ConcernedFear" lf={lf} />
    <Board text="공사 2주 차" x={250} y={40} w={520} size={86} />
    <Stamp text="(전쟁터)" x={620} y={210} lf={lf} at={20} size={70} rot={6} /></Panel>},
  // ② 벽·단톡방·통장
  {gap: 10, render: (lf, f) => <Panel bg="#F1EDE4" f={f} lf={lf}>
    {[['벽', '뜯김', 0], ['단톡방', '꽁꽁', 12], ['통장', '울음', 24]].map(([a, b, at], i) => <Stamp key={i} text={`${a} : ${b}`} x={90 + i * 40} y={80 + i * 190} lf={lf} at={at as number} size={96} rot={-4 + i * 3} color={['#495057', '#1971C2', '#E03131'][i]} />)}
    <P who={WIFE} body="Sweater" face="Tired" x={640} y={430} w={360} bob={2} f={lf} /></Panel>},
  // ③ 한 달 전으로
  {gap: 10, render: (lf, f) => <Panel bg="#2B3556" f={f} lf={lf} fx="rays">
    <Board text={'한 달 전'} x={260} y={300} w={500} size={130} bg="#FFD43B" fg="#1c1c1c" />
    <Stamp text="되감기" x={330} y={110} lf={lf} at={6} size={80} rot={-6} color="#fff" /></Panel>},
  // ④ 계약 날 난리자베스. 대사 끝에 「야호」 대신 와(0.35)
  {gap: 28, sfx: [['k_uwa', D(4) + 1, 0.35]], render: (lf, f) => <Panel bg="#FFE8EE" f={f} lf={lf} scene="room" fx="rays">
    <Duo wife="SmileBig" hus="LoveGrinTeeth" lf={lf} bob={5} />
    <Stamp text="난리자베스" x={180} y={70} lf={lf} at={10} size={120} rot={-5} color="#C2255C" />
    <Stamp text="(계약 완료)" x={640} y={330} lf={lf} at={30} size={56} rot={5} color="#3d382f" /></Panel>},
  // ⑤ 꿈의 거실: 화이트 우드
  {gap: 10, render: (lf, f) => <Panel bg="#F7F5F0" f={f} lf={lf}>
    <MoldingWall lf={lf} />
    <div style={{position: 'absolute', left: 120, top: 120, width: 780, height: 60, background: '#E9D8B8', borderRadius: 30}} />
    {[0, 1, 2].map((i) => <div key={i} style={{position: 'absolute', left: 230 + i * 240, top: 200, width: 90, height: 90, borderRadius: '50%', background: '#FFF3BF', boxShadow: `0 0 ${40 + (lf % 20)}px #FFE066`}} />)}
    <P who={HUS} body="Hoodie" face="SmileTeeth" x={560} y={400} w={430} flip bob={4} f={lf} />
    <Stamp text="호텔 감성" x={70} y={460} lf={lf} at={14} size={96} rot={-4} color="#2F9E44" /></Panel>},
  // ⑥ 저장한 사진 300장
  {gap: 10, render: (lf, f) => <Panel bg="#FFF6D6" f={f} lf={lf}>
    {Array.from({length: Math.min(24, Math.floor(lf / 2))}, (_, i) => <div key={i} style={{position: 'absolute', left: 40 + (i % 6) * 160, top: 40 + Math.floor(i / 6) * 120, width: 140, height: 100, background: ['#F7F5F0', '#E9D8B8', '#D3F9D8', '#FFF3BF'][i % 4], border: '5px solid #1c1c1c', borderRadius: 8}} />)}
    <Stamp text="사진 300장" x={200} y={540} lf={lf} at={20} size={110} rot={-3} />
    <Stamp text="(이야기용 예시)" x={560} y={700} lf={lf} at={30} size={40} rot={0} color="#7A3E00" /></Panel>},
  // ⑦ 아침 7시, 현관
  {gap: 8, render: (lf, f) => <Panel bg="#DDE3EA" f={f} lf={lf} quake={30}>
    <div style={{position: 'absolute', left: 300, top: 40, width: 420, height: 820, background: '#8D6E52', border: '8px solid #1c1c1c', borderRadius: 10}} />
    <DoorLock lf={lf} x={560} y={300} lit={8} />
    <Board text="아침 7:00" x={40} y={40} w={300} size={60} />
    <Stamp text="띠리릭" x={90} y={480} lf={lf} at={22} size={110} rot={-8} /></Panel>},
  // ⑧ 시어머니 등장(반찬)
  {gap: 10, render: (lf, f) => <Panel bg="#FFE3EC" f={f} lf={lf} fx="rays"><Burst c1="#FFE3EC" c2="#FFC9D9" />
    <Mom face="SmileBig" x={240} y={250} w={560} lf={lf} />
    <Banchan x={60} y={560} />
    <Bubble text="엄마 왔다!" x={80} y={60} f={lf} at={4} size={76} shout /></Panel>},
  // ⑨ 잠옷 바람 얼음 · 남편 이불 속 순삭. 대사 끝에 「헉」
  {gap: 28, sfx: [['k_heok', D(9) + 1, 0.35]], render: (lf, f) => <Panel bg="#E7F5FF" f={f} lf={lf} scene="room">
    <P who={WIFE} body="Sweater" face="ConcernedFear" x={40} y={300} w={460} f={lf} />
    <div style={{position: 'absolute', left: 520, top: 520, width: 460, height: 260, background: '#A5D8FF', border: '8px solid #1c1c1c', borderRadius: '60px 60px 20px 20px', transform: `translateY(${Math.sin(lf / 2) * 4}px)`}} />
    <Stamp text="얼음" x={90} y={90} lf={lf} at={6} size={120} rot={-6} color="#1971C2" />
    <Stamp text="남편 순삭" x={560} y={400} lf={lf} at={28} size={74} rot={5} /></Panel>},
  // ⑩ 비밀번호 어떻게?
  {gap: 10, render: (lf, f) => <Panel bg="#FFF4E6" f={f} lf={lf}>
    <P who={WIFE} body="Sweater" face="Concerned" x={30} y={360} w={440} bob={2} f={lf} />
    <Mom face="Calm" x={560} y={360} w={440} flip lf={lf} />
    <DoorLock lf={lf} x={395} y={60} />
    <Stamp text="?" x={180} y={120} lf={lf} at={10} size={200} rot={-8} /></Panel>},
  // ⑪ 아들 생일
  {gap: 10, render: (lf, f) => <Panel bg="#FFE3EC" f={f} lf={lf}>
    <Mom face="SmileLol" x={300} y={300} w={520} lf={lf} />
    <Board text={'비번 = 아들 생일'} x={130} y={60} w={760} size={84} />
    <Stamp text="(엄마는 다 안다)" x={60} y={250} lf={lf} at={24} size={56} rot={-4} color="#C2255C" /></Panel>},
  // ⑫ 범인 1: 남편
  {gap: 10, render: (lf, f) => <Panel bg="#EDE7F6" f={f} lf={lf} fx="dots">
    <P who={HUS} body="Hoodie" face="Blank" x={250} y={300} w={540} bob={1} f={lf} />
    <Stamp text="범인 1" x={120} y={80} lf={lf} at={8} size={130} rot={-7} />
    <Stamp text="(본인)" x={620} y={160} lf={lf} at={24} size={70} rot={6} color="#7048E8" /></Panel>},
  // ⑬ 보안 0점, 비번 교체
  {gap: 10, render: (lf, f) => <Panel bg="#E3F4E1" f={f} lf={lf}>
    <DoorLock lf={lf} x={80} y={250} lit={4} />
    <Board text="보안 0점" x={400} y={80} w={540} size={110} bg="#E03131" fg="#fff" />
    <P who={WIFE} body="Sweater" face="Driven" x={480} y={360} w={460} bob={3} f={lf} />
    <Stamp text="비번 변경 완료" x={40} y={680} lf={lf} at={22} size={52} rot={-2} color="#2F9E44" /></Panel>},
  // ⑭ 전환: 엄마 단골 실장님한테 맡겨
  {gap: 10, render: (lf, f) => <Panel bg="#FFD8D8" f={f} lf={lf} fx="rays"><Burst c1="#FFD8D8" c2="#FFB3B3" />
    <Mom face="Serious" x={260} y={280} w={540} lf={lf} />
    <Bubble text="엄마 단골한테 맡겨" x={90} y={60} f={lf} at={4} size={70} shout /></Panel>},
  // ⑮ 30년 단골, 2,000만 원에 전부
  {gap: 10, render: (lf, f) => <Panel bg="#FFF3BF" f={f} lf={lf}>
    <Mom face="SmileBig" x={30} y={330} w={440} lf={lf} />
    <Board text={'30년 단골\n2,000만 원\n전부 OK'} x={500} y={60} w={460} size={78} />
    <Stamp text="(이야기용 예시)" x={560} y={420} lf={lf} at={26} size={40} rot={0} color="#7A3E00" /></Panel>},
  // ⑯ 요즘 시세에? 의심
  {gap: 10, render: (lf, f) => <Panel bg="#E7F5FF" f={f} lf={lf} fx="dots">
    <P who={WIFE} body="Sweater" face="Suspicious" x={240} y={300} w={540} bob={2} f={lf} />
    <Stamp text="요즘 시세에?" x={150} y={80} lf={lf} at={8} size={110} rot={-5} color="#1971C2" /></Panel>},
  // ⑰ 설마 → 플래그. 대사 끝에 「오」
  {gap: 28, sfx: [['m_oof', D(17) + 1, 0.35]], render: (lf, f) => <Panel bg="#FFF9DB" f={f} lf={lf} fx="dots">
    <P who={HUS} body="Hoodie" face="SmileBig" x={260} y={320} w={520} bob={4} f={lf} />
    <svg width={160} height={260} style={{position: 'absolute', left: 700, top: 60}}><path d="M20 250 V10" stroke="#1c1c1c" strokeWidth={10} /><path d="M24 14 L150 50 L24 90 Z" fill="#E03131" stroke="#1c1c1c" strokeWidth={6} /></svg>
    <Stamp text="플래그 꽂힘" x={90} y={90} lf={lf} at={26} size={96} rot={-5} /></Panel>},
  // ⑱ 끝: 그 설마가 전쟁의 시작
  {gap: 12, accent: true, render: (lf, f) => <Panel bg="#1B2238" f={f} lf={lf} quake={18}>
    <Duo wife="Tired" hus="ConcernedFear" lf={lf} bob={1} />
    <Stamp text="전쟁 시작" x={230} y={90} lf={lf} at={18} size={130} rot={-4} color="#FFD43B" /></Panel>},
]};
