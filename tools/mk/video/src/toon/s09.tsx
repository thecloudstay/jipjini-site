// 본편 9화 「상담 30분 동안 숫자는 평수 하나뿐」
// 조사: mk/research/2026-11-28-스토리보드-짜는-법.md, mk/research/2026-11-28-효과-쓰는-법.md · 스토리보드: mk/storyboard/s09.md
// 요약: 갈고리(상담 삼십 분 뒤 수량 칸에 평수 하나) → 첫 업체 따뜻한 차 → 실장님 「~죠?」 연발(칠팔천) → 수량 질문 회피 → 새댁 재질문 → 「믿고 맡기시죠?」 → 명함 부채·식는 차(전환, talk → calm) → 수첩 한 줄 → 「죠」 열일곱 번·수량 0번 → 쇼룸 가자(10화).
//  밈·효과음은 대사가 끝난 자리, 음량 0.35, 한 편에 2개(분위기 멈춤 tapestop · 진짜 k_jinjja). 기획표의 「귀뚜라미(새)」 소리는 아직 없어 뜻이 가까운 tapestop(분위기 얼어붙는 소리)으로 바꿈.
// 음성 나오면 길이 교체: s09_narr.json 의 dur 는 추정값. 밈 자리는 dur 에서 따라 계산.
// 화자: 새신랑 1인칭(Puck) 중심 · 동네 실장님(Orus) 3·5·7번 · 새댁(Laomedeia) 6·10번. 8화(새댁)와 다르게. 대사 많은 화라 느린 곡 talk → calm.
// 숫자: 「삼십사 평·칠팔천」은 지어낸 이야기용 예시(화면에 표기). 「죠」 횟수: 대사에 나온 6번(3·5·7번 각 2번)을 화면 칩으로 누적해 보이고, 마지막 칸에 30분 합계 열일곱 번을 칩 17개로 보인다(합계는 이야기용 예시).
import React from 'react';
import {Ep, Duo, Stamp} from '../Toon';
import {Panel, P, Bubble, WIFE, HUS, LOCAL, LINE, PW} from '../ToonKit';
import narr from './s09_narr.json';

const ST = '고객 여정을 재구성한 이야기 · 업체·금액·대사는 이야기용 예시';
const D = (k: number) => (narr as Record<string, {dur: number}>)[String(k)].dur;   // 밈 소리는 대사가 끝난 자리에 놓는다

// 「~죠?」 칩 n개. 대사에 나온 만큼만 쌓는다
const Jyo: React.FC<{n: number; x: number; y: number; lf: number; at?: number; cols?: number; size?: number}> = ({n, x, y, lf, at = 0, cols = 6, size = 70}) => <div style={{position: 'absolute', left: x, top: y, width: cols * (size + 54), display: 'flex', flexWrap: 'wrap', gap: 10}}>
  {Array.from({length: n}, (_, i) => lf < at + i * 4 ? null : <div key={i} style={{width: size + 44, height: size, borderRadius: 14, background: '#FFE066', border: `5px solid ${LINE}`, display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: size * 0.62, fontWeight: 700, color: LINE}}>~죠?</div>)}</div>;
// 찻잔: heat 1(따뜻) → 0(식음). 김은 heat 에 비례
const Cup: React.FC<{x: number; y: number; lf: number; heat: number; s?: number}> = ({x, y, lf, heat, s = 1}) => <svg style={{position: 'absolute', left: x, top: y}} width={300 * s} height={280 * s} viewBox="0 0 300 280">
  {heat > 0.15 && [0, 1, 2].map((i) => <path key={i} d={`M${100 + i * 40} 90 q-18 -26 0 -48 q18 -26 0 -52`} transform={`translate(${Math.sin(lf / 5 + i) * 6} ${-((lf + i * 9) % 30)})`} fill="none" stroke="#868E96" strokeWidth={8} strokeLinecap="round" opacity={heat * 0.8} />)}
  <path d="M60 110 H240 V180 Q240 250 150 250 Q60 250 60 180 Z" fill="#fff" stroke={LINE} strokeWidth={8} /><path d="M240 130 q50 0 50 40 q0 40 -50 40" fill="none" stroke={LINE} strokeWidth={8} />
  <ellipse cx={150} cy={118} rx={88} ry={14} fill={heat > 0.5 ? '#C77D2E' : '#8FB4D9'} stroke={LINE} strokeWidth={6} /></svg>;
// 수첩: 수량 칸(빈칸 분홍) · 평수만 채워짐
const NoteBook: React.FC<{x: number; y: number; w: number; h: number; rot?: number; lf: number; at?: number}> = ({x, y, w, h, rot = 0, lf, at = 0}) => lf < at ? null :
  <div style={{position: 'absolute', left: x, top: y, width: w, height: h, boxSizing: 'border-box', transform: `rotate(${rot}deg)`, background: '#FBFAF6', border: `5px solid ${LINE}`, boxShadow: '10px 12px 0 rgba(0,0,0,.18)', padding: '18px 26px', color: LINE}}>
    <div style={{fontSize: 52, fontWeight: 700, textAlign: 'center', borderBottom: `4px solid ${LINE}`, paddingBottom: 6}}>상담 수첩</div>
    <div style={{display: 'flex', fontSize: 36, fontWeight: 700, padding: '10px 6px 4px'}}><span style={{flex: 1}}>공정</span><span style={{width: 250, textAlign: 'center'}}>수량</span></div>
    {[['평수', '34평'], ['도배', ''], ['타일', ''], ['전기', ''], ['욕실', '']].map(([a, b], i) => <div key={a} style={{display: 'flex', alignItems: 'center', fontSize: 44, fontWeight: 600, padding: '8px 6px', borderBottom: `3px solid #DCDFD8`}}>
      <span style={{flex: 1}}>{a}</span><span style={{width: 250, height: 54, textAlign: 'center', background: b ? '#B8F2C8' : '#FFE3E3', borderBottom: b ? 'none' : `4px dashed ${LINE}`, fontWeight: 700}}>{b}</span></div>)}
    <div style={{fontSize: 30, color: '#7A3E00', textAlign: 'right', marginTop: 8}}>이야기용 예시</div></div>;
// 명함 부채(다섯 장)
const Cards: React.FC<{x: number; y: number; lf: number}> = ({x, y, lf}) => <svg style={{position: 'absolute', left: x, top: y, overflow: 'visible'}} width={420} height={360} viewBox="0 0 420 360">
  {[-40, -20, 0, 20, 40].map((a, i) => { const k = Math.min(1, lf / 18); return <g key={i} transform={`rotate(${a * k} 210 330)`}><rect x={110} y={20} width={200} height={300} rx={10} fill={i === 4 ? '#fff' : '#FFF8E6'} stroke={LINE} strokeWidth={6} />
    {i === 4 && <><text x={210} y={110} textAnchor="middle" fontSize={34} fontWeight={700} fill={LINE} fontFamily="P">동네</text><text x={210} y={156} textAnchor="middle" fontSize={34} fontWeight={700} fill={LINE} fontFamily="P">실장</text><path d="M140 200 H280 M140 236 H260" stroke="#DCDFD8" strokeWidth={8} /></>}</g>; })}</svg>;
// 쇼룸 가게 앞
const Shop: React.FC<{lf: number}> = ({lf}) => <svg width={PW} height={900} style={{position: 'absolute', left: 0, top: 0}}>
  <rect width={PW} height={900} fill="#BFE3F5" /><rect y={720} width={PW} height={180} fill="#B9B4A8" /><path d={`M0 720 H${PW}`} stroke={LINE} strokeWidth={6} />
  <rect x={120} y={140} width={780} height={580} fill="#FFF8E6" stroke={LINE} strokeWidth={8} /><rect x={80} y={90} width={860} height={90} fill="#2F9E44" stroke={LINE} strokeWidth={8} />
  <text x={510} y={158} textAnchor="middle" fontSize={64} fontWeight={700} fill="#fff" fontFamily="P">쇼룸</text>
  {['#E9C46A', '#8DB9DD', '#F4A259', '#B197FC', '#8FD19E', '#FFC9C9'].map((c, i) => lf < 4 + i * 5 ? null : <rect key={i} x={170 + (i % 3) * 235} y={230 + Math.floor(i / 3) * 210} width={190} height={170} fill={c} stroke={LINE} strokeWidth={6} />)}</svg>;

export const s09: Ep = {id: 's09', series: '신혼집 인테리어 분투기 · 제9화', tag: ST, pre: 's09_', narr, turn: 8, bgm: ['talk', 'calm'], next: '오늘 계약하면 5% 할인,\n내일은 없다', cuts: [
  // ① 갈고리: 수량 칸에는 평수 하나뿐
  {gap: 5, render: (lf, f) => <Panel bg="#FFF1D6" f={f} lf={lf}>
    <NoteBook x={150} y={30} w={720} h={620} rot={-1.5} lf={lf} at={0} />
    <Stamp text="30:00" x={40} y={675} lf={lf} at={14} size={100} rot={-5} color="#1971C2" />
    <P who={HUS} body="Hoodie" face="Blank" x={730} y={700} w={240} flip bob={3} f={lf} />
    <Stamp text="(남은 건 평수 하나)" x={290} y={780} lf={lf} at={36} size={50} rot={2} /></Panel>},
  // ② 첫 업체, 따뜻한 차
  {gap: 5, render: (lf, f) => <Panel bg="#F6E7CE" f={f} lf={lf} scene="room">
    <P who={LOCAL} body="PoloSweater" face="Smile" x={520} y={300} w={460} bob={3} f={lf} />
    <Cup x={140} y={470} lf={lf} heat={1} />
    <Stamp text="(차는 따뜻했다)" x={60} y={120} lf={lf} at={18} size={64} rot={-4} color="#C2410C" />
    <Stamp text="~죠? 0번" x={60} y={720} lf={lf} at={34} size={64} rot={3} color="#1971C2" /></Panel>},
  // ③ 실장님 「삼십사 평이시죠? 올수리면 대충 칠팔천이죠」 — ~죠 2번
  {gap: 5, render: (lf, f) => <Panel bg="#FFE9C9" f={f} lf={lf} fx="dots">
    <P who={LOCAL} body="PoloSweater" face="SmileBig" x={330} y={330} w={560} bob={4} f={lf} />
    <Bubble text={'34평이시죠?\n올수리면 대충\n칠팔천이죠.'} x={30} y={40} f={lf} at={2} size={56} />
    <Jyo n={2} x={40} y={640} lf={lf} at={24} cols={2} />
    <Stamp text="~죠? 2번" x={40} y={540} lf={lf} at={22} size={56} rot={-3} color="#1971C2" />
    <Stamp text="(이야기용 예시)" x={40} y={800} lf={lf} at={44} size={44} rot={2} color="#7A3E00" /></Panel>},
  // ④ 새신랑이 수량 질문
  {gap: 5, render: (lf, f) => <Panel bg="#E8E4F5" f={f} lf={lf} scene="room">
    <P who={HUS} body="Hoodie" face="Concerned" x={60} y={330} w={480} bob={3} f={lf} />
    <P who={LOCAL} body="PoloSweater" face="Smile" x={640} y={430} w={340} flip />
    <Bubble text={'수량은 어떻게\n보셨나요?'} x={90} y={50} f={lf} at={4} size={60} />
    <Stamp text="(직구 투척)" x={540} y={325} lf={lf} at={30} size={60} rot={5} color="#7048E8" /></Panel>},
  // ⑤ 회피. 대사 끝에 분위기 멈춤(귀뚜라미 대신) — ~죠 2번 더(합 4)
  {gap: 20, sfx: [['tapestop', D(5), 0.35]], render: (lf, f) => <Panel bg="#FFD8D8" f={f} lf={lf}>
    <P who={LOCAL} body="PoloSweater" face="SmileBig" x={400} y={310} w={560} bob={4} f={lf} />
    <Bubble text={'현장 보고\n말씀드리죠.\n일단 평수만\n불러 주시죠?'} x={30} y={30} f={lf} at={2} size={50} />
    <Jyo n={4} x={40} y={600} lf={lf} at={26} cols={2} size={60} />
    <Stamp text="~죠? 4번" x={40} y={520} lf={lf} at={22} size={52} rot={-3} color="#1971C2" />
    <Stamp text="(웃으며 회피)" x={40} y={800} lf={lf} at={50} size={50} rot={3} color="#C2255C" /></Panel>},
  // ⑥ 새댁 재질문(작아지는 목소리)
  {gap: 5, render: (lf, f) => <Panel bg="#DDF3E4" f={f} lf={lf} scene="room">
    <P who={WIFE} body="Sweater" face="Concerned" x={60} y={330} w={480} bob={3} f={lf} />
    <P who={LOCAL} body="PoloSweater" face="SmileBig" x={640} y={450} w={330} flip />
    <Bubble text={'도배는 몇 제곱미터로\n보셨는지만이라도요…'} x={40} y={50} f={lf} at={4} size={50} />
    <Stamp text="(목소리 점점 작아짐)" x={420} y={780} lf={lf} at={32} size={46} rot={-2} color="#2F9E44" /></Panel>},
  // ⑦ 「믿고 맡기시죠?」 — ~죠 2번 더(합 6). 대사 끝에 「진짜?」
  {gap: 64, sfx: [['k_jinjja', D(7) + 1, 0.35]], render: (lf, f) => <Panel bg="#FFE9C9" f={f} lf={lf} fx="dots">
    <P who={LOCAL} body="PoloSweater" face="SmileBig" x={340} y={330} w={560} bob={4} f={lf} />
    <Bubble text={'다 맞춰 드리죠.\n믿고 맡기시죠?'} x={30} y={40} f={lf} at={2} size={56} />
    <Jyo n={6} x={40} y={560} lf={lf} at={24} cols={2} size={56} />
    <Stamp text="~죠? 6번" x={40} y={480} lf={lf} at={22} size={52} rot={-3} color="#1971C2" />
    <Stamp text="(손은 어깨 위로)" x={40} y={800} lf={lf} at={50} size={46} rot={3} color="#C2410C" /></Panel>},
  // ⑧ 전환: 명함 부채 · 식는 차(배경음 talk → calm)
  {gap: 5, render: (lf, f) => <Panel bg="#E3DDF2" f={f} lf={lf}>
    <Cards x={500} y={60} lf={lf} />
    <Cup x={100} y={90} lf={lf} heat={Math.max(0, 1 - lf / 70)} s={1.1} />
    <P who={HUS} body="Hoodie" face="Tired" x={90} y={500} w={340} bob={2} f={lf} /><P who={WIFE} body="Sweater" face="Tired" x={560} y={500} w={340} flip bob={2} f={lf + 5} />
    <Stamp text="(차는 따뜻했다)" x={200} y={420} lf={lf} at={34} size={52} rot={-3} color="#1971C2" />
    <Stamp text="(과거형)" x={640} y={420} lf={lf} at={50} size={44} rot={4} color="#C2255C" /></Panel>},
  // ⑨ 수첩 한 줄: 수량 칸 빈칸 넷, 평수 하나
  {gap: 5, render: (lf, f) => <Panel bg="#F3EFE6" f={f} lf={lf}>
    <NoteBook x={130} y={30} w={760} h={640} rot={1} lf={lf} at={0} />
    <Stamp text="수량: 빈칸 4개" x={80} y={710} lf={lf} at={20} size={76} rot={-4} />
    <P who={HUS} body="Hoodie" face="Blank" x={770} y={720} w={220} flip /></Panel>},
  // ⑩ 새댁 「답은 못 받고 칠팔천만」 — 점수판 0 : 1
  {gap: 5, render: (lf, f) => <Panel bg="#FFD8D8" f={f} lf={lf}>
    <div style={{position: 'absolute', left: 60, top: 40, width: 900, display: 'flex', gap: 30}}>
      <div style={{flex: 1, background: '#fff', border: `7px solid ${LINE}`, borderRadius: 18, padding: '18px 10px', textAlign: 'center'}}><div style={{fontSize: 46, fontWeight: 700, color: LINE}}>받은 답</div><div style={{fontSize: 190, fontWeight: 700, color: '#2F9E44', lineHeight: 1.1}}>0</div></div>
      <div style={{flex: 1, background: '#fff', border: `7px solid ${LINE}`, borderRadius: 18, padding: '18px 10px', textAlign: 'center'}}><div style={{fontSize: 46, fontWeight: 700, color: LINE}}>불러 준 값</div><div style={{fontSize: 118, fontWeight: 700, color: '#E03131', lineHeight: 1.65}}>칠팔천</div></div></div>
    <P who={WIFE} body="Sweater" face="Suspicious" x={300} y={470} w={420} bob={3} f={lf} />
    <Stamp text="(이야기용 예시)" x={40} y={800} lf={lf} at={34} size={44} rot={3} color="#7A3E00" /></Panel>},
  // ⑪ 「죠」 열일곱 번(칩 17개) · 수량 0번
  {gap: 5, render: (lf, f) => <Panel bg="#FFF6D6" f={f} lf={lf}>
    <Jyo n={17} x={60} y={30} lf={lf} at={0} cols={4} size={80} />
    <Stamp text="~죠? 17번" x={80} y={520} lf={lf} at={26} size={88} rot={-4} color="#1971C2" />
    <Stamp text="수량 0번" x={560} y={610} lf={lf} at={40} size={96} rot={4} />
    <Stamp text="(30분 합계, 이야기용 예시)" x={130} y={790} lf={lf} at={56} size={44} rot={-1} color="#7A3E00" /></Panel>},
  // ⑫ 끝: 다음 가게는 쇼룸
  {gap: 10, render: (lf, f) => <Panel bg="#BFE3F5" f={f} lf={lf}>
    <Shop lf={lf} />
    <P who={WIFE} body="Sweater" face="SmileBig" x={20} y={600} w={290} bob={4} f={lf} /><P who={HUS} body="Hoodie" face="Smile" x={720} y={610} w={280} flip bob={4} f={lf + 3} />
    <Stamp text="샘플 있음" x={340} y={620} lf={lf} at={30} size={84} rot={-3} color="#2F9E44" /></Panel>},
]};
