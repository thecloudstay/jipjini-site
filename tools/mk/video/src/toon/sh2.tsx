// 체리몰딩 대소동 제2화 「견적서가 딱 한 줄이었다」 — 구조 틀: 문자 대화형(첫 문자 → 얼버무리는 답 → 증거 → 반전 → 마지막 한 줄)
// 조사: mk/research/2026-11-28-스토리보드-짜는-법.md, mk/research/2026-11-28-효과-쓰는-법.md · 밈은 mk/trends.json 에서만
// 스토리보드: mk/storyboard/sh2.md · 반전①: 철거 날 추가금 1,200
// 밈: 오히려 좋아 · 중립 기어 · 줴줴이야. 밈 소리 셋(대사 끝, 0.35). 배경음 calm → night.
import React from 'react';
import {Ep, Duo, Stamp} from '../Toon';
import {Panel, P, Bubble, Burst, WIFE, HUS} from '../ToonKit';
import {MIL, MIL_CLOTH, SJ, SJ_CLOTH, SERIES, TAG, Chat, Paper, Board} from './shKit';
import narr from './sh2_narr.json';

const D = (k: number) => (narr as Record<string, {dur: number}>)[String(k)].dur;
const Mom: React.FC<{face: string; x: number; y: number; w: number; flip?: boolean; lf: number}> = ({face, x, y, w, flip, lf}) =>
  <P who={MIL} body="FurJacket" face={face} x={x} y={y} w={w} flip={flip} bob={3} f={lf} cloth={MIL_CLOTH} />;
const Sj: React.FC<{face: string; x: number; y: number; w: number; flip?: boolean; lf: number}> = ({face, x, y, w, flip, lf}) =>
  <P who={SJ} body="PoloSweater" face={face} x={x} y={y} w={w} flip={flip} bob={3} f={lf} cloth={SJ_CLOTH} />;
const ME = '새댁', MOM = '시어머니';

export const sh2: Ep = {id: 'sh2', series: SERIES(2), tag: TAG, pre: 'sh2_', narr, turn: 13, bgm: ['calm', 'night'], next: '추가금 1,200의\n진짜 범인', cuts: [
  // ① 한 줄짜리 견적서
  {gap: 8, render: (lf, f) => <Panel bg="#FFF4E6" f={f} lf={lf} fx="dots">
    <Paper x={240} y={110} rows={[['인테리어 일식', '2,000만']]} lf={lf} />
    <Stamp text="1줄" x={90} y={520} lf={lf} at={14} size={170} rot={-8} />
    <P who={WIFE} body="Sweater" face="Blank" x={620} y={480} w={380} bob={2} f={lf} /></Panel>},
  // ② 이게 끝
  {gap: 10, render: (lf, f) => <Panel bg="#F1EDE4" f={f} lf={lf}>
    <Paper x={150} y={80} rows={[['인테리어 일식', '2,000만', true]]} total="2,000만 원" w={720} rot={0} lf={lf} />
    <Stamp text="끝." x={380} y={520} lf={lf} at={18} size={180} rot={-4} /></Panel>},
  // ③ 오히려 좋아. 대사 끝에 「오케이」
  {gap: 28, sfx: [['m_okay', D(3) + 1, 0.35]], render: (lf, f) => <Panel bg="#E3F4E1" f={f} lf={lf} scene="room">
    <P who={HUS} body="Hoodie" face="Calm" x={260} y={300} w={520} bob={3} f={lf} />
    <Stamp text="오히려 좋아" x={150} y={80} lf={lf} at={10} size={120} rot={-5} color="#2F9E44" /></Panel>},
  // ④ 하나도 안 적혀 있음
  {gap: 10, render: (lf, f) => <Panel bg="#FFE9D6" f={f} lf={lf}>
    <P who={WIFE} body="Sweater" face="Angry" x={30} y={330} w={460} bob={4} f={lf} />
    <Paper x={520} y={120} rows={[['인테리어 일식', '2,000만']]} w={440} rot={4} lf={lf} />
    <Stamp text="???" x={600} y={520} lf={lf} at={12} size={150} rot={6} /></Panel>},
  // ⑤ 면적도 철거 범위도 없음
  {gap: 10, render: (lf, f) => <Panel bg="#F3EFE6" f={f} lf={lf}>
    {[['면적', '없음'], ['철거 범위', '없음'], ['자재 이름', '없음'], ['수량', '없음']].map(([a, b], i) => lf >= 6 + i * 8 &&
      <div key={i} style={{position: 'absolute', left: 120, top: 70 + i * 140, width: 780, display: 'flex', justifyContent: 'space-between', fontSize: 70, fontWeight: 700, borderBottom: '5px solid #1c1c1c', paddingBottom: 10}}><span>{a}</span><span style={{color: '#E03131'}}>{b}</span></div>)}
    <P who={WIFE} body="Sweater" face="Tired" x={20} y={650} w={240} bob={2} f={lf} /></Panel>},
  // ⑥ 단톡방 열기
  {gap: 10, render: (lf, f) => <Panel bg="#DDE3EA" f={f} lf={lf}>
    <Chat lf={lf} title="우리 가족 (4)" msgs={[[MOM, '오늘 김치 담갔다~', false, 0], ['아버님', '좋아요', false, 4]]} read />
    <P who={WIFE} body="Sweater" face="Concerned" x={20} y={620} w={260} bob={2} f={lf} /></Panel>},
  // ⑦ 새댁 문자
  {gap: 10, render: (lf, f) => <Panel bg="#DDE3EA" f={f} lf={lf}>
    <Chat lf={lf} title="우리 가족 (4)" msgs={[[MOM, '오늘 김치 담갔다~', false, 0], ['아버님', '좋아요', false, 0], [ME, '어머님, 견적서를\n항목별로 받아 볼 수\n있을까요?', true, 6]]} read />
    <Stamp text="(조심조심)" x={30} y={700} lf={lf} at={30} size={56} rot={-4} color="#7048E8" /></Panel>},
  // ⑧ 시어머니 답
  {gap: 10, render: (lf, f) => <Panel bg="#FFE3EC" f={f} lf={lf}>
    <Chat lf={lf} title="우리 가족 (4)" msgs={[[ME, '어머님, 견적서를\n항목별로 받아 볼 수\n있을까요?', true, 0], [MOM, '30년 단골한테\n그런 거 묻는 거\n아니다', false, 6]]} read x={40} w={600} />
    <Mom face="Contempt" x={640} y={420} w={360} flip lf={lf} /></Panel>},
  // ⑨ 읽고 답 없음 · 영하 40도
  {gap: 10, render: (lf, f) => <Panel bg="#D0EBFF" f={f} lf={lf} fx="dots">
    <Chat lf={lf} title="우리 가족 (4)" msgs={[[MOM, '30년 단골한테\n그런 거 묻는 거\n아니다', false, 0], [ME, '네 어머님…', true, 4]]} read x={40} w={560} />
    <Board text={'체감\n-40℃'} x={640} y={80} w={330} size={96} bg="#1971C2" fg="#fff" />
    <Stamp text="읽고 답 없음" x={600} y={500} lf={lf} at={24} size={64} rot={4} color="#1971C2" /></Panel>},
  // ⑩ 중립 기어. 대사 끝에 「브루」
  {gap: 28, sfx: [['m_bruh', D(10) + 1, 0.35]], render: (lf, f) => <Panel bg="#EDE7F6" f={f} lf={lf}>
    <P who={HUS} body="Hoodie" face="ConcernedFear" x={280} y={320} w={480} bob={1} f={lf} />
    <div style={{position: 'absolute', left: 60, top: 80, width: 170, height: 170, borderRadius: '50%', background: '#fff', border: '8px solid #1c1c1c', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 110, fontWeight: 700}}>N</div>
    <Stamp text="중립 기어" x={300} y={100} lf={lf} at={10} size={110} rot={-4} color="#7048E8" />
    <Stamp text="엄마" x={40} y={500} lf={lf} at={20} size={70} rot={-8} color="#C2255C" /><Stamp text="아내" x={820} y={500} lf={lf} at={24} size={70} rot={8} color="#E8590C" /></Panel>},
  // ⑪ 공사 시작
  {gap: 10, render: (lf, f) => <Panel bg="#E4E1DA" f={f} lf={lf} scene="site">
    <Duo wife="Driven" hus="Serious" lf={lf} />
    <Board text="철거 D-day" x={300} y={40} w={430} size={70} /></Panel>},
  // ⑫ 쾅쾅쾅
  {gap: 10, render: (lf, f) => <Panel bg="#E4E1DA" f={f} lf={lf} scene="site" quake={6}>
    {[0, 1, 2].map((i) => <Stamp key={i} text="쾅" x={120 + i * 270} y={120 + (i % 2) * 140} lf={lf} at={4 + i * 8} size={170} rot={-10 + i * 10} />)}
    <P who={WIFE} body="Sweater" face="Blank" x={360} y={480} w={320} bob={0} f={lf} /></Panel>},
  // ⑬ 전환: 실장님 「상태가 영 아니네요」
  {gap: 10, render: (lf, f) => <Panel bg="#FFF3BF" f={f} lf={lf} scene="site">
    <Sj face="Concerned" x={300} y={300} w={500} lf={lf} />
    <Bubble text="상태가 영…" x={80} y={70} f={lf} at={6} size={72} /></Panel>},
  // ⑭ +1,200만 원
  {gap: 28, sfx: [['k_heol', D(14) + 1, 0.35]], render: (lf, f) => <Panel bg="#FFD8D8" f={f} lf={lf} fx="rays" quake={10}><Burst c1="#FFD8D8" c2="#FFB3B3" />
    <Sj face="Calm" x={560} y={360} w={440} flip lf={lf} />
    <Board text="+1,200만 원" x={60} y={80} w={600} size={100} bg="#E03131" fg="#fff" />
    <Stamp text="(이야기용 예시)" x={80} y={300} lf={lf} at={20} size={40} rot={0} color="#7A3E00" /></Panel>},
  // ⑮ 2,000 → 3,200 줴줴이야
  {gap: 10, render: (lf, f) => <Panel bg="#1B2238" f={f} lf={lf}>
    <Board text={lf < 18 ? '2,000' : '3,200'} x={260} y={80} w={500} size={150} bg={lf < 18 ? '#2F9E44' : '#E03131'} fg="#fff" />
    <Stamp text="통장 줴줴이야" x={130} y={420} lf={lf} at={26} size={110} rot={-4} color="#FFD43B" />
    <P who={WIFE} body="Sweater" face="Tired" x={360} y={620} w={300} bob={1} f={lf} /></Panel>},
  // ⑯ 「원래 그래요」뿐
  {gap: 10, render: (lf, f) => <Panel bg="#FFF4E6" f={f} lf={lf} scene="site">
    <P who={WIFE} body="Sweater" face="Concerned" x={20} y={360} w={420} bob={2} f={lf} />
    <Sj face="Smile" x={580} y={360} w={420} flip lf={lf} />
    <Bubble text="원래 그래요~" x={500} y={80} f={lf} at={14} size={70} tail="r" /></Panel>},
  // ⑰ 남편 결심
  {gap: 10, render: (lf, f) => <Panel bg="#E7F5FF" f={f} lf={lf} scene="night">
    <P who={HUS} body="Hoodie" face="Driven" x={260} y={300} w={520} bob={3} f={lf} />
    <Stamp text="엄마한테 말해 볼게" x={90} y={90} lf={lf} at={10} size={86} rot={-4} color="#fff" /></Panel>},
  // ⑱ 끝: 진짜 범인은 따로
  {gap: 12, accent: true, render: (lf, f) => <Panel bg="#1B2238" f={f} lf={lf} quake={22}>
    <div style={{position: 'absolute', left: 310, top: 200, width: 400, height: 520, borderRadius: '50% 50% 20px 20px', background: '#0B0F1C', border: '8px solid #FFD43B'}} />
    <Stamp text="?" x={440} y={300} lf={lf} at={6} size={260} rot={0} color="#FFD43B" />
    <Stamp text="진짜 범인" x={260} y={60} lf={lf} at={22} size={120} rot={-4} color="#fff" /></Panel>},
]};
