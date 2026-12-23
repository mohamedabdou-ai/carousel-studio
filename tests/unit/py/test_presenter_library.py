"""Exercise a creator's presenter library through its public CLI and portable Post Studio."""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib


ROOT = Path(__file__).resolve().parents[3]
SKILLS = ROOT / "plugins/carousel-studio/skills"
BRAND = SKILLS / "brand-setup/scripts/brand_io.py"
BUILD = SKILLS / "carousel-design/scripts/build_studio.py"
WEBP = base64.b64decode("UklGRhoAAABXRUJQVlA4TA0AAAAvAAAAEAcQERGIiP4HAA==")


def png(alpha):
    """RGBA with an opaque centre, and a transparent left column when alpha is zero."""
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    rows = (b"\0" + bytes((80, 120, 140, alpha)) + bytes((120, 80, 40, 255)) * 15) * 12
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 16, 12, 8, 6, 0, 0, 0)) +
            chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


class PresenterLibraryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.env = dict(os.environ, CS_WORKSPACE=str(self.root), PYTHONUTF8="1")
        self.brand = self.root / "brands" / "studio-lab" / "brand.json"
        self.assertEqual(self.cli("new", "--name", "Studio Lab", "--dialect", "en").returncode, 0)

    def cli(self, cmd, *args):
        return subprocess.run([sys.executable, str(BRAND), cmd, "--slug", "studio-lab", "--dir", str(self.root),
                               "--format", "json", *args], capture_output=True, text=True, encoding="utf-8", env=self.env)

    def test_new_brand_has_no_presenter_and_frequency_is_optional(self):
        self.assertNotIn("presenter", json.loads(self.brand.read_bytes()).get("visual", {}))
        view = self.cli("pose-list")
        self.assertEqual(view.returncode, 0, view.stderr)
        self.assertEqual(json.loads(view.stdout)["frequency"], "every-fitting")
        before = self.brand.read_bytes()
        bad = self.cli("pose-frequency", "--frequency", "sometimes")
        self.assertNotEqual(bad.returncode, 0)
        self.assertEqual(self.brand.read_bytes(), before)
        for value in ("cover-only", "cover-closing"):
            changed = self.cli("pose-frequency", "--frequency", value)
            self.assertEqual(changed.returncode, 0, changed.stderr)
            self.assertEqual(json.loads(self.brand.read_bytes())["visual"]["presenter"]["frequency"], value)

    def test_invalid_upload_cannot_change_the_library(self):
        before = self.brand.read_bytes()
        self.assertEqual(self.cli("pose-add", "--pose", "thinking", "--file", str(self.root / "missing.png")).returncode, 66)
        self.assertEqual(self.cli("pose-add", "--pose", "../escape", "--file", str(self.root / "x")).returncode, 64)
        self.assertEqual(self.brand.read_bytes(), before)

    def test_profile_cannot_name_an_extra_pose_or_store_an_external_file(self):
        before = self.brand.read_bytes()
        asset = "p-" + "a" * 24
        invalid = [
            {"version": 2},
            {"version": 1, "avatarAssetId": "../other-brand/portrait.webp"},
            {"version": 1, "poses": {"curious": {"portraitAssetId": asset}}},
            {"version": 1, "poses": {"thinking": {"cutoutByFadeEdge": {"left": asset}}}},
            {"version": 1, "poses": {"thinking": {"portraitAssetId": asset, "face": {"x": .9, "y": 0, "w": .4, "h": .4}}}},
        ]
        for library in invalid:
            with self.subTest(library=library):
                changed = self.cli("set", "--path", "visual.presenter", "--json", json.dumps(library))
                self.assertEqual(changed.returncode, 2, changed.stderr)
                self.assertEqual(self.brand.read_bytes(), before)

    def test_busy_brand_exposes_a_retryable_conflict_without_losing_either_update(self):
        before = self.brand.read_bytes()
        lock = self.root / ".locks" / (self.brand.parent.name + ".lock")
        lock.parent.mkdir(exist_ok=True)
        with lock.open("a+b") as lock_handle:
            if os.name == "nt":
                import msvcrt
                lock_handle.seek(0)
                msvcrt.locking(lock_handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock_handle, fcntl.LOCK_EX)
            blocked = self.cli("pose-frequency", "--frequency", "cover-only")
            self.assertEqual(blocked.returncode, 75, blocked.stderr)
            self.assertIn("another session", blocked.stderr)
            self.assertIn("جلسة تانية", blocked.stderr)
            self.assertEqual(self.brand.read_bytes(), before)
        self.assertEqual(self.cli("pose-frequency", "--frequency", "cover-only").returncode, 0)
        self.assertEqual(self.cli("set", "--path", "name", "--value", "Camera Studio").returncode, 0)
        brand = json.loads(self.brand.read_bytes())
        self.assertEqual(brand["name"], "Camera Studio")
        self.assertEqual(brand["visual"]["presenter"]["frequency"], "cover-only")
        self.assertFalse(self.brand.with_name(".brand.lock").exists(), "no lock file is left in the brand folder")
        self.assertFalse((self.root / ".locks").exists(), "the lock is removed when it is released")

    @unittest.skipUnless(os.environ.get("CS_CHROME"), "skipped: CS_CHROME is not set; set it to the Chrome executable to run the pose image pipeline")
    def test_a_generated_pose_goes_through_the_same_preparation_and_is_recorded_as_generated(self):
        photo = self.root / "made.png"
        photo.write_bytes(png(0))
        before = self.brand.read_bytes()
        self.assertEqual(self.cli("pose-add", "--pose", "avatar", "--file", str(photo), "--generated", "--creator-confirmed").returncode, 64)
        self.assertEqual(self.cli("pose-add", "--pose", "pointing", "--file", str(photo), "--generated").returncode, 64, "not kept before the creator said it is them")
        self.assertEqual(self.cli("pose-add", "--pose", "pointing", "--file", str(photo), "--creator-confirmed").returncode, 64)
        self.assertEqual(self.brand.read_bytes(), before)
        added = self.cli("pose-add", "--pose", "pointing", "--file", str(photo), "--generated", "--creator-confirmed", "--face", ".30,.10,.40,.55")
        self.assertEqual(added.returncode, 0, added.stderr)
        pose = json.loads(self.brand.read_bytes())["visual"]["presenter"]["poses"]["pointing"]
        self.assertIs(pose["generated"], True)
        self.assertEqual(set(pose["cutoutByFadeEdge"]), {"left", "right"}, "prepared exactly like an uploaded photo")
        self.assertEqual(pose["face"], dict(x=.30, y=.10, w=.40, h=.55), "and held to the same face rectangle")
        plain = self.cli("pose-add", "--pose", "talking", "--file", str(photo))
        self.assertEqual(plain.returncode, 0, plain.stderr)
        self.assertNotIn("generated", json.loads(self.brand.read_bytes())["visual"]["presenter"]["poses"]["talking"])
        self.assertEqual(self.cli("pose-add", "--pose", "pointing", "--file", str(photo)).returncode, 0)
        self.assertNotIn("generated", json.loads(self.cli("pose-list").stdout)["poses"]["pointing"], "a photo uploaded over it is a photo")

    @unittest.skipUnless(os.environ.get("CS_CHROME"), "skipped: CS_CHROME is not set; set it to the Chrome executable to run the pose image pipeline")
    def test_single_upload_encodes_two_fades_or_one_frame_and_removes_only_unused_files(self):
        photo = self.root / "upload.png"
        photo.write_bytes(png(0))
        added = self.cli("pose-add", "--pose", "thinking", "--file", str(photo), "--face", ".30,.10,.40,.55")
        self.assertEqual(added.returncode, 0, added.stderr)
        library = json.loads(self.brand.read_bytes())["visual"]["presenter"]
        pose = library["poses"]["thinking"]
        self.assertEqual(pose["face"], dict(x=.30, y=.10, w=.40, h=.55))
        edges = pose["cutoutByFadeEdge"]
        self.assertNotEqual(edges["left"], edges["right"])
        asset_dir = self.brand.parent / "assets/presenter/v1"
        for asset_id in edges.values():
            blob = (asset_dir / (asset_id + ".webp")).read_bytes()
            self.assertEqual(blob[:4], b"RIFF")
            self.assertEqual(asset_id, "p-" + hashlib.sha256(blob).hexdigest()[:24])
        photo.write_bytes(png(255))
        for name in ("presenting", "talking", "avatar"):
            result = self.cli("pose-add", "--pose", name, "--file", str(photo))
            self.assertEqual(result.returncode, 0, result.stderr)
        listed = json.loads(self.cli("pose-list").stdout)
        framed = listed["poses"]["presenting"]["portraitAssetId"]
        self.assertEqual(listed["poses"]["talking"], {"portraitAssetId": framed})
        self.assertTrue(listed["avatarAssetId"])
        self.assertEqual(self.cli("pose-remove", "--pose", "presenting").returncode, 0)
        self.assertTrue((asset_dir / (framed + ".webp")).is_file(), "shared framed bytes are still referenced")
        self.assertEqual(self.cli("pose-remove", "--pose", "thinking").returncode, 0)
        self.assertFalse(any((asset_dir / (asset_id + ".webp")).exists() for asset_id in edges.values()))
        self.assertEqual(photo.read_bytes(), png(255))

    def test_export_embeds_local_bytes_handles_collisions_and_rebuilds_after_library_removal(self):
        asset_id = "p-" + hashlib.sha256(WEBP).hexdigest()[:24]
        asset_folder = self.brand.parent / "assets/presenter/v1"
        asset_folder.mkdir(parents=True)
        asset_file = asset_folder / (asset_id + ".webp")
        asset_file.write_bytes(WEBP)
        brand = json.loads(self.brand.read_bytes())
        brand["visual"] = {"presenter": {"version": 1, "poses": {"thinking": {"portraitAssetId": asset_id}}}}
        self.brand.write_text(json.dumps(brand), encoding="utf-8")
        spec = json.loads((ROOT / "tests/fixtures/spec.eg.8slides.json").read_bytes())
        spec["style"]["presetId"] = "presence@1.0"
        old = {"id": asset_id, "kind": "image", "ref": "data:image/png;base64," + base64.b64encode(png(255)).decode(),
               "aiGenerated": False}
        spec.setdefault("assets", []).append(old)
        spec_file = self.root / "spec.json"
        spec_file.write_text(json.dumps(spec), encoding="utf-8")
        page = self.root / "studio.html"
        def build():
            result = subprocess.run([sys.executable, str(BUILD), "--spec", str(spec_file), "--brand", str(self.brand),
                                     "--view", "design", "--fonts", "current", "--out", str(page)],
                                    capture_output=True, text=True, encoding="utf-8", env=self.env)
            self.assertEqual(result.returncode, 0, result.stderr)
            html = page.read_text(encoding="utf-8")
            def block(name):
                return json.loads(re.search(r'<script type="application/json" id="cs-' + name + r'">(.*?)</script>',
                                            html, re.S).group(1))
            return block("spec"), block("brand")
        portable, snapshot = build()
        self.assertNotIn(old, portable["assets"], "the colliding, unreferenced post picture stays on disk")
        bound = snapshot["visual"]["presenter"]["poses"]["thinking"]["portraitAssetId"]
        self.assertNotEqual(bound, asset_id)
        asset = next(a for a in portable["assets"] if a["id"] == bound)
        self.assertEqual(base64.b64decode(asset["ref"].split(",")[1]), WEBP)
        self.assertEqual((asset["width"], asset["height"], asset["aiGenerated"]), (1, 1, False))
        self.assertEqual(json.loads(spec_file.read_bytes()), spec, "normal building leaves the input post untouched")
        asset_file.unlink()
        spec_file.write_text(json.dumps(portable), encoding="utf-8")
        self.brand.write_text(json.dumps(snapshot), encoding="utf-8")
        self.assertEqual(build(), (portable, snapshot))


if __name__ == "__main__":
    unittest.main()
