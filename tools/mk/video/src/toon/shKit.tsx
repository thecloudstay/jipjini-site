// 새 연속극 「체리몰딩 대소동」(2026-11-30 대표 「신혼부부 인테리어 일화, 반전 세 번, 고부갈등, 집지니로 해결, 1분씩 5화」) 공용 부품.
// 분투기와 다른 이야기라 인물·소품을 여기 따로 둔다. 틀(Toon.tsx·ToonKit.tsx)은 고치지 않는다.
// 인물: 새댁(WIFE·Sweater) · 새신랑(HUS·Hoodie) · 시어머니(MIL·FurJacket, 체리색 옷) · 동네 실장님(SJ·PoloSweater) · 집지니 코디(GUIDE·ButtonShirt)
import React from 'react';
import {interpolate} from 'remotion';
import {LINE, YEL, C} from '../ToonKit';

export const MIL = {hair: 'GrayMedium', accessory: 'GlassButterflyOutline', facialHair: 'None'};
export const SJ = {hair: 'BaldTop', accessory: 'None', facialHair: 'MoustacheThin'};
export const MIL_CLOTH = '#C2456B', SJ_CLOTH = '#E9C46A', GUIDE_CLOTH = '#A5D8C6';
export const SERIES = (n: number) => `체리몰딩 대소동 · 제${n}화`;
export const TAG = '고객 여정을 재구성한 이야기 · 금액은 이야기용 예시';

const pop = (lf: number, at: number) => interpolate(lf - at, [0, 4, 8], [0.4, 1.12, 1], C);

// 휴대전화 단톡방. msgs: [보낸 사람, 글, 내 글인지, 나타나는 프레임]
export const Chat: React.FC<{lf: number; title: string; msgs: [string, string, boolean, number][]; read?: boolean; x?: number; y?: number; w?: number}> = ({lf, title, msgs, read, x = 230, y = 40, w = 560}) =>
  <div style={{position: 'absolute', left: x, top: y, width: w, height: 800, background: '#B2C7DA', border: `10px solid ${LINE}`, borderRadius: 48, overflow: 'hidden'}}>
    <div style={{height: 92, background: '#A3B8CC', borderBottom: `4px solid ${LINE}`, display: 'flex', alignItems: 'center', paddingLeft: 32, fontSize: 38, fontWeight: 700, color: LINE}}>{title}</div>
    <div style={{padding: '24px 22px', display: 'flex', flexDirection: 'column', gap: 18}}>
      {msgs.filter((m) => lf >= m[3]).map(([who, t, me], i) =>
        <div key={i} style={{alignSelf: me ? 'flex-end' : 'flex-start', maxWidth: '84%', transform: `scale(${pop(lf, msgs[i][3])})`, transformOrigin: me ? '100% 0' : '0 0'}}>
          {!me && <div style={{fontSize: 26, fontWeight: 700, color: '#33404d', marginBottom: 4}}>{who}</div>}
          <div style={{display: 'flex', alignItems: 'flex-end', gap: 8, flexDirection: me ? 'row-reverse' : 'row'}}>
            <div style={{background: me ? '#FEE500' : '#fff', border: `4px solid ${LINE}`, borderRadius: 22, padding: '12px 20px', fontSize: 34, fontWeight: 600, color: LINE, lineHeight: 1.3, whiteSpace: 'pre-line'}}>{t}</div>
            {me && !read && <span style={{fontSize: 28, fontWeight: 700, color: '#B8860B'}}>1</span>}
          </div></div>)}
    </div></div>;

// 현관 도어락
export const DoorLock: React.FC<{lf: number; x: number; y: number; lit?: number}> = ({lf, x, y, lit = 0}) =>
  <div style={{position: 'absolute', left: x, top: y, width: 230, height: 380, background: '#2B2F38', border: `8px solid ${LINE}`, borderRadius: 28, padding: 26, boxSizing: 'border-box', display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 12}}>
    {['1', '2', '3', '4', '5', '6', '7', '8', '9', '*', '0', '#'].map((k, i) =>
      <div key={k} style={{height: 54, borderRadius: 12, background: lf >= lit && (lf - lit) % 12 < 6 && i < Math.min(8, Math.floor((lf - lit) / 3)) ? '#74C0FC' : '#454B57', color: '#fff', fontSize: 30, fontWeight: 700, display: 'flex', alignItems: 'center', justifyContent: 'center'}}>{k}</div>)}
  </div>;

// 견적서 종이. rows: [항목, 금액, 강조]
export const Paper: React.FC<{x: number; y: number; rows: [string, string, boolean?][]; total?: string; rot?: number; w?: number; title?: string; note?: string; lf?: number}> = ({x, y, rows, total, rot = -3, w = 520, title = '견 적 서', note = '이야기용 예시', lf = 99}) =>
  <div style={{position: 'absolute', left: x, top: y, width: w, transform: `rotate(${rot}deg)`, background: '#FBFAF6', border: `6px solid ${LINE}`, padding: '22px 28px', color: LINE, boxShadow: '12px 14px 0 rgba(0,0,0,.18)'}}>
    <div style={{fontSize: 40, fontWeight: 700, textAlign: 'center', letterSpacing: 8, borderBottom: `4px solid ${LINE}`, paddingBottom: 10}}>{title}</div>
    {rows.map(([a, b, hot], i) => lf >= i * 4 && <div key={i} style={{display: 'flex', justifyContent: 'space-between', fontSize: 34, fontWeight: hot ? 700 : 500, padding: '12px 4px', borderBottom: '2px solid #cfcabd', background: hot ? '#FFE3E3' : 'transparent', color: hot ? '#C92A2A' : LINE}}><span>{a}</span><span>{b}</span></div>)}
    {total && <div style={{display: 'flex', justifyContent: 'space-between', fontSize: 42, fontWeight: 700, paddingTop: 14}}><span>합계</span><span>{total}</span></div>}
    {note && <div style={{fontSize: 22, color: '#7A3E00', textAlign: 'right', marginTop: 6}}>{note}</div>}
  </div>;

// 거실 벽 + 체리색 몰딩(on 이면 몰딩이 그려짐)
export const MoldingWall: React.FC<{lf: number; on?: boolean; at?: number; old?: boolean}> = ({lf, on, at = 0, old}) => {
  const k = on ? interpolate(lf - at, [0, 14], [0, 1], C) : 0, cherry = '#7B1E2B';
  return <svg width={1020} height={900} style={{position: 'absolute', left: 0, top: 0}}>
    <rect width={1020} height={900} fill={old ? '#E9D8B8' : '#F7F5F0'} /><rect y={700} width={1020} height={200} fill={old ? '#B98A5E' : '#D9C7A8'} /><path d="M0 700 H1020" stroke={LINE} strokeWidth={6} />
    {on && <g opacity={k}><rect x={0} y={0} width={1020} height={46} fill={cherry} stroke={LINE} strokeWidth={5} /><rect x={0} y={660} width={1020} height={40} fill={cherry} stroke={LINE} strokeWidth={5} />
      <rect x={140} y={140} width={300} height={420} fill="none" stroke={cherry} strokeWidth={22} /><rect x={580} y={140} width={300} height={420} fill="none" stroke={cherry} strokeWidth={22} />
      <rect x={158} y={158} width={264} height={384} fill="none" stroke="#A33A4A" strokeWidth={6} /><rect x={598} y={158} width={264} height={384} fill="none" stroke="#A33A4A" strokeWidth={6} /></g>}
    {old && <rect x={0} y={0} width={1020} height={900} fill="#C8A26B" opacity={0.18} />}
  </svg>;
};

// 금액 쌓기 표. items: [항목, 금액(만 원)]
export const Tally: React.FC<{lf: number; items: [string, number][]; x?: number; y?: number; step?: number; unit?: string}> = ({lf, items, x = 520, y = 90, step = 12, unit = '만'}) => {
  const shown = items.filter((_, i) => lf >= 8 + i * step), sum = shown.reduce((a, b) => a + b[1], 0);
  return <div style={{position: 'absolute', left: x, top: y, width: 460, background: '#fff', border: `7px solid ${LINE}`, borderRadius: 16, padding: '16px 24px'}}>
    {shown.map(([a, b], i) => <div key={i} style={{display: 'flex', justifyContent: 'space-between', fontSize: 38, fontWeight: 700, padding: '8px 0', borderBottom: '2px dashed #cfcabd', transform: `scale(${pop(lf, 8 + i * step)})`}}><span>{a}</span><span style={{color: '#C92A2A'}}>+{b.toLocaleString()}{unit}</span></div>)}
    <div style={{display: 'flex', justifyContent: 'space-between', fontSize: 46, fontWeight: 700, paddingTop: 10}}><span>합계</span><span style={{color: '#C92A2A'}}>{sum.toLocaleString()}{unit}</span></div>
    <div style={{fontSize: 22, color: '#7A3E00', textAlign: 'right'}}>이야기용 예시</div></div>;
};

// 비교표: 공정별 줄 세우기. rows: [공정, 실장님 견적, 어머님 송금, 중복인지]
export const Compare: React.FC<{lf: number; rows: [string, string, string, boolean?][]}> = ({lf, rows}) =>
  <div style={{position: 'absolute', left: 40, top: 60, width: 940, background: '#fff', border: `7px solid ${LINE}`, borderRadius: 14, overflow: 'hidden'}}>
    <div style={{display: 'grid', gridTemplateColumns: '1.3fr 1fr 1fr', background: '#1F5E2E', color: '#fff', fontSize: 34, fontWeight: 700}}>{['공정', '견적 추가금', '어머님 송금'].map((h) => <div key={h} style={{padding: '14px 18px'}}>{h}</div>)}</div>
    {rows.map(([a, b, c, dup], i) => lf >= 6 + i * 6 && <div key={i} style={{display: 'grid', gridTemplateColumns: '1.3fr 1fr 1fr', fontSize: 36, fontWeight: dup ? 700 : 500, borderTop: '3px solid #DCDFD8', background: dup && lf >= 40 ? '#FFE066' : '#fff'}}>
      {[a, b, c].map((t, j) => <div key={j} style={{padding: '16px 18px', color: dup && lf >= 40 ? '#C92A2A' : LINE}}>{t}</div>)}</div>)}
    <div style={{fontSize: 22, color: '#7A3E00', textAlign: 'right', padding: '6px 16px'}}>이야기용 예시</div></div>;

// 큰 글자 판(대결 판정·시각 표시)
export const Board: React.FC<{text: string; x: number; y: number; w: number; size?: number; bg?: string; fg?: string}> = ({text, x, y, w, size = 100, bg = '#1B2238', fg = YEL}) =>
  <div style={{position: 'absolute', left: x, top: y, width: w, background: bg, border: `8px solid ${LINE}`, borderRadius: 18, padding: '14px 0', textAlign: 'center', fontSize: size, fontWeight: 700, color: fg, whiteSpace: 'pre-line', lineHeight: 1.15}}>{text}</div>;

// 반찬통 꾸러미
export const Banchan: React.FC<{x: number; y: number}> = ({x, y}) => <svg style={{position: 'absolute', left: x, top: y}} width={260} height={200}>
  {[0, 1, 2].map((i) => <g key={i} transform={`translate(${i * 18},${110 - i * 52})`}><rect width={200} height={60} rx={10} fill={['#FFD8A8', '#D3F9D8', '#FFC9C9'][i]} stroke={LINE} strokeWidth={6} /><rect y={-14} width={200} height={20} rx={8} fill="#E03131" stroke={LINE} strokeWidth={5} /></g>)}</svg>;
