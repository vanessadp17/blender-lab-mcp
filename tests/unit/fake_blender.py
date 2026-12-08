import json
import socket
import threading
from collections.abc import Callable
from typing import Any

Responder = Callable[[dict[str, Any]], list[bytes]]


def ok(result: dict[str, Any], **extra: str) -> Responder:
    body = json.dumps({"status": "ok", "result": result, **extra}).encode() + b"\0"
    return lambda _request: [body]


def error(message: str) -> Responder:
    body = json.dumps({"status": "error", "message": message}).encode() + b"\0"
    return lambda _request: [body]


class FakeBlender:
    def __init__(self, respond: Responder, hold: threading.Event | None = None) -> None:
        self.respond = respond
        self.hold = hold
        self.requests: list[dict[str, Any]] = []
        self._server = socket.socket()
        self._server.bind(("127.0.0.1", 0))
        self._server.listen(5)
        self.port: int = self._server.getsockname()[1]
        self._thread = threading.Thread(target=self._serve, daemon=True)

    def __enter__(self) -> "FakeBlender":
        self._thread.start()
        return self

    def __exit__(self, *_exc: object) -> None:
        if self.hold:
            self.hold.set()
        self._server.close()

    def _serve(self) -> None:
        while True:
            try:
                conn, _ = self._server.accept()
            except OSError:
                return
            with conn:
                buf = b""
                while b"\0" not in buf:
                    chunk = conn.recv(4096)
                    if not chunk:
                        break
                    buf += chunk
                request = json.loads(buf.split(b"\0", 1)[0])
                self.requests.append(request)
                if self.hold:
                    self.hold.wait(5)
                    continue
                for part in self.respond(request):
                    conn.sendall(part)
