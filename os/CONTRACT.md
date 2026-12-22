# 무인 운영 코어 1차 — 구현 계약서

구현 일꾼 4명이 이 문서와 `os/supabase/migrations/0001_core.sql` 만 보고 동시에 작업한다.
여기 적힌 이름·인자·반환 모양은 바꾸지 않는다. 바꿔야 하면 멈추고 보고한다.

## 0. 고정값

| 항목 | 값 |
|---|---|
| 코어 주소 `CORE` | `https://qqjxtdcdwuknzthqveoi.supabase.co` |
| 코어 공개키 `CORE_KEY` | `sb_publishable_vJoGJLJlFZA7STLh9NawoA_SfKgVh3N` |
| 코어 세션 저장 키 | localStorage `sb-qqjxtdcdwuknzthqveoi-auth-token` |
| 기존 주소 `OLD` | `https://pnqyysuyrovgnmrchrrg.supabase.co` |
| 기존 세션 저장 키 | localStorage `sb-pnqyysuyrovgnmrchrrg-auth-token` |
| 기존 공개키 `OLD_ANON` | `console/vendit/index.html` 의 `ANON` 상수와 같은 값 |

비밀값(서비스 키, 장치 토큰)은 저장소에 쓰지 않는다. 공개키 두 개만 화면 파일에 둔다.

## 1. 파일 위치와 담당

| 담당 | 파일 | 비고 |
|---|---|---|
| 가 (DB) | `os/supabase/migrations/0001_core.sql` 적용, `os/supabase/seed.sql` 작성·적용 | 스키마는 이미 작성됨. 고치지 말고 그대로 적용 |
| 나 (엣지함수) | `os/supabase/functions/sso-bridge/index.ts`, `device-api/index.ts`, `ical/index.ts`, `os/supabase/config.toml` | 셋 다 `verify_jwt = false`, 인증은 함수 안에서 직접 |
| 다 (화면) | `console/os/index.html` 한 파일 | 라이브러리 없이 fetch 만. 주소는 `https://jipjini.com/console/os/` |
| 라 (장치·검증) | `os/agent/README.md`(장치 규격 사본·시험용 호출 예), 끝에서 끝까지 시험 | 키오스크 PC 에는 아무것도 올리지 않는다 |

## 2. 자료 모양 (요약)

전 테이블 RLS. 로그인 사용자는 자기 조직(`org_member`) 행만 본다. anon 은 아무것도 못 한다.
역할 서열: `owner` > `manager` > `staff`.

| 테이블 | 화면이 직접 하는 일 | 핵심 열 |
|---|---|---|
| `org` | 읽기 | id, name |
| `org_member` | 읽기 | org_id, user_id, role |
| `site` | 읽기·추가·수정(manager) | id, org_id, name, timezone |
| `unit` | 읽기·추가·수정(manager) | id, org_id, site_id, type, name, attrs, sort, active |
| `inventory` | 읽기, 쓰기(manager) | unit_id, item, day, qty, price, closed |
| `customer` | 읽기·추가·수정 | id, org_id, name, phone, memo |
| `occupancy` | 읽기·추가·수정 (삭제 없음, 취소는 status) | 아래 2.1 |
| `payment` | 읽기, 쓰기(manager) | occupancy_id, amount, method, status |
| `stock_ledger` | 읽기·추가만 | unit_id, item, delta, reason |
| `device` | 읽기, name·active·attrs 수정(manager) | id, site_id, name, kind, active, last_seen_at |
| `device_command` | 읽기만. 쓰기는 RPC 로만 | 아래 2.2 |
| `device_command_log` | 읽기만 | command_id, from_status, to_status, actor_type, actor_id, detail, created_at |
| `channel_feed` | 읽기·쓰기(manager) | id, unit_id, direction, token, import_url, active |
| `sso_grant`, `device_secret` | 접근 불가 | 엣지함수도 RPC 로만 |

`unit.attrs` 약속 키: `vendit_room_id`(벤디트 방 UUID), `room_no`(예: `"408"`).
`device.kind`: `vendit_bridge`(사람이 화면에서 기존 벤디트 경로로 대신 실행) 또는 `agent`(현장 통제기).

### 2.1 occupancy

```
id, org_id, site_id, unit_id, customer_id(null 가능),
kind: 'stay' | 'block' | 'sale'            (기본 stay)
status: 'booked' | 'checked_in' | 'checked_out' | 'cancelled' | 'no_show'   (기본 booked)
start_at, end_at (timestamptz, end_at > start_at),
source(기본 'console'), source_ref, guest_count, amount, memo, is_test(기본 false),
created_by(자동), created_at, updated_at
```

같은 유닛에서 `kind in (stay, block)` 이고 `status in (booked, checked_in)` 인 행끼리는 시간이 겹칠 수 없다.
겹치면 응답 본문 `code` 가 `"23P01"` 이다. 화면 문구: 「이미 예약이 있는 시간입니다」.

### 2.2 device_command

```
id, org_id, device_id, occupancy_id, unit_id,
kind: 'issue_key',
payload: { action:"issueKeyCard", unit_name, room_no, vendit_room_id, receipt:false,
           valid_from, valid_until, reissue },
idempotency_key,
status: 'queued' | 'claimed' | 'sent' | 'confirmed' | 'failed' | 'expired',
error_code(실패 때만), 
result: { claimed:{..}, sent:{..}, confirmed|failed:{..} }   // 단계 이름 아래에 그때 넘긴 detail
created_by, created_at, claimed_at, sent_at, finished_at, expires_at, updated_at
```

상태기계 (이 밖의 전이는 DB 가 거부한다):

```
queued  → claimed | failed | expired
claimed → sent    | failed | expired
sent    → confirmed | failed | expired
confirmed, failed, expired = 끝. 다시 못 바꾼다.
```

| 상태 | 뜻 |
|---|---|
| queued | 명령 만들어짐. 10분 안에 집어 가지 않으면 expired |
| claimed | 실행자가 집어 감(한 번만 가능). 5분 안에 sent 보고가 없으면 expired |
| sent | 물리 실행을 요청함(전달 성공일 뿐, 배출·문열림 증명 아님). 24시간 안에 결과 기록이 없으면 expired |
| confirmed | 사람이 「카드 나옴 + 문 열림」을 확인 |
| failed | 실패 또는 취소. `error_code` 참조 |
| expired | 기한 넘김. claimed·sent 에서 온 expired 는 「실행됐을 수도 있음, 결과 모름」 |

자동 재시도는 어디에도 없다. 실패·만료 뒤 다시 하려면 사람이 버튼을 다시 눌러 새 중복방지키로 새 명령을 만든다.

## 3. 화면이 쓰는 REST

공통 머리말: `apikey: CORE_KEY`, `Authorization: Bearer <코어 access_token>`, `Content-Type: application/json`.
오류 본문은 `{ code, message, details, hint }`. **HTTP 상태가 아니라 `code`·`message` 로 판단한다.**

| 용도 | 호출 |
|---|---|
| 내 조직 | `GET /rest/v1/org_member?select=org_id,role,org(id,name)&user_id=eq.<uid>` |
| 사업장 | `GET /rest/v1/site?select=id,org_id,name,timezone&active=is.true&order=name` |
| 객실 | `GET /rest/v1/unit?select=id,org_id,site_id,name,type,attrs,sort&site_id=eq.<site>&active=is.true&order=sort,name` |
| 장치 | `GET /rest/v1/device?select=id,name,kind,active,last_seen_at&site_id=eq.<site>&active=is.true` |
| 예약 만들기 | `POST /rest/v1/occupancy` + `Prefer: return=representation`, 본문은 4.2 |
| 예약 목록 | `GET /rest/v1/occupancy?select=*&site_id=eq.<site>&is_test=is.true&order=created_at.desc&limit=20` |
| 예약 취소 | `PATCH /rest/v1/occupancy?id=eq.<id>` 본문 `{"status":"cancelled"}` |
| 명령 1건 | `GET /rest/v1/device_command?select=*&id=eq.<id>` |
| 예약의 명령들 | `GET /rest/v1/device_command?select=*&occupancy_id=eq.<id>&order=created_at.desc` |
| 명령 기록 | `GET /rest/v1/device_command_log?select=*&command_id=eq.<id>&order=id` |

명령 상태 갱신은 진행 중(queued·claimed·sent)일 때만 3초 간격으로 「명령 1건」을 다시 읽는다. 실시간 구독은 쓰지 않는다.

## 4. RPC (화면용)

호출: `POST /rest/v1/rpc/<이름>`, 본문은 인자 이름 그대로의 JSON. 머리말은 3장과 같다.
업무 오류는 `code:"P0001"` + `message:<오류코드>`. 권한 없음은 `code:"42501"`, `message:"forbidden"`.
명령을 돌려주는 RPC 는 모두 2.2 의 명령 객체 하나를 돌려준다.

### 4.1 issue_command_create — 발급 명령 생성

| 인자 | 형 | 설명 |
|---|---|---|
| `p_occupancy_id` | uuid | 필수 |
| `p_idempotency_key` | text(8~100자) | 필수. 확인창을 열 때 `crypto.randomUUID()` 로 한 번 만들고, 그 확인창에서 나간 요청에는 끝까지 같은 값을 쓴다 |
| `p_device_id` | uuid | 화면은 항상 넣는다(`kind = vendit_bridge` 인 장치) |
| `p_reissue` | boolean | 기본 false. 한 번이라도 집어 간 발급이 있는 예약에 다시 발급할 때만 true |

반환: 명령 객체 + `deduped`(true 면 같은 키의 기존 명령을 돌려준 것. 새로 만들지 않았다).

| 오류코드 | 뜻 | 화면 문구 |
|---|---|---|
| `invalid_idempotency_key` | 키 형식 오류 | 다시 시도해 주세요 |
| `idempotency_conflict` | 같은 키가 다른 예약에 쓰임 | 다시 시도해 주세요 |
| `occupancy_not_stay` | 숙박 예약이 아님 | 숙박 예약만 발급할 수 있습니다 |
| `occupancy_not_active` | 취소·퇴실 등 | 취소되었거나 끝난 예약입니다 |
| `occupancy_ended` | 종료 시각 지남 | 이용 시간이 지난 예약입니다 |
| `too_early` | 시작이 24시간보다 더 뒤 | 입실 24시간 전부터 발급할 수 있습니다 |
| `unit_inactive` | 객실 꺼짐 | 사용 중지된 객실입니다 |
| `device_required` / `device_not_found` / `device_inactive` / `device_site_mismatch` | 장치 문제 | 발급 장치를 확인해 주세요 |
| `unit_not_mapped` | `vendit_room_id` 없음 | 객실 연결 정보가 없습니다 |
| `active_command_exists` | 진행 중 명령이 이미 있음 | 진행 중인 발급이 있습니다 |
| `already_issued` | 한 번이라도 집어 간 발급이 있음(결과를 모르는 실패·만료 포함) | 이미 발급된 예약입니다. 재발급하시겠습니까? |

### 4.2 command_advance — 화면이 대신 실행하는 장치의 전이

인자: `p_command_id uuid`, `p_to text`(`claimed` / `sent` / `failed`), `p_detail jsonb`(기본 `{}`).
`failed` 일 때 `p_detail.error_code` 가 명령의 `error_code` 가 된다(없으면 `failed`).

| 오류코드 | 뜻 |
|---|---|
| `invalid_target` | `p_to` 값 오류 |
| `not_bridge_device` | 현장 통제기 명령은 화면에서 실행할 수 없다(대기 중 취소만 가능) |
| `command_expired` | 대기 10분을 넘겨 집을 수 없음 |
| `invalid_transition` | 순서에 맞지 않음. `claimed` 요청에서 나오면 **다른 창이 이미 집어 간 것이므로 실행하지 않는다** |
| `terminal_state` | 이미 끝난 명령 |
| `occupancy_changed` | 명령을 만든 뒤 예약이 취소·변경됨. 실행하지 않는다 |

화면이 쓰는 `error_code` 값: `cancelled`(사람이 취소), `bridge_rejected`(벤디트가 ok 아님), `bridge_unknown`(통신 오류·시간 초과로 결과 모름).

### 4.3 command_confirm — 문열림 결과 기록

인자: `p_command_id uuid`, `p_dispensed boolean`, `p_door_opened boolean`, `p_note text`(선택).
`sent` 상태에서만. 둘 다 true 면 `confirmed`, 아니면 `failed`(`error_code` = `not_dispensed` 또는 `door_not_opened`).
기록은 `result.confirmed` 또는 `result.failed` 에 `{dispensed, door_opened, note}` 로 남는다.
오류: `not_sent`, `invalid_argument`.

### 4.4 그 밖

| RPC | 인자 | 반환 | 용도 |
|---|---|---|---|
| `command_expire_stale` | 없음 | 정수(닫은 건수) | 화면을 열 때 한 번 호출 |
| `device_register` | `p_site_id uuid`, `p_name text`, `p_kind text`(기본 `agent`) | `{device_id, token}` | manager 이상. 토큰은 이때 한 번만 보인다. 오늘 화면에는 넣지 않는다 |

## 5. 엣지함수

공통: 응답은 JSON `{ ok:true, ... }` 또는 `{ ok:false, error:"<코드>" }`. 함수 안에서 코어 DB 는 서비스 키 클라이언트로 4·5장 RPC 만 부른다.
자동 제공 환경값: `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`. 따로 넣을 비밀값: `OLD_SUPABASE_URL`, `OLD_SUPABASE_ANON_KEY`.
서비스 전용 RPC 의 업무 오류는 `message` 에 코드가 온다. 아래 표대로 HTTP 상태로 바꾼다.

### 5.1 sso-bridge — 기존 세션을 코어 세션으로

`POST {CORE}/functions/v1/sso-bridge`
머리말: `Content-Type: application/json`, `apikey: CORE_KEY`. 본문: `{ "old_access_token": "<기존 access_token>" }`.
CORS: `https://jipjini.com`, `https://www.jipjini.com` 만 허용. `OPTIONS` 는 204.

처리 순서:

1. `GET {OLD}/auth/v1/user` (`apikey: OLD_ANON`, `Authorization: Bearer <old_access_token>`) → 실패면 401.
2. 메일 = 기존 사용자의 email 소문자. 없으면 `old-<uid>@sso.invalid`.
3. `rpc sso_allowed({ p_old_uid, p_email })` → `{ allowed, user_id }`. `allowed` 가 false 면 403.
4. `user_id` 가 null 이면 `auth.admin.createUser({ email, email_confirm:true, app_metadata:{ old_uid } })`. 「이미 있음」 오류면 3번을 다시 불러 `user_id` 를 얻는다.
5. `rpc sso_attach({ p_user_id, p_old_uid })`.
6. `auth.admin.generateLink({ type:"magiclink", email })` → `properties.hashed_token`. 메일은 나가지 않는다.

성공 200: `{ ok:true, email, token_hash, verify_type:"email" }`

| 상태 | error | 뜻 |
|---|---|---|
| 400 | `bad_request` | 본문 없음·토큰 없음 |
| 401 | `old_session_invalid` | 기존 세션 만료 → 화면이 기존 세션을 갱신하고 한 번만 다시 시도 |
| 403 | `not_allowed` | 허용목록에 없음 |
| 405 | `method_not_allowed` | |
| 409 | `account_conflict` | 같은 메일의 코어 계정이 다른 경로로 이미 있음 |
| 502 | `old_unreachable` | 기존 프로젝트 응답 없음 |
| 500 | `internal` | 그 밖 |

브라우저 다음 단계: `POST {CORE}/auth/v1/verify` (`apikey: CORE_KEY`), 본문 `{ "type":"email", "token_hash":"..." }`
→ 200 `{ access_token, refresh_token, expires_in, expires_at, user }` 를 코어 세션 저장 키에 그대로 저장.
(`type:"email"` 이 4xx 면 `"magiclink"` 로 한 번만 다시 시도.)
이후 갱신: `POST {CORE}/auth/v1/token?grant_type=refresh_token` 본문 `{ refresh_token }`. 갱신이 실패하면 다리를 처음부터 다시 탄다.

### 5.2 device-api — 현장 통제기 전용

`POST {CORE}/functions/v1/device-api`
머리말: `Content-Type: application/json`, `x-device-token: <장치 토큰>`. 브라우저용이 아니므로 CORS 없음.

| 본문 | 부르는 RPC | 성공 200 |
|---|---|---|
| `{ "op":"poll", "limit":1 }` | `device_poll({ p_token, p_limit })` | `{ ok:true, device_id, server_time, poll_after_ms, commands:[명령 객체] }` |
| `{ "op":"report", "command_id":"...", "status":"sent"|"confirmed"|"failed", "detail":{...} }` | `device_report({ p_token, p_command_id, p_status, p_detail })` | `{ ok:true, command:명령 객체 }` |

| 상태 | error | 원인(RPC message) |
|---|---|---|
| 401 | `invalid_token` | 머리말 없음, `invalid_token` |
| 400 | `bad_request` | op·필드 오류, `invalid_target` |
| 404 | `command_not_found` | 이 장치의 명령이 아님 |
| 409 | `invalid_transition` / `terminal_state` | 순서 오류, 이미 끝난 명령(만료 포함) |
| 405 | `method_not_allowed` | |
| 500 | `internal` | 그 밖 |

### 5.3 ical — 객실별 .ics 내보내기

`GET {CORE}/functions/v1/ical/<token>.ics` — 인증 없음. 토큰(64자)이 곧 권한.
`rpc ical_feed({ p_token })` → `{ feed_id, unit_id, unit_name, site_name, timezone, generated_at, events:[{ id, start_at, end_at, updated_at }] }`.
`feed_not_found` 또는 형식이 다른 토큰은 404 `Not found`(이유를 밝히지 않는다).

성공 200, `Content-Type: text/calendar; charset=utf-8`, `Cache-Control: public, max-age=300`, 줄 끝은 CRLF:

```
BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//muin-os//ical 1.0//KO
CALSCALE:GREGORIAN
METHOD:PUBLISH
X-WR-CALNAME:<unit_name>
BEGIN:VEVENT
UID:<id>@muin-os
DTSTAMP:<updated_at, UTC, yyyymmddThhmmssZ>
DTSTART;VALUE=DATE:<start_at 의 사업장 시간대 날짜>
DTEND;VALUE=DATE:<end_at 의 사업장 시간대 날짜. 시작일보다 뒤가 아니면 시작일+1>
SUMMARY:Reserved
END:VEVENT
END:VCALENDAR
```

이름·전화·메모·금액은 넣지 않는다. 시험 예약(`is_test`)은 내보내지 않는다.
피드 만들기: `POST /rest/v1/channel_feed` 본문 `{ org_id, unit_id, direction:"export" }` + `Prefer: return=representation` → 돌아온 `token` 으로 주소를 만든다.

### 5.4 ical 가져오기 — 오늘 만들지 않는다

자리만 잡아 둠: `channel_feed.direction = 'import'`, `import_url`, `last_synced_at`, `last_status`, 그리고 `occupancy (org_id, source, source_ref)` 중복 방지. 함수 이름은 `ical-import` 로 예약.

## 6. 시험 화면 `console/os/index.html`

한 화면에 단계가 위에서 아래로. 끝난 단계는 결과 한 줄을 남기고 다음 단계가 열린다. 글은 모두 한국어, 이모지 없음, 간격 넉넉히.

| 단계 | 화면 | 부르는 것 |
|---|---|---|
| 1. 로그인 | 자동. 실패하면 「기존 콘솔에서 먼저 로그인해 주세요」 | 코어 세션이 있으면 그대로(만료 임박이면 갱신). 없으면 기존 세션 읽기 → `sso-bridge` → `/auth/v1/verify` → 저장. 이어서 `command_expire_stale` |
| 2. 객실 고르기 | 사업장 이름, 객실 목록, 발급 장치 이름 | `org_member` → `site` → `unit` → `device`(`kind=vendit_bridge` 한 대를 발급 장치로) |
| 3. 시험 예약 | 시작(기본 지금)·종료(기본 내일 11시) 입력, 「시험 예약 만들기」 | `POST occupancy` 본문 `{ org_id, site_id, unit_id, kind:"stay", start_at, end_at, source:"test", is_test:true, memo:"현장 시험" }`. 이미 있는 시험 예약을 골라 이어서 할 수도 있다 |
| 4. 카드 발급 | 「카드 발급」 버튼 → 확인창(객실 이름, 「실제 카드가 배출됩니다」) → 확인 | 아래 6.1 순서 |
| 5. 문 확인 | 「카드가 나왔습니까」 예/아니오, 「문이 열렸습니까」 예/아니오, 메모, 「결과 기록」 | `command_confirm` |
| 6. 결과 | 명령 상태, 단계별 시각, 기록 목록. 「시험 예약 정리」 버튼 | `device_command`, `device_command_log`, `PATCH occupancy {status:"cancelled"}` |

### 6.1 카드 발급 순서 (버튼 한 번 + 확인창 한 번 = 물리 실행 최대 한 번)

1. 기존 세션의 `expires_at` 이 60초 안이면 **먼저** 갱신한다.
2. `issue_command_create(p_occupancy_id, p_idempotency_key, p_device_id)`.
   `deduped` 가 true 이고 `status` 가 `queued` 가 아니면 실행하지 않고 그 명령의 현재 상태만 보여 준다.
3. `command_advance(id, "claimed")`. 오류면 여기서 멈춘다(실행 안 함).
4. `POST {OLD}/functions/v1/vendit-key` 본문 `{ roomId: payload.vendit_room_id, action:"issueKeyCard", receipt:false }`, 기존 access_token, 시간 제한 20초.
   **이 요청은 단 한 번만 보낸다.** 예외는 응답이 401 인 경우 하나뿐(요청이 처리되기 전에 거절된 것) — 갱신 뒤 한 번 더.
5. 결과 기록:
   - `ok:true` → `command_advance(id, "sent", { bridge:{ ok:true, http:200 } })`
   - 응답은 왔는데 ok 아님 → `command_advance(id, "failed", { error_code:"bridge_rejected", bridge:{ http, body } })`
   - 통신 오류·시간 초과 → `command_advance(id, "failed", { error_code:"bridge_unknown" })`, 화면에 「결과를 알 수 없습니다. 카드가 나왔는지 확인해 주세요」
6. 참고 표시(판정에 쓰지 않음): `vendit-key { mode:"status" }` 의 `items` 중 `template = KEY_CARD_DISPENSE` 이고 `objective` 가 `room_no + "호"` 로 시작하는 최근 항목.
7. 발급 중에는 버튼을 잠근다. 실패·만료 뒤 재시도는 사람이 버튼을 다시 눌러 확인창을 새로 열 때만(새 키).

`sent` 는 「전달됨」으로만 표시한다. 「발급 완료」라는 말은 5단계에서 confirmed 가 된 뒤에만 쓴다.

## 7. 장치 에이전트 규격 (현장 통제기, 다음 단계용)

1. 등록: 화면 또는 관리자가 `device_register` 로 토큰을 받아 통제기에만 저장한다.
2. 폴링: `device-api` `op:"poll"` 을 응답의 `poll_after_ms`(지금 10000) 간격으로. 실패하면 간격을 두 배씩, 최대 60초.
3. 폴링 응답에 온 명령은 이미 `claimed` 다. 같은 명령은 다시 오지 않는다.
4. 실행 전에 명령 id 를 통제기 저장소에 먼저 적는다. `expires_at` 이 10초 안으로 남았으면 실행하지 않고 `failed`(`error_code:"expired_before_execute"`) 보고.
5. 물리 실행은 명령당 한 번. 실행 요청을 보낸 직후 `report status:"sent"`.
6. 하드웨어 증거(배출 감지 등)가 있으면 `confirmed`, 오류면 `failed` + `detail.error_code`. 증거가 없으면 `sent` 에서 멈추고 사람이 화면에서 기록한다.
7. 보고가 실패하면 같은 보고를 다시 보낸다(같은 상태 재보고는 안전). **실행은 다시 하지 않는다.**
8. 다시 켜졌을 때 저장소에 「집었지만 보고 못 한」 명령이 있으면 실행하지 않고 `failed`(`error_code:"agent_restart_unknown"`) 보고.
9. `detail` 은 작은 JSON 만(개인정보·카드 원문 금지).

## 8. 시드 `os/supabase/seed.sql`

여러 번 실행해도 같은 결과가 되게 쓴다. 객실 21개 이상은 `console/vendit/index.html` 의 `ROOMS` 배열 전체를 옮긴다(`[이름, 벤디트 방 UUID, 방번호]`).

```sql
insert into public.org (id, name) values
  ('00000000-0000-4000-8000-000000000001', '운휴원') on conflict (id) do nothing;

insert into public.site (id, org_id, name, timezone) values
  ('00000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000001', '석모점', 'Asia/Seoul')
  on conflict (id) do nothing;

insert into public.sso_grant (old_uid, org_id, role) values
  ('0dbb41e0-69d2-4911-8412-3db23b8fc223', '00000000-0000-4000-8000-000000000001', 'owner')
  on conflict (old_uid, org_id) do nothing;

insert into public.device (id, org_id, site_id, name, kind) values
  ('00000000-0000-4000-8000-000000000003', '00000000-0000-4000-8000-000000000001',
   '00000000-0000-4000-8000-000000000002', '벤디트 다리', 'vendit_bridge')
  on conflict (id) do nothing;

insert into public.unit (org_id, site_id, type, name, sort, attrs) values
  ('00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', 'room',
   '101호(VIP실)', 101, '{"vendit_room_id":"5a12bbf0-de5f-11ed-a55f-9d61170819e9","room_no":"101"}')
  -- … ROOMS 전체
  on conflict (site_id, name) do update set attrs = excluded.attrs, sort = excluded.sort;
```

`org_member` 는 시드에 넣지 않는다. 대표가 처음 로그인 다리를 탈 때 `sso_attach` 가 만든다.
오늘은 사업장에 켜진 장치를 「벤디트 다리」 한 대만 둔다.

## 9. 적용 뒤 확인 (담당 「가」·「라」)

- anon 키만으로 `GET /rest/v1/unit` → 권한 오류, `POST /rest/v1/rpc/device_poll` → 권한 오류.
- 로그인 사용자로 `PATCH /rest/v1/device_command?id=eq.<id>` → 권한 오류(직접 수정 불가).
- 같은 객실·겹치는 시간 예약 두 번째 `POST` → `code:"23P01"`.
- 같은 키로 `issue_command_create` 두 번 → 두 번째는 `deduped:true`, 명령은 1건.
- 코어 인증 설정에서 공개 가입을 끈다(사용자는 로그인 다리만 만든다).

## 10. 현장 시험 전제

- 벤디트는 끄지 않는다. 카드 유효기간은 벤디트 쪽 객실 상태가 정하므로, 시험 객실이 벤디트에서 발급 가능한 상태인지 먼저 본다.
- 코어의 시험 예약은 벤디트 예약과 연결되지 않는다. 오늘 검증하는 것은 「코어 명령 → 기존 경로 배출 → 사람 확인 → 코어 기록」 한 줄이다.
