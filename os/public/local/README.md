# 무인 숙박 「공개용 1판」 로컬 본체 — 숙소 컴퓨터

설계: [`docs/unmanned-os/03-설계-C-공개1판-v2.md`](../../../docs/unmanned-os/03-설계-C-공개1판-v2.md) (10장 3~10 묶음)
얇은 클라우드 계약: [`../supabase`](../supabase) 와 [`../README.md`](../README.md) (`sync.push`/`pull_control`/`verify`/`begin_resync`/`finish_resync`)

이 폴더는 숙소 컴퓨터에서 도는 **로컬 본체**다. 예약·청소의 **유일한 기록 원본**이고, 손님 이름·전화·메모·금액은
**여기 로컬에만** 둔다(암호화 저장). 클라우드로는 비민감 요약만 올린다.

> 지금 상태: **코드 + 정적 점검(타입·린트·단위 시험)까지** 만들어 두었다.
> 라이브 슈퍼베이스에는 **연결하지 않았다**(대표가 공개판 전용 계정을 줘야 한다 — 아래 3절).
> 설정에 클라우드 주소·발행키·기기 토큰이 없으면 본체는 **네트워크를 전혀 쓰지 않고** 전부 로컬로 돌며, 올릴 것은 대기열에 쌓인다.


## 1. 구성

```
os/public/local/
  package.json  tsconfig.json  eslint.config.mjs
  src/
    body/                       본체(윈도우 서비스 StayLocal)
      index.ts                  진입점(창 없이 구동): 에스큐라이트 → 동기화 일꾼 → 스케줄러 → 화면 서버
      config.ts                 경로(C:\ProgramData\StayLocal)·상수(상한·주기)
      log.ts                    파일 로그(콘솔 없음)
      db/
        schema.sql              로컬 에스큐라이트 스키마(설계 2.2) — 손님 열은 암호화
        db.ts  migrations.ts    연결·거래·자료구조 올림(앞으로만)
      domain/
        crypto.ts               손님 열 AES-256-GCM(+DPAPI 로 열쇠 감쌈), 오프라인 로그인 scrypt, 복구 문구
        time.ts                 시각·막힌 밤 계산(설계 2.6)
        digest.ts               막힌 밤 집합 지문(서버 verify 와 같은 방식)
        booking.ts              예약 저장·배정·입퇴실(겹침 거절·임시 자리·강제배정 금지)
        cleaning.ts             청소 상태 순환
        outbox.ts               올릴 대기열(단조 seq)·거절행 격리
        setup.ts                처음 설정·객실/요금·내보내기 주소·초대·해지(주인 전용)
      sync/
        wire.ts                 올릴 열 허용 목록(비민감만)·묶음 빌더·개인정보 유출 점검
        state.ts                setting(세대·판 번호·숙소 상태·마지막 올리기 성공)
        client.ts               클라우드 RPC(sync.push/pull_control/verify/resync) — 라이브 때만 호출
        worker.ts               올리기·계정 맞추기·새벽 대조·재동기화(감사 v2.1 반영)
      ical/
        parse.ts                .ics 읽기·완전성 검사 + 밤 집합·범위 묶기(순수)
        import.ts               가져오기(5규칙+끝표식+보류 출구)·SSRF 방어·내보내기 주소
      http/
        server.ts               127.0.0.1 서버(Host·Origin·CSRF·세션 쿠키)
        auth.ts                 온라인(JWKS·aal2)·오프라인(scrypt) 로그인
        routes.ts               로컬 API
        read.ts                 화면 조회 모델(역할별 손님 표시)
        static.ts               화면 10개 서빙
      jobs/
        scheduler.ts            달력 가져오기·새벽(대조·백업·손님 파기)·건강 점검
        backup.ts               매일 14일치 백업·외장·복원(순번 기준 병합)·CSV·전체 묶음
        selfcheck.ts            자가 점검 + 자가 발전 판별(2주 비교·되돌림)
      ui/                       화면 10개(login/setup/today/calendar/ledger/cleaning/rooms/airbnb/staff/export) + assets
    updater/                    갱신기(윈도우 서비스 StayLocalUpdater)
      verify.ts                 판 정보 서명(Ed25519)·해시 검증
      index.ts                  6시간 확인·새벽 교체·건강검사·되돌림
  install/                      대행/셀프 설치·서비스 등록(WinSW)·해지 정리(PowerShell + XML)
  scripts/copy-assets.mjs       빌드 뒤 schema.sql·ui 를 dist 로 복사
  test/                         단위 시험(막힌 밤 2.6 네 경우·지문·달력 완전성)
```

### 윈도우 서비스 2개 (설계 6.1)

| 서비스 | 내용 | 실행 계정 | 창 |
|---|---|---|---|
| `StayLocal` 본체 | 화면 서버(127.0.0.1) + 에스큐라이트 + 일꾼 | 가상 서비스 계정(최소 권한) | 없음 |
| `StayLocalUpdater` 갱신기 | 새 판 확인·검증·교체·되돌림 | 로컬 시스템 | 없음 |

둘 다 **WinSW**(콘솔 없는 서비스 래퍼)로 등록해 **명령창이 한 번도 뜨지 않는다.** 작업 스케줄러·시작 프로그램을 쓰지 않는다. 자동 시작, 실패 시 1분 뒤 재시작.

### 화면 10개 (설계 4.1)

로그인 / 처음 설정(마법사 5단계·복구 문구) / 오늘(숫자 4개) / 14·30일 달력 / 예약 장부 / 청소 상태 /
객실·요금·입퇴실 시각 / 에어비앤비 연동(겹침 방지 명시·가져오기 5규칙+끝표식·보류 출구) / 직원·기기 / 내보내기·백업·해지.

전문가용 화면이다 — 글보다 숫자·표, 선 아이콘, 넉넉한 간격, 장식 상자·이모지·금색 없음, 100% 한국어. 손님 개인정보는 로컬에만.

### 대표 확정 원칙 (2026-12-25) — 코드에 박힌 자리

- **강제 자동배정 금지, 호실은 주인이 정함.** `booking.ts` 는 손님을 어떤 방에도 멋대로 넣지 않는다.
  미지정 예약은 겹침 방어용 **임시 자리**(`hold_unit_id`)만 잡고 화면에는 「미지정」으로 둔다. 방은 주인이 `assignRoom` 으로 정한다.
- **체크인 때 방 이동 없음.** `checkIn` 은 청소 전이어도 주인이 정한 방을 그대로 둔다.
- **채널(에어비앤비) 예약도 방을 멋대로 정하지 않음.** 가져오기 차단은 그 주소의 그 방만 막는다(겹치면 충돌로 기록, 자동 이동·삭제 없음).
- **직원 예약 입력 기본 꺼짐**(주인만). 숙소가 `site.staff_can_book` 로 켤 수 있다.
- **당일 대실**(퇴실>입실) 가능, **방 미지정 예약** 다룸.


## 2. 빌드·시험(라이브 없이 되는 정적 점검)

```
cd os/public/local
npm install              # better-sqlite3 는 네이티브 — 윈도우에서 빌드됨
npm run typecheck        # tsc --noEmit (형 검사)
npm run lint             # eslint
npm run build            # tsc + schema.sql·ui 복사
npm test                 # 단위 시험(막힌 밤 2.6 네 경우·지문·달력 완전성)
```

이 저장소에서 이미 돌린 정적 점검: **타입 검사 통과 · 린트 통과 · 단위 시험 14개 통과.**
(시험은 db 를 쓰지 않는 순수 함수만 — `time`·`digest`·`ical/parse`.)

### 「라이브 전 확인」(라이브 슈퍼베이스·실제 윈도우가 있어야 처음 확인)

- `better-sqlite3` 네이티브 빌드는 윈도우(노드 20+)에서 처음 실행한다. 정적 점검은 `--ignore-scripts` 로 돌렸다.
- 클라우드 RPC(`sync.*`) 실제 호출, 기기 토큰 발급(`pair-device`), 온라인 로그인 JWKS·앱 인증기(aal2) 흐름.
- `crypto.ts` 의 **DPAPI** 로 손님 열쇠·기기 토큰 감싸기/풀기(윈도우 서비스 계정에서).
- `updater` 의 폴더 전환(`current` 정션)·서비스 재시작·건강검사·되돌림, 그리고 판 정보 **Ed25519 공개키 교체**(`verify.ts`).
- WinSW 실행 파일·Node 런타임·설치 묶음(zip) 꾸리기.
- 내보내기 주소 해시의 클라우드 등록(주인 토큰 REST), 기기 끊기·해지(주인 RPC·엣지 함수).


## 3. 대표가 공개판 슈퍼베이스 계정을 주면 — 라이브 연결 절차

클라우드 쪽 준비는 [`../README.md`](../README.md) 2절을 먼저 따른다(새 프로젝트·비대칭 서명키·공개 가입 끄기·스키마 노출·마이그레이션·엣지 함수 배포·폰 화면). 그다음 로컬 본체는:

1. **설치 묶음 꾸리기.** `npm run build` 로 `dist` 를 만들고, `dist` + `runtime`(node.exe, WinSW.exe) + `install` 을 zip 으로 묶는다.
2. **대행 설치.** 숙소 컴퓨터에서 관리자 파워셸로:
   ```
   install\install-self.ps1 -BundleZip <묶음.zip> -PairingCode <짝짓기코드> -ExternalBackupPath <외장경로(있으면)>
   ```
   (대행 설치는 `install\install.ps1` — 사양 점검→풀기→폴더·권한→열쇠→서비스 2개→짝짓기→백신 예외→절전 끔→갱신 재시작 시간대→외장 백업→바로가기.)
3. **짝짓기.** 설치가 본체 `/api/pair` 로 클라우드 주소·발행키·조직/숙소 번호·짝짓기 코드를 넘긴다.
   본체가 `pair-device` 엣지 함수를 불러 기기 갱신 토큰을 받아 **DPAPI 로 감싸** 저장한다(라이브 전 확인).
4. **처음 설정.** 사장님이 바탕화면 「숙소 관리」(http://127.0.0.1:7325/) 를 열어 마법사를 진행한다. 복구 문구 24단어를 종이에 적는다.
5. **갱신 설정.** 배포 때 `install\staylocal-updater.xml` 의 `STAYLOCAL_UPDATE_FEED` 에 `version.json` 주소를 넣고,
   `src/updater/verify.ts` 의 `UPDATE_PUBLIC_KEY_PEM` 를 우리 Ed25519 공개키로 바꾼다.

> 라이브 슈퍼베이스 연결·배포는 대표 계정을 받은 뒤에만. 이 폴더의 코드는 그 전에는 네트워크를 쓰지 않는다.


## 4. 클라우드 계약과 맞춘 자리 (어긋나면 안 되는 곳)

- **올릴 열 허용 목록**(`sync/wire.ts` `ALLOWED`)은 서버 `app.apply_row` 의 허용 목록과 **정확히 같다**.
  목록 밖 열이 하나라도 있으면 서버가 그 행을 `unknown_field` 로 거절한다(손님 열 방어의 넷째 겹).
- **올리는 표는 site·unit·booking·cleaning 뿐**(설계 2.4). 충돌은 올리지 않고 `booking.has_conflict` 로만 전달한다(로컬 `outbox` 범위도 이 넷).
- **막힌 밤 지문**(`domain/digest.ts`)은 서버 `sync.verify` 와 같은 방식(오늘~`block_to-1`, 쉼표 이어 sha256). 단위 시험으로 고정했다.
- **순번**은 로컬 단조 증가만(에스큐라이트 autoincrement). 되감기 금지. 복원하면 세대를 올린다(`worker.fullResync`).
- **epoch 불일치**(`epoch_mismatch`/`epoch_bumped`) 시 로컬 상태를 `resyncing` 으로 전이하고 재동기화한다(감사 v2.1).
- **거절행**은 `outbox_rejected` 로 격리해 대기열을 막지 않고, 예약 격리가 1건이라도 있으면 내보내기가 중단된다(상태 줄 표시).


## 5. 남은 것 / 전제

- 2판으로 넘긴 것: 카드 키오스크·원격 도어락 실제 제어, 폰 쓰기, 전용 도메인, 양방향 동기화(설계 7·9.3).
- 설계의 「재확인 필요」(무료 한도·내장 메일·앱 인증기·자동 백업)는 라이브 전 슈퍼베이스 원문으로 확인한다.
- 각 묶음 끝마다 만든 쪽과 따로 페이블 계열 독립 감사를 붙인다(설계 10장).
