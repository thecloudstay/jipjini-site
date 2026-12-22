# 현장 통제기(장치 에이전트) 규격

기준 문서는 `os/CONTRACT.md` 5.2 와 7장이다. 이 문서와 다르면 계약서가 맞다.

`mock_agent.py` 는 규칙을 지키는 가짜 장치다. 물리 실행 자리는 `fake_execute()` 하나이고, 실제 하드웨어에는 아무 신호도 보내지 않는다. 키오스크 컴퓨터에는 올리지 않는다.

## 1. 지켜야 할 규칙

1. 토큰은 `device_register` 응답에서 한 번만 보인다. 통제기에만 저장하고 저장소·기록·명령줄 인자에 남기지 않는다.
2. 응답의 `poll_after_ms`(지금 10000) 간격으로 폴링한다. 실패가 이어지면 두 배씩, 최대 60초. 성공하면 원래 간격으로 돌아간다.
3. 폴링으로 받은 명령은 이미 `claimed` 다. 정상이라면 다시 오지 않지만, 다시 와도 저장소에 있는 id 는 무시한다.
4. 명령 id 를 저장소에 **먼저** 적고 실행한다. `expires_at` 이 10초 안으로 남았으면 실행하지 않고 `failed`(`expired_before_execute`).
5. 물리 실행은 명령당 한 번. 실행을 요청한 직후 `sent`.
6. 하드웨어 증거가 있으면 `confirmed`, 오류면 `failed`. 증거가 없으면 `sent` 에서 멈춘다.
7. 보고가 실패하면 보고만 다시 보낸다. 실행은 다시 하지 않는다.
8. 다시 켜졌을 때 결과를 적지 못한 명령은 실행하지 않고 `failed`(`agent_restart_unknown`).
9. `detail` 은 작은 JSON 만. 개인정보와 카드 원문은 넣지 않는다.

## 2. 계약서에 없어 가짜 장치가 정한 것

| 상황 | 동작 |
|---|---|
| 남은 시간 계산 | 통제기 시계 대신 `server_time` + 폴링 뒤 흐른 시간 |
| 밀린 보고가 있음 | 보고가 끝날 때까지 새 명령을 집지 않는다 |
| 결과를 적은 뒤, 보고 전에 꺼짐 | 아는 결과이므로 적어 둔 보고를 그대로 다시 보낸다 |
| 실행 중 예외 | 실행 여부를 모르므로 `failed`(`execute_exception`) |
| 모르는 명령 / 기한을 못 읽음 | 실행하지 않고 `failed`(`unsupported_command` / `invalid_expires_at`) |
| 보고에 400 · 404 · `terminal_state` | 최종 거절로 보고 그 보고를 버린다 |
| 보고에 409 `invalid_transition` | 앞 보고가 처리 중일 때도 나올 수 있어 3번까지 보낸 뒤 버린다 |
| 401 · 5xx · 통신 끊김 | 보고를 간직하고 간격을 늘려 다시 보낸다 |
| 같은 저장소로 두 번째 실행 | 저장소 잠금 때문에 시작하지 못한다 |

폴링 응답이 도중에 끊기면 서버에서는 `claimed`, 장치는 모르는 상태가 된다. 아무것도 실행되지 않고 5분 뒤 `expired` 가 된다.

## 3. 시험용 호출

```bash
export DEVICE_API_URL="https://qqjxtdcdwuknzthqveoi.supabase.co/functions/v1/device-api"
read -rs DEVICE_TOKEN && export DEVICE_TOKEN      # 화면과 명령 기록에 남지 않게 입력
```

폴링. 대기 명령이 있으면 **이 호출만으로 `claimed` 가 된다.** 시험 장치의 토큰으로만 부른다.

```bash
curl -sS "$DEVICE_API_URL" -H 'Content-Type: application/json' \
  -H "x-device-token: $DEVICE_TOKEN" -d '{"op":"poll","limit":1}'
```

```json
{ "ok": true, "device_id": "…", "server_time": "…", "poll_after_ms": 10000, "commands": [] }
```

보고. `status` 는 `sent`, `confirmed`, `failed` 중 하나.

```bash
curl -sS "$DEVICE_API_URL" -H 'Content-Type: application/json' \
  -H "x-device-token: $DEVICE_TOKEN" \
  -d '{"op":"report","command_id":"<명령 id>","status":"sent","detail":{}}'

curl -sS "$DEVICE_API_URL" -H 'Content-Type: application/json' \
  -H "x-device-token: $DEVICE_TOKEN" \
  -d '{"op":"report","command_id":"<명령 id>","status":"failed","detail":{"error_code":"jam"}}'
```

| 상태 | error | 뜻 |
|---|---|---|
| 400 | `bad_request` | op·필드 오류 |
| 401 | `invalid_token` | 토큰 없음·틀림·꺼진 장치 |
| 404 | `command_not_found` | 이 장치의 명령이 아님 |
| 409 | `invalid_transition` / `terminal_state` | 순서 오류 / 이미 끝난 명령(만료 포함) |
| 405 | `method_not_allowed` | POST 가 아님 |
| 500 | `internal` | 그 밖 |

## 4. 가짜 장치 실행과 단위시험

`DEVICE_API_URL`, `DEVICE_TOKEN` 을 넣은 뒤 실행한다. 저장소 파일 위치는 `AGENT_STORE`(기본 `agent_store.db`)로 바꾼다. 이 파일을 지우면 실행 이력을 잊으므로 명령이 진행 중일 때 지우지 않는다.

```bash
python3 mock_agent.py
python3 -m unittest -v test_mock_agent      # os/agent 안에서. 외부 접속 없음
```

강제 종료 시험은 `SIGKILL` 을 쓰므로 리눅스·맥에서 돌린다.
