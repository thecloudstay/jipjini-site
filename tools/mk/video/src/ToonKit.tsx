// 웹툰 영상 공용 부품(인물·말풍선·컷 틀·증거 화면·반응 얼굴). ToonStory.tsx 에서 뽑아 옴.
// 인물 규칙(검수 13번): 한 영상 안에서 머리·안경·옷을 바꾸지 않는다. 아내 = Sweater, 남편 = Hoodie.
// 「Awe」「Fear」 표정은 눈이 안경처럼 보여 아내에게 쓰지 않는다.
import React from 'react';
import {Img, Sequence, Audio, interpolate, staticFile, Easing} from 'remotion';
import Peep from 'react-peeps';
import {Mark, MarkKind} from './Marks';
import {hitShake} from './fx';

export const YEL = '#FFD43B', LIME = '#8FD19E', LINE = '#1c1c1c', SKIN = '#FFDFCB';
export const C = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;
export const snd = (n: string, at: number, v = 0.7) => <Sequence key={n + at} from={Math.max(0, Math.round(at))}><Audio src={staticFile(`sfx/${n}.wav`)} volume={v * 0.7} /></Sequence>;
// 등장인물
export const WIFE = {hair: 'MediumBangsFilled', accessory: 'None', facialHair: 'None'};
export const HUS = {hair: 'ShortVolumed', accessory: 'GlassRound', facialHair: 'None'};
export const SELLER = {hair: 'Pomp', accessory: 'SunglassWayfarer', facialHair: 'MoustacheThin'};
export const CODI = {hair: 'Bun', accessory: 'None', facialHair: 'None'};
// 연속극 등장인물(2026-11-29 대표 「인물의 다양화」). 한 인물의 머리·안경·수염·옷은 끝까지 같게 둔다.
export const MOM = {hair: 'GrayBun', accessory: 'GlassButterfly', facialHair: 'None'};        // 친정엄마 — 옷 FurJacket
export const NEIGHBOR = {hair: 'BunCurly', accessory: 'None', facialHair: 'None'};            // 옆집 아주머니 — 옷 DotJacket
export const TILEKING = {hair: 'Beanie', accessory: 'GlassAviator', facialHair: 'FullMedium'}; // 셀인 카페 고수 「타일왕」 — 옷 Geek
export const LOCAL = {hair: 'BaldTop', accessory: 'None', facialHair: 'MoustacheThin'};       // 동네 실장님 — 옷 PoloSweater
export const GUIDE = {hair: 'ShortMessy', accessory: 'GlassClubmaster', facialHair: 'None'};  // 집지니 코디 — 옷 ButtonShirt
export const FOREMAN = {hair: 'HatHip', accessory: 'None', facialHair: 'FullMedium'};         // 현장 반장님 — 옷 PocketShirt
export const MANAGER = {hair: 'BaldSides', accessory: 'GlassRoundThick', facialHair: 'None'}; // 관리소장 — 옷 ShirtCoat
export const DOWN = {hair: 'ShortCurly', accessory: 'None', facialHair: 'None'};              // 아랫집 — 옷 StripedShirt
export const PRO = {hair: 'ShavedSides', accessory: 'None', facialHair: 'FullMedium'};
// 옷 색(2026-11-29 대표 「지금 그림체 끌어올리기 바로 적용」): 인물마다 옷 색 하나. 몸 윤곽 면만 이 색으로 칠하고 얼굴은 살색 그대로 둔다(목·손은 옷 색이 된다).
export const CLOTH = new Map<any, string>([[WIFE, '#F4A259'], [HUS, '#8FD19E'], [SELLER, '#B197FC'], [CODI, '#A5D8C6'], [MOM, '#D8B4E8'], [NEIGHBOR, '#FFC9C9'], [TILEKING, '#8DB9DD'],
  [LOCAL, '#E9C46A'], [GUIDE, '#A5D8C6'], [FOREMAN, '#B8C4CC'], [MANAGER, '#C5CAE9'], [DOWN, '#FFD8A8'], [PRO, '#B8C4CC']]);
export type PP = {who: any; body: string; face: string; x: number; y: number; w: number; flip?: boolean; pose?: 'bust' | 'full'; bob?: number; f?: number; cloth?: string};
export const P: React.FC<PP> = ({who, body, face, x, y, w, flip, pose = 'bust', bob = 0, f = 0, cloth}) =>
  <div className="pp" style={{position: 'absolute', left: x, top: y + (bob ? Math.sin(f / 3.2) * bob : 0), width: w, transform: flip ? 'scale(-1,1)' : undefined, ['--cloth' as any]: cloth ?? CLOTH.get(who) ?? '#fff'}}>
    <style>{'.pp > svg > g > g:first-child > path:first-child{fill:var(--cloth)}'}</style>
    <Peep style={{width: w, height: pose === 'bust' ? w * 1.15 : w * 1.5, overflow: 'visible'}} accessory={who.accessory} facialHair={who.facialHair} body={body as any} face={face as any} hair={who.hair} strokeColor={LINE} backgroundColor={SKIN}
      viewBox={pose === 'bust' ? {x: '0', y: '0', width: '850', height: '1200'} : undefined as any} />
  </div>;
export const Bubble: React.FC<{text: string; x: number; y: number; f: number; at?: number; tail?: 'l' | 'r'; size?: number; shout?: boolean}> = ({text, x, y, f, at: a = 6, tail = 'l', size = 52, shout}) => {
  if (f < a) return null;
  const k = interpolate(f - a, [0, 4], [0.7, 1], {...C, easing: Easing.out(Easing.back(2))});
  return <div style={{position: 'absolute', left: x, top: y, transform: `scale(${k}) rotate(${shout ? -3 : 0}deg)`, transformOrigin: tail === 'l' ? '20% 100%' : '80% 100%'}}>
    <div style={{background: shout ? YEL : '#fff', border: `6px solid ${LINE}`, borderRadius: 44, padding: '14px 34px', fontSize: size, fontWeight: 700, color: LINE, whiteSpace: 'pre-line', lineHeight: 1.25, textAlign: 'center'}}>{text}</div>
    <svg width={60} height={40} style={{position: 'absolute', bottom: -32, left: tail === 'l' ? 60 : undefined, right: tail === 'r' ? 60 : undefined}}><path d={tail === 'l' ? 'M4 0 L10 36 L48 0' : 'M56 0 L50 36 L12 0'} fill={shout ? YEL : '#fff'} stroke={LINE} strokeWidth={6} strokeLinejoin="round" /><path d="M2 0 L58 0" stroke={shout ? YEL : '#fff'} strokeWidth={8} /></svg>
  </div>;
};
export const PW = 1020, PH = 900, PX = 30, PY = 250;
// 배경 그림·효과(2026-11-29 「끌어올리기」): 단색 바탕만 쓰지 말고 장면에 맞는 배경을 깐다.
//   scene: 'room' 거실 · 'night' 밤 거실 · 'site' 공사 현장 · 'cafe' 카페(인터넷 화면) / fx: 'rays' 집중선 · 'dots' 망점 · 'both'
const Scene: React.FC<{k: string}> = ({k}) => {
  const L = LINE;
  if (k === 'room' || k === 'night') { const n = k === 'night'; return <svg width={PW} height={PH} style={{position: 'absolute', left: 0, top: 0}}>
    <rect width={PW} height={PH} fill={n ? '#2B3556' : '#F6E7CE'} /><rect y={690} width={PW} height={210} fill={n ? '#3B3F5C' : '#D9B98C'} /><path d={`M0 690 H${PW}`} stroke={L} strokeWidth={6} />
    <rect x={70} y={90} width={250} height={320} fill={n ? '#1B2240' : '#BFE3F5'} stroke={L} strokeWidth={8} /><path d="M195 90 V410 M70 250 H320" stroke={L} strokeWidth={6} />
    {n && <><circle cx={255} cy={160} r={28} fill="#FFE066" /><circle cx={120} cy={130} r={4} fill="#fff" /><circle cx={150} cy={330} r={4} fill="#fff" /></>}
    <rect x={720} y={150} width={210} height={150} fill="#fff" stroke={L} strokeWidth={6} /><path d="M742 268 l44 -56 l38 34 l34 -48 l50 70" fill="none" stroke="#2F9E44" strokeWidth={7} />
    <path d={`M0 640 H${PW}`} stroke={n ? '#4A5380' : '#E9D5B5'} strokeWidth={22} /></svg>; }
  if (k === 'site') return <svg width={PW} height={PH} style={{position: 'absolute', left: 0, top: 0}}>
    <rect width={PW} height={PH} fill="#E4E1DA" /><rect y={700} width={PW} height={200} fill="#B9B4A8" /><path d={`M0 700 H${PW}`} stroke={L} strokeWidth={6} />
    {[0, 1, 2, 3, 4, 5].map((i) => <path key={i} d={`M${60 + i * 180} 0 V700`} stroke="#CFCBC1" strokeWidth={6} />)}{[0, 1, 2].map((i) => <path key={i} d={`M0 ${180 + i * 180} H${PW}`} stroke="#CFCBC1" strokeWidth={6} />)}
    <rect x={720} y={470} width={230} height={230} fill="#D9A566" stroke={L} strokeWidth={7} /><path d="M720 540 H950 M720 620 H950" stroke={L} strokeWidth={5} />
    <path d="M90 700 L150 420 L210 700 M110 610 H190 M125 530 H175" fill="none" stroke={L} strokeWidth={8} /><path d="M0 60 H1020" stroke="#F08C00" strokeWidth={26} strokeDasharray="60 40" /></svg>;
  if (k === 'cafe') return <svg width={PW} height={PH} style={{position: 'absolute', left: 0, top: 0}}>
    <rect width={PW} height={PH} fill="#EAF6EE" /><rect width={PW} height={96} fill="#2F9E44" /><circle cx={60} cy={48} r={16} fill="#fff" /><circle cx={110} cy={48} r={16} fill="#fff" opacity={0.6} /><circle cx={160} cy={48} r={16} fill="#fff" opacity={0.35} />
    {[0, 1, 2, 3, 4, 5].map((i) => <g key={i}><rect x={60} y={150 + i * 125} width={900} height={96} rx={14} fill="#fff" opacity={0.75} /><rect x={90} y={178 + i * 125} width={[420, 560, 380, 610, 460, 520][i]} height={18} rx={9} fill="#C3E6CB" /><rect x={90} y={208 + i * 125} width={[240, 180, 300, 200, 260, 160][i]} height={14} rx={7} fill="#DDEFE2" /></g>)}</svg>;
  return null;
};
export const Rays: React.FC<{cx?: number; cy?: number; c?: string; o?: number}> = ({cx = 510, cy = 420, c = '#fff', o = 0.5}) =>
  <svg width={PW} height={PH} style={{position: 'absolute', left: 0, top: 0}}>{Array.from({length: 30}, (_, k) => { const a = k / 30 * Math.PI * 2, b = (k + 0.32) / 30 * Math.PI * 2; return <path key={k} d={`M${cx} ${cy} L${cx + Math.cos(a) * 1400} ${cy + Math.sin(a) * 1400} L${cx + Math.cos(b) * 1400} ${cy + Math.sin(b) * 1400} Z`} fill={c} opacity={o} />; })}</svg>;
export const Dots: React.FC<{c?: string; o?: number}> = ({c = '#E8590C', o = 0.28}) =>
  <svg width={PW} height={PH} style={{position: 'absolute', left: 0, top: 0}}><defs><pattern id="jjdots" width={22} height={22} patternUnits="userSpaceOnUse"><circle cx={6} cy={6} r={4} fill={c} opacity={o} /></pattern>
    <linearGradient id="jjdg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#fff" stopOpacity="1" /><stop offset="0.6" stopColor="#fff" stopOpacity="0" /></linearGradient><mask id="jjdm"><rect width={PW} height={PH} fill="url(#jjdg)" /></mask></defs>
    <rect width={PW} height={PH} fill="url(#jjdots)" mask="url(#jjdm)" /></svg>;
export const Panel: React.FC<{bg: string; f: number; lf: number; quake?: number; scene?: 'room' | 'night' | 'site' | 'cafe'; fx?: 'rays' | 'dots' | 'both'; children: React.ReactNode}> = ({bg, f, lf, quake = -1, scene, fx, children}) =>
  <div style={{position: 'absolute', left: PX, top: PY, width: PW, height: PH, background: bg, border: `8px solid ${LINE}`, borderRadius: 12, overflow: 'hidden', boxSizing: 'border-box',
    transform: `scale(${interpolate(lf, [0, 3], [0.96, 1], C)})${quake >= 0 ? hitShake(lf - quake) : ''}`}}>
    <div style={{position: 'absolute', inset: 0, transformOrigin: '50% 60%', transform: `scale(${1 + Math.min(lf, 200) * 0.00035})`}}>
      {scene && <Scene k={scene} />}{(fx === 'rays' || fx === 'both') && <Rays />}{(fx === 'dots' || fx === 'both') && <Dots />}{children}</div>
  </div>;
export const Burst: React.FC<{c1: string; c2: string}> = ({c1, c2}) =>
  <svg width={PW} height={PH} style={{position: 'absolute', left: 0, top: 0}}><rect width={PW} height={PH} fill={c1} />{Array.from({length: 14}, (_, k) => { const a = k / 14 * Math.PI * 2, b = (k + 0.5) / 14 * Math.PI * 2; return <path key={k} d={`M510 480 L${510 + Math.cos(a) * 1200} ${480 + Math.sin(a) * 1200} L${510 + Math.cos(b) * 1200} ${480 + Math.sin(b) * 1200} Z`} fill={c2} />; })}</svg>;
export const Sheet: React.FC<{x: number; y: number; rot?: number; s?: number; hl?: boolean; total?: boolean}> = ({x, y, rot = -5, s = 1, hl, total}) =>
  <div style={{position: 'absolute', left: x, top: y, width: 420, transform: `rotate(${rot}deg) scale(${s})`, transformOrigin: '0 0', background: '#FBFAF6', border: `5px solid ${LINE}`, padding: '18px 22px', color: LINE, boxShadow: '10px 12px 0 rgba(0,0,0,.18)'}}>
    <div style={{fontSize: 34, fontWeight: 700, textAlign: 'center', letterSpacing: 6, borderBottom: `3px solid ${LINE}`, paddingBottom: 8}}>견 적 서</div>
    {[['철거·설비', '620만'], ['주방 일식', '1,200만'], ['욕실 일식', '1,600만'], ['기타 일식', '900만']].map(([a, b]) => <div key={a} style={{display: 'flex', justifyContent: 'space-between', fontSize: 28, padding: '9px 2px', borderBottom: '1px solid #cfcabd'}}>
      <span>{a.replace('일식', '')}{a.includes('일식') && <b style={{background: hl ? YEL : 'transparent', padding: '0 4px'}}>일식</b>}</span><span>{b}</span></div>)}
    <div style={{display: 'flex', justifyContent: 'space-between', fontSize: 36, fontWeight: 700, paddingTop: 12, color: total ? '#D9342B' : LINE}}><span>합계</span><span>6,800만 원</span></div>
    <div style={{fontSize: 18, color: '#888', textAlign: 'right'}}>이야기용 예시</div>
  </div>;
export type Shot = {img: string; s: number; mark?: number[]; kind?: MarkKind};
export const Proof: React.FC<{a: Shot; lf: number}> = ({a, lf}) => {
  const k = PW / 1080, y = a.mark ? (a.mark[1] + a.mark[3] / 2) * a.s : 760;
  return <div style={{position: 'absolute', left: 0, top: Math.min(0, 330 - y * k), width: PW}}>
    <div style={{width: 1080, transformOrigin: '0 0', transform: `scale(${k})`, position: 'relative'}}><Img src={staticFile(a.img)} style={{width: 1080, display: 'block'}} />
      {a.mark && <Mark kind={a.kind ?? 'circle'} x={a.mark[0] * a.s} y={a.mark[1] * a.s} w={a.mark[2] * a.s} h={a.mark[3] * a.s} t={lf - 12} seed={a.mark[1]} />}</div>
  </div>;
};
export const Sticker: React.FC<PP & {bg?: string}> = ({bg = '#fff', ...p}) =>
  <div style={{position: 'absolute', left: p.x, top: p.y, width: p.w, height: p.w, borderRadius: '50%', background: bg, border: `7px solid ${LINE}`, overflow: 'hidden', boxShadow: '8px 10px 0 rgba(0,0,0,.2)'}}><P {...p} x={-p.w * 0.12} y={p.w * 0.05} w={p.w * 1.25} /></div>;
