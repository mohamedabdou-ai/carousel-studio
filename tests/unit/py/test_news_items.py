"""News Desk validates editor-ranked candidates against their dated source evidence."""
import json
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

import b7_support as support

SKILL = support.skill_dir("news-desk")
SCRIPT = SKILL / "scripts" / "validate_items.py"
TODAY = date(2028, 3, 1)


def shortlist(count=8):
    items = []
    for number in range(1, count + 1):
        items.append({
            "storyId": f"feature-{number}",
            "headline": f"تحديث أداة الكتابة رقم {number}",
            "why": ["ده بيختصر وقت المراجعة.", "ينفع تجربه على مسودة قصيرة."],
            "source": {
                "url": f"https://example.org/notes/{number}",
                "title": f"Writing tool release {number}",
                "date": "2028-03-01",
                "kind": "official",
                "excerpt": f"Feature {number} is available to editors.",
            },
            "verification": "verified",
            "hook": {"text": "إيه اللي اتغيّر في أداة الكتابة؟", "family": "P1", "familyLabel": "قائمة مرقّمة"},
        })
    return {"items": items}


def run_cli(*args, content=None):
    return subprocess.run([sys.executable, "-B", str(SCRIPT), *args], input=content, capture_output=True,
                          encoding="utf-8", check=False)


class NewsItemsCliTests(unittest.TestCase):
    def test_eight_ranked_stories_from_utf8_stdin(self):
        result = run_cli("-", "--today", "2028-03-01", "--format", "json",
                         content=json.dumps(shortlist(), ensure_ascii=False))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {"ok": True, "count": 8})

    def test_default_day_and_utf8_file(self):
        doc = shortlist(1)
        doc["shortfall"] = "لقينا خبر واحد بمصدر مؤرّخ."
        doc["items"][0]["source"]["date"] = date.today().isoformat()
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "أخبار.json"
            path.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
            result = run_cli(str(path))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("1", result.stdout)

    def test_cli_distinguishes_usage_missing_malformed_and_invalid(self):
        with tempfile.TemporaryDirectory() as temp:
            missing = str(Path(temp) / "missing.json")
            cases = [
                (["-", "--today", "20280301"], "{}", 64),
                ([missing], None, 66),
                (["-"], '{"items":', 65),
                (["-"], '{"items":[],"items":[]}', 65),
                (["-"], '{"items": NaN}', 65),
                (["-"], '{"items":[]}', 2),
                (["-"], '{"items":[],"\\ud800":1}', 2),
            ]
            for args, content, code in cases:
                with self.subTest(args=args, content=content):
                    result = run_cli(*args, "--format", "json", content=content)
                    self.assertEqual(result.returncode, code, result.stderr)
                    report = json.loads(result.stdout)
                    self.assertFalse(report["ok"])
                    self.assertTrue(report["error"])
                    self.assertNotIn("Traceback", result.stderr)


class NewsItemContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Only the tests use the repository's schema engine to check portability.
        support.prepare("carousel-design")
        from _cs import schema
        cls.check_schema = staticmethod(schema.validate)
        cls.news = support.load_module(SCRIPT, "news_items_under_test")

    def reject(self, doc, field):
        with self.assertRaises(ValueError) as caught:
            self.news.validate_items(doc, TODAY)
        self.assertIn(field, str(caught.exception))

    def test_rank_order_and_freshness_across_a_leap_day(self):
        doc = shortlist(12)
        doc["items"].reverse()
        for item, day in zip(doc["items"], ["2028-03-01", "2028-02-29", "2028-02-28", "2028-02-27"]):
            item["source"]["date"] = day
        before = json.dumps(doc, ensure_ascii=False)
        self.assertIsNone(self.news.validate_items(doc, TODAY))
        self.assertEqual(json.dumps(doc, ensure_ascii=False), before)

    def test_stale_future_and_non_normalized_page_dates(self):
        for day in ("2028-02-26", "2028-03-02", "2028-02-30", "20280301", "2028-W09-3",
                    "2028-3-1", "2028-03-01\n", None, 20280301):
            with self.subTest(day=day):
                doc = shortlist()
                doc["items"][0]["source"]["date"] = day
                self.reject(doc, "/items/0/source/date")

    def test_batch_size_and_shortfall_reason(self):
        for count in (1, 7):
            doc = shortlist(count)
            self.reject(doc, "shortfall")
            for reason in ("  ", "Fewer sourced stories", 7):
                doc["shortfall"] = reason
                self.reject(doc, "shortfall")
            doc["shortfall"] = "الأخبار التانية بتكرر نفس الحدث."
            self.assertIsNone(self.news.validate_items(doc, TODAY))
        for count in (0, 13):
            self.reject({**shortlist(count), "shortfall": "أخبار قليلة."}, "items")
        for count in (8, 12):
            self.reject({**shortlist(count), "shortfall": "أخبار قليلة."}, "shortfall")

    def test_strict_objects_require_their_fields_and_reject_extra_keys(self):
        for path, fields in (((), ("items",)),
                             (("items", 0), ("storyId", "headline", "why", "source", "verification", "hook")),
                             (("items", 0, "source"), ("url", "title", "date", "kind", "excerpt")),
                             (("items", 0, "hook"), ("text", "family", "familyLabel"))):
            for field in (*fields, "score"):
                with self.subTest(path=path, field=field):
                    doc = shortlist()
                    obj = doc
                    for key in path:
                        obj = obj[key]
                    if field == "score":
                        obj[field] = 8
                    else:
                        del obj[field]
                    self.reject(doc, field)
        for doc in (None, [], {"items": {}}, {"items": [None] * 8}):
            with self.subTest(doc=doc), self.assertRaises(ValueError):
                self.news.validate_items(doc, TODAY)

    def test_text_and_two_why_lines(self):
        cases = [
            ("storyId", "Breaking_News"), ("storyId", "release--notes"),
            ("headline", "Model 2.1"), ("headline", "٢٠٢٨"), ("headline", "خبر" * 100),
            ("why", "سبب واحد"), ("why", ["سبب"]), ("why", ["سبب"] * 3),
            ("why", [False, "سبب"]), ("why", ["سبب", " \t"]), ("why", ["سبب", "س" * 300]),
            ("source/title", " \n"), ("source/title", "Release \ud800"),
            ("source/excerpt", ""), ("source/excerpt", "\u200b"), ("source/excerpt", "x" * 601),
            ("source/kind", "aggregator"), ("verification", "maybe"), ("hook/text", None),
            ("hook/familyLabel", "P1"), ("hook/familyLabel", "اسم" * 100),
        ]
        for key, value in cases:
            with self.subTest(key=key, value=value):
                doc = shortlist()
                obj = doc["items"][0]
                *parents, field = key.split("/")
                for parent in parents:
                    obj = obj[parent]
                obj[field] = value
                self.reject(doc, "/items/0/" + key)

    def test_hook_family_codes_match_the_engine(self):
        doc = shortlist()
        for code in ("P1", "P16", "F17", "F23", "S1", "S3"):
            doc["items"][0]["hook"]["family"] = code
            self.assertIsNone(self.news.validate_items(doc, TODAY))
        for code in ("P0", "P17", "F16", "F24", "S4", "p1", "P01", []):
            doc["items"][0]["hook"]["family"] = code
            self.reject(doc, "/items/0/hook/family")

    def test_unverified_requires_a_nonblank_note_for_either_source_kind(self):
        for kind in ("official", "third-party"):
            doc = shortlist()
            item = doc["items"][0]
            item["source"]["kind"] = kind
            self.assertIsNone(self.news.validate_items(doc, TODAY))
            item["verification"] = "unverified"
            self.reject(doc, "verificationNote")
            item["verificationNote"] = "  "
            self.reject(doc, "verificationNote")
            item["verificationNote"] = "الشركة ما أكدتش موعد الإتاحة."
            self.assertIsNone(self.news.validate_items(doc, TODAY))

    def test_story_id_and_visibly_repeated_headlines(self):
        doc = shortlist()
        doc["items"][1]["storyId"] = "feature-1"
        self.reject(doc, "/items/1/storyId")
        doc = shortlist()
        doc["items"][1]["headline"] = "  تَحْدِيث أداةُ الـكتابة   رقم ١! "
        self.reject(doc, "/items/1/headline")

    def test_release_notes_page_can_support_distinct_entries(self):
        doc = shortlist()
        first, second = [item["source"] for item in doc["items"][:2]]
        second.update(url=first["url"], title=first["title"])
        self.assertIsNone(self.news.validate_items(doc, TODAY))
        second["excerpt"] = first["excerpt"]
        self.reject(doc, "/items/1/source")
        second["url"] += "#another-link-to-the-same-passage"
        self.reject(doc, "/items/1/source")

    def test_an_entry_title_is_not_source_evidence(self):
        doc = shortlist()
        source = doc["items"][0]["source"]
        source["title"] = "Release notes: Updated editing workflows (beta)"
        for excerpt in (source["title"], "Updated editing workflows (beta)", "updated   EDITING workflows"):
            with self.subTest(excerpt=excerpt):
                source["excerpt"] = excerpt
                self.reject(doc, "/items/0/source/excerpt")
        source["excerpt"] = "Updated editing workflows (beta) are available to all teams."
        self.assertIsNone(self.news.validate_items(doc, TODAY))

    def test_clickable_source_urls_require_a_safe_absolute_http_address(self):
        doc = shortlist()
        source = doc["items"][0]["source"]
        for url in ("http://example.org:8080/خبر?from=1#قسم", "HTTPS://[2001:db8::1]/news",
                    "https://example.org/channel/@example", "https://example.org/caf%C3%A9%20news"):
            source["url"] = url
            self.assertIsNone(self.news.validate_items(doc, TODAY))
        for url in ("//example.org/article", "news/1", "javascript:alert(1)", "file:///notes",
                    "data:text/plain,news", "https:///empty", "https://:443/news", "https://[bad",
                    "https://a@example.org/a", "https://a:b@example.org", "https://example.org:65536/",
                    "https://example.org\\a", "https://exa mple.org", "https://example.org/\x00",
                    "https://example.org/\tnews", "\nhttps://example.org", "https://example.org/\u202e",
                    "https://[::1]extra.example/news", "https://example%2forg/news",
                    "https://example.org/%5cnotes", "https://example.org/news%0d%0a"):
            with self.subTest(url=url):
                source["url"] = url
                self.reject(doc, "/items/0/source/url")

    def test_shipped_schema_accepts_normal_and_short_batches_and_rejects_structural_invalidity(self):
        schema = json.loads((SKILL / "data" / "items.schema.json").read_text(encoding="utf-8"))
        small = {**shortlist(1), "shortfall": "لقينا خبر واحد."}
        self.assertEqual(self.check_schema(shortlist(12), schema), [])
        self.assertEqual(self.check_schema(small, schema), [])
        small["items"][0]["verification"] = "unverified"
        self.assertTrue(self.check_schema(small, schema))
        small["items"][0]["verificationNote"] = "محتاجين تأكيد الموعد."
        self.assertEqual(self.check_schema(small, schema), [])
        for doc in (shortlist(1), shortlist(13), {**shortlist(), "shortfall": "لقينا خبر واحد."},
                    {**shortlist(), "extra": 1}):
            self.assertTrue(self.check_schema(doc, schema))


def tearDownModule():
    support.cleanup()
