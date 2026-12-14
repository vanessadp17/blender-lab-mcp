import os
import socket
import subprocess
import time
from collections.abc import Iterator
from contextlib import contextmanager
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


def _launch(binary: Path) -> tuple[subprocess.Popen[bytes], BlenderClient]:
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
    return process, BlenderClient("127.0.0.1", port, 30.0)


def _wait_until_ready(process: subprocess.Popen[bytes], client: BlenderClient) -> None:
    deadline = time.monotonic() + 60
    while True:
        try:
            client.execute("result = {}")
        except BlenderUnavailable:
            if process.poll() is not None or time.monotonic() > deadline:
                pytest.fail("headless blender did not start")
            time.sleep(0.5)
        else:
            return


@contextmanager
def _headless_blenders(binary: Path, count: int) -> Iterator[list[BlenderClient]]:
    launched = [_launch(binary) for _ in range(count)]
    try:
        for process, client in launched:
            _wait_until_ready(process, client)
        yield [client for _, client in launched]
    finally:
        for process, _ in launched:
            process.terminate()
            process.wait(timeout=15)


@pytest.fixture(scope="session")
def blender_client(blender_binary: Path) -> Iterator[BlenderClient]:
    with _headless_blenders(blender_binary, 1) as clients:
        yield clients[0]


@pytest.fixture
def two_blender_clients(blender_binary: Path) -> Iterator[list[BlenderClient]]:
    # fresh blenders, so the scene and the project of the shared one stay as they are
    with _headless_blenders(blender_binary, 2) as clients:
        yield clients
