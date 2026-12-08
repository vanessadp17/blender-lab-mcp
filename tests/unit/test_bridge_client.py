import json
import socket
import threading
import time

import pytest

from blender_lab.bridge.client import BlenderClient, BlenderError, BlenderUnavailable
from tests.unit.fake_blender import FakeBlender, error, ok


def client_for(server: FakeBlender, timeout: float = 2.0) -> BlenderClient:
    return BlenderClient("127.0.0.1", server.port, timeout)


def test_execute_sends_the_lab_request_shape() -> None:
    with FakeBlender(ok({"a": 1})) as server:
        client_for(server).execute("result = {'a': 1}")
    assert server.requests == [
        {"type": "execute", "code": "result = {'a': 1}", "strict_json": True}
    ]


def test_execute_returns_result_and_output() -> None:
    with FakeBlender(ok({"a": 1}, stdout="hi")) as server:
        outcome = client_for(server).execute("x")
    assert outcome.result == {"a": 1}
    assert outcome.stdout == "hi"
    assert outcome.stderr == ""


def test_error_status_raises_blender_error_with_traceback() -> None:
    with FakeBlender(error("Traceback: boom")) as server, pytest.raises(BlenderError, match="boom"):
        client_for(server).execute("raise ValueError")


def test_response_split_across_packets() -> None:
    body = json.dumps({"status": "ok", "result": {"n": 2}}).encode() + b"\0"
    with FakeBlender(lambda _r: [body[:5], body[5:]]) as server:
        assert client_for(server).execute("x").result == {"n": 2}


def test_connection_refused_raises_unavailable() -> None:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    with pytest.raises(BlenderUnavailable):
        BlenderClient("127.0.0.1", port, 1.0).execute("x")


def test_timeout_raises_unavailable() -> None:
    with FakeBlender(ok({}), hold=threading.Event()) as server, pytest.raises(BlenderUnavailable):
        client_for(server, timeout=0.2).execute("x")


def test_a_per_call_timeout_outlasts_the_client_default() -> None:
    body = json.dumps({"status": "ok", "result": {"n": 3}}).encode() + b"\0"

    def slow(_request: dict[str, object]) -> list[bytes]:
        time.sleep(0.6)
        return [body]

    with FakeBlender(slow) as server:
        assert client_for(server, timeout=0.2).execute("x", timeout=3.0).result == {"n": 3}


def test_the_client_default_still_applies_without_a_per_call_timeout() -> None:
    def slow(_request: dict[str, object]) -> list[bytes]:
        time.sleep(0.6)
        return []

    with FakeBlender(slow) as server, pytest.raises(BlenderUnavailable):
        client_for(server, timeout=0.2).execute("x")
