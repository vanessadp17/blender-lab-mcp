import os
import socket
import subprocess
import time
from collections.abc import Iterator
from pathlib import Path

import pytest

from syren.bridge.client import BlenderClient, BlenderUnavailable
from syren.config import Settings
from syren.setup import find_blender


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.fixture(scope="session")
def blender_binary() -> Path:
    # session scope reads the user's blender_bin before config_file hides it from each test
    try:
        return find_blender(Settings().blender_bin)
    except ValueError:
        if os.environ.get("SYREN_REQUIRE_BLENDER") == "1":
            pytest.fail("blender is required but was not found")
        pytest.skip("blender not found")


@pytest.fixture(scope="session")
def blender_client(blender_binary: Path) -> Iterator[BlenderClient]:
    port = free_port()
    process = subprocess.Popen(
        [
            blender_binary,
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
