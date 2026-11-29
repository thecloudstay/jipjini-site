// 본편 3화 「견적서를 석 장 받았다. 숫자가 다 다르다」
// 조사: mk/research/2026-11-28-스토리보드-짜는-법.md, mk/research/2026-11-28-효과-쓰는-법.md · 스토리보드: mk/storyboard/s03.md
// 요약: 갈고리(석 장 합계 5,200만 차이) → 곤란(잡비 900만·수량 빈칸) → 전환(형광펜) → 시련(싼 이유·비싼 이유 없음) → 질문(뭘 기준으로?)으로 4화에 넘김. 밈·효과음은 대사가 끝난 자리, 음량 0.35 이하, 한 편에 4개 이하(얼마라고요·대애박·테이프 멈춤·깔끔하네). 배경음 sneaky→up(빠른 금관 곡이 대사와 싸워 교체).
// 음성 나오면 길이 교체: s03_narr.json 의 dur 는 글자 수로 잡은 추정값(3.45프레임×글자+10). mk/tts_out 소리가 나오면 s03_01.wav… 길이로 바꾼다.
//   밈 소리 자리는 dur 에서 따라 계산하므로 dur 만 바꾸면 된다(gap 은 밈 길이 기준이라 그대로).
// 틀: ../Toon.tsx (끝 화면 큰 로고·jipjini.com 포함). 규칙: .claude/skills/jj-marketing/SKILL.md, 진행: mk/분투기_진행상황.md
// 화자: 새신랑 1인칭(Puck) 중심 · 새댁(Laomedeia) 2번·7번 · 통장(Charon) 5번·11번. 2화(새댁 화자)와 다르게.
// 스토리보드: ①갈고리: 같은 집 견적 석 장 합계가 5,200만 원 차이 ②새댁 「제일 싼 데로」 ③항목 이름이 업체마다 다름 ④철거 일식·기타 잡비 900만
//  ⑤통장 비명 ⑥수량·평수 빈칸 ⑦형광펜 결심(전환) ⑧석 장이 무지개 ⑨새벽 두 시 형광펜 순직 ⑩싼 이유·비싼 이유 없음 ⑪통장 또 떨림 ⑫「뭘 기준으로 비교해야 하지?」 → 다음 화
// 숫자: 견적 금액은 전부 지어낸 이야기용 예시(견적서마다 「이야기용 예시」 표기). 합계 = 줄 합 (가 3,200 = 400+1,900+900 · 나 5,100 = 700+2,200+1,600+600 · 다 8,400 = 7,600+800, 차이 5,200). 사이트 통계는 쓰지 않음.
// 3화에서는 집지니가 아직 나오지 않는다(발품 단계). 「물량」이라는 말은 4화에서 처음 나온다.
import React from 'react';
import {Ep, Duo, Stamp} from '../Toon';
import {Panel, P, Bubble, Burst, WIFE, HUS, LINE, PW} from '../ToonKit';
import narr from './s03_narr.json';

const ST = '고객 여정을 재구성한 이야기 · 견적·금액은 이야기용 예시';
const D = (k: number) => (narr as Record<string, {dur: number}>)[String(k)].dur;   // 밈 소리는 대사가 끝난 자리에 놓는다
const RAIN = ['#FFF3A3', '#FFC9E0', '#B8F2C8', '#BDE3FF'];
const A_ROWS: [string, string][] = [['철거 일식', '400만'], ['내부 일식', '1,900만'], ['기타 잡비', '900만']];
const B_ROWS: [string, string][] = [['철거·폐기물', '700만'], ['욕실 일체', '2,200만'], ['주방 일체', '1,600만'], ['부대비용', '600만']];
const C_ROWS: [string, string][] = [['공사 일체', '7,600만'], ['현장관리', '800만']];

// 견적서 한 장(항목·금액·합계). 실제 견적서처럼 업체마다 줄 이름이 다르다.
const Est: React.FC<{x: number; y: number; w?: number; rot?: number; fs?: number; name: string; rows: [string, string][]; total?: string; hot?: boolean; hl?: (string | null)[]; ring?: number; qty?: boolean; h?: number; lf: number; at?: number}> =
  ({x, y, w = 300, rot = 0, fs = 24, name, rows, total, hot, hl = [], ring, qty, h, lf, at = 0}) => lf < at ? null :
  <div style={{position: 'absolute', left: x, top: y, width: w, boxSizing: 'border-box', transform: `rotate(${rot}deg)`, transformOrigin: '0 0', background: '#FBFAF6', border: `5px solid ${LINE}`, padding: `${fs * 0.6}px ${fs * 0.7}px ${fs * 0.4}px`, color: LINE, lineHeight: 1.25, height: h, display: h ? 'flex' : undefined, flexDirection: 'column', boxShadow: '10px 12px 0 rgba(0,0,0,.18)'}}>
    <div style={{fontSize: fs * 1.3, fontWeight: 700, textAlign: 'center', letterSpacing: 6, borderBottom: `3px solid ${LINE}`, paddingBottom: fs * 0.3}}>견 적 서</div>
    <div style={{fontSize: fs * 0.9, fontWeight: 700, textAlign: 'right', padding: `${fs * 0.25}px 0`}}>{name}</div>
    {qty && <div style={{display: 'flex', fontSize: fs * 0.75, fontWeight: 700, padding: `0 ${fs * 0.2}px`}}><span style={{flex: 1}}>항목</span><span style={{width: fs * 4, textAlign: 'center'}}>수량</span><span style={{width: fs * 3.2, textAlign: 'right'}}>금액</span></div>}
    {rows.map(([a, b], i) => <div key={a} style={{display: 'flex', alignItems: 'center', gap: 8, fontSize: fs, fontWeight: 600, whiteSpace: 'nowrap', padding: `${fs * 0.22}px ${fs * 0.2}px`, margin: '3px 0', background: hl[i] ?? 'transparent', border: `4px solid ${ring === i ? '#E03131' : 'transparent'}`, borderRadius: 14}}>
      <span style={{flex: 1}}>{a}</span>
      {qty && <span style={{width: fs * 4, height: fs * 1.1, background: '#FFE3E3', borderBottom: `3px dashed ${LINE}`}} />}
      <span style={{textAlign: 'right'}}>{b}</span></div>)}
    {total && <div style={{display: 'flex', justifyContent: 'space-between', fontSize: fs * 1.5, fontWeight: 700, paddingTop: fs * 0.4, marginTop: h ? 'auto' : 4, borderTop: `2px solid ${LINE}`, color: hot ? '#D9342B' : LINE}}><span>합계</span><span>{total}</span></div>}
    <div style={{fontSize: Math.max(16, fs * 0.7), color: '#7A3E00', textAlign: 'right', marginTop: 4}}>이야기용 예시</div>
  </div>;
// 통장(병맛 인물): 1화와 같은 얼굴 달린 통장. amp 가 크면 더 떤다
const Bank: React.FC<{lf: number; amp?: number}> = ({lf, amp = 6}) => <svg width={PW} height={900} style={{position: 'absolute'}}>
  <g transform={`translate(${300 + Math.sin(lf / 2) * amp},${250 + Math.cos(lf / 3) * amp * 0.8}) rotate(-6)`}>
    <rect x={0} y={0} width={420} height={300} rx={14} fill="#CFE8D5" stroke={LINE} strokeWidth={8} />
    <rect x={0} y={0} width={420} height={70} rx={14} fill="#2F9E44" stroke={LINE} strokeWidth={8} />
    <text x={26} y={50} fontSize={38} fontWeight={700} fill="#fff" fontFamily="P">우리 통장</text>
    <circle cx={140} cy={160} r={16} fill={LINE} /><circle cx={280} cy={160} r={16} fill={LINE} />
    <path d="M120 120 l40 14 M300 120 l-40 14" stroke={LINE} strokeWidth={7} strokeLinecap="round" />
    <ellipse cx={210} cy={235} rx={46} ry={lf % 8 < 4 ? 30 : 20} fill="#7a1f1f" stroke={LINE} strokeWidth={6} />
    <path d="M118 185 q-8 26 0 44 M300 185 q8 26 0 44" stroke="#4DABF7" strokeWidth={10} strokeLinecap="round" fill="none" />
  </g></svg>;
// 쓰러진 형광펜(눈이 ×)
const Pen: React.FC<{x: number; y: number; rot: number; c: string; lf: number; at: number}> = ({x, y, rot, c, lf, at}) => lf < at ? null :
  <svg style={{position: 'absolute', left: x, top: y}} width={280} height={110} viewBox="0 0 280 110"><g transform={`rotate(${rot} 140 55)`}>
    <rect x={60} y={25} width={190} height={56} rx={12} fill={c} stroke={LINE} strokeWidth={6} /><rect x={16} y={34} width={52} height={38} rx={7} fill="#fff" stroke={LINE} strokeWidth={6} />
    <path d="M140 40 l18 18 M158 40 l-18 18 M190 40 l18 18 M208 40 l-18 18" stroke={LINE} strokeWidth={6} strokeLinecap="round" /></g></svg>;

export const s03: Ep = {id: 's03', series: '신혼집 인테리어 분투기 · 제3화', tag: ST, pre: 's03_', narr, turn: 7, bgm: ['sneaky', 'up'], next: '견적서에 없던 숫자,\n그게 기준이었다', cuts: [
  // ① 갈고리: 석 장 합계. 끝에 「얼마라고요?」(대사 끝난 자리, 음량 0.4)
  {gap: 40, sfx: [['k_eolma', D(1) + 1, 0.35]], render: (lf, f) => <Panel bg="#FBEBD0" f={f} lf={lf}>
    <Est x={40} y={50} w={290} h={430} rot={-2} fs={24} name="가 인테리어" rows={A_ROWS} total="3,200만" lf={lf} at={0} />
    <Est x={365} y={50} w={290} h={430} rot={1} fs={24} name="나 건설" rows={B_ROWS} total="5,100만" lf={lf} at={3} />
    <Est x={690} y={50} w={290} h={430} rot={-1} fs={24} name="다 종합" rows={C_ROWS} total="8,400만" hot lf={lf} at={6} />
    <Stamp text="5,200만 원 차이" x={90} y={520} lf={lf} at={16} size={104} rot={-4} />
    <Stamp text="(같은 집, 견적서 석 장)" x={110} y={680} lf={lf} at={40} size={50} rot={3} color="#3d382f" />
    <P who={HUS} body="Hoodie" face="ConcernedFear" x={730} y={640} w={240} flip bob={4} f={lf} /></Panel>},
  // ② 새댁: 제일 싼 데로
  {gap: 5, render: (lf, f) => <Panel bg="#DDF3E4" f={f} lf={lf}>
    <Duo wife="Cute" hus="Suspicious" lf={lf} />
    <Bubble text={'제일 싼 데로\n하면 되지?'} x={40} y={70} f={lf} at={2} size={60} />
    <Stamp text="최저가 득템" x={500} y={80} lf={lf} at={22} size={84} rot={5} color="#2F9E44" />
    <Stamp text="(이때까진 행복)" x={470} y={250} lf={lf} at={40} size={52} rot={-4} /></Panel>},
  // ③ 항목 이름이 다름
  {gap: 5, render: (lf, f) => <Panel bg="#E8E4F5" f={f} lf={lf}>
    <Est x={40} y={30} w={290} h={385} rot={-2} fs={23} name="가 인테리어" rows={A_ROWS} hl={['#FFF3A3', null, null]} lf={lf} at={0} />
    <Est x={365} y={30} w={290} h={385} rot={1} fs={23} name="나 건설" rows={B_ROWS} hl={['#FFC9E0', null, null, null]} lf={lf} at={3} />
    <Est x={690} y={30} w={290} h={385} rot={-1} fs={23} name="다 종합" rows={C_ROWS} hl={['#B8F2C8', null]} lf={lf} at={6} />
    <P who={HUS} body="Hoodie" face="Blank" x={330} y={530} w={380} bob={2} f={lf} />
    <Stamp text="이름이 다 다름" x={60} y={430} lf={lf} at={22} size={84} rot={-4} color="#7048E8" />
    <Stamp text={'(같은 공사\n맞죠?)'} x={730} y={500} lf={lf} at={44} size={48} rot={5} /></Panel>},
  // ④ 철거 일식 · 기타 잡비 900만. 대사 끝나고 「대애박」 계열(m_dayum)
  {gap: 34, sfx: [['m_dayum', D(4) + 1, 0.35]], render: (lf, f) => <Panel bg="#FFF6D6" f={f} lf={lf}>
    <Est x={40} y={30} w={640} rot={-1} fs={34} name="가 인테리어" rows={A_ROWS} total="3,200만" hl={['#FFF3A3', null, null]} ring={2} lf={lf} at={0} />
    <P who={HUS} body="Hoodie" face="Blank" x={730} y={520} w={280} flip />
    <Stamp text="일식이 뭔데?" x={40} y={640} lf={lf} at={22} size={62} rot={-8} color="#7048E8" />
    <Stamp text={'잡비\n> 철거'} x={740} y={110} lf={lf} at={44} size={66} rot={6} /></Panel>},
  // ⑤ 통장 비명(둘째)
  {gap: 5, render: (lf, f) => <Panel bg="#1B2238" f={f} lf={lf}>
    <Bank lf={lf} amp={8} />
    <Bubble text={'제 잔고가 잡비로\n나가는 거예요?'} x={150} y={600} f={lf} at={4} size={54} />
    <Stamp text="(통장 또 비명)" x={540} y={80} lf={lf} at={22} size={58} rot={6} color="#74C0FC" /></Panel>},
  // ⑥ 평수·수량이 없다. 대사 끝에 테이프 멈춤
  {gap: 20, sfx: [['tapestop', D(6), 0.35]], render: (lf, f) => <Panel bg="#F3EFE6" f={f} lf={lf}>
    <Est x={100} y={25} w={760} rot={1} fs={32} name="나 건설" rows={B_ROWS} total="5,100만" qty lf={lf} at={0} />
    <P who={WIFE} body="Sweater" face="Concerned" x={20} y={620} w={250} />
    <P who={HUS} body="Hoodie" face="Blank" x={750} y={620} w={250} flip />
    <Stamp text="수량: 감" x={310} y={640} lf={lf} at={24} size={72} rot={-6} />
    <Stamp text={'(평수는\n영업 비밀)'} x={420} y={730} lf={lf} at={44} size={40} rot={4} color="#7048E8" /></Panel>},
  // ⑦ 전환: 형광펜 결심(배경음이 sneaky → up)
  {gap: 5, render: (lf, f) => <Panel bg="#FFE1C4" f={f} lf={lf}><Burst c1="#FFE1C4" c2="#FFD27A" />
    <Duo wife="Driven" hus="SmileBig" lf={lf} />
    <Bubble text={'형광펜\n가져와!'} x={60} y={60} f={lf} at={2} size={70} shout />
    <Stamp text="(형광펜 출동)" x={540} y={150} lf={lf} at={22} size={64} rot={6} color="#E8590C" /></Panel>},
  // ⑧ 석 장이 무지개: 화면에도 석 장. 대사 끝에 「깔끔하네!」(반어)
  {gap: 38, sfx: [['k_kkalkkeum', D(8) + 1, 0.35]], render: (lf, f) => <Panel bg="#E3DDF2" f={f} lf={lf}>
    <Est x={30} y={40} w={290} h={385} rot={-4} fs={23} name="가 인테리어" rows={A_ROWS} hl={RAIN} lf={lf} at={0} />
    <Est x={365} y={50} w={290} h={385} rot={2} fs={23} name="나 건설" rows={B_ROWS} hl={RAIN} lf={lf} at={4} />
    <Est x={700} y={40} w={290} h={385} rot={4} fs={23} name="다 종합" rows={C_ROWS} hl={['#BDE3FF', '#FFC9E0']} lf={lf} at={8} />
    <Stamp text="무지개 견적서" x={260} y={470} lf={lf} at={20} size={84} rot={-4} color="#C2255C" />
    <P who={WIFE} body="Sweater" face="ConcernedFear" x={40} y={600} w={280} bob={5} f={lf} />
    <P who={HUS} body="Hoodie" face="Suspicious" x={720} y={600} w={280} flip bob={4} f={lf + 3} /></Panel>},
  // ⑨ 새벽 두 시, 형광펜 세 자루(화면에도 세 자루). 효과음 없음(밈 4개 이하)
  {gap: 5, render: (lf, f) => <Panel bg="#243353" f={f} lf={lf}>
    <Stamp text="02:00" x={60} y={30} lf={lf} at={2} size={100} rot={-5} color="#FFD43B" />
    <Pen x={30} y={180} rot={-8} c="#FFE066" lf={lf} at={8} /><Pen x={360} y={200} rot={6} c="#FF8FB8" lf={lf} at={14} /><Pen x={690} y={185} rot={-4} c="#8CE99A" lf={lf} at={20} />
    <Stamp text="순직" x={600} y={40} lf={lf} at={30} size={80} rot={4} color="#fff" />
    <Duo wife="Tired" hus="Tired" lf={lf} bob={2} />
    <Stamp text="(형광펜 장례식)" x={540} y={122} lf={lf} at={46} size={42} rot={-3} color="#fff" /></Panel>},
  // ⑩ 싼 이유·비싼 이유가 없다
  {gap: 5, render: (lf, f) => <Panel bg="#FFD8D8" f={f} lf={lf}>
    <Est x={30} y={40} w={450} h={440} rot={-2} fs={30} name="가 인테리어" rows={A_ROWS} total="3,200만" lf={lf} at={0} />
    <Est x={525} y={40} w={440} h={440} rot={2} fs={30} name="다 종합" rows={C_ROWS} total="8,400만" hot lf={lf} at={3} />
    <Stamp text={'싼 이유\n???'} x={90} y={560} lf={lf} at={18} size={70} rot={-5} color="#2F9E44" />
    <Stamp text={'비싼 이유\n???'} x={600} y={560} lf={lf} at={34} size={70} rot={5} />
    <Stamp text="(둘 다 비밀)" x={330} y={790} lf={lf} at={54} size={54} rot={-2} color="#7048E8" /></Panel>},
  // ⑪ 통장이 또 떤다
  {gap: 5, render: (lf, f) => <Panel bg="#243353" f={f} lf={lf}>
    <Est x={30} y={60} w={240} rot={-8} fs={18} name="다 종합" rows={C_ROWS} total="8,400만" hot lf={lf} at={0} />
    <Bank lf={lf} amp={13} />
    <Bubble text={'저는 한 푼도 안 냈는데\n왜 벌써 떨리죠?'} x={110} y={610} f={lf} at={4} size={50} />
    <Stamp text={'(견적서만\n봤는데)'} x={50} y={380} lf={lf} at={26} size={46} rot={5} color="#74C0FC" /></Panel>},
  // ⑫ 끝: 뭘 기준으로 비교해야 하지?
  {gap: 10, render: (lf, f) => <Panel bg="#1B2238" f={f} lf={lf}>
    <Duo wife="Solemn" hus="Concerned" lf={lf} bob={2} />
    <Stamp text="기준?" x={340} y={50} lf={lf} at={6} size={150} rot={-4} color="#FFD43B" />
    <Stamp text="(비교할 눈금이 없다)" x={250} y={240} lf={lf} at={34} size={50} rot={2} color="#fff" /></Panel>},
]};
