import os
import shutil
import socket
import subprocess
import time
from collections.abc import Iterator
from pathlib import Path

import pytest

from blender_lab.bridge.client import BlenderClient, BlenderUnavailable

MAC_BINARY = Path("/Applications/Blender.app/Contents/MacOS/Blender")


def find_blender() -> str | None:
    configured = os.environ.get("BLAB_BLENDER_BIN")
    if configured:
        return configured
    found = shutil.which("blender")
    if found:
        return found
    return str(MAC_BINARY) if MAC_BINARY.exists() else None


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.fixture(scope="session")
def blender_client() -> Iterator[BlenderClient]:
    binary = find_blender()
    if binary is None:
        if os.environ.get("BLAB_REQUIRE_BLENDER") == "1":
            pytest.fail("blender is required but was not found")
        pytest.skip("blender not found")
    port = free_port()
    process = subprocess.Popen(
        [
            binary,
            "--background",
            "--online-mode",
            "--command",
            "blender_mcp",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    client = BlenderClient("127.0.0.1", port, 30.0)
    try:
        deadline = time.monotonic() + 60
        while True:
            try:
                client.execute("result = {}")
                break
            except BlenderUnavailable:
                if process.poll() is not None or time.monotonic() > deadline:
                    pytest.fail("headless blender did not start")
                time.sleep(0.5)
        yield client
    finally:
        process.terminate()
        process.wait(timeout=15)
