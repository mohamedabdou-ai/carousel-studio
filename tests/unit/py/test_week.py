"""A week of posts (content-plan/scripts/week.py): which days, which topics, what is refused, and where a stopped week goes on.

Run: python -m unittest discover -s tests/unit/py -p "test_week.py"
"""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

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


def topic(title, source="claude", kind=SAVE, **why):
    return dict(kind, title=title, why=dict({"source": source}, **why))


class WeekCase(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.brand = self.root / "brands" / "raihan" / "brand.json"
        self.put(self.brand, BRAND)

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
        good[ids[2]] = dict(STEPS, title="3 حاجات بتسرق ريحة البن", idea="i9")
        code, got, _ = self.topics(good)
        self.assertEqual(code, 0, got)
        self.assertIn("من أفكارك: تخزين البن", got["card"])
        self.assertNotIn("i9", [i["id"] for i in self.plan()["ideaBank"]])

    def test_an_idea_is_never_lost(self):
        ids = self.ids()
        self.assertEqual(self.topics(self.good(ids))[0], 0)
        bank = lambda: [i["text"] for i in self.plan()["ideaBank"]]
        self.assertNotIn("تخزين البن", bank())
        self.assertEqual(self.topics({ids[2]: dict(STEPS, title="البن بيخاف من إيه؟", why={"source": "claude"})})[0], 0)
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
        code, got, _ = self.topics({ids[1]: None, ids[2]: dict(SEND, title="البن بيخاف من إيه؟", why={"source": "claude"})})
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


if __name__ == "__main__":
    unittest.main()
