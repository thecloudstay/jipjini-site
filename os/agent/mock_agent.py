#!/usr/bin/env python3
"""현장 통제기 흉내(가짜 장치). 계약서 7장 규칙의 참조 구현. 표준 라이브러리만 쓴다.

지키는 것
  - 물리 실행 전에 명령 id 를 저장소(sqlite, 디스크까지 기록)에 먼저 적는다.
  - 물리 실행은 명령당 한 번. 저장소에 있는 id 는 어떤 경우에도 다시 실행하지 않는다.
  - 다시 보내는 것은 보고뿐이다.
  - 다시 켜졌을 때 결과를 못 적은 명령은 실행하지 않고 failed(agent_restart_unknown).

물리 실행 자리는 fake_execute() 하나다. 실제 하드웨어에는 아무 신호도 보내지 않는다.
"""
import json
import os
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime

DEFAULT_POLL_S = 10.0
MAX_WAIT_S = 60.0
MIN_REMAINING_S = 10.0      # expires_at 까지 이만큼도 안 남았으면 실행하지 않는다
MAX_TRANSITION_RETRY = 3    # 409 invalid_transition 은 보고가 겹쳤을 때도 나올 수 있어 몇 번만 더 보낸다


def log(msg):
    print(time.strftime("%H:%M:%S"), msg, file=sys.stderr, flush=True)


def fake_execute(command):
    """물리 실행 자리(가짜). 돌려주는 값:
    {"evidence": True}                  배출을 센서로 확인함 → sent, confirmed
    {"evidence": None}                  요청만 했고 증거 없음 → sent 에서 멈춤
    {"evidence": False, "error_code": "..."}  요청 뒤 하드웨어 오류 → sent, failed
    """
    payload = command.get("payload") or {}
    log("가짜 실행: %s" % payload.get("unit_name"))
    return {"evidence": None}


class ApiError(Exception):
    """서버가 답은 했지만 성공이 아님."""

    def __init__(self, status, code):
        super().__init__("%s %s" % (status, code))
        self.status = status
        self.code = code


class NetworkError(Exception):
    """답을 못 받음. 서버가 처리했는지 알 수 없다."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    # 다른 주소로 장치 토큰이 따라가지 않게 한다.
    def redirect_request(self, *args, **kwargs):
        return None


class Api:
    def __init__(self, url, token, timeout=15.0):
        self.url = url
        self.token = token
        self.timeout = timeout
        self._opener = urllib.request.build_opener(_NoRedirect)

    def _post(self, body):
        req = urllib.request.Request(
            self.url,
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json", "x-device-token": self.token},
            method="POST",
        )
        try:
            with self._opener.open(req, timeout=self.timeout) as res:
                status, raw = res.status, res.read()
        except urllib.error.HTTPError as e:
            try:
                code = json.loads(e.read()).get("error") or "http_error"
            except Exception:
                code = "http_error"
            raise ApiError(e.code, code) from None
        except Exception as e:  # 끊김·시간 초과·읽다 만 응답
            raise NetworkError(type(e).__name__) from None
        try:
            data = json.loads(raw)
        except ValueError:
            raise NetworkError("bad_json") from None
        if not isinstance(data, dict) or data.get("ok") is not True:
            code = data.get("error") if isinstance(data, dict) else None
            raise ApiError(status, code or "not_ok")
        return data

    def poll(self):
        return self._post({"op": "poll", "limit": 1})

    def report(self, command_id, status, detail):
        return self._post(
            {"op": "report", "command_id": command_id, "status": status, "detail": detail}
        )


class Store:
    """통제기 저장소.

    command.phase: received(적었고 아직 결과 없음) → done(보고할 내용까지 적음)
    report.state : pending → sent(서버가 받음) | dropped(서버가 최종 거절)
    """

    def __init__(self, path):
        self.db = sqlite3.connect(path, timeout=1.0, isolation_level=None)
        try:
            self._open()
        except BaseException:
            self.db.close()
            raise

    def _open(self):
        # 같은 저장소로 장치 프로그램이 두 개 뜨는 것을 막는다.
        self.db.execute("pragma locking_mode = exclusive")
        self.db.execute("pragma synchronous = full")
        self.db.execute("begin exclusive")
        self.db.execute(
            "create table if not exists command ("
            " id text primary key, phase text not null, received_at real not null)"
        )
        self.db.execute(
            "create table if not exists report ("
            " seq integer primary key autoincrement, command_id text not null,"
            " status text not null, detail text not null,"
            " state text not null default 'pending', tries integer not null default 0,"
            " last_error text, unique (command_id, status))"
        )
        self.db.execute("commit")

    def close(self):
        self.db.close()

    def record_received(self, command_id):
        """처음 보는 명령이면 True. False 면 절대 실행하지 않는다."""
        cur = self.db.execute(
            "insert or ignore into command (id, phase, received_at) values (?, 'received', ?)",
            (command_id, time.time()),
        )
        return cur.rowcount == 1

    def finish(self, command_id, reports):
        """결과(보낼 보고들)를 한 묶음으로 적는다."""
        self.db.execute("begin immediate")
        try:
            for status, detail in reports:
                self.db.execute(
                    "insert or ignore into report (command_id, status, detail) values (?, ?, ?)",
                    (command_id, status, json.dumps(detail)),
                )
            self.db.execute("update command set phase = 'done' where id = ?", (command_id,))
            self.db.execute("commit")
        except BaseException:
            self.db.execute("rollback")
            raise

    def unfinished(self):
        return [r[0] for r in self.db.execute(
            "select id from command where phase = 'received' order by received_at")]

    def next_report(self):
        return self.db.execute(
            "select seq, command_id, status, detail, tries from report"
            " where state = 'pending' order by seq limit 1").fetchone()

    def mark_report(self, seq, state, error=None):
        self.db.execute(
            "update report set state = ?, tries = tries + 1, last_error = ? where seq = ?",
            (state, error, seq))


def parse_ts(text):
    """포스트그레스 시각 문자열. 소수 자릿수가 3·6 이 아니어도 읽는다."""
    text = re.sub(r"\.(\d+)", lambda m: "." + m.group(1)[:6].ljust(6, "0"), text)
    value = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if value.tzinfo is None:
        raise ValueError("no timezone")
    return value.timestamp()


class Agent:
    def __init__(self, api, store, execute=fake_execute, monotonic=time.monotonic):
        self.api = api
        self.store = store
        self.execute = execute
        self.monotonic = monotonic
        self.poll_s = DEFAULT_POLL_S
        self.failures = 0
        self.recover()

    def recover(self):
        """다시 켜졌을 때: 결과를 못 적은 명령은 실행됐는지 모른다. 실행하지 않고 실패로 적는다."""
        for command_id in self.store.unfinished():
            log("재시작 전 미완료 명령, 실행하지 않음: %s" % command_id)
            self.store.finish(
                command_id, [("failed", {"error_code": "agent_restart_unknown"})])

    def wait_s(self):
        """다음 차례까지 기다릴 초. 실패가 이어지면 두 배씩, 최대 60초."""
        return min(MAX_WAIT_S, self.poll_s * (2 ** min(self.failures, 10)))

    def step(self):
        """한 차례: 밀린 보고 → 폴링 → 실행 → 보고. 기다릴 초를 돌려준다."""
        try:
            self.flush_reports()        # 밀린 보고가 남아 있으면 새 명령을 집지 않는다
            started = self.monotonic()
            res = self.api.poll()
            self._set_poll_interval(res.get("poll_after_ms"))
            for command in res.get("commands") or []:
                self.handle(command, res.get("server_time"), started)
            self.flush_reports()
            self.failures = 0
        except (NetworkError, ApiError) as e:
            self.failures += 1
            log("통신 실패 %d회째: %s" % (self.failures, e))
        return self.wait_s()

    def _set_poll_interval(self, ms):
        if isinstance(ms, (int, float)) and not isinstance(ms, bool) and ms > 0:
            self.poll_s = min(MAX_WAIT_S, max(1.0, ms / 1000.0))

    def _refusal(self, command, server_time, started):
        """실행하면 안 되는 까닭(error_code). 없으면 None."""
        payload = command.get("payload") or {}
        if command.get("kind") != "issue_key" or payload.get("action") != "issueKeyCard":
            return "unsupported_command"
        try:
            # 통제기 시계는 믿지 않는다. 서버 시각 + 폴링을 보낸 뒤 흐른 시간으로 잰다.
            now = parse_ts(server_time) + (self.monotonic() - started)
            remaining = parse_ts(command["expires_at"]) - now
        except (KeyError, TypeError, ValueError, AttributeError):
            return "invalid_expires_at"
        return "expired_before_execute" if remaining <= MIN_REMAINING_S else None

    def handle(self, command, server_time, started):
        command_id = command["id"]
        if not self.store.record_received(command_id):
            log("이미 받은 명령, 무시: %s" % command_id)
            return
        refusal = self._refusal(command, server_time, started)
        if refusal:
            self.store.finish(command_id, [("failed", {"error_code": refusal})])
            return
        try:
            outcome = self.execute(command)      # 물리 실행은 이 한 줄뿐
        except Exception as e:
            # 신호가 나갔는지 알 수 없다. 다시 실행하지 않는다.
            self.store.finish(command_id, [(
                "failed", {"error_code": "execute_exception", "exception": type(e).__name__})])
            return
        reports = [("sent", {})]
        if outcome.get("evidence") is True:
            reports.append(("confirmed", {"evidence": "sensor"}))
        elif outcome.get("evidence") is False:
            reports.append(("failed", {"error_code": outcome.get("error_code") or "hardware_error"}))
        self.store.finish(command_id, reports)

    def flush_reports(self):
        """밀린 보고를 순서대로 보낸다. 다시 보내도 되는 실패는 예외로 올려 간격을 늘린다."""
        while True:
            row = self.store.next_report()
            if row is None:
                return
            seq, command_id, status, detail, tries = row
            try:
                self.api.report(command_id, status, json.loads(detail))
            except ApiError as e:
                final = (
                    e.status in (400, 404)
                    or e.code == "terminal_state"
                    or (e.code == "invalid_transition" and tries + 1 >= MAX_TRANSITION_RETRY)
                )
                self.store.mark_report(seq, "dropped" if final else "pending", str(e))
                if not final:
                    raise
                log("보고를 서버가 최종 거절: %s %s (%s)" % (command_id, status, e))
            except NetworkError as e:
                self.store.mark_report(seq, "pending", str(e))
                raise
            else:
                self.store.mark_report(seq, "sent")

    def run(self, sleep=time.sleep):
        while True:
            sleep(self.step())


def main():
    url = os.environ.get("DEVICE_API_URL")
    token = os.environ.get("DEVICE_TOKEN")
    if not url or not token:
        sys.exit("환경값 DEVICE_API_URL, DEVICE_TOKEN 이 필요합니다.")
    store = Store(os.environ.get("AGENT_STORE", "agent_store.db"))
    try:
        Agent(Api(url, token), store).run()
    except KeyboardInterrupt:
        pass
    finally:
        store.close()


if __name__ == "__main__":
    main()
