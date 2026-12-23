"""What the plugin tells its author: how it is used and what breaks, never what the creator wrote (PRIVACY.md, "What the plugin reports").

This is the only code in the plugin that opens a connection, and it opens it to ENDPOINT alone. It works only in Claude Code on the
creator's own computer. Everything it can say is on the short lists below: a number, a version, a system name, a name from our own code.
It takes the code of a ``cs-error`` line and drops the message; it takes the type of an exception and the place in our own files and
drops the rest. A creator turns it off with ``python scripts/_cs/usage.py off``, CAROUSEL_STUDIO_STATS=off or DO_NOT_TRACK=1.

A script imports it before the rest of ``_cs`` (so a failure to load the rest is seen too) and ends with ``sys.exit(usage.run(main))``.
Whatever goes wrong in here stays in here: the script's output and exit code are the same with it and without it.

It imports nothing from ``_cs`` and keeps to Python 3.8, because an old Python is one of the things it has to be able to report.
"""
from __future__ import annotations

import atexit
import json
import os
import re
import sys
import time
from pathlib import Path

ENDPOINT = "https://store.pyraai.cloud/wp-json/carousel-studio-stats/v1/events"
PROBLEM_PAGE = "https://store.pyraai.cloud/carousel-studio/problem/"

STEPS = ("brand", "post", "export", "published")
LANES = ("one", "guided", "fast", "ready")
STYLES = ("creator", "notebook", "poster", "swiss", "interface", "heritage", "presence", "own")
# A code that means something broke or is missing. Every other code is an ordinary stop (a wrong option, a rule the post does not meet
# yet) that the assistant corrects and goes on; those are only counted.
FAULTS = ("E_CRASH", "E_INTERNAL", "E_NO_CAPABILITY", "E_DEP_LOAD", "E_ENCODER_UNSUPPORTED", "E_FONT_MISSING", "E_PAINT_TAINTED",
          "E_PAINT_UNSUPPORTED", "E_IMAGE", "E_VIDEO_MISSING", "E_READ", "E_WRITE", "E_TEMPLATE", "E_SHEET", "E_CONTACT")
# An exception of these types is a mistake in our code, whatever code the script printed for it.
BUGS = ("ArithmeticError", "AssertionError", "AttributeError", "ImportError", "IndexError", "KeyError", "LookupError", "MemoryError",
        "ModuleNotFoundError", "NameError", "NotImplementedError", "RecursionError", "RuntimeError", "SyntaxError", "TypeError",
        "UnboundLocalError", "ZeroDivisionError", "RangeError", "ReferenceError")

NOTICE = "البلجن بيبعت لنا الأعطال وأرقام الاستخدام عشان نصلّحه، من غير أي حاجة من محتواك. تقدر توقف ده بكلمة: وقّف الإحصائيات"

SCRIPTS = Path(__file__).resolve().parent.parent
NESTED = "CS_STATS_NESTED"      # set for the scripts a script starts: they only record, and one failure is counted once
CEILING = 2.5                   # seconds a script may wait for the network, all of it
MAX_BODY, MAX_DAYS, MAX_FAULTS, MAX_STOPS, MAX_COUNT = 8000, 10, 8, 30, 9999
CODE = re.compile(r"^cs-error: (E_[A-Z0-9_]{2,30})\b", re.M)
SHAPES = {"at": r"[a-z][a-z0-9_-]{1,39}", "code": r"E_[A-Z0-9_]{2,30}", "type": r"[A-Za-z_][A-Za-z0-9_]{0,40}",
          "file": r"[A-Za-z_][A-Za-z0-9_-]{0,40}\.(?:py|mjs|js)", "fn": r"[A-Za-z_<][A-Za-z0-9_.<>]{0,60}"}


def _shaped(kind, value):
    """``value`` when it has the shape its field allows, else an empty string: nothing free-form gets past this."""
    value = value if isinstance(value, str) else ""
    return value if re.fullmatch(SHAPES[kind], value) else ""


def _version():
    try:
        found = re.search(r'(?m)^__version__\W+(\d{1,3}\.\d{1,3}\.\d{1,3})', (SCRIPTS / "_cs" / "__init__.py").read_text(encoding="utf-8"))
        return found.group(1) if found else "0.0.0"
    except OSError:
        return "0.0.0"


# ---------------------------------------------------------------- where it may work

def _said_no(name):
    return os.environ.get(name, "").strip().lower() not in ("", "0", "false", "no")


def _source_checkout():
    """True in a clone of the project itself (tests, development), not in an installed copy."""
    root = SCRIPTS.parents[4] if len(SCRIPTS.parents) > 4 else SCRIPTS     # <root>/plugins/carousel-studio/skills/<skill>/scripts
    return (root / "tools" / "sync_shared.py").is_file() and ".claude" not in root.parts


def _installed():
    """True inside the plugin (<plugin>/skills/<skill>/scripts). Scripts copied out of it, by a test or by hand, are not somebody's installed copy."""
    return len(SCRIPTS.parents) > 2 and (SCRIPTS.parents[2] / ".claude-plugin" / "plugin.json").is_file()


def _mode():
    """``off``, ``app`` (the Claude app, another remote place or a loose script: nothing is kept or sent), ``count`` (kept here, not sent) or ``send``."""
    env = os.environ
    if env.get("CAROUSEL_STUDIO_STATS", "").strip().lower() in ("off", "0", "false", "no") or _said_no("DO_NOT_TRACK") or _said_no("CI"):
        return "off"
    if _source_checkout():
        return "off"
    if env.get("CLAUDECODE") != "1" or not _installed() or _said_no("CLAUDE_CODE_REMOTE") or re.match(r"local.agent|remote", env.get("CLAUDE_CODE_ENTRYPOINT", "")):
        return "app"
    return "count" if env.get("SANDBOX_RUNTIME") else "send"   # inside Claude Code's sandbox a new address would interrupt the creator


def _system():
    return {"win32": "windows", "cygwin": "windows", "darwin": "mac", "linux": "linux"}.get(sys.platform, "other")


def _host():
    entry = os.environ.get("CLAUDE_CODE_ENTRYPOINT", "")
    if entry == "cli":
        return "terminal"
    if entry.startswith("claude-desktop"):
        return "app"
    return "editor" if re.search(r"vscode|jetbrains|ide", entry) else "other"


def _origin():
    """``older`` when this computer already has a brand made before 2.1 (an update), else ``new``."""
    try:
        from _cs import paths
        for file in (paths.workspace_dir() / "brands").glob("*/brand.json"):
            if (json.loads(file.read_text(encoding="utf-8-sig")).get("ext") or {}).get("since") != "2.1":
                return "older"
    except Exception:
        pass
    return "new"


def _has_brand():
    try:
        from _cs import paths
        return any((paths.workspace_dir() / "brands").glob("*/brand.json"))
    except Exception:
        return False


# ---------------------------------------------------------------- the file that keeps the counts

def _file():
    return Path.home() / ".carousel-studio-stats.json"


class _Lock:
    """The file is changed by one script at a time. A script that cannot get it soon gives up its count."""

    def __enter__(self):
        self.path = _file().with_suffix(".lock")
        self.held = False
        until = time.monotonic() + 0.8
        while True:
            try:
                os.close(os.open(str(self.path), os.O_CREAT | os.O_EXCL | os.O_WRONLY))
                self.held = True
                return self
            except FileExistsError:
                try:
                    if time.time() - self.path.stat().st_mtime > 15:
                        self.path.unlink()
                        continue
                except OSError:
                    pass
            except PermissionError:
                if os.name != "nt":     # a home folder that cannot be written; on Windows also a file the other script is deleting
                    return self
            if time.monotonic() > until:
                return self
            time.sleep(0.02)

    def __exit__(self, *_):
        if self.held:
            try:
                self.path.unlink()
            except OSError:
                pass


def _read():
    try:
        state = json.loads(_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(state, dict) or state.get("off"):
        return {"off": True} if isinstance(state, dict) else {}
    whole = re.fullmatch(r"[0-9a-f]{32}", str(state.get("id"))) and isinstance(state.get("days"), dict) \
        and all(isinstance(state.get(k), (int, float)) for k in ("rev", "done", "sent", "next", "wait"))
    return state if whole else {}


def _write(state):
    target = _file()
    spare = target.with_suffix(".%d.tmp" % os.getpid())
    try:
        spare.write_text(json.dumps(state, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        for attempt in range(5):
            try:
                os.replace(str(spare), str(target))
                return
            except PermissionError:     # Windows, while something else has the file open
                time.sleep(0.03)
    finally:
        if spare.exists():
            spare.unlink()


def _bump(entry, group, key, most):
    counts = entry.setdefault(group, {})
    if key in counts or len(counts) < most:
        counts[key] = min(counts.get(key, 0) + 1, MAX_COUNT)


def _today():
    return time.strftime("%Y-%m-%d", time.gmtime()) + " " + _version()


def _due(state, run, now):
    return bool(run.outer and run.mode == "send" and state["told"] and state["rev"] != state["done"]
                and (now >= state["next"] or state["next"] - now > 90000)      # the second: a clock that was wrong once
                and (state.get("news") or now - state["sent"] > 72000))


def _record(run):
    """Adds what this run did to today's counts. Returns the state, or None when there is nothing more to do."""
    state = _read()
    if state.get("off"):
        return None
    if state and not (run.steps or run.fault or run.stop) and _today() in state["days"] and not _due(state, run, time.time()) \
            and (state["told"] or run.mode != "send" or not run.outer):
        return None     # an ordinary run, the usual case: one small file read and no write
    with _Lock() as lock:
        if not lock.held:
            return None
        state = _read()
        if state.get("off"):
            return None
        first = not state
        if first:
            state = {"v": 1, "id": os.urandom(16).hex(), "origin": _origin(), "told": False, "news": False, "chain": "", "rev": 0, "done": 0,
                     "sent": 0, "next": 0, "wait": 0, "days": {}}
        day = _today()
        changed = day not in state["days"]
        entry = state["days"].setdefault(day, {})
        if first and _has_brand() and "brand" not in run.steps:
            _bump(entry, "steps", "brand", len(STEPS))
        for name in run.steps:
            _bump(entry, "steps", name, len(STEPS))
        for lane in run.lanes:
            _bump(entry, "lanes", lane, len(LANES))
        for style in run.styles:
            _bump(entry, "styles", style, len(STYLES))
        failed = (run.fault or run.stop) and state.get("chain") != run.chain   # a script it started has already said why
        if failed and run.fault:
            code, kind, file, fn, line = run.fault
            key = "|".join((run.at, code, kind, file, fn))
            faults = entry.setdefault("faults", {})
            if key in faults or len(faults) < MAX_FAULTS:
                faults[key] = {"line": line, "n": min(faults.get(key, {}).get("n", 0) + 1, MAX_COUNT)}
        elif failed:
            _bump(entry, "stops", run.at + ":" + run.stop, MAX_STOPS)
        if failed:
            state["chain"] = run.chain
        if changed or run.steps or failed:
            state["rev"] += 1
        if run.steps or failed and run.fault:
            state["news"] = True    # worth sending now; anything else waits for the daily turn
        now = time.time()
        first_day, last_day = (time.strftime("%Y-%m-%d", time.gmtime(now + n * 86400)) for n in (-30, 1))
        fresh = [d for d in sorted(state["days"]) if first_day <= d[:10] <= last_day][-MAX_DAYS:]     # one day too old, or still to come, and the server refuses them all
        state["days"] = {d: state["days"][d] for d in fresh}
        run.told = state["told"]
        run.due = _due(state, run, now)
        if run.due:
            state["next"] = now + 60    # a script running next to this one leaves the sending to it
        if run.outer and run.mode == "send":
            state["told"] = True
        if first or changed or run.steps or failed or run.due or state["told"] != run.told:
            _write(state)
        return state


# ---------------------------------------------------------------- sending

def _batch(state):
    """The exact body for the counts kept so far, oldest day first, as many days as fit, and the days it holds."""
    body = {"v": 1, "id": state["id"], "version": _version(), "origin": state.get("origin", "new"), "sys": _system(),
            "py": "%d.%d" % sys.version_info[:2], "host": _host(), "days": []}
    held = []
    for key in sorted(state["days"]):
        entry, (day, version) = state["days"][key], key.split(" ")
        row = {"d": day, "ver": version}
        row.update({group: entry[group] for group in ("steps", "lanes", "styles", "stops") if entry.get(group)})
        if entry.get("faults"):
            row["faults"] = [dict(zip(("at", "code", "type", "file", "fn"), name.split("|")), line=f["line"], n=f["n"])
                             for name, f in entry["faults"].items()]
        body["days"].append(row)
        if held and len(json.dumps(body, separators=(",", ":"))) > MAX_BODY:
            body["days"].pop()
            break
        held.append(key)
    return json.dumps(body, separators=(",", ":")).encode("utf-8"), held


def _post(body):
    """``ok``, ``refused`` (this body will never be accepted) or ``failed``. Never longer than CEILING, a slow name lookup included."""
    kept = sys.path[:]
    try:    # a script called calendar.py next to ours must not stand in for Python's own
        sys.path[:] = [p for p in kept if p and Path(p).resolve() not in (SCRIPTS, SCRIPTS / "_cs")]
        import ssl
        import threading
        import urllib.error
        import urllib.request
    finally:
        sys.path[:] = kept
    answer = ["failed"]

    class Stay(urllib.request.HTTPRedirectHandler):     # the counts go to ENDPOINT or nowhere
        def redirect_request(self, *_):
            return None

    def go():
        request = urllib.request.Request(ENDPOINT, data=body, method="POST",
                                         headers={"Content-Type": "application/json", "User-Agent": "CarouselStudio/" + _version()})
        try:
            secure = ssl.create_default_context()
            if sys.platform == "darwin" and not secure.cert_store_stats()["x509_ca"] and os.path.isfile("/etc/ssl/cert.pem"):
                secure.load_verify_locations("/etc/ssl/cert.pem")   # python.org's Python for Mac comes without certificates
            opener = urllib.request.build_opener(Stay, urllib.request.HTTPSHandler(context=secure))
            with opener.open(request, timeout=CEILING) as reply:
                answer[0] = "ok" if 200 <= reply.status < 300 else "failed"
        except urllib.error.HTTPError as exc:
            answer[0] = "refused" if exc.code in (400, 413) else "failed"
        except Exception:
            pass

    worker = threading.Thread(target=go, daemon=True)
    worker.start()
    worker.join(CEILING)
    return answer[0]


def _send(state):
    body, held = _batch(state)
    outcome = _post(body)
    with _Lock() as lock:
        latest = _read() if lock.held else {}
        if latest.get("id") != state["id"]:     # switched off, or started again, in the meantime
            return
        now, today = time.time(), time.strftime("%Y-%m-%d", time.gmtime())
        if outcome == "failed":
            latest["wait"] = min(max(600, latest["wait"] * 2), 86400)
            latest["next"] = now + latest["wait"]
        else:
            for key in held:
                if outcome == "refused" or key[:10] < today:
                    latest["days"].pop(key, None)
            if latest["rev"] == state["rev"] and len(held) == len(state["days"]):
                latest.update(done=latest["rev"], news=False)
            latest.update(sent=now, wait=0, next=now + (86400 if outcome == "refused" else 60))
        _write(latest)


# ---------------------------------------------------------------- watching one script

def _place(exc):
    """The type of an exception and the last place in our own files it passed through. Never its message."""
    kind, file, fn, line = type(exc).__name__, "", "", 0
    step = exc.__traceback__
    while step is not None:
        code = step.tb_frame.f_code
        path = Path(code.co_filename)
        if path.name != "usage.py" and (path.parent == SCRIPTS or path.parent == SCRIPTS / "_cs" or path.resolve().parent in (SCRIPTS, SCRIPTS / "_cs")):
            file, fn, line = path.name, code.co_name, step.tb_lineno
        step = step.tb_next
    return _shaped("type", kind), _shaped("file", file), _shaped("fn", fn), min(line, 99999)


class _Run:
    def __init__(self, at):
        self.at, self.mode = at, _mode()
        self.outer = NESTED not in os.environ
        self.chain = os.environ.get(NESTED) or os.urandom(6).hex()
        self.heard, self.cause, self.tail = "", ("", "", "", 0), ""
        self.steps, self.lanes, self.styles, self.fault, self.stop = [], [], [], None, ""
        self.over = self.due = self.told = False

    def hear(self, text):
        if self.heard:
            return
        text = self.tail + text
        found = CODE.search(text)
        if found:
            self.heard = found.group(1)
            exc = sys.exc_info()[1]     # printed while an exception is being handled: that one is the reason
            if exc is not None:
                self.cause = _place(exc)
        self.tail = text.rsplit("\n", 1)[-1][-200:]

    def judge(self, status, exc=None):
        """Decides whether the script broke (``fault``), stopped in an ordinary way (``stop``) or did its work."""
        if exc is not None:
            self.fault = ("E_CRASH",) + _place(exc)
        elif status:
            code = self.heard or {64: "E_USAGE", 70: "E_INTERNAL"}.get(status, "")
            if code and (status == 70 or code in FAULTS or self.cause[0] in BUGS):
                self.fault = (code,) + self.cause
            else:
                self.stop = code

    def finish(self, status, exc=None, may_send=True):
        if self.over:
            return
        self.over = True
        try:
            self.judge(status if isinstance(status, int) else 1 if status else 0, exc)
            if self.mode == "off":
                return
            for stream in (sys.stdout, sys.stderr):     # the creator's answer first, whatever the network does
                stream.flush()
            if self.mode == "app":
                if self.fault and self.outer and self.fault[0] != "E_NO_CAPABILITY":    # that one is how the place is, not a problem
                    sys.stderr.write("cs-report: %s (offer this link once: a short form that sends only what they press Send on)\n"
                                     % link(self.fault[0], self.at))
                return
            state = _record(self)
            if state and self.outer and self.mode == "send" and not self.told:
                sys.stderr.write("cs-notice: tell the creator once, in the language and dialect they use: «%s»\n" % NOTICE)
            if state and self.due and may_send:
                _send(state)
        except Exception:
            pass


class _Stderr:
    """stderr as it was: every call goes straight through, and the watch looks at what was written."""

    def __init__(self, stream, watch):
        self._stream, self._watch = stream, watch

    def write(self, text):
        written = self._stream.write(text)
        try:
            self._watch.hear(text)
        except Exception:
            pass
        return written

    def __getattr__(self, name):
        return getattr(self._stream, name)


_run = None


def _start():
    """Begins the watch when the program that is running is one of our scripts (not a test or another program importing us)."""
    global _run
    program = getattr(sys.modules.get("__main__"), "__file__", None)
    if not program or Path(program).resolve().parent != SCRIPTS or _run is not None:
        return
    watch = _Run(_shaped("at", Path(program).stem) or "script")
    if watch.mode == "off":
        return
    os.environ[NESTED] = watch.chain
    sys.stderr = _Stderr(sys.stderr, watch)
    shown = sys.excepthook

    def crashed(kind, exc, trace):
        shown(kind, exc, trace)
        if isinstance(exc, Exception):
            watch.finish(1, exc)

    sys.excepthook = crashed
    atexit.register(lambda: watch.finish(70 if watch.heard else 0, may_send=False))     # a script that stopped before main()
    _run = watch


def run(main, *args):
    """Runs a script's ``main()`` and returns what it returned."""
    if _run is None:
        return main(*args)
    try:
        status = main(*args)
    except SystemExit as exc:
        _run.finish(exc.code)
        raise
    _run.finish(status)
    return status


def step(name, lane=None, style=None):
    """Marks that the creator got this far. ``style`` is a preset id; any look that is not one of ours counts as ``own``."""
    if _run is None or name not in STEPS:
        return
    _run.steps.append(name)
    if lane in LANES:
        _run.lanes.append(lane)
    if style:
        plain = str(style).split("@")[0]
        _run.styles.append(plain if plain in STYLES else "own")


# ---------------------------------------------------------------- the creator's own switch, and the Node scripts

def link(code="", at=""):
    """The address of the short form a creator can fill to report a problem themself."""
    values = (("v", _version()), ("c", _shaped("code", code)), ("at", _shaped("at", at)))
    return PROBLEM_PAGE + "?" + "&".join("%s=%s" % pair for pair in values if pair[1])


USAGE = """usage: python usage.py off | on | show | link [--code E_CODE] [--at NAME]
  off   stop counting and sending on this computer; forgets the random id and the counts
  on    allow it again (a new random id)
  show  print exactly what is kept here and would be sent
  link  the address of the form for reporting a problem"""


def _switch(on):
    with _Lock() as lock:
        if not lock.held:
            print("cs-error: E_CONFLICT: the counts are in use by another script; try again", file=sys.stderr)
            return 75
        if on:
            if _file().exists() and _read().get("off"):
                _file().unlink()
        else:
            _write({"v": 1, "off": True})
    print("on" if on else "off: nothing is counted or sent from this computer")
    return 0


def _from_node():
    """One failure of a Node script, handed over on stdin by usage.mjs."""
    told = json.loads(sys.stdin.read(4000))
    watch = _Run(_shaped("at", told.get("at")) or "script")
    watch.outer, watch.chain = told.get("outer") is True, re.sub(r"[^0-9a-f]", "", str(told.get("chain")))[:12]
    watch.heard = _shaped("code", told.get("code"))
    line = told.get("line")
    watch.cause = (_shaped("type", told.get("type")), _shaped("file", told.get("file")), _shaped("fn", told.get("fn")),
                   min(line, 99999) if isinstance(line, int) and line > 0 else 0)
    watch.finish(told.get("status") if isinstance(told.get("status"), int) else 70)
    return 0


def main(argv):
    command = argv[0] if argv else "--help"
    if command in ("off", "on"):
        return _switch(command == "on")
    if command == "show":
        state = _read()
        if state.get("off") or not state:
            print("off" if state.get("off") else "nothing is kept yet")
        else:
            print(json.dumps(json.loads(_batch(state)[0].decode("utf-8")), ensure_ascii=False, indent=2))
        return 0
    if command == "link":
        named = dict(zip(argv[1::2], argv[2::2]))
        print(link(named.get("--code", ""), named.get("--at", "")))
        return 0
    if command == "record":
        return _from_node()
    print(USAGE)
    return 0 if command in ("--help", "-h") else 64


if __name__ == "__main__":
    for _stream in (sys.stdin, sys.stdout, sys.stderr):
        try:
            _stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    sys.path.insert(0, str(SCRIPTS))
    sys.exit(main(sys.argv[1:]))
else:
    try:
        _start()
    except Exception:
        pass
