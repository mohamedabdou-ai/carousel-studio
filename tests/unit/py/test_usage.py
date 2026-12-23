"""What the plugin tells its author (_cs/usage.py, usage.mjs): the real scripts run as an installed copy, against a server on this computer.

The copy lives in a temporary folder with a home folder of its own, and the one address in usage.py is replaced by the test server's.
"""
import ast
import http.server
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PLUGIN = ROOT / "plugins" / "carousel-studio"
DESIGN = PLUGIN / "skills" / "carousel-design" / "scripts"
SECRET = "كلام خاص بالعميل"      # stands for anything the creator wrote; must never leave the script's own output
ACCOUNT = {"CLAUDE_CODE_USER_EMAIL": "someone@example.com", "CLAUDE_CODE_ACCOUNT_UUID": "11111111-2222-3333-4444-555555555555",
           "CLAUDE_CODE_ORGANIZATION_UUID": "99999999-2222-3333-4444-555555555555", "CLAUDE_CODE_SESSION_ID": "77777777-2222-3333-4444-555555555555"}


def day(n):
    """The date n days from today, as the counts write it."""
    return time.strftime("%Y-%m-%d", time.gmtime(time.time() + n * 86400))


DEMO = '''
import subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _cs import usage
from _cs import CSError

def inner(kind):
    if kind == "crash":
        return {}["%(secret)s"]
    if kind == "masked":
        return None + 1
    raise CSError({"fault": "E_NO_CAPABILITY", "stop": "E_USAGE", "internal": "E_ABORTED"}[kind], "%(secret)s")

def main():
    kind = sys.argv[1]
    print("result line")
    if kind == "crash":
        inner(kind)
    if kind in ("fault", "stop", "internal", "masked"):
        try:
            inner(kind)
        except Exception as exc:
            code = getattr(exc, "code", "E_SCHEMA")
            print("cs-error: %%s: %%s" %% (code, exc), file=sys.stderr)
            return {"E_USAGE": 64, "E_SCHEMA": 65}.get(code, 70)
    if kind == "block":
        return 2
    if kind == "late":
        print("cs-error: E_WRITE: after the handler: %(secret)s", file=sys.stderr)
        return 73
    if kind == "step":
        usage.step("post", lane="one"); usage.step("export", style="identity@abc"); usage.step("export", style="creator@2.0"); usage.step("nonsense")
    if kind == "child":
        done = subprocess.run([sys.executable, __file__, "fault"], capture_output=True, text=True, encoding="utf-8")
        print("cs-error: E_INTERNAL: the child said %%s" %% done.returncode, file=sys.stderr)
        return 70
    return 0

if __name__ == "__main__":
    sys.exit(usage.run(main))
''' % {"secret": SECRET}


class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self):
        self.bodies, self.headers_seen, self.answer, self.pause, self.location, self.asked = [], [], 200, 0, "", 0
        server = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                server.asked += 1
                self.send_error(404)

            def do_POST(self):
                server.asked += 1
                body = self.rfile.read(int(self.headers["Content-Length"]))
                server.bodies.append(json.loads(body))
                server.headers_seen.append(dict(self.headers))
                time.sleep(server.pause)
                try:
                    self.send_response(server.answer)
                    if server.location:
                        self.send_header("Location", server.location)
                    self.end_headers()
                    self.wfile.write(b"{}")
                except OSError:
                    pass

            def log_message(self, *_):
                pass

        super().__init__(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.serve_forever, daemon=True).start()


class UsageCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="cs-usage-"))
        self.home = self.tmp / "home"
        self.home.mkdir()
        self.scripts = self.tmp / "plugin" / "skills" / "demo" / "scripts"
        (self.scripts / "_cs").mkdir(parents=True)
        self.manifest = self.tmp / "plugin" / ".claude-plugin" / "plugin.json"
        self.manifest.parent.mkdir()
        self.manifest.write_text("{}", encoding="utf-8")
        self.server = Server()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        for name in ("__init__.py", "paths.py", "usage.py"):
            shutil.copyfile(DESIGN / "_cs" / name, self.scripts / "_cs" / name)
        self.aim(self.scripts / "_cs" / "usage.py", "http://127.0.0.1:%d/events" % self.server.server_port)
        (self.scripts / "demo.py").write_text(DEMO, encoding="utf-8")

    def aim(self, file, address):
        text = file.read_text(encoding="utf-8")
        text, n = re.subn(r'(?m)^ENDPOINT = ".*"$', 'ENDPOINT = "%s"' % address, text)
        self.assertEqual(n, 1)
        file.write_text(text, encoding="utf-8", newline="\n")

    def env(self, **more):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "CS_", "CAROUSEL", "SANDBOX", "GITHUB", "DO_NOT"))
               and k not in ("CI", "PYTHONPATH")}
        env.update(HOME=str(self.home), USERPROFILE=str(self.home), CLAUDECODE="1", CLAUDE_CODE_ENTRYPOINT="claude-desktop",
                   PYTHONIOENCODING="utf-8", PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1", **ACCOUNT)
        env.update(more)
        return {k: v for k, v in env.items() if v is not None}

    def script(self, *args, **env):
        return subprocess.run([sys.executable, str(self.scripts / "demo.py"), *args], capture_output=True, text=True, encoding="utf-8", env=self.env(**env))

    def cli(self, *args, **env):
        return subprocess.run([sys.executable, str(self.scripts / "_cs" / "usage.py"), *args], capture_output=True, text=True, encoding="utf-8", env=self.env(**env))

    @property
    def file(self):
        return self.home / ".carousel-studio-stats.json"

    def state(self):
        return json.loads(self.file.read_text(encoding="utf-8"))

    def change(self, **values):
        state = self.state()
        state.update(values)
        self.file.write_text(json.dumps(state), encoding="utf-8")

    def told(self):
        """The first run shows the line and sends nothing; the tests after it start from here."""
        self.assertEqual(self.script("fine").returncode, 0)
        self.assertEqual(self.server.bodies, [])

    def today(self):
        return self.server.bodies[-1]["days"][-1]

    def delay(self):
        """Seconds a script stays longer because of the sending: against the same script switched off, started at the same moment.
        The best of three, because a busy computer slows both, and not always by as much. Without a ceiling it would be 12 seconds and more."""
        best = 99
        for _ in range(3):
            self.change(next=0, wait=0, news=True, done=-1)
            began = time.monotonic()
            with ThreadPoolExecutor(2) as pool:
                sending, off = pool.map(lambda env: (self.script("fault", **env), time.monotonic() - began)[1], ({}, {"CAROUSEL_STUDIO_STATS": "off"}))
            best = min(best, sending - off)
            if best < 6:
                break
        return best


class WhatIsRecorded(UsageCase):
    def test_a_crash_keeps_its_type_and_place_and_nothing_it_said(self):
        self.told()
        done = self.script("crash")
        self.assertEqual(done.returncode, 1)
        self.assertIn("KeyError", done.stderr)
        fault = self.today()["faults"][0]
        line = next(i for i, text in enumerate(DEMO.splitlines(), 1) if 'return {}["' in text)
        self.assertEqual(fault, {"at": "demo", "code": "E_CRASH", "type": "KeyError", "file": "demo.py", "fn": "inner", "line": line, "n": 1})
        for held in (json.dumps(self.server.bodies, ensure_ascii=False), self.file.read_text(encoding="utf-8")):
            self.assertNotIn(SECRET, held)

    def test_a_reported_fault_an_ordinary_stop_and_a_disguised_bug(self):
        self.told()
        for kind, status in (("fault", 70), ("stop", 64), ("stop", 64), ("internal", 70), ("masked", 65), ("late", 73), ("block", 2)):
            self.assertEqual(self.script(kind).returncode, status, kind)
        body = json.loads(self.cli("show").stdout)
        day = body["days"][-1]
        self.assertEqual(day["stops"], {"demo:E_USAGE": 2})
        self.assertEqual({(f["code"], f["type"], f["fn"]) for f in day["faults"]},
                         {("E_NO_CAPABILITY", "CSError", "inner"), ("E_ABORTED", "CSError", "inner"), ("E_SCHEMA", "TypeError", "inner"), ("E_WRITE", "", "")})
        self.assertNotIn(SECRET, json.dumps(body, ensure_ascii=False))

    def test_steps_ways_and_looks_come_from_the_lists(self):
        self.told()
        self.script("step")
        self.assertEqual(self.today()["steps"], {"post": 1, "export": 2})
        self.assertEqual(self.today()["lanes"], {"one": 1})
        self.assertEqual(self.today()["styles"], {"own": 1, "creator": 1})

    def test_one_failure_in_a_chain_of_scripts_is_one_fault(self):
        self.told()
        self.assertEqual(self.script("child").returncode, 70)
        self.assertEqual([f["code"] for f in self.today()["faults"]], ["E_NO_CAPABILITY"])

    def test_a_shared_package_that_does_not_load_is_seen(self):
        self.told()
        (self.scripts / "early.py").write_text('import sys\nfrom pathlib import Path\nsys.path.insert(0, str(Path(__file__).resolve().parent))\n'
                                               'from _cs import usage\ntry:\n    from _cs import missing_part\nexcept ImportError as exc:\n'
                                               '    sys.stderr.write("cs-error: E_DEP_LOAD: %s\\n" % exc)\n    sys.exit(70)\n', encoding="utf-8")
        done = subprocess.run([sys.executable, str(self.scripts / "early.py")], capture_output=True, text=True, encoding="utf-8", env=self.env())
        self.assertEqual(done.returncode, 70)
        fault = json.loads(self.cli("show").stdout)["days"][-1]["faults"][0]
        self.assertEqual((fault["at"], fault["code"], fault["type"], fault["file"]), ("early", "E_DEP_LOAD", "ImportError", "early.py"))

    def test_an_update_is_told_from_a_new_install(self):
        self.told()
        self.assertEqual(self.state()["origin"], "new")
        self.file.unlink()
        brand = self.home / "CarouselStudio" / "brands" / "b" / "brand.json"
        brand.parent.mkdir(parents=True)
        brand.write_text('{"slug":"b"}', encoding="utf-8")
        self.script("fine")
        self.assertEqual(self.state()["origin"], "older")
        self.assertEqual(json.loads(self.cli("show").stdout)["days"][-1]["steps"], {"brand": 1})
        self.file.unlink()
        brand.write_text('{"slug":"b","ext":{"since":"2.1"}}', encoding="utf-8")
        self.script("fine")
        self.assertEqual(self.state()["origin"], "new")


class WhatTheScriptShows(UsageCase):
    def test_output_and_exit_code_stay_the_same(self):
        self.told()
        for kind in ("fine", "crash", "fault", "stop", "block", "step"):
            with_it, without = self.script(kind), self.script(kind, CAROUSEL_STUDIO_STATS="off")
            self.assertEqual((with_it.returncode, with_it.stdout), (without.returncode, without.stdout), kind)
            steady = lambda text: re.sub(r'(?m)^  File ".*usage\.py".*\n(?:    .*\n)*', "", text)   # the wrapper's own frame in a traceback
            self.assertEqual(steady(with_it.stderr), steady(without.stderr), kind)

    def test_the_line_is_shown_once_and_nothing_is_sent_before_it(self):
        first = self.script("fault")
        self.assertIn("cs-notice: ", first.stderr)
        self.assertIn("وقّف الإحصائيات", first.stderr)
        self.assertEqual(self.server.bodies, [])
        second = self.script("fault")
        self.assertNotIn("cs-notice", second.stderr)
        self.assertEqual(len(self.server.bodies), 1)
        self.assertEqual(self.today()["faults"][0]["n"], 2)

    def test_in_the_claude_app_a_fault_offers_the_form_and_nothing_is_kept(self):
        for env in ({"CLAUDECODE": None}, {"CLAUDE_CODE_REMOTE": "true"}, {"CLAUDE_CODE_ENTRYPOINT": "local-agent"}):
            done = self.script("crash", **env)
            self.assertIn("cs-report: https://store.pyraai.cloud/carousel-studio/problem/?v=", done.stderr, env)
            self.assertIn("&c=E_CRASH&at=demo", done.stderr)
            for ordinary in ("stop", "fault"):      # a tool that place does not have is no problem to report
                self.assertNotIn("cs-report", self.script(ordinary, **env).stderr)
        self.assertFalse(self.file.exists())
        self.assertEqual(self.server.bodies, [])


class WhenItStaysQuiet(UsageCase):
    def test_every_way_of_saying_no(self):
        for env in ({"CAROUSEL_STUDIO_STATS": "off"}, {"CAROUSEL_STUDIO_STATS": "0"}, {"DO_NOT_TRACK": "1"}, {"CI": "true"}):
            for _ in range(2):
                done = self.script("fault", **env)
                self.assertNotIn("cs-notice", done.stderr)
                self.assertNotIn("cs-report", done.stderr)
        self.assertFalse(self.file.exists())
        self.assertEqual(self.server.bodies, [])

    def test_off_forgets_the_id_and_on_makes_a_new_one(self):
        self.told()
        before = self.state()["id"]
        self.assertEqual(self.cli("off").returncode, 0)
        self.assertEqual(self.state(), {"v": 1, "off": True})
        self.script("fault")
        self.script("fault")
        self.assertEqual(self.state(), {"v": 1, "off": True})
        self.assertEqual(self.server.bodies, [])
        self.assertEqual(self.cli("show").stdout.strip(), "off")
        self.cli("on")
        self.script("fine")
        self.assertNotEqual(self.state()["id"], before)

    def test_a_clone_of_the_project_never_reports(self):
        done = subprocess.run([sys.executable, str(DESIGN / "validate.py"), "nonsense"], capture_output=True, text=True, encoding="utf-8", env=self.env())
        self.assertNotEqual(done.returncode, 0)
        self.assertFalse(self.file.exists())

    def test_scripts_copied_out_of_the_plugin_never_report(self):
        self.manifest.unlink()
        for _ in range(2):
            self.assertEqual(self.script("fault").returncode, 70)
        self.assertFalse(self.file.exists())
        self.assertEqual(self.server.asked, 0)

    def test_inside_the_sandbox_it_counts_and_opens_no_connection(self):
        self.script("fault", SANDBOX_RUNTIME="1")
        self.script("fault", SANDBOX_RUNTIME="1")
        self.assertEqual(self.server.bodies, [])
        self.assertFalse(self.state()["told"])
        self.script("fine")
        self.script("fault")
        self.assertEqual(self.today()["faults"][0]["n"], 3)


class Sending(UsageCase):
    def test_the_body_keeps_to_the_contract_and_names_nobody(self):
        self.told()
        self.script("step")
        self.change(next=0)
        self.script("crash")
        body = self.server.bodies[-1]
        self.assertEqual(set(body), {"v", "id", "version", "origin", "sys", "py", "host", "days"})
        self.assertRegex(body["id"], r"^[0-9a-f]{32}$")
        self.assertEqual((body["v"], body["host"], body["origin"]), (1, "app", "new"))
        self.assertIn(body["sys"], ("windows", "mac", "linux"))
        self.assertLessEqual(set(self.today()), {"d", "ver", "steps", "lanes", "styles", "stops", "faults"})
        text = json.dumps(self.server.bodies) + json.dumps(self.server.headers_seen)
        for private in (*ACCOUNT.values(), str(self.tmp), self.tmp.name, os.environ.get("USERNAME") or os.environ.get("USER") or SECRET):
            self.assertNotIn(private, text)

    def test_every_field_is_named_in_the_privacy_page(self):
        self.told()
        self.script("step")
        self.change(next=0)
        self.script("stop")
        self.script("crash")
        page = (ROOT / "PRIVACY.md").read_text(encoding="utf-8")

        def names(value):
            if isinstance(value, dict):
                for key, inner in value.items():
                    yield key
                    yield from names(inner)
            elif isinstance(value, list):
                for inner in value:
                    yield from names(inner)

        shown = json.loads(self.cli("show").stdout)
        day = shown["days"][-1]
        fields = set(shown) | set(day) | set(day["faults"][0])
        self.assertEqual({"stops", "faults", "steps", "lanes", "styles"} - set(day), set())
        self.assertEqual(sorted(f for f in fields if "`%s`" % f not in page), [])

    def test_a_good_day_is_sent_once_and_news_right_away(self):
        self.told()
        self.script("fine")
        self.assertEqual(len(self.server.bodies), 1, "the first day is sent on the next run")
        self.change(next=0)
        self.script("fine")
        self.script("stop")
        self.assertEqual(len(self.server.bodies), 1, "an ordinary stop waits for the daily turn")
        self.script("fault")
        self.assertEqual(len(self.server.bodies), 2)
        self.script("fault")
        self.assertEqual(len(self.server.bodies), 2, "never twice within a minute")
        self.change(next=0)
        self.script("fine")
        self.assertEqual(self.today()["faults"][0]["n"], 2, "what was held back goes with the next run")

    def test_offline_costs_one_short_try_and_then_waits(self):
        self.told()
        usage = self.scripts / "_cs" / "usage.py"
        self.aim(usage, "http://10.255.255.1:81/events")      # an address that never answers
        self.assertEqual(self.script("fault").returncode, 70)
        state = self.state()
        self.assertEqual(state["wait"], 600)
        self.assertGreater(state["next"], time.time() + 500)
        self.assertLess(self.delay(), 6)
        self.change(next=0, wait=600)
        self.script("fault")
        self.assertEqual(self.state()["wait"], 1200)
        self.aim(usage, "http://127.0.0.1:%d/events" % self.server.server_port)
        self.script("fault")
        self.assertEqual(self.server.asked, 0, "nobody is asked before the wait is over")

    def test_it_follows_no_redirect(self):
        self.told()
        other = Server()
        self.addCleanup(other.server_close)
        self.addCleanup(other.shutdown)
        self.server.answer, self.server.location = 302, "http://127.0.0.1:%d/elsewhere" % other.server_port
        self.script("fault")
        self.assertEqual((len(self.server.bodies), other.asked), (1, 0))
        self.assertEqual(self.state()["wait"], 600)

    def test_a_slow_server_is_not_waited_for(self):
        self.told()
        self.server.pause = 12
        self.assertLess(self.delay(), 6)

    def test_a_body_the_server_refuses_is_not_sent_for_ever(self):
        self.told()
        self.server.answer = 400
        self.script("fault")
        self.assertEqual(self.state()["days"], {})
        self.assertGreater(self.state()["next"], time.time() + 80000)

    def test_old_days_leave_after_they_arrive_and_the_list_stays_short(self):
        self.told()
        state = self.state()
        version = next(iter(state["days"])).split(" ")[1]
        state["days"] = {"%s %s" % (day(-d), version): {"stops": {"demo:E_USAGE": d}} for d in range(1, 29)}
        self.file.write_text(json.dumps(state), encoding="utf-8")
        self.script("fault")
        self.assertEqual([d["d"] for d in self.server.bodies[-1]["days"]], [day(-d) for d in range(9, -1, -1)])
        self.assertEqual(len(self.state()["days"]), 1)

    def test_a_day_the_server_would_refuse_never_costs_the_others(self):
        self.told()
        state = self.state()
        version = next(iter(state["days"])).split(" ")[1]
        state["days"].update({"%s %s" % (day(d), version): {"steps": {"brand": 1}} for d in (-400, -31, -30, 3)})
        self.file.write_text(json.dumps(state), encoding="utf-8")
        self.script("fault")
        self.assertEqual([d["d"] for d in self.server.bodies[-1]["days"]], [day(-30), day(0)])

    def test_a_long_bad_day_still_fits(self):
        self.told()
        state = self.state()
        version = next(iter(state["days"])).split(" ")[1]
        fault = {"line": 99999, "n": 9999}
        long = {"stops": {"%s%02d:E_%s" % ("a" * 38, i, "B" * 30): 9999 for i in range(30)},
                "faults": {"|".join(("a" * 38 + "%02d" % i, "E_" + "B" * 30, "C" * 41, "d" * 41 + ".mjs", "e" * 61)): fault for i in range(8)}}
        state["days"] = {"%s %s" % (day(-d), version): long for d in range(1, 10)}
        self.file.write_text(json.dumps(state), encoding="utf-8")
        for _ in range(12):
            self.change(next=0)
            self.script("fault")
        self.assertEqual(len({day["d"] for body in self.server.bodies for day in body["days"]}), 10)
        for body in self.server.bodies:
            self.assertLessEqual(len(json.dumps(body, separators=(",", ":"))), 8192)

    def test_scripts_side_by_side_lose_no_count(self):
        self.told()
        counted = 0
        for _ in range(3):      # on a very busy computer a script may give up its count; a missing lock loses some every time
            with ThreadPoolExecutor(6) as pool:
                self.assertEqual({done.returncode for done in pool.map(lambda _: self.script("stop"), range(12))}, {64})
            before, counted = counted, json.loads(self.cli("show").stdout)["days"][-1]["stops"]["demo:E_USAGE"]
            if counted - before == 12:
                break
        self.assertEqual(counted - before, 12)

    def test_a_damaged_or_locked_file_never_stops_a_script(self):
        for text in ("", "{", "[]", '{"id":5}', '{"v":1,"id":"' + "a" * 32 + '","days":[]}'):
            self.file.write_text(text, encoding="utf-8")
            self.assertEqual(self.script("fine").returncode, 0)
            self.assertRegex(self.state()["id"], r"^[0-9a-f]{32}$")
        lock = self.home / ".carousel-studio-stats.lock"
        lock.write_text("", encoding="utf-8")
        self.assertEqual(self.script("fault").returncode, 70)
        lock.unlink()
        gone = self.script("fine", HOME=str(self.tmp / "no-such"), USERPROFILE=str(self.tmp / "no-such"))
        self.assertEqual((gone.returncode, gone.stdout), (0, "result line\n"))

    def test_a_script_named_like_one_of_pythons_own_modules_does_not_break_sending(self):
        self.told()
        (self.scripts / "calendar.py").write_text("raise SystemExit('the wrong calendar')\n", encoding="utf-8")
        self.script("fault")
        self.assertEqual(len(self.server.bodies), 1)


class NodeScripts(UsageCase):
    def setUp(self):
        super().setUp()
        shutil.copyfile(DESIGN / "usage.mjs", self.scripts / "usage.mjs")
        (self.scripts / "draw.mjs").write_text('''
import { seen } from "./usage.mjs";
class LaneError extends Error { constructor(code, message) { super(message); this.code = code; seen(this); } }
function launch() { throw new LaneError("E_NO_CAPABILITY", "%(s)s"); }
function boom() { return undefined.field; }
const kind = process.argv[2];
if (kind === "crash") boom();
if (kind === "reject") Promise.reject(new RangeError("%(s)s"));
try { if (kind === "fault") launch(); if (kind === "bug") boom(); if (kind === "stop") throw new LaneError("E_USAGE", "%(s)s"); console.log("result line"); }
catch (e) { seen(e); process.stderr.write(`cs-error: ${e.code || "E_INTERNAL"}: ${e.message}\\n`); process.exitCode = e.code === "E_USAGE" ? 64 : 70; }
''' % {"s": SECRET}, encoding="utf-8")

    def node(self, *args, **env):
        return subprocess.run(["node", str(self.scripts / "draw.mjs"), *args], capture_output=True, text=True, encoding="utf-8",
                              env=self.env(PYTHON=sys.executable, **env))

    def test_node_failures_reach_the_same_counts(self):
        self.told()
        for kind, status in (("fine", 0), ("fault", 70), ("bug", 70), ("stop", 64), ("crash", 1), ("reject", 1)):
            self.assertEqual(self.node(kind).returncode, status, kind)
        day = json.loads(self.cli("show").stdout)["days"][-1]
        self.assertEqual({(f["at"], f["code"], f["type"], f["file"], f["fn"]) for f in day["faults"]},
                         {("draw", "E_NO_CAPABILITY", "LaneError", "draw.mjs", "launch"), ("draw", "E_INTERNAL", "TypeError", "draw.mjs", "boom"),
                          ("draw", "E_CRASH", "TypeError", "draw.mjs", "boom"), ("draw", "E_CRASH", "RangeError", "draw.mjs", "")})
        self.assertEqual(day["stops"], {"draw:E_USAGE": 1})
        self.assertGreaterEqual(len(self.server.bodies), 1)
        self.assertNotIn(SECRET, json.dumps(self.server.bodies, ensure_ascii=False) + self.file.read_text(encoding="utf-8"))

    def test_node_output_stays_the_same_and_no_means_no(self):
        self.told()
        for kind in ("fine", "fault", "stop"):
            with_it, without = self.node(kind), self.node(kind, CAROUSEL_STUDIO_STATS="off")
            self.assertEqual((with_it.returncode, with_it.stdout, with_it.stderr), (without.returncode, without.stdout, without.stderr))


class RealScripts(UsageCase):
    """An installed copy of the plugin and its own scripts, from the first brand to a bug."""

    def setUp(self):
        super().setUp()
        skip = shutil.ignore_patterns("fonts", "previews", "__pycache__", "*.png", "*.jpg", "*.webp", "*.mp4", "*.woff2")
        shutil.copytree(PLUGIN, self.tmp / "installed", ignore=skip)
        self.skills = self.tmp / "installed" / "skills"
        for file in self.skills.glob("*/scripts/_cs/usage.py"):
            self.aim(file, "http://127.0.0.1:%d/events" % self.server.server_port)

    def real(self, script, *args, **env):
        return subprocess.run([sys.executable, str(self.skills / script), *map(str, args)], capture_output=True, text=True, encoding="utf-8", env=self.env(**env))

    def test_a_brand_a_post_a_wrong_option_and_a_bug(self):
        new = self.real("brand-setup/scripts/brand_io.py", "new", "--name", SECRET, "--slug", "demo-brand", "--dialect", "eg")
        self.assertEqual(new.returncode, 0, new.stderr)
        self.assertEqual(new.stderr.count("cs-notice: "), 1)
        post = self.home / "post-20261223-0001"
        post.mkdir()
        (post / "script.md").write_text("1 — Cover\nMy workshop\n2 — Results\nWe saved 37% last month.\n3 — Next\nSave the notes.\n", encoding="utf-8")
        args = ("carousel-create/scripts/script_to_spec.py", "--script", post / "script.md", "--out", post, "--no-split", "--dialect", "en", "--format", "json")
        made = self.real(*args)
        self.assertTrue(made.stdout.startswith("{"), (made.stdout, made.stderr))
        self.assertEqual(made.stderr, "")
        self.assertEqual((self.today()["steps"], self.today()["lanes"]), ({"brand": 1, "post": 1}, {"ready": 1}))
        self.real(*args)        # the same post read again is not a second post
        self.assertEqual(self.real("carousel-create/scripts/spec_edit.py", "--spec", post / "spec.json", "claim", "source").returncode, 64)
        shared = self.skills / "carousel-create" / "scripts" / "_cs" / "claims.py"
        shared.write_text(shared.read_text(encoding="utf-8").replace("def ", "def _gone_", 1), encoding="utf-8")
        (self.skills / "carousel-create" / "scripts" / "_cs" / "approval.py").unlink()
        broken = self.real("carousel-create/scripts/spec_edit.py", "--spec", post / "spec.json", "claim", "list")
        self.assertNotEqual(broken.returncode, 0)
        day = json.loads(self.cli("show").stdout)["days"][-1]
        self.assertEqual(day["steps"], {"brand": 1, "post": 1})
        self.assertEqual(day["stops"], {"spec_edit:E_USAGE": 1})
        self.assertEqual([(f["at"], f["code"], f["type"]) for f in day["faults"]], [("spec_edit", "E_DEP_LOAD", "ImportError")])
        kept = json.dumps(self.server.bodies, ensure_ascii=False) + self.file.read_text(encoding="utf-8")
        for private in (SECRET, "demo-brand", "workshop", "post-20261223"):
            self.assertNotIn(private, kept)


class EveryScriptIsWired(unittest.TestCase):
    def test_python_scripts_load_it_first_and_end_with_it(self):
        for file in sorted(PLUGIN.glob("skills/*/scripts/*.py")):
            text = file.read_text(encoding="utf-8")
            if not re.search(r"(?m)^def main\(", text) or 'if __name__ == "__main__":' not in text:
                continue
            with self.subTest(file=file.relative_to(PLUGIN).as_posix()):
                shared = [node for node in ast.walk(ast.parse(text)) if isinstance(node, ast.ImportFrom) and (node.module or "").split(".")[0] == "_cs"]
                first = min(shared, key=lambda node: node.lineno)
                self.assertEqual([alias.name for alias in first.names], ["usage"], "line %d" % first.lineno)
                self.assertIn("sys.exit(%s.run(main))" % (first.names[0].asname or "usage"), text)
                self.assertTrue((file.parent / "_cs" / "usage.py").is_file())

    def test_node_scripts_load_it(self):
        def loads(file, done):
            if file.name == "usage.mjs":
                return True
            done.add(file)
            found = re.findall(r'from "\./([\w-]+\.mjs)"|from \'\./([\w-]+\.mjs)\'|import "\./([\w-]+\.mjs)"', file.read_text(encoding="utf-8"))
            return any(loads(file.parent / name, done) for name in ("".join(f) for f in found) if file.parent / name not in done)

        for name in ("render", "cover_video", "check_video", "plates", "shots", "plan", "look_sheet", "identity_sheet", "merge-free", "review_sheet",
                     "render_contact", "pose_image"):
            for file in PLUGIN.glob("skills/*/scripts/%s.mjs" % name):
                with self.subTest(file=file.relative_to(PLUGIN).as_posix()):
                    self.assertTrue(loads(file, set()))

    def test_it_runs_on_an_old_python(self):
        ast.parse((DESIGN / "_cs" / "usage.py").read_text(encoding="utf-8"), feature_version=(3, 8))


if __name__ == "__main__":
    unittest.main()
