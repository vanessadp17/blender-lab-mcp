import json
import socket
from dataclasses import dataclass
from typing import Any, Self

from blender_lab.config import Settings


class BridgeError(Exception):
    pass


class BlenderError(BridgeError):
    pass


class BlenderUnavailable(BridgeError):
    pass


@dataclass(frozen=True)
class ExecResult:
    result: dict[str, Any]
    stdout: str = ""
    stderr: str = ""


class BlenderClient:
    def __init__(self, host: str, port: int, timeout: float) -> None:
        self.host = host
        self.port = port
        self.timeout = timeout

    @classmethod
    def from_settings(cls, settings: Settings) -> Self:
        return cls(settings.blender_host, settings.blender_port, settings.blender_timeout)

    def execute(
        self, code: str, *, strict_json: bool = True, timeout: float | None = None
    ) -> ExecResult:
        request = {"type": "execute", "code": code, "strict_json": strict_json}
        raw = self._exchange(json.dumps(request).encode() + b"\0", timeout or self.timeout)
        response = json.loads(raw)
        if response.get("status") != "ok":
            raise BlenderError(response.get("message", "unknown error from blender"))
        return ExecResult(
            result=response["result"],
            stdout=response.get("stdout", ""),
            stderr=response.get("stderr", ""),
        )

    def _exchange(self, payload: bytes, timeout: float) -> bytes:
        try:
            with socket.create_connection((self.host, self.port), timeout=timeout) as sock:
                sock.sendall(payload)
                buf = bytearray()
                while b"\0" not in buf:
                    chunk = sock.recv(65536)
                    if not chunk:
                        break
                    buf.extend(chunk)
        except OSError as exc:
            raise BlenderUnavailable(
                f"cannot reach blender at {self.host}:{self.port}: {exc}"
            ) from exc
        if b"\0" not in buf:
            raise BlenderUnavailable("blender closed the connection without a response")
        return bytes(buf.split(b"\0", 1)[0])
