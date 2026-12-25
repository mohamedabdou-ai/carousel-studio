"""A week of posts (content-plan/scripts/week.py): which days, which topics, what is refused, and where a stopped week goes on.

Run: python -m unittest discover -s tests/unit/py -p "test_week.py"
"""

import contextlib
import hashlib
import io
import json
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import b7_support as support


def setUpModule():
    global week  # noqa: PLW0603
    support.prepare("content-plan")
    week = support.load_script("content-plan", "week.py")


def tearDownModule():
    support.cleanup()


BRAND = {
    "schemaVersion": 1, "id": "brand-raihan-0001", "slug": "raihan", "name": "محمصة ريحان", "handle": "@raihan.coffee", "kind": "business",
    "locale": {"dialect": "eg", "register": "dialect", "digits": "western", "countries": ["EG"], "appLanguage": "ar", "swipeCue": "arrow-rtl"},
    "identity": {"who": "x", "niche": "محمصة قهوة", "offer": "x", "goal": "followers"},
    "audience": {"persona": "x", "faq": ["ليه قهوتي بتطلع مرة؟", "آخد أنهي بن؟"]},
    "strategy": {"postsPerWeek": 4, "bestHours": {"tz": "Africa/Cairo", "slots": [{"day": "any", "from": "20:00", "to": "23:00"}]}},
}
SAVE = {"intent": "save", "architecture": "listicle", "family": "P11", "cta": "save"}
SEND = {"intent": "send", "architecture": "opinion", "family": "F21", "cta": "send"}
REACH = {"intent": "reach", "architecture": "story", "family": "P13", "cta": "question"}
STEPS = {"intent": "save", "architecture": "steps", "family": "P14", "cta": "save"}


OTHERS = [{"title": "كوباية الصبح ناقصها إيه؟", "family": "F18", "free": "سؤال عن عادة"}, {"title": "البن بيقولك حاجة", "family": "F19", "free": "شخصية"}]


def topic(title, source="claude", kind=SAVE, **why):
    return dict(kind, title=title, free="من سؤال الزباين", others=OTHERS, why=dict({"source": source}, **why))


class WeekCase(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.brand = self.root / "brands" / "raihan" / "brand.json"
        self.put(self.brand, BRAND)
        self.ran, self.answers, real = [], {"hook_features": self.good_hooks}, week.Week.tool

        def tool(this, skill, name, *args):
            """The other skills' scripts: a test says what each one answers, or "real" for the script itself."""
            words = [str(a) for a in args]
            self.ran.append((name, words))
            answer = self.answers.get(name, {})
            if answer == "real":
                return real(this, skill, name, *args)
            return answer(words) if callable(answer) else (0, answer, "")

        self.enterContext(patch.object(week.Week, "tool", tool))

    def good_hooks(self, words):
        rows = json.loads(Path(words[words.index("--batch") + 1]).read_text(encoding="utf-8"))
        return 0, {"results": [{"id": r["id"], "failed": []} for r in rows]}, ""

    def put(self, file, data):
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return file

    def call(self, command, *args, today="2026-12-25", fmt="json"):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = week.main([command, "--brand", str(self.brand), "--today", today, "--format", fmt, *map(str, args)])
        text = out.getvalue()
        return code, json.loads(text) if fmt == "json" and text.strip() else text, err.getvalue()

    def plan(self, month="2026-12"):
        return json.loads((self.brand.parent / "plans" / f"plan-{month}.json").read_text(encoding="utf-8"))

    def ids(self, **kw):
        return [s["slot"] for s in self.call("open", **kw)[1]["slots"]]

    def topics(self, slots, spare=None, **kw):
        data = {"slots": slots}
        if spare is not None:
            data["spare"] = spare
        return self.call("topics", "--file", self.put(self.root / "topics.json", data), **kw)

    def good(self, ids):
        return dict(zip(ids, (
            topic("ليه قهوتك بتطلع مرة؟", "audience-faq", text="ليه قهوتي بتطلع مرة؟"),
            topic("قول لي يومك أقولك بنك", "audience-faq", SEND, text="آخد أنهي بن؟"),
            topic("3 حاجات بتسرق ريحة البن", "user", STEPS, text="تخزين البن"),
            topic("سهرة الليلة القهوة عليك", "claude", REACH))))

    def started(self):
        ids = self.ids()
        self.assertEqual(self.topics(self.good(ids))[0], 0)
        self.assertEqual(self.call("ok")[0], 0)
        return ids


class Days(WeekCase):
    def test_the_next_seven_days_start_tomorrow(self):
        code, got, err = self.call("open")
        self.assertEqual((code, err), (0, ""))
        self.assertEqual((got["week"]["from"], got["week"]["to"], got["next"]), ("2026-12-26", "2027-01-01", "topics"))
        self.assertEqual([s["date"] for s in got["slots"]], ["2026-12-27", "2026-12-29", "2026-12-30", "2026-12-31"])
        self.assertEqual(got["slots"][0]["day"], "الأحد 27 ديسمبر")
        self.assertEqual([q["text"] for q in got["pool"]["questions"]], BRAND["audience"]["faq"])

    def test_a_week_across_two_months_keeps_each_day_in_its_own_plan(self):
        ids = self.ids(today="2026-12-28")
        self.assertEqual(self.topics(self.good(ids), today="2026-12-28")[0], 0)
        titled = lambda month: [s["date"] for s in self.plan(month)["slots"] if s.get("why")]
        self.assertEqual((titled("2026-12"), titled("2027-01")), (["2026-12-29", "2026-12-30", "2026-12-31"], ["2027-01-03"]))
        for month in ("2026-12", "2027-01"):
            self.assertEqual(week.P.schema_errors(self.plan(month)), [])

    def test_a_plan_that_exists_is_kept(self):
        self.call("open")
        plan = self.plan()
        plan["ideaBank"].append({"id": "i9", "text": "حكاية أول كيس بعناه", "source": "user"})
        self.put(self.brand.parent / "plans" / "plan-2026-12.json", plan)
        got = self.call("open")[1]
        self.assertIn("حكاية أول كيس بعناه", [i["text"] for i in got["pool"]["ideas"]])

    def test_the_creator_names_the_days_or_the_number(self):
        got = self.call("open", "--days", "sat,mon")[1]
        self.assertEqual([s["date"] for s in got["slots"]], ["2026-12-26", "2026-12-28"])
        got = self.call("open", "--posts", "3")[1]
        self.assertEqual([s["date"] for s in got["slots"]], ["2026-12-27", "2026-12-29", "2026-12-31"])
        ids = [s["id"] for s in self.plan()["slots"]]
        self.assertEqual(len(ids), len(set(ids)))

    def test_a_titled_day_survives_new_days(self):
        ids = self.ids()
        self.assertEqual(self.topics(self.good(ids))[0], 0)
        got = self.call("open", "--days", "sat")[1]
        self.assertEqual([s["date"] for s in got["slots"]], ["2026-12-26", "2026-12-27", "2026-12-29", "2026-12-30", "2026-12-31"])

    def test_occasions_of_the_week_come_from_the_calendar(self):
        names = [o["name"] for o in self.call("open")[1]["pool"]["occasions"]]
        self.assertIn("رأس السنة الميلادية", names)


class Topics(WeekCase):
    def refused(self, change, words, **kw):
        ids = self.ids()
        good = self.good(ids)
        change(ids, good)
        code, got, _ = self.topics(good, **kw)
        self.assertEqual(code, 1, got)
        self.assertIn(words, json.dumps(got["problems"], ensure_ascii=False))
        self.assertFalse([s for s in self.plan()["slots"] if s.get("why")], "a refused list changes nothing")
        return got

    def test_the_card_says_where_each_topic_came_from(self):
        ids = self.ids()
        spare = topic("أرابيكا ولا روبوستا في كيسك؟", "news", REACH, text="تصدير الروبوستا عدّى 50 مليون شوال",
                      name="Daily Coffee News", url="https://dailycoffeenews.com/x", date="2026-12-18")
        code, got, err = self.topics(self.good(ids), spare)
        self.assertEqual((code, err), (0, ""), got)
        self.assertEqual(got["card"].splitlines(), [
            "دي مواضيع أسبوعك. بدّل اللي مش عاجبك، أو قول تمام.", "",
            "1. **الأحد 27 ديسمبر:** ليه قهوتك بتطلع مرة؟  ", "   سؤال بيتكرر من زباينك",
            "2. **الثلاثاء 29 ديسمبر:** قول لي يومك أقولك بنك  ", "   سؤال زباينك: آخد أنهي بن؟",
            "3. **الأربعاء 30 ديسمبر:** 3 حاجات بتسرق ريحة البن  ", "   من أفكارك: تخزين البن",
            "4. **الخميس 31 ديسمبر:** سهرة الليلة القهوة عليك  ", "   اقتراح مني", "",
            "**احتياطي:** أرابيكا ولا روبوستا في كيسك؟  ", "خبر: تصدير الروبوستا عدّى 50 مليون شوال  ",
            "المصدر: Daily Coffee News، يوم 18 ديسمبر"])
        self.assertEqual({s["status"] for s in self.plan()["slots"] if s.get("why")}, {"idea"}, "nothing is approved yet")
        self.assertEqual(self.call("open")[1]["next"], "approval")

    def test_a_news_topic_needs_its_page_and_day(self):
        self.refused(lambda ids, g: g.update({ids[3]: topic("خبر عن البن", "news", REACH, text="حصل كذا")}), "url")
        self.refused(lambda ids, g: g.update({ids[3]: topic("خبر عن البن", "news", REACH, text="حصل", name="CNN", url="https://x.com/a", date="2026-10-01")}), "old")
        self.refused(lambda ids, g: g.update({ids[3]: topic("خبر عن البن", "news", REACH, text="حصل", name="CNN", url="https://x.com/a", date="2026-12-29")}), "future")

    def test_a_question_nobody_recorded_is_refused(self):
        self.refused(lambda ids, g: g.update({ids[0]: topic("إزاي أنضف الطاحونة؟", "audience-faq", text="إزاي أنضف الطاحونة؟")}), "audience.faq")

    def test_an_occasion_outside_the_week_is_refused(self):
        self.refused(lambda ids, g: g.update({ids[3]: topic("قهوة أول يوم رمضان", "occasion", REACH, text="ramadan-2027")}), "occasion")

    def test_every_day_needs_a_topic(self):
        self.refused(lambda ids, g: g.pop(ids[2]), "no topic")

    def test_neighbours_do_not_repeat_and_one_post_is_to_keep(self):
        self.refused(lambda ids, g: g[ids[1]].update(architecture="listicle"), "architecture")
        self.refused(lambda ids, g: g[ids[1]].update(cta="save"), "call to action")
        self.refused(lambda ids, g: g[ids[1]].update(family="P11"), "hook family")
        def none_to_keep(ids, g):
            g[ids[0]].update(REACH, architecture="news", family="P12", cta="follow")
            g[ids[2]].update(SEND, architecture="myth-fact", family="F17", cta="follow")
        self.refused(none_to_keep, "worth saving")

    def test_a_headline_fits_a_cover_and_is_new(self):
        self.refused(lambda ids, g: g[ids[0]].update(title="ليه القهوة اللي بتعملها في البيت كل يوم بتطلع مرة؟"), "words")
        self.refused(lambda ids, g: g[ids[3]].update(title="ليه قهوتك بتطلع مرّة؟"), "same topic")
        spec = {"id": "post-20261201-0001", "brand": {"slug": "raihan"}, "slides": [{"id": "s01", "type": "cover", "headline": "سهرة الليلة\n==القهوة== عليك"}]}
        self.put(self.root / "posts" / "raihan" / "post-20261201-0001" / "spec.json", spec)
        self.refused(lambda ids, g: None, "same topic")

    def test_every_headline_is_checked_before_the_creator_reads_it(self):
        self.answers["hook_features"] = "real"
        weak = "90% من الناس بتحرق البن"
        self.refused(lambda ids, g: g[ids[2]].update(title=weak), "without a source")
        self.refused(lambda ids, g: g[ids[2]].update(others=[OTHERS[0], dict(OTHERS[1], title=weak)]), "without a source")
        self.refused(lambda ids, g: g[ids[2]].pop("others"), "others")
        self.refused(lambda ids, g: g[ids[2]].update(others=[OTHERS[0], dict(OTHERS[0])]), "different")
        ids = self.ids()
        good = self.good(ids)
        good[ids[2]] = topic(weak, "user", STEPS, text=weak)
        self.assertEqual(self.topics(good)[0], 0, "the creator's own headline stays as they wrote it")
        slot = next(s for s in self.plan()["slots"] if s["id"] == ids[2])
        self.assertEqual([o["title"] for o in slot["others"]], [o["title"] for o in OTHERS])
        self.assertEqual(week.P.schema_errors(self.plan()), [])

    def test_unknown_names_are_refused(self):
        self.refused(lambda ids, g: g.update({"w9-9": topic("أي حاجة")}), "w9-9")
        self.refused(lambda ids, g: g[ids[0]].update(idea="i77"), "i77")
        self.refused(lambda ids, g: g[ids[0]].update(intent="fun"), "intent")

    def test_an_idea_moves_from_the_bank_to_its_day(self):
        ids = self.ids()
        plan = self.plan()
        plan["ideaBank"].append({"id": "i9", "text": "تخزين البن", "source": "user"})
        self.put(self.brand.parent / "plans" / "plan-2026-12.json", plan)
        good = self.good(ids)
        good[ids[2]] = dict(STEPS, title="3 حاجات بتسرق ريحة البن", idea="i9", others=OTHERS)
        code, got, _ = self.topics(good)
        self.assertEqual(code, 0, got)
        self.assertIn("من أفكارك: تخزين البن", got["card"])
        self.assertNotIn("i9", [i["id"] for i in self.plan()["ideaBank"]])

    def test_an_idea_is_never_lost(self):
        ids = self.ids()
        self.assertEqual(self.topics(self.good(ids))[0], 0)
        bank = lambda: [i["text"] for i in self.plan()["ideaBank"]]
        self.assertNotIn("تخزين البن", bank())
        self.assertEqual(self.topics({ids[2]: topic("البن بيخاف من إيه؟", "claude", STEPS)})[0], 0)
        self.assertIn("تخزين البن", bank(), "its day went to another topic")
        self.assertEqual(self.topics({ids[2]: topic("3 حاجات بتسرق ريحة البن", "user", STEPS, text="ثلاث حاجات")})[0], 0)
        self.call("open", today="2026-12-30")
        self.assertIn("ثلاث حاجات", bank(), "its day passed without a yes")

    def test_change_one_and_drop_one(self):
        ids = self.ids()
        spare = topic("أرابيكا ولا روبوستا في كيسك؟", "claude", REACH)
        self.assertEqual(self.topics(self.good(ids), spare)[0], 0)
        code, got, _ = self.topics({ids[3]: "spare"})
        self.assertEqual(code, 0, got)
        self.assertIn("4. **الخميس 31 ديسمبر:** أرابيكا ولا روبوستا في كيسك؟", got["card"])
        self.assertNotIn("احتياطي", got["card"])
        code, got, _ = self.topics({ids[1]: None, ids[2]: topic("البن بيخاف من إيه؟", "claude", SEND)})
        self.assertEqual(code, 0, got)
        self.assertEqual([s["title"] for s in self.call("open")[1]["slots"]], ["ليه قهوتك بتطلع مرة؟", "البن بيخاف من إيه؟", "أرابيكا ولا روبوستا في كيسك؟"])
        self.assertNotIn(ids[1], [s["id"] for s in self.plan()["slots"]])

    def test_each_dialect_has_its_own_words(self):
        for dialect, head, mine in (("gulf", "هذي مواضيع أسبوعك", "اقتراح مني"), ("levant", "هيدي مواضيع أسبوعك", "اقتراح مني"),
                                    ("msa-white", "هذه مواضيع أسبوعك", "اقتراح مني"), ("en", "Here are this week’s topics", "My suggestion")):
            brand = json.loads(json.dumps(BRAND))
            brand["locale"]["uiDialect"] = dialect
            brand["kind"] = "creator"
            self.put(self.brand, brand)
            ids = self.ids()
            code, got, _ = self.topics(self.good(ids))
            self.assertEqual(code, 0, got)
            self.assertTrue(got["card"].startswith(head), got["card"])
            self.assertIn(mine, got["card"])


class Going(WeekCase):
    def test_nothing_starts_before_the_approval(self):
        self.assertEqual(self.call("ok")[0], 1)
        ids = self.ids()
        self.topics(self.good(ids), topic("أرابيكا ولا روبوستا في كيسك؟", "user", REACH, text="أنواع البن"))
        code, got, err = self.call("ok")
        self.assertEqual((code, err), (0, ""))
        self.assertEqual([p["post"].name if hasattr(p["post"], "name") else Path(p["post"]).name for p in got["posts"]],
                         ["post-20261227-0001", "post-20261229-0001", "post-20261230-0001", "post-20261231-0001"])
        self.assertTrue(all(Path(p["post"]).is_dir() for p in got["posts"]))
        records = [json.loads((Path(p["post"]) / "team-budget.json").read_text(encoding="utf-8")) for p in got["posts"]]
        self.assertEqual({(r["lane"], len(r["rounds"]), "startedAt" in r["clock"]) for r in records}, {("one", 1, True)})
        self.assertIn("أنواع البن", [i["text"] for i in self.plan()["ideaBank"]], "the spare the creator did not take is kept")
        self.assertEqual(self.call("ok")[1]["posts"], got["posts"], "a second yes changes nothing")
        self.assertEqual(self.call("open")[1]["next"], "write")

    def test_a_stopped_week_goes_on_where_it_stopped(self):
        ids = self.started()
        for i, status in zip(ids, ("exported", "scripted", "angled", "angled")):
            self.assertEqual(self.call("mark", "--slot", i, "--status", status)[0], 0)
        got = self.call("open", today="2026-12-28")[1]
        self.assertEqual((got["week"]["from"], got["next"], len(got["slots"])), ("2026-12-26", "write", 4))
        self.assertEqual(self.call("mark", "--slot", ids[2], "--status", "scripted")[0], 0)
        self.assertEqual(self.call("mark", "--slot", ids[3], "--status", "scripted")[0], 0)
        self.assertEqual(self.call("open", today="2026-12-28")[1]["next"], "design")
        for i in ids[1:]:
            self.call("mark", "--slot", i, "--status", "exported")
        got = self.call("open", today="2026-12-28")[1]
        self.assertEqual(got["week"]["from"], "2026-12-29", "a finished week does not hold the next one")

    def test_find_a_post_by_its_day(self):
        ids = self.started()
        code, got, _ = self.call("find", "--day", "tue")
        self.assertEqual((code, got["slot"], got["title"], Path(got["post"]).name), (0, ids[1], "قول لي يومك أقولك بنك", "post-20261229-0001"))
        self.assertEqual(self.call("find", "--day", "tue", today="2026-12-30")[1]["slot"], ids[1], "a day that has just passed is still this week")
        self.assertEqual(self.call("find", "--day", "fri")[0], 1)

    def test_mark_reaches_the_month_the_day_is_in(self):
        ids = self.ids(today="2026-12-28")
        self.topics(self.good(ids), today="2026-12-28")
        self.call("ok", today="2026-12-28")
        code, got, _ = self.call("mark", "--day", "sun", "--status", "posted", today="2026-12-28")
        self.assertEqual((code, got["date"]), (0, "2027-01-03"))
        self.assertEqual([s["status"] for s in self.plan("2027-01")["slots"] if s["date"] == "2027-01-03"], ["posted"])
        self.assertEqual(self.call("mark", "--day", "sun", "--status", "done", today="2026-12-28")[0], 64)


class Making(WeekCase):
    """The posts of an approved week, made together: what one post lacks never holds the others."""

    def setUp(self):
        super().setUp()
        self.slots = self.started()
        self.folders = [Path(s["post"]) for s in self.call("open")[1]["slots"]]
        self.titles = [s["title"] for s in self.plan()["slots"] if s.get("why")]
        for f in self.folders:
            (f / "script.md").write_text("x", encoding="utf-8")
            self.put(f / "fill.json", {})
        self.answers.update(script_to_spec=self.write, spec_edit=self.hook, validate={"qa": {"results": []}})
        self.answers["identity"] = lambda words: (0, {"pages": [{"id": "s04", "status": "needs-design"}, {"id": "s02", "status": "template"}], "guessed": []}, "")

    def cover(self, folder):
        return self.titles[self.folders.index(folder)]

    def write(self, words):
        if "--script" in words:
            folder = Path(words[words.index("--out") + 1])
            slides = [{"id": f"s0{n}", "type": kind} for n, kind in enumerate(("cover", "rehook", "step", "step", "compare", "cta"), 1)]
            slides[0]["headline"] = self.cover(folder)
            self.put(folder / "spec.json", {"id": folder.name, "brand": {"slug": "raihan"}, "slides": slides})
        return 0, {"exit": 0}, ""

    def hook(self, words):
        """spec_edit.py, on a spec too small for the real one."""
        spec, out = Path(words[words.index("--spec") + 1]), {}
        data = json.loads(spec.read_text(encoding="utf-8"))
        file = json.loads(Path(words[words.index("--file") + 1]).read_text(encoding="utf-8")) if "--file" in words else None
        slides = {s["id"]: s for s in data["slides"]}
        if words[0] == "apply":
            for key, value in file["post"].items():
                data[key] = {**data.get(key, {}), **value} if key == "ext" else value
        elif words[0] == "log":
            data.setdefault("ext", {}).setdefault("teamLog", []).append({"k": words[1], "t": words[2]})
        elif words[0] == "proof" and file is None:
            out["fields"] = [{"field": f"{s['id']}.{k}", "text": s[k]} for s in data["slides"] for k in ("headline", "title", "body", "bridge") if s.get(k)]
        elif words[0] == "proof":
            for row in file:
                sid, _, key = row["field"].partition(".")
                if slides[sid].get(key) != row["from"]:
                    return 65, {}, f"{row['field']}: the words there now are «{slides[sid].get(key)}»"
                slides[sid][key] = row["to"]
            out["changed"] = [row["field"] for row in file]
        self.put(spec, data)
        return 0, out, ""

    def calls(self, name, *having):
        return [words for n, words in self.ran if n == name and set(having) <= set(words)]

    def spec(self, n):
        return json.loads((self.folders[n] / "spec.json").read_text(encoding="utf-8"))

    def test_the_words_become_posts_in_the_order_of_their_days(self):
        brand = json.loads(json.dumps(BRAND))
        brand["ext"] = {"identity": {"id": "raihan-1", "rev": 1, "hash": "0" * 16}}
        self.put(self.brand, brand)
        code, got, err = self.call("build")
        self.assertEqual((code, err, got["next"]), (0, "", "design"), got)
        dressed = self.calls("identity", "compile")
        self.assertEqual([Path(w[w.index("--spec") + 1]).parent for w in dressed], self.folders)
        self.assertTrue(all("--brand" in w for w in dressed))
        by_hand = [w[w.index("--signature") + 1] for w in dressed]
        self.assertFalse([1 for a, b in zip(by_hand, by_hand[1:]) if a == b], "neighbours do not put the hand-made slide in the same place")
        self.assertEqual([(p["signature"], p["toDraw"]) for p in got["posts"]], [(s, ["s04"]) for s in by_hand])
        hook = self.spec(0)["hook"]
        self.assertEqual((hook["cover"], hook["family"], [o["cover"] for o in hook["alternates"]]), (self.titles[0], "P11", [o["title"] for o in OTHERS]))
        self.assertEqual(self.calls("script_to_spec", "--script")[0][-4:], ["--intent", "save", "--brand", str(self.brand)])
        self.assertEqual({s["status"] for s in self.plan()["slots"] if s.get("specId")}, {"scripted"})
        self.ran.clear()
        self.assertEqual(self.call("build")[0], 0)
        self.assertEqual(self.calls("script_to_spec"), [], "words that did not change are not imported again")

    def test_a_creator_without_a_look_gets_one_look_for_the_whole_week(self):
        def identity(words):
            if words[0] == "propose":
                self.put(Path(words[words.index("--out") + 1]) / "1.identity.json", {})
            return 0, {"pages": []}, ""

        self.answers["identity"] = identity
        code, got, _ = self.call("build")
        self.assertEqual((code, len(self.calls("identity", "propose"))), (0, 1))
        self.assertEqual({w[w.index("--file") + 1] for w in self.calls("identity", "compile")}, {got["look"]})
        self.call("build")
        self.assertEqual(len(self.calls("identity", "propose")), 1, "the look the week started with stays")

    def test_a_named_look_is_worn_as_it_is(self):
        code, got, _ = self.call("build", "--style", "notebook")
        self.assertEqual((code, self.calls("identity")), (0, []))
        self.assertTrue(all("notebook" in w for w in self.calls("script_to_spec", "--script")))
        self.assertEqual(got["posts"][0]["toDraw"], ["s02", "s04", "s05"], "every inner slide but the hand-made one")

    def test_what_one_post_lacks_does_not_hold_the_others(self):
        (self.folders[1] / "script.md").unlink()
        self.titles[2] = "عنوان تاني خالص"
        self.answers["validate"] = lambda words: (2 if str(self.folders[3]) in words[1] else 0, {"qa": {"results": [
            {"sev": "BLOCK", "slide": "s03", "rule": "C3.words", "msg": {"en": "too long"}}] if str(self.folders[3]) in words[1] else []}}, "")
        code, got, _ = self.call("build")
        self.assertEqual(code, 1)
        said = {p["slot"]: " ".join(p.get("problems", [])) for p in got["posts"]}
        self.assertEqual(said[self.slots[0]], "")
        for slot, words in zip(self.slots[1:], ("script.md", "3 حاجات بتسرق ريحة البن", "s03")):
            self.assertIn(words, said[slot])
        self.assertFalse((self.folders[2] / "spec.json").exists(), "a first import with another headline is not a post yet")
        self.assertEqual([s["status"] for s in self.plan()["slots"] if s.get("specId")], ["scripted", "angled", "angled", "angled"])

    def built(self):
        self.assertEqual(self.call("build")[0], 0)
        self.ran.clear()

    def kit(self, folder, *rows):
        self.put(folder / "kit" / "qa-report.json", {"results": [dict(zip(("sev", "slide", "rule"), r), msg={"en": "why"}) for r in rows]})

    def test_one_export_that_fails_does_not_stop_the_others(self):
        self.built()

        def export(words):
            folder = Path(words[words.index("--post") + 1])
            n = self.folders.index(folder)
            if n == 1:
                return (70, {}, "the export did not finish") if words[words.index("--timeout") + 1] == "120" else (1, {"state": "pending"}, "")
            if n == 2:
                return 70, {}, "no browser"
            self.kit(folder, *([("FIX", "s03", "D2.overflow")] if n == 3 else [("NOTE", "s03", "D9")]))
            return 1, {"state": "pending", "needsAlt": ["s01"]}, ""

        self.answers["publish_kit"] = export
        code, got, err = self.call("export")
        self.assertEqual((code, err), (1, ""))
        self.assertEqual([p["state"] for p in got["posts"]], ["ready", "ready", "failed", "fix"])
        self.assertIn("no browser", got["posts"][2]["problems"][0])
        self.assertIn("s03 D2.overflow", got["posts"][3]["problems"][0])
        limits = [w[w.index("--timeout") + 1] for w in self.calls("publish_kit", "export")]
        self.assertEqual(limits, ["120"] * 4 + ["360"] * 2, "a second try comes after the others, with more time")
        self.assertEqual([s["status"] for s in self.plan()["slots"] if s.get("specId")], ["designed", "designed", "scripted", "designed"])
        self.assertEqual(self.call("export", "--day", "wed")[1]["posts"][0]["slot"], self.slots[2])

    def ready(self, **board):
        """The other scripts, on posts that have nothing wrong."""
        def kit(words):
            if words[0] == "status":
                return (0, {"state": "current"}, "")
            return 0, {"ok": True, "code": "c-" + Path(words[words.index("--post") + 1]).name}, ""

        self.read_by_editor()
        self.answers.update(publish_kit=kit, board_check=lambda words: (0, {"findings": board.get(Path(words[words.index("--spec") + 1]).parent.name, [])}, ""))

    def test_a_clean_post_is_ready_and_the_rest_say_what_they_lack(self):
        self.built()
        self.ready(**{self.folders[1].name: [{"where": "review-one.md", "message": "open every slide"}]})
        code, got, err = self.call("check")
        self.assertEqual((code, err), (1, ""))
        self.assertEqual([bool(p.get("problems")) for p in got["posts"]], [False, True, False, False])
        self.assertEqual(self.calls("publish_kit", "card")[0][:2], ["card", "--for-approval"])
        self.assertEqual([s["status"] for s in self.plan()["slots"] if s.get("specId")], ["exported", "scripted", "exported", "exported"])
        self.assertNotIn("c-post", json.dumps(got), "the card's code is never printed")

    def test_the_team_log_is_written_from_what_happened(self):
        self.built()
        self.ready()
        spec = self.spec(0)
        spec["slides"][0]["media"] = {"slot": "photo", "assetId": "draw-1"}
        spec["slides"][2]["free"] = {"html": "x"}
        spec["slides"][3]["free"] = {"html": "x", "from": "step-a:0"}
        spec["assets"] = [{"id": "draw-1", "alt": "غلاية بتبخّر"}]
        self.put(self.folders[0] / "spec.json", spec)
        self.assertEqual(self.call("check", "--day", "sun")[0], 0)
        log = {r["k"]: r["t"] for r in self.spec(0)["ext"]["teamLog"]}
        self.assertEqual(list(log), ["director", "editor", "design"])
        self.assertIn(self.titles[0], log["director"])
        self.assertIn("غلاية بتبخّر", log["design"])
        self.assertIn("3", log["design"])
        self.assertNotIn("4", log["design"])
        spec = self.spec(1)
        spec["ext"]["teamLog"] = []
        self.put(self.folders[1] / "spec.json", spec)
        self.assertIn("week.py words", self.call("check", "--day", "tue")[1]["posts"][0]["problems"][0], "nobody read them")

    def test_new_pictures_need_new_descriptions(self):
        self.built()
        self.ready()
        states = {"now": "pending"}
        clean = self.answers["publish_kit"]

        def kit(words):
            if words[0] == "alt":
                states["now"] = "current"
            return (0, {"state": states["now"], "needsAlt": ["s06"]}, "") if words[0] == "status" else clean(words)

        self.answers["publish_kit"] = kit
        got = self.call("check", "--day", "sun")[1]
        self.assertIn("alt.json", got["posts"][0]["problems"][0])
        self.assertIn("s06", got["posts"][0]["problems"][0])
        self.put(self.folders[0] / "alt.json", {"slides": {"s06": "صورة"}})
        self.assertEqual(self.call("check", "--day", "sun")[0], 0)

    def test_after_a_change_only_the_new_picture_is_looked_at_again(self):
        self.built()
        self.ready()
        folder, states, clean = self.folders[0], {"now": "pending"}, self.answers["publish_kit"]

        def kit(words):
            if words[0] == "alt":
                states["now"] = "current"
            return (0, {"state": states["now"], "needsAlt": ["s01", "s02"]}, "") if words[0] == "status" else clean(words)

        self.answers["publish_kit"] = kit
        self.put(folder / "alt.json", {"slides": {"s01": "غلاف", "s02": "صورة"}})
        pictures = folder / "kit" / "3x4"
        pictures.mkdir(parents=True)
        for name in ("01-cover.png", "02.png"):
            (pictures / name).write_bytes(name.encode())
        seal = lambda: (folder / "review-one.md").write_text("فتحت: " + "، ".join(
            f"{p.name}:{hashlib.sha256(p.read_bytes()).hexdigest()[:12]}" for p in sorted(pictures.iterdir())), encoding="utf-8")
        seal()
        self.put(folder / "kit" / "kit-manifest.json", {})      # exported again, and every picture came out as it was
        os.utime(folder / "alt.json", (1, 1))
        self.assertEqual(self.call("check", "--day", "sun")[0], 0, "the descriptions still hold")
        states["now"] = "pending"
        (pictures / "02.png").write_bytes(b"changed")
        problem = self.call("check", "--day", "sun")[1]["posts"][0]["problems"][0]
        self.assertIn("02.png", problem)
        self.assertNotIn("01-cover.png", problem)
        self.assertIn("alt.json", problem)
        seal()
        self.assertEqual(self.call("check", "--day", "sun")[0], 0)

    def test_neighbours_do_not_wear_the_same_cover(self):
        self.built()
        self.ready()
        same = {"slot": "photo", "assetId": "draw-1"}
        for n in (0, 1, 3):
            spec = self.spec(n)
            spec["slides"][0]["media"] = same
            self.put(self.folders[n] / "spec.json", spec)
        got = self.call("check")[1]
        self.assertEqual([bool(p.get("problems")) for p in got["posts"]], [False, True, False, False], "two days apart is not a neighbour")
        self.assertIn("cover", got["posts"][1]["problems"][0])
        for n in (0, 1):    # the creator's own picture, on every cover of theirs
            spec = self.spec(n)
            spec["style"] = {"identity": {"cover": {"photo": "draw-1"}}}
            self.put(self.folders[n] / "spec.json", spec)
        code, got, _ = self.call("check")
        self.assertEqual((code, len(got["notes"])), (0, 1), got)

    def test_a_spelling_mistake_is_found_before_any_picture(self):
        wrong = {"issues": [{"rule": "ORTH.hamza", "sev": "FIX", "original": "انت", "fix": "إنت", "slide": "s03", "el": "body"},
                            {"rule": "ORTH.x", "sev": "NOTE", "original": "a", "fix": "b", "slide": "s03", "el": "body"}]}
        self.answers["ortho_lint"] = lambda words: (1, wrong, "") if str(self.folders[0]) in words[1] else (0, {"issues": []}, "")
        code, got, _ = self.call("build")
        self.assertEqual((code, got["posts"][0]["problems"]), (1, ["s03.body: «انت» → «إنت» (ORTH.hamza)"]))
        self.assertEqual([bool(p.get("problems")) for p in got["posts"]], [True, False, False, False])

    def test_the_slide_made_by_hand_is_one_the_look_has_only_an_icon_for(self):
        def write(words):
            answer = self.write(words)
            if "--script" in words:
                folder = Path(words[words.index("--out") + 1])
                spec = json.loads((folder / "spec.json").read_text(encoding="utf-8"))
                spec["slides"][2]["items"] = [{"title": "صف"}]
                spec["slides"][3].update(title="عنوان", body="كلام")
                spec["slides"][4]["sides"] = [{"label": "أ"}, {"label": "ب"}]
                self.put(folder / "spec.json", spec)
            return answer

        self.answers["script_to_spec"] = write
        got = self.call("build", "--day", "sun")[1]
        self.assertEqual(got["posts"][0]["signature"], "s04")

    def test_the_editor_reads_the_whole_week_on_one_page(self):
        self.assertEqual(self.call("brief", "editor")[0], 1, "there are no words yet")
        self.built()
        spec = self.spec(0)
        spec["slides"][2].update(title="سيب الميّة\nتهدى", bridge="وبعدين")
        self.put(self.folders[0] / "spec.json", spec)
        code, got, err = self.call("brief", "editor")
        self.assertEqual((code, err, len(got["briefs"])), (0, "", 1), got)
        brief = Path(got["briefs"][0]["file"]).read_text(encoding="utf-8")
        copy = (Path(got["briefs"][0]["file"]).parent / "copy.md").read_text(encoding="utf-8")
        for words in (f"# {self.slots[0]} (الأحد 27 ديسمبر)", f"# {self.slots[3]} (الخميس 31 ديسمبر)", "s03.title: سيب الميّة / تهدى", "s03.bridge: وبعدين", OTHERS[0]["title"]):
            self.assertIn(words, copy)
        files = dict(re.findall(r"(?m)^([^:\n]+) file: (.+)$", brief))
        self.assertEqual(Path(files.pop("Answer")), Path(got["briefs"][0]["file"]).parent / "words.json")
        self.assertEqual(len(files), 4, "the copy, the dialect and both rule files")
        for file in files.values():
            self.assertTrue(Path(file).is_file(), file)
        for f in self.folders:
            self.assertEqual([d["role"] for d in json.loads((f / "team-budget.json").read_text(encoding="utf-8"))["dispatches"]], ["cs-arabic-editor"])

    def words(self, **posts):
        """The editor's answer: PASS for every post that is not named."""
        answer = {slot: {"verdict": "PASS", "fixes": []} for slot in self.slots}
        answer.update({slot.replace("_", "-"): a for slot, a in posts.items()})
        return self.call("words", "--file", self.put(self.root / "words.json", {"posts": {k: v for k, v in answer.items() if v}}))

    def test_the_editors_corrections_land_on_their_posts(self):
        self.built()
        spec = self.spec(1)
        spec["slides"][2].update(title="عنوان", body="انت تعبان؟")
        self.put(self.folders[1] / "spec.json", spec)
        fixes = [{"field": "s03.body", "from": "انت تعبان؟", "to": "إنت تعبان؟", "why": "همزة"},
                 {"field": "s01.headline", "from": self.titles[1], "to": self.titles[1].replace("يومك", "يومَك"), "why": "تشكيل"}]
        code, got, err = self.words(**{self.slots[1]: {"verdict": "VETO", "fixes": fixes}})
        self.assertEqual((code, err, got["next"]), (0, "", "design"), got)
        self.assertEqual([p.get("changed") for p in got["posts"]], [None, ["s03.body", "s01.headline"], None, None])
        spec = self.spec(1)
        self.assertEqual((spec["slides"][2]["body"], spec["hook"]["cover"]), ("إنت تعبان؟", "قول لي يومَك أقولك بنك"))
        self.assertEqual([s["title"] for s in self.plan()["slots"] if s.get("specId")][1], "قول لي يومَك أقولك بنك", "the plan keeps the headline as it is written now")
        self.assertEqual({w[1] for w in self.calls("ortho_lint")}, {str(self.folders[1] / "spec.json")}, "only a post that changed is checked again")
        for n in range(4):
            row = self.spec(n)["ext"]["teamLog"][0]
            self.assertEqual((row["k"], row["t"][:4]), ("editor", "PASS"))

    def test_what_the_editor_could_not_settle_comes_back(self):
        self.built()
        first, second, third, fourth = self.slots
        code, got, _ = self.words(**{
            first: {"verdict": "VETO", "fixes": [{"field": "s02.body", "from": "x", "why": "وعد كبير"}]},
            second: {"verdict": "PASS", "fixes": [{"field": "s01.headline", "from": self.titles[1], "to": "عنوان جديد خالص", "why": "أحلى"}]},
            third: None, fourth: {"verdict": "VETO", "fixes": []}})
        self.assertEqual(code, 1)
        said = [" ".join(p.get("problems", [])) for p in got["posts"]]
        for text, words in zip(said, ("s02.body: وعد كبير", "approved", "no verdict", "VETO")):
            self.assertIn(words, text)
        self.assertEqual([bool((self.spec(n).get("ext") or {}).get("teamLog")) for n in range(4)], [False] * 4, "no PASS is written over an open question")
        self.assertEqual(self.spec(1)["slides"][0]["headline"], self.titles[1])
        self.assertEqual(self.words(**{"w9-9": {"verdict": "PASS"}})[0], 65, "a post of another week")

    def read_by_editor(self):
        self.assertEqual(self.words()[0], 0)
        self.ran.clear()

    def test_every_cover_of_the_week_is_given_its_own_thing_to_draw(self):
        self.built()
        self.assertIn("words", self.call("brief", "art", "--draw", "sun=غلاية بتبخّر")[1]["problems"][0]["problem"], "the words are read before anything is drawn")
        self.read_by_editor()

        def draw(words):
            if "--slide" in words:
                return 0, {"needed": True, "slide": words[-1], "viewBox": "0 0 900 560"}, ""
            return 0, {"needed": str(self.folders[2]) not in words[2], "viewBox": "0 0 900 540", "colors": {"line": "#111111"}}, ""

        self.answers["draw"] = draw
        code, got, _ = self.call("brief", "art", "--draw", "sun=غلاية بتبخّر")
        self.assertEqual((code, [p["slot"] for p in got["problems"]]), (1, [self.slots[1], self.slots[3]]), "Wednesday has a picture of its own")
        code, got, _ = self.call("brief", "art", "--draw", "sun=كيسين بن", "--draw", "tue=كيسين  بن", "--draw", "thu=كنكة")
        self.assertEqual((code, [p["slot"] for p in got["problems"]]), (1, [self.slots[1]]))
        self.assertFalse((self.folders[0] / "art-brief.md").exists(), "nothing is sent before every cover has its own")
        spec = self.spec(0)
        for n in (1, 3, 4):
            spec["slides"][n]["free"] = {"html": "x", "from": "step-a:0"}
        spec["slides"][3]["title"] = "وزن البن"
        self.put(self.folders[0] / "spec.json", spec)
        code, got, err = self.call("brief", "art", "--draw", "sun=غلاية بتبخّر", "--draw", "tue=كيسين بن", "--draw", "thu=كنكة")
        self.assertEqual((code, err, len(got["briefs"])), (0, "", 4), got)
        first, third = (Path(got["briefs"][n]["file"]).read_text(encoding="utf-8") for n in (0, 2))
        self.assertIn("draw غلاية بتبخّر", first)
        self.assertIn("كيسين بن", first, "what the others draw")
        self.assertIn('Cover brief: {"viewBox": "0 0 900 540", "colors": {"line": "#111111"}}\n', first, "what to draw with is in the brief already")
        self.assertIn('By hand: s03\ns03 brief: {"slide": "s03", "viewBox": "0 0 900 560"}\n', first)
        self.assertIn("nothing to draw", third)
        self.assertNotIn("Cover brief", third)
        self.assertIn("s04.title: وزن البن", first, "the words of the post, so nobody has to open its file")
        self.assertNotIn(OTHERS[0]["title"], first)
        self.assertTrue(got["briefs"][0]["prompt"].startswith("Read " + got["briefs"][0]["file"]))
        self.assertEqual([[d["role"] for d in json.loads((f / "team-budget.json").read_text(encoding="utf-8"))["dispatches"]] for f in self.folders], [["cs-art-director"]] * 4)

    def test_a_shared_pass_is_recorded_on_every_post(self):
        code, got, err = self.call("budget", "dispatch", "cs-arabic-editor")
        self.assertEqual((code, err), (0, ""), got)
        record = lambda f: json.loads((f / "team-budget.json").read_text(encoding="utf-8"))
        self.assertEqual([[d["role"] for d in record(f)["dispatches"]] for f in self.folders], [["cs-arabic-editor"]] * 4)
        self.assertEqual(self.call("budget", "--day", "sun", "round", "fix")[0], 0)
        self.assertEqual([len(record(f)["rounds"]) for f in self.folders], [2, 1, 1, 1])
        code, got, _ = self.call("budget", "round", "fix")
        self.assertEqual((code, [p["slot"] for p in got["problems"]]), (1, [self.slots[0]]), "the first post is at its ceiling")


if __name__ == "__main__":
    unittest.main()
