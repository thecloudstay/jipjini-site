// 본편 6화 「문자 석 통 보냈더니 숫자 답은 0개」
// 조사: mk/research/2026-11-28-스토리보드-짜는-법.md, mk/research/2026-11-28-효과-쓰는-법.md · 스토리보드: mk/storyboard/s06.md
// 요약: 갈고리(답장 세 건, 숫자는 없다) → 회상(사흘 전 문자 석 통) → 답장 석 장(방문하세요·현장마다·전달해 둠) → 통장 암산·기절 → 칠판 숫자가 그립다 → 「문자로는 안 되겠다, 발품」으로 7화에 넘김.
//   밈 소리는 헐(1번 끝)·노 일(8번 끝) 둘만, 대사가 끝난 자리·음량 0.35. 배경음 sneaky → talk(대사가 많아 느린 곡 위주).
// 음성 나오면 길이 교체: s06_narr.json 의 dur 는 글자 수로 잡은 추정값(4.6프레임×글자+12). mk/tts_out 소리가 나오면 s06_01.wav… 길이로 바꾼다. 밈 자리는 dur 에서 따라 계산한다.
// 틀: ../Toon.tsx (끝 화면 큰 로고·jipjini.com 포함). 규칙: .claude/skills/jj-marketing/SKILL.md, 진행: mk/분투기_진행상황.md
// 화자: 통장(Charon) 1·3·7·10·11번, 새신랑(Puck) 2·4·5·6·8·9·12번. 5화(새신랑 화자)와 다르게 통장이 이끈다. 새댁은 이번 화에 나오지 않는다.
// 숫자: 칠판의 베란다 세 숫자는 5화에서 이어지는 이야기용 예시. 사이트 통계는 쓰지 않음. 업체 이름은 「가·나·다」로만.
// 3화에서 이어진다: 석 장 업체에 수량을 묻는 문자. 집지니는 아직 나오지 않는다(발품 단계).
import React from 'react';
import {Ep, Stamp} from '../Toon';
import {Panel, P, Bubble, HUS, LINE, PW} from '../ToonKit';
import narr from './s06_narr.json';

const ST = '고객 여정을 재구성한 이야기 · 숫자는 이야기용 예시';
const D = (k: number) => (narr as Record<string, {dur: number}>)[String(k)].dur;   // 밈 소리는 대사가 끝난 자리에 놓는다

// 통장(병맛 인물): s03 과 같은 얼굴 달린 통장. s 크기, amp 떨림, faint 기절(눈이 ×, 옆으로 쓰러짐)
const Bank: React.FC<{lf: number; x?: number; y?: number; s?: number; amp?: number; faint?: boolean}> = ({lf, x = 300, y = 250, s = 1, amp = 6, faint}) => <svg width={PW} height={900} style={{position: 'absolute', left: 0, top: 0}}>
  <g transform={`translate(${x + Math.sin(lf / 2) * amp * s},${y + Math.cos(lf / 3) * amp * 0.8 * s}) scale(${s}) rotate(${faint ? 78 : -6} 210 150)`}>
    <rect x={0} y={0} width={420} height={300} rx={14} fill="#CFE8D5" stroke={LINE} strokeWidth={8} />
    <rect x={0} y={0} width={420} height={70} rx={14} fill="#2F9E44" stroke={LINE} strokeWidth={8} />
    <text x={26} y={50} fontSize={38} fontWeight={700} fill="#fff" fontFamily="P">우리 통장</text>
    {faint ? <path d="M120 140 l40 40 M160 140 l-40 40 M260 140 l40 40 M300 140 l-40 40" stroke={LINE} strokeWidth={9} strokeLinecap="round" />
      : <><circle cx={140} cy={160} r={16} fill={LINE} /><circle cx={280} cy={160} r={16} fill={LINE} /><path d="M120 120 l40 14 M300 120 l-40 14" stroke={LINE} strokeWidth={7} strokeLinecap="round" /></>}
    {faint ? <path d="M170 240 q40 -26 80 0" stroke={LINE} strokeWidth={8} fill="none" strokeLinecap="round" />
      : <ellipse cx={210} cy={235} rx={46} ry={lf % 8 < 4 ? 30 : 20} fill="#7a1f1f" stroke={LINE} strokeWidth={6} />}
    {!faint && <path d="M118 185 q-8 26 0 44 M300 185 q8 26 0 44" stroke="#4DABF7" strokeWidth={10} strokeLinecap="round" fill="none" />}
  </g></svg>;
// 알림 한 줄(휴대폰 위에 뜨는 막대)
const Note: React.FC<{x: number; y: number; w?: number; name: string; msg: string; c: string; lf: number; at: number}> = ({x, y, w = 900, name, msg, c, lf, at}) => lf < at ? null :
  <div style={{position: 'absolute', left: x, top: y, width: w, height: 74, boxSizing: 'border-box', display: 'flex', alignItems: 'center', gap: 18, padding: '0 22px', background: '#fff', border: `5px solid ${LINE}`, borderRadius: 22, fontSize: 36, fontWeight: 700, color: LINE, transform: `translateY(${Math.max(0, 22 - (lf - at) * 5)}px)`}}>
    <span style={{width: 46, height: 46, borderRadius: 23, background: c, border: `4px solid ${LINE}`, flex: 'none'}} /><span style={{flex: 'none'}}>{name}</span><span style={{flex: 1, textAlign: 'right'}}>{msg}</span></div>;
// 칠판(5화에서 이어진 숫자). 흰 분필 글씨
const Board: React.FC<{x: number; y: number; w: number; h: number; fs?: number; big?: boolean}> = ({x, y, w, h, fs = 42, big}) =>
  <div style={{position: 'absolute', left: x, top: y, width: w, height: h, boxSizing: 'border-box', background: '#2F5D46', border: `8px solid #8B5E3C`, outline: `4px solid ${LINE}`, color: '#fff', fontSize: fs, fontWeight: 700, padding: `${fs * 0.4}px ${fs * 0.6}px`, lineHeight: 1.35}}>
    <div>{'욕실  가로 1.6 · 세로 2.1'}</div><div>{'높이  2.3 / 2.4'}</div><div style={{color: '#FFE066'}}>{'베란다  3.1 / 3.4 / 3.3'}</div>{big && <div style={{marginTop: 6}}>{'(숫자가 이렇게나 많다)'}</div>}</div>;
// 업체 답장 카드(말풍선 모양 문자 화면). 「숫자 칸」은 비어 있다
const Reply: React.FC<{x: number; y: number; w: number; h: number; rot?: number; name: string; msg: string; c: string; lf: number}> = ({x, y, w, h, rot = 0, name, msg, c, lf}) =>
  <div style={{position: 'absolute', left: x, top: y, width: w, height: h, boxSizing: 'border-box', transform: `rotate(${rot}deg) scale(${Math.min(1, 0.85 + lf * 0.03)})`, background: '#fff', border: `6px solid ${LINE}`, borderRadius: 30, overflow: 'hidden', boxShadow: '10px 12px 0 rgba(0,0,0,.18)'}}>
    <div style={{background: c, borderBottom: `6px solid ${LINE}`, padding: '12px 28px', fontSize: 44, fontWeight: 700, color: LINE}}>{name}</div>
    <div style={{padding: '26px 30px 0', fontSize: 58, fontWeight: 700, color: LINE, lineHeight: 1.3, whiteSpace: 'pre-line'}}>{msg}</div>
    <div style={{position: 'absolute', left: 30, bottom: 20, right: 30, display: 'flex', alignItems: 'center', gap: 16, fontSize: 40, fontWeight: 700, color: LINE}}>
      <span>숫자</span><span style={{flex: 1, height: 44, background: '#FFE3E3', borderBottom: `4px dashed ${LINE}`}} /><span style={{color: '#D9342B'}}>0개</span></div></div>;

export const s06: Ep = {id: 's06', series: '신혼집 인테리어 분투기 · 제6화', tag: ST, pre: 's06_', narr, turn: 7, bgm: ['sneaky', 'talk'], next: '직접 만나서 물어보자,\n그게 발품이었다', cuts: [
  // ① 갈고리: 답장 세 건(알림 세 줄), 통장이 떨며 「숫자가 없어요」. 대사 끝에 「헐」(음량 0.35)
  {gap: 34, sfx: [['k_heol', D(1) + 1, 0.35]], render: (lf, f) => <Panel bg="#1B2238" f={f} lf={lf}>
    <Note x={60} y={24} name="가" msg="답장이 왔습니다" c="#FFD43B" lf={lf} at={0} />
    <Note x={60} y={110} name="나" msg="답장이 왔습니다" c="#FF8FB8" lf={lf} at={3} />
    <Note x={60} y={196} name="다" msg="답장이 왔습니다" c="#8CE99A" lf={lf} at={6} />
    <Bank lf={lf} x={40} y={330} s={0.72} amp={9} />
    <Bubble text={'숫자가…\n없어요.'} x={420} y={340} f={lf} at={8} size={64} />
    <Board x={300} y={640} w={690} h={220} fs={36} />
    <Stamp text="(답장 3건)" x={30} y={650} lf={lf} at={26} size={52} rot={-6} color="#FFD43B" /></Panel>},
  // ② 회상: 사흘 전 문자를 석 장 업체에(전송 세 번)
  {gap: 8, render: (lf, f) => <Panel bg="#E3F1FB" f={f} lf={lf} scene="room">
    <div style={{position: 'absolute', left: 330, top: 40, width: 360, height: 640, boxSizing: 'border-box', background: '#fff', border: `8px solid ${LINE}`, borderRadius: 44, padding: '34px 24px'}}>
      <div style={{marginLeft: 'auto', width: 290, boxSizing: 'border-box', background: '#B8F2C8', border: `5px solid ${LINE}`, borderRadius: 26, padding: '14px 18px', fontSize: 38, fontWeight: 700, color: LINE, lineHeight: 1.3}}>{'욕실 타일\n몇 제곱미터\n기준인가요?'.split('\n').map((t) => <div key={t}>{t}</div>)}</div>
      <div style={{marginTop: 28, display: 'flex', gap: 12, justifyContent: 'center'}}>{['가', '나', '다'].map((n, i) => lf >= 10 + i * 6 && <span key={n} style={{width: 80, height: 80, borderRadius: 40, background: ['#FFD43B', '#FF8FB8', '#8CE99A'][i], border: `5px solid ${LINE}`, display: 'inline-flex', alignItems: 'center', justifyContent: 'center', fontSize: 40, fontWeight: 700, color: LINE}}>{n}</span>)}</div>
      <div style={{marginTop: 30, height: 70, borderRadius: 35, background: '#2F9E44', border: `5px solid ${LINE}`, textAlign: 'center', lineHeight: '60px', fontSize: 38, fontWeight: 700, color: '#fff'}}>전송 ×3</div></div>
    <P who={HUS} body="Hoodie" face="SmileBig" x={20} y={470} w={280} bob={3} f={lf} />
    <Stamp text="사흘 전" x={715} y={30} lf={lf} at={4} size={80} rot={5} color="#1971C2" />
    <Stamp text={'(당당하게\n보냈다)'} x={720} y={350} lf={lf} at={26} size={50} rot={-4} /></Panel>},
  // ③ 사흘 걸렸다(달력 석 칸에 하나씩 ×), 숫자는 0
  {gap: 8, render: (lf, f) => <Panel bg="#FFF6D6" f={f} lf={lf}>
    {['하루', '이틀', '사흘'].map((t, i) => <div key={t} style={{position: 'absolute', left: 50 + i * 315, top: 40, width: 270, height: 230, boxSizing: 'border-box', background: '#fff', border: `6px solid ${LINE}`, borderRadius: 18, textAlign: 'center', fontSize: 66, fontWeight: 700, color: LINE, paddingTop: 22}}>{t}
      {lf >= 6 + i * 9 && <span style={{position: 'absolute', left: 0, top: 88, width: '100%', fontSize: 120, lineHeight: '130px', color: '#E03131', WebkitTextStroke: `6px #fff`, paintOrder: 'stroke fill'}}>{i < 2 ? '×' : '!'}</span>}</div>)}
    <Bank lf={lf} x={40} y={330} s={0.7} amp={5} />
    <Stamp text={'(답장 속도:\n사흘)'} x={400} y={340} lf={lf} at={30} size={66} rot={4} />
    <Stamp text="숫자 0개" x={470} y={640} lf={lf} at={48} size={96} rot={-5} color="#D9342B" /></Panel>},
  // ④ 가 업체 답장: 방문하시면
  {gap: 8, render: (lf, f) => <Panel bg="#FFF0C2" f={f} lf={lf}>
    <Reply x={50} y={40} w={920} h={450} rot={-1.5} name="가 인테리어" msg={'방문하시면\n안내해 드릴게요~'} c="#FFD43B" lf={lf} />
    <P who={HUS} body="Hoodie" face="Blank" x={690} y={560} w={290} flip bob={3} f={lf} />
    <Stamp text="(친절하긴 함)" x={50} y={640} lf={lf} at={24} size={64} rot={-4} color="#2F9E44" /></Panel>},
  // ⑤ 나 업체 답장: 현장마다 달라서
  {gap: 8, render: (lf, f) => <Panel bg="#FFE0EC" f={f} lf={lf}>
    <Reply x={50} y={40} w={920} h={450} rot={1.5} name="나 건설" msg={'현장마다\n달라서요~'} c="#FF8FB8" lf={lf} />
    <P who={HUS} body="Hoodie" face="Concerned" x={40} y={560} w={290} bob={3} f={lf} />
    <Stamp text={'(현장마다 = 비밀)'} x={330} y={650} lf={lf} at={24} size={60} rot={3} color="#7048E8" /></Panel>},
  // ⑥ 다 업체 답장: 사장님께 전달. 읽음 표시 1
  {gap: 8, render: (lf, f) => <Panel bg="#DDF3E4" f={f} lf={lf}>
    <Reply x={50} y={40} w={920} h={450} rot={-1} name="다 종합" msg={'사장님께\n전달해 둘게요~'} c="#8CE99A" lf={lf} />
    <P who={HUS} body="Hoodie" face="Tired" x={690} y={560} w={290} flip bob={2} f={lf} />
    <Stamp text="읽음 1" x={60} y={560} lf={lf} at={18} size={70} rot={-3} color="#1971C2" />
    <Stamp text={'(그 뒤로\n소식 없음)'} x={330} y={640} lf={lf} at={36} size={56} rot={4} /></Panel>},
  // ⑦ 전환: 통장이 계산기를 두드린다(0×0×0=0). 대사 끝에 쿵
  {gap: 22, sfx: [['thud', D(7) + 2, 0.4]], render: (lf, f) => <Panel bg="#243353" f={f} lf={lf}>
    <Bank lf={lf} x={50} y={300} s={0.8} amp={7 + Math.min(lf, 60) * 0.1} />
    <div style={{position: 'absolute', left: 400, top: 80, width: 580, height: 520, boxSizing: 'border-box', background: '#DDE3EA', border: `8px solid ${LINE}`, borderRadius: 26, padding: 26}}>
      <div style={{height: 150, background: '#C9F0C9', border: `6px solid ${LINE}`, borderRadius: 12, textAlign: 'right', fontSize: 62, fontWeight: 700, color: LINE, padding: '34px 22px'}}>{lf < 20 ? '0 × 0 × 0' : '0 × 0 × 0 = 0'}</div>
      <div style={{display: 'flex', flexWrap: 'wrap', gap: 16, marginTop: 24}}>{['7', '8', '9', '4', '5', '6', '0', '0', '0'].map((n, i) => <span key={i} style={{width: 150, height: 74, background: n === '0' ? '#FFE066' : '#fff', border: `5px solid ${LINE}`, borderRadius: 14, textAlign: 'center', lineHeight: '64px', fontSize: 44, fontWeight: 700, color: LINE}}>{n}</span>)}</div></div>
    <Stamp text="(암산 중…)" x={50} y={640} lf={lf} at={10} size={64} rot={-5} color="#74C0FC" />
    <Stamp text={'영 곱하기\n영은… 영'} x={560} y={660} lf={lf} at={34} size={64} rot={4} color="#FFD43B" /></Panel>},
  // ⑧ 통장 기절. 답장 석 장 모두 숫자 0. 대사 끝에 「노 일」(음량 0.35)
  {gap: 26, sfx: [['m_no1', D(8) + 1, 0.35]], render: (lf, f) => <Panel bg="#FFD8D8" f={f} lf={lf}>
    <Bank lf={lf} x={80} y={470} s={0.6} amp={0} faint />
    {['가', '나', '다'].map((n, i) => lf >= 4 + i * 6 && <div key={n} style={{position: 'absolute', left: 50 + i * 315, top: 50, width: 270, height: 230, boxSizing: 'border-box', background: '#fff', border: `6px solid ${LINE}`, borderRadius: 18, textAlign: 'center', fontSize: 50, fontWeight: 700, color: LINE, paddingTop: 22}}>{n} 업체답장<div style={{fontSize: 100, color: '#D9342B', lineHeight: 1.2}}>0개</div></div>)}
    <P who={HUS} body="Hoodie" face="ConcernedFear" x={640} y={430} w={340} flip bob={3} f={lf} />
    <Stamp text="(기절)" x={400} y={460} lf={lf} at={26} size={90} rot={-6} color="#7048E8" />
    <Stamp text="합계 0개" x={380} y={680} lf={lf} at={44} size={84} rot={4} /></Panel>},
  // ⑨ 5화 칠판 숫자가 차라리 다정했다
  {gap: 8, render: (lf, f) => <Panel bg="#E3F1FB" f={f} lf={lf} scene="room">
    <Board x={90} y={70} w={840} h={380} fs={54} />
    <P who={HUS} body="Hoodie" face="Smile" x={60} y={500} w={320} bob={3} f={lf} />
    <Stamp text="숫자가 있다!" x={410} y={540} lf={lf} at={10} size={96} rot={-4} color="#2F9E44" />
    <Stamp text="(칠판이 그리워졌다)" x={400} y={730} lf={lf} at={36} size={52} rot={3} /></Panel>},
  // ⑩ 숫자 없는 답장인데 알림은 세 번(울림 세 줄)
  {gap: 8, render: (lf, f) => <Panel bg="#243353" f={f} lf={lf}>
    <Bank lf={lf} x={60} y={150} s={0.8} amp={5} />
    {[0, 1, 2].map((i) => lf >= 6 + i * 12 && <div key={i} style={{position: 'absolute', left: 520 + i * 40, top: 120 + i * 20, width: 400 - i * 60, height: 400 - i * 60, borderRadius: '50%', border: `10px solid #FFD43B`, opacity: 1 - i * 0.25}} />)}
    <Stamp text="삐릭 ×3" x={560} y={290} lf={lf} at={6} size={96} rot={-5} color="#FFD43B" />
    <Stamp text="(알림만 성실함)" x={80} y={620} lf={lf} at={34} size={66} rot={3} color="#74C0FC" /></Panel>},
  // ⑪ 떨고 싶은데 떨 숫자가 없다
  {gap: 8, render: (lf, f) => <Panel bg="#1B2238" f={f} lf={lf}>
    <Bank lf={lf} x={290} y={250} s={1} amp={14} />
    <Bubble text={'떨 숫자…\n주세요.'} x={40} y={50} f={lf} at={4} size={58} />
    <div style={{position: 'absolute', left: 60, top: 640, width: 900, height: 130, boxSizing: 'border-box', background: '#fff', border: `6px solid ${LINE}`, borderRadius: 18, fontSize: 56, fontWeight: 700, color: LINE, display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 28}}><span>떨 숫자</span><span style={{width: 220, height: 56, background: '#FFE3E3', borderBottom: `4px dashed ${LINE}`}} /><span style={{color: '#D9342B'}}>0개</span></div>
    <Stamp text="(떨 거리 없음)" x={290} y={785} lf={lf} at={26} size={58} rot={5} color="#74C0FC" /></Panel>},
  // ⑫ 끝: 문자로는 안 되겠다, 발품
  {gap: 10, render: (lf, f) => <Panel bg="#FFE1C4" f={f} lf={lf} fx="rays">
    <P who={HUS} body="Hoodie" face="Driven" x={290} y={200} w={460} bob={3} f={lf} />
    <Stamp text="발품" x={60} y={50} lf={lf} at={6} size={170} rot={-5} color="#E8590C" />
    <Stamp text="(운동화 끈 조이는 중)" x={170} y={775} lf={lf} at={34} size={56} rot={2} color="#1971C2" /></Panel>},
]};
