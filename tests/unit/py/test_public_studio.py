"""Post pages, their own hosted save, and the local round trip. No personal fixtures."""
import base64
import json
import os
from pathlib import Path
import re
import subprocess
import struct
import zlib
import tempfile
import unittest
from unittest.mock import patch

import b7_support as support

ROOT = Path(__file__).resolve().parents[3]
SKILL = ROOT / "plugins/carousel-studio/skills/carousel-design"


def setUpModule():
    global build, extract, approval, canon, schema
    build = support.load_script("carousel-design", "build_studio.py", "public_builder")
    extract = support.load_script("carousel-design", "extract_spec.py", "public_extract")
    from _cs import approval, canon, schema


def tearDownModule():
    support.cleanup()


def read(name):
    return json.loads((ROOT / "tests/fixtures" / name).read_bytes())


def block(html, name):
    return json.loads(re.search(r'id="cs-' + name + r'">(.*?)</script>', html, re.S).group(1))


def private_markers(brand):
    """Populate every branch of the closed schema, then mark every string, including array items."""
    schema = json.loads((SKILL / "schemas/brand.schema.json").read_bytes())
    def populate(node):
        if "$ref" in node:
            return populate(schema["$defs"][node["$ref"].split("/")[-1]])
        if "properties" in node:
            return {k: populate(child) for k, child in node["properties"].items()}
        if "items" in node:
            return [populate(node["items"])]
        return {"string": "probe", "number": 1, "integer": 1, "boolean": True}.get(node.get("type"), node.get("const", {}))
    complete = populate(schema)
    complete["ext"] = brand["ext"]
    complete["visual"].update({"future": "secret", "art": {**complete["visual"]["art"], "future": "secret"}})
    complete["visual"]["logo"]["future"] = "secret"
    complete["visual"]["art"]["constraints"]["future"] = "secret"
    complete["visual"]["fonts"]["future"] = "secret"
    complete["locale"]["future"] = "secret"
    complete["future"] = ["secret", {"note": "private"}]
    brand = complete
    markers = {}
    def walk(v, path):
        if isinstance(v, dict):
            return {k: walk(x, path + "." + k) for k, x in v.items()}
        if isinstance(v, list):
            return [walk(x, path + "[]") for x in v]
        if not isinstance(v, str):
            return v
        token = "probe%05dZ" % len(markers)
        markers[token] = path
        return token
    return walk(brand, ""), markers


class PublicPage(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.spec = read("spec.eg.8slides.json")
        self.brand = read("brand.eg.creator.json")
        self.brand["ext"] = {"publishRoute": {"profile": "privateRoute"}, "standingAnswers": ["privateStanding"],
                             "unknown": {"nested": ["privateFuture"]}, "commentAutoReply": True,
                             "savedLook": {"name": "Apricot", "presetId": "creator", "note": "privateNote",
                                           "overrides": {"roles.accent": "#FFA045", "custom": "privateOverride"},
                                           "palette": {"accent": "#FFA045", "unused": "privatePalette"}}}
        self.brand["hooks"] = {"history": [
            {"postId": p, "family": "P6", "date": "2026-01-01", "cta": "save"}
            for p in ["privateOld", "privateFirst", "privateLast", self.spec["id"]]]}
        self.brand["ext"]["hookHistory"] = {p: {"keyword": w, "cover": "privateHook"}
            for p, w in [("privateOld", "privateExpired"), ("privateLast", "apricot"), (self.spec["id"], "privateSelf")]}
        self.spec["ext"] = {"source": "creator-script", "standing": {"firstComment": "privateStanding"},
                            "publishRoute": self.brand["ext"]["publishRoute"], "future": "privateFuture"}
        self.spec["assets"] = [{"id": "unused", "kind": "image", "ref": "data:image/png;base64,cHJpdmF0ZVBob3Rv", "aiGenerated": False}]
        self.spec["approvals"] = {"design": approval.stamp(self.spec, "design", "2026-01-01T00:00:00Z", "chat", self.brand)}

    def page(self, *options):
        for name, data in [("brand", self.brand), ("spec", self.spec)]:
            (self.root / (name + ".json")).write_text(json.dumps(data), encoding="utf-8")
        args = build.make_parser().parse_args(["--brand", str(self.root / "brand.json"), "--spec", str(self.root / "spec.json"),
                                                "--standalone", "--no-validate", *options])
        return build.build_page(args)

    def assertClean(self, html, forbidden):
        # Search the HTML, the spec independently, escaped JSON and every base64 payload, even off a triplet boundary.
        data = html + json.dumps(block(html, "spec"), ensure_ascii=False)
        found = [data.encode(), re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m[1], 16)), data).encode()]
        for b in re.findall(r"[A-Za-z0-9+/]{12,}={0,2}", data):
            if len(b) % 4 == 0:
                decoded = base64.b64decode(b)
                found.append(decoded)
                if decoded.startswith(b"\x78"):
                    try:
                        found.append(zlib.decompress(decoded))
                    except zlib.error:
                        pass
        pattern = re.compile(b"|".join(re.escape(x.encode()) for t in forbidden for x in (t, base64.b64encode(t.encode()).decode())))
        for buf in found:
            hit = pattern.search(buf)
            self.assertIsNone(hit, hit and hit.group(0))

    def test_identity_folder_never_travels_with_a_post(self):
        self.brand["visual"]["fonts"]["latin"] = "ibm-plex-sans"
        self.brand["visual"]["logo"] = {"mirror":"never","dataUri":"data:image/png;base64," + base64.b64encode(b"privateFallbackLogo").decode()}
        folder = self.root / "identity"
        folder.mkdir()
        private = ["hiddenBrandKey", "hiddenOtherProduct", "hiddenAlias", "hiddenTemplate", "hiddenImage", "hiddenApproval", "privateFallbackLogo"]
        self.brand["ext"]["identity"] = {"id": private[0], "rev": 3, "hash": "fedcba9876543210"}
        (folder / "identity.json").write_text(json.dumps({
            "products": [{"name":private[1], "aliases":[private[2]]}], "templates":[{"css":private[3]}],
            "assets":[{"file":"other.png"}], "approved":{"at":private[5]}}), encoding="utf-8")
        (folder / "other.png").write_bytes(private[4].encode())
        self.spec["style"] = {"presetId": "identity@1.0", "identity": {
            "id":"public-post", "rev":1, "hash":"1234567890abcdef", "chrome":{"own":"name","arrangement":"bar"},
            "cover":{"variant":"id-band"}, "tokens":{"type":{"display":{"family":"el-messiri"},"body":{"family":"readex-pro"}},
            "roles":{"ink":"#151515","bg":"#FFFFFF","accent":"#66FF00"}}}}
        self.spec["ext"]["lookDraft"] = True
        self.spec["ext"]["look"] = self.brand["ext"]["identity"]
        html, info = self.page("--view", "design")
        self.assertClean(html, private)
        self.assertNotIn('id="cs-identity"', html)
        self.assertNotIn("look", block(html, "spec").get("ext", {}))
        self.assertNotIn("lookDraft", block(html, "spec").get("ext", {}))
        self.assertIn("el-messiri", info["fonts"])
        self.assertIn("inter", info["fonts"])
        self.assertEqual(block(html, "spec")["style"]["identity"], self.spec["style"]["identity"])
        self.assertNotIn("identity", block(html, "brand").get("ext", {}))

    def test_whole_tree_default_deny(self):
        self.brand, markers = private_markers(self.brand)
        # Keep all shipped look fonts for the actual editor. Only the synthetic brand font IDs lack files.
        _, presets, _, order = build.load_presets(SKILL)
        fonts = build.wanted_fonts("auto", self.spec, None, presets, order)
        with patch.object(build, "wanted_fonts", return_value=fonts):
            self.check_markers(markers)

    def check_markers(self, markers):
        allowed = re.compile(r"\.(schemaVersion|slug|kind|name|handle|homeUrl|approvedAt|locale\.(dialect|subVariety|uiDialect|digits|register|appLanguage|swipeCue|countries\[\]|latinTerms\[\])|identity\.otherNames\[\]|visual\.(presetId|palette\.(bg|ink|inkMuted|accent|accent2|surface)|locks\[\]|logo\.(mirror|assetId|dataUri)|fonts\.(display|body|latin|userFonts\[\])|art\.(constraints\.(figures|music|animals|maps)|prefer\[\]|avoid\[\]|motifIcon|chartAxis\.(categories|time)|support\[\]|numerals))|voice\.allow\[\]|ext\.savedLook\.(name|presetId|overrides\.roles\.accent|palette\.accent)|hooks\.history\[\]\.(family|cta))")
        forbidden = [k for k, path in markers.items() if not allowed.fullmatch(path)]
        for args in [("--view", "script"), ("--view", "design"), ("--view", "design", "--credit-free")]:
            html, _ = self.page(*args)
            self.assertClean(html, forbidden)
        if os.environ.get("CS_CHROME"):
            (self.root / "marked.html").write_text(html, encoding="utf-8")
            subprocess.run(["node", str(ROOT / "tests/privacy/public-page.mjs"), str(self.root), "markers"], check=True, cwd=ROOT)
            self.assertClean((self.root / "resaved.html").read_text(encoding="utf-8"), forbidden)
        home, _ = self.page("--brand-home")
        self.assertEqual(block(home, "brand"), self.brand)

    def test_projection_compatible_with_closed_schema_and_extraction(self):
        html, info = self.page("--view", "design")
        config = block(html, "config")
        self.assertEqual(config["brandEmbed"], "public")
        self.assertEqual(config["brandHash"], canon.hash16(canon.brand_snapshot(self.brand)))
        self.assertEqual(config["history"], [{"family": "P6", "cta": "save"}, {"family": "P6", "cta": "save", "keyword": "apricot"}])
        self.assertEqual(schema.validate_named("brand", block(html, "brand")), [])
        self.assertEqual(schema.validate_named("spec", block(html, "spec")), [])
        self.assertEqual(block(html, "brand")["ext"]["savedLook"]["overrides"], {"roles.accent": "#FFA045"})
        self.assertEqual(block(html, "spec").get("assets", []), [])
        self.assertClean(html, ["private" + s for s in ("Photo", "Old", "First", "Last", "Route", "Expired", "Self", "Hook",
                                                       "Future", "Standing", "Palette", "Override", "Note")])
        self.assertEqual(set(info["bytesByPart"]), {"fonts", "code", "pictures", "data"})
        self.assertEqual(sum(info["bytesByPart"].values()), len(html.encode()))
        self.assertLess(len(html.encode()), 6.25 * 1024**2, "a post without pictures; code and data stay readable text on the page")
        self.restore(html)

    def restore(self, html):
        f = self.root / "studio.html"
        f.write_text(html, encoding="utf-8")
        self.assertEqual(extract.main([str(f), "--kind", "brand", "-o", str(self.root / "blocked.json")]), 2)
        self.assertFalse((self.root / "blocked.json").exists())
        out = self.root / "spec.json"
        self.assertEqual(extract.main([str(f), "-o", str(out)]), 0)
        saved = json.loads(out.read_bytes())
        self.assertEqual(saved.get("assets"), self.spec["assets"])
        self.assertEqual(saved["ext"]["standing"], self.spec["ext"]["standing"])
        self.assertTrue(approval.matches(saved, "design", saved["approvals"]["design"], self.brand))
        return saved

    def test_local_conflict_does_not_replace_originals(self):
        html, _ = self.page("--view", "design")
        f = self.root / "page.html"
        f.write_text(html, encoding="utf-8")
        original = self.root / "spec.json"
        self.spec["assets"][0]["ref"] = "data:image/png;base64,Y2hhbmdlZA=="
        original.write_text(json.dumps(self.spec), encoding="utf-8")
        self.assertEqual(extract.main([str(f), "-o", str(original)]), 75)
        self.assertEqual(json.loads(original.read_bytes()), self.spec)

    def test_older_page_keeps_pictures_added_after_build_even_without_conversions(self):
        # No picture was omitted or converted at build time, so there is no assetSource map.
        original = self.root / "spec.json"
        original.write_text(json.dumps(self.spec), encoding="utf-8")
        page = dict(self.spec, assets=[])
        with self.assertRaises(extract.ExtractError) as conflict:
            extract.restore_post(page, {"brandEmbed": "public"}, original)
        self.assertEqual(conflict.exception.exit_code, 75)
        self.assertEqual(json.loads(original.read_bytes()), self.spec)

    def test_reachable_assets_only(self):
        spec = {"slides": [{"media": {"assetId": "media"}, "free": {"html": """
            <div data-picture='pic'></div><div DATA-PICTURE = "p&#50;"></div><div data-picture=p3></div>
            <!-- <div data-picture="private"></div> -->"""}, "visual": {"backdropAssetId": "back"}}],
            "style": {"footerAvatarAssetId": "avatar"}, "cover": {"presenter": {"assetId": "pose"},
            "logo": {"assetId": "logo"}, "motion": {"plateAssetId": "plate"}}, "assets": [
                {"id": "pic", "shot": {"zoomOf": "original", "callouts": [{"zoom": {"asset": "zoom"}}]}},
                {"id": "zoom", "shot": {"zoomOf": "pic"}}, {"id": "unused", "shot": {"zoomOf": "private"}}]}
        self.assertEqual(build.asset_ids(spec), set("media pic p2 p3 back avatar pose logo plate original zoom".split()))

    def test_automatic_font_mode(self):
        presets = [{"id": p} for p in ("swiss", "creator")]
        order = [{"fonts": [p["id"]]} for p in presets]
        spec = {"style": {"presetId": "swiss@1.0"}}
        self.assertEqual(build.wanted_fonts("auto", spec, None, presets, order), ["swiss", "creator"])
        spec["style"]["identity"] = {}
        self.assertEqual(build.wanted_fonts("auto", spec, None, presets, order), ["swiss"])

    def test_static_weights_follow_the_looks_and_explicit_light_type(self):
        presets = [{"type": {"display": {"wght": 700}}}]
        self.assertFalse(build.light_faces(self.spec, self.brand, presets))
        self.spec["slides"][0]["overrides"] = {"type.display.wght": "200"}
        self.assertTrue(build.light_faces(self.spec, self.brand, presets))
        del self.spec["slides"][0]["overrides"]
        self.spec["slides"][0]["free"] = {"css": "p { font-weight: 300 }"}
        self.assertTrue(build.light_faces(self.spec, self.brand, presets))

    def test_local_checks_still_use_old_cover_text(self):
        from _cs import qa
        cover = self.spec["hook"]["cover"]
        self.brand["ext"]["hookHistory"]["privateLast"]["cover"] = cover
        self.assertIn("C7.hook-similar", [f["rule"] for f in qa.run_text_gates(self.spec, self.brand, gates=["C7"])])

    @staticmethod
    def transparent_png():
        def chunk(tag, data):
            return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))
        # Large on disk, two flat regions, exact alpha (transparent and opaque).
        rows = (b"\0" + b"\0"*640 + b"\x80\x40\x20\xff"*160)*320
        raw = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 320, 320, 8, 6, 0, 0, 0))
               + chunk(b"IDAT", zlib.compress(rows, 0)) + chunk(b"IEND", b""))
        return "data:image/png;base64," + base64.b64encode(raw).decode()

    def test_no_browser_uses_original(self):
        ref = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"x"*310000).decode()
        self.spec["assets"][0]["ref"] = ref
        self.spec["slides"][0]["media"] = {"assetId": "unused"}
        with patch("subprocess.run", side_effect=FileNotFoundError()):
            page, info = self.page("--view", "script")
        self.assertEqual(block(page, "spec")["assets"][0]["ref"], ref)
        self.assertTrue(any("PNG" in w for w in info["warnings"]))

    @unittest.skipUnless(os.environ.get("CS_CHROME"), "needs local Chrome")
    def test_browser_save_approval_and_kit(self):
        for k in ("identity", "audience", "voice", "strategy", "tools"):
            if k in self.brand:
                self.brand[k]["future"] = {"note": "probe" + k}
        self.brand["voice"]["samples"] = ["probeSample"]
        self.brand["ext"]["new"] = ["probeExt"]
        picture = {"id": "card", "kind": "image", "ref": self.transparent_png(), "mime": "image/png", "aiGenerated": False}
        self.spec["assets"].append(picture)
        self.spec["slides"][1]["media"] = {"assetId": "card", "slot": "photo", "ai": False}
        self.spec["approvals"]["design"] = approval.stamp(self.spec, "design", "2026-01-01T00:00:00Z", "chat", self.brand)
        html, _ = self.page("--view", "design")
        self.assertTrue(block(html, "spec")["assets"][0]["ref"].startswith("data:image/webp;base64,"))
        with patch("subprocess.run", side_effect=AssertionError("cache miss")):
            cached, _ = self.page("--view", "script")
        self.assertEqual(block(cached, "spec")["assets"], block(html, "spec")["assets"])
        (self.root / "page.html").write_text(html, encoding="utf-8")
        subprocess.run(["node", str(ROOT / "tests/privacy/public-page.mjs"), str(self.root)], check=True, cwd=ROOT)
        for name in ("saved", "kit"):
            text = (self.root / (name + ".html")).read_text(encoding="utf-8")
            self.assertClean(text, ["probe" + s for s in ("Sample", "Ext", "identity", "audience", "voice", "strategy", "tools")] +
                             ["privateStanding", "privateFuture", "privateRoute", "privateHook", "privatePhoto", "privateLast"])
            self.assertEqual(block(text, "config")["brandEmbed"], "public")
            self.assertTrue(block(text, "config")["creditFree"] == (name == "kit"))
            self.restore(text)
