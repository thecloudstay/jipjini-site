// 본편 11화 「전화 다섯 통, 같은 질문, 다른 답 다섯」
// 조사: mk/research/2026-11-28-스토리보드-짜는-법.md, mk/research/2026-11-28-효과-쓰는-법.md · 스토리보드: mk/storyboard/s11.md
// 요약: 갈고리(전화기 다섯 대가 동시에 울림 + 타일왕 「질문은 한 줄만」) → 곤란(다섯 곳 답이 18·22·평·현장·대기음) → 전환(숫자로 답한 곳은 2/5, 배경음 긴장으로) → 질문(두 숫자마저 다르다) → 타일왕 「기준이 없는 겁니다」로 12화에 넘김.
//  밈·효과음은 대사가 끝난 자리, 음량 0.35, 두 개(뭐라고·오 와오). 기획표의 「뭐야(k_mwoya)」는 2.2초라 길이를 줄이려 뜻이 같은 짧은 「뭐라고(k_mworago)」로 바꿨다. 곡은 대화(talk) → 긴장(tense).
// 음성 나오면 길이 교체: s11_narr.json 의 dur 는 글자 수로 잡은 추정값. 밈 소리 자리는 dur 에서 따라 계산한다(gap 은 밈 길이 + 4프레임 이상).
// 틀: ../Toon.tsx (끝 화면 큰 로고·jipjini.com 포함). 규칙: .claude/skills/jj-marketing/SKILL.md, 진행: mk/분투기_진행상황.md
// 화자: 타일왕(Algenib) 1·5·9·12번 · 새댁(Laomedeia) 2·4·7·10번 · 새신랑(Puck) 3·6·8·11번. 10화(새댁 화자)와 다르게.
// 스토리보드: ①전화기 다섯 대 + 「질문은 한 줄만」 ②카페 대본 한 줄 ③1번 18 ④2번 22 ⑤차이 4(타일왕) ⑥3번 평으로 ⑦4번 현장 가야 ⑧5번 대기음 ⑨5곳 중 2곳(전환) ⑩18≠22 ⑪우리 질문이 이상한가 ⑫「기준이 없는 겁니다」 → 다음 화
// 숫자: 18·22제곱미터와 차이 4는 이야기용 예시(대본·화면에 표기). 합 맞음: 22 - 18 = 4, 다섯 곳 중 숫자 답 두 곳(점수판에 18·22·0·0·0). 사이트 통계는 쓰지 않음.
// 웃음: 전화기 번호표 줄서기 · 점수판 18/22/0/0/0 · 「검색부터 하고 오세요」 취소선(복선 되풀이) · 대기음 멘트. 집지니는 아직 나오지 않는다.
import React from 'react';
import {interpolate} from 'remotion';
import {Ep, Duo, Stamp} from '../Toon';
import {Panel, P, Bubble, WIFE, HUS, TILEKING, LINE, PW, PH, C} from '../ToonKit';
import narr from './s11_narr.json';

const ST = '고객 여정을 재구성한 이야기 · 면적·답변은 이야기용 예시';
const D = (k: number) => (narr as Record<string, {dur: number}>)[String(k)].dur;   // 밈 소리는 대사가 끝난 자리에 놓는다

// 전화기 한 대(번호표 달림, 울리면 떨림)
const Phone: React.FC<{x: number; y: number; n: number; lf: number; ring?: boolean}> = ({x, y, n, lf, ring = true}) =>
  <svg style={{position: 'absolute', left: x, top: y}} width={180} height={290} viewBox="0 0 180 290"><g transform={ring ? `rotate(${Math.sin((lf + n * 3) * 1.3) * 5} 90 160)` : undefined}>
    <rect x={20} y={40} width={140} height={230} rx={22} fill="#fff" stroke={LINE} strokeWidth={7} /><rect x={36} y={66} width={108} height={130} rx={10} fill="#BDE3FF" stroke={LINE} strokeWidth={5} />
    <circle cx={90} cy={232} r={16} fill={LINE} />
    {ring && <path d="M10 70 q-14 20 0 40 M170 70 q14 20 0 40 M-4 60 q-24 30 0 60 M184 60 q24 30 0 60" stroke="#E03131" strokeWidth={7} fill="none" strokeLinecap="round" opacity={lf % 8 < 5 ? 1 : 0.35} />}
    <circle cx={140} cy={44} r={34} fill="#FFD43B" stroke={LINE} strokeWidth={6} /><text x={140} y={58} textAnchor="middle" fontSize={44} fontWeight={700} fill={LINE} fontFamily="P">{n}</text></g></svg>;

type Row = {v: string; note: string; show: boolean; mark?: 'ok' | 'no'; hl?: boolean};
// 점수판: 번호표 · 답한 제곱미터(전광판 숫자) · 한마디. 답이 숫자가 아니면 0
const Board: React.FC<{rows: Row[]; y?: number}> = ({rows, y = 30}) => <div style={{position: 'absolute', left: 40, top: y, width: 940}}>
  {rows.map((r, i) => <div key={i} style={{display: 'flex', alignItems: 'center', height: 90, marginBottom: 8, background: '#fff', border: `5px solid ${r.hl ? '#E03131' : LINE}`, borderRadius: 14, padding: '0 16px', gap: 18, boxSizing: 'border-box'}}>
    <span style={{width: 58, height: 58, borderRadius: 29, background: '#FFD43B', border: `5px solid ${LINE}`, display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 38, fontWeight: 700, color: LINE, boxSizing: 'border-box'}}>{i + 1}</span>
    <span style={{width: 340, height: 70, background: '#1B1B1B', borderRadius: 8, display: 'flex', alignItems: 'center', justifyContent: 'flex-end', padding: '0 18px', fontSize: 64, fontWeight: 700, color: '#FFE066', boxSizing: 'border-box'}}>{r.show ? <>{r.v}<span style={{fontSize: 34, marginLeft: 8}}>제곱미터</span></> : <span style={{opacity: 0.4}}>--</span>}</span>
    <span style={{flex: 1, fontSize: 48, fontWeight: 700, color: LINE, whiteSpace: 'nowrap'}}>{r.show ? r.note : ''}</span>
    {r.mark && <span style={{fontSize: 64, fontWeight: 700, color: r.mark === 'ok' ? '#2F9E44' : '#E03131', width: 70, textAlign: 'center'}}>{r.mark === 'ok' ? 'O' : 'X'}</span>}</div>)}</div>;
const ROWS: Row[] = [{v: '18', note: '십팔이요', show: false}, {v: '22', note: '이십이요', show: false}, {v: '0', note: '평으로 하죠', show: false}, {v: '0', note: '현장 가야 앎', show: false}, {v: '0', note: '♪ 대기음', show: false}];
const rw = (n: number, extra: Partial<Row>[] = []): Row[] => ROWS.map((r, i) => ({...r, show: i < n, ...(extra[i] ?? {})}));

export const s11: Ep = {id: 's11', series: '신혼집 인테리어 분투기 · 제11화', tag: ST, pre: 's11_', narr, turn: 9, bgm: ['talk', 'tense'], next: '평당 120만 원인데\n총액은 6,100만 원', cuts: [
  // ① 갈고리: 전화기 다섯 대가 동시에 울린다 + 타일왕 「질문은 한 줄만」
  {gap: 5, render: (lf, f) => <Panel bg="#FFF3BF" f={f} lf={lf} fx="dots">
    {[0, 1, 2, 3, 4].map((i) => <Phone key={i} x={20 + i * 196} y={20} n={i + 1} lf={lf} />)}
    <P who={TILEKING} body="Turtleneck" face="Serious" x={330} y={340} w={560} bob={2} f={lf} />
    <Bubble text={'한 줄\n만!'} x={30} y={430} f={lf} at={4} size={76} shout />
    <Stamp text="(전화기 다섯 대)" x={40} y={790} lf={lf} at={22} size={48} rot={-2} color="#C2255C" /></Panel>},
  // ② 카페에 올라온 전화 대본 한 줄
  {gap: 5, render: (lf, f) => <Panel bg="#EAF6EE" f={f} lf={lf} scene="cafe">
    <div style={{position: 'absolute', left: 60, top: 110, width: 900, boxSizing: 'border-box', background: '#fff', border: `6px solid ${LINE}`, borderRadius: 14, padding: '18px 26px', boxShadow: '8px 10px 0 rgba(0,0,0,.18)'}}>
      <div style={{fontSize: 34, fontWeight: 700, color: '#2B6E3A'}}>타일왕의 전화 대본 · 한 줄</div>
      <div style={{fontSize: 52, fontWeight: 700, color: LINE, marginTop: 8, lineHeight: 1.3, whiteSpace: 'pre-line'}}>Q. 욕실 타일,{'\n'}몇 제곱미터 기준인가요?</div></div>
    <P who={WIFE} body="Sweater" face="Driven" x={30} y={470} w={400} bob={3} f={lf} />
    <P who={HUS} body="Hoodie" face="SmileBig" x={600} y={480} w={400} flip bob={3} f={lf + 4} />
    <Stamp text="전화 다섯 통 출발" x={190} y={360} lf={lf} at={6} size={74} rot={-2} color="#E8590C" />
    <Stamp text="(대본 그대로 읽음)" x={330} y={790} lf={lf} at={28} size={46} rot={2} color="#3d382f" /></Panel>},
  // ③ 1번: 십팔 제곱미터
  {gap: 5, render: (lf, f) => <Panel bg="#FFF8E1" f={f} lf={lf}>
    <Board rows={rw(1)} />
    <P who={HUS} body="Hoodie" face="Calm" x={330} y={570} w={360} bob={2} f={lf} />
    <Stamp text="(받아 적는 중)" x={30} y={720} lf={lf} at={26} size={44} rot={-3} color="#7048E8" /></Panel>},
  // ④ 2번: 이십이 제곱미터
  {gap: 5, render: (lf, f) => <Panel bg="#FFF8E1" f={f} lf={lf}>
    <Board rows={rw(2)} />
    <P who={WIFE} body="Sweater" face="Concerned" x={330} y={570} w={360} bob={2} f={lf} />
    <Stamp text="(어? 다르네?)" x={30} y={680} lf={lf} at={26} size={52} rot={-4} color="#C2255C" /></Panel>},
  // ⑤ 타일왕: 사 제곱미터나 차이
  {gap: 5, render: (lf, f) => <Panel bg="#FFE3E3" f={f} lf={lf}>
    <Board rows={rw(2, [{hl: true}, {hl: true}])} />
    <P who={TILEKING} body="Turtleneck" face="Serious" x={560} y={560} w={400} bob={2} f={lf} />
    <Stamp text="차이 4㎡" x={30} y={590} lf={lf} at={10} size={92} rot={-4} />
    <Stamp text="(같은 욕실)" x={60} y={770} lf={lf} at={34} size={46} rot={2} color="#3d382f" /></Panel>},
  // ⑥ 3번: 평으로 하자며 숫자를 안 줌. 대사 끝에 「뭐라고」
  {gap: 39, sfx: [['k_mworago', D(6) + 1, 0.35]], render: (lf, f) => <Panel bg="#FFF8E1" f={f} lf={lf}>
    <Board rows={rw(3)} />
    <P who={HUS} body="Hoodie" face="Contempt" x={560} y={560} w={400} flip bob={2} f={lf} />
    <Stamp text="평? 몇 평?" x={30} y={590} lf={lf} at={10} size={88} rot={-4} color="#7048E8" />
    <Stamp text="(숫자 0개)" x={60} y={770} lf={lf} at={34} size={46} rot={2} /></Panel>},
  // ⑦ 4번: 현장에 와야 안다
  {gap: 5, render: (lf, f) => <Panel bg="#FFF8E1" f={f} lf={lf}>
    <Board rows={rw(4)} />
    <P who={WIFE} body="Sweater" face="Tired" x={560} y={560} w={400} flip bob={2} f={lf} />
    <Stamp text="현장 와야 앎" x={30} y={590} lf={lf} at={10} size={80} rot={-3} />
    <Stamp text="(전화는 왜 걸었지)" x={40} y={770} lf={lf} at={34} size={44} rot={2} color="#7048E8" /></Panel>},
  // ⑧ 5번: 통화 대기음만 한참
  {gap: 14, render: (lf, f) => <Panel bg="#FFF8E1" f={f} lf={lf}>
    <Board rows={rw(5)} />
    <P who={HUS} body="Hoodie" face="Tired" x={560} y={560} w={400} flip bob={2} f={lf} />
    <div style={{position: 'absolute', left: 340, top: 580 + Math.sin(lf / 4) * 8, fontSize: 90, fontWeight: 700, color: '#7048E8', opacity: interpolate(lf, [0, 12], [0, 1], C)}}>♪ ♫</div>
    <Stamp text="따라라라~" x={30} y={590} lf={lf} at={8} size={76} rot={-3} color="#7048E8" />
    <Stamp text={'(고객님의 전화는\n소중합니다)'} x={30} y={730} lf={lf} at={34} size={38} rot={2} color="#3d382f" /></Panel>},
  // ⑨ 전환: 다섯 곳 중 숫자 답은 두 곳(O 둘, X 셋). 「검색부터 하고 오세요」 취소선(복선 되풀이)
  {gap: 5, render: (lf, f) => <Panel bg="#FFD8D8" f={f} lf={lf}>
    <Board rows={rw(5, [{mark: 'ok'}, {mark: 'ok'}, {mark: 'no'}, {mark: 'no'}, {mark: 'no'}])} />
    <P who={TILEKING} body="Turtleneck" face="Serious" x={600} y={580} w={380} bob={2} f={lf} />
    <Stamp text="5곳 중 2곳" x={30} y={580} lf={lf} at={8} size={90} rot={-3} />
    <div style={{position: 'absolute', left: 36, top: 740, fontSize: 44, fontWeight: 700, color: LINE, lineHeight: 1.3, whiteSpace: 'pre-line', opacity: interpolate(lf, [30, 36], [0, 1], C)}}>
      <span style={{textDecoration: 'line-through', textDecorationThickness: 6, textDecorationColor: '#E03131'}}>검색부터 하고 오세요</span>{'\n'}<span style={{color: '#E03131'}}>→ 전화부터 해 보세요</span></div></Panel>},
  // ⑩ 그 두 숫자마저 다르다(18 ≠ 22). 대사 끝에 오 와오
  {gap: 34, sfx: [['m_ohwao', D(10) + 1, 0.35]], render: (lf, f) => <Panel bg="#FFF3BF" f={f} lf={lf} fx="dots">
    {[['18', 40], ['22', 600]].map(([v, x]) => <div key={v} style={{position: 'absolute', left: x as number, top: 60, width: 380, height: 270, background: '#1B1B1B', border: `8px solid ${LINE}`, borderRadius: 18, display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 190, fontWeight: 700, color: '#FFE066', boxSizing: 'border-box'}}>{v}<span style={{fontSize: 44, marginLeft: 10, alignSelf: 'flex-end', paddingBottom: 40}}>㎡</span></div>)}
    <Stamp text="≠" x={430} y={90} lf={lf} at={8} size={190} rot={0} />
    <P who={WIFE} body="Sweater" face="Contempt" x={320} y={440} w={440} bob={3} f={lf} />
    <Stamp text="서로 다름" x={20} y={470} lf={lf} at={18} size={70} rot={-5} color="#C2255C" />
    <Stamp text="(같은 욕실)" x={730} y={560} lf={lf} at={36} size={42} rot={4} color="#3d382f" /></Panel>},
  // ⑪ 우리 질문이 이상한가?
  {gap: 5, render: (lf, f) => <Panel bg="#243353" f={f} lf={lf}>
    <Duo wife="Concerned" hus="ConcernedFear" lf={lf} bob={2} />
    <Stamp text="?" x={60} y={40} lf={lf} at={3} size={170} rot={-8} color="#FFD43B" />
    <Stamp text="?" x={450} y={20} lf={lf} at={9} size={150} rot={4} color="#FFD43B" />
    <Stamp text="?" x={850} y={60} lf={lf} at={15} size={170} rot={9} color="#FFD43B" />
    <Stamp text="(우리가 이상한가?)" x={160} y={790} lf={lf} at={34} size={54} rot={-2} color="#fff" /></Panel>},
  // ⑫ 끝: 기준이 없는 겁니다
  {gap: 10, render: (lf, f) => <Panel bg="#FFE9A8" f={f} lf={lf} fx="dots">
    <P who={TILEKING} body="Turtleneck" face="Serious" x={250} y={320} w={620} bob={2} f={lf} />
    <Stamp text="기준 없음" x={40} y={50} lf={lf} at={6} size={124} rot={-3} />
    <Stamp text="(숫자는 두 개, 기준은 영)" x={150} y={790} lf={lf} at={34} size={46} rot={1} color="#fff" /></Panel>},
]};
