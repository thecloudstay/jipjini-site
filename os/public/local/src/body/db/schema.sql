-- =====================================================================
-- 로컬 에스큐라이트 스키마 — 숙소 컴퓨터, 한 숙소 전용
-- 설계 근거: docs/unmanned-os/03-설계-C-공개1판-v2.md (2.2, 2.6)
--
-- 이 파일이 "원본"이다. 클라우드(슈퍼베이스)는 비민감 요약의 읽기 사본일 뿐이다.
-- 손님 이름·전화·메모·금액은 "여기 로컬에만" 둔다(name_enc·phone_enc 는 암호화 저장).
-- 클라우드로 올릴 때는 sync/wire.ts 의 허용 목록으로 비민감 열만 추린다.
--
-- 자료 구조 올림(migrations.ts)은 "앞으로만" 간다 — 한 판에서는 열 추가만, 삭제·이름바꿈은 다음 판.
-- =====================================================================

pragma journal_mode = wal;        -- 쓰기 중에도 읽기가 막히지 않게
pragma foreign_keys = on;
pragma busy_timeout = 5000;

-- ───────────────────────── 1. 숙소(정확히 1행) ─────────────────────────
create table if not exists site (
  id              text primary key,
  org_id          text not null,
  name            text not null,
  timezone        text not null default 'Asia/Seoul',
  checkin_time    text not null,                       -- 'HH:MM', 빈 값 금지(설계 2.2)
  checkout_time   text not null,
  door_type       text not null check (door_type in ('display','card_kiosk','remote_lock')),
  staff_can_book  integer not null default 0,          -- 직원 예약 입력 허용(기본 꺼짐, 주인만)
  guest_keep_days integer not null default 60 check (guest_keep_days between 1 and 1825),
  updated_at      text not null
);

-- ───────────────────────── 2. 객실 ─────────────────────────
-- 입퇴실 시각은 객실별로 덮어쓸 수 있다(비우면 숙소 기본값). 시각·정원은 클라우드로 올리지 않는다(설계 2.4).
create table if not exists unit (
  id            text primary key,
  site_id       text not null references site(id),
  name          text not null,
  capacity      integer not null default 2,            -- 정원(올리지 않음)
  sort_order    integer not null default 0,
  active        integer not null default 1,
  checkin_time  text,                                  -- 객실별 입실 시각(null=숙소 기본, 올리지 않음)
  checkout_time text,                                  -- 객실별 퇴실 시각
  epoch         integer not null default 0,            -- 올릴 때 싣는 세대
  seq           integer not null default 0,            -- 마지막 변경 순번(올리기 판정용 사본)
  updated_at    text not null,
  deleted_at    text
);
create index if not exists unit_site_idx on unit(site_id);

-- ───────────────────────── 3. 요금(올리지 않음) ─────────────────────────
create table if not exists rate (
  unit_id    text not null references unit(id),
  kind       text not null check (kind in ('weekday','period')),
  dow        integer check (dow between 0 and 6),      -- weekday 일 때 0=일 ~ 6=토
  from_date  text,                                     -- period 일 때 'YYYY-MM-DD'
  to_date    text,
  amount     integer not null,
  updated_at text not null,
  primary key (unit_id, kind, dow, from_date)
);

-- ───────────────────────── 4. 손님(민감 — 암호화, 올리지 않음) ─────────────────────────
-- name_enc·phone_enc 는 AES-256-GCM 암호화 바이트(crypto.ts). phone_last4 는 직원 검색·표시용 뒤 4자리만.
create table if not exists guest (
  id         text primary key,
  name_enc   blob,
  phone_enc  blob,
  phone_last4 text,                                    -- 직원에게는 뒤 4자리만 보인다(설계 3.2)
  memo_enc   blob,
  created_at text not null,
  updated_at text not null,
  deleted_at text                                      -- 보관 기간 지나면 새벽에 지움(연결만 끊김)
);
create index if not exists guest_last4_idx on guest(phone_last4);

-- ───────────────────────── 5. 예약 ─────────────────────────
-- 시각 기준(설계 2.6): checkin_at/checkout_at 는 협정 세계시. checkin_date/checkout_date 는 숙소 시간대 날짜(표시·검색).
-- 막는 밤: block_from(첫 밤), block_to(마지막 밤의 다음 날, 끝 미포함). 미지정 예약은 hold_unit_id 로 임시 자리.
create table if not exists reservation (
  id            text primary key,
  site_id       text not null references site(id),
  unit_id       text references unit(id),              -- 비우면 방 미지정
  hold_unit_id  text references unit(id),              -- 미지정일 때 잡아 둔 임시 자리(설계 2.6)
  guest_id      text references guest(id),
  stay_type     text not null check (stay_type in ('night','dayuse')),
  checkin_at    text not null,
  checkout_at   text not null,
  checkin_date  text not null,
  checkout_date text not null,
  block_from    text not null,
  block_to      text not null,                         -- 끝 날짜 미포함
  status        text not null check (status in
                  ('held','confirmed','checked_in','checked_out','cancelled','no_show')),
  source        text not null check (source in ('manual','airbnb_block')),
  headcount     integer,
  amount        integer,                               -- 금액(올리지 않음)
  actual_in_at  text,
  actual_out_at text,
  external_uid  text,                                  -- 에어비앤비 사건 고유값
  feed_id       text references ical_feed(id),
  has_conflict  integer not null default 0,            -- 충돌 여부(이 값만 클라우드로 올림)
  created_by    text not null,
  updated_at    text not null,
  deleted_at    text,
  check (checkout_at > checkin_at),                    -- 날짜가 아니라 시각 기준
  check (checkout_date >= checkin_date),               -- 같은 날 입·퇴실(대실) 허용
  check (block_to >= block_from),
  check (unit_id is not null or hold_unit_id is not null)
);
create index if not exists reservation_block on reservation(coalesce(unit_id, hold_unit_id), checkin_at, checkout_at)
  where deleted_at is null and status in ('held','confirmed','checked_in');
create index if not exists reservation_date on reservation(checkin_date, checkout_date);

-- ───────────────────────── 6. 에어비앤비 달력 주소(올리지 않음 — 주소가 곧 비밀) ─────────────────────────
create table if not exists ical_feed (
  id          text primary key,
  unit_id     text not null references unit(id),
  url_enc     blob not null,                           -- 주소 암호화. 평문으로 두지 않는다
  etag        text,
  last_mod    text,                                    -- 최종 수정 시각(조건부 요청용)
  last_ok_at  text,
  last_nights integer,                                 -- 직전 성공 때 앞날 막힌 밤 수
  last_digest text,                                    -- 직전 성공 때 막힌 밤 집합의 지문
  confirmed_set text,                                  -- 실제로 막고 있다고 보는 밤 집합(JSON 배열 'YYYY-MM-DD')
  last_fetch_set text,                                 -- 직전 성공 응답의 밤 집합(두 번 확인용)
  fail_count  integer not null default 0,
  state       text not null check (state in ('ok','held','error','off','removed')),
  held_since  text,
  held_reason text check (held_reason in ('empty','mass_drop','url_changed')),
  updated_at  text not null,
  deleted_at  text
);
create index if not exists ical_feed_unit_idx on ical_feed(unit_id);

-- ───────────────────────── 7. 청소 상태(올림: unit_id, state) ─────────────────────────
create table if not exists cleaning (
  unit_id    text primary key references unit(id),
  state      text not null check (state in ('dirty','cleaning','clean','inspect','blocked')),
  changed_by text,                                     -- 올리지 않음
  epoch      integer not null default 0,
  seq        integer not null default 0,
  updated_at text not null
);
create table if not exists cleaning_log (                -- 이력(올리지 않음)
  id         integer primary key autoincrement,
  unit_id    text not null,
  from_state text, to_state text not null,
  changed_by text, at text not null
);

-- ───────────────────────── 8. 충돌(올리지 않음 — has_conflict 로만 전달) ─────────────────────────
create table if not exists conflict (
  id         text primary key,
  unit_id    text not null references unit(id),
  block_from text not null,
  block_to   text not null,
  kind       text not null check (kind in ('import_vs_manual','manual_vs_manual')),
  created_at text not null,
  resolved_at text,
  check (block_to >= block_from)
);

-- ───────────────────────── 9. 대기열(올릴 변경분) ─────────────────────────
-- seq 는 에스큐라이트 자동 증가 — 줄어들지 않고 재사용되지 않는다(설계 2.5 조건 1).
-- 표 범위는 site·unit·booking·cleaning 뿐이다(설계 2.4: conflict 는 올리지 않음).
create table if not exists outbox (
  seq        integer primary key autoincrement,        -- 숙소별 단조 증가 순번. 재사용 없음
  table_name text not null check (table_name in ('site','unit','booking','cleaning')),
  row_id     text not null,                            -- 그 행의 로컬 id(cleaning 은 unit_id)
  queued_at  text not null
);
-- 같은 행이 여러 번 쌓이면 가장 큰 seq 하나만 보낸다 → (table_name,row_id)에 최신 seq 만 남기도록 올릴 때 집계.
create index if not exists outbox_row_idx on outbox(table_name, row_id);

create table if not exists outbox_rejected (             -- 거절 행 격리(대기열을 막지 않도록 여기로 옮김)
  seq         integer primary key,
  table_name  text not null,
  row_id      text not null,
  reason      text not null,                            -- unknown_field|bad_value|unit_not_in_site|foreign_id|row_cap|too_long
  rejected_at text not null,
  resolved_at text,
  resolved_how text
);

-- ───────────────────────── 10. 계정 목록 사본(클라우드가 원본) ─────────────────────────
create table if not exists local_account (
  user_id        text primary key,
  login_id       text not null,
  role           text not null check (role in ('owner','staff')),
  offline_hash   text,                                 -- argon2id. 이 컴퓨터에서 온라인 로그인한 뒤에만 생김
  last_online_at text,
  fail_count     integer not null default 0,           -- 오프라인 로그인 실패(계정별 잠금용)
  locked_until   text
);

-- ───────────────────────── 11. 설정(열쇠·값) ─────────────────────────
-- epoch, member_version, site_state, last_push_ok_at, recovery_phrase_set, backup_ext_path 등.
create table if not exists setting (
  key        text primary key,
  value      text,
  updated_at text not null
);

-- ───────────────────────── 11b. 내보내기 주소(로컬이 평문 토큰을 쥔다) ─────────────────────────
-- 토큰(64자리 16진)이 곧 권한이다. 클라우드에는 해시만 올라가고, 여기엔 주소를 보여 주려 평문을 둔다(설계 5.6).
create table if not exists ical_export_local (
  id         text primary key,
  unit_id    text not null references unit(id),
  token      text not null,                            -- 256비트 16진. 클라우드엔 sha256 만 저장
  created_at text not null,
  revoked_at text
);

-- ───────────────────────── 12. 감사 기록(로컬, 올리지 않음) ─────────────────────────
create table if not exists audit (
  id     integer primary key autoincrement,
  actor  text,
  action text not null,
  detail text,
  at     text not null
);
create index if not exists audit_at_idx on audit(at);

-- ───────────────────────── 12b. 자가 점검·자가 발전 기록 ─────────────────────────
-- 매일 건강 숫자를 남겨 추세를 본다(설계 6.5). 자가 발전 고리가 판별·업그레이드에 쓴다.
create table if not exists health_log (
  id          integer primary key autoincrement,
  at          text not null,
  app_version text,
  svc_body    integer, svc_updater integer,            -- 서비스 2개 살아 있는지(1/0)
  disk_free_mb integer,
  pending     integer, rejected integer,
  feed_error  integer, feed_held integer,
  backup_ok   integer, verify_ok integer,
  note        text
);
-- 판별: 갱신 뒤 2주 동안 되돌림·오류를 이전 판과 비교(설계 6.5).
create table if not exists version_health (
  app_version text primary key,
  started_at  text not null,
  rollbacks   integer not null default 0,
  errors      integer not null default 0
);

-- ───────────────────────── 13. 자료 구조 판 번호 ─────────────────────────
-- migrations.ts 가 읽어 "앞으로만" 올린다.
create table if not exists schema_version (
  version integer not null
);
