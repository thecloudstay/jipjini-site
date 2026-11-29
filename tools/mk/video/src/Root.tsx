import React from 'react';
import {Composition} from 'remotion';
import {ToonStory, TOON_LEN} from './ToonStory';
import {Toon, epLen} from './Toon';
import {ep1} from './toon/ep1';
import {ep2} from './toon/ep2';
import {s01} from './toon/s01';
import {s02} from './toon/s02';
import {s03} from './toon/s03';
import {s04} from './toon/s04';
import {s05} from './toon/s05';
import {s06} from './toon/s06';
import {s07} from './toon/s07';
import {s08} from './toon/s08';
import {s09} from './toon/s09';
import {s10} from './toon/s10';
import {s11} from './toon/s11';
import {s12} from './toon/s12';
import {s13} from './toon/s13';
import {sh1} from './toon/sh1';
import {sh2} from './toon/sh2';
import {sh3} from './toon/sh3';
import {sh4} from './toon/sh4';
import {sh5} from './toon/sh5';
const EPS = [ep1, ep2, s01, s02, s03, s04, s05, s06, s07, s08, s09, s10, s11, s12, s13, sh1, sh2, sh3, sh4, sh5];
// 컷 그림이 함수라 속성으로 넘기면 사라진다 → 화마다 감싼 구성 요소를 만든다
const EPC: Record<string, React.FC> = Object.fromEntries(EPS.map((e) => [e.id, () => <Toon ep={e} />]));
import {Story, STORY_LEN} from './Story';
import {Maru} from './Maru';
import {Tut, tutLength, TutData} from './Tut';
import {FMT} from './tut/fmt';
import {Journey, JOURNEY_LEN} from './Journey';
// 사이트 사용법 영상: src/tut/<이름>.json (tools/record.js 로 찍은 화면 정보)
const T: TutData[] = ['cost', 'cad', 'req', 'acb', 'support', 'disaster', 'auction', 'compare', 'kitchen'].map((k) => ({...require(`./tut/${k}.json`), fmt: FMT[k]}));
export const Root: React.FC = () => (
  <>
    <Composition id="Story" component={Story} durationInFrames={STORY_LEN} fps={30} width={1080} height={1920} />
    {EPS.map((e) => <Composition key={e.id} id={'Toon-' + e.id} component={EPC[e.id]} durationInFrames={epLen(e)} fps={30} width={1080} height={1920} />)}
    <Composition id="ToonStory" component={ToonStory} durationInFrames={TOON_LEN} fps={30} width={1080} height={1920} />
    <Composition id="Journey" component={Journey} durationInFrames={JOURNEY_LEN} fps={30} width={1080} height={1920} />
    <Composition id="Maru" component={Maru} durationInFrames={480} fps={30} width={1080} height={1920} />
    {T.map((d) => <Composition key={d.id} id={'Tut-' + d.id} component={Tut} defaultProps={{d}} durationInFrames={tutLength(d)} fps={30} width={1080} height={1920} />)}
  </>
);
