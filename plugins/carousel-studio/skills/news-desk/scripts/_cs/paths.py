"""Locating the skill folder, its data and schemas, the user's workspace, and reading/writing files (CONTRACT 9.4).

Every synced copy of ``_cs`` finds its data relative to its own location, so a script never hard-codes which skill it runs in.
Writes are atomic (temporary file in the same folder, then ``os.replace``), UTF-8, LF, with a trailing newline for JSON.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

from . import CSError


def skill_root() -> Path:
    """The skill folder that contains ``scripts/`` (``<skill>/scripts/_cs/paths.py`` -> ``<skill>``)."""
    return Path(__file__).resolve().parents[2]


def data_path(*parts: str) -> Path:
    """``<skill>/data/<parts>``."""
    return skill_root().joinpath("data", *parts)


def schema_path(name: str) -> Path:
    """Schema file for ``name`` (``spec`` or ``spec.schema.json``): ``data/schemas/`` in every skill, ``schemas/`` in carousel-design."""
    base = name if name.endswith(".schema.json") else f"{name}.schema.json"
    for candidate in (skill_root() / "schemas" / base, data_path("schemas", base)):
        if candidate.is_file():
            return candidate
    raise CSError("E_USAGE", f"schema '{name}' is not part of this skill (looked in schemas/ and data/schemas/)")


WORKSPACE_POINTER = ".carousel-studio-workspace"  # in the home folder: the brands folder chosen with --dir when a brand was created


def workspace_dir(env: dict | None = None) -> Path:
    """``$CS_WORKSPACE``, else ``$CLAUDE_PLUGIN_OPTION_WORKSPACE_DIR`` (the plugin option, when the host passes it), else the folder
    recorded in ``~/.carousel-studio-workspace`` when ``~/CarouselStudio`` does not exist, else ``~/CarouselStudio``.
    Claude Code does not put plugin options into the environment of shell commands, so skills pass the folder explicitly (``--dir``).
    The pointer lets a session started in any folder find the brands saved elsewhere, so the creator is never asked again."""
    source = os.environ if env is None else env
    value = source.get("CS_WORKSPACE") or source.get("CLAUDE_PLUGIN_OPTION_WORKSPACE_DIR")
    if value:
        return Path(value).expanduser()
    default = Path.home() / "CarouselStudio"
    if env is None and not default.is_dir():
        try:
            saved = Path((Path.home() / WORKSPACE_POINTER).read_text(encoding="utf-8").strip())
            if saved.is_absolute() and (saved / "brands").is_dir():
                return saved
        except (OSError, ValueError):
            pass
    return default


def post_workspace(spec_path) -> Path:
    """Prefer the workspace containing this post. A loose spec uses the normal workspace lookup."""
    for folder in Path(spec_path).resolve().parents:
        if (folder / "brands").is_dir():
            return folder
    return workspace_dir()


def remember_workspace(root) -> None:
    """Record ``root`` as the brands folder for sessions started elsewhere. Skipped for the default folder, a temporary folder
    (tests) and when ``$CS_WORKSPACE`` is set; never fails the command that called it."""
    try:
        root = Path(root).expanduser().resolve()
        temp = Path(tempfile.gettempdir()).resolve()
        if os.environ.get("CS_WORKSPACE") or root == (Path.home() / "CarouselStudio").resolve() or root.is_relative_to(temp):
            return
        (Path.home() / WORKSPACE_POINTER).write_text(str(root) + "\n", encoding="utf-8")
    except (OSError, ValueError):
        pass


def ensure_utf8_stdio() -> None:
    """Make stdin, stdout and stderr UTF-8 (Windows consoles and pipes default to a legacy code page such as cp1256) without
    crashing on odd characters. stdin matters as much as the output streams: piped Arabic text is otherwise decoded with the
    ANSI code page and silently turns into mojibake."""
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def _no_duplicates(pairs):
    seen = {}
    for key, value in pairs:
        if key in seen:
            raise ValueError(f"duplicate key '{key}'")
        seen[key] = value
    return seen


def read_text(path) -> str:
    """UTF-8 text; a leading BOM is dropped. A missing file raises ``OSError``."""
    return Path(path).read_text(encoding="utf-8-sig")


def read_json(path, *, strict_keys: bool = False):
    """Parse a JSON file. A missing file raises ``OSError`` and malformed JSON ``ValueError`` (``json.JSONDecodeError``), which is
    what the scripts catch. ``strict_keys`` also rejects duplicate object keys (the shipped data files must not have any)."""
    return json.loads(read_text(path), object_pairs_hook=_no_duplicates if strict_keys else None)


def write_text(path, text: str) -> None:
    """Atomic UTF-8 write with LF newlines."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    data = text.replace("\r\n", "\n").encode("utf-8")
    fd, tmp = tempfile.mkstemp(dir=str(target.parent), prefix=target.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        os.replace(tmp, target)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def write_json(path, obj, *, indent: int = 2, sort_keys: bool = False) -> None:
    """Atomic JSON write: ``ensure_ascii=False``, LF, trailing newline."""
    write_text(path, json.dumps(obj, ensure_ascii=False, indent=indent, sort_keys=sort_keys) + "\n")


STALE_LOCK_SECONDS = 1800  # a lock older than half an hour is taken over even if its process id cannot be judged


def pid_alive(pid: int) -> bool:
    """True when a process with this id is running (a lock's owner). Never signals the process."""
    if pid <= 0:
        return False
    if os.name == "nt":
        import ctypes
        kernel = ctypes.windll.kernel32
        handle = kernel.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return ctypes.get_last_error() == 5 or kernel.GetLastError() == 5  # access denied: it exists
        try:
            code = ctypes.c_ulong()
            return bool(kernel.GetExitCodeProcess(handle, ctypes.byref(code))) and code.value == 259  # STILL_ACTIVE
        finally:
            kernel.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def lock_is_stale(lock: Path) -> bool:
    """A lock is stale when the process that wrote its id is gone, or when it is older than STALE_LOCK_SECONDS."""
    try:
        age = time.time() - lock.stat().st_mtime
        text = lock.read_text(encoding="utf-8").strip()
    except OSError:
        return False
    if age > STALE_LOCK_SECONDS:
        return True
    return text.isdigit() and not pid_alive(int(text))


BUSY_MESSAGE = ("another writer holds %s; wait for it to finish and run the command again. If that session was closed, the lock goes by itself "
                "(its process is gone, or it is older than half an hour) | الملف ده بيتعدّل دلوقتي من جلسة تانية: استنى لحظات وجرّب تاني. "
                "لو الجلسة اتقفلت، القفل بيتشال لوحده لما العملية تخلص أو بعد نص ساعة")


@contextmanager
def post_lock(spec_path, wait: float = 0.0):
    """The one lock of a post: every tool that writes the post's files holds it (spec_edit.py, script_to_spec.py, extract_spec.py,
    team_budget.py, publish_kit.py, merge-free.mjs, plan.mjs, plates.mjs). It is the exclusive creation of ``<spec>.lock`` beside the
    spec, a file the Node writers create too, holding the writer's process id. A busy lock is a conflict (75) and is never stolen from a
    live writer; a lock whose process is gone, or that is older than half an hour, is stale and is taken over.
    ``wait`` is how many seconds to retry a busy lock before giving up (a short wait for a writer that is about to finish)."""
    spec_path = Path(spec_path).resolve()
    spec_path.parent.mkdir(parents=True, exist_ok=True)
    lock = spec_path.with_name(spec_path.name + ".lock")
    deadline = time.monotonic() + max(0.0, wait)
    while True:
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            break
        except FileExistsError as exc:
            if lock_is_stale(lock):
                try:
                    lock.unlink()
                except OSError:
                    pass
                continue
            if time.monotonic() >= deadline:
                raise CSError("E_CONFLICT", BUSY_MESSAGE % lock) from exc
            time.sleep(0.2)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(str(os.getpid()) + "\n")
        yield
    finally:
        try:
            lock.unlink()
        except OSError:
            pass


def _try_os_lock(handle):
    if os.name == "nt":
        import msvcrt
        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)


BRAND_BUSY = ("this brand is being saved by another session; try again in a moment | "
              "البراند ده بيتحفظ دلوقتي من جلسة تانية، جرّب تاني بعد لحظات")


@contextmanager
def brand_lock(profile):
    """Serialize brand writers across atomic profile replacements (an OS-level lock, released if the process dies).

    One lock file per brand in <workspace>/.locks/, never inside the brand folder; it is removed when the lock is released.
    A brand file outside ``<workspace>/brands/<slug>/brand.json`` has no lock (a scratch copy)."""
    profile = Path(profile).resolve()
    if profile.parent.parent.name != "brands":
        yield
        return
    folder = profile.parent.parent.parent / ".locks"
    folder.mkdir(parents=True, exist_ok=True)
    file = folder / (profile.parent.name + ".lock")
    handle = None
    for _ in range(3):  # a holder that releases deletes the file: lock the file that is still there
        candidate = file.open("a+b")
        try:
            _try_os_lock(candidate)
        except OSError:
            candidate.close()
            raise CSError("E_CONFLICT", BRAND_BUSY)
        try:
            same = os.path.samestat(os.fstat(candidate.fileno()), os.stat(file))
        except OSError:
            same = False
        if same:
            handle = candidate
            break
        candidate.close()
    if handle is None:
        raise CSError("E_CONFLICT", BRAND_BUSY)
    try:
        yield
    finally:
        handle.close()  # releases the lock
        try:
            file.unlink()
            folder.rmdir()
        except OSError:
            pass


def confine(target, anchor, what: str = "path") -> Path:
    """The resolved ``target``, which must sit inside the folder ``anchor`` (the post's folder, the brand's folder): a ``..`` that climbs out,
    an absolute path elsewhere and a link that points out are refused (E_USAGE, exit 64). Reading a file the creator names on purpose
    (an import source) does not go through here."""
    if not inside(anchor, target):
        raise CSError("E_USAGE", "%s %s is outside %s; give a path inside that folder | المسار ده برّه الفولدر المسموح: %s" % (what, target, anchor, anchor))
    return Path(target).resolve()


def refuse_foreign_link(path, what: str = "file") -> Path:
    """The path itself, unless it is a link whose target sits outside the folder it is listed in."""
    path = Path(path)
    if path.is_symlink() and not inside(path.parent, path):
        raise CSError("E_USAGE", "%s %s is a link to a file outside its folder; use the real file | %s ده لينك لملف برّه فولدره" % (what, path, what))
    return path


def inside(base, target) -> bool:
    """True when ``target`` really sits inside ``base``: both resolved (links followed), compared by path parts, so a sibling folder
    that only starts with the same letters, a ``..`` and a link that points out are all outside."""
    try:
        resolved_base = Path(base).resolve()
        resolved = Path(target).resolve()
    except (OSError, RuntimeError):
        return False
    return resolved == resolved_base or resolved_base in resolved.parents
