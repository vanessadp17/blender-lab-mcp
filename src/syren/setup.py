import hashlib
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from pydantic import BaseModel

from syren.bridge.snippets import build_call

WINDOWS = sys.platform == "win32"
ADD_ON_DIR = Path(__file__).parent / "vendor" / "blender-lab-mcp"
ADD_ON_VERSION = "1.0.3"
ADD_ON_REPO = "user_default"
OLDEST_BLENDER = [5, 3]
STATE_MARK = "SYREN_STATE "
TIMEOUT_S = 180
BOOKMARK = "Syren"
BOOKMARK_ENTRY = re.compile(r"(?:!(?P<name>.*)\n)?(?P<path>[^!\[\n].*)\n")

USUAL_PLACES = {
    "win32": (
        (
            Path(os.environ.get("PROGRAMFILES", "C:/Program Files")) / "Blender Foundation",
            "Blender */blender.exe",
        ),
        (Path("C:/Program Files (x86)/Steam/steamapps/common"), "Blender/blender.exe"),
    ),
    "darwin": (
        (Path("/Applications"), "Blender*.app/Contents/MacOS/Blender"),
        (Path.home() / "Applications", "Blender*.app/Contents/MacOS/Blender"),
    ),
    "linux": (
        (Path("/opt"), "blender*/blender"),
        (Path.home(), "blender*/blender"),
        (Path("/var/lib/flatpak/exports/bin"), "org.blender.Blender"),
        (Path.home() / ".local/share/flatpak/exports/bin", "org.blender.Blender"),
    ),
}

INSTALL_BLENDER = {
    "win32": "winget install --id BlenderFoundation.Blender -e",
    "darwin": "brew install --cask blender",
    "linux": "sudo snap install blender --classic",
}
BLENDER_EXAMPLE = {
    "win32": r'"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"',
    "darwin": "/Applications/Blender.app/Contents/MacOS/Blender",
}


def _choose_blender() -> str:
    example = BLENDER_EXAMPLE.get(sys.platform, "/opt/blender-5.3/blender")
    return f"syren config set blender_bin <path, for example {example}>"


def find_blender(configured: Path | None) -> Path:
    if configured is not None:
        if not configured.is_file():
            raise ValueError(
                f"blender_bin is set to {configured}, but there is no such file. "
                f"Correct it with: {_choose_blender()}"
            )
        return configured
    on_path = shutil.which("blender")
    if on_path:
        return Path(on_path)
    found = [
        (_numbers(str(path.relative_to(folder))), path)
        for folder, pattern in USUAL_PLACES.get(sys.platform, ())
        for path in folder.glob(pattern)
    ]
    if not found:
        install = INSTALL_BLENDER.get(sys.platform)
        raise ValueError(
            "Blender was not found. Install it from https://www.blender.org/download/"
            + (f" or with: {install}" if install else "")
            + f"\nIf you have it, say where it is: {_choose_blender()}"
        )
    return max(found)[1]


def _numbers(text: str) -> list[int]:
    return [int(number) for number in re.findall(r"\d+", text)]


class AddOnState(BaseModel):
    version: str | None
    enabled: bool
    online_access: bool
    config_dir: Path

    @property
    def ready(self) -> bool:
        return self.enabled and self.version == ADD_ON_VERSION


def blender_version(blender: Path) -> str:
    try:
        output = _text(_run(blender, "--version"))
    except (ValueError, OSError) as exc:
        raise ValueError(f"{exc}. Use another Blender with: {_choose_blender()}") from exc
    match = re.match(r"Blender (\d+\.\d+\S*)", output)
    if match is None:
        raise ValueError(
            f"{blender} does not answer like Blender: {output.strip()}. "
            f"Correct it with: {_choose_blender()}"
        )
    version = match.group(1)
    if is_too_old(version):
        raise ValueError(
            f"Blender {version} at {blender} is too old, syren needs 5.3 or later. If you have "
            f"a newer one, use: {_choose_blender()}"
        )
    return version


def is_too_old(version: str) -> bool:
    return _numbers(version) < OLDEST_BLENDER


def read_state(blender: Path) -> AddOnState:
    code = build_call("syren.blender_side.add_on", "add_on_state", repo=ADD_ON_REPO, name="mcp")
    code += f"import json\nprint({STATE_MARK!r} + json.dumps(result))\n"
    output = _text(_run(blender, "--background", "--python-expr", code))
    for line in output.splitlines():
        if line.startswith(STATE_MARK):
            return AddOnState.model_validate_json(line.removeprefix(STATE_MARK))
    raise ValueError(f"Blender did not report its add-ons:\n{output.strip()}")


def packaged_add_on() -> Path:
    checksum, name = (ADD_ON_DIR / "SHA256SUMS").read_text().split()
    archive = ADD_ON_DIR / name
    if hashlib.sha256(archive.read_bytes()).hexdigest() != checksum:
        raise ValueError(f"{archive} does not match its checksum, install syren again")
    return archive


def install_add_on(blender: Path) -> AddOnState:
    archive = packaged_add_on()
    install = ("--command", "extension", "install-file", "-r", ADD_ON_REPO, "-e", str(archive))
    output = _text(_run(blender, "--background", *install))
    # Blender exits with 0 when an install fails, so only the state tells
    state = read_state(blender)
    if not state.ready:
        raise ValueError(f"Blender did not install the add-on:\n{output.strip()}")
    return state


def is_bookmarked(config_dir: Path, folder: Path) -> bool:
    saved, _ = _read_bookmarks(config_dir)
    entries = [(_is_ours(entry), Path(entry["path"])) for entry in BOOKMARK_ENTRY.finditer(saved)]
    return [path for ours, path in entries if ours or path == folder] == [folder]


def add_bookmark(config_dir: Path, folder: Path) -> None:
    """Point the one Syren bookmark of Blender's file window to this folder."""
    saved, recent = _read_bookmarks(config_dir)
    saved = BOOKMARK_ENTRY.sub(lambda entry: "" if _is_ours(entry) else entry[0], saved)
    if folder not in [Path(entry["path"]) for entry in BOOKMARK_ENTRY.finditer(saved)]:
        saved += f"!{BOOKMARK}\n{folder}\n"
    folder.mkdir(parents=True, exist_ok=True)
    config_dir.mkdir(parents=True, exist_ok=True)
    text = saved + recent
    _bookmarks_file(config_dir).write_text(text, encoding="utf-8", errors="surrogateescape")


def _bookmarks_file(config_dir: Path) -> Path:
    return config_dir / "bookmarks.txt"


def _read_bookmarks(config_dir: Path) -> tuple[str, str]:
    file = _bookmarks_file(config_dir)
    text = file.read_text(encoding="utf-8", errors="surrogateescape") if file.is_file() else ""
    saved, mark, recent = text.partition("[Recent]\n")
    if saved and not saved.endswith("\n"):
        saved += "\n"
    return saved or "[Bookmarks]\n", mark + recent


def _is_ours(entry: re.Match[str]) -> bool:
    # Blender does not save a name that is the same as the folder name
    return (entry["name"] or Path(entry["path"]).name) == BOOKMARK


def serve_command() -> list[str]:
    """The command that still starts syren later, from any folder."""
    own_scripts = Path(sys.executable).parent
    folders = os.environ.get("PATH", "").split(os.pathsep)
    others = os.pathsep.join(folder for folder in folders if Path(folder) != own_scripts)
    found = shutil.which("syren", path=others)
    if found is None and shutil.which("uvx", path=others):
        return ["uvx", "syren", "mcp", "serve"]
    if WINDOWS and (found is None or _is_this_program(found)):
        # Windows locks a running syren.exe, and then pip breaks syren when it upgrades it
        return [sys.executable, "-m", "syren", "mcp", "serve"]
    return ["syren", "mcp", "serve"]


def _is_this_program(launcher: str) -> bool:
    # a launcher takes .exe off its own name in sys.argv
    return Path(launcher).with_suffix("") == Path(sys.argv[0]).with_suffix("")


def register_arguments(serve: list[str]) -> list[str]:
    return ["mcp", "add", "--scope", "user", "syren", "--", *serve]


def register_claude_code(claude: Path, serve: list[str]) -> None:
    done = _run(claude, *register_arguments(serve))
    if "already exists" in _text(done):
        if not _should_replace(claude, serve):
            return
        _run(claude, "mcp", "remove", "--scope", "user", "syren")
        done = _run(claude, *register_arguments(serve))
    if done.returncode != 0:
        raise ValueError(_text(done).strip())


def _should_replace(claude: Path, serve: list[str]) -> bool:
    held = _text(_run(claude, "mcp", "get", "syren"))
    command, args = _field(held, "Command"), _field(held, "Args")
    has_settings = "Environment:" in held
    python_is_gone = args == "-m syren mcp serve" and not Path(command).is_file()
    if args in {"serve", "syren serve"} or python_is_gone:
        if has_settings:
            raise ValueError(
                "Its registration has settings of your own and starts a command that is gone. "
                f"Change that to {subprocess.list2cmdline(serve)}"
            )
        return True
    locks_launcher = serve[1] == "-m" and (command, args) == ("syren", "mcp serve")
    return locks_launcher and not has_settings


def _field(held: str, name: str) -> str:
    match = re.search(rf"^\s*{name}: (.*?)\s*$", held, re.MULTILINE)
    return match[1] if match else ""


def _text(done: subprocess.CompletedProcess[str]) -> str:
    return done.stdout + done.stderr


def _run(program: Path, *args: str) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(  # noqa: S603 the program is the user's own, and there is no shell
            [str(program), *args],
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            stdin=subprocess.DEVNULL,
            timeout=TIMEOUT_S,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise ValueError(f"{program} did not finish within {TIMEOUT_S} seconds") from exc
