import ast
import json
import socket
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from PIL import Image

Responder = Callable[[dict[str, Any]], list[bytes]]


def ok(result: dict[str, Any], **extra: str) -> Responder:
    body = json.dumps({"status": "ok", "result": result, **extra}).encode() + b"\0"
    return lambda _request: [body]


def error(message: str) -> Responder:
    body = json.dumps({"status": "error", "message": message}).encode() + b"\0"
    return lambda _request: [body]


def arguments(request: dict[str, Any]) -> dict[str, Any]:
    code = str(request["code"])
    return ast.literal_eval(code[code.rindex("(**{") + 3 : code.rindex(")")])


def called(request: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    line = next(line for line in request["code"].splitlines() if line.startswith("result = "))
    function, _, rest = line.removeprefix("result = ").partition("(**")
    return function, ast.literal_eval(rest.removesuffix(")"))


def asks_for_the_project(request: dict[str, Any]) -> bool:
    return "out_dir" not in arguments(request)


def renders_a_chair(request: dict[str, Any], label: str | None = "chair") -> list[bytes]:
    if asks_for_the_project(request):
        return ok({"name": "shop", "path": "shop.blend", "object_count": 1})(request)
    asked = arguments(request)
    folder = Path(asked["out_dir"]) / "shop"
    folder.mkdir(parents=True)
    Image.new("RGB", (2, 1)).save(folder / "0001.png")
    Image.frombytes("I;16", (2, 1), bytes([0, 0, 1, 0])).save(folder / "0001_objects.png")
    mask = "0001_objects.png" if asked["object_mask"] and label else None
    chair = {"id": 1, "name": "chair", "label": label, "parent_id": None}
    render = {
        "image": "0001.png",
        "mask": None,
        "object_mask": mask,
        "camera": {},
        "labels": {label: 1} if label else {},
        "objects": [chair] if label else [],
    }
    (folder / "0001.json").write_text(json.dumps(render))
    info = {
        "image_path": str(folder / "0001.png"),
        "mask_path": None,
        "object_mask_path": mask and str(folder / mask),
        "metadata_path": str(folder / "0001.json"),
        "number": 1,
        "project": "shop",
        "format": "PNG",
        "engine": "CYCLES",
        "resolution_px": [2, 1],
    }
    return ok(info)(request)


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
