#!/usr/bin/env python3
"""The kit you can trust and publish with one word: export one kit per revision, check its own files, write the final alt text,
prepare the publish/ handoff, show the pre-publish card, record the post after publishing.

  publish_kit.py export  --post DIR --brand FILE [--video internal|hyperframes|none] [--variants 3x4,4x5] [--formats png,jpeg,pdf,zip,qa] [--contact-sheet]
  publish_kit.py seal    --post DIR --brand FILE --from DIR [--render-json FILE]     (a kit exported elsewhere)
  publish_kit.py status  --post DIR [--brand FILE]
  publish_kit.py alt-brief --post DIR | alt --post DIR --file alt.json
  publish_kit.py handoff --post DIR --brand FILE [--first-comment TEXT] [--at ISO --timezone ZONE]
  publish_kit.py card    --post DIR --brand FILE [--dialect eg|gulf|levant|msa-white|en] [--for-approval | --same CODE] [--again]
  publish_kit.py after   --post DIR --brand FILE --url ADDRESS --date YYYY-MM-DD [--live FILE]
  publish_kit.py route   --brand FILE (--show | --clear | --set --kind manual|tool|browser [--tool NAME] [--profile NAME] [--platforms instagram] [--staging yes|no] [--never TEXT]...)
  publish_kit.py route-question [--dialect D] | validate-handoff --post DIR

Nothing here publishes or contacts a publishing tool. It prepares files and words, and refuses when something
the creator would rely on is out of date. Exit: 0 fine, 1 the kit still needs its alt text, 2 refused or not ready, 64 usage, 65 bad data,
66 missing input, 70 internal or missing tool, 73 cannot write. Errors go to stderr as `cs-error: <code>: <message>`.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from _cs import usage  # noqa: E402  first: it also sees a failure to load the rest
from _cs import CSError, paths, publish, publish_after, publish_card, route as routes, schema  # noqa: E402

EXIT = {"ok": 0, "fix": 1, "block": 2, "usage": 64, "data": 65, "noinput": 66, "internal": 70, "nowrite": 73}


def fail(code, message, exit_code):
    sys.stderr.write("cs-error: %s: %s\n" % (code, message))
    return exit_code


def load(path, what):
    try:
        return paths.read_json(path)
    except OSError:
        raise CSError("E_USAGE", "%s not found: %s" % (what, path), {"exit": EXIT["noinput"]})
    except ValueError as exc:
        raise CSError("E_SCHEMA", "%s is not valid JSON (%s)" % (what, exc), {"exit": EXIT["data"]})


def build_parser():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=("export", "seal", "status", "alt-brief", "alt", "handoff", "card", "after", "route", "route-question", "validate-handoff"))
    p.add_argument("--post", help="the post's folder (holds spec.json)")
    p.add_argument("--spec", help="the spec (default: <post>/spec.json)")
    p.add_argument("--brand", help="the brand's brand.json")
    p.add_argument("--dialect", choices=publish.DIALECTS, help="the creator's dialect (default: the brand's app dialect, then the post's)")
    p.add_argument("--format", choices=("text", "json"), default="text")
    p.add_argument("--video", choices=("internal", "hyperframes", "none"), default="internal")
    p.add_argument("--variants", default="3x4,4x5")
    p.add_argument("--formats", default=",".join(publish.DEFAULT_FORMATS))
    p.add_argument("--contact-sheet", action="store_true")
    p.add_argument("--timeout", default="600", help="export: time limit in whole seconds (default: 600)")
    p.add_argument("--from", dest="source", help="seal: a folder an export already wrote")
    p.add_argument("--render-json", help="seal: the summary render.mjs printed, to know which files the export wrote")
    p.add_argument("--confirm", action="append", default=[], metavar="SLIDE", help="alt: reuse a reviewed description, e.g. --confirm s03 (repeatable)")
    p.add_argument("--file", help="alt: a JSON file like " + publish.ALT_INPUT_EXAMPLE)
    p.add_argument("--first-comment", help="handoff: the first comment, if the creator wants one")
    p.add_argument("--at", help="handoff: a scheduled time with its offset, 2026-12-06T20:30:00+02:00")
    p.add_argument("--timezone", help="handoff: the time zone's name, Africa/Cairo")
    p.add_argument("--platform", action="append", help="handoff: a platform the creator named (browser defaults to Instagram, other routes use the saved platforms)")
    p.add_argument("--url", help="after: the live post's address")
    p.add_argument("--date", help="after: the day it went live, YYYY-MM-DD")
    p.add_argument("--show", action="store_true", help="route: print the saved route")
    p.add_argument("--clear", action="store_true", help="route: forget the saved route")
    p.add_argument("--set", action="store_true", help="route: save a route")
    p.add_argument("--again", action="store_true", help="card: only after the creator explicitly requests a second copy")
    card = p.add_mutually_exclusive_group()
    card.add_argument("--for-approval", action="store_true", help="card: prepare the delivery card before approval")
    card.add_argument("--same", metavar="CODE", help="card: verify the exact delivery card after approval")
    p.add_argument("--kind", choices=routes.KINDS, help="route: by hand, through a publishing service or from the creator's browser")
    p.add_argument("--tool", help="route: the tool's name, as the creator calls it")
    p.add_argument("--profile", help="route: for browser, the account name shown on the platform, with or without @. For a service, the exact listed profile")
    p.add_argument("--platforms", help="route: comma separated, Instagram only unless the creator named others")
    p.add_argument("--staging", choices=("yes", "no"), help="route: prepare a draft first, not live")
    p.add_argument("--never", action="append", help="route: something the assistant must never do (repeat, at most five)")
    p.add_argument("--live", help="after: JSON of what the tool or the creator showed: {count, kinds: [image|video...], caption}")
    return p


def out(args, data, text):
    if args.format == "json":
        sys.stdout.write(json.dumps(data, ensure_ascii=False) + "\n")
    else:
        sys.stdout.write(text.rstrip("\n") + "\n")


STATE_EXIT = {"current": EXIT["ok"], "pending": EXIT["fix"], "red": EXIT["block"], "stale": EXIT["block"], "missing": EXIT["block"]}


def exported(spec, state):
    """The kit is on disk and nothing in it stops the post: the creator got as far as an export."""
    if state["state"] in ("current", "pending"):
        usage.step("export", style=(spec.get("style") or {}).get("presetId") or "own")


def report_state(args, state, spec, brand, dialect, extra=None):
    manifest = state.get("manifest") or {}
    if state["state"] == "missing":
        line = publish.say("verdict", "missing", dialect)
    else:
        line = publish.verdict_line(manifest, dialect, spec, state["state"])
    step = {"missing": "publish_kit.py export", "stale": "publish_kit.py export", "pending": "publish_kit.py alt-brief, write the alt text from the exported slides, then publish_kit.py alt",
            "red": "fix what the manifest lists (kit/kit-manifest.json), then publish_kit.py export", "current": "publish_kit.py handoff, then publish_kit.py card --for-approval (the plain card once both approvals are recorded)"}[state["state"]]
    data = {"state": state["state"], "verdict": line, "assistantStep": step, "revision": manifest.get("revision"), "fingerprints": manifest.get("fingerprints"),
            "reasons": [{"id": c["id"], "params": c.get("params", {}), "message": publish.explain(c, dialect, spec)} for c in state.get("reasons", [])], **(extra or {})}
    notes = data.pop("notes", [])
    if state["state"] == "pending":
        _, _, needed = publish.review_alt(spec, manifest, publish.prior_alt(args.post, spec))
        data["needsAlt"] = needed
        if needed:
            numbers = [publish._num(i, spec) for i, s in enumerate(spec["slides"], 1) if s["id"] in needed]
            line += " " + publish.say("verdict", "reviewSlides", dialect, slides=(", " if dialect == "en" else "، ").join(numbers))
            data["verdict"] = line
    out(args, data, "\n".join([line] + notes + ["assistant: " + step]))
    return STATE_EXIT[state["state"]]


def free_memory():
    """Bytes of memory free now, or None where this computer does not say."""
    try:
        if os.name == "nt":
            import ctypes

            names = ("total", "free", "pageTotal", "pageFree", "virtualTotal", "virtualFree", "extended")
            status = type("Status", (ctypes.Structure,), {"_fields_": [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in names]})()
            status.length = ctypes.sizeof(status)
            return status.free if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)) else None
        found = re.search(r"(?m)^MemAvailable:\s+(\d+) kB", Path("/proc/meminfo").read_text(encoding="ascii", errors="replace"))
        return int(found[1]) * 1024 if found else None
    except (OSError, AttributeError):
        return None


def seats():
    """How many exports this computer runs at once: each one drives a browser of its own."""
    most, free = max(1, min(3, (os.cpu_count() or 2) // 2)), free_memory()
    return min(most, 2) if free is not None and free < 4 * 1024 ** 3 else most


@contextlib.contextmanager
def one_of(names, wait):
    """Holds the first of these locks that nobody else holds and yields True, or False when none came free within ``wait`` seconds. The system frees the
    lock of a command that died. Without a temporary folder to write in there is nothing to queue with: True."""
    folder, until, held, free = Path(tempfile.gettempdir()) / "carousel-studio-exports", time.monotonic() + wait, None, True
    try:
        folder.mkdir(exist_ok=True)
        while held is None:
            for name in names:
                handle = (folder / (name + ".lock")).open("a+b")
                try:
                    paths._try_os_lock(handle)
                    held = handle
                    break
                except OSError:
                    handle.close()
            else:
                if time.monotonic() >= until:
                    free = False
                    break
                time.sleep(0.2)
    except OSError:
        pass
    try:
        yield free
    finally:
        if held is not None:
            held.close()    # releases it


def seat(wait, limit=None):
    """One of those places, for a week of posts exported side by side. After ``wait`` seconds the export goes on without one."""
    return one_of([str(n) for n in range(limit or seats())], wait)


@contextlib.contextmanager
def alone(post, wait):
    """The post's kit for one command at a time. A command that was given up on often goes on in the background, and both would write one folder."""
    name = hashlib.sha256(os.path.normcase(os.path.realpath(post)).encode("utf-8")).hexdigest()[:16]
    with one_of(["post-" + name], wait) as free:
        if not free:
            raise CSError("E_CONFLICT", "this post is still being exported by an earlier command; wait for that one to end, then export again", {"exit": EXIT["block"]})
        yield


def run_render(args, post, spec_file, brand_file, staging):
    render = HERE / "render.mjs"
    if not render.is_file() or not shutil.which("node"):
        raise CSError("E_NO_CAPABILITY", "Node.js 22 or newer and render.mjs are needed to export the kit", {"exit": EXIT["internal"]})
    cmd = ["node", str(render), "--spec", str(spec_file), "--out", str(staging), "--formats", args.formats, "--variants", args.variants,
           "--video", args.video, "--format", "json", "--timeout", str(args.timeout * 1000)]
    if brand_file:
        cmd += ["--brand", str(brand_file)]
    if args.contact_sheet:
        cmd.append("--contact-sheet")
    done = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    lines = [l for l in done.stdout.splitlines() if l.strip().startswith("{")]
    try:
        summary = json.loads(lines[-1])
    except (IndexError, ValueError):
        said = re.findall(r"(?m)^cs-error: (E_[A-Z0-9_]+): (.+)$", done.stderr)     # not simply the last line: Node adds warnings of its own
        code, why = said[-1] if said else ("E_INTERNAL", "the export did not finish: " + (done.stderr.strip().splitlines() or ["no output"])[-1])
        raise CSError(code, why, {"exit": done.returncode if done.returncode in (64, 65, 66, 73) else EXIT["internal"]})
    return summary


def resolve_brand(args, spec, post):
    """The brand file: the one passed, else the post's own brand found in the workspace by its slug, else a refusal that says what to pass.
    Every step checks the brand's look, so there is no way to run one without it."""
    if args.brand:
        return Path(args.brand).resolve()
    ref = spec.get("brand") or {}
    if not isinstance(ref, dict):
        raise CSError("E_SCHEMA", "spec.brand must be an object with the brand slug")
    slug = ref.get("slug")
    roots = [paths.workspace_dir()] + ([post.parent.parent.parent] if post.parent.parent.name == "brands" or post.parent.name == "posts" else [])
    for root in roots:
        found = Path(root) / "brands" / str(slug) / "brand.json"
        if slug and found.is_file():
            return found.resolve()
    raise CSError("E_USAGE", publish.NEED_BRAND, {"exit": EXIT["usage"]})


def run_route(args):
    """Saves, shows or clears the creator's route in the brand's ext space. A route is a preference and holds no secret."""
    if not args.brand:
        raise CSError("E_USAGE", "route needs --brand <brand.json>", {"exit": EXIT["usage"]})
    brand_file = Path(args.brand).resolve()
    with paths.brand_lock(brand_file):   # read and written inside the brand's one lock
        return _route_locked(args, brand_file)


def _route_locked(args, brand_file):
    brand = load(brand_file, "the brand")
    dialect = publish.dialect_of(None, brand, args.dialect)
    if args.show or not (args.set or args.clear):
        route = routes.read(brand, checked=True)
        out(args, {"route": route}, json.dumps(route, ensure_ascii=False) if route else publish.say("labels", "none", dialect))
        return EXIT["ok"]
    if args.clear:
        routes.apply(brand, None)
        message = publish.say("route", "cleared", dialect)
    else:
        if not args.kind:
            raise CSError("E_USAGE", "--set needs --kind manual, tool or browser", {"exit": EXIT["usage"]})
        route = routes.build(args.kind, args.tool, args.profile, [p for p in (args.platforms or "").split(",") if p.strip()] or None,
                             None if args.staging is None else args.staging == "yes", args.never, publish.now_iso())
        routes.apply(brand, route)
        message = publish.say("route", "saved", dialect, route=publish.route_line(route, dialect))
    brand["updatedAt"] = publish.now_iso()
    problems = schema.validate_named("brand", brand)
    if problems:
        raise CSError("E_SCHEMA", "the brand would no longer match its schema: %s" % problems[0]["message"], {"exit": EXIT["data"]})
    paths.write_json(brand_file, brand)
    out(args, {"ok": True, "route": routes.read(brand), "message": message}, message)
    return EXIT["ok"]


def main(argv=None):
    paths.ensure_utf8_stdio()
    args = build_parser().parse_args(argv)
    dialect = args.dialect or "eg"
    discard_card = None
    guard = contextlib.ExitStack()   # the post's one lock for the commands that write its files (the export's render holds it itself)
    try:
        # Node's timer takes a signed 32-bit delay in milliseconds.
        try:
            args.timeout = int(args.timeout)
            if not 1 <= args.timeout <= 2_147_483:
                raise ValueError
        except ValueError:
            raise CSError("E_USAGE", "--timeout must be a whole number of seconds from 1 to 2147483") from None
        if (args.for_approval or args.again or args.same is not None) and args.command != "card":
            raise CSError("E_USAGE", "--for-approval, --again and --same belong to card")
        if args.command == "route-question":
            out(args, {"question": publish.say("route", "question", dialect)}, publish.say("route", "question", dialect))
            return EXIT["ok"]
        if args.command == "route":
            return run_route(args)
        if not args.post:
            raise CSError("E_USAGE", "--post is required", {"exit": EXIT["usage"]})
        post = Path(args.post).resolve()
        spec_file = Path(args.spec).resolve() if args.spec else post / "spec.json"
        paths.refuse_foreign_link(Path(args.spec) if args.spec else post / "spec.json", "the spec")
        if args.command in ("export", "seal"):
            guard.enter_context(alone(post, args.timeout))
        if args.command in ("seal", "alt", "handoff", "after", "card"):
            guard.enter_context(paths.post_lock(spec_file, wait=3.0))
        if args.command == "card" and (args.for_approval or args.same is not None):
            discard_card = publish.card_file(post)
        spec = load(spec_file, "the spec")
        if not isinstance(spec, dict):
            raise CSError("E_SCHEMA", "the spec must be a JSON object")
        if args.command == "validate-handoff":
            problems = schema.validate_named("handoff", load(post / publish.PUBLISH / publish.HANDOFF, "the handoff"))
            out(args, {"ok": not problems, "errors": problems}, "OK" if not problems else chr(10).join("%s %s" % (e["path"], e["message"]) for e in problems))
            return EXIT["ok"] if not problems else EXIT["data"]
        brand_file = resolve_brand(args, spec, post)
        brand = load(brand_file, "the brand")
        if not isinstance(brand, dict):
            raise CSError("E_SCHEMA", "the brand must be a JSON object")
        if args.command == "alt-brief":
            brief = publish.alt_brief(post, spec, brand)
            out(args, brief, json.dumps(brief, ensure_ascii=False, indent=2))
            return EXIT["ok"]
        dialect = publish.dialect_of(spec, brand, args.dialect)
        if publish.still_cover(spec, brand):
            args.video = "none"
        variants = [v.strip() for v in args.variants.split(",") if v.strip()]
        if args.command == "export":
            if any(v not in ("3x4", "4x5") for v in variants) or not variants:
                raise CSError("E_USAGE", "--variants takes 3x4 and/or 4x5", {"exit": EXIT["usage"]})
            before = publish.fingerprints(spec, brand, post)
            staging = post / publish.STAGING
            shutil.rmtree(staging, ignore_errors=True)
            with seat(args.timeout):
                summary = run_render(args, post, spec_file, brand_file, staging)
            written = [f["path"] for f in summary.get("files", [])]
            if not staging.is_dir() or not written:
                raise CSError("E_INTERNAL", "the export wrote nothing", {"exit": EXIT["internal"]})
            spec_after = load(spec_file, "the spec")
            if publish.fingerprints(spec_after, brand, post) != before:
                shutil.rmtree(staging, ignore_errors=True)
                raise CSError("E_CONFLICT", "the post changed while it was being exported; export it again", {"exit": EXIT["block"]})
            video = bool((summary.get("video") or {}).get("requested")) if isinstance(summary.get("video"), dict) else publish.expects_video(spec, args.video)
            with paths.post_lock(spec_file, wait=3.0):
                sealed = publish.seal(post, spec, brand, staging, written, variants=variants, video=video, formats=args.formats.split(","),
                                      spec_file=spec_file, fps=before)
            extra = {"export": {"ok": summary.get("ok"), "exitCode": summary.get("exitCode")}, "legacyArchived": sealed.get("legacyArchived", [])}
            if extra["legacyArchived"]:
                extra["notes"] = [publish.say("export", "legacy", dialect, n=publish._num(len(extra["legacyArchived"]), spec))]
            state = publish.kit_state(post, spec, brand)
            exported(spec, state)
            return report_state(args, state, spec, brand, dialect, extra)
        if args.command == "seal":
            if not args.source:
                raise CSError("E_USAGE", "seal needs --from <the folder the export wrote>", {"exit": EXIT["usage"]})
            source = Path(args.source).resolve()
            if not source.is_dir():
                raise CSError("E_USAGE", "not a folder: %s" % source, {"exit": EXIT["noinput"]})
            if not source.is_relative_to(post) or source == post:
                raise CSError("E_USAGE", "seal --from takes a folder inside the post's own folder (the post's kit render output), not %s" % source, {"exit": EXIT["usage"]})
            staging = post / publish.STAGING
            shutil.rmtree(staging, ignore_errors=True)
            shutil.copytree(source, staging)
            summary = load(Path(args.render_json), "the render summary") if args.render_json else None
            written = [f["path"] for f in summary.get("files", [])] if summary else None
            video = publish.expects_video(spec, args.video) and (staging / "3x4" / "01-cover.mp4").exists()
            sealed = publish.seal(post, spec, brand, staging, written, variants=variants, video=video, formats=args.formats.split(","), spec_file=spec_file)
            extra = {"legacyArchived": sealed.get("legacyArchived", [])}
            if extra["legacyArchived"]:
                extra["notes"] = [publish.say("export", "legacy", dialect, n=publish._num(len(extra["legacyArchived"]), spec))]
            state = publish.kit_state(post, spec, brand)
            exported(spec, state)
            return report_state(args, state, spec, brand, dialect, extra)
        if args.command == "status":
            return report_state(args, publish.kit_state(post, spec, brand), spec, brand, dialect)
        if args.command == "alt":
            if not args.file and not args.confirm:
                raise CSError("E_USAGE", "alt needs --file alt.json with " + publish.ALT_INPUT_EXAMPLE, {"exit": EXIT["usage"]})
            data = load(Path(args.file), "the alt text file") if args.file else {"slides": {}}
            record = publish.update_alt(post, spec, brand, data, args.confirm)
            return report_state(args, publish.kit_state(post, spec, brand), spec, brand, dialect, {"altRecordedAt": record["at"]})
        if args.command == "handoff":
            when = {"schedule_at": args.at, "timezone_name": args.timezone}
            first = args.first_comment
            if first is None and (brand.get("ext") or {}).get("firstComment") == "skip":
                first = ""   # the creator's standing answer: no first comment with their posts
            handoff = publish.build_handoff(post, spec, brand, first_comment=first, platforms=args.platform, **when)
            problems = schema.validate_named("handoff", handoff)
            if problems:
                raise CSError("E_SCHEMA", "the handoff does not match its schema: %s %s" % (problems[0]["path"], problems[0]["message"]), {"exit": EXIT["data"]})
            out(args, {"ok": True, "files": [f["path"] for f in handoff["files"]], "handoff": str(post / publish.PUBLISH / publish.HANDOFF)},
                "publish/handoff.json: %d files in posting order" % len(handoff["files"]))
            return EXIT["ok"]
        if args.command == "card":
            result = publish_card.card(post, spec, brand, dialect, for_approval=args.for_approval, same=args.same, again=args.again)
            discard_card = None  # card() handles refusals. The guard covers earlier read errors.
            out(args, result, result["text"])
            return EXIT["ok"] if result["ok"] else EXIT["block"]
        if args.command == "validate-handoff":
            problems = schema.validate_named("handoff", load(post / publish.PUBLISH / publish.HANDOFF, "the handoff"))
            out(args, {"ok": not problems, "errors": problems}, "OK" if not problems else "\n".join("%s %s" % (e["path"], e["message"]) for e in problems))
            return EXIT["ok"] if not problems else EXIT["data"]
        if args.command == "after":
            live = load(Path(args.live), "the live post's details") if args.live else None
            with paths.brand_lock(brand_file) if brand_file else contextlib.nullcontext():
                if brand_file:
                    brand = load(brand_file, "the brand")   # read again inside the lock: another session may have saved it since
                result = publish_after.record_published(post, spec, brand, url=args.url or "", date=args.date or "", live=live, dialect=dialect)
                if brand_file and result["hookHistory"] == "recorded":
                    problems = schema.validate_named("brand", brand)
                    if problems:
                        raise CSError("E_SCHEMA", "the brand no longer matches its schema: %s" % problems[0]["message"], {"exit": EXIT["data"]})
                    paths.write_json(brand_file, brand)
            usage.step("published")
            out(args, result, result["line"])
            return EXIT["ok"]
    except (CSError, OSError, ValueError, KeyError, TypeError) as exc:
        if args.command == "card" and args.same is not None:
            result = publish_card.new_card_required(dialect)
            out(args, result, result["text"])
            return EXIT["block"]
        if isinstance(exc, OSError):
            return fail("E_WRITE", str(exc), EXIT["nowrite"])
        if not isinstance(exc, CSError):
            return fail("E_SCHEMA", str(exc), EXIT["data"])
        code = (exc.detail or {}).get("exit") if isinstance(exc.detail, dict) else None
        if code is None:
            code = {"E_USAGE": EXIT["usage"], "E_SCHEMA": EXIT["data"], "E_CONFLICT": EXIT["block"]}.get(exc.code, EXIT["internal"])
        return fail(exc.code, str(exc), code)
    finally:
        try:
            if discard_card is not None:
                discard_card.unlink(missing_ok=True)
        except OSError as exc:
            print("Could not remove refused card: %s" % exc, file=sys.stderr)
        finally:
            guard.close()
    return EXIT["usage"]


if __name__ == "__main__":
    sys.exit(usage.run(main))
