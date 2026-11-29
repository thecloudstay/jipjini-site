// 본편 2화 「셀인 카페에 가입했다. 근데 다들 외계어를 쓴다」
// 틀: ../Toon.tsx (끝 화면 큰 로고·jipjini.com 포함). 조사: mk/research/2026-11-28-스토리보드-짜는-법.md, mk/research/2026-11-28-효과-쓰는-법.md
// 기획: 12월 연속극 1막(셀인 카페). 인물마다 다른 목소리, 병맛·대환장 개그.
// 스토리보드: ①카페 가입 ②「우리도 전문가」(가입 3분 차) ③한국말인데 한국말이 아니다 ④타일왕의 주문(덧방·철거·졸리컷·무몰딩)
//  ⑤「졸리면 자야지」 ⑥질문 글 「반셀프가 뭔가요」 ⑦「검색부터 하고 오세요」 ⑧검색했더니 모르는 말 일곱 개 더
//  ⑨밤샘 필기: 턴키·반셀프 뜻 ⑩「반셀프 하자!」 ⑪복선(공정이 열 개가 넘는다) ⑫타일왕 「견적서부터」 → 다음 화
// 사실 확인: 턴키=한 업체에 통째로, 반셀프=공정별로 직접 사람을 부름(사이트 안내와 같은 뜻). 카페 이름·회원 수는 쓰지 않는다. 인물·글·댓글은 꾸민 이야기.
import React from 'react';
import {Ep, Duo, Stamp} from '../Toon';
import {Panel, P, Bubble, Burst, WIFE, HUS, TILEKING, LINE} from '../ToonKit';
import narr from './s02_narr.json';

const ST = '고객 여정을 재구성한 이야기 · 인물·글·댓글은 이야기용 예시';
// 카페 글 한 장
const Post: React.FC<{x: number; y: number; w: number; nick: string; title: string; body?: string; rot?: number; lf: number; at?: number}> = ({x, y, w, nick, title, body, rot = -2, lf, at = 0}) => lf < at ? null :
  <div style={{position: 'absolute', left: x, top: y, width: w, background: '#fff', border: `6px solid ${LINE}`, borderRadius: 18, padding: '22px 28px', transform: `rotate(${rot}deg)`, boxShadow: `10px 10px 0 ${LINE}`}}>
    <div style={{fontSize: 38, fontWeight: 700, color: '#2F9E44'}}>{nick}</div>
    <div style={{fontSize: 62, fontWeight: 700, color: LINE, lineHeight: 1.25, marginTop: 6, whiteSpace: 'pre-line'}}>{title}</div>
    {body && <div style={{fontSize: 46, color: '#495057', lineHeight: 1.35, marginTop: 10, whiteSpace: 'pre-line'}}>{body}</div>}
  </div>;
const WORDS = ['걸레받이', '마이너스 몰딩', '문선', '히든 도어', '메지', '미장', '젠다이'];
export const s02: Ep = {id: 's02', series: '신혼집 인테리어 분투기 · 제2화', tag: ST, pre: 's02_', narr, turn: 9, bgm: ['gossip', 'hope'], next: '견적서를 석 장 받았다.\n숫자가 다 다르다', cuts: [
  {gap: 4, render: (lf, f) => <Panel bg="#DDF3E4" f={f} lf={lf}>
    <Post x={90} y={90} w={820} nick="셀프 인테리어 카페" title="가입을 환영합니다" body={'등급: 새싹\n(글 0 · 댓글 0)'} lf={lf} at={4} />
    <P who={WIFE} body="Sweater" face="SmileBig" x={300} y={470} w={440} bob={3} f={lf} /></Panel>},
  {gap: 4, sfx: [['k_gazua', 44, 0.4]], render: (lf, f) => <Panel bg="#FFE1C4" f={f} lf={lf}><Burst c1="#FFE1C4" c2="#FFD27A" />
    <P who={HUS} body="Hoodie" face="SmileLol" x={230} y={330} w={580} bob={5} f={lf} />
    <Bubble text={'우리도 이제\n전문가야!'} x={300} y={60} f={lf} at={2} size={64} shout />
    <Stamp text="(가입 3분 차)" x={520} y={780} lf={lf} at={26} size={54} rot={4} color="#495057" /></Panel>},
  {gap: 5, sfx: [['m_huh', 62, 0.4]], render: (lf, f) => <Panel bg="#E8E4F5" f={f} lf={lf}>
    <Post x={70} y={70} w={880} nick="인기 글" title={'욕실 덧방 vs 철거,\n졸리컷 무몰딩 후기'} rot={-3} lf={lf} at={2} />
    <P who={WIFE} body="Sweater" face="Concerned" x={520} y={440} w={440} flip />
    <Stamp text="???" x={110} y={520} lf={lf} at={30} size={170} rot={-10} color="#7048E8" /></Panel>},
  {gap: 4, render: (lf, f) => <Panel bg="#1F2A44" f={f} lf={lf}>
    <P who={TILEKING} body="Turtleneck" face="Serious" x={200} y={300} w={620} bob={2} f={lf} />
    <Stamp text="타일왕" x={70} y={60} lf={lf} at={2} size={110} rot={-6} color="#FFD43B" />
    <Stamp text="(카페 15년 차)" x={560} y={110} lf={lf} at={14} size={48} rot={5} color="#ADB5BD" />
    {['덧방', '철거', '졸리컷', '무몰딩'].map((w, i) => <Stamp key={w} text={w} x={[60, 720, 40, 690][i]} y={[330, 300, 620, 600][i]} lf={lf} at={22 + i * 14} size={76} rot={[-12, 10, 8, -9][i]} color="#fff" />)}</Panel>},
  {gap: 5, sfx: [['m_bruh', 62, 0.4]], render: (lf, f) => <Panel bg="#FFE1C4" f={f} lf={lf}>
    <P who={HUS} body="Hoodie" face="Blank" x={230} y={330} w={580} />
    <Bubble text={'졸리…뭐?\n졸리면 자야지'} x={280} y={60} f={lf} at={2} size={60} />
    <Stamp text="(진심임)" x={640} y={300} lf={lf} at={34} size={58} rot={8} color="#E03131" /></Panel>},
  {gap: 4, sfx: [['key3', 4, 0.25], ['key3', 14, 0.25]], render: (lf, f) => <Panel bg="#DDF3E4" f={f} lf={lf}>
    <Post x={80} y={80} w={860} nick="새싹 · 방금" title="반셀프가 뭔가요?" body={'초보라 죄송합니다 ㅠㅠ'} rot={-2} lf={lf} at={4} />
    <P who={WIFE} body="Sweater" face="Cute" x={300} y={470} w={440} bob={2} f={lf} /></Panel>},
  {gap: 6, sfx: [['slam', 4, 0.4], ['m_oof', 34, 0.45]], render: (lf, f) => <Panel bg="#1F2A44" f={f} lf={lf}>
    <Post x={110} y={100} w={800} nick="타일왕 · 댓글 1" title="검색부터 하고 오세요." rot={2} lf={lf} at={2} />
    <P who={WIFE} body="Sweater" face="Tired" x={300} y={430} w={440} />
    <Stamp text="검색 좀" x={90} y={420} lf={lf} at={22} size={130} rot={-10} /></Panel>},
  {gap: 5, sfx: [['pop', 30, 0.3], ['pop', 40, 0.3], ['pop', 50, 0.3], ['pop', 60, 0.3]], render: (lf, f) => <Panel bg="#E8E4F5" f={f} lf={lf}>
    <P who={WIFE} body="Sweater" face="ConcernedFear" x={290} y={400} w={460} bob={5} f={lf} />
    {WORDS.map((w, i) => <Stamp key={w} text={w} x={[60, 540, 90, 690, 400, 50, 790][i]} y={[70, 60, 250, 250, 160, 570, 570][i]} lf={lf} at={20 + i * 9} size={[70, 62, 64, 58, 60, 62, 62][i]} rot={[-10, 8, 6, -8, 3, -6, 9][i]} color={['#7048E8', '#E03131', '#1971C2', '#2F9E44', '#E8590C', '#C2255C', '#495057'][i]} />)}</Panel>},
  {gap: 6, sfx: [['paper', 4, 0.35], ['ding', 60, 0.3]], render: (lf, f) => <Panel bg="#FFF6D6" f={f} lf={lf}>
    <Post x={70} y={60} w={880} nick="새댁 공책 · 새벽 3시" title={'턴키 = 한 업체에 통째로'} body={'반셀프 = 공정마다\n내가 직접 사람을 부름'} rot={-1} lf={lf} at={2} />
    <P who={WIFE} body="Sweater" face="Driven" x={540} y={470} w={400} flip />
    <Stamp text="(눈 밑 다크서클)" x={70} y={720} lf={lf} at={50} size={50} rot={-4} color="#495057" /></Panel>},
  {gap: 5, sfx: [['k_gabojago', 50, 0.45]], render: (lf, f) => <Panel bg="#FFE1C4" f={f} lf={lf}><Burst c1="#FFE1C4" c2="#FFD27A" />
    <Duo wife="Suspicious" hus="SmileTeeth" lf={lf} />
    <Bubble text={'싸지는 거네?\n하자!'} x={470} y={70} f={lf} at={4} size={60} tail="r" shout />
    <Stamp text="(계산 끝)" x={80} y={250} lf={lf} at={34} size={58} rot={-8} color="#E03131" /></Panel>},
  {gap: 6, sfx: [['timp', 20, 0.3]], render: (lf, f) => <Panel bg="#243353" f={f} lf={lf}>
    <P who={WIFE} body="Sweater" face="Solemn" x={250} y={340} w={540} />
    <Stamp text="공정 10개+" x={90} y={90} lf={lf} at={30} size={110} rot={-6} color="#FFD43B" />
    <Stamp text="(복선 2)" x={650} y={260} lf={lf} at={44} size={56} rot={8} color="#ADB5BD" /></Panel>},
  {gap: 10, render: (lf, f) => <Panel bg="#DDF3E4" f={f} lf={lf}>
    <P who={TILEKING} body="Turtleneck" face="Smile" x={200} y={300} w={620} bob={2} f={lf} />
    <Bubble text={'초보님,\n견적서부터!'} x={300} y={50} f={lf} at={4} size={62} />
    <Stamp text="(은근 친절)" x={600} y={770} lf={lf} at={24} size={54} rot={5} color="#2F9E44" /></Panel>},
]};
