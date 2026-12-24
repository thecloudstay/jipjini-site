# 무인 숙박 「공개용 1판」 얇은 클라우드 — 백엔드

설계: [`docs/unmanned-os/03-설계-C-공개1판-v2.md`](../../docs/unmanned-os/03-설계-C-공개1판-v2.md) (3중 감사 통과판)

이 폴더는 공개용 1판의 **얇은 클라우드(슈퍼베이스) 백엔드**다. 비민감 요약의 읽기 사본과
계정·숙소·초대·짝짓기·해지의 원본만 둔다. **손님 이름·전화·메모·금액은 어느 표에도 열 자체가 없다.**

예약·청소의 유일한 기록 원본은 숙소 컴퓨터(로컬)다. 클라우드는 폰 조회용 사본일 뿐이다.

> 지금 상태: **배포 가능한 마이그레이션 + 자체 검증까지** 만들어 두었다.
> 라이브 슈퍼베이스 프로젝트는 아직 만들지 않았다(대표가 새 계정을 줘야 한다 — 아래 2절).


## 1. 폴더 구성

```
os/public/
  supabase/
    migrations/
      0001_core.sql          표 + 행 수준 보안(RLS) + 권한(익명 0, 사람 명시 부여)
      0002_sync_functions.sql 서버 함수(쓰기가 지나는 유일한 문) + 내보내기 판정
      0003_edge_support.sql   엣지 함수 받침: 주소별 호출수 제한 + 가입·초대·짝짓기·해지의 한 거래 쓰기
    functions/
      _shared/common.ts      공용 도우미(비밀 열쇠·해시·유출 비번 검사·입력 검사)
      signup/index.ts         주인 가입(시범코드)
      invite-accept/index.ts  직원 가입(초대코드)
      pair-device/index.ts    숙소 컴퓨터 짝짓기(기기 자격증명만 반환, 터널 토큰 없음)
      ical-export/index.ts    객실 .ics 내보내기(판정은 app.ical_lookup 을 그대로 따름)
      org-terminate/index.ts  해지(내보내기 안내 → 연쇄 삭제 → 파기 확인서)
      config.toml             함수별 JWT 검증 여부(공개 함수 넷은 끔, 해지는 켬)
  web/
    phone/                   폰 읽기 화면(읽기 전용 정적 화면) — index.html·style.css·app.js·config.example.js
  test/
    isolation_test.sql       교차 격리 자체 검증 27개(설계 3.7 + 감사 추가)
  README.md                  이 문서
```

### 엣지 함수 (2단계, Deno/TypeScript)

| 함수 | 호출자 | 하는 일 | 호출자 확인 |
|---|---|---|---|
| `signup` | 가입 화면(아직 계정 없음) | 인증 사용자 + 조직 + 주인 + 숙소 + 동의 기록 + 첫 짝짓기 코드. 짝짓기 코드를 1회 돌려줌 | 시범 가입 코드 해시 + 기한 + 1회, 유출 비번 검사, 주소별 분당 5회 |
| `invite-accept` | 직원 가입 화면 | 인증 사용자 + 직원 소속 행 | 초대 코드 해시 + 48시간 + 1회(서버 강제), 유출 비번 검사, 주소별 분당 5회 |
| `pair-device` | 숙소 컴퓨터 | 기기 계정 발급 + 옛 기기 삭제 + 세대 올림. **기기 세션(갱신 토큰)만** 반환 | 짝짓기 코드 해시 + 10분 + 1회, 주소별 분당 5회 |
| `ical-export` | 에어비앤비 | 토큰 → `app.ical_lookup` 판정. 200이면 사본으로 `.ics`, 503/404/429면 그 코드(빈 달력 금지) | 주소 속 256비트 토큰의 해시 일치(판정·횟수제한은 SQL이) |
| `org-terminate` | 주인(2단계 토큰) | prepare: 미리보기 + 비민감 요약 내보내기 + 안내 / confirm: 연쇄 삭제 + 조직 전용 계정 삭제 + 파기 확인서 | 주인의 `aal2` 토큰 + 숙소 이름 직접 입력 일치 |

- **비대칭 서명키 전제(감사 ⑤).** 함수는 공유 비밀(HS256)을 쓰지 않는다. 쓰는 열쇠는 「서비스 역할 비밀 열쇠」와 「공개 발행키(publishable/anon)」뿐이다. 사용자 토큰 서명 검증은 슈퍼베이스 관문이 공개키(JWKS)로 한다.
- **유출 비밀번호 검사.** `signup`·`invite-accept` 가 공개 대조 서비스를 **k-익명** 방식으로 직접 부른다(비밀번호 SHA-1 의 앞 5자만 보냄 — 비밀번호·전체 해시는 나가지 않는다). 바깥 서비스 장애 때는 가입을 막지 않는다(fail-open). 슈퍼베이스 내장 「유출 비밀번호 보호」는 무료 요금제에 없어 함수가 직접 한다.
- **쓰기는 한 거래로.** 여러 표에 걸친 쓰기(가입·초대·짝짓기·해지)는 `0003` 의 `app.*` 함수(service_role 전용)가 한 거래로 처리한다. 엣지 함수는 계정 생성(관리 API) 뒤 그 함수를 한 번 부른다. 실패하면 방금 만든 계정을 지운다(반쪽 상태 방지).

### 폰 읽기 화면 (`web/phone/`)

- 클라우드 비민감 요약만 읽는 **읽기 전용** 한 화면이다. 쓰기 경로가 없다.
- 로그인: 아이디 + 비밀번호 + 앱 인증기 6자리(2단계). 행 수준 보안이 `aal2` 를 요구하므로 인증기 통과가 필수다.
- 상태 줄(화면을 내려도 고정, 설계 4.2): **마지막 올리기 성공 · 밀린 건수 · 숙소 컴퓨터 마지막 응답**. 응답이 25분 넘게 없으면 밀린 건수 대신 경고 문구를 띄운다(클라우드가 실제 밀린 건수를 알 수 없으므로). 격리·불확실·재동기화·정지면 경고 + 「에어비앤비 내보내기 중단 중」.
- 오늘 숫자 4개(입실·퇴실·투숙 중·빈 방), 14일 달력, 청소 상태, 충돌·보류 알림. 전부 숙소 시간대 기준으로 계산.
- 공개값만 쓴다. `config.example.js` 를 `config.js` 로 복사해 프로젝트 주소·발행키를 채우면 켜진다.

### 만든 표 (전부 행 수준 보안 켬 + 강제)

| 표 | 쓰임 | 손님 열 |
|---|---|---|
| `org` | 조직(사업) | 없음 |
| `site` | 숙소 — 세대(`epoch`)·계정 판 번호(`member_version`)·상태 원본 | 없음 |
| `org_member` | 소속 — 사람(`owner`/`staff`) + 기기(`device`, 숙소 1곳에 묶임) | 없음 |
| `unit` | 객실 | 없음 |
| `booking` | 예약 요약 — 날짜·방·상태·막힌 밤만 | **열 자체 없음** |
| `cleaning` | 청소 상태 | 없음 |
| `conflict` | 충돌(외부 차단 ↔ 수동 예약) | 없음 |
| `device_state` | 숙소당 1행 — `through_seq`(받은 최대 순번)·행 수 계수·상태 숫자 | 없음 |
| `ical_export` | 달력 내보내기 주소 — **토큰은 해시만** | 없음 |
| `invite` | 직원 초대 — 코드 해시만(메일 주소 안 받음) | 없음 |
| `pairing` | 숙소 컴퓨터 짝짓기(1회용) 코드 해시 | 없음 |
| `account_log` | 계정·권한 변경 기록 | 없음 |
| `quarantine` | 격리(거절행) 기록 — 대기열을 막지 않도록 서버가 옮김 | 없음 |
| `consent_log` | 가입 자기 확인·동의 기록 | 없음 |
| `pilot_code` | 시범 가입 코드 해시 — 정책 없음(함수만 읽음) | 없음 |

### 핵심 함수

| 함수 | 부르는 쪽 | 하는 일 |
|---|---|---|
| `sync.push(epoch, status, rows)` | 기기 | **기기 쓰기가 지나는 유일한 문.** 변경분 반영 + 상태 숫자 기록. 빈 묶음이면 생존 신호 |
| `sync.pull_control()` | 기기 | 자기 조직 사람 계정 목록 + 숙소 상태(판 번호 바뀔 때만) |
| `sync.begin_resync()` / `sync.finish_resync()` | 기기 | 세대 올림·재동기화 / 옛 세대 지움 + active 복귀 |
| `sync.verify(units)` | 기기 | 막힌 밤 지문 대조. 다르면 `uncertain` |
| `sync.suspend_device(site_id)` | 주인 | 기기 끊기(정지) — 소속 행을 직접 못 쓰므로 유일한 실행 수단 |
| `app.ical_lookup(token_hash)` | 내부(서비스 역할) | 내보내기 판정(200/503/404/429) + 신선할 때 막힌 밤 범위 |
| `app.admin_mark_owner_reset(org, actor)` | 내부(서비스 역할) | 주인 비밀번호 재설정 "자리"(실제 변경은 인증 관리 API) |

### 감사 지적이 코드에 들어간 자리

- **① 순번은 서버가 관리.** `device_state.through_seq`. 터무니없이 큰 순번이면 세대를 올려 강제 재동기화
  (`sync.push` ③-c). 조건부 갱신 `(epoch,seq) <`로만 반영. 거절 행은 `quarantine` 으로 옮기고 뒤 행 계속.
- **② 기기 직접 쓰기 0.** `site·unit·booking·cleaning·conflict·device_state` 에 쓰기 정책이 없다.
  조직·숙소는 `sync.push` 가 소속에서 정하고 요청값은 무시. 객실 소속은 복합 외래 키로 검증.
  행 수 상한은 계수 열(`booking_count`/`unit_count`)로. 한도 초과·거절은 **예외가 아닌 반환값**.
- **③ 권한.** 함수 실행권한을 전역형 `alter default privileges ... revoke execute on functions from public`
  으로 거둔다. 사람(`authenticated`)에게 필요한 표 **읽기 권한을 명시 부여**. 익명(`anon`)은 실행·표접근 0.
  보안정의 함수 소유자(배포 때 `postgres`)는 정책 우회 역할.
- **④ 기기 끊기 함수** `sync.suspend_device`, 주인 재설정 **자리** `app.admin_mark_owner_reset`.
- **⑤ 토큰.** 비대칭 서명키 전제(아래 2절). 공유 비밀 금지. 내보내기 토큰은 해시만 저장.
- **⑥ 내보내기 방어.** `app.ical_lookup` 은 구조적으로 빌 수 있는 상태
  (짝짓기 직후·재동기화·정지·해지·무효 토큰)에서만 503/404. 그 밖(꺼짐·끊김·밀림·격리)도
  **빈 달력이 아니라** 503. 낡음 상태에 득 없는 과잉 응답은 넣지 않았다(설계 5.6 표 그대로).


## 2. 대표가 새 슈퍼베이스 계정을 주면 할 일

공개판은 운휴원·집지니와 **다른 계정/조직**이어야 한다(설계 9.4). 순서는 이렇다.

1. **새 슈퍼베이스 프로젝트 생성.** 공개판 전용 계정으로 빈 프로젝트를 만든다.
   폰 읽기 화면을 올릴 무료 정적 호스팅 계정도 같이 잡는다.

2. **인증(JWT) 서명키를 "비대칭"으로 전환** (감사 ⑤, 필수).
   - 대시보드 → Authentication → JWT Keys 에서 **비대칭(ECC `ES256` 또는 RSA `RS256`)** 키를 쓴다.
   - 공유 비밀(`HS256`, Legacy JWT Secret)은 쓰지 않는다. 숙소 컴퓨터·폰 화면에는 **공개키(JWKS)만** 내려간다.
   - 비밀키는 슈퍼베이스가 쥐고, 토큰 발급은 엣지 함수가 한다.

3. **공개 가입 끄기.** Authentication → Sign In / Providers 에서 이메일 공개 가입을 끈다.
   계정은 엣지 함수(`signup`·`invite-accept`·`pair-device`)만 관리 권한으로 만든다(2단계 작업, 아직 미구현).

4. **API 노출 스키마 설정** (PostgREST).
   - 노출: `public`, `sync` (기기·사람이 부르는 함수가 여기 있다).
   - **노출 금지: `app`** (정책 도우미·내부 함수. API 로 나오면 안 된다).
   - 대시보드 → Project Settings → API → Exposed schemas 에 `public, sync` 를 넣는다(`app` 은 빼둔다).

5. **마이그레이션 적용.**
   ```
   # supabase CLI 로(권장)
   supabase link --project-ref <새_프로젝트_ref>
   supabase db push    # 0001_core.sql → 0002_sync_functions.sql → 0003_edge_support.sql 순서로 적용
   ```
   또는 SQL 편집기에서 `0001_core.sql` → `0002_sync_functions.sql` → `0003_edge_support.sql` 순서로 그대로 실행한다.
   (이 폴더의 `supabase/` 를 프로젝트 루트로 쓰거나, 세 파일을 프로젝트의 migrations 로 복사한다.)

6. **엣지 함수 배포 + 환경 변수.** 폴더 `supabase/functions/` 를 그대로 올린다.
   ```
   supabase functions deploy signup invite-accept pair-device ical-export org-terminate
   # config.toml 이 공개 함수 넷의 verify_jwt=false 를 함께 적용한다(ical-export 는 반드시 꺼야 에어비앤비가 부른다).
   ```
   함수 비밀값은 **환경 변수로만** 둔다(함수 본문·클라이언트에 박지 않는다).
   - `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` — 슈퍼베이스 기본 제공(대개 자동 주입)
   - `SUPABASE_ANON_KEY`(= publishable) — `pair-device` 의 기기 세션 발급과 `org-terminate` 의 주인 토큰 확인에 쓴다
   - `ALLOWED_ORIGINS` — 가입·계정·해지 화면의 출처(쉼표 구분). 비우면 교차 출처 호출을 막는다. `pair-device`·`ical-export` 는 서버 간 호출이라 CORS 를 쓰지 않는다.
   - 내보내기 토큰 해시 방식: `sha256(16진 256비트 토큰)` — DB에는 해시만. 코드(시범·초대·짝짓기)도 `sha256` 해시만 저장.

7. **폰 읽기 화면 올리기(무료 정적 호스팅).** `web/phone/` 를 올린다.
   `config.example.js` 를 `config.js` 로 복사해 프로젝트 주소와 **발행키(공개값)** 를 채운다. 비밀 열쇠는 넣지 않는다.

8. **배포 검사(출시 조건).** 아래 3절 자체 검증 27개가 전부 통과해야 라이브로 넓힌다.
   만든 쪽과 따로 페이블 계열 독립 감사를 한 번 더 붙인다(설계 3.7, 10장).

> **라이브 전 확인(2단계에서 로컬로 못 돌린 것):**
> - 엣지 함수는 라이브 슈퍼베이스가 없어 **정적 점검(deno check·deno lint 통과)** 까지만 했다.
>   관리 API 로 계정 만들기, 기기 세션 발급, 앱 인증기 2단계 흐름은 라이브에서 처음 확인한다.
> - `0003` 에 `grant usage on schema app to service_role` 을 넣었다. 이게 없으면 `app.ical_lookup`(0002)·
>   `app.*`(0003) 를 엣지 함수(서비스 역할)가 부르지 못한다. 격리 자체 시험은 postgres 로 불러 이 구멍을 못 드러냈다. 라이브 배포 때 실제 호출로 한 번 확인한다.
> - 유출 비번 대조 서비스(`api.pwnedpasswords.com`) 가 함수 런타임에서 닿는지 확인한다(안 닿으면 fail-open).

> 1판에서 아직 만들지 않은 것: **로컬 본체**(윈도우 서비스 2개·에스큐라이트·화면 10개). 이 클라우드 조각과 로컬 본체가 만나야 한 판이 선다. 구현 순서는 설계 10장 표 참고.


## 3. 자체 검증 돌리는 법

임시 로컬 포스트그레스(14 이상)에 적용해 교차 격리를 시험한다. 슈퍼베이스 없이 돈다.
시험 파일이 슈퍼베이스 자리표(`auth` 스키마·`anon`/`authenticated`/`service_role` 역할)를 먼저 만든 뒤
마이그레이션 둘을 적용하고, 27개 시험을 돌려 결과를 표로 찍는다. 하나라도 실패하면 0 아닌 코드로 끝난다.

```
# os/public 안에서
createdb stay_pub
psql -d stay_pub -f test/isolation_test.sql
```

검사하는 것(설계 3.7 13개 + 감사 추가):
자기숙소+남조직 / 남객실 / 남예약 덮어쓰기 / **같은 조직 둘째 숙소 교차** / **순번 오염·되감기** /
격리 1건이 뒤 행을 막지 않는지 / 한도 초과가 반환값인지 / 전역 권한 회수가 실제로 듣는지 /
로그인 역할 표 읽기가 되는지 / 익명 실행·RLS 꺼짐 0 / 가짜 손님 100건이 한 건도 저장 안 되는지 /
내보내기 판정 상태별 http 코드 / force RLS 여도 서버 함수가 실제로 쓰는지 / 기기 끊기.

마지막으로 확인한 결과: **27개 전부 통과**(PostgreSQL 16).


## 4. `sync.push` 묶음(wire) 형식

```jsonc
sync.push(
  p_epoch := 0,                       // 기기가 아는 세대. 서버 세대와 다르면 epoch_mismatch
  p_status := {                        // 숫자만 반영됨(글자는 app_version 20자뿐)
    "pending_count": 0, "oldest_pending_sec": 0,
    "rejected_count": 0, "rejected_booking": 0,
    "disk_free_mb": 12000, "feed_fail_count": 0,
    "backup_ok_at": "2026-12-24T19:00:00Z", "app_version": "1.0.0"
  },
  p_rows := [                          // 순번 오름차순으로 처리. 최대 200행·256KB
    { "t":"booking", "seq":123, "op":"upsert", "d": {
        "id":"<uuid>", "unit_id":"<uuid|null>", "block_unit_id":"<uuid>",
        "stay_type":"night|dayuse", "checkin_at":"...Z", "checkout_at":"...Z",
        "block_from":"YYYY-MM-DD", "block_to":"YYYY-MM-DD",
        "status":"held|confirmed|checked_in|checked_out|cancelled|no_show",
        "source":"manual|airbnb_block", "has_conflict":false, "deleted_at":null } }
  ]
)
```

표별 허용 열은 `0002_sync_functions.sql` 의 `app.apply_row` 안에 상수로 박혀 있다.
목록 밖 열이 하나라도 있으면 그 행은 `unknown_field` 로 거절된다(손님 열 방어의 넷째 겹).

응답:
```jsonc
{ "ok": true, "epoch": 0, "site_state": "active", "member_version": 0,
  "counts": { "applied": 1, "stale": 0, "rejected": 0 },
  "results": [ /* applied 가 아닌 행만: {seq, r, why?} */ ] }
```


## 5. 남은 것 / 전제

- **엣지 함수 다섯·폰 읽기 화면은 만들었다**(이 폴더 `supabase/functions/`·`web/phone/`). 정적 점검까지 마쳤고, 라이브 확인은 위 2절 「라이브 전 확인」 참고.
- **로컬 본체는 아직 없다**(윈도우 서비스 2개·에스큐라이트·화면 10개 — 1판의 마지막 조각, 설계 10장 3~10 묶음).
- 달력 글(.ics) 만들기는 `ical-export` 가 기존 `os/supabase/functions/ical/index.ts` 의 줄 접기·날짜 처리 방식을 재사용한다.
  판정은 전적으로 `app.ical_lookup` 을 따른다(200이면 사본으로 달력, 그 밖엔 그 코드 — 빈 달력 금지).
- 설계 문서의 「재확인 필요」 항목(무료 사업 수 단위, 내장 메일 한도, 앱 인증기 포함 여부, 자동 백업)은
  라이브 전에 슈퍼베이스 원문으로 확인한다.
