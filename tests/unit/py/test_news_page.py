"""Exercise the offline News Desk CLI and its generated page's clipboard controls."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from html import escape
from html.parser import HTMLParser
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
BUILD = ROOT / "plugins/carousel-studio/skills/news-desk/scripts/build_news.py"
TODAY = "2026-12-04"


def story(n, verified=True):
    item = {
        "storyId": f"export-{n}",
        "headline": f"تحديث التصدير رقم {n}",
        "why": ["تقدر تجهز صورك من نفس الملف.", "جرّبه مع طلب العميل الجاي."],
        "source": {
            "title": f"Export update {n}", "date": "2026-12-01",
            "url": f"https://press.example.test/releases/{n}?lang=ar&view=all",
            "kind": "official" if n % 2 else "third-party", "excerpt": f"Export setting {n} is available.",
        },
        "verification": "verified" if verified else "unverified",
        "hook": {"text": "إيه اللي اتغير في التصدير؟", "family": "P6", "familyLabel": "سؤال محدد"},
    }
    if not verified:
        item["verificationNote"] = "توقيت الإتاحة في المنطقة لسه محتاج تأكيد."
    return item


class Page(HTMLParser):
    """Read the same headings, source links and copy requests that a visitor gets."""

    def __init__(self, markup):
        super().__init__()
        self.sections = {}
        self.nodes = []
        self.cards = []
        self.section = None
        self.capture = None
        self.card = None
        self.feed(markup)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.nodes.append((tag, attrs))
        if tag == "section":
            self.section = attrs["id"]
            self.sections[self.section] = []
        if tag == "article":
            self.card = {}
            self.sections[self.section].append(self.card)
            self.cards.append(self.card)
        if self.card is not None:
            if tag in ("h3", "textarea", "button"):
                self.capture = tag
                self.card[tag] = ""
            if tag == "a":
                self.card["href"] = attrs["href"]
            if tag == "time":
                self.card["date"] = attrs["datetime"]

    def handle_data(self, data):
        if self.capture:
            self.card[self.capture] += data

    def handle_endtag(self, tag):
        if tag == self.capture:
            self.capture = None
        if tag == "article":
            self.card = None


class NewsPageTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.brand = {
            "name": "نشرة الورشة", "identity": {"niche": "أدوات التصوير"},
            "visual": {"palette": {"bg": "#faf0db", "ink": "#14243a", "accent": "#12ab89"}},
            "creativeMemory": [{"idea": "private editorial note"}],
        }
        self.doc = {"items": [story(n, n != 1) for n in range(1, 9)]}
        self.out = self.root / "news.html"

    def build(self, *extra):
        for name, value in [("items.json", self.doc), ("brand.json", self.brand)]:
            (self.root / name).write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
        return subprocess.run(
            [sys.executable, str(BUILD), "--items", "items.json", "--brand", "brand.json",
             "--out", str(self.out), "--today", TODAY, *extra],
            cwd=self.root, capture_output=True, encoding="utf-8",
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}, timeout=15,
        )

    def page(self):
        result = self.build("--format", "json")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["items"], len(self.doc["items"]))
        raw = self.out.read_bytes()
        self.assertFalse(raw.startswith(b"\xef\xbb\xbf"))
        self.assertNotIn(b"\r", raw)
        html = raw.decode("utf-8")
        return html, Page(html)

    def test_picks_first_three_verified_in_editor_order_and_copies_usable_requests(self):
        html, page = self.page()
        self.assertEqual([c["h3"] for c in page.sections["top"]],
                         [story(n)["headline"] for n in (2, 3, 4)])
        self.assertEqual(len(page.cards), 8)
        official = story(3)
        card = page.cards[1]
        self.assertEqual(card["date"], official["source"]["date"])
        self.assertEqual(card["href"], official["source"]["url"])
        self.assertEqual(card["textarea"], f"اعملي كاروسيل عن: {card['h3']} (المصدر: {card['href']})")
        self.assertTrue(all(c["button"] == "اعمل منه كاروسيل" for c in page.cards))
        last = page.cards[-1]
        self.assertEqual(last["h3"], self.doc["items"][0]["headline"])
        self.assertIn(last["href"], last["textarea"])
        self.assertIn("غير مؤكد", last["textarea"])
        self.assertIn(self.doc["items"][0]["verificationNote"], html)
        for label in ("مصدر رسمي", "مصدر خارجي", "سؤال محدد", *official["why"]):
            self.assertIn(label, html)
        # The family code is internal: the card shows its label only.
        self.assertNotIn("(<bdi dir=\"ltr\">P6</bdi>)", html)
        self.assertIn("1 ديسمبر 2026", html)

    def test_rtl_mobile_page_uses_only_public_brand_display_values_and_no_remote_assets(self):
        html, page = self.page()
        root = next(attrs for tag, attrs in page.nodes if tag == "html")
        self.assertEqual((root["dir"], root["lang"]), ("rtl", "ar"))
        viewport = next(attrs for tag, attrs in page.nodes if attrs.get("name") == "viewport")
        self.assertIn("width=device-width", viewport["content"])
        self.assertIn("grid-template-columns: 1fr", html)
        self.assertIn("@media (max-width:", html)
        self.assertIn(self.brand["name"], html)
        for color in self.brand["visual"]["palette"].values():
            self.assertIn(color, html.lower())
        self.assertNotIn("private editorial note", html)
        self.assertFalse(any("src" in attrs or tag == "link" for tag, attrs in page.nodes))
        self.assertIn(("bdi", {"dir": "ltr"}), page.nodes)
        self.assertTrue(any(tag == "details" for tag, attrs in page.nodes))

    def test_quotes_markup_and_private_notes_cannot_become_page_code(self):
        self.doc["items"][2]["headline"] = 'عنوان </textarea><img src=x onerror="bad"> & جديد'
        self.doc["items"][2]["source"]["title"] = 'Reference </a><script>bad()</script>'
        self.brand["name"] = 'براند "خاص" </style><img>'
        self.brand["visual"]["palette"]["accent"] = "red; background:url(bad)"
        html, page = self.page()
        self.assertEqual(page.cards[1]["h3"], self.doc["items"][2]["headline"])
        self.assertIn(self.doc["items"][2]["headline"], page.cards[1]["textarea"])
        self.assertFalse(any(tag == "img" for tag, attrs in page.nodes))
        self.assertEqual(sum(tag == "script" for tag, attrs in page.nodes), 1)
        self.assertNotIn("url(bad)", html)

    def test_dark_brand_with_only_required_colors_keeps_cards_and_dates_readable(self):
        self.brand["visual"]["palette"] = {"bg": "#101020", "ink": "#fefefe", "accent": "#9090dd"}
        self.brand["locale"] = {"digits": "arabic-indic"}
        html, page = self.page()
        self.assertIn("--surface: #101020", html)
        self.assertIn("--inkMuted: #fefefe", html)
        self.assertIn("١ ديسمبر ٢٠٢٦", html)
        self.assertEqual(page.cards[0]["date"], "2026-12-01")

    def test_source_links_isolate_the_whole_title_including_punctuation(self):
        titles = ["Editing workflows (beta)", "Editor's guide", "Available in the EEA, UK, and Switzerland",
                  "ملاحظات الإصدار (تجريبي)"]
        for item, title in zip(self.doc["items"], titles):
            item["source"]["title"] = title
        html, _ = self.page()
        for title in titles:
            with self.subTest(title=title):
                self.assertIn(f'<bdi dir="auto">{escape(title)}</bdi></a>', html)

    def test_personal_look_accent_can_supply_a_missing_news_accent(self):
        self.brand["ext"] = {"savedLook": {"overrides": {"roles.accent": "#ac1643"},
                                           "palette": {"accent": "#223344"}}}
        del self.brand["visual"]["palette"]["accent"]
        html, _ = self.page()
        self.assertIn("--accent: #ac1643", html)
        self.assertIn("--bg: #faf0db", html)
        self.brand["visual"]["palette"]["accent"] = "#12ab89"
        self.brand["ext"]["savedLook"]["overrides"]["roles.accent"] = "red; display:none"
        self.assertIn("--accent: #12ab89", self.page()[0])
        del self.brand["visual"]
        self.assertIn("--accent: #223344", self.page()[0])

    def test_personal_accent_overrides_the_base_brand_color_like_the_look_resolver(self):
        self.brand["ext"] = {"savedLook": {"name": "ورق", "presetId": "notebook",
                                           "overrides": {"roles.accent": "#5b28a6"}}}
        html, _ = self.page()
        self.assertIn("--accent: #5b28a6", html)
        self.assertIn("--bg: #faf0db", html)

    def test_short_issue_surfaces_reason_and_never_features_an_unconfirmed_story(self):
        self.doc = {"items": [story(1, False)], "shortfall": "المتاح مصدر واحد بتاريخ واضح."}
        html, page = self.page()
        self.assertIn(self.doc["shortfall"], html)
        self.assertNotIn("top", page.sections)
        self.assertEqual(len(page.cards), 1)

    def test_invalid_update_leaves_previous_issue_intact(self):
        self.out.write_bytes(b"previous issue")
        self.doc["items"][0]["source"]["date"] = "2026-11-30"
        result = self.build()
        self.assertEqual(result.returncode, 2)
        self.assertIn("date", result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(self.out.read_bytes(), b"previous issue")

    @unittest.skipUnless(shutil.which("node"), "Node is needed to run the generated JavaScript")
    def test_copy_requests_use_the_selected_card_and_survive_denied_clipboard_access(self):
        markup, page = self.page()
        payload = {
            "script": markup.partition("<script>")[2].partition("</script>")[0],
            "requests": [card["textarea"] for card in page.cards],
        }
        # Supply host clipboard and selection methods without touching the system clipboard.
        probe = """
        import assert from "node:assert/strict";
        import {readFileSync} from "node:fs";
        import {runInNewContext} from "node:vm";
        const {script, requests} = JSON.parse(readFileSync(0, "utf8"));
        const cards = requests.map(value => {
          const field = {value, focus() {}, select() { this.selected = true; }};
          const details = {open: false}, status = {};
          const card = {querySelector(key) { return {details, textarea: field, '[role="status"]': status}[key]; }};
          const button = {hidden: true, closest() { return card; }, focus() {},
            addEventListener(event, handler) { this[event] = handler; }};
          return {field, details, status, button};
        });
        const first = cards[0], last = cards.at(-1);
        let copied;
        const navigator = {clipboard: {async writeText(value) { copied = value; }}};
        const document = {querySelectorAll() { return cards.map(c => c.button); }};
        runInNewContext(script, {document, navigator});
        assert.ok(cards.every(c => !c.button.hidden));
        await first.button.click();
        assert.equal(copied, requests[0]);
        assert.match(first.status.textContent, /تم نسخ/);
        navigator.clipboard.writeText = async () => { throw Error("denied"); };
        document.execCommand = action => action === "copy" && last.field.selected;
        await last.button.click();
        assert.match(last.status.textContent, /تم نسخ/);
        assert.equal(last.details.open, false);
        delete navigator.clipboard;
        document.execCommand = () => false;
        await last.button.click();
        assert.equal(last.details.open, true);
        assert.ok(last.field.selected);
        assert.match(last.status.textContent, /انسخه/);
        assert.match(last.field.value, /غير مؤكد/);
        """
        result = subprocess.run(
            ["node", "--input-type=module", "-e", probe], input=json.dumps(payload),
            capture_output=True, encoding="utf-8", cwd=self.root, timeout=15,
        )
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
