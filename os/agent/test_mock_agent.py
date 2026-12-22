#!/usr/bin/env python3
"""mock_agent 단위시험. 가짜 HTTP 서버를 띄워 끊김·보고 실패·강제 종료·중복 수신을 본다.

실행: python3 -m unittest -v test_mock_agent   (os/agent 안에서)
"""
import json
import os
import signal
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import mock_agent
from mock_agent import Agent, Api, Store

HERE = os.path.dirname(os.path.abspath(__file__))
TOKEN = "t" * 64
ALLOWED = {"claimed": {"sent", "failed"}, "sent": {"confirmed", "failed"}}


class FakeServer:
    """device-api 흉내. 명령 상태기계와 「같은 상태 재보고는 안전」을 지킨다."""

    def __init__(self):
        self.queue = []         # 다음 폴링에 줄 명령들
        self.status = {}        # 명령 id → 상태
        self.reports = []       # 도착한 보고 (id, status, detail)
        self.polls = 0
        self.faults = {"poll": [], "report": []}   # drop_before | drop_after | hang | (상태, 코드)
        self.hung = threading.Event()
        self.release = threading.Event()
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                outer.handle(self, body)

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.httpd.daemon_threads = True
        self.url = "http://127.0.0.1:%d/" % self.httpd.server_port
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self):
        self.release.set()
        self.httpd.shutdown()
        self.httpd.server_close()

    def add(self, cid="c1", seconds=300, **over):
        now = datetime.now(timezone.utc)
        cmd = {"id": cid, "kind": "issue_key", "status": "claimed",
               "payload": {"action": "issueKeyCard", "unit_name": "시험"},
               "expires_at": (now + timedelta(seconds=seconds)).isoformat()}
        cmd.update(over)
        self.queue.append(cmd)
        self.status.setdefault(cid, "claimed")
        return cmd

    def handle(self, h, body):
        if h.headers.get("x-device-token") != TOKEN:
            return self.reply(h, 401, {"ok": False, "error": "invalid_token"})
        op = body["op"]
        fault = self.faults[op].pop(0) if self.faults[op] else None
        if fault == "drop_before":
            return self.drop(h)
        if isinstance(fault, tuple):
            return self.reply(h, fault[0], {"ok": False, "error": fault[1]})
        code, answer = self.poll() if op == "poll" else self.report(body)
        if fault == "drop_after":
            return self.drop(h)
        if fault == "hang":
            self.hung.set()
            self.release.wait(20)
            return self.drop(h)
        self.reply(h, code, answer)

    def poll(self):
        self.polls += 1
        cmds, self.queue = self.queue[:1], self.queue[1:]
        return 200, {"ok": True, "device_id": "d", "poll_after_ms": 10000, "commands": cmds,
                     "server_time": datetime.now(timezone.utc).isoformat()}

    def report(self, body):
        cid, to = body["command_id"], body["status"]
        self.reports.append((cid, to, body["detail"]))
        cur = self.status.get(cid)
        if cur is None:
            return 404, {"ok": False, "error": "command_not_found"}
        if cur != to:
            if cur not in ALLOWED:
                return 409, {"ok": False, "error": "terminal_state"}
            if to not in ALLOWED[cur]:
                return 409, {"ok": False, "error": "invalid_transition"}
            self.status[cid] = to
        return 200, {"ok": True, "command": {"id": cid, "status": to}}

    @staticmethod
    def reply(h, code, obj):
        raw = json.dumps(obj).encode()
        h.send_response(code)
        h.send_header("Content-Length", str(len(raw)))
        h.end_headers()
        h.wfile.write(raw)

    @staticmethod
    def drop(h):
        h.close_connection = True
        h.connection.close()


# 자식 프로세스: 실행 횟수를 파일에 남긴다. mode=kill 이면 실행 직후 자신을 강제 종료.
CHILD = """
import os, signal, sys
sys.path.insert(0, sys.argv[1])
import mock_agent as m
url, token, store, counter, mode = sys.argv[2:]
def execute(command):
    with open(counter, "a") as f:
        f.write(command["id"] + "\\n"); f.flush(); os.fsync(f.fileno())
    if mode == "kill":
        os.kill(os.getpid(), signal.SIGKILL)
    return {"evidence": None}
m.Agent(m.Api(url, token), m.Store(store), execute=execute).step()
"""


class AgentTest(unittest.TestCase):
    def setUp(self):
        self.server = FakeServer()
        self.addCleanup(self.server.close)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = os.path.join(tmp.name, "store.db")
        self.counter = os.path.join(tmp.name, "count")
        self.executed = []
        self.outcome = {"evidence": None}
        self.store = None
        self._log, mock_agent.log = mock_agent.log, lambda msg: None
        self.addCleanup(lambda: setattr(mock_agent, "log", self._log))
        self.addCleanup(self.stop)

    def stop(self):
        if self.store:
            self.store.close()
            self.store = None

    def start(self, token=TOKEN):
        self.stop()
        self.store = Store(self.path)
        return Agent(Api(self.server.url, token, timeout=2), self.store, execute=self.execute)

    def execute(self, command):
        # 실행 시점에 이미 저장소에 적혀 있어야 한다.
        self.assertIn(command["id"], self.store.unfinished())
        self.executed.append(command["id"])
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return self.outcome

    def statuses(self):
        return [r[1] for r in self.server.reports]

    def run_child(self, mode):
        return subprocess.Popen(
            [sys.executable, "-c", CHILD, HERE, self.server.url, TOKEN,
             self.path, self.counter, mode], stderr=subprocess.DEVNULL)

    def child_count(self):
        with open(self.counter) as f:
            return len(f.read().split())

    # 정상 흐름
    def test_no_evidence_stops_at_sent(self):
        self.server.add()
        self.assertEqual(self.start().step(), 10)
        self.assertEqual((self.executed, self.statuses()), (["c1"], ["sent"]))

    def test_evidence_confirms(self):
        self.outcome = {"evidence": True}
        self.server.add()
        self.start().step()
        self.assertEqual(self.statuses(), ["sent", "confirmed"])

    def test_hardware_error(self):
        self.outcome = {"evidence": False, "error_code": "jam"}
        self.server.add()
        self.start().step()
        self.assertEqual(self.server.reports[-1], ("c1", "failed", {"error_code": "jam"}))

    def test_execute_exception_never_retried(self):
        self.outcome = RuntimeError("x")
        self.server.add()
        agent = self.start()
        agent.step(), agent.step()
        self.assertEqual((self.executed, self.statuses()), (["c1"], ["failed"]))

    # 끊김과 간격
    def test_backoff_doubles_to_60_and_resets(self):
        self.server.faults["poll"] = ["drop_before"] * 4 + [(500, "internal")]
        agent = self.start()
        self.assertEqual([agent.step() for _ in range(6)], [20, 40, 60, 60, 60, 10])

    def test_lost_poll_response_executes_nothing(self):
        self.server.add()
        self.server.faults["poll"] = ["drop_after"]
        agent = self.start()
        agent.step(), agent.step()
        self.assertEqual((self.executed, self.server.reports), ([], []))

    def test_bad_token(self):
        self.server.add()
        self.assertEqual(self.start(token="bad").step(), 20)
        self.assertEqual(self.executed, [])

    # 보고 실패
    def test_report_failures_resend_report_only(self):
        self.server.add("c1")
        self.server.add("c2")
        self.server.faults["report"] = ["drop_before", (500, "internal"), "drop_after"]
        agent = self.start()
        for _ in range(3):
            agent.step()
        # 보고가 밀린 동안에는 새 명령을 집지 않는다.
        self.assertEqual((self.executed, self.server.polls), (["c1"], 1))
        agent.step()
        self.assertEqual(self.executed, ["c1", "c2"])
        self.assertEqual(self.server.status, {"c1": "sent", "c2": "sent"})

    def test_terminal_state_drops_report(self):
        self.server.add()
        self.server.status["c1"] = "expired"
        agent = self.start()
        self.assertEqual(agent.step(), 10)
        agent.step()
        self.assertEqual((self.executed, self.statuses()), (["c1"], ["sent"]))

    def test_invalid_transition_retried_then_dropped(self):
        self.server.add()
        self.server.faults["report"] = [(409, "invalid_transition")] * 9
        agent = self.start()
        for _ in range(5):
            agent.step()
        self.assertEqual(len(self.server.faults["report"]), 6)
        self.assertEqual(self.executed, ["c1"])

    # 중복 수신
    def test_duplicate_delivery(self):
        for _ in range(3):
            self.server.add("c1")
        agent = self.start()
        agent.step(), agent.step()
        agent = self.start()            # 재시작 뒤에도 기억한다
        agent.step()
        self.assertEqual((self.executed, self.statuses()), (["c1"], ["sent"]))

    # 기한·형식
    def test_expiring_command_not_executed(self):
        self.server.add(seconds=9)
        self.start().step()
        self.assertEqual(self.executed, [])
        self.assertEqual(self.server.reports, [("c1", "failed", {"error_code": "expired_before_execute"})])

    def test_malformed_commands_not_executed(self):
        self.server.add("c1", expires_at=None)
        self.server.add("c2", kind="open_door")
        agent = self.start()
        agent.step(), agent.step()
        self.assertEqual(self.executed, [])
        self.assertEqual([r[2]["error_code"] for r in self.server.reports],
                         ["invalid_expires_at", "unsupported_command"])

    def test_postgres_timestamps(self):
        self.assertAlmostEqual(
            mock_agent.parse_ts("2026-12-22T01:00:00.12345+00:00"),
            mock_agent.parse_ts("2026-12-22T10:00:00.12345+09:00"))

    # 강제 종료
    def test_sigkill_right_after_execute(self):
        self.server.add()
        child = self.run_child("kill")
        self.assertEqual(child.wait(10), -signal.SIGKILL)
        self.assertEqual((self.child_count(), self.server.reports), (1, []))
        self.server.add("c1")           # 서버가 잘못해서 또 줘도
        self.start().step()
        self.assertEqual(self.executed, [])
        self.assertEqual(self.server.reports, [("c1", "failed", {"error_code": "agent_restart_unknown"})])

    def test_sigkill_while_reporting(self):
        # 결과를 적은 뒤 보고 도중 죽으면, 아는 결과(sent)를 다시 보고한다.
        self.server.add()
        self.server.faults["report"] = ["hang"]
        child = self.run_child("ok")
        self.assertTrue(self.server.hung.wait(10))
        child.kill()
        child.wait(10)
        self.start().step()
        self.assertEqual((self.child_count(), self.executed), (1, []))
        self.assertEqual(self.statuses(), ["sent", "sent"])
        self.assertEqual(self.server.status["c1"], "sent")

    def test_second_process_on_same_store_refused(self):
        self.start()
        with self.assertRaises(sqlite3.OperationalError):
            Store(self.path)


if __name__ == "__main__":
    unittest.main()
