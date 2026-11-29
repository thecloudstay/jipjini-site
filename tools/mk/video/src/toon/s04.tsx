// 본편 4화 「견적서에 없던 숫자, 그게 기준이었다」
// 조사: mk/research/2026-11-28-스토리보드-짜는-법.md, mk/research/2026-11-28-효과-쓰는-법.md · 스토리보드: mk/storyboard/s04.md
// 요약: 갈고리(3화 끝 질문 위로 카페 알림) → 타일왕 「수량 없는 견적서는 소설」 → 「제곱미터 발견 0건」 → 전환(물량 = 면적과 개수, 따뜻한 곡으로) → 사과 비유(값만 비교했다) → 도면 복선 한마디 → 끝 문장 「우리 욕실이 몇 제곱미터인지 우리도 모르잖아」로 5화에 넘김.
// 밈·효과음: 대사가 끝난 자리, 음량 0.35, 두 개(뭐라고·오 와오). 배경음 sneaky → warm(대사가 많아 느린 곡).
// 음성 나오면 길이 교체: s04_narr.json 의 dur 는 글자 수로 잡은 추정값(3.45프레임×글자+10). 밈 소리 자리는 dur 에서 따라 계산하므로 dur 만 바꾸면 된다.
// 화자: 새댁(Laomedeia) 중심 · 새신랑(Puck) · 타일왕(Algenib). 3화(새신랑 화자)와 다르게.
// 스토리보드: ①알림 ②타일왕 소설 ③공포 소설 ④견적서 다시 뒤짐 ⑤제곱미터 0건 ⑥물량 풀이(전환) ⑦값만 봄 ⑧사과 비유 ⑨도면 복선 ⑩메모 ⑪세 걸음 반 ⑫끝 문장 → 5화
// 숫자: 견적 금액·사과·걸음은 전부 지어낸 이야기용 예시(화면마다 표기). 3화의 합계 3,200 / 5,100 / 8,400만 원을 그대로 잇는다. 집지니는 아직 나오지 않는다(도면 한마디가 복선).
import React from 'react';
import {Ep, Duo, Stamp} from '../Toon';
import {Panel, P, Bubble, Burst, WIFE, HUS, TILEKING, LINE, PW} from '../ToonKit';
import narr from './s04_narr.json';

const ST = '고객 여정을 재구성한 이야기 · 견적·금액은 이야기용 예시';
const D = (k: number) => (narr as Record<string, {dur: number}>)[String(k)].dur;   // 밈 소리는 대사가 끝난 자리에 놓는다

// 견적서 한 장(줄 이름 + 금액)
const Sheet4: React.FC<{x: number; y: number; w: number; rot?: number; fs?: number; name: string; rows: [string, string][]; total: string; lf: number; at?: number; mark?: boolean}> = ({x, y, w, rot = 0, fs = 26, name, rows, total, lf, at = 0, mark}) => lf < at ? null :
  <div style={{position: 'absolute', left: x, top: y, width: w, boxSizing: 'border-box', transform: `rotate(${rot}deg)`, transformOrigin: '0 0', background: '#FBFAF6', border: `5px solid ${LINE}`, padding: `${fs * 0.5}px ${fs * 0.7}px ${fs * 0.4}px`, color: LINE, lineHeight: 1.25, boxShadow: '10px 12px 0 rgba(0,0,0,.18)'}}>
    <div style={{fontSize: fs * 1.2, fontWeight: 700, textAlign: 'center', letterSpacing: 6, borderBottom: `3px solid ${LINE}`, paddingBottom: fs * 0.25}}>견 적 서</div>
    <div style={{fontSize: fs * 0.85, fontWeight: 700, textAlign: 'right', padding: `${fs * 0.2}px 0`}}>{name}</div>
    {rows.map(([a, b]) => <div key={a} style={{display: 'flex', fontSize: fs, fontWeight: 600, whiteSpace: 'nowrap', padding: `${fs * 0.18}px ${fs * 0.2}px`}}><span style={{flex: 1}}>{a}</span><span>{b}</span></div>)}
    <div style={{display: 'flex', justifyContent: 'space-between', fontSize: fs * 1.3, fontWeight: 700, paddingTop: fs * 0.3, borderTop: `2px solid ${LINE}`}}><span>합계</span><span>{total}</span></div>
    <div style={{fontSize: Math.max(16, fs * 0.65), color: '#7A3E00', textAlign: 'right', marginTop: 4}}>이야기용 예시</div>
    {mark && <div style={{position: 'absolute', right: -10, top: -14, background: '#E03131', color: '#fff', border: `4px solid ${LINE}`, borderRadius: 10, padding: '4px 14px', fontSize: fs * 0.8, fontWeight: 700, transform: 'rotate(6deg)'}}>수량 칸 없음</div>}
  </div>;
// 카페 알림창(위에서 내려옴)
const Alert: React.FC<{lf: number; at?: number; title: string; body: string}> = ({lf, at = 0, title, body}) => lf < at ? null :
  <div style={{position: 'absolute', left: 50, right: 50, top: 120 + Math.max(0, 40 - (lf - at) * 10), background: '#fff', border: `6px solid ${LINE}`, borderRadius: 22, padding: '22px 30px', boxShadow: '8px 10px 0 rgba(0,0,0,.2)'}}>
    <div style={{fontSize: 30, fontWeight: 700, color: '#2B8A3E'}}>{title}</div>
    <div style={{fontSize: 50, fontWeight: 700, color: LINE, marginTop: 6, lineHeight: 1.2}}>{body}</div></div>;
// 두 칩(면적·개수)
const Chip: React.FC<{x: number; y: number; w: number; text: string; sub: string; c: string; lf: number; at: number}> = ({x, y, w, text, sub, c, lf, at}) => lf < at ? null :
  <div style={{position: 'absolute', left: x, top: y, width: w, background: c, border: `6px solid ${LINE}`, borderRadius: 26, padding: '18px 10px', textAlign: 'center', transform: `scale(${Math.min(1, 0.6 + (lf - at) * 0.1)})`}}>
    <div style={{fontSize: 92, fontWeight: 700, color: LINE, lineHeight: 1}}>{text}</div><div style={{fontSize: 34, fontWeight: 700, color: '#3d382f', marginTop: 8}}>{sub}</div></div>;
// 사과 상자(몇 개인지 가려짐)
const Crate: React.FC<{x: number; y: number; price: string; lf: number; at: number}> = ({x, y, price, lf, at}) => lf < at ? null :
  <svg style={{position: 'absolute', left: x, top: y}} width={300} height={400} viewBox="0 0 300 400">
    <rect x={10} y={150} width={280} height={190} rx={10} fill="#D9A566" stroke={LINE} strokeWidth={7} /><path d="M10 215 H290 M10 280 H290" stroke={LINE} strokeWidth={5} />
    <circle cx={80} cy={140} r={46} fill="#E03131" stroke={LINE} strokeWidth={6} /><circle cx={160} cy={125} r={46} fill="#F76707" stroke={LINE} strokeWidth={6} /><circle cx={230} cy={142} r={44} fill="#E03131" stroke={LINE} strokeWidth={6} />
    <rect x={40} y={20} width={220} height={78} rx={14} fill="#fff" stroke={LINE} strokeWidth={6} /><text x={150} y={76} fontSize={44} fontWeight={700} fill={LINE} textAnchor="middle" fontFamily="P">{price}</text>
    <text x={150} y={310} fontSize={50} fontWeight={700} fill={LINE} textAnchor="middle" fontFamily="P">몇 개?</text></svg>;
// 발자국(세 걸음 반 = 세 개 + 반쪽 하나)
const Foot: React.FC<{x: number; y: number; rot: number; half?: boolean; lf: number; at: number}> = ({x, y, rot, half, lf, at}) => lf < at ? null :
  <svg style={{position: 'absolute', left: x, top: y}} width={110} height={170} viewBox="0 0 110 170"><g transform={`rotate(${rot} 55 85)`}>
    {!half && <ellipse cx={55} cy={128} rx={24} ry={32} fill="#8D6E63" stroke={LINE} strokeWidth={5} />}
    <ellipse cx={55} cy={half ? 70 : 72} rx={36} ry={half ? 42 : 58} fill="#8D6E63" stroke={LINE} strokeWidth={5} />
    {[-24, -12, 0, 12, 24].map((d, i) => <circle key={i} cx={55 + d} cy={(half ? 22 : 8) + Math.abs(d) * 0.5} r={7 - Math.abs(d) * 0.08} fill="#8D6E63" stroke={LINE} strokeWidth={4} />)}</g></svg>;

export const s04: Ep = {id: 's04', series: '신혼집 인테리어 분투기 · 제4화', tag: ST, pre: 's04_', narr, turn: 6, bgm: ['sneaky', 'warm'], next: '줄자 하나로 욕실을 재다가\n싸웠다', cuts: [
  // ① 갈고리: 3화 끝 질문이 화면에 남은 채 카페 알림
  {gap: 6, render: (lf, f) => <Panel bg="#EAF6EE" f={f} lf={lf} scene="cafe">
    <Stamp text={'뭘 기준으로\n비교하지?'} x={140} y={370} lf={lf} at={0} size={96} rot={-3} color="#1B2238" />
    <Alert lf={lf} at={4} title="셀인 카페 알림" body={'타일왕 님이 댓글을\n남겼습니다'} />
    <Stamp text="띠링!" x={650} y={20} lf={lf} at={10} size={84} rot={8} />
    <P who={WIFE} body="Sweater" face="ConcernedFear" x={40} y={640} w={250} bob={3} f={lf} /></Panel>},
  // ② 타일왕 댓글. 대사 끝에 「뭐라고」(음량 0.35)
  {gap: 39, sfx: [['k_mworago', D(2) + 1, 0.35]], render: (lf, f) => <Panel bg="#EAF6EE" f={f} lf={lf} scene="cafe">
    <P who={TILEKING} body="Turtleneck" face="Serious" x={120} y={300} w={560} bob={2} f={lf} />
    <Stamp text={'장르:\n소설'} x={620} y={90} lf={lf} at={14} size={110} rot={6} />
    <Stamp text="(작가: 업체 세 곳)" x={420} y={760} lf={lf} at={38} size={50} rot={-3} color="#7048E8" /></Panel>},
  // ③ 새신랑: 공포 소설
  {gap: 6, render: (lf, f) => <Panel bg="#FFE9D6" f={f} lf={lf} fx="dots">
    <Duo wife="Concerned" hus="ConcernedFear" lf={lf} />
    <Stamp text="장르 수정" x={60} y={60} lf={lf} at={4} size={56} rot={-5} color="#3d382f" />
    <Stamp text="소설 → 공포" x={300} y={140} lf={lf} at={18} size={90} rot={-3} /></Panel>},
  // ④ 견적서를 다시 뒤진다 (석 장)
  {gap: 6, render: (lf, f) => <Panel bg="#F3EFE6" f={f} lf={lf}>
    <Sheet4 x={50} y={40} w={290} rot={-3} fs={24} name="가 인테리어" rows={[['철거 일식', '400만'], ['내부 일식', '1,900만'], ['기타 잡비', '900만']]} total="3,200만" lf={lf} at={0} />
    <Sheet4 x={365} y={60} w={290} rot={1} fs={24} name="나 건설" rows={[['철거·폐기물', '700만'], ['욕실 일체', '2,200만'], ['주방 일체', '1,600만'], ['부대비용', '600만']]} total="5,100만" lf={lf} at={3} />
    <Sheet4 x={690} y={40} w={290} rot={3} fs={24} name="다 종합" rows={[['공사 일체', '7,600만'], ['현장관리', '800만']]} total="8,400만" lf={lf} at={6} />
    <P who={WIFE} body="Sweater" face="Driven" x={40} y={560} w={300} bob={3} f={lf} />
    <Stamp text="(석 장 다시 정독)" x={380} y={640} lf={lf} at={26} size={56} rot={-3} color="#7048E8" /></Panel>},
  // ⑤ 제곱미터 검색 0건
  {gap: 10, render: (lf, f) => <Panel bg="#FFF6D6" f={f} lf={lf}>
    <Sheet4 x={60} y={40} w={620} rot={-1} fs={34} name="나 건설" rows={[['철거·폐기물', '700만'], ['욕실 일체', '2,200만'], ['주방 일체', '1,600만']]} total="5,100만" lf={lf} at={0} />
    <div style={{position: 'absolute', left: 60, top: 600, width: 640, background: '#fff', border: `6px solid ${LINE}`, borderRadius: 18, padding: '14px 26px', display: 'flex', justifyContent: 'space-between', fontSize: 52, fontWeight: 700, color: LINE}}><span>찾기: 제곱미터</span><span style={{color: '#E03131'}}>{lf < 16 ? '검색 중' : '0 / 0'}</span></div>
    <Stamp text="발견 0건" x={520} y={440} lf={lf} at={22} size={104} rot={5} />
    <P who={HUS} body="Hoodie" face="Blank" x={740} y={640} w={250} flip bob={3} f={lf} />
    <Stamp text="(돋보기 소환)" x={80} y={740} lf={lf} at={44} size={50} rot={-4} color="#7048E8" /></Panel>},
  // ⑥ 전환: 타일왕이 물량을 풀어 줌. 칩 두 개 = 면적, 개수
  {gap: 6, render: (lf, f) => <Panel bg="#FFE8C2" f={f} lf={lf} fx="rays"><Burst c1="#FFE8C2" c2="#FFD27A" />
    <P who={TILEKING} body="Turtleneck" face="Smile" x={560} y={430} w={440} flip bob={2} f={lf} />
    <Chip x={50} y={90} w={430} text="면적" sub="몇 제곱미터" c="#BDE3FF" lf={lf} at={4} />
    <Chip x={50} y={330} w={430} text="개수" sub="몇 개" c="#FFC9E0" lf={lf} at={14} />
    <Stamp text="= 물량" x={520} y={150} lf={lf} at={28} size={110} rot={-5} color="#2F9E44" />
    <Stamp text="(비교의 눈금)" x={80} y={600} lf={lf} at={46} size={56} rot={3} color="#E8590C" /></Panel>},
  // ⑦ 값만 봤다 (석 장 가격표, 물량 칸 ???)
  {gap: 6, render: (lf, f) => <Panel bg="#E8E4F5" f={f} lf={lf}>
    {[['가', '3,200만', 50], ['나', '5,100만', 365], ['다', '8,400만', 680]].map(([n, p, x], i) => lf < i * 3 ? null :
      <div key={n as string} style={{position: 'absolute', left: x as number, top: 25, width: 290, background: '#fff', border: `6px solid ${LINE}`, borderRadius: 20, padding: '16px 10px', textAlign: 'center'}}>
        <div style={{fontSize: 38, fontWeight: 700, color: LINE}}>{n}</div><div style={{fontSize: 62, fontWeight: 700, color: LINE}}>{p}</div>
        <div style={{fontSize: 44, fontWeight: 700, color: '#E03131', marginTop: 8}}>물량 ???</div></div>)}
    <Duo wife="Solemn" hus="Concerned" lf={lf} bob={2} />
    <Stamp text="값만 봤다" x={300} y={292} lf={lf} at={22} size={70} rot={-3} color="#C2255C" /></Panel>},
  // ⑧ 사과 비유: 상자 셋, 몇 개인지 가려짐
  {gap: 6, render: (lf, f) => <Panel bg="#E3F4E1" f={f} lf={lf}>
    <Crate x={20} y={40} price="3,200원" lf={lf} at={0} /><Crate x={360} y={60} price="5,100원" lf={lf} at={5} /><Crate x={700} y={40} price="8,400원" lf={lf} at={10} />
    <P who={HUS} body="Hoodie" face="Suspicious" x={60} y={520} w={300} bob={3} f={lf} />
    <Stamp text="(이야기용 예시)" x={440} y={470} lf={lf} at={14} size={40} rot={0} color="#7A3E00" />
    <Stamp text={'사과 값만\n비교 중'} x={420} y={560} lf={lf} at={26} size={80} rot={-4} color="#E03131" /></Panel>},
  // ⑨ 타일왕이 지나가는 말: 도면. 대사 끝에 「오 와오」
  {gap: 35, sfx: [['m_ohwao', D(9) + 1, 0.35]], render: (lf, f) => <Panel bg="#EAF6EE" f={f} lf={lf} scene="cafe">
    <P who={TILEKING} body="Turtleneck" face="Smile" x={540} y={400} w={420} flip bob={2} f={lf} />
    <div style={{position: 'absolute', left: 60, top: 150, width: 640, background: '#fff', border: `6px solid ${LINE}`, borderRadius: 24, padding: '22px 30px', fontSize: 50, fontWeight: 700, color: LINE, lineHeight: 1.3}}>수량은 <span style={{background: '#FFE066', padding: '0 8px'}}>도면</span>으로{'\n'}뽑습니다</div>
    <Stamp text="(지나가는 말)" x={90} y={470} lf={lf} at={22} size={64} rot={-4} color="#7048E8" />
    <P who={WIFE} body="Sweater" face="Cute" x={30} y={620} w={240} bob={3} f={lf} /><P who={HUS} body="Hoodie" face="Cheeky" x={290} y={640} w={230} bob={3} f={lf + 4} /></Panel>},
  // ⑩ 메모: 도면 → 수량
  {gap: 6, render: (lf, f) => <Panel bg="#FFF6D6" f={f} lf={lf}>
    <div style={{position: 'absolute', left: 80, top: 60, width: 640, height: 420, background: '#FBFAF6', border: `6px solid ${LINE}`, transform: 'rotate(-2deg)', padding: '30px 40px', boxSizing: 'border-box'}}>
      <div style={{fontSize: 58, fontWeight: 700, color: LINE}}>메모</div>
      <div style={{fontSize: 66, fontWeight: 700, color: LINE, marginTop: 20}}>도면 → 수량</div>
      <div style={{fontSize: 44, fontWeight: 700, color: '#E03131', marginTop: 24}}>{lf < 20 ? '' : '(일단 적음)'}</div></div>
    <P who={HUS} body="Hoodie" face="SmileBig" x={620} y={430} w={400} flip bob={3} f={lf} />
    <Stamp text="일단 메모" x={90} y={600} lf={lf} at={14} size={100} rot={-4} color="#2F9E44" />
    <P who={WIFE} body="Sweater" face="Smile" x={30} y={700} w={200} bob={2} f={lf} /></Panel>},
  // ⑪ 세 걸음 반: 발자국 세 개 + 반쪽
  {gap: 6, render: (lf, f) => <Panel bg="#F6E7CE" f={f} lf={lf} scene="room">
    <div style={{position: 'absolute', left: 120, top: 380, width: 780, height: 260, background: '#CFE6EE', border: `8px solid ${LINE}`, borderRadius: 8}} />
    <Foot x={170} y={420} rot={90} lf={lf} at={4} /><Foot x={340} y={470} rot={90} lf={lf} at={12} /><Foot x={510} y={420} rot={90} lf={lf} at={20} /><Foot x={680} y={470} rot={90} half lf={lf} at={28} />
    <Stamp text={'세 걸음 반'} x={250} y={40} lf={lf} at={34} size={100} rot={-4} color="#1B2238" />
    <Stamp text="(공식 단위 아님)" x={500} y={700} lf={lf} at={52} size={54} rot={3} color="#E03131" />
    <P who={WIFE} body="Sweater" face="Suspicious" x={20} y={640} w={230} bob={2} f={lf} /></Panel>},
  // ⑫ 끝: 우리도 모르잖아
  {gap: 10, render: (lf, f) => <Panel bg="#1B2238" f={f} lf={lf}>
    <Duo wife="Solemn" hus="Concerned" lf={lf} bob={2} />
    <Stamp text="몇 제곱미터?" x={130} y={30} lf={lf} at={6} size={130} rot={-3} color="#FFD43B" />
    <Stamp text="(우리 집 욕실 타일)" x={250} y={190} lf={lf} at={34} size={52} rot={2} color="#fff" /></Panel>},
]};
