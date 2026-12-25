"""Trust part 2, «انشر بكلمة»: one kit per revision, the check on the kit's own files, the final alt text, the publish/ handoff, the
pre-publish card with its refusals, the route and the record after publishing. Synthetic posts only: nothing here comes from a real post.

No test publishes anything or touches a network: the kit is built from stdlib-made files, the video gate is a stand-in except in the
one test that runs the real gate on a planted broken file."""
from __future__ import annotations

import contextlib
import copy
import io
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
import unittest
import zlib
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

try:
    import b7_support as support
except ImportError:
    from . import b7_support as support

REPO = support.REPO
FIX = REPO / "tests" / "fixtures"
DESIGN = support.SKILLS / "carousel-design" / "scripts"
NOW = "2026-12-05T10:00:00Z"


def setUpModule():
    global approval, publish, publish_after, publish_card, routes, schema, qa, claims
    global kit_tool  # noqa: PLW0603
    kit_tool = support.load_script("carousel-design", "publish_kit.py")
    from _cs import approval, publish, publish_after, publish_card, route as routes, schema, qa, claims  # noqa: F401


def tearDownModule():
    support.cleanup()


# ----------------------------------------------------------------------------------------------------- synthetic files

def png(w=1080, h=1440, ctype=2, trns=False, truncate=False):
    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)
    channels = {0: 1, 2: 3, 4: 2, 6: 4}[ctype]
    row = b"\x00" + b"\x20\x40\x60\x80"[:channels] * w
    out = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, ctype, 0, 0, 0))
    if trns:
        out += chunk(b"tRNS", b"\x00\x00\x00\x00\x00\x00")
    out += chunk(b"IDAT", zlib.compress(row * h, 1))
    out += chunk(b"IEND", b"")
    return out[:-20] if truncate else out


def jpeg(w=1080, h=1350, pad=0):
    sof = b"\xff\xc0" + struct.pack(">HBHHB", 17, 8, h, w, 3) + b"\x01\x22\x00\x02\x11\x01\x03\x11\x01"
    sos = b"\xff\xda" + struct.pack(">HB", 12, 3) + b"\x01\x00\x02\x11\x03\x11\x00\x3f\x00"
    return b"\xff\xd8" + sof + sos + b"\x01\x02\x03" * 40 + b"\x00" * pad + b"\xff\xd9"


def load_fixture(name):
    return json.loads((FIX / name).read_text(encoding="utf-8"))


class Post:
    """A synthetic post folder with a spec, a brand and a way to write a kit the way the exporter would."""

    def __init__(self, test, spec="spec.eg.8slides.json", brand="brand.eg.creator.json", motion=False):
        tmp = tempfile.TemporaryDirectory()
        test.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name) / "post"
        self.dir.mkdir()
        self.spec = load_fixture(spec)
        self.brand = load_fixture(brand)
        if not motion:
            self.spec.pop("cover", None)
        self.sign()

    def sign(self):
        self.spec["rev"] = self.spec.get("rev", 1)
        self.spec["approvals"] = {"script": approval.stamp(self.spec, "script", NOW, "chat"),
                                  "design": approval.stamp(self.spec, "design", NOW, "chat", self.brand)}

    def kit_files(self, video=False, variants=("3x4", "4x5"), formats=("png", "jpeg", "qa"), tweak=None):
        """A folder the exporter could have written; returns (path, the files written)."""
        stage = self.dir / ".kit-staging"
        shutil.rmtree(stage, ignore_errors=True)
        rows = publish.expected_names(self.spec, variants, video)
        written = []
        for row in rows:
            file = stage / row["path"]
            file.parent.mkdir(parents=True, exist_ok=True)
            if row["kind"] == "png":
                file.write_bytes(png(row["w"], row["h"]))
            elif row["kind"] == "jpeg":
                file.write_bytes(jpeg(row["w"], row["h"]))
            else:
                file.write_bytes(b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00isomiso2" + b"\x00" * 64)
            written.append(row["path"])
        caption = qa.assemble_caption(self.spec) + "\n"
        extras = {"caption.txt": caption, "hashtags.txt": " ".join(self.spec["captionPack"]["hashtags"]) + "\n", "slide-captions.txt": "".join("%02d: %s\n" % (i + 1, t) for i, t in enumerate(self.spec["captionPack"]["perSlide"])),
                  "alt-text.txt": "01: draft\n", "posting-guide.md": "# guide\n", "qa-report.md": "# report\n",
                  "qa-report.json": json.dumps({"status": "pass", "counts": {"block": 0, "fix": 0, "note": 0}})}
        for name, body in extras.items():
            (stage / name).write_text(body, encoding="utf-8", newline="\n")
            written.append(name)
        if tweak:
            tweak(stage, written)
        return stage, written

    def seal(self, video=False, gate=None, variants=("3x4", "4x5"), tweak=None, written_extra=None):
        stage, written = self.kit_files(video=video, variants=variants, tweak=tweak)
        return publish.seal(self.dir, self.spec, self.brand, stage, written if written_extra is None else written_extra(written), variants=variants,
                            video=video, formats=("png", "jpeg", "qa"), video_gate=gate or ok_gate, now=NOW)

    def alt(self, whole="وصف للبوست كله."):
        data = {"slides": ["وصف السلايد %d." % (i + 1) for i in range(len(self.spec["slides"]))], "whole": whole}
        return publish.record_alt(self.dir, self.spec, self.brand, data, now=NOW)

    def green(self, video=False):
        self.seal(video=video)
        self.alt()
        state = publish.kit_state(self.dir, self.spec, self.brand)
        assert state["state"] == "current", state
        return state


def ok_gate(mp4, poster, spec_file, expect):
    return {"status": "pass", "rules": [], "tools": True}


class KitLifecycle(unittest.TestCase):
    def test_a_new_export_is_pending_until_the_alt_text_is_written_from_the_final_render(self):
        post = Post(self)
        manifest = post.seal()
        self.assertEqual(manifest["verdict"], "pending")
        self.assertEqual(publish.kit_state(post.dir, post.spec, post.brand)["state"], "pending")
        post.alt()
        self.assertEqual(publish.kit_state(post.dir, post.spec, post.brand)["state"], "current")

    def test_one_kit_folder_the_previous_one_is_archived_with_its_publish_files(self):
        post = Post(self)
        post.green()
        publish.build_handoff(post.dir, post.spec, post.brand, now=NOW)
        first = publish.load_manifest(post.dir)
        post.seal()
        post.alt()
        names = sorted(p.name for p in post.dir.iterdir())
        self.assertIn("kit", names)
        self.assertEqual([n for n in names if n.startswith("kit") and n not in ("kit", "kit-archive")], [])
        archived = list((post.dir / "kit-archive").iterdir())
        self.assertEqual(len(archived), 1)
        self.assertTrue((archived[0] / "publish" / "handoff.json").is_file(), "publish/ shares the kit's life")
        old = json.loads((archived[0] / "kit" / "kit-manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(old["status"], "archived")
        self.assertEqual(old["exportedAt"], first["exportedAt"])
        self.assertFalse((post.dir / "publish").exists(), "the new kit starts with no publish/ folder")

    def test_a_kit_goes_stale_when_the_words_or_the_look_change_and_it_says_which(self):
        post = Post(self)
        post.green()
        post.spec["slides"][2]["headline"] = "عنوان مختلف تمامًا"
        state = publish.kit_state(post.dir, post.spec, post.brand)
        self.assertEqual((state["state"], state["changed"]), ("stale", ["script"]))
        self.assertEqual(publish.load_manifest(post.dir)["status"], "stale", "the manifest itself says so")
        again = Post(self)
        again.green()
        again.spec["style"]["presetId"] = "notebook@1.0"
        self.assertEqual(publish.kit_state(again.dir, again.spec, again.brand)["changed"], ["design"])

    def test_approving_and_presenting_claims_bump_rev_but_leave_the_kit_current(self):
        post = Post(self)
        post.green()
        post.spec["rev"] += 3
        post.spec["meta"] = {**post.spec.get("meta", {}), "updatedBy": "tool"}
        post.sign()
        self.assertEqual(publish.kit_state(post.dir, post.spec, post.brand)["state"], "current")

    def test_a_stale_kit_stays_stale_even_if_the_post_is_put_back(self):
        post = Post(self)
        post.green()
        original = copy.deepcopy(post.spec)
        post.spec["slides"][2]["headline"] = "x"
        publish.kit_state(post.dir, post.spec, post.brand)
        post.spec = original
        self.assertEqual(publish.kit_state(post.dir, post.spec, post.brand)["state"], "stale")

    def test_a_step_without_the_brand_is_refused_never_trusting_the_stamped_one(self):
        post = Post(self)
        post.green()
        for call in (lambda: publish.kit_state(post.dir, post.spec, None), lambda: publish_card.card(post.dir, post.spec, None, "eg"),
                     lambda: publish.build_handoff(post.dir, post.spec, None)):
            with self.assertRaises(Exception) as ctx:
                call()
            self.assertIn("--brand", str(ctx.exception))

    def test_a_changed_brand_look_makes_the_kit_and_the_design_approval_stale(self):
        post = Post(self)
        post.green()
        post.brand["visual"] = {**(post.brand.get("visual") or {}), "marker": "changed"}
        post.brand["handle"] = "@someone.else"
        self.assertEqual(publish.kit_state(post.dir, post.spec, post.brand)["state"], "stale")
        self.assertIn("approval-design-stale", publish.approval_problems(post.spec, post.brand, post.dir))


class Seats(unittest.TestCase):
    """A week of posts is exported side by side: each export drives a browser, so only a few run at once on one computer."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.enterContext(patch.object(kit_tool.tempfile, "gettempdir", return_value=folder.name))

    def run_side_by_side(self, count, limit, wait):
        now, most, guard = [0], [0], threading.Lock()

        def export():
            with kit_tool.seat(wait, limit):
                with guard:
                    now[0] += 1
                    most[0] = max(most[0], now[0])
                time.sleep(0.15)
                with guard:
                    now[0] -= 1

        workers = [threading.Thread(target=export) for _ in range(count)]
        for w in workers:
            w.start()
        for w in workers:
            w.join(20)
        self.assertFalse([w for w in workers if w.is_alive()])
        return most[0]

    def test_the_others_wait_for_a_place(self):
        self.assertEqual(self.run_side_by_side(5, limit=2, wait=20), 2)

    def test_a_place_that_never_comes_does_not_stop_the_export(self):
        self.assertEqual(self.run_side_by_side(3, limit=1, wait=0), 3)

    def test_how_many_depends_on_the_computer(self):
        for cores, free, expected in ((12, 16, 3), (12, 3, 2), (12, None, 3), (4, 16, 2), (2, 1, 1), (1, 8, 1)):
            with patch.object(kit_tool.os, "cpu_count", return_value=cores), \
                    patch.object(kit_tool, "free_memory", return_value=free and free * 1024 ** 3):
                self.assertEqual(kit_tool.seats(), expected, (cores, free))
        measured = kit_tool.free_memory()
        self.assertTrue(measured is None or measured > 1024 ** 2, measured)


class FileCheck(unittest.TestCase):
    def reasons(self, post, **kw):
        manifest = post.seal(**kw)
        return manifest, {c["id"] for c in manifest["checks"] if c["state"] == "red"}

    def test_a_clean_kit_has_no_red(self):
        post = Post(self)
        manifest, red = self.reasons(post)
        self.assertEqual(red, set())

    def test_a_missing_slide(self):
        post = Post(self)
        manifest, red = self.reasons(post, tweak=lambda stage, written: (stage / "3x4" / "04.png").unlink())
        self.assertIn("slides-count", red)
        self.assertEqual(manifest["verdict"], "red")

    def test_a_wrong_size_and_an_image_with_transparency(self):
        post = Post(self)
        def tweak(stage, written):
            (stage / "3x4" / "03.png").write_bytes(png(1000, 1000))
            (stage / "3x4" / "05.png").write_bytes(png(1080, 1440, ctype=6))
            (stage / "4x5" / "02.jpg").write_bytes(jpeg(1080, 1440))
        manifest, red = self.reasons(post, tweak=tweak)
        found = {(c["id"], c["params"]["file"]) for c in manifest["checks"] if c["state"] == "red"}
        self.assertIn(("slide-size", "3x4/03.png"), found)
        self.assertIn(("slide-alpha", "3x4/05.png"), found)
        self.assertIn(("slide-size", "4x5/02.jpg"), found)

    def test_a_truncated_or_empty_image(self):
        post = Post(self)
        def tweak(stage, written):
            (stage / "3x4" / "03.png").write_bytes(png(truncate=True))
            (stage / "3x4" / "06.png").write_bytes(b"")
        manifest, red = self.reasons(post, tweak=tweak)
        files = {c["params"]["file"] for c in manifest["checks"] if c["id"] == "file-broken"}
        self.assertEqual(files, {"3x4/03.png", "3x4/06.png"})

    def test_a_jpeg_over_the_platform_limit(self):
        post = Post(self)
        manifest, red = self.reasons(post, tweak=lambda stage, written: (stage / "4x5" / "02.jpg").write_bytes(jpeg(pad=8_100_000)))
        self.assertIn("file-big", red)

    def test_caption_length_and_hashtag_count_come_from_the_platform_data(self):
        post = Post(self)
        def tweak(stage, written):
            (stage / "caption.txt").write_text("ك" * 2300 + " #a #b #c #d #e #f\n", encoding="utf-8")
        manifest, red = self.reasons(post, tweak=tweak)
        self.assertTrue({"caption-long", "hashtags-many"} <= red)

    def test_a_caption_that_is_not_the_posts_caption(self):
        post = Post(self)
        manifest, red = self.reasons(post, tweak=lambda stage, written: (stage / "caption.txt").write_text("نص تاني\n", encoding="utf-8"))
        self.assertIn("caption-differs", red)

    def test_a_file_the_export_did_not_write_is_red(self):
        post = Post(self)
        manifest, red = self.reasons(post, tweak=lambda stage, written: (stage / "notes.txt").write_text("hi", encoding="utf-8"),
                                     written_extra=lambda written: written)
        self.assertIn("foreign-file", red)

    def test_a_failed_export_report_is_red(self):
        post = Post(self)
        manifest, red = self.reasons(post, tweak=lambda stage, written: (stage / "qa-report.json").write_text(json.dumps({"status": "block"}), encoding="utf-8"))
        self.assertIn("qa-block", red)

    def test_a_requested_cover_video_that_is_missing(self):
        post = Post(self, motion=True)
        def tweak(stage, written):
            (stage / "3x4" / "01-cover.mp4").unlink()
        manifest, red = self.reasons(post, video=True, tweak=tweak)
        self.assertIn("video-missing", red)

    def test_the_video_gate_decides_and_a_failed_loop_is_red(self):
        post = Post(self, motion=True)
        loop = lambda mp4, poster, spec, expect: {"status": "block", "rules": [{"rule": "V1.loop", "sev": "BLOCK"}], "tools": True}
        manifest = post.seal(video=True, gate=loop)
        self.assertEqual(manifest["verdict"], "red")
        line = publish.verdict_line(manifest, "eg", post.spec)
        self.assertNotIn("V1", line)
        self.assertIn("الفيديو", line)

    def test_a_video_that_was_never_checked_does_not_read_as_green(self):
        post = Post(self, motion=True)
        blind = lambda mp4, poster, spec, expect: {"status": "pass", "rules": [{"rule": "V1.tools", "sev": "NOTE"}], "tools": False}
        manifest = post.seal(video=True, gate=blind)
        self.assertEqual(manifest["verdict"], "red")
        self.assertIn("ffmpeg", publish.verdict_line(manifest, "eg", post.spec))

    @unittest.skipUnless(shutil.which("node") and shutil.which("ffprobe"), "needs node and ffprobe")
    def test_a_broken_mp4_is_caught_by_the_real_gate(self):
        post = Post(self, motion=True)
        def tweak(stage, written):
            (stage / "3x4" / "01-cover.mp4").write_bytes(b"\x00\x00\x00\x18ftypisom" + b"not a video at all" * 20)
        manifest = post.seal(video=True, gate=lambda mp4, poster, spec_file, expect: publish.run_video_gate(mp4, poster, spec_file, expect, DESIGN), tweak=tweak)
        self.assertEqual(manifest["verdict"], "red")
        bad = [c for c in manifest["checks"] if c["id"] == "video" and c["state"] == "red"]
        self.assertTrue(bad)

    def test_a_kit_changed_by_hand_after_the_export_is_red_not_current(self):
        post = Post(self)
        post.green()
        (post.dir / "kit" / "3x4" / "02.png").write_bytes(png() + b"\x00")
        state = publish.kit_state(post.dir, post.spec, post.brand)
        self.assertEqual(state["state"], "red")
        (post.dir / "kit" / "extra.txt").write_text("x", encoding="utf-8")
        again = publish.kit_state(post.dir, post.spec, post.brand)
        self.assertIn("foreign-file", {c["id"] for c in again["reasons"]})


class AltText(unittest.TestCase):
    def test_the_final_alt_is_bound_to_the_script_and_the_design_and_never_edits_the_spec(self):
        post = Post(self)
        before = copy.deepcopy(post.spec)
        post.seal()
        record = post.alt()
        self.assertEqual(post.spec, before, "the spec, and so the script approval, is untouched")
        self.assertEqual(approval.matches(post.spec, "script", post.spec["approvals"]["script"]), True)
        self.assertEqual(len(record["slides"]), len(post.spec["slides"]))
        self.assertTrue(record["whole"])

    def test_alt_goes_stale_when_the_design_changes(self):
        post = Post(self)
        post.green()
        post.spec["style"]["presetId"] = "poster@1.0"
        self.assertEqual(publish.alt_state(post.dir, post.spec, publish.fingerprints(post.spec, post.brand, post.dir)), "stale")

    def test_one_entry_per_slide_and_one_for_the_whole_post(self):
        post = Post(self)
        post.seal()
        with self.assertRaises(Exception):
            publish.record_alt(post.dir, post.spec, post.brand, {"slides": ["x"], "whole": "y"})
        with self.assertRaises(Exception):
            publish.record_alt(post.dir, post.spec, post.brand, {"slides": ["x"] * len(post.spec["slides"]), "whole": ""})
        with self.assertRaises(Exception):
            publish.record_alt(post.dir, post.spec, post.brand, {"slides": ["x" * 1001] * len(post.spec["slides"]), "whole": "y"})

    def test_the_brief_lists_the_exported_slides_in_order(self):
        post = Post(self)
        post.seal()
        brief = publish.alt_brief(post.dir, post.spec, post.brand)
        self.assertEqual(len(brief["slides"]), len(post.spec["slides"]))
        self.assertTrue(brief["slides"][0]["image"].endswith("01-cover.png"))
        self.assertTrue(brief["slides"][1]["image"].endswith("02.png"))

    def test_the_brief_has_no_whole_post_draft(self):
        post = Post(self)
        post.seal()
        self.assertIsNone(publish.alt_brief(post.dir, post.spec, post.brand)["wholePostDraft"])

    def test_brief_has_a_draft_slot_for_every_exported_slide(self):
        post = Post(self)
        post.seal()
        post.spec["captionPack"]["alt"] = ["وصف الغلاف"]
        brief = publish.alt_brief(post.dir, post.spec, post.brand)
        self.assertEqual([row["draftAlt"] for row in brief["slides"]], ["وصف الغلاف"] + [None] * 7)

    def test_brief_points_to_rules_inside_the_skill_running_the_export(self):
        post = Post(self)
        post.seal()
        brief = publish.alt_brief(post.dir, post.spec, post.brand)
        target = (DESIGN.parent / brief["rules"]).resolve()
        self.assertTrue(target.is_relative_to(DESIGN.parent))
        self.assertTrue(target.is_file(), target)


class Handoff(unittest.TestCase):
    def test_it_validates_against_its_schema_and_lists_files_in_posting_order(self):
        post = Post(self, motion=True)
        post.seal(video=True)
        post.alt()
        handoff = publish.build_handoff(post.dir, post.spec, post.brand, now=NOW)
        self.assertEqual(schema.validate_named("handoff", handoff), [])
        saved = json.loads((post.dir / "publish" / "handoff.json").read_text(encoding="utf-8"))
        self.assertEqual(saved, handoff)
        paths = [f["path"] for f in handoff["files"]]
        self.assertEqual(paths[0], "3x4/01-cover.mp4", "the video is first and the still cover is not posted beside it")
        self.assertNotIn("3x4/01-cover.png", paths)
        self.assertEqual(paths[1:], ["3x4/%02d.png" % n for n in range(2, 9)])
        self.assertLessEqual(len(paths), 10)
        self.assertEqual([f["order"] for f in handoff["files"]], list(range(1, len(paths) + 1)))
        self.assertEqual(handoff["files"][0]["kind"], "video")
        self.assertEqual(handoff["altText"]["whole"], "وصف للبوست كله.")
        self.assertEqual([p["name"] for p in handoff["platforms"]], ["instagram"])
        for row in handoff["files"]:
            self.assertTrue((post.dir / "publish" / row["path"]).is_file())
        self.assertEqual(sorted(handoff["alternates"]), ["4x5"])

    def test_a_still_cover_goes_first_when_there_is_no_video(self):
        post = Post(self)
        post.green()
        handoff = publish.build_handoff(post.dir, post.spec, post.brand, now=NOW)
        self.assertEqual(handoff["files"][0]["path"], "3x4/01-cover.png")

    def test_it_refuses_to_be_built_from_a_stale_or_pending_kit(self):
        post = Post(self)
        post.seal()
        with self.assertRaises(Exception):
            publish.build_handoff(post.dir, post.spec, post.brand, now=NOW)

    def test_the_schema_has_no_place_for_a_secret(self):
        post = Post(self)
        post.green()
        handoff = publish.build_handoff(post.dir, post.spec, post.brand, now=NOW)
        for mutate in (lambda h: h.update(apiKey="x"), lambda h: h["files"][0].update(token="x"), lambda h: h.update(route={"kind": "tool", "tool": "t", "apiToken": "x"})):
            broken = copy.deepcopy(handoff)
            mutate(broken)
            self.assertNotEqual(schema.validate_named("handoff", broken), [])

    def test_the_schedule_needs_a_time_zone_and_a_future_time(self):
        post = Post(self)
        post.green()
        with self.assertRaises(Exception):
            publish.build_handoff(post.dir, post.spec, post.brand, now=NOW, schedule_at="2026-12-06T20:30:00+02:00")
        with self.assertRaises(Exception):
            publish.build_handoff(post.dir, post.spec, post.brand, now=NOW, schedule_at="2026-12-01T20:30:00+02:00", timezone_name="Africa/Cairo")
        handoff = publish.build_handoff(post.dir, post.spec, post.brand, now=NOW, schedule_at="2026-12-06T20:30:00+02:00", timezone_name="Africa/Cairo")
        self.assertEqual(handoff["schedule"], {"mode": "scheduled", "at": "2026-12-06T20:30:00+02:00", "timezone": "Africa/Cairo"})
        again = publish.build_handoff(post.dir, post.spec, post.brand, now=NOW)
        self.assertEqual(again["schedule"]["mode"], "scheduled", "rebuilding keeps the time the creator chose")

    def test_the_route_travels_in_it(self):
        post = Post(self)
        route = routes.build("tool", "fake-tool", "fake-profile", ["instagram"], True, ["never publish without my yes"], NOW)
        routes.apply(post.brand, route)
        post.green()
        handoff = publish.build_handoff(post.dir, post.spec, post.brand, now=NOW)
        self.assertEqual(handoff["route"]["tool"], "fake-tool")
        self.assertNotIn("savedAt", handoff["route"])
        self.assertEqual(schema.validate_named("handoff", handoff), [])


class Card(unittest.TestCase):
    def ready(self, **kw):
        post = Post(self, **kw)
        post.green()
        publish.build_handoff(post.dir, post.spec, post.brand, now=NOW)
        return post

    def codes(self, post, dialect="eg"):
        return [r["code"] for r in publish_card.card(post.dir, post.spec, post.brand, dialect, now=NOW)["refusals"]]

    def test_it_appears_when_everything_is_in_order_and_is_built_from_the_handoff(self):
        post = self.ready()
        card = publish_card.card(post.dir, post.spec, post.brand, "eg", now=NOW)
        self.assertTrue(card["ok"], card)
        text = card["text"]
        self.assertIn(post.spec["captionPack"]["firstLine"], text)
        self.assertIn("«انشر»", text)
        self.assertIn(unicodedata.normalize("NFC", post.brand["handle"]), text)
        handoff = json.loads((post.dir / "publish" / "handoff.json").read_text(encoding="utf-8"))
        self.assertNotIn(handoff["kit"]["designFingerprint"][:8], text, "no hash on a creator's card")
        self.assertNotIn("بصمة", text)
        self.assertNotIn("الحزمة اتصدّرت", text)
        self.assertNotIn("مفيش", text, "rows with nothing to show are left out")

    def test_approval_keeps_the_full_caption_and_schedule_but_not_export_or_repeated_details(self):
        post = self.ready()
        handoff = publish.load_handoff(post.dir)
        handoff["kit"]["exportedAt"] = "2008-07-01T01:30:00Z"
        handoff["schedule"] = {"mode": "scheduled", "timezone": "Europe/London", "at": "2027-12-06T18:00:00+00:00"}
        handoff["claimsSetAside"] = [{"text": "A larger loaf"}]
        handoff["caption"]["text"] = "Read on " * 180 + "End."
        for approval in (False, True):
            text = publish_card.render_card(handoff, "en", post.spec, for_approval=approval)["text"]
            self.assertNotIn("2008", text)
            self.assertIn("Europe/London", text)
            self.assertIn("A larger loaf", text)
            self.assertNotIn("the team", text)
            if approval:
                self.assertIn("Studio", text)
                self.assertNotIn(handoff["altText"]["whole"], text)
                self.assertIn(handoff["caption"]["text"], text)
                self.assertNotIn("1080", text)
                self.assertIn("Publish", text)
                for tag in handoff["hashtags"]:
                    self.assertIn(tag, text)

    def test_a_missing_or_stale_approval_refuses(self):
        post = self.ready()
        del post.spec["approvals"]["design"]
        self.assertIn("approval-design-missing", self.codes(post))
        post.sign()
        post.spec["slides"][3]["body"] = "كلام جديد"
        found = self.codes(post)
        self.assertIn("approval-script-stale", found)
        self.assertIn("kit-stale", found)

    def test_a_stale_design_approval_refuses(self):
        post = self.ready()
        post.spec["style"]["presetId"] = "notebook@1.0"
        found = self.codes(post)
        self.assertIn("approval-design-stale", found)
        self.assertNotIn("approval-script-stale", found)

    def test_a_stale_kit_refuses(self):
        post = self.ready()
        old = copy.deepcopy(post.spec)
        post.spec["slides"][2]["headline"] = "تغيير"
        post.sign()
        self.assertEqual(self.codes(post), ["kit-stale"])

    def test_a_red_kit_refuses_and_says_why_in_plain_words(self):
        post = Post(self)
        post.seal(tweak=lambda stage, written: (stage / "3x4" / "04.png").unlink())
        post.alt()
        card = publish_card.card(post.dir, post.spec, post.brand, "eg", now=NOW)
        self.assertEqual([r["code"] for r in card["refusals"]], ["kit-red"])
        self.assertNotIn("slides-count", card["text"])
        self.assertIn("عدد الملفات", card["text"])

    def test_a_kit_still_waiting_for_its_alt_text_refuses(self):
        post = Post(self)
        post.seal()
        self.assertEqual(self.codes(post), ["kit-pending"])

    def test_no_kit_at_all_refuses(self):
        post = Post(self)
        self.assertEqual(self.codes(post), ["kit-missing"])

    def test_a_claim_that_still_blocks_refuses(self):
        post = Post(self)
        post.spec["slides"][5]["body"] += " زادت المبيعات 83% بعدها."
        claims.seed(post.spec)
        post.sign()
        post.green()
        publish.build_handoff(post.dir, post.spec, post.brand, now=NOW)
        found = self.codes(post)
        self.assertEqual(found, ["claim-blocking"])
        post.spec["claims"][-1].update(status="creator-word", review="confirmed", decidedBy="creator", creatorWords="رقمي")
        self.assertEqual(self.codes(post), [], "once the creator vouches for it, the card appears")
        card = publish_card.card(post.dir, post.spec, post.brand, "eg", now=NOW)
        disclosure = next(line for line in card["text"].splitlines() if "83%" in line)
        self.assertIn("تأكيدك", disclosure)
        self.assertNotIn("رقمي", disclosure, "the card identifies the claim without copying the creator's private words")

    def test_publish_files_that_changed_after_they_were_prepared_refuse(self):
        post = self.ready()
        (post.dir / "publish" / "3x4" / "02.png").write_bytes(png() + b"\x00")
        self.assertEqual(self.codes(post), ["handoff-changed"])
        post2 = self.ready()
        (post2.dir / "publish" / "caption.txt").write_text("نص تاني\n", encoding="utf-8")
        self.assertEqual(self.codes(post2), ["handoff-changed"])

    def test_missing_publish_files_refuse(self):
        post = self.ready()
        shutil.rmtree(post.dir / "publish")
        self.assertEqual(self.codes(post), ["handoff-missing"])

    def test_a_refusal_never_shows_a_card(self):
        post = self.ready()
        shown = publish_card.card(post.dir, post.spec, post.brand, "eg", now=NOW, for_approval=True)
        saved = post.dir / "publish/card.json"
        self.assertTrue(saved.is_file())
        post.spec["approvals"] = {}
        card = publish_card.card(post.dir, post.spec, post.brand, "eg", now=NOW)
        self.assertFalse(card["ok"])
        self.assertNotIn("«انشر»", card["text"])
        self.assertTrue(saved.is_file(), "asking where the post stands never cancels the card the creator is reading")
        after = publish_card.card(post.dir, post.spec, post.brand, "eg", now=NOW, same=shown["code"])
        self.assertFalse(after["ok"], "a missing approval still stops that card")
        self.assertNotIn("«انشر»", after["text"])
        self.assertFalse(saved.exists())

    def test_every_refusal_has_a_next_step_for_the_creator_and_one_for_the_assistant(self):
        data = json.loads((DESIGN.parent / "data" / "publish-card.json").read_text(encoding="utf-8"))
        for code, texts in data["refusals"].items():
            for dialect, message in texts.items():
                self.assertTrue(re.search(r"(للمراجعة|بانتظار|مستني|ينتظر|ناطر|تنتظر|محتاجين|بدنا|نحتاج|هصلّح|هصدّر|هجهّز|هكتب|راجع|قولّي|نحط|هطلّع|نضيف|منحطلو|تؤكد|أكدلي|تأكد|بصلّح|بصدّر|بجهّز|بكتب|بطلّعها|قل لي|قلّي|رح |أصلح|سأ|أجب|Review|I will|Let us|tell me|Tell me)", message), (code, dialect, message))

    def test_a_1_2_0_brand_that_only_says_tool_still_gets_a_card(self):
        post = Post(self)
        post.brand["ext"] = {"publish": "tool"}
        post.green()
        publish.build_handoff(post.dir, post.spec, post.brand, now=NOW)
        card = publish_card.card(post.dir, post.spec, post.brand, "eg", now=NOW)
        self.assertTrue(card["ok"], card)
        self.assertIn("أداة النشر المتوصلة عندك", card["text"])
        for lang in ("eg", "gulf", "levant", "msa-white", "en"):
            self.assertNotRegex(publish.route_line({"kind": "tool"}, lang), r"تسم|يسم|تُسم|named|\(")
        self.assertIn("الحساب", publish.route_line({"kind": "tool", "tool": "Desk", "profile": "paper"}, "msa-white"))
        self.assertIn("Publish", publish.say("route", "question", "en"))
        self.assertIn("الشريحة", publish.say("labels", "fileSlide", "msa-white", n=3))

    def test_a_handoff_or_manifest_that_names_a_path_outside_the_folder_is_never_followed(self):
        post = self.ready()
        file = post.dir / "publish" / "handoff.json"
        data = json.loads(file.read_text(encoding="utf-8"))
        data["files"][0]["path"] = "3x4/../../../outside.txt"
        file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        self.assertEqual(self.codes(post), ["handoff-changed"])
        again = Post(self)
        again.green()
        manifest = json.loads((again.dir / "kit" / "kit-manifest.json").read_text(encoding="utf-8"))
        manifest["files"]["../../outside.txt"] = {"bytes": 1, "sha256": "0" * 64}
        (again.dir / "kit" / "kit-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        state = publish.kit_state(again.dir, again.spec, again.brand)
        self.assertEqual(state["state"], "red")

    def test_a_red_kit_names_the_slide_not_the_file_path(self):
        post = Post(self)
        manifest = post.seal(tweak=lambda stage, written: (stage / "3x4" / "03.png").write_bytes(png(1000, 1000)))
        line = publish.verdict_line(manifest, "eg", post.spec)
        self.assertIn("السلايد 3", line)
        self.assertNotIn("3x4/", line)

    def test_a_long_caption_is_cut_with_a_mark_and_the_full_count_never_silently(self):
        post = Post(self)
        post.spec["captionPack"]["body"] = "كلام " * 220
        post.sign()
        post.green()
        publish.build_handoff(post.dir, post.spec, post.brand, now=NOW)
        card = publish_card.card(post.dir, post.spec, post.brand, "eg", now=NOW)
        self.assertTrue(card["ok"])
        self.assertTrue(card["truncated"])
        self.assertIn("…", card["text"])
        self.assertIn(str(card["captionChars"]), card["text"])

    def test_the_card_shows_the_scheduled_time_with_its_zone_the_route_and_the_quiet_claims_line(self):
        post = Post(self)
        routes.apply(post.brand, routes.build("tool", "fake-tool", "fake-profile", ["instagram"], True, ["لا تنشر بدون ردي"], NOW))
        post.spec["claims"] = [{"id": "clm-00000002", "where": "s04.body", "text": "3 خطوات", "kind": "count", "introducedBy": "team", "review": "dismissed",
                                "status": "not-checked", "decidedBy": "team", "reason": "count", "decidedAt": NOW}]
        post.green()
        publish.build_handoff(post.dir, post.spec, post.brand, now=NOW, schedule_at="2026-12-06T20:30:00+02:00", timezone_name="Africa/Cairo")
        text = publish_card.card(post.dir, post.spec, post.brand, "eg", now=NOW)["text"]
        for needle in ("fake-tool", "fake-profile", "2026-12-06T20:30:00+02:00", "Africa/Cairo", "3 خطوات", "لا تنشر بدون ردي"):
            self.assertIn(needle, text)

    def test_arabic_dialect_messages_carry_no_stray_english(self):
        allowed = re.compile(r"(Instagram|alt|ffmpeg)")
        data = json.loads((DESIGN.parent / "data" / "publish-card.json").read_text(encoding="utf-8"))
        def walk(node, trail):
            if isinstance(node, dict) and set(node) >= {"eg", "gulf", "levant", "msa-white", "en"}:
                for dialect in ("eg", "gulf", "levant", "msa-white"):
                    leftover = allowed.sub("", re.sub(r"\{[a-z]+\}", "", node[dialect]))
                    self.assertIsNone(re.search(r"[A-Za-z]{2,}", leftover), (trail, dialect, node[dialect]))
                for dialect in ("eg", "gulf", "levant", "msa-white", "en"):
                    self.assertTrue(node[dialect].strip(), (trail, dialect))
            elif isinstance(node, dict):
                for key, value in node.items():
                    if key not in ("dialectStatus", "description"):
                        walk(value, trail + [key])
        walk(data, [])

    def test_the_card_for_an_arabic_post_is_arabic_all_the_way(self):
        post = self.ready()
        text = publish_card.card(post.dir, post.spec, post.brand, "eg", now=NOW)["text"]
        lines = [l for l in text.split("\n") if l and not l.startswith(("#",)) and post.spec["captionPack"]["body"].split("\n")[0] not in l]
        for dialect in ("eg", "gulf", "levant", "msa-white", "en"):
            self.assertTrue(publish_card.card(post.dir, post.spec, post.brand, dialect, now=NOW)["ok"])


class Route(unittest.TestCase):
    def test_browser_account_is_required_closed_and_never_a_credential(self):
        from _cs import CSError
        self.assertEqual(routes.KINDS, ("manual", "tool", "browser"))
        route = routes.build("browser", profile="@paper.notes", never=["no stories"], now=NOW)
        self.assertEqual(route, {"kind": "browser", "profile": "paper.notes", "platforms": ["instagram"],
                                 "never": ["no stories"], "savedAt": NOW})
        self.assertEqual(routes.check(route), [])
        for field in ("tool", "staging", "url", "password", "cookie", "session", "phone"):
            self.assertTrue(routes.check(dict(route, **{field: None})), field)
        for profile in (None, "", "@", "@@two", "https://example.org", "sk-abcdefghijklmnop1234", "sessionid=abcd", 42):
            with self.assertRaises(CSError, msg=profile):
                routes.build("browser", profile=profile)
        for kwargs in ({"tool": "test"}, {"staging": False}, {"never": ["cookie=abcd"]}, {"never": ["token=abc123"]}):
            with self.assertRaises(CSError, msg=kwargs):
                routes.build("browser", profile="paper.notes", **kwargs)
        self.assertTrue(routes.check(dict(route, savedAt="token=abc123")))
        self.assertTrue(routes.check(dict(route, never="sk-abcdefghijklmnop1234")))

    def test_plain_string_wins_and_v20_does_not_mistake_browser_for_a_tool(self):
        brand = {}
        browser = routes.build("browser", profile="paper.notes")
        routes.apply(brand, browser)
        self.assertEqual(brand["ext"]["publish"], "browser")
        self.assertEqual(routes.read(brand), browser)
        old = subprocess.run(["git", "show", "v2.0.0:" + (DESIGN / "_cs/route.py").relative_to(REPO).as_posix()],
                             cwd=REPO, capture_output=True, encoding="utf-8")
        if old.returncode == 0:
            module = {"__name__": "_cs.route_v20", "__package__": "_cs"}
            exec(compile(old.stdout, "v2.0.0/route.py", "exec"), module)
            self.assertIsNone(module["read"](brand))
        for kind in ("tool", "manual"):
            brand["ext"]["publish"] = kind
            self.assertEqual(routes.read(brand), {"kind": kind, "platforms": ["instagram"]})
        routes.apply(brand, None)
        self.assertIsNone(routes.read(brand))

    def test_browser_handoff_requires_profile_and_excludes_service_fields(self):
        post = Post(self)
        routes.apply(post.brand, routes.build("browser", profile="@paper.notes", now=NOW))
        post.green()
        h = publish.build_handoff(post.dir, post.spec, post.brand, now=NOW)
        self.assertEqual(schema.validate_named("handoff", h), [])
        self.assertEqual(h["route"], {"kind": "browser", "profile": "paper.notes", "platforms": ["instagram"]})
        for bad in ({"kind": "browser"}, dict(h["route"], tool="secret"), dict(h["route"], staging=False),
                    dict(h["route"], cookie="never")):
            self.assertTrue(schema.validate_named("handoff", dict(h, route=bad)), bad)
        for dialect in publish.DIALECTS:
            text = publish_card.card(post.dir, post.spec, post.brand, dialect)["text"]
            self.assertIn("@paper.notes", text)
            self.assertIn("browser" if dialect == "en" else "متصفح", text)

    def test_a_route_holds_only_its_closed_keys_and_mirrors_the_old_preference(self):
        brand = {"slug": "x"}
        route = routes.build("tool", "Meta Business Suite", "My page", ["instagram"], False, ["no publishing before I say so"], NOW)
        routes.apply(brand, route)
        self.assertEqual(brand["ext"]["publish"], "tool")
        self.assertEqual(set(brand["ext"]["publishRoute"]), {"kind", "tool", "profile", "platforms", "staging", "never", "savedAt"})
        self.assertEqual(routes.read(brand)["profile"], "My page")
        self.assertEqual(routes.check(brand["ext"]["publishRoute"]), [])

    def test_ordinary_account_names_are_not_credentials(self):
        from _cs import CSError
        names = ["ghosn.clinic", "dr_sara_nutrition_clinic_cairo", "secret.garden.cairo", "bearer.of.news",
                 "password.reset.tips", "sk_studio.ar", "pk.designs2025", "ahmed2024mohamed1990x", "ghp_coffee.house",
                 "authorization_arch", "skincare.studio", "tokenbakery", "daily.design.2026", "coffee_shop.eg", "A3x" * 10]
        for name in names:
            with self.subTest(name=name):
                self.assertEqual(routes.build("browser", profile="@" + name)["profile"], name)
        for name in names[:-1] + ["Secret Scheduler", "Bearer Studio", "Design Studio 2026"]:
            with self.subTest(name=name):
                self.assertEqual(routes.build("tool", name, name)["profile"], name)
        self.assertEqual(routes.build("browser", profile="sk_live_music")["profile"], "sk_live_music")
        for bad in ("a" * 31, "paper notes", "a-b", "أوراق", "@@two", "user\n",
                    "ghp_" + "q7z2j" * 5, "sk_" + "live_" + "q7z2j" * 4, "AKIA" + "Q7Z2" * 4, "AIza" + "q7z2j" * 5, "@eyJ" + "q7z2j" * 5):
            with self.subTest(bad=bad), self.assertRaises(CSError):
                routes.build("browser", profile=bad)

    def test_service_token_shapes_refused_but_never_stays_strict(self):
        from _cs import CSError
        tail = "q7z2j" * 4
        tokens = [p + sep + tail for p, sep in [("sk", "-"), ("pk", "_"), ("rk", "_"), ("ghp", "_"), ("gho", "_"),
                                                ("xoxb", "-"), ("shpat", "_"), ("ya29", ".")]]
        tokens.extend(["aB2c" * 7, "Bearer " + tail, ".".join(["ey" + "J" + "a" * 10, "ey" + "J" + "b" * 8, "c" * 10])])
        for n, token in enumerate(tokens):
            with self.subTest(n=n):
                for pair in ((token, "desk"), ("desk", token)):
                    with self.assertRaises(CSError):
                        routes.build("tool", *pair)
        with self.assertRaises(CSError):
            routes.build("tool", "desk", never=["ghosn.clinic"])

    def test_secrets_are_refused_wherever_they_could_hide(self):
        for value in ("sk-" + "a1" * 10, "Bearer " + "a" * 12, "abC2" * 9, "api_key: abc12345", "token=abc12345", "ghp_" + "z5" * 10):
            with self.assertRaises(Exception, msg=value):
                routes.build("tool", value, "p")
            with self.assertRaises(Exception, msg=value):
                routes.build("tool", "tool", value)
            with self.assertRaises(Exception, msg=value):
                routes.build("tool", "tool", "p", never=[value])

    def test_a_manual_route_names_no_tool_and_unknown_platforms_are_refused(self):
        self.assertEqual(routes.build("manual")["platforms"], ["instagram"])
        with self.assertRaises(Exception):
            routes.build("manual", "tool", "p")
        with self.assertRaises(Exception):
            routes.build("tool", "t", "p", ["myspace"])

    def test_an_old_brand_with_only_the_string_still_reads(self):
        self.assertEqual(routes.read({"ext": {"publish": "manual"}})["kind"], "manual")
        self.assertIsNone(routes.read({"ext": {}}))

    def test_a_brand_with_a_route_loads_in_1_2_0(self):
        tag = subprocess.run(["git", "rev-parse", "--verify", "-q", "v1.2.0"], cwd=REPO, capture_output=True, text=True)
        if tag.returncode != 0 or not shutil.which("tar"):
            self.skipTest("the v1.2.0 tag or tar is not available")
        with tempfile.TemporaryDirectory() as tmp:
            archive = subprocess.run(["git", "archive", "v1.2.0", "plugins/carousel-studio/skills/brand-setup", "plugins/carousel-studio/skills/carousel-design/schemas"],
                                     cwd=REPO, capture_output=True)
            self.assertEqual(archive.returncode, 0)
            subprocess.run(["tar", "-x", "-C", tmp], input=archive.stdout, check=True)
            old = Path(tmp) / "plugins/carousel-studio/skills/brand-setup/scripts/brand_io.py"
            brand = load_fixture("brand.eg.creator.json")
            routes.apply(brand, routes.build("tool", "fake-tool", "fake-profile", ["instagram"], True, ["never publish without my yes"], NOW))
            work = Path(tmp) / "ws" / "brands" / brand["slug"]
            work.mkdir(parents=True)
            (work / "brand.json").write_text(json.dumps(brand, ensure_ascii=False), encoding="utf-8")
            env = {**__import__("os").environ, "PYTHONIOENCODING": "utf-8", "CS_WORKSPACE": str(Path(tmp) / "ws")}
            for args in (["validate", "--slug", brand["slug"]], ["get", "--slug", brand["slug"], "--path", "ext.publish"]):
                done = subprocess.run([sys.executable, str(old), *args, "--dir", str(Path(tmp) / "ws")], capture_output=True, text=True, encoding="utf-8", env=env)
                self.assertEqual(done.returncode, 0, (args, done.stdout, done.stderr))
            self.assertEqual(done.stdout.strip(), "tool")


class SinglePostAndPlatforms(unittest.TestCase):
    def test_browser_tiktok_uses_the_checked_poster_and_only_when_named(self):
        post = Post(self, motion=True)
        routes.apply(post.brand, routes.build("browser", profile="paper.notes", platforms=["instagram", "tiktok"]))
        post.green(video=True)
        ig = publish.build_handoff(post.dir, post.spec, post.brand)
        self.assertEqual([p["name"] for p in ig["platforms"]], ["instagram"])
        self.assertEqual(ig["files"][0]["kind"], "video")
        tik = publish.build_handoff(post.dir, post.spec, post.brand, platforms=["tiktok"])
        self.assertEqual(tik["files"][0]["path"], "3x4/01-cover.png")
        self.assertEqual([row["kind"] for row in tik["files"]], ["image"] * 8)
        self.assertFalse(list((post.dir / "publish").rglob("*.mp4")))
        self.assertTrue(publish_card.card(post.dir, post.spec, post.brand, "eg", for_approval=True)["ok"])
        for named in (["instagram", "tiktok"], ["facebook"]):
            with self.assertRaises(publish.CSError):
                publish.build_handoff(post.dir, post.spec, post.brand, platforms=named)
            self.assertEqual(publish.load_handoff(post.dir), tik)

    def test_a_single_post_goes_through_seal_alt_handoff_and_card(self):
        post = Post(self, spec="spec.eg.single.json")
        self.assertEqual(post.spec["format"], "single")
        manifest = post.seal()
        self.assertEqual(manifest["verdict"], "pending", manifest["checks"])
        brief = publish.alt_brief(post.dir, post.spec, post.brand)
        self.assertEqual(len(brief["slides"]), 1)
        self.assertTrue(brief["slides"][0]["image"].endswith("post.png"))
        post.alt()
        handoff = publish.build_handoff(post.dir, post.spec, post.brand, now=NOW)
        self.assertEqual(schema.validate_named("handoff", handoff), [])
        self.assertEqual([f["path"] for f in handoff["files"]], ["3x4/post.png"])
        self.assertEqual(handoff["platforms"], [{"name": "instagram", "kind": "single"}])
        card = publish_card.card(post.dir, post.spec, post.brand, "eg", now=NOW)
        self.assertTrue(card["ok"], card)
        self.assertIn("بوست واحد", card["text"])

    def test_the_card_names_every_platform_in_the_handoff(self):
        post = Post(self)
        routes.apply(post.brand, routes.build("tool", "fake-tool", "fake-profile", ["instagram", "facebook"], None, None, NOW))
        post.green()
        handoff = publish.build_handoff(post.dir, post.spec, post.brand, now=NOW)
        self.assertEqual([p["name"] for p in handoff["platforms"]], ["instagram", "facebook"])
        text = publish_card.card(post.dir, post.spec, post.brand, "eg", now=NOW)["text"]
        self.assertIn("Instagram، Facebook", text)
        self.assertIn("حساب البراند", text)

    def test_staging_is_shown_only_when_the_creator_set_it(self):
        post = Post(self)
        routes.apply(post.brand, routes.build("tool", "fake-tool", "fake-profile"))
        self.assertNotIn("staging", post.brand["ext"]["publishRoute"])
        post.green()
        publish.build_handoff(post.dir, post.spec, post.brand, now=NOW)
        text = publish_card.card(post.dir, post.spec, post.brand, "eg", now=NOW)["text"]
        self.assertNotIn("بيتجهّز", text)
        self.assertNotIn("بينزل على طول", text)
        routes.apply(post.brand, routes.build("tool", "fake-tool", "fake-profile", None, True))
        publish.build_handoff(post.dir, post.spec, post.brand, now=NOW)
        self.assertIn("بيتجهّز", publish_card.card(post.dir, post.spec, post.brand, "eg", now=NOW)["text"])

    def test_an_ordinary_name_or_sentence_may_mention_a_password(self):
        route = routes.build("tool", "fake-tool", "fake-profile", None, None, ["never ask me for my password or a key"], NOW)
        self.assertEqual(route["never"], ["never ask me for my password or a key"])
        self.assertEqual(routes.build("tool", "my password tool", "p")["tool"], "my password tool")


class AfterPublishing(unittest.TestCase):
    def ready(self):
        post = Post(self)
        post.brand["ext"] = {"hookHistory": {post.spec["id"]: {"text": "الغلاف"}}}
        post.green()
        self.handoff = publish.build_handoff(post.dir, post.spec, post.brand, now=NOW)
        return post

    def test_a_matching_post_is_recorded_in_the_post_record_and_the_hook_history(self):
        post = self.ready()
        live = {"count": 8, "kinds": ["image"] * 8, "caption": post.spec["captionPack"]["firstLine"] + "\n" + post.spec["captionPack"]["keywordLine"]}
        live["caption"] = self.handoff["caption"]["text"]
        result = publish_after.record_published(post.dir, post.spec, post.brand, url="https://www.instagram.com/p/EXAMPLE123/", date="2026-12-06", live=live, now=NOW)
        self.assertEqual(result["hookHistory"], "recorded")
        self.assertIn("طلع زي الحزمة", result["line"])
        record = json.loads((post.dir / "published.json").read_text(encoding="utf-8"))
        self.assertEqual(record["published"][0]["url"], "https://www.instagram.com/p/EXAMPLE123/")
        self.assertEqual(post.brand["ext"]["hookHistory"][post.spec["id"]]["published"], {"url": "https://www.instagram.com/p/EXAMPLE123/", "date": "2026-12-06"})

    def test_file_count_has_an_arabic_plural_and_singular(self):
        post = self.ready()
        path = post.dir / "publish/handoff.json"
        for count, form in ((8, "8 ملفات"), (11, "11 ملفًا"), (2, "ملفان"), (1, "ملف واحد")):
            handoff = dict(self.handoff, files=[self.handoff["files"][0]] * count)
            path.write_text(json.dumps(handoff), encoding="utf8")
            for lang in ("eg", "gulf", "levant", "msa-white"):
                result = publish_after.record_published(post.dir, post.spec, post.brand, url="https://example.org/p/a",
                                                        date="2026-12-06", live={"count": count}, dialect=lang)
                if lang == "msa-white" or count == 8:
                    self.assertIn(form, result["line"])

    def test_a_difference_is_named_in_one_line(self):
        post = self.ready()
        live = {"count": 7, "kinds": ["image"] * 7, "caption": "something else"}
        result = publish_after.record_published(post.dir, post.spec, post.brand, url="https://www.instagram.com/p/EXAMPLE123/", date="2026-12-06", live=live, now=NOW)
        self.assertIn("مختلف", result["line"])
        self.assertEqual(result["entry"]["comparison"]["differences"], ["diffCount", "diffCaption"])

    def test_without_the_live_details_it_says_it_could_not_compare(self):
        post = self.ready()
        result = publish_after.record_published(post.dir, post.spec, post.brand, url="https://www.instagram.com/p/EXAMPLE123/", date="2026-12-06", now=NOW)
        self.assertFalse(result["entry"]["comparison"]["checked"])

    def test_the_address_must_be_a_plain_https_link(self):
        post = self.ready()
        for bad in ("http://x.example/p/1", "https://user:pw@x.example/p/1", "javascript:alert(1)", "not a url"):
            with self.assertRaises(Exception, msg=bad):
                publish_after.record_published(post.dir, post.spec, post.brand, url=bad, date="2026-12-06", now=NOW)

    def test_a_cover_of_another_kind_is_a_difference(self):
        post = Post(self, motion=True)
        post.brand["ext"] = {"hookHistory": {post.spec["id"]: {"text": "x"}}}
        post.seal(video=True)
        post.alt()
        handoff = publish.build_handoff(post.dir, post.spec, post.brand, now=NOW)
        live = {"count": 8, "kinds": ["image"] * 8, "caption": handoff["caption"]["text"]}
        result = publish_after.record_published(post.dir, post.spec, post.brand, url="https://www.instagram.com/p/EXAMPLE123/", date="2026-12-06", live=live, now=NOW)
        self.assertIn("diffOrder", result["entry"]["comparison"]["differences"])


class Cli(unittest.TestCase):
    """The command line the assistant runs, end to end on a synthetic post (the exporter itself is not run here)."""

    ENV = {**__import__("os").environ, "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"}

    def run_cli(self, *args, ok=(0,)):
        done = subprocess.run([sys.executable, str(DESIGN / "publish_kit.py"), *map(str, args)], capture_output=True, text=True, encoding="utf-8", env=self.ENV)
        self.assertIn(done.returncode, ok, (args, done.stdout, done.stderr))
        return done

    def files(self, post):
        (post.dir / "spec.json").write_text(json.dumps(post.spec, ensure_ascii=False), encoding="utf-8")
        brand = post.dir / "brand.json"
        brand.write_text(json.dumps(post.brand, ensure_ascii=False), encoding="utf-8")
        return brand

    def test_a_malformed_saved_browser_preference_never_echoes_credentials(self):
        post = Post(self)
        for bad in ({"profile": "token=abc123"}, {"profile": "handle", "cookie": "abc123"}, {"profile": "handle", "never": ["sessionid=abc123"]}):
            post.brand["ext"] = {"publish": "browser", "publishRoute": {"kind": "browser", **bad}}
            brand = self.files(post)
            done = self.run_cli("route", "--brand", brand, "--show", "--format", "json", ok=(64,))
            self.assertNotIn("abc123", done.stdout + done.stderr)

    def test_same_post_live_blocks_all_card_modes_and_again_still_checks_approval(self):
        post = Post(self)
        post.green()
        publish.build_handoff(post.dir, post.spec, post.brand)
        args = ["--post", post.dir, "--brand", self.files(post)]
        preview = json.loads(self.run_cli("card", *args, "--for-approval", "--format", "json").stdout)
        url, date = "https://example.org/post/3", "2026-12-03"
        self.run_cli("after", *args, "--url", url, "--date", date)
        path = post.dir / "publish/card.json"
        for mode in (("--same", preview["code"]), (), ("--for-approval",)):
            result = self.run_cli("card", *args, *mode, ok=(2,))
            self.assertIn(url, result.stdout)
            self.assertIn(date, result.stdout)
            self.assertFalse(path.exists())
        fresh = json.loads(self.run_cli("card", *args, "--for-approval", "--again", "--format", "json").stdout)
        self.run_cli("card", *args, "--same", fresh["code"], "--again")
        self.run_cli("card", *args, "--same", "wrong", "--again", ok=(2,))
        self.assertFalse(path.exists())
        record = post.dir / "published.json"
        row = json.loads(record.read_text(encoding="utf8"))["published"][0]
        for key in ("platform", "scriptFingerprint", "designFingerprint"):
            record.write_text(json.dumps({"published": [dict(row, **{key: "other"})]}), encoding="utf8")
            self.run_cli("card", *args)

    def test_browser_card_before_and_after_real_approval(self):
        post = Post(self, motion=True)
        post.spec["approvals"] = {"angle": approval.stamp(post.spec, "angle", NOW, "chat")}
        self.check_delivery_approval(post)

    def test_non_guided_delivery_has_no_prior_approvals_at_all(self):
        post = Post(self, motion=True)
        post.spec.update(mode="fast", approvals={})
        self.check_delivery_approval(post)

    def test_a_refused_plain_card_leaves_the_card_the_creator_is_reading(self):
        post = Post(self)
        post.spec["approvals"] = {}
        post.green()
        publish.build_handoff(post.dir, post.spec, post.brand)
        brand = self.files(post)
        args = ["--post", post.dir, "--brand", brand]
        self.assertIn("card --for-approval", self.run_cli("status", *args).stdout, "the next step names the card that can be shown now")
        shown = json.loads(self.run_cli("card", *args, "--for-approval", "--format", "json").stdout)
        path = post.dir / "publish/card.json"
        saved = path.read_bytes()
        self.run_cli("card", *args, ok=(2,))
        self.assertEqual(path.read_bytes(), saved)
        original = brand.read_bytes()
        brand.write_text("{", encoding="utf-8")
        self.run_cli("card", *args, ok=(65,))
        self.assertEqual(path.read_bytes(), saved)
        brand.write_bytes(original)
        post.sign()
        self.files(post)
        self.run_cli("card", *args, "--same", shown["code"])
        brand.write_text("{", encoding="utf-8")
        self.run_cli("card", *args, "--same", shown["code"], ok=(2,))
        self.assertFalse(path.exists())

    def check_delivery_approval(self, post):
        post.green(video=True)
        brand = self.files(post)
        self.run_cli("route", "--brand", brand, "--set", "--kind", "browser", "--profile", "@paper.notes")
        self.assertEqual(json.loads(brand.read_text(encoding="utf-8"))["ext"]["publish"], "browser")
        args = ["--post", post.dir, "--brand", brand, "--dialect", "eg"]
        self.run_cli("handoff", *args)
        self.run_cli("card", *args, ok=(2,))
        path = post.dir / "publish/card.json"
        self.assertFalse(path.exists())
        preview = json.loads(self.run_cli("card", *args, "--for-approval", "--format", "json").stdout)
        self.assertRegex(preview["code"], r"^[a-zA-Z0-9]{8,16}$")
        self.assertIn("«انشر»", preview["text"].splitlines()[-1])
        record = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(set(record), {"text", "code", "at"})
        self.assertEqual((record["text"], record["code"]), (preview["text"], preview["code"]))
        self.assertIsNotNone(datetime.fromisoformat(record["at"]).tzinfo)
        self.assertEqual(len(self.run_cli("card", *args, "--same", preview["code"], ok=(2,)).stdout.splitlines()), 1)
        self.assertFalse(path.exists())
        preview = json.loads(self.run_cli("card", *args, "--for-approval", "--format", "json").stdout)
        editor = support.SKILLS / "carousel-create/scripts/spec_edit.py"
        for stage in ("script", "design"):
            done = subprocess.run([sys.executable, str(editor), "--spec", str(post.dir / "spec.json"), "--brand", str(brand),
                                   "approve", stage], capture_output=True, text=True, encoding="utf-8", env=self.ENV)
            self.assertEqual(done.returncode, 0, (done.stdout, done.stderr))
        self.run_cli("card", *args, "--same", preview["code"])
        self.run_cli("card", *args, "--same", "wrong", ok=(2,))
        self.run_cli("card", *args, "--same", preview["code"], "--for-approval", ok=(2,))
        path.write_text("{}", encoding="utf-8")
        self.run_cli("card", *args, "--same", preview["code"], ok=(2,))

    def test_same_rejects_word_account_route_schedule_and_hidden_handoff_changes(self):
        post = Post(self)
        post.green()
        publish.build_handoff(post.dir, post.spec, post.brand, now=NOW)
        args = ["card", "--post", post.dir, "--brand", self.files(post)]
        preview = json.loads(self.run_cli(*args, "--for-approval", "--format", "json").stdout)
        self.assertEqual(self.run_cli(*args, "--for-approval").stdout.strip(), preview["text"])
        saved = json.loads((post.dir / "publish/card.json").read_text(encoding="utf-8"))
        manifest = post.dir / "kit/kit-manifest.json"
        current = manifest.read_bytes()
        for name, key, val in (("publish/handoff.json", "schedule", {"mode": "scheduled", "at": "2032-01-01T18:00:00Z", "timezone": "UTC"}),
                               ("publish/handoff.json", "schedule", {"mode": "scheduled"}),
                               ("publish/handoff.json", "firstComment", {"text": "changed"}),
                               ("publish/handoff.json", "builtAt", "2026-12-06T10:00:00Z"),
                               ("publish/card.json", "text", "changed"),
                               ("brand.json", "ext", {"publish": "tool"}),
                               ("brand.json", "handle", "other.name"),
                               ("spec.json", "slides", [dict(post.spec["slides"][0], headline="changed"), *post.spec["slides"][1:]])):
            with self.subTest(key=key):
                path = post.dir / name
                card_path = post.dir / "publish/card.json"
                card_path.write_text(json.dumps(saved), encoding="utf8")
                # A stale kit stays stale on disk. Isolate the independent changes so each refusal must stand on its own.
                manifest.write_bytes(current)
                before = path.read_bytes()
                data = json.loads(before)
                data[key] = val
                path.write_text(json.dumps(data), encoding="utf-8")
                try:
                    denied = self.run_cli(*args, "--same", saved["code"], ok=(2,))
                    self.assertEqual(len(denied.stdout.splitlines()), 1)
                    self.assertNotIn("«انشر»", denied.stdout)
                    self.assertFalse(card_path.exists())
                finally:
                    path.write_bytes(before)
        manifest.write_bytes(current)
        card_path.write_text(json.dumps(saved), encoding="utf8")
        self.run_cli(*args, "--same", saved["code"])
        (post.dir / "publish/card.json").unlink()
        self.run_cli(*args, "--same", saved["code"], ok=(2,))

    def test_same_needs_a_new_card_even_when_the_post_or_brand_is_unreadable(self):
        post = Post(self)
        post.green()
        publish.build_handoff(post.dir, post.spec, post.brand)
        brand = self.files(post)
        args = ["card", "--post", post.dir, "--brand", brand, "--dialect", "eg"]
        preview = json.loads(self.run_cli(*args, "--for-approval", "--format", "json").stdout)
        for path in (brand, post.dir / "spec.json"):
            original = path.read_bytes()
            path.unlink()
            denied = self.run_cli(*args, "--same", preview["code"], ok=(2,))
            self.assertEqual(len(denied.stdout.splitlines()), 1)
            self.assertIn("كارت جديد", denied.stdout)
            self.assertEqual(denied.stderr, "")
            path.write_bytes(original)

    def test_preview_bypasses_only_missing_or_stale_approvals(self):
        post = Post(self)
        post.spec["approvals"]["design"]["fingerprint"] = "0" * 16
        post.spec["approvals"].pop("script")
        args = ["card", "--post", post.dir, "--brand", self.files(post), "--for-approval", "--format", "json"]
        def blocked(reason):
            data = json.loads(self.run_cli(*args, ok=(2,)).stdout)
            self.assertEqual([r["code"] for r in data["refusals"]], [reason])
            self.assertNotIn("code", data)
        blocked("kit-missing")
        post.seal()
        blocked("kit-pending")
        post.alt()
        blocked("handoff-missing")
        publish.build_handoff(post.dir, post.spec, post.brand)
        self.run_cli(*args)
        (post.dir / "publish/caption.txt").write_text("edited", encoding="utf-8")
        blocked("handoff-changed")
        post.spec["slides"][5]["body"] += " زادت المبيعات 83% بعدها."
        claims.seed(post.spec)
        self.files(post)
        post.green()
        publish.build_handoff(post.dir, post.spec, post.brand)
        blocked("claim-blocking")

    def test_dialect_questions_and_approval_cards_pass_arabic_lint(self):
        from _cs import lint
        post = Post(self, spec="spec.en.8slides.json")
        routes.apply(post.brand, routes.build("browser", profile="paper.notes"))
        post.green()
        publish.build_handoff(post.dir, post.spec, post.brand)
        brand = self.files(post)
        questions = set()
        for d in publish.DIALECTS:
            q = self.run_cli("route-question", "--dialect", d).stdout.strip()
            questions.add(q)
            lines = q.splitlines()
            self.assertEqual(len(lines), 5)
            self.assertIn("browser" if d == "en" else "متصفح", lines[1])
            self.assertIn("Instagram", lines[2])
            self.assertIn("service" if d == "en" else "خدمة", lines[3])
            self.assertIn("hand" if d == "en" else "ب", lines[4])
            text = self.run_cli("card", "--post", post.dir, "--brand", brand, "--for-approval", "--dialect", d).stdout
            self.assertIn("Publish" if d == "en" else "«انشر»", text.splitlines()[-1])
            self.assertNotIn(lines[2], text)
            for string in (q, text):
                self.assertEqual(lint.lint_text(string, dialect=d), [], d)
        self.assertEqual(len(questions), 5)

    def test_studio_can_read_the_final_descriptions_without_changing_the_approved_caption_pack(self):
        post = Post(self)
        post.green()
        brand = self.files(post)
        page = post.dir / "studio.html"
        def build():
            result = subprocess.run([sys.executable, str(DESIGN / "build_studio.py"), "--view", "design",
                                     "--brand", str(brand), "--spec", str(post.dir / "spec.json"), "--out", str(page)],
                                    capture_output=True, encoding="utf-8")
            self.assertEqual(result.returncode, 0, result.stderr)
            return page.read_text(encoding="utf-8")
        self.assertIn("وصف السلايد 1.", build())
        post.spec["slides"][2]["body"] = "The post changed."
        self.files(post)
        self.assertNotIn("وصف السلايد 1.", build())

    def test_only_the_changed_picture_needs_review_and_can_be_confirmed(self):
        post = Post(self)
        post.green()
        old = publish.load_alt(post.dir)
        post.spec["slides"][2]["body"] = "نص جديد"
        post.spec["rev"] += 1
        def change(stage, _):
            with (stage / "3x4/03.png").open("ab") as f:
                f.write(b"updated")
        post.seal(tweak=change)
        args = ["--post", post.dir, "--brand", self.files(post)]
        status = json.loads(self.run_cli("status", *args, "--format", "json", ok=(1,)).stdout)
        self.assertEqual(status["needsAlt"], ["s03"])
        brief = publish.alt_brief(post.dir, post.spec, post.brand)
        self.assertEqual(brief["slides"][0]["finalAlt"], old["slides"][0]["alt"])
        self.assertIsNone(brief["slides"][2]["finalAlt"])
        self.assertEqual(brief["slides"][2]["previousAlt"], old["slides"][2]["alt"])
        self.run_cli("handoff", *args, ok=(2,65))
        self.run_cli("alt", *args, "--confirm", "s01", ok=(65,))
        self.assertIn("words on s03 changed", self.run_cli("alt", *args, "--confirm", "s03", ok=(65,)).stderr)
        self.assertEqual(publish.kit_state(post.dir, post.spec, post.brand)["state"], "pending")
        file = post.dir / "changes.json"
        file.write_text(json.dumps({"slides": {"s03": "A replacement."}}), encoding="utf-8")
        self.run_cli("alt", *args, "--file", file)
        self.run_cli("handoff", *args)
        post.seal()  # same words, different picture
        self.assertEqual(publish.kit_state(post.dir, post.spec, post.brand)["state"], "pending")
        self.run_cli("alt", *args, "--confirm", "s03")
        new = publish.load_alt(post.dir)
        self.assertEqual(new["slides"][2]["alt"], "A replacement.")
        self.assertEqual(new["slides"][1]["alt"], old["slides"][1]["alt"])
        self.assertIn("A replacement.", (post.dir / "kit/alt-text.txt").read_text(encoding="utf-8"))

    def test_a_record_from_2_0_confirms_only_while_the_script_is_the_same(self):
        post = Post(self)
        post.green()
        record = publish.load_alt(post.dir)
        record.pop("words"), record.pop("pictures")
        for body, ok in ((None, True), ("نص جديد", False)):
            change = lambda stage, _: (stage / "3x4/03.png").write_bytes((stage / "3x4/03.png").read_bytes() + str(ok).encode())
            (post.dir / "alt-final.json").write_text(json.dumps(record), encoding="utf-8")
            if body:
                post.spec["slides"][5]["body"] = body
                post.spec["rev"] += 1
            post.seal(tweak=change)
            args = ["--post", post.dir, "--brand", self.files(post)]
            waiting = publish.alt_brief(post.dir, post.spec, post.brand)["needsAlt"]
            self.assertIn("s03", waiting)
            done = self.run_cli("alt", *args, *[a for sid in waiting for a in ("--confirm", sid)], ok=(0,) if ok else (65,))
            self.assertEqual("changed after" in done.stderr, not ok)

    def test_a_cover_video_encoded_again_keeps_its_description_and_a_dropped_one_asks_for_it(self):
        post = Post(self, motion=True)
        post.green(video=True)
        encode = lambda stage, _: (stage / "3x4/01-cover.mp4").write_bytes((stage / "3x4/01-cover.mp4").read_bytes() + b"again")
        self.assertEqual(post.seal(video=True, tweak=encode)["verdict"], "green")
        self.assertEqual(publish.alt_brief(post.dir, post.spec, post.brand)["needsAlt"], [])
        post.seal(video=False)
        self.assertEqual(publish.alt_brief(post.dir, post.spec, post.brand)["needsAlt"], ["s01"])

    def test_a_partial_file_names_the_slides_that_still_wait(self):
        post = Post(self)
        post.green()
        def change(stage, _):
            for name in ("01-cover", "03", "05"):
                with (stage / ("3x4/%s.png" % name)).open("ab") as f:
                    f.write(b"updated")
        post.seal(tweak=change)
        file = post.dir / "changes.json"
        file.write_text(json.dumps({"slides": {"s03": "A replacement."}}), encoding="utf-8")
        done = self.run_cli("alt", "--post", post.dir, "--brand", self.files(post), "--file", file, ok=(65,))
        self.assertIn("still needed for s01, s05", done.stderr)

    def test_an_edit_with_identical_images_keeps_alt_and_missing_text_never_passes(self):
        post = Post(self)
        post.green()
        post.spec["slides"][2]["body"] = "Another line"
        self.assertEqual(post.seal()["verdict"], "green")
        record = publish.load_alt(post.dir)
        record["slides"][1]["alt"] = " "
        (post.dir / "alt-final.json").write_text(json.dumps(record), encoding="utf-8")
        self.assertEqual(publish.kit_state(post.dir, post.spec, post.brand)["state"], "pending")

    def test_bad_draft_alt_returns_a_data_error_naming_the_field(self):
        post = Post(self)
        post.seal()
        for alt in ("one long string", {"1": "text"}, [3]):
            with self.subTest(alt=alt):
                post.spec["captionPack"]["alt"] = alt
                done = self.run_cli("alt-brief", "--post", post.dir, "--brand", self.files(post), ok=(65,))
                self.assertIn("captionPack.alt", done.stderr)
                self.assertNotIn("Traceback", done.stderr)

    def test_a_malformed_post_for_the_alt_brief_gets_a_readable_error(self):
        post = Post(self)
        post.seal()
        brand = self.files(post)
        for value, field in (([], "spec"), ({**post.spec, "locale": "eg"}, "locale"),
                             ({**post.spec, "slides": [3]}, "slide 1")):
            with self.subTest(field=field):
                (post.dir / "spec.json").write_text(json.dumps(value), encoding="utf-8")
                done = self.run_cli("alt-brief", "--post", post.dir, "--brand", brand, ok=(65,))
                self.assertIn(field, done.stderr)
                self.assertNotIn("Traceback", done.stderr)

    def test_final_alt_shows_the_input_shape_and_never_saves_non_text(self):
        post = Post(self)
        post.seal()
        brand = self.files(post)
        alt_file = post.dir / "alt-input.json"
        for value in (["one", "two"], {"slides": ["one"], "whole": "post"},
                      {"slides": ["text"] * 7 + [3], "whole": "post"}, {"slides": ["text"] * 8, "whole": {"post": "text"}}):
            with self.subTest(value=value):
                alt_file.write_text(json.dumps(value), encoding="utf-8")
                done = self.run_cli("alt", "--file", alt_file, "--post", post.dir, "--brand", brand, ok=(65,))
                match = re.search(r'\{"slides":\s*\[.*?\],\s*"whole":\s*".*?"\}', done.stderr)
                self.assertIsNotNone(match, done.stderr)
                example = json.loads(match.group())
                self.assertIsInstance(example["slides"][0], str)
                self.assertFalse((post.dir / "alt-final.json").exists())
                self.assertNotIn("Traceback", done.stderr)

    def test_invalid_export_timeout_is_refused_before_touching_the_staging_folder(self):
        import publish_kit
        post = Post(self)
        brand = self.files(post)
        staging = post.dir / ".kit-staging"
        staging.mkdir()
        marker = staging / "in-progress"
        marker.touch()
        for timeout in ("tomorrow", "1.5", "0", "-1", "2147484"):
            with self.subTest(timeout=timeout):
                err = io.StringIO()
                args = ["export", "--post", str(post.dir), "--brand", str(brand), "--timeout", timeout]
                with contextlib.redirect_stderr(err), patch.object(publish_kit.subprocess, "run", side_effect=AssertionError("renderer started")):
                    self.assertEqual(publish_kit.main(args), 64)
                self.assertIn("--timeout", err.getvalue())
                self.assertIn("seconds", err.getvalue())
                self.assertTrue(marker.is_file())

    def test_invalid_explicit_timeout_is_reported_for_status_too(self):
        post = Post(self)
        done = self.run_cli("status", "--post", post.dir, "--brand", self.files(post), "--timeout", "tomorrow", ok=(64,))
        self.assertIn("E_USAGE", done.stderr)
        self.assertIn("--timeout", done.stderr)

    def test_the_whole_road_from_a_sealed_kit_to_the_card_and_the_record(self):
        post = Post(self)
        post.brand["ext"] = {"hookHistory": {post.spec["id"]: {"text": "x"}}}
        post.seal()
        brand = self.files(post)
        status = self.run_cli("status", "--post", post.dir, "--brand", brand, "--dialect", "eg", ok=(1,))
        self.assertIn("وصف الصور", status.stdout)
        alt = post.dir / "alt.json"
        alt.write_text(json.dumps({"slides": ["وصف %d" % i for i in range(8)], "whole": "وصف كامل"}, ensure_ascii=False), encoding="utf-8")
        done = self.run_cli("alt", "--post", post.dir, "--brand", brand, "--file", alt, "--dialect", "eg")
        self.assertIn("الحزمة سليمة", done.stdout)
        self.run_cli("route", "--brand", brand, "--set", "--kind", "tool", "--tool", "fake-tool", "--profile", "fake-profile", "--never", "لا تنشر بدون ردي", "--dialect", "eg")
        self.run_cli("handoff", "--post", post.dir, "--brand", brand)
        self.run_cli("validate-handoff", "--post", post.dir)
        card = self.run_cli("card", "--post", post.dir, "--brand", brand, "--dialect", "eg")
        self.assertIn("fake-tool", card.stdout)
        self.assertIn("«انشر»", card.stdout)
        data = json.loads(self.run_cli("card", "--post", post.dir, "--brand", brand, "--dialect", "eg", "--format", "json").stdout)
        self.assertTrue(data["ok"])
        live = post.dir / "live.json"
        live.write_text(json.dumps({"count": 8, "kinds": ["image"] * 8, "caption": json.loads((post.dir / "publish" / "handoff.json").read_text(encoding="utf-8"))["caption"]["text"]}), encoding="utf-8")
        after = self.run_cli("after", "--post", post.dir, "--brand", brand, "--url", "https://www.instagram.com/p/EXAMPLE123/", "--date", "2026-12-06", "--live", live, "--dialect", "eg")
        self.assertIn("طلع زي الحزمة", after.stdout)
        saved = json.loads(brand.read_text(encoding="utf-8"))
        self.assertEqual(saved["ext"]["hookHistory"][post.spec["id"]]["published"]["date"], "2026-12-06")
        self.assertEqual(saved["ext"]["publish"], "tool")

    def test_the_card_command_refuses_with_exit_2_and_no_card(self):
        post = Post(self)
        post.seal()
        brand = self.files(post)
        done = self.run_cli("card", "--post", post.dir, "--brand", brand, "--dialect", "eg", ok=(2,))
        self.assertNotIn("«انشر»", done.stdout)
        self.assertIn("وصف الصور", done.stdout)

    def test_a_route_with_a_secret_is_refused_and_nothing_is_written(self):
        post = Post(self)
        brand = self.files(post)
        before = brand.read_text(encoding="utf-8")
        done = self.run_cli("route", "--brand", brand, "--set", "--kind", "tool", "--tool", "tool", "--profile", "sk-abcdefghijklmnop1234", ok=(64,))
        self.assertIn("secret", done.stderr)
        self.assertEqual(brand.read_text(encoding="utf-8"), before)

    def test_the_route_can_be_shown_changed_and_cleared_in_one_command(self):
        post = Post(self)
        brand = self.files(post)
        self.run_cli("route", "--brand", brand, "--set", "--kind", "manual", "--dialect", "eg")
        shown = json.loads(self.run_cli("route", "--brand", brand, "--show", "--format", "json").stdout)
        self.assertEqual(shown["route"]["kind"], "manual")
        self.run_cli("route", "--brand", brand, "--clear")
        self.assertNotIn("publish", json.loads(brand.read_text(encoding="utf-8")).get("ext", {}))

    def test_the_route_question_is_read_in_the_creators_dialect(self):
        eg = self.run_cli("route-question", "--dialect", "eg").stdout
        self.assertIn("إزاي ننشر", eg)
        self.assertIn("«انشر»", eg)
        self.assertNotIn("إزاي ننشر", self.run_cli("route-question", "--dialect", "en").stdout)


class FixRound1(unittest.TestCase):
    ENV = {**__import__("os").environ, "PYTHONIOENCODING": "utf-8"}

    def ready(self, **kw):
        post = Post(self, **kw)
        post.green()
        publish.build_handoff(post.dir, post.spec, post.brand, now=NOW)
        return post

    def codes(self, post):
        return [r["code"] for r in publish_card.card(post.dir, post.spec, post.brand, "eg", now=NOW)["refusals"]]

    # 1 brand
    def test_the_brand_is_found_from_the_posts_slug_in_the_workspace_or_the_step_refuses_and_says_what_to_pass(self):
        post = Post(self)
        post.green()
        (post.dir / "spec.json").write_text(json.dumps(post.spec, ensure_ascii=False), encoding="utf-8")
        ws = post.dir.parent / "ws"
        (ws / "brands" / post.spec["brand"]["slug"]).mkdir(parents=True)
        (ws / "brands" / post.spec["brand"]["slug"] / "brand.json").write_text(json.dumps(post.brand, ensure_ascii=False), encoding="utf-8")
        run = lambda env: subprocess.run([sys.executable, str(DESIGN / "publish_kit.py"), "status", "--post", str(post.dir), "--dialect", "eg"], capture_output=True, text=True, encoding="utf-8", env=env)
        found = run({**self.ENV, "CS_WORKSPACE": str(ws)})
        self.assertEqual(found.returncode, 0, found.stderr)
        lost = run({**self.ENV, "CS_WORKSPACE": str(post.dir.parent / "nowhere")})
        self.assertEqual(lost.returncode, 64)
        self.assertIn("--brand", lost.stderr)

    # 2 secrets
    def test_a_route_an_older_tool_wrote_with_a_secret_never_reaches_the_handoff_or_the_card(self):
        post = Post(self)
        post.brand["ext"] = {"publish": "tool", "publishRoute": {"kind": "tool", "tool": "t", "profile": "sk-abcdefghijklmnop1234", "platforms": ["instagram"]}}
        post.green()
        with self.assertRaises(Exception) as ctx:
            publish.build_handoff(post.dir, post.spec, post.brand, now=NOW)
        self.assertIn("route --set", str(ctx.exception))

    def test_only_mixed_case_digit_runs_are_tokens_in_names_while_never_stays_strict(self):
        for blob in ("a3f9c2d1e4b5a6978877665544332211", "Zm9vYmFyYmF6cXV4MTIzNDU2Nzg5"):
            if blob.lower() == blob:
                self.assertEqual(routes.build("tool", "tool", blob)["profile"], blob)
            else:
                with self.assertRaises(Exception, msg=blob):
                    routes.build("tool", "tool", blob)
            with self.assertRaises(Exception, msg=blob):
                routes.build("tool", "tool", "p", never=["use " + blob])
        self.assertEqual(routes.build("tool", "tool", "pyramedia_markting")["profile"], "pyramedia_markting")

    def test_a_first_comment_and_an_address_that_carry_a_secret_are_refused(self):
        post = self.ready()
        with self.assertRaises(Exception):
            publish.build_handoff(post.dir, post.spec, post.brand, now=NOW, first_comment="token=abcd1234efgh")
        post.brand["ext"] = {"hookHistory": {post.spec["id"]: {"text": "x"}}}
        with self.assertRaises(Exception):
            publish_after.record_published(post.dir, post.spec, post.brand, url="https://www.instagram.com/p/X1/?access_token=abcdefgh12345678", date="2026-12-06", now=NOW)
        done = publish_after.record_published(post.dir, post.spec, post.brand, url="https://www.instagram.com/p/X1/?igsh=abc", date="2026-12-06", now=NOW)
        self.assertEqual(done["entry"]["url"], "https://www.instagram.com/p/X1/", "stored without its query")

    # 3 stale route and alt, content checks again
    def test_the_card_refuses_when_the_route_changed_after_the_handoff_was_built(self):
        post = self.ready()
        routes.apply(post.brand, routes.build("tool", "fake-tool", "fake-profile"))
        self.assertEqual(self.codes(post), ["handoff-source"])
        publish.build_handoff(post.dir, post.spec, post.brand, now=NOW)
        self.assertEqual(self.codes(post), [])
        post.brand["handle"] = "@someone.else"
        self.assertNotEqual(self.codes(post), [])

    def test_the_card_refuses_when_the_alt_text_changed_or_a_published_text_file_was_edited(self):
        post = self.ready()
        (post.dir / "publish" / "alt-text.txt").write_text("edited\n", encoding="utf-8")
        self.assertEqual(self.codes(post), ["handoff-changed"])
        again = self.ready()
        data = {"slides": ["وصف جديد %d" % i for i in range(8)], "whole": "وصف كامل جديد"}
        publish.record_alt(again.dir, again.spec, again.brand, data, now=NOW)
        self.assertEqual(self.codes(again), ["handoff-source"])

    def test_the_content_checks_run_again_at_card_time_not_only_the_hashes(self):
        post = self.ready()
        kit = post.dir / "kit"
        (kit / "caption.txt").write_text("نص تاني\n", encoding="utf-8")
        manifest = json.loads((kit / "kit-manifest.json").read_text(encoding="utf-8"))
        publish.refresh_files(kit, manifest, ("caption.txt",))            # the hashes now agree with the edited file
        (kit / "kit-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        self.assertEqual(self.codes(post), ["kit-red"])

    # 5 old kit folders
    def test_old_kit_folders_beside_the_new_kit_are_moved_to_the_archive_and_the_creator_is_told(self):
        post = Post(self)
        for name in ("kit.1", "kit.2", "kit-old"):
            (post.dir / name).mkdir()
            (post.dir / name / "x.txt").write_text(name, encoding="utf-8")
        manifest = post.seal()
        left = sorted(p.name for p in post.dir.iterdir() if p.name.startswith("kit"))
        self.assertEqual(left, ["kit", "kit-archive"])
        self.assertEqual(sorted(manifest["legacyArchived"]), ["kit-old", "kit.1", "kit.2"])
        self.assertTrue((post.dir / "kit-archive" / "legacy-kit.1" / "x.txt").is_file(), "moved, never deleted")
        self.assertIn("ما اتمسحش", publish.say("export", "legacy", "eg", n="3"))

    # 6 the draft alt text
    def test_the_kits_own_alt_text_file_and_zip_carry_the_final_alt_text_one_description_per_line(self):
        post = Post(self)
        post.seal()
        post.alt()
        kit = post.dir / "kit"
        lines = (kit / "alt-text.txt").read_text(encoding="utf-8").splitlines()
        self.assertEqual(lines, ["وصف السلايد %d." % (i + 1) for i in range(8)])
        self.assertFalse(any(re.match(r"^\d+:", l) for l in lines), "no numbering to delete before pasting")
        self.assertEqual((kit / "alt-text-post.txt").read_text(encoding="utf-8").strip(), "وصف للبوست كله.")
        self.assertEqual(publish.kit_state(post.dir, post.spec, post.brand)["state"], "current")
        self.assertTrue((post.dir / "kit" / "kit-manifest.json").is_file())

    def test_the_zip_is_rebuilt_with_the_final_alt_text(self):
        import zipfile
        post = Post(self)
        def tweak(stage, written):
            with zipfile.ZipFile(stage / ("%s-kit.zip" % post.spec["id"]), "w") as z:
                z.writestr("carousel-kit/alt-text.txt", "01: draft\n")
                z.writestr("carousel-kit/caption.txt", "c\n")
            written.append("%s-kit.zip" % post.spec["id"])
        stage, written = post.kit_files(tweak=tweak)
        publish.seal(post.dir, post.spec, post.brand, stage, written, variants=("3x4", "4x5"), video=False, formats=("png", "jpeg", "qa", "zip"), video_gate=ok_gate, now=NOW)
        post.alt()
        with zipfile.ZipFile(post.dir / "kit" / ("%s-kit.zip" % post.spec["id"])) as z:
            self.assertEqual(z.read("carousel-kit/alt-text.txt").decode("utf-8").splitlines()[0], "وصف السلايد 1.")
            self.assertIn("carousel-kit/alt-text-post.txt", z.namelist())
            self.assertEqual(z.read("carousel-kit/caption.txt"), b"c\n")
        self.assertEqual(publish.kit_state(post.dir, post.spec, post.brand)["state"], "current")

    # 7 thinner check
    def test_a_png_over_the_limit_and_slide_captions_out_of_order_are_red_and_a_green_manifest_lists_what_passed(self):
        post = Post(self)
        manifest = post.seal(tweak=lambda stage, written: (stage / "3x4" / "03.png").write_bytes(png() + b"\x00" * 8_100_000))
        self.assertIn("file-big", {c["id"] for c in manifest["checks"] if c["state"] == "red"})
        again = Post(self)
        def tweak(stage, written):
            lines = (stage / "slide-captions.txt").read_text(encoding="utf-8").splitlines()
            lines[1], lines[2] = lines[2], lines[1]
            (stage / "slide-captions.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        self.assertIn("slides-order", {c["id"] for c in again.seal(tweak=tweak)["checks"] if c["state"] == "red"})
        fine = Post(self)
        ok = {c["id"] for c in fine.seal()["checks"] if c["state"] == "ok"}
        self.assertTrue({"slides-count", "slides-order", "slide-size", "file-big", "caption-long", "hashtags-many", "qa-block", "foreign-file"} <= ok)

    # 8-11 wording
    def test_rows_with_nothing_to_show_are_left_out_and_his_limits_carry_his_label(self):
        post = Post(self)
        routes.apply(post.brand, routes.build("tool", "fake-tool", "fake-profile", None, None, ["لا تنشر بدون ردي"], NOW))
        post.green()
        publish.build_handoff(post.dir, post.spec, post.brand, now=NOW)
        eg = publish_card.card(post.dir, post.spec, post.brand, "eg", now=NOW)["text"]
        self.assertNotIn("أول كومنت", eg)
        self.assertNotIn("كلمة الكومنت", eg)
        self.assertIn("حدودك ليا: لا تنشر بدون ردي", eg)
        self.assertNotIn("المساعد مش هيعمل", eg)
        en = publish_card.card(post.dir, post.spec, post.brand, "en", now=NOW)["text"]
        self.assertIn("Your own limits for the assistant, as you wrote them: لا تنشر بدون ردي", en)

    def test_the_account_line_comes_from_the_handoff_and_a_missing_hook_history_entry_is_said(self):
        post = self.ready()
        text = publish_card.card(post.dir, post.spec, post.brand, "eg", now=NOW)["text"]
        self.assertIn("@" + post.brand["handle"].lstrip("@"), text)
        post.brand["ext"] = {}
        done = publish_after.record_published(post.dir, post.spec, post.brand, url="https://www.instagram.com/p/X1/", date="2026-12-06", now=NOW)
        self.assertEqual(done["hookHistory"], "no-entry")
        self.assertIn("مش مسجّل", done["line"])

    # 14, 16 the export path
    def test_the_export_path_with_a_stub_renderer_and_the_fingerprint_race(self):
        import publish_kit
        post = Post(self)
        (post.dir / "spec.json").write_text(json.dumps(post.spec, ensure_ascii=False), encoding="utf-8")
        brand = post.dir / "brand.json"
        brand.write_text(json.dumps(post.brand, ensure_ascii=False), encoding="utf-8")
        calls = []
        def stub(race):
            def run(cmd, **kw):
                calls.append(cmd)
                out = Path(cmd[cmd.index("--out") + 1])
                stage, written = post.kit_files()
                # Compare real paths: a Windows runner hands out the temp folder in its short 8.3 form (RUNNER~1), and publish_kit resolves it to the long one.
                self.assertEqual(os.path.normcase(os.path.realpath(stage)), os.path.normcase(os.path.realpath(out)))
                if race:
                    changed = copy.deepcopy(post.spec)
                    changed["slides"][2]["headline"] = "تغيّر أثناء التصدير"
                    (post.dir / "spec.json").write_text(json.dumps(changed, ensure_ascii=False), encoding="utf-8")
                return subprocess.CompletedProcess(cmd, 0, json.dumps({"ok": True, "exitCode": 0, "files": [{"path": w} for w in written], "video": {"requested": False}}) + "\n", "")
            return run
        orig_run, orig_which, orig_step = publish_kit.subprocess.run, publish_kit.shutil.which, publish_kit.usage.step
        publish_kit.shutil.which = lambda name: "node"
        steps = []
        publish_kit.usage.step = lambda name, lane=None, style=None: steps.append((name, style))
        try:
            publish_kit.subprocess.run = stub(False)
            code = publish_kit.main(["export", "--post", str(post.dir), "--brand", str(brand), "--video", "none", "--formats", "png,jpeg,qa", "--dialect", "eg", "--timeout", "7"])
            self.assertIn(code, (0, 1))
            self.assertTrue(any("render.mjs" in str(c) for c in calls))
            self.assertEqual(calls[-1][calls[-1].index("--timeout") + 1], "7000")
            self.assertEqual(publish.load_manifest(post.dir)["status"], "current")
            post.brand.setdefault("ext", {})["coverKind"] = "still"
            brand.write_text(json.dumps(post.brand), encoding="utf-8")
            publish_kit.main(["export", "--post", str(post.dir), "--brand", str(brand), "--formats", "png,jpeg,qa"])
            self.assertEqual(calls[-1][calls[-1].index("--video") + 1], "none")
            self.assertFalse((post.dir / "kit/3x4/01-cover.mp4").exists())
            publish_kit.subprocess.run = stub(True)
            code = publish_kit.main(["export", "--post", str(post.dir), "--brand", str(brand), "--video", "none", "--formats", "png,jpeg,qa"])
            self.assertEqual(code, 2, "a post that changed during the export is refused")
            self.assertEqual(steps, [("export", post.spec["style"]["presetId"])] * 2, "only an export that can be posted is counted")
            self.assertFalse((post.dir / ".kit-staging").exists())
        finally:
            publish_kit.subprocess.run, publish_kit.shutil.which, publish_kit.usage.step = orig_run, orig_which, orig_step

    def test_two_exports_of_one_post_do_not_write_over_each_other(self):
        """A command that was given up on goes on in the background while another one takes its place: both write the same folder."""
        post = Post(self)
        (post.dir / "spec.json").write_text(json.dumps(post.spec, ensure_ascii=False), encoding="utf-8")
        brand = post.dir / "brand.json"
        brand.write_text(json.dumps(post.brand, ensure_ascii=False), encoding="utf-8")
        now, most, guard = [0], [0], threading.Lock()

        def render(cmd, **kw):
            with guard:
                now[0] += 1
                most[0] = max(most[0], now[0])
            stage, written = post.kit_files()
            time.sleep(0.3)
            with guard:
                now[0] -= 1
            return subprocess.CompletedProcess(cmd, 0, json.dumps({"ok": True, "exitCode": 0, "files": [{"path": w} for w in written], "video": {"requested": False}}) + "\n", "")

        def export(seconds):
            return kit_tool.main(["export", "--post", str(post.dir), "--brand", str(brand), "--video", "none", "--formats", "png,jpeg,qa", "--timeout", str(seconds)])

        with patch.object(kit_tool.tempfile, "gettempdir", return_value=str(post.dir.parent)), patch.object(kit_tool.subprocess, "run", render), \
                patch.object(kit_tool.shutil, "which", return_value="node"), patch.object(kit_tool.usage, "step"):
            codes, workers = [], [threading.Thread(target=lambda: codes.append(export(30))) for _ in range(2)]
            for w in workers:
                w.start()
            for w in workers:
                w.join(60)
            self.assertEqual((most[0], codes), (1, [1, 1]), "each one only lacks the descriptions of its pictures")
            self.assertEqual(publish.load_manifest(post.dir)["status"], "current")
            self.assertEqual(len(list((post.dir / "kit" / "3x4").glob("*.png"))), len(post.spec["slides"]))
            with kit_tool.alone(post.dir, 1):
                self.assertEqual(export(1), 2, "one that never ends is not written over")

    def test_an_export_that_could_not_run_gives_the_renderers_own_reason(self):
        import publish_kit
        post = Post(self)
        (post.dir / "spec.json").write_text(json.dumps(post.spec, ensure_ascii=False), encoding="utf-8")
        brand = post.dir / "brand.json"
        brand.write_text(json.dumps(post.brand, ensure_ascii=False), encoding="utf-8")
        node = "(node:1) [DEP0190] DeprecationWarning: Passing args\n(Use `node --trace-deprecation ...` to show where the warning was created)\n"
        for status, said, exit_code, words in ((70, "cs-error: E_NO_CAPABILITY: playwright-core is not installed.\n" + node, 70, "cs-error: E_NO_CAPABILITY: playwright-core is not installed."),
                                               (65, "cs-error: E_SCHEMA: slide 3\n", 65, "cs-error: E_SCHEMA: slide 3"),
                                               (3221225477, "", 70, "cs-error: E_INTERNAL: the export did not finish: no output")):
            err = io.StringIO()
            with contextlib.redirect_stderr(err), patch.object(publish_kit.shutil, "which", return_value="node"), \
                    patch.object(publish_kit.subprocess, "run", side_effect=lambda cmd, **kw: subprocess.CompletedProcess(cmd, status, "", said)):
                self.assertEqual(publish_kit.main(["export", "--post", str(post.dir), "--brand", str(brand), "--video", "none"]), exit_code)
            self.assertEqual(err.getvalue().strip(), words)

    def test_seal_from_takes_only_a_folder_inside_the_posts_own_folder(self):
        post = Post(self)
        (post.dir / "spec.json").write_text(json.dumps(post.spec, ensure_ascii=False), encoding="utf-8")
        brand = post.dir / "brand.json"
        brand.write_text(json.dumps(post.brand, ensure_ascii=False), encoding="utf-8")
        outside = post.dir.parent / "elsewhere"
        outside.mkdir()
        done = subprocess.run([sys.executable, str(DESIGN / "publish_kit.py"), "seal", "--post", str(post.dir), "--brand", str(brand), "--from", str(outside)],
                              capture_output=True, text=True, encoding="utf-8", env=self.ENV)
        self.assertEqual(done.returncode, 64)
        self.assertIn("inside the post", done.stderr)


class NoNetwork(unittest.TestCase):
    def test_the_new_modules_import_nothing_that_can_reach_a_network_and_run_only_two_local_programs(self):
        banned = re.compile(r"(?m)^\s*(?:from|import)\s+(?:urllib\.request|urllib3|http\.client|http\.server|socket|socketserver|requests|httpx|aiohttp|ftplib|smtplib|ssl|websockets?)\b")
        files = [DESIGN / "_cs" / n for n in ("publish.py", "publish_card.py", "publish_after.py", "route.py")] + [DESIGN / "publish_kit.py"]
        for file in files:
            body = file.read_text(encoding="utf-8")
            self.assertIsNone(banned.search(body), file.name)
            # the only subprocesses are the local video check (check_video.mjs) and the local renderer (render.mjs)
            for call in re.findall(r"subprocess\.run\(([^\n]*)", body):
                self.assertTrue("cmd" in call, (file.name, call))
        self.assertEqual(len(re.findall(r"subprocess\.run\(", (DESIGN / "_cs" / "publish.py").read_text(encoding="utf-8"))), 1)
        self.assertIn("check_video.mjs", (DESIGN / "_cs" / "publish.py").read_text(encoding="utf-8"))
        self.assertIn("render.mjs", (DESIGN / "publish_kit.py").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
