"""A week of posts (content-plan/scripts/week.py): which days, which topics, what is refused, and where a stopped week goes on.

Run: python -m unittest discover -s tests/unit/py -p "test_week.py"
"""

import contextlib
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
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
    said = {"text": "يعمل كوباية تعجب ضيوفه"} if source == "claude" else {}
    return dict(kind, title=title, free="من سؤال الزباين", others=OTHERS, why=dict({"source": source}, **said, **why))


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

    def topics(self, slots, spare=None, more=(), **kw):
        data = {"slots": slots}
        if spare is not None:
            data["spare"] = spare
        return self.call("topics", "--file", self.put(self.root / "topics.json", data), *more, **kw)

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

    def test_what_open_puts_on_the_days_keeps_the_rules_of_a_week(self):
        for n in range(0, 40, 4):
            day = week.iso(week.date(2026, 12, 25) + week.timedelta(days=n))
            for days in ("", "sun,tue,thu", "sun,mon,tue,wed,thu"):      # as the month was planned, or on the days they named
                shutil.rmtree(self.brand.parent / "plans", ignore_errors=True)
                span = self.call("open", *(("--days", days) if days else ()), today=day)[1]["week"]
                plans = sorted((self.brand.parent / "plans").glob("plan-*.json"))
                row = [s for p in plans for s in json.loads(p.read_text(encoding="utf-8"))["slots"]]
                row = [s for s in sorted(row, key=lambda s: s["date"]) if span["from"] <= s["date"] <= span["to"]]
                self.assertEqual((len(row), week.rotation(row)), (len(days.split(",")) if days else 4, []), (day, days))
                self.assertNotIn("news", [s["architecture"] for s in row], "whether there is news is known only after a look")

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
            "4. **الخميس 31 ديسمبر:** سهرة الليلة القهوة عليك  ", "   اقتراح مني: يعمل كوباية تعجب ضيوفه", "",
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

    def test_a_suggestion_nobody_took_is_kept_by_its_headline(self):
        self.topics(self.good(self.ids()), topic("أرابيكا ولا روبوستا في كيسك؟", kind=REACH))
        self.assertEqual(self.call("ok")[0], 0)
        kept = [i["text"] for i in self.plan()["ideaBank"]]
        self.assertIn("أرابيكا ولا روبوستا في كيسك؟", kept)
        self.assertNotIn("يعمل كوباية تعجب ضيوفه", kept)

    def test_a_suggestion_says_what_the_reader_gets_and_claims_nothing(self):
        for text in ("", "الموضوع ده تريند دلوقتي", "أكتر سؤال بيوصل للمحمصات", "everyone is asking about it", "كلام " * 11):
            self.refused(lambda ids, g, text=text: g.update({ids[3]: dict(topic("سهرة الليلة القهوة عليك", kind=REACH), why={"source": "claude", "text": text})}),
                         "what the reader gets")

    def test_an_occasion_outside_the_week_is_refused(self):
        self.refused(lambda ids, g: g.update({ids[3]: topic("قهوة أول يوم رمضان", "occasion", REACH, text="ramadan-2027")}), "occasion")

    def test_a_headline_may_follow_any_family_of_the_library(self):
        self.refused(lambda ids, g: g[ids[1]].update(family="P99"), "P99")
        for family in [*(f"P{n}" for n in range(1, 17)), *(f"F{n}" for n in range(17, 24)), "S1", "S2", "S3"]:
            ids = self.ids()
            good = self.good(ids)
            good[ids[1]].update(family=family)
            self.assertNotIn("is not one of", json.dumps(self.topics(good)[1], ensure_ascii=False), family)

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

    def test_the_first_day_does_not_repeat_the_last_post_on_record(self):
        """A post made outside the plans is a neighbour too; one of a plan is known from there."""
        row = {"postId": "post-20261223-0001", "date": "2026-12-23", "family": "P11", "cta": "save", "architecture": "listicle"}
        self.put(self.brand, {**BRAND, "hooks": {"history": [row]}})
        self.refused(lambda ids, g: None, "as 2026-12-23, the post before it")
        self.put(self.brand, {**BRAND, "hooks": {"history": [row, {**row, "postId": "post-20261224-0001", "date": "2026-12-24", "family": "F21", "cta": "send", "architecture": "opinion"}]}})
        self.assertEqual(self.topics(self.good(self.ids()))[0], 0, "only the last one counts")

    def test_a_closing_they_want_on_every_post_is_on_every_post(self):
        """What they answered when the brand was set up: neither the turn of the closings nor the post to keep goes against it."""
        fits, last = week.platform()["cta"]["allowedByIntent"], {"postId": "post-20261224-0001", "date": "2026-12-24", "family": "F5", "architecture": "news"}
        families = ("P11", "F21", "P14", "P13")
        for kind in ("follow", "send", "save", "question", "keyword-dm", "topic", "ask"):
            with self.subTest(kind):
                shutil.rmtree(self.brand.parent / "plans", ignore_errors=True)
                self.put(self.brand, {**BRAND, "ext": {"ctaKind": kind}, "hooks": {"history": [{**last, **({"cta": kind} if kind in week.P.AR["cta"] else {})}]}})
                got = self.call("open")[1]
                closings = [s["cta"] for s in got["slots"]]
                self.assertTrue(all(c in fits[s["intent"]] for c, s in zip(closings, got["slots"])), got["slots"])
                self.assertEqual(got.get("closing"), kind if kind in week.P.AR["cta"] else None)
                if kind in ("keyword-dm", "topic", "ask"):      # a word in the comments needs something to send: a topic that has it says so
                    self.assertTrue(all(a != b for a, b in zip(closings, closings[1:])), closings)
                else:
                    self.assertEqual(set(closings), {kind})
                    good = self.good([s["slot"] for s in got["slots"]])
                    topics = {name: {**{k: v for k, v in t.items() if k not in SAVE}, "family": f} for (name, t), f in zip(good.items(), families)}
                    self.assertEqual(self.topics(topics)[0], 0, "what open gave is a week that can be made")
        self.put(self.brand, {**BRAND, "ext": {"ctaKind": "keyword-dm"}})
        sell = lambda t, architecture: {**t, "intent": "sell", "architecture": architecture, "cta": "keyword-dm"}
        names = [s["slot"] for s in self.call("open")[1]["slots"]]
        good = self.good(names)
        self.assertEqual(self.topics({**good, names[1]: sell(good[names[1]], "offer"), names[2]: sell(good[names[2]], "results")})[0], 0, "two files to send, one after the other")

    def test_a_cover_on_the_brand_s_record_counts_as_well(self):
        """Posts made on another computer, or in another folder, are known from the record alone."""
        rows = [("post-20261101-0001", "2026-11-01", "سهرة الليلة القهوة عليك"), ("post-20261210-0001", "2026-12-10", "ليه قهوتك بتطلع مرة؟\nالمياه السخنة زيادة")]
        self.put(self.brand, {**BRAND, "hooks": {"history": [{"postId": post, "date": day, "family": "F5"} for post, day, _ in rows]},
                              "ext": {"hookHistory": {post: {"text": text} for post, _, text in rows}}})
        self.assertEqual(self.call("open")[1]["pool"]["recent"], ["ليه قهوتك بتطلع مرة؟ المياه السخنة زيادة"], "the last month")
        self.refused(lambda ids, g: None, "the same topic as post-20261210-0001")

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
        self.refused(lambda ids, g: g[ids[2]].update(title="ابدا يومك بكوباية أحلى"), "«ابدا» → «أبدا»")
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

    def test_what_a_week_nobody_approved_took_from_the_bank_comes_back(self):
        """However late they return, and whichever month they return in: the idea of a day, and the idea of the spare."""
        ids, saved = self.ids(), {"i8": "تخزين البن", "i9": "أنواع البن"}
        plan = self.plan()
        plan["ideaBank"] += [{"id": i, "text": text, "source": "user"} for i, text in saved.items()]
        self.put(self.brand.parent / "plans" / "plan-2026-12.json", plan)
        good = {**self.good(ids), ids[2]: dict(STEPS, title="3 حاجات بتسرق ريحة البن", idea="i8", others=OTHERS)}
        self.assertEqual(self.topics(good, dict(REACH, title="أرابيكا ولا روبوستا في كيسك؟", idea="i9", others=OTHERS))[0], 0)
        got = self.call("open", today="2027-02-10")[1]
        self.assertLessEqual(set(saved.values()), {i["text"] for i in got["pool"]["ideas"]})
        self.assertNotIn("spare", got)

    def test_what_came_out_of_the_bank_goes_back_to_it(self):
        """Whoever put it there: a suggestion that was kept once is not thrown away with the day it was given."""
        file, bank = self.brand.parent / "plans" / "plan-2026-12.json", lambda: [(i["source"], i["text"]) for i in self.plan()["ideaBank"] if i["source"] != "audience-faq"]
        for source in ("claude", "repurposed"):
            with self.subTest(source):
                file.unlink(missing_ok=True)
                ids, kept = self.ids(), [(source, "أنواع البن"), (source, "تخزين البن")]
                plan = self.plan()
                plan["ideaBank"] = [{"id": f"i{n}", "text": text, "source": source} for n, (_, text) in enumerate(kept, 8)]
                self.put(file, plan)
                good = {**self.good(ids), ids[2]: dict(STEPS, title="3 حاجات بتسرق ريحة البن", idea="i9", others=OTHERS)}
                spare = dict(REACH, title="أرابيكا ولا روبوستا في كيسك؟", idea="i8", others=OTHERS)
                self.assertEqual(self.topics(good, spare)[0], 0)
                self.assertEqual(bank(), [])
                other = topic("البن بيخاف من إيه؟", kind=STEPS)
                self.assertEqual(self.topics({ids[2]: dict(good[ids[2]], title="ريحة البن بتروح فين؟", idea=None, why={"source": source, "text": "تخزين البن"})})[0], 0)
                self.assertEqual(bank(), [], "another headline for the same idea")
                self.assertEqual(self.topics({ids[2]: other}, topic("إمتى تطحن البن؟", kind=REACH))[0], 0)
                self.assertCountEqual(bank(), kept, "a suggestion that never was in the bank does not go there")

    def test_an_idea_without_words_of_its_own_is_kept_by_its_headline(self):
        bank = lambda: [i["text"] for i in self.plan()["ideaBank"] if i["source"] == "user"]
        ids = self.ids()
        plan = self.plan()
        next(s for s in plan["slots"] if s["id"] == ids[2])["title"] = "ميّة الحنفية وطعم القهوة"
        self.put(self.brand.parent / "plans" / "plan-2026-12.json", plan)
        good = {**self.good(ids), ids[2]: topic("3 حاجات بتسرق ريحة البن", "user", STEPS)}
        self.assertEqual(self.topics(good, topic("أرابيكا ولا روبوستا في كيسك؟", "user", REACH))[0], 0)
        self.assertEqual(bank(), ["ميّة الحنفية وطعم القهوة"], "the title the month plan had made room for another")
        self.assertEqual(self.topics({}, topic("إمتى تطحن البن؟", "user", REACH))[0], 0)
        self.assertEqual(bank()[1:], ["أرابيكا ولا روبوستا في كيسك؟"], "another spare took its place")
        self.call("open", today="2027-01-20")
        self.assertLessEqual({"إمتى تطحن البن؟", "3 حاجات بتسرق ريحة البن"}, {i["text"] for m in ("2026-12", "2027-01") for i in self.plan(m)["ideaBank"]}, "their days passed")

    def test_the_spare_goes_with_the_days_that_go_on(self):
        """The first day moves into the next month before anybody answered: the topic that waited beside the list still does."""
        ids = self.ids(today="2026-12-28")
        self.assertEqual(self.topics(self.good(ids), topic("أرابيكا ولا روبوستا في كيسك؟", "user", REACH, text="أنواع البن"), today="2026-12-28")[0], 0)
        self.assertEqual(self.call("open", "--from", "2027-01-02", today="2026-12-28")[1]["spare"]["title"], "أرابيكا ولا روبوستا في كيسك؟")
        self.assertNotIn("spare", self.plan()["ext"]["week"])

    def test_a_title_the_month_plan_had_is_not_lost(self):
        """The creator gave these days a topic long before this week: one is dropped, another gets a new topic."""
        ids, titles = self.ids(), ("البن المطحون بيموت بعد كام يوم", "ميّة الحنفية وطعم القهوة")
        plan = self.plan()
        for slot in plan["slots"]:
            if slot["id"] in ids[1:3]:
                slot["title"] = titles[ids.index(slot["id"]) - 1]
        self.put(self.brand.parent / "plans" / "plan-2026-12.json", plan)
        good = self.good(ids)
        code, got, _ = self.topics({ids[0]: good[ids[0]], ids[1]: None, ids[2]: good[ids[1]], ids[3]: good[ids[3]]})
        self.assertEqual(code, 0, got)
        self.assertEqual([i["text"] for i in self.plan()["ideaBank"] if i["source"] == "user"], list(titles))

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
        self.assertEqual((got["week"]["from"], got["next"]), ("2026-12-26", "finish"), "posts that wait for their word keep their week open")
        got = self.call("open", "--next", today="2026-12-28")[1]
        self.assertEqual(got["week"], {"from": "2027-01-01", "to": "2027-01-07"}, "another week starts after the last post that is made")
        self.assertEqual([s["status"] for s in got["slots"]], ["idea"] * len(got["slots"]))
        got = self.call("find", "--day", "thu", today="2026-12-28")[1]
        self.assertEqual((got["slot"], got["date"]), (ids[3], "2026-12-31"), "and the first one is still there to publish")

    def test_a_plan_whose_posts_were_made_in_another_chat(self):
        """Brand Home carries the plan to a new chat, and the folders of its posts stay behind: nothing there can be finished."""
        ids, folders = self.started(), self.root / "posts" / "raihan"
        for i in ids:
            self.call("mark", "--slot", i, "--status", "exported")
        kept = folders.rename(folders.with_name("elsewhere"))
        self.assertEqual(self.call("open")[1]["next"], "elsewhere")
        self.call("mark", "--slot", ids[0], "--status", "posted")
        self.assertEqual(self.call("open")[1]["next"], "elsewhere", "one that is out needs no folder")
        folders.mkdir()
        (kept / "post-20261231-0001").rename(folders / "post-20261231-0001")
        self.assertEqual(self.call("open")[1]["next"], "finish", "a post they deleted does not stop the others")

    def test_a_week_that_is_out_makes_room_for_the_next(self):
        for i in self.started():
            self.call("mark", "--slot", i, "--status", "posted")
        got = self.call("open", today="2026-12-28")[1]
        self.assertEqual((got["week"]["from"], got["next"]), ("2027-01-01", "topics"))

    def test_a_post_that_goes_out_late_brings_its_words_about_a_day(self):
        """What a reader would meet that may no longer be true, before anything is published, and an occasion that has passed."""
        ids = self.started()
        self.call("mark", "--slot", ids[3], "--status", "exported")
        line = {"field": "caption.body", "text": "بكرة أول يوم في السنة", "words": ["بكرة"]}
        self.answers["delivery"] = {"made": "2026-12-31", "goes": "2027-01-02", "lines": [line]}
        self.assertEqual(self.call("find", "--day", "thu", today="2027-01-02")[1]["dated"], [line])
        words = next(words for name, words in self.ran if name == "delivery" and "--dated" in words)
        self.assertEqual([words[words.index(flag) + 1] for flag in ("--on", "--made")], ["2027-01-02", "2026-12-31"])
        self.answers["delivery"] = {"made": "2026-12-31", "goes": "2026-12-31", "lines": []}
        self.assertFalse({"dated", "over"} & set(self.call("find", "--day", "thu", today="2026-12-31")[1]), "on its own day there is nothing to read")
        plan = self.plan()
        next(s for s in plan["slots"] if s["id"] == ids[3])["occasionId"] = "new-year-2027"
        self.put(self.brand.parent / "plans/plan-2026-12.json", plan)
        for goes, over in (("2027-01-01", None), ("2027-01-02", "رأس السنة الميلادية")):
            self.answers["delivery"] = {"made": "2026-12-31", "goes": goes, "lines": []}
            self.assertEqual(self.call("find", "--day", "thu", today="2026-12-31")[1].get("over"), over, "the day they chose for it counts")

    def test_find_a_post_by_its_day(self):
        ids = self.started()
        code, got, _ = self.call("find", "--day", "tue")
        self.assertEqual((code, got["slot"], got["title"], Path(got["post"]).name), (0, ids[1], "قول لي يومك أقولك بنك", "post-20261229-0001"))
        self.assertEqual(self.call("find", "--day", "tue", today="2026-12-30")[1]["slot"], ids[1], "a day that has just passed is still this week")
        self.assertEqual(self.call("find", "--day", "fri")[0], 1)

    def test_two_posts_of_the_same_weekday_wait_and_neither_is_taken_for_the_other(self):
        """A missed Thursday and the next one are both ready: which of them goes out is for the creator to say, never a guess."""
        self.started()
        later = {"today": "2026-12-30"}
        ids = [s["slot"] for s in self.call("open", "--next", "--days", "tue,thu", **later)[1]["slots"]]
        self.assertEqual(self.topics({ids[0]: topic("البن المحمص بيعيش قد إيه؟", "claude", STEPS), ids[1]: topic("أرابيكا ولا روبوستا في كيسك؟", "claude", REACH)}, **later)[0], 0)
        self.assertEqual(self.call("ok", **later)[0], 0)
        when, old, new = {"today": "2027-01-02"}, ("--week", "2026-12-26"), ("--week", "2027-01-01")
        self.assertEqual(self.call("find", "--day", "thu", **when)[1]["date"], "2027-01-07", "only one of them is made: no question")
        for one in (old, new):
            self.assertEqual(self.call("mark", "--day", "thu", "--status", "exported", *one, **when)[0], 0)
        for command in (("find",), ("mark", "--status", "posted")):
            code, _, err = self.call(*command, "--day", "thu", **when)
            self.assertEqual(code, 1, command)
            for word in ("E_WHICH", "2026-12-31", "--week 2026-12-26", "2027-01-07", "أرابيكا ولا روبوستا في كيسك؟", "--week 2027-01-01"):
                self.assertIn(word, err, command)
        self.assertEqual([self.call("find", "--day", "thu", *one, **when)[1]["date"] for one in (old, new)], ["2026-12-31", "2027-01-07"])
        self.assertEqual(self.call("find", "--day", "thu", today="2026-12-31")[1]["date"], "2026-12-31", "today's post is the one they mean")
        self.assertEqual(self.call("mark", "--day", "thu", "--status", "posted", *old, **when)[1]["date"], "2026-12-31")
        self.assertEqual(self.call("find", "--day", "thu", **when)[1]["date"], "2027-01-07", "the other one is out: no question any more")

    def test_mark_reaches_the_month_the_day_is_in(self):
        ids = self.ids(today="2026-12-28")
        self.topics(self.good(ids), today="2026-12-28")
        self.call("ok", today="2026-12-28")
        code, got, _ = self.call("mark", "--day", "sun", "--status", "posted", today="2026-12-28")
        self.assertEqual((code, got["date"]), (0, "2027-01-03"))
        self.assertEqual([s["status"] for s in self.plan("2027-01")["slots"] if s["date"] == "2027-01-03"], ["posted"])
        self.assertEqual(self.call("mark", "--day", "sun", "--status", "done", today="2026-12-28")[0], 64)


class Asked(WeekCase):
    """What the people who write to them want to know (``week.py asked``). The messages are other people's: they are counted and quoted here, and kept nowhere."""
    SAID = ["بتوصلوا للمنصورة؟", "التوصيل بكام؟ رقمي 01012345678", "👍", "البن بيفضل قد إيه؟", "بتوصلوا طنطا @raihan.coffee؟", "تمام",
            "عندكم فرع؟ ahmed@example.com", "البن بيفسد امتى؟ https://example.com/x", "طلب 48213377 وصل ناقص"]

    def asked(self, groups=None, *more, messages=None, **kw):
        file = self.put(self.root / "messages.json", self.SAID if messages is None else messages)
        return self.call("asked", "--messages", file, *(("--file", self.put(self.root / "groups.json", groups)) if groups is not None else ()), *more, **kw)

    def test_the_messages_are_numbered_without_who_wrote_them(self):
        code, got, err = self.asked()
        self.assertEqual((code, err, got["total"]), (0, "", 8))
        self.assertEqual(got["messages"], {"1": "بتوصلوا للمنصورة؟", "2": "التوصيل بكام؟ رقمي", "3": "البن بيفضل قد إيه؟", "4": "بتوصلوا طنطا؟", "5": "تمام",
                                           "6": "عندكم فرع؟", "7": "البن بيفسد امتى؟", "8": "طلب وصل ناقص"})
        self.assertFalse((self.brand.parent / "plans").exists(), "no week is needed, and none is opened")
        plain = self.root / "said.txt"
        plain.write_text("\ufeffبكام؟\n\n  بكام الكيلو؟  \n", encoding="utf-8")
        self.assertEqual(self.call("asked", "--messages", plain)[1]["messages"], {"1": "بكام؟", "2": "بكام الكيلو؟"})
        got = self.asked(messages=[f"سؤال {n}؟" for n in range(420)])[1]
        self.assertEqual((got["total"], got["older"], got["messages"]["1"], got["messages"]["300"]), (300, 120, "سؤال 120؟", "سؤال 419؟"), "the newest ones")
        self.assertEqual(self.asked(messages=["👍", "  "])[0], 1)

    def test_a_chat_copied_from_whatsapp(self):
        for block in ("[25/12/2026, 9:14:03 PM] Ahmed Ali: بتوصلوا للمنصورة؟\nوبكام؟\n[25/12/2026, 9:15:00 PM] ورشة طارق: أيوه\n[25/12/2026, 9:16:00 PM] Ahmed Ali: \u200eimage omitted\n[25/12/2026, 9:16:00 PM] Ahmed Ali: \u200eصورة مرفقة\n"
                      "[26/12/2026, 9:16:00 AM] منى: عندكم فرع؟",
                      "25/12/2026, 21:10 - Messages and calls are end-to-end encrypted.\n25/12/2026, 21:14 - Ahmed Ali: بتوصلوا للمنصورة؟\nوبكام؟\n25/12/2026, 21:15 - ورشة طارق: أيوه\n"
                      "25/12/2026, 21:16 - Ahmed Ali: <Media omitted>\n26/12/2026, 09:16 - منى: عندكم فرع؟",
                      "‏[٢٥/١٢/٢٠٢٦، ٩:١٤:٠٣ م] Ahmed Ali: بتوصلوا للمنصورة؟\nوبكام؟\n[٢٥/١٢/٢٠٢٦، ٩:١٥:٠٣ م] ورشة طارق: أيوه\n[٢٦/١٢/٢٠٢٦، ٩:١٦:٠٣ ص] منى: عندكم فرع؟",
                      "[9:14 PM, 12/25/2026] Ahmed Ali: بتوصلوا للمنصورة؟\nوبكام؟\n[9:15 PM, 12/25/2026] ورشة طارق: أيوه\n[9:16 AM, 12/26/2026] منى: عندكم فرع؟"):
            with self.subTest(block[:20]):
                file = self.root / "chat.txt"
                file.write_text(block, encoding="utf-8")
                got = self.call("asked", "--messages", file)[1]
                self.assertEqual((got["total"], set(got["names"])), (3, {"Ahmed Ali", "ورشة طارق", "منى"}), "their own answers are in it too, so who wrote is said")
                got = self.call("asked", "--messages", file, "--mine", "ورشة طارق")[1]
                self.assertEqual((got["messages"], "names" in got), ({"1": "بتوصلوا للمنصورة؟ وبكام؟", "2": "عندكم فرع؟"}, False))

    def test_a_number_is_nobodys_name_and_leaves_every_message(self):
        """Who is not among the creator's contacts is written as a phone number, and people write theirs in many ways."""
        file = self.root / "chat.txt"
        file.write_text("[25/12/2026, 9:14:03 PM] +20 101 234 5678: بتوصلوا؟\n[25/12/2026, 9:15:00 PM] ورشة طارق: أيوه\n[25/12/2026, 9:16:00 PM] \u202a+966 50 123 4567\u202c: عندكم فرع؟", encoding="utf-8")
        got = self.call("asked", "--messages", file)[1]
        self.assertEqual(got["names"], {"ورشة طارق": 1, "a number": 2}, "the creator is one of them, so there is somebody to name")
        self.assertEqual(self.call("asked", "--messages", file, "--mine", "a number")[0], 64)
        self.assertEqual(list(self.call("asked", "--messages", file, "--mine", "ورشة طارق")[1]["messages"].values()), ["بتوصلوا؟", "عندكم فرع؟"])
        file.write_text("[25/12/2026, 9:14 PM] +20 101 234 5678: بتوصلوا؟\n[25/12/2026, 9:16 PM] +20 101 234 9999: عندكم فرع؟", encoding="utf-8")
        self.assertNotIn("names", self.call("asked", "--messages", file)[1], "nobody here is the creator")
        file.write_text("[25/12/2026, 9:14 PM] Ahmed Ali: image omitted\n[25/12/2026, 9:16 PM] Mona: \u200eimage omitted", encoding="utf-8")
        code, got, _ = self.call("asked", "--messages", file)
        self.assertEqual((code, "Ahmed" in json.dumps(got)), (1, False), "a chat without a word in it is still a chat")
        said = ["+20 101-234-5678 كلموني", "+20 101–234–5678 كلموني", "كلموني 010–1234–5678 بسرعة", "٠١٠-١٢٣٤-٥٦٧٨ ده رقمي", "رقمي 010.1234.5678", "رقمي 0101/234/5678", "رقمي 966–50–123–4567", "عندكم 250/500/1000 جرام؟", "الكيلو بـ1.250 ولا 1,350؟", "من 9 لـ 6 يوم 25/12/2026؟"]
        self.assertEqual(list(self.asked(messages=said)[1]["messages"].values()), ["كلموني", "كلموني", "كلموني بسرعة", "ده رقمي", "رقمي", "رقمي", "رقمي", "عندكم 250/500/1000 جرام؟", "الكيلو بـ1.250 ولا 1,350؟", "من 9 لـ 6 يوم 25/12/2026؟"])

    def test_the_card_counts_each_question_and_says_where_to_start(self):
        self.post_with("post-20261220-0001", "قهوتك بتفسد امتى؟")
        groups = [{"question": "عندكم فرع؟", "messages": [6]}, {"question": "البن بيفضل صالح قد إيه؟", "messages": [3, 7], "example": 7, "post": "post-20261220-0001"},
                  {"question": "التوصيل فين وبكام؟", "messages": [1, 2, 4]}]
        self.assertIn({"post": "post-20261220-0001", "title": "قهوتك بتفسد امتى؟", "date": "2026-12-20"}, self.asked()[1]["posts"])
        code, got, err = self.asked(groups)
        self.assertEqual((code, err), (0, ""), got)
        self.assertEqual(got["card"].splitlines(), [
            "ده اللي الناس محتاجة تعرفه أكتر، من 8 رسايل:", "",
            "1. **التوصيل فين وبكام؟** في 3 رسايل  ", "   مثال: «بتوصلوا للمنصورة؟»",
            "2. **البن بيفضل صالح قد إيه؟** في رسالتين  ", "   مثال: «البن بيفسد امتى؟»  ", "   عندك بوست عنه: «قهوتك بتفسد امتى؟»، الأحد 20 ديسمبر", "",
            "وكمان: عندكم فرع؟", "",
            "أبدأ بـ«التوصيل فين وبكام؟»، أكتر سؤال لسه مالوش بوست. أحفظهم لمواضيعك الجاية؟"])
        self.assertFalse([w for name, w in self.ran if name == "brand_io"], "nothing is kept before their yes")
        got = self.asked([groups[1]])[1]
        self.assertTrue(got["card"].endswith("كل الأسئلة دي ليها بوستات عندك."), got["card"])
        got = self.asked([groups[0], {"question": "الأوردر ناقص؟", "messages": [8]}])[1]
        self.assertIn("2. **الأوردر ناقص؟** في رسالة واحدة", got["card"], "when nothing repeats, the list is what there is")

    def test_groups_that_do_not_fit_the_messages_are_refused(self):
        for groups, words in (([{"question": "بكام؟", "messages": [1, 9]}], "9 is no number"), ([{"question": "بكام؟", "messages": [1, 1]}], "twice"),
                              ([{"question": "بكام؟", "messages": []}], "messages"), ([{"question": " ", "messages": [1]}], "question"),
                              ([{"question": "بكام " * 40, "messages": [1]}], "120"), ([{"question": "بكام؟", "messages": [1], "example": 2}], "example"),
                              ([{"question": "بكام؟", "messages": [1]}, {"question": "بكام ؟", "messages": [2]}], "same question"),
                              *(([{"question": f"بتوصلوا لـ{who}؟", "messages": [2]}], "account name")
                                for who in ("01012345678", "٠١٠-١٢٣٤-٥٦٧٨", "010–1234–5678", "@raihan.coffee", "ahmed@example.com", "https://maps.example.com/x")),
                              ([{"question": "بكام؟", "messages": [1], "post": "post-20200101-0001"}], "post"), ({"question": "بكام؟"}, "list")):
            with self.subTest(words):
                code, got, err = self.asked(groups)
                self.assertIn(words, json.dumps(got.get("problems", "") if got else "", ensure_ascii=False) + err)
                self.assertIn(code, (1, 64))
                self.assertNotIn("المنصورة", err + json.dumps(got, ensure_ascii=False), "what somebody wrote is never in an error")
        self.assertEqual(self.call("asked", "--messages", self.put(self.root / "m.json", ["بكام؟"]), "--keep")[0], 64, "there is nothing to keep yet")

    def test_what_they_keep_is_the_first_to_write_about(self):
        self.answers["brand_io"] = "real"
        whole = {**BRAND, "version": 1, "onboarding": {"sections": dict.fromkeys(("identity", "audience", "voice", "visual", "strategy", "tools"), "done")}}
        self.put(self.brand, whole)
        self.post_with("post-20261220-0001", "قهوتك بتفسد امتى؟")
        groups = [{"question": "عندكم فرع؟", "messages": [6]}, {"question": "آخد أنهي بن؟", "messages": [3, 7]},
                  {"question": "البن بيفضل قد إيه؟", "messages": [3, 7], "post": "post-20261220-0001"}, {"question": "التوصيل فين وبكام؟", "messages": [1, 2, 4]}]
        code, got, err = self.asked(groups, "--keep")
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(got["kept"], 3, got)
        self.assertIn("حفظتهم", got["say"])
        faq = lambda: json.loads(self.brand.read_text(encoding="utf-8"))["audience"]["faq"]
        self.assertEqual(faq(), ["التوصيل فين وبكام؟", "آخد أنهي بن؟", "عندكم فرع؟", "ليه قهوتي بتطلع مرة؟"], "a question they had already moves up, and none is lost")
        self.assertEqual([q["text"] for q in self.call("open")[1]["pool"]["questions"]][:2], ["التوصيل فين وبكام؟", "آخد أنهي بن؟"])
        self.put(self.brand, whole)
        many = [{"question": f"سؤال رقم {n}؟", "messages": [1, 2] if n < 9 else [3]} for n in range(1, 16)]
        card = self.asked(many)[1]["card"]
        self.assertEqual(self.asked(many, "--keep")[1]["kept"], 12)
        self.assertEqual(faq()[:12], [g["question"] for g in many if g["question"] in card], "they said yes to the ones they saw")
        self.put(self.brand, {**whole, "audience": {"persona": "x", "faq": [f"سؤال قديم {n}" for n in range(28)]}})
        got = self.asked(groups, "--keep")[1]
        self.assertEqual((got["kept"], got["full"], len(faq())), (2, ["عندكم فرع؟"], 30), "a full record keeps every question they had")

    def test_every_dialect_says_the_whole_card(self):
        import week_more
        names = set(week_more.ASKED["eg"])
        for dialect, words in week_more.ASKED.items():
            self.assertEqual(set(words), names, dialect)
            for name in names - {"many"}:
                self.assertEqual(re.findall(r"\{\w+\}", words[name]), re.findall(r"\{\w+\}", week_more.ASKED["eg"][name]), (dialect, name))
        for dialect, total in (("gulf", "8 رسايل"), ("levant", "8 رسايل"), ("msa-white", "8 رسائل"), ("en", "8 messages")):
            self.put(self.brand, {**BRAND, "locale": {**BRAND["locale"], "dialect": dialect}})
            self.assertIn(total, self.asked([{"question": "التوصيل بكام؟", "messages": [1, 2, 4]}])[1]["card"], dialect)

    def post_with(self, name, headline):
        self.put(self.root / "posts" / "raihan" / name / "spec.json", {"id": name, "slides": [{"id": "s01", "type": "cover", "headline": headline}]})


class Posts(WeekCase):
    """An approved week whose words are written, and the other scripts as far as these tests need them."""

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

    def merge(self, target, fields):
        for key, value in fields.items():
            if value is None:
                target.pop(key, None)
            elif isinstance(value, dict) and isinstance(target.get(key), dict):
                self.merge(target[key], value)
            else:
                target[key] = value

    def hook(self, words):
        """spec_edit.py, on a spec too small for the real one."""
        spec, out = Path(words[words.index("--spec") + 1]), {}
        data = json.loads(spec.read_text(encoding="utf-8"))
        file = json.loads(Path(words[words.index("--file") + 1]).read_text(encoding="utf-8")) if "--file" in words else None
        slides = {s["id"]: s for s in data["slides"]}
        if words[0] == "apply":
            for target, fields in [(data, file.get("post", {})), *((slides[sid], fields) for sid, fields in file.get("slides", {}).items())]:
                self.merge(target, fields)
        elif words[0] == "log":
            data.setdefault("ext", {}).setdefault("teamLog", []).append({"k": words[1], "t": words[2]})
        elif words[0] == "proof" and file is None:
            out["fields"] = [{"field": f"{s['id']}.{k}", "text": s[k]} for s in data["slides"] for k in ("headline", "title", "body", "bridge") if s.get(k)]
            out["fields"] += [{"field": "caption." + k, "text": v} for k, v in (data.get("captionPack") or {}).items() if k != "alt"]
        elif words[0] == "proof":
            for row in file:
                sid, _, key = row["field"].partition(".")
                holder = data["captionPack"] if sid == "caption" else slides[sid]
                if holder.get(key) != row["from"]:
                    return 65, {}, f"{row['field']}: the words there now are «{holder.get(key)}»"
                holder[key] = row["to"]
            out["changed"] = [row["field"] for row in file]
        self.put(spec, data)
        return 0, out, ""

    def calls(self, name, *having):
        return [words for n, words in self.ran if n == name and set(having) <= set(words)]

    def spec(self, n):
        return json.loads((self.folders[n] / "spec.json").read_text(encoding="utf-8"))

    def built(self):
        self.assertEqual(self.call("build")[0], 0)
        self.ran.clear()

    def kit(self, folder, *rows):
        self.put(folder / "kit" / "qa-report.json", {"results": [dict(zip(("sev", "slide", "rule"), r), msg={"en": "why"}) for r in rows]})

    def ready(self, **board):
        """The editor read the words, and the other scripts find nothing wrong."""
        self.read_by_editor()
        self.nothing_wrong(**board)

    def nothing_wrong(self, **board):
        def kit(words):
            if words[0] == "status":
                return (0, {"state": "current"}, "")
            return 0, {"ok": True, "code": "c-" + Path(words[words.index("--post") + 1]).name}, ""

        self.answers.update(publish_kit=kit, board_check=lambda words: (0, {"findings": board.get(Path(words[words.index("--spec") + 1]).parent.name, [])}, ""))

    def words(self, **posts):
        """The editor's answer: PASS for every post that is not named."""
        answer = {slot: {"verdict": "PASS", "fixes": []} for slot in self.slots}
        answer.update({slot.replace("_", "-"): a for slot, a in posts.items()})
        return self.call("words", "--file", self.put(self.root / "words.json", {"posts": {k: v for k, v in answer.items() if v}}))

    def read_by_editor(self):
        self.assertEqual(self.words()[0], 0)
        self.ran.clear()


class Shoot(Posts):
    """What to photograph for a whole week (``week.py shoot``): every photo of the list has a place that takes it, and the posts are whole without them."""
    LIST = [{"shot": "إيدك وهي بتطحن البن، من قريب", "for": {"sun": "s01", "tue": "s03"}}, {"shot": "كيس البن مفتوح على الترابيزة", "for": {"tue": "s01", "wed": "s04"}},
            {"shot": "الكنكة على النار", "for": {"wed": "s03"}}]

    def setUp(self):
        super().setUp()
        self.answers["draw"] = lambda words: (0, {"places": [{"slide": "s01", "title": "الغلاف", "shape": "wide"}, {"slide": "s03", "title": "اطحن قبل ما تشرب", "shape": "any"},
                                                             {"slide": "s04", "title": "على نار هادية", "shape": "tall", "now": "drawing: كنكة"}],
                                                  "rest": [{"slide": "s02", "why": "its points, sides or figure need the whole page"}]}, "")

    def shoot(self, rows=None, *more):
        return self.call("shoot", *(("--file", self.put(self.root / "shots.json", rows)) if rows is not None else ()), *more)

    def test_the_places_a_photo_can_stand_on(self):
        code, got, _ = self.shoot()
        self.assertEqual((code, len(got["problems"])), (1, 4), "the words come first: they say what there is to see")
        self.assertIn("not written", got["problems"][0]["problem"])
        self.built()
        self.call("mark", "--day", "thu", "--status", "posted")
        code, got, err = self.shoot()
        self.assertEqual((code, err, [p["day"] for p in got["posts"]]), (0, "", ["sun", "tue", "wed"]), "one that is out needs none")
        first = got["posts"][0]
        self.assertEqual((first["title"], first["date"], [p["slide"] for p in first["places"]]), (self.titles[0], "الأحد 27 ديسمبر", ["s01", "s03", "s04"]))
        self.assertTrue(all("--brand" in w and w[0] == "photo" for w in self.calls("draw")))
        self.assertEqual([p["day"] for p in self.shoot(None, "--day", "tue")[1]["posts"]], ["tue"])

    def test_the_list_for_the_creator(self):
        self.built()
        spec = self.spec(2)
        spec["slides"].insert(1, dict(spec["slides"][1], id="s07"))      # a slide that was added: the reader counts, the id does not
        self.put(self.folders[2] / "spec.json", spec)
        code, got, err = self.shoot(self.LIST)
        self.assertEqual((code, err), (0, ""), got)
        self.assertEqual(got["card"].splitlines(), [
            "3 صور تكفّي أسبوعك:", "",
            "1. **إيدك وهي بتطحن البن، من قريب** (بالعرض)  ", "   الأحد 27 ديسمبر، الغلاف  ", "   الثلاثاء 29 ديسمبر، سلايد 3",
            "2. **كيس البن مفتوح على الترابيزة** (مرة بالعرض ومرة بالطول)  ", "   الثلاثاء 29 ديسمبر، الغلاف  ", "   الأربعاء 30 ديسمبر، سلايد 5",
            "3. **الكنكة على النار**  ", "   الأربعاء 30 ديسمبر، سلايد 4", "",
            "من غير صور: الخميس 31 ديسمبر.", "",
            "صوّر في نور النهار، وسيب مكان فاضي حوالين الحاجة. ابعتهم هنا وأنا أحط كل صورة في مكانها. ولو مالحقتش، البوستات بتكمّل من غيرهم."])
        self.assertTrue(self.shoot(self.LIST[:2])[1]["card"].startswith("صورتين يكفّوا أسبوعك:"))
        self.assertTrue(self.shoot(self.LIST[:1])[1]["card"].startswith("صورة واحدة تكفّي أسبوعك:"))

    def test_a_photo_without_a_place_is_not_on_the_list(self):
        self.built()
        row = lambda shot="الكنكة", **where: {"shot": shot, "for": where}
        for rows, words in (([row(sun="s02")], "whole page"), ([row(sun="s09")], "no slide s09"), ([row(fri="s01")], "no post"), ([row(sun="s01", tue="s01")], "two covers"),
                            ([row(sun="s01"), row("كيس", sun="s01")], "photo 1"), ([row("  ", sun="s01")], "shot"), ([row("ا" * 91, sun="s01")], "90"),
                            ([row(sun="s01"), row("الكنكه", sun="s03")], "same photo"), ([row(str(n) * 9, **{d: s}) for n, (d, s) in enumerate(
                                [(d, s) for d in ("sun", "tue", "wed") for s in ("s01", "s03", "s04")])], "8")):
            with self.subTest(words):
                code, got, _ = self.shoot(rows)
                self.assertEqual(code, 1, got)
                self.assertIn(words, json.dumps(got["problems"], ensure_ascii=False))
        for wrong in ({"shot": "x"}, [], [{"shot": "x"}], [row()], [row(sun=["s01"])], [dict(row(sun="s01"), how="wide")]):
            self.assertEqual(self.shoot(wrong)[0], 64, wrong)

    def test_every_dialect_says_the_whole_list(self):
        import week_more
        self.built()
        for name, words in week_more.SHOOT["eg"].items():
            for dialect, others in week_more.SHOOT.items():
                self.assertEqual(set(others), set(week_more.SHOOT["eg"]), dialect)
                fields = lambda value: [re.findall(r"\{\w+\}", part) for part in (value if isinstance(value, tuple) else (value,))]
                self.assertEqual(fields(others[name]), fields(words), (dialect, name))
        for dialect, start in (("gulf", "3 صور تكفي"), ("levant", "3 صور بيكفّوا"), ("msa-white", "3 صور تكفي"), ("en", "3 photos cover")):
            self.put(self.brand, {**BRAND, "locale": {**BRAND["locale"], "dialect": dialect}})
            self.assertTrue(self.shoot(self.LIST)[1]["card"].startswith(start), dialect)


class Making(Posts):
    """The posts of an approved week, made together: what one post lacks never holds the others."""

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
        first = next(w for w in self.calls("script_to_spec", "--script") if Path(w[w.index("--out") + 1]) == self.folders[0])      # they run side by side
        self.assertEqual(first[-4:], ["--intent", "save", "--brand", str(self.brand.resolve())])
        self.assertEqual({s["status"] for s in self.plan()["slots"] if s.get("specId")}, {"scripted"})
        self.ran.clear()
        self.assertEqual(self.call("build")[0], 0)
        self.assertEqual(self.calls("script_to_spec"), [], "words that did not change are not imported again")

    def test_words_with_other_slides_start_the_post_over_until_somebody_saw_it(self):
        """A real week lost five turns here: Sunday was written again a slide shorter, and the record of its first build refused it, twice."""
        self.built()
        script, folder = self.folders[0] / "script.md", self.folders[0]
        record, write = folder / "spec.edits.json", self.write
        os.utime(script, (4e9, 4e9))        # newer than the post, whenever that was made

        def refuse(words):
            if "--script" in words and str(folder) in words and "--discard-edits" not in words:
                return 75, {}, "cs-error: E_CONFLICT: the saved edits belong to a different post or slide structure; use …"
            return write(words)

        self.answers["script_to_spec"] = refuse
        for again in (1, 2):    # the tool keeps the edits it leaves behind, and never writes over a file it kept before
            self.put(record.with_name("spec.edits.json.bak"), {"kept": again})
            self.ran.clear()
            code, got, _ = self.call("build")
            self.assertEqual((code, got["posts"][0].get("problems")), (0, None), got)
            self.assertEqual(["--discard-edits" in w for w in self.calls("script_to_spec", "--script")], [False, True])
        kept = sorted((f.name, json.loads(f.read_text(encoding="utf-8"))["kept"]) for f in folder.glob("spec.edits*.bak"))
        self.assertEqual(kept, [("spec.edits.2.json.bak", 1), ("spec.edits.3.json.bak", 2)])

        def refused(why):
            self.ran.clear()
            code, got, _ = self.call("build")
            self.assertEqual((code, "slide structure" in got["posts"][0]["problems"][0]), (1, True), why)
            self.assertEqual(self.calls("script_to_spec", "--discard-edits"), [], why)

        spec = self.spec(0)
        self.put(folder / "spec.json", {**spec, "assets": [{"id": "photo-1", "tool": "photo"}]})
        refused("a photo of the creator's is on it")
        self.put(folder / "spec.json", {**spec, "assets": [{"id": "draw-1", "tool": "drawing"}]})
        self.put(folder.parent / "week-20261227" / "page.json", {"week": "2026-12-27", "to": "2027-01-02", "rounds": [{"posts": {self.slots[0]: {"id": folder.name}}}]})
        refused("the creator saw it on the page")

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

    def test_a_post_knows_its_week_and_its_record_follows_the_cover(self):
        self.built()
        self.assertEqual([self.spec(n)["ext"]["week"] for n in range(4)], ["2026-12-26"] * 4, "its neighbours are in the plan (C7)")
        self.assertEqual(self.spec(0)["hook"]["cover"], self.titles[0])
        self.call("export", "--day", "sun")
        self.assertEqual(self.calls("spec_edit", "apply"), [], "nothing changed on the cover")
        spec = self.spec(0)
        spec["slides"][0]["headline"] = "قهوتك مرة؟\n==المياه السبب=="
        self.put(self.folders[0] / "spec.json", spec)
        self.ran.clear()
        self.call("export", "--day", "sun")
        hook = self.spec(0)["hook"]
        self.assertEqual((hook["cover"], hook["text"], len(hook["alternates"])), ("قهوتك مرة؟ المياه السبب", "قهوتك مرة؟ ==المياه السبب==", 2), "the words they changed on the page")
        self.assertEqual([words[0] for _, words in self.ran][:2], ["apply", "export"], "before its pictures: the record is a part of what they approve")

    def test_a_note_about_something_that_was_corrected_goes_with_it(self):
        self.built()
        self.ready()
        for n, rows in enumerate(([], [("FIX", "s03", "D2.overflow")])):
            spec = self.spec(n)
            spec.setdefault("ext", {})["openNotes"] = ["سلايد 3: الكلام خارج من مكانه"]
            self.put(self.folders[n] / "spec.json", spec)
            self.kit(self.folders[n], *rows)
        self.call("check", "--day", "sun,tue")
        self.assertEqual([self.spec(n)["ext"]["openNotes"] for n in (0, 1)], [[], ["سلايد 3: الكلام خارج من مكانه"]])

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
        self.assertNotIn("«فتحت:»", problem)
        seal()
        self.assertEqual(self.call("check", "--day", "sun")[0], 0)
        (pictures / "03.png").write_bytes(b"a slide more")
        self.assertIn("add 03.png to its «فتحت:» line", self.call("check", "--day", "sun")[1]["posts"][0]["problems"][0])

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
                            {"rule": "ORTH.x", "sev": "NOTE", "original": "a", "fix": "b", "slide": "s03", "el": "body"},
                            {"rule": "ORTH.taa", "sev": "FIX", "confidence": 0.65, "original": "صوره", "fix": "صورة", "el": "captionPack.body"}]}    # his pictures: the editor's to judge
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

    def test_two_posts_with_one_plain_slide_in_the_same_place_both_have_it_made_by_hand(self):
        def write(words):
            answer = self.write(words)
            if "--script" in words:
                file = Path(words[words.index("--out") + 1]) / "spec.json"
                spec = json.loads(file.read_text(encoding="utf-8"))
                for slide in spec["slides"][1:-1]:
                    slide.update(title="عنوان", body="كلام") if slide["id"] == "s03" else slide.update(items=[{"title": "صف"}])
                self.put(file, spec)
            return answer

        self.answers["script_to_spec"] = write
        self.assertEqual({p["signature"] for p in self.call("build")[1]["posts"]}, {"s03"}, "the only slide of plain words is never left with an icon")

    def test_words_written_again_choose_the_hand_made_slide_again(self):
        def write(words):
            answer = self.write(words)
            if "--script" in words:
                file = Path(words[words.index("--out") + 1]) / "spec.json"
                spec = json.loads(file.read_text(encoding="utf-8"))
                spec["slides"][2].update(title="عنوان", body="كلام")
                spec["slides"][3].update(items=[{"title": "صف"}], visual={"signature": True})     # where the build before had it
                self.put(file, spec)
            return answer

        self.answers["script_to_spec"] = write
        self.assertEqual(self.call("build", "--day", "sun")[1]["posts"][0]["signature"], "s03")
        self.put(self.folders[1] / "fill.json", {"edits": {"s04": {"visual": {"signature": True}}}})
        self.assertEqual(self.call("build", "--day", "tue")[1]["posts"][0]["signature"], "s04", "the writer may name it")

    def test_a_slide_with_the_creators_photo_is_not_designed_again(self):
        photo = {"slot": "photo", "assetId": "photo-1"}

        def write(words):
            answer = self.write(words)
            if "--script" in words:
                file = Path(words[words.index("--out") + 1]) / "spec.json"
                spec = json.loads(file.read_text(encoding="utf-8"))
                for slide in spec["slides"][1:-1]:
                    slide.update(title="عنوان", body="كلام")
                self.put(file, spec)
            return answer

        self.answers["script_to_spec"] = write
        self.assertEqual(self.call("build", "--day", "sun")[1]["posts"][0]["signature"], "s03")
        for hand, taken in (("s03", "s04"), (None, "s03")):     # beside the slide made by hand, and in its place
            spec = self.spec(0)
            for slide in spec["slides"]:
                slide.pop("media", None)
                slide["visual"] = {"signature": True} if slide["id"] == hand else {}
                if slide["id"] == taken:
                    slide["media"] = photo
            self.put(self.folders[0] / "spec.json", spec)
            self.ran.clear()
            row = self.call("build", "--day", "sun")[1]["posts"][0]
            self.assertEqual(row.get("signature"), hand)
            (compiled,) = self.calls("identity", "compile")
            self.assertNotIn("--signature", compiled, "nobody asked for another slide by hand")
        self.put(self.brand, {**BRAND, "ext": {"styleChoice": "notebook"}})
        self.assertEqual(self.call("build")[1]["posts"][0]["toDraw"], ["s02", "s04", "s05"])
        self.read_by_editor()
        self.answers["draw"] = lambda words: (0, {"needed": "--slide" in words, "slide": words[-1]}, "")
        (brief,) = self.call("brief", "art", "--day", "sun")[1]["briefs"]
        self.assertIn("By hand: s02 s04 s05\n", Path(brief["file"]).read_text(encoding="utf-8"))

    def test_a_guessed_icon_says_which_name_was_not_found(self):
        self.answers["identity"] = lambda words: (0, {"pages": [], "guessed": [{"id": "s02", "icon": "scissors"}, {"id": "s03", "icon": "mail", "at": "sides.1"},
                                                                               {"id": "s04", "icon": "clock", "at": "items.0"}, {"id": "s05", "icon": "wheat", "at": "bullets.1"}]}, "")
        self.put(self.folders[0] / "fill.json", {"edits": {"s02": {"visual": {"anchor": {"kind": "icon", "icon": "hammer"}}}}})

        def write(words):
            answer = self.write(words)
            if "--script" in words:
                file = Path(words[words.index("--out") + 1]) / "spec.json"
                spec = json.loads(file.read_text(encoding="utf-8"))
                spec["slides"][1].update(title="قصّ الورقة")
                spec["slides"][2].update(sides=[{"label": "قبل", "text": "كلام"}, {"text": "الكرسي بيميل"}])
                spec["slides"][3].update(items=[{"title": "اطحنه", "text": "ناعم"}])
                spec["slides"][4].update(bullets=["أول", "كيس ==الدقيق=="])
                self.put(file, spec)
            return answer

        self.answers["script_to_spec"] = write
        self.assertEqual(self.call("build", "--day", "sun")[1]["posts"][0]["guessed"],
                         ["s02 «قصّ الورقة»: scissors, there is no icon hammer", "s03.sides.1 «الكرسي بيميل»: mail", "s04.items.0 «اطحنه»: clock", "s05.bullets.1 «كيس الدقيق»: wheat"],
                         "the words it stands beside")

    def test_the_same_icon_twice_in_one_post_is_named(self):
        """A real post had the same cake on two of its slides, and the one who made it told the creator instead of choosing another."""
        icons = [{"id": "s01", "icon": "cake"}, {"id": "s02", "icon": "cake"}, {"id": "s04", "icon": "clock"}, {"id": "s05", "icon": "cake"}]
        self.answers["identity"] = lambda words: (0, {"pages": [], "guessed": icons}, "")
        self.put(self.folders[0] / "fill.json", {"edits": {"s03": {"visual": {"anchor": {"kind": "icon", "icon": "clock"}}}}})
        said = [g.partition("»: ")[2] for g in self.call("build", "--day", "sun")[1]["posts"][0]["guessed"]]
        self.assertEqual(said, ["cake", "cake", "clock, as on s03", "cake, as on s02"], "the cover gets a drawing of its own")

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
        for words in (f"# {self.slots[0]} (الأحد 27 ديسمبر)", f"# {self.slots[3]} (الخميس 31 ديسمبر)", "s03.title: سيب الميّة / تهدى", "s03.bridge: وبعدين"):
            self.assertIn(words, copy)
        self.assertNotIn(OTHERS[0]["title"], copy, "a headline nobody sees is not proofread")
        files = dict(re.findall(r"(?m)^([^:\n]+) file: (.+)$", brief))
        self.assertEqual(Path(files.pop("Answer")), Path(got["briefs"][0]["file"]).parent / "words.json")
        self.assertEqual(len(files), 4, "the copy, the dialect and both rule files")
        for file in files.values():
            self.assertTrue(Path(file).is_file(), file)
        for f in self.folders:
            self.assertEqual([d["role"] for d in json.loads((f / "team-budget.json").read_text(encoding="utf-8"))["dispatches"]], ["cs-arabic-editor"])

    def spent(self):
        return [[d["role"][3:] for d in json.loads((f / "team-budget.json").read_text(encoding="utf-8"))["dispatches"]] for f in self.folders]

    def test_a_brief_written_twice_is_one_agent_and_the_covers_are_still_drawn(self):
        """A real week lost its drawings here: Sunday's words changed after the proofread, its brief was written twice, and no agent was left for the art."""
        self.built()
        self.call("brief", "editor")
        first = self.slots[0]
        self.assertEqual(self.words(**{first: {"verdict": "PASS", "fixes": [{"field": "s03.body", "from": "x", "why": "جملة تانية"}]}})[0], 1)
        spec = self.spec(0)
        spec["slides"][2].update(title="سيب الميّة تهدى")
        self.put(self.folders[0] / "spec.json", spec)
        self.call("brief", "editor")
        self.call("brief", "editor", "--day", "sun")
        self.assertEqual(self.spent(), [["arabic-editor"] * 2] + [["arabic-editor"]] * 3, "one for the first words, one for the new ones")
        code, got, _ = self.call("words", "--file", self.put(self.root / "one.json", {"posts": {first: {"verdict": "PASS", "fixes": []}}}))
        self.assertEqual((code, [p["slot"] for p in got["posts"]]), (0, [first]), "the others were read before, and nobody asks about them again")
        self.answers["draw"] = lambda words: (0, {"needed": "--slide" not in words}, "")
        things = [f"--draw={day}={thing}" for day, thing in zip(("sun", "tue", "wed", "thu"), ("غلاية بتبخّر", "كيسين بن", "مطحنة", "كنكة"))]
        code, got, _ = self.call("brief", "art", *things)
        self.assertEqual((code, [b.get("agent") for b in got["briefs"]]), (0, ["cs-art-director"] * 4), got)
        self.assertEqual(self.spent()[0], ["arabic-editor", "arabic-editor", "art-director"])

    def test_with_no_agent_left_the_brief_is_written_all_the_same(self):
        self.built()
        self.read_by_editor()
        for _ in range(3):
            self.call("budget", "--day", "sun", "dispatch", "cs-arabic-editor")
        self.answers["draw"] = lambda words: (0, {"needed": False}, "")
        code, got, _ = self.call("brief", "art")
        self.assertEqual((code, [b.get("agent") for b in got["briefs"]]), (0, [None] + ["cs-art-director"] * 3), got)
        alone = got["briefs"][0]
        self.assertIn("yourself", alone["yours"])
        self.assertNotIn("prompt", alone)
        text = Path(alone["file"]).read_text(encoding="utf-8")
        self.assertIn("Guide file:", text)
        self.assertNotIn("REFUSED", text)
        self.assertEqual(self.spent(), [["arabic-editor"] * 3] + [["art-director"]] * 3)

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
        for n in range(4):
            row = self.spec(n)["ext"]["teamLog"][0]
            self.assertEqual((row["k"], row["t"][:4]), ("editor", "PASS"))

    def test_a_word_the_last_check_would_stop_at_comes_back_before_the_pictures(self):
        self.built()
        doubt = {"issues": [{"rule": "ORTH.taa", "sev": "FIX", "confidence": 0.65, "original": "صوره", "fix": "صورة", "el": "captionPack.body"}]}
        self.answers["ortho_lint"] = lambda words: (1, doubt, "") if str(self.folders[2]) in words[1] else (0, {"issues": []}, "")
        code, got, _ = self.words()
        self.assertEqual((code, [bool(p.get("problems")) for p in got["posts"]]), (1, [False, False, True, False]))
        self.assertIn("«صوره»", got["posts"][2]["problems"][0])
        self.assertIn("other words", got["posts"][2]["problems"][0])
        self.assertFalse((self.spec(2).get("ext") or {}).get("teamLog"), "no PASS is written over it")

    def test_a_correction_inside_a_sourced_sentence_asks_for_its_source_before_the_pictures(self):
        self.built()
        spec = self.spec(1)
        spec["slides"][2]["body"] = "قال الخبير انه جرّبها"
        self.put(self.folders[1] / "spec.json", spec)
        rows = {"qa": {"results": [{"sev": "FIX", "rule": "SRC1.team-claim", "msg": {"en": "nobody checked it"}}, {"sev": "FIX", "rule": "C2.cta-words", "msg": {"en": "long"}}]}}
        self.answers["validate"] = lambda words: (1, rows, "")
        fix = {"field": "s03.body", "from": "قال الخبير انه جرّبها", "to": "قال الخبير إنه جرّبها", "why": "همزة"}
        code, got, _ = self.words(**{self.slots[1]: {"verdict": "VETO", "fixes": [fix]}})
        self.assertEqual([len(p.get("problems", [])) for p in got["posts"]], [0, 1, 0, 0], "words that did not change were checked when they were written")
        self.assertIn("SRC1.team-claim", got["posts"][1]["problems"][0])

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

    def test_the_help_names_every_value_a_topic_may_have(self):
        shown = "".join(week.__doc__.split())
        for values in (week.P.INTENTS, week.P.AR["cta"], week.P.FAMILIES_BY_ARCH, week.P.SOURCES):
            for value in values:
                self.assertRegex(shown, rf'[|"]{re.escape(value)}[|,.:"]')

    def test_a_made_post_starts_again_from_another_topic_or_goes(self):
        self.built()
        new = topic("البن بيخاف من إيه؟", "claude", REACH)
        code, got, _ = self.topics({self.slots[3]: new})
        self.assertEqual((code, '"replace": true' in got["problems"][0]["problem"]), (1, True), "a list sent twice never throws a post away")
        code, got, _ = self.topics({self.slots[3]: dict(new, replace=True)})
        self.assertEqual((code, got["next"]), (0, "approval"), got)
        self.assertIn("البن بيخاف من إيه؟", got["lines"][self.slots[3]])
        self.assertNotIn("replace", json.dumps(self.plan()))
        got = self.call("ok")[1]
        self.assertEqual([(Path(p["post"]).name, p["status"]) for p in got["posts"]][2:], [("post-20261230-0001", "scripted"), ("post-20261231-0002", "angled")])
        self.assertTrue(self.folders[3].is_dir(), "what was made stays on the disk")
        code, got, _ = self.topics({self.slots[2]: dict(topic(self.titles[2], "user", STEPS, text="تخزين البن"), replace=True)})
        self.assertEqual(code, 0, "the post that was left is not «the same topic»: " + json.dumps(got, ensure_ascii=False))
        self.assertEqual(self.topics({self.slots[2]: dict(topic(self.titles[2] + "؟", "user", STEPS, text="تخزين البن"))})[0], 0, "nor on the next change")
        self.call("ok")
        code, got, _ = self.topics({self.slots[1]: None})
        self.assertEqual((code, list(got["lines"])), (0, [self.slots[0], *self.slots[2:]]), got)
        self.call("mark", "--slot", self.slots[0], "--status", "posted")
        for entry in (None, dict(new, replace=True)):
            self.assertEqual(self.topics({self.slots[0]: entry})[0], 1, "it is out")

    def test_the_headline_is_spelled_as_the_post_spells_it(self):
        self.titles[1] = self.titles[1].replace("أقولك", "اقولك").replace("بنك", "بُنك")
        self.assertEqual(self.call("build")[0], 0)
        self.assertEqual([s["title"] for s in self.plan()["slots"] if s.get("why")], self.titles)
        self.assertEqual(self.spec(1)["hook"]["cover"], self.titles[1])

    def test_a_post_whose_words_were_refused_says_that_and_nothing_else(self):
        real = self.write
        self.answers["script_to_spec"] = lambda words: (2, {}, "E_SCHEMA: /slides/5/number/value must be of type string") if "--fill" in words and self.folders[1].name in str(words) else real(words)
        self.answers["validate"] = lambda words: (2, {"qa": {"results": [{"sev": "BLOCK", "rule": "C9.alt-missing", "slide": "s01", "msg": {"en": "no alt"}}] if self.folders[1].name in str(words) else []}}, "")
        code, got, _ = self.call("build")
        self.assertEqual((code, [p.get("problems") for p in got["posts"]]), (1, [None, ["E_SCHEMA: /slides/5/number/value must be of type string"], None, None]))

    def test_a_shared_pass_is_recorded_on_every_post(self):
        code, got, err = self.call("budget", "dispatch", "cs-arabic-editor")
        self.assertEqual((code, err), (0, ""), got)
        record = lambda f: json.loads((f / "team-budget.json").read_text(encoding="utf-8"))
        self.assertEqual([[d["role"] for d in record(f)["dispatches"]] for f in self.folders], [["cs-arabic-editor"]] * 4)
        self.assertEqual(self.call("budget", "--day", "sun", "round", "fix")[0], 0)
        self.assertEqual([len(record(f)["rounds"]) for f in self.folders], [2, 1, 1, 1])
        code, got, _ = self.call("budget", "round", "fix")
        self.assertEqual((code, [p["slot"] for p in got["problems"]]), (1, [self.slots[0]]), "the first post is at its ceiling")


class Between(Posts):
    def test_the_next_week_goes_on_when_it_is_asked_for_again(self):
        """Nobody approved the next week yet: the same message again goes on with it, and never starts among the posts of the week before."""
        first = self.call("open", "--next")[1]
        again = self.call("open")[1]
        self.assertGreater(first["week"]["from"], "2026-12-31")
        self.assertEqual([again["week"], [s["slot"] for s in again["slots"]]], [first["week"], [s["slot"] for s in first["slots"]]])
        self.assertNotIn("note", again)

    def test_a_week_opened_before_one_that_is_made_is_named(self):
        when = {"today": "2026-11-26"}
        got = self.call("open", "--from", "2026-11-27", "--days", "sun,tue", **when)[1]
        self.assertIn("--week 2026-11-27", got["note"])
        ids = [s["slot"] for s in got["slots"]]
        good = self.good(self.slots)
        code, got, err = self.topics({ids[0]: good[self.slots[0]], ids[1]: None}, more=("--week", "2026-11-27"), **when)
        self.assertEqual((code, err), (0, ""), got)
        self.assertEqual([s["date"] for s in self.plan("2026-11")["slots"] if s.get("why")], ["2026-11-29"])


class Answers(Posts):
    """A week made, and somebody to answer about it."""

    TAGS = "#قهوة #بن"

    def setUp(self):
        super().setUp()
        self.built()
        self.approvals, self.stale = [], set()

    def ship(self, folder, pictures=None, caption="كلام الكابشن\nوآخر سطر", **handoff):
        """What an export and a check leave behind, as small as it can be."""
        slides = json.loads((folder / "spec.json").read_text(encoding="utf-8"))["slides"]
        for n, slide in enumerate(slides, 1):
            file = folder / "kit" / "3x4" / f"{n:02}-{slide['type']}.png"
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(f"{folder.name} {slide['id']} {(pictures or {}).get(slide['id'], '')}".encode())
        film = folder / "publish" / "3x4" / "01-cover.mp4"
        film.parent.mkdir(parents=True, exist_ok=True)
        film.write_bytes(b"film")
        (film.parent / "02-x.png").write_bytes(b"two")
        (folder / "publish" / "caption.txt").write_text(caption, encoding="utf-8")
        self.put(folder / "publish" / "handoff.json", {
            "files": [{"order": 1, "path": "3x4/01-cover.mp4", "kind": "video"}, {"order": 2, "path": "3x4/02-x.png", "kind": "image"}],
            "caption": {"text": f"{caption}\n{self.TAGS}"}, "hashtags": self.TAGS.split(), "altText": {"perFile": [f"وصف {s['id']}" for s in slides]}, "route": None, **handoff})
        alt = json.loads((week.R.DESIGN / "data" / "publish-card.json").read_text(encoding="utf-8"))["labels"]["altReady"]["eg"]
        self.put(folder / "publish" / "card.json", {"code": "c-" + folder.name, "at": "2026-12-25T10:00:00Z", "text":
                 f"الحساب: @raihan.coffee\nالكابشن (20 حرف):\n{caption}\nالهاشتاجات (2): {self.TAGS}\nأول كومنت: «أهلًا»\n{alt}\nقول «انشر»"})

    def shipped(self):
        """Every post exported and checked, and nothing shown yet."""
        self.read_by_editor()
        for folder in self.folders:
            self.ship(folder)
        for slot in self.slots:
            self.call("mark", "--slot", slot, "--status", "exported")
        self.answers.update({"build_studio": self.page, "review_sheet.mjs": {"covers": 4}, "publish_kit": self.kit_says, "spec_edit": self.signs})
        self.ran.clear()

    def reshape(self, n, order):
        """The slides of a post in another order, or fewer of them: every picture has another number on it."""
        spec = self.spec(n)
        spec["slides"] = [dict(spec["slides"][at], n=place) for place, at in enumerate(order, 1)]
        self.put(self.folders[n] / "spec.json", spec)
        for file in (self.folders[n] / "kit" / "3x4").glob("*.png"):
            file.unlink()
        self.ship(self.folders[n], {s["id"]: f"{s['n']} of {len(order)}" for s in spec["slides"]})

    def page(self, words):
        self.put(Path(words[words.index("--out") + 1]), {"a page": "here"})
        return 0, {"out": words[words.index("--out") + 1], "bytes": 9}, ""

    def kit_says(self, words):
        folder = words[words.index("--post") + 1]
        if words[0] == "status":
            return 0, {"state": "stale" if folder in self.stale else "current"}, ""
        return (0, {"ok": True}, "") if words[words.index("--same") + 1] == "c-" + Path(folder).name else (2, {"refusals": [{"message": "changed"}]}, "")

    def signs(self, words):
        if words[0] == "approve":
            self.approvals.append((Path(words[words.index("--spec") + 1]).parent.name, words[1]))
            return 1, {"approval": {"at": "now"}}, ""       # an open FIX does not stop an approval
        return self.hook(words)

    @property
    def folder(self):
        return self.root / "posts" / "raihan" / "week-20261226"

    def drawn(self):
        """What the page was made of."""
        return json.loads((self.folder / "week.json").read_text(encoding="utf-8"))

    def show(self):
        code, got, err = self.call("page")
        self.assertEqual((code, err), (0, ""), got)
        return got

    def answer(self, text, more=(), **kw):
        file = self.root / "reply.txt"
        file.write_text(text if isinstance(text, str) else json.dumps(text, ensure_ascii=False), encoding="utf-8")
        return self.call("reply", "--file", file, *more, **kw)

    def pasted(self, *said, notes="", number=1):
        """The text the page copies."""
        days = ["الأحد 27", "الثلاثاء 29", "الأربعاء 30", "الخميس 31"]
        names = {"ok": "تمام", "edit": "تعديل", "back": "رجعت في موافقتي", "?": "لسه"}
        lines = [f"{day}: {names[s]}" + ("\n" + notes if s == "edit" else "") for day, s in zip(days, said)]
        marks = " ".join(f"{slot}={s}" for slot, s in zip(self.slots, said))
        return "ردّي على محتوى الأسبوع (27 إلى 31 ديسمبر):\n\n" + "\n".join(lines) + f"\n\n[2026-12-26 #{number}] {marks}"


class Showing(Answers):
    """The page a creator reviews the week on, what they answer, and the day each post goes out."""

    def setUp(self):
        super().setUp()
        self.shipped()

    def test_the_page_shows_what_will_go_out(self):
        self.assertEqual(self.call("open")[1]["next"], "page")
        got = self.show()
        self.assertEqual((got["next"], got["round"], Path(got["page"]).name, Path(got["picture"]).name), ("reply", 1, "week.html", "covers.png"))
        self.assertEqual([p["day"] for p in got["posts"]], ["الأحد 27", "الثلاثاء 29", "الأربعاء 30", "الخميس 31"])
        self.assertIn("«تمام»", got["say"], "the message names the page's own buttons")
        self.assertIn("عدّل الأربعاء 30", got["say"])
        page = self.drawn()
        self.assertEqual((page["week"], page["round"], page["dates"]), ("2026-12-26", 1, "27 إلى 31 ديسمبر"))
        post = page["posts"][0]
        self.assertEqual((post["slot"], post["title"], post["when"], post["ok"]), (self.slots[0], self.titles[0], "8:30 بالليل", False))
        self.assertEqual(post["caption"], {"before": "الحساب: @raihan.coffee\nالكابشن (20 حرف):", "text": "كلام الكابشن\nوآخر سطر\n" + self.TAGS, "after": "أول كومنت: «أهلًا»"})
        self.assertEqual([s["id"] for s in post["slides"]], ["s01", "s02", "s03", "s04", "s05", "s06"])
        self.assertEqual((Path(post["slides"][0]["clip"]).name, "clip" in post["slides"][1], post["slides"][1]["alt"]), ("01-cover.mp4", False, "وصف s02"))
        self.assertNotIn("c-post", json.dumps([got, page]), "the card's code stays in its file")

    def test_the_page_says_where_the_figures_come_from(self):
        """The check records that the creator was told where each figure comes from: this page is where they are."""
        told = {self.folders[0].name: {"sources": ["مصدر 37%: تقرير البن"], "notes": ["تقرير البن: العينة 40 محل بس"]}}
        self.answers["delivery"] = lambda words: (0, told.get(Path(words[words.index("--post") + 1]).name, {}), "")
        self.show()
        sunday, tuesday = self.drawn()["posts"][:2]
        self.assertEqual((sunday["check"], sunday["caption"]["after"].splitlines()), (["تقرير البن: العينة 40 محل بس"], ["أول كومنت: «أهلًا»", "مصدر 37%: تقرير البن"]))
        self.assertEqual((tuesday["check"], tuesday["caption"]["after"]), ([], "أول كومنت: «أهلًا»"))
        self.assertTrue(all("--sources" in w and "--no-card" not in w for w in self.calls("delivery")), "the card says the rest")
        self.assertEqual(self.show()["round"], 1)
        self.answer(self.pasted("ok", "?", "?", "?"))
        self.show()
        sunday = self.drawn()["posts"][0]
        self.assertEqual((sunday["ok"], sunday["check"], "مصدر 37%: تقرير البن" in sunday["caption"]["after"]), (True, [], True))
        self.answers["delivery"] = lambda words: (65, {}, "Cannot prepare delivery: x")
        code, _, err = self.call("page")
        self.assertNotEqual(code, 0)
        self.assertIn("Cannot prepare delivery: x", err, "no page without them")

    def test_the_same_page_again_is_the_same_round(self):
        self.show()
        self.assertEqual(self.show()["round"], 1)
        self.assertEqual(self.call("page", "--link", "https://claude.ai/x")[0], 0)
        self.assertEqual(self.show()["link"], "https://claude.ai/x", "the next round goes to the address the creator has")

    def test_a_post_that_is_not_ready_is_named_and_the_rest_are_shown(self):
        self.call("mark", "--slot", self.slots[3], "--status", "designed")
        got = self.show()
        self.assertEqual(([p["slot"] for p in got["posts"]], [p["slot"] for p in got["left"]], got["next"]), (self.slots[:3], [self.slots[3]], "finish"))
        self.assertEqual(self.drawn()["dates"], "27 إلى 30 ديسمبر")
        for slot in self.slots[:3]:
            self.call("mark", "--slot", slot, "--status", "designed")
        self.assertIn("week.py check", self.call("page")[2])

    def test_the_answer_from_the_page(self):
        self.show()
        code, got, err = self.answer(self.pasted("ok", "ok", "edit", "?", notes="- سلايد ٣: اكتب المقاسات: كيلو\n  وربع كيلو\n- الكابشن: شيل آخر سطر"))
        self.assertEqual((code, err, got["next"]), (0, "", "edit"))
        self.assertEqual((got["approved"], got["open"]), (self.slots[:2], [self.slots[3]]))
        notes = got["edits"][0]
        self.assertEqual((notes["day"], Path(notes["post"]).name), ("wed", self.folders[2].name))
        self.assertEqual([(n.get("slide") or n["about"], n["note"]) for n in notes["notes"]], [("s03", "اكتب المقاسات: كيلو\nوربع كيلو"), ("caption", "شيل آخر سطر")])
        self.assertEqual(sorted(self.approvals), sorted((f.name, stage) for f in self.folders[:2] for stage in ("script", "design")), "both approvals, on those two posts only")
        self.assertIn("الأحد 27، الثلاثاء 29", got["say"])

    def test_a_slide_of_the_look_gets_a_page_for_its_new_words(self):
        """A point more needs a page with a place for it: the export asks the look for one, for the posts that wear it."""
        for n, sid in ((1, "s03"), (2, "s03"), (2, "s04")):
            spec = self.spec(n)
            next(s for s in spec["slides"] if s["id"] == sid)["free"] = {"html": "x", "from": "list-a:0"}
            self.put(self.folders[n] / "spec.json", spec)
        by_hand = self.spec(2)
        by_hand["slides"][1]["free"] = {"html": "x"}
        self.put(self.folders[2] / "spec.json", by_hand)
        self.show()
        got = self.answer(self.pasted("ok", "ok", "edit", "?", notes="- سلايد 2: كبّر الرسمة\n- سلايد 3: زوّد نقطة\n- الكابشن: أقصر"))[1]
        self.assertEqual([(n.get("slide"), n.get("free", False)) for n in got["edits"][0]["notes"]], [("s02", True), ("s03", False), (None, False)],
                         "only a slide made by hand is drawn again by hand")
        self.ran.clear()
        kit = self.answers["publish_kit"]
        self.answers["publish_kit"] = lambda words: (1, {"state": "pending"}, "") if words[0] == "export" else kit(words)
        self.answers["identity"] = {"pages": []}
        self.assertEqual(self.call("export", "--day", "sun,tue,wed")[0], 0)
        asked = {Path(w[w.index("--spec") + 1]).parent.name: w[w.index("--refit") + 1:] for w in self.calls("identity", "compile")}
        self.assertEqual(asked, {self.folders[1].name: [], self.folders[2].name: ["s03"]}, "a post without the look is left alone, and so is a page made by hand")
        self.assertLess(max(n for n, (name, _) in enumerate(self.ran) if name == "identity"), min(n for n, (name, _) in enumerate(self.ran) if name == "publish_kit"))
        self.answers["identity"] = {"pages": [{"id": "s03", "status": "needs-design"}]}
        code, got, _ = self.call("export", "--day", "wed")
        self.assertEqual((code, got["posts"][0]["state"], "s03" in got["posts"][0]["problems"][0]), (1, "ready", True))
        self.answers["identity"] = lambda words: (65, {"detail": "no such look"}, "") if words[0] == "compile" else (0, {}, "")
        self.assertIn("no such look", self.call("export", "--day", "wed")[1]["posts"][0]["problems"][0])

    def test_an_approved_cover_goes_on_the_brand_s_record(self):
        """What a later post may not repeat, the cover and the word its comments ask for, and where the address of this one is kept."""
        self.show()
        self.ran.clear()
        self.assertEqual(self.answer(self.pasted("ok", "?", "edit", "ok", notes="- سلايد 2: كبّر الرسمة"))[0], 0)
        noted = [w for w in self.calls("brand_io")]
        self.assertEqual([(w[0], w[w.index("--slug") + 1], Path(w[w.index("--spec") + 1]).parent.name) for w in noted],
                         [("record-hook", "raihan", self.folders[0].name), ("record-hook", "raihan", self.folders[3].name)])
        last = max(n for n, (name, words) in enumerate(self.ran) if words[:1] == ["approve"])
        self.assertGreater(min(n for n, (name, _) in enumerate(self.ran) if name == "brand_io"), last, "one after another, once all are approved: the brand has one writer at a time")

    def test_what_changed_after_the_page_is_never_approved(self):
        self.show()
        self.ship(self.folders[0], {"s02": "new"})      # another picture than the one they saw
        self.stale.add(str(self.folders[1]))            # other words than the ones on the pictures
        code, got, _ = self.answer(self.pasted("ok", "ok", "ok", "ok"))
        self.assertEqual((code, got["moved"], got["approved"], got["next"]), (0, self.slots[:2], self.slots[2:], "page"))
        self.assertEqual({name for name, _ in self.approvals}, {f.name for f in self.folders[2:]})

    def test_a_post_that_changed_after_its_export_is_never_shown(self):
        """The page would show the old pictures, and a yes to them would count for words nobody saw."""
        self.show()
        self.stale.update(str(f) for f in self.folders[1:3])
        code, got, err = self.call("page")
        self.assertEqual((code, got), (1, ""))
        for word in ("الثلاثاء 29، الأربعاء 30", "week.py export", "--day tue,wed"):
            self.assertIn(word, err)
        self.stale.clear()
        self.assertEqual(self.show()["round"], 1, "nothing was written")

    def test_after_an_edit_the_page_shows_what_was_and_what_is(self):
        self.show()
        self.answer(self.pasted("ok", "edit", "?", "?", notes="- سلايد 3: كبّر الرقم\n- سلايد 5: غيّر اللون\n- الكابشن: شيل آخر سطر"))
        self.assertEqual([(u["where"], u["note"]) for u in self.show()["undone"]], [("s03", "كبّر الرقم"), ("s05", "غيّر اللون"), ("caption", "شيل آخر سطر")], "nothing was done yet")
        before = json.loads((self.folder / "page.json").read_text(encoding="utf-8"))["rounds"][0]["posts"][self.slots[1]]["slides"]
        self.ship(self.folders[1], {"s03": "bigger", "s04": "moved with it"}, caption="كلام الكابشن")
        got = self.show()
        self.assertEqual((got["round"], got["next"]), (2, "reply"))
        self.assertEqual(got["posts"][:2], [{"slot": self.slots[0], "day": "الأحد 27", "approved": True}, {"slot": self.slots[1], "day": "الثلاثاء 29", "changed": ["s03", "s04", "caption"]}])
        self.assertEqual([(u["where"], u["note"]) for u in got["undone"]], [("s05", "غيّر اللون")], "a note nobody carried out is not lost")
        self.assertIn("«تمام كده»", got["say"])
        sunday, tuesday = self.drawn()["posts"][:2]
        self.assertTrue(sunday["ok"])
        slides = {s["id"]: s for s in tuesday["slides"]}
        self.assertEqual((slides["s03"]["was"], slides["s03"]["note"], slides["s04"]["note"]), ({row[0]: row[1] for row in before}["s03"], "كبّر الرقم", ""))
        self.assertNotIn("was", slides["s05"])
        self.assertEqual((tuesday["caption"]["was"], tuesday["caption"]["note"]), ("كلام الكابشن\nوآخر سطر\n" + self.TAGS, "شيل آخر سطر"))
        self.approvals.clear()
        code, got, _ = self.answer(self.pasted("ok", "ok", "ok", "ok"))
        self.assertEqual((code, got["moved"], got["approved"]), (0, [self.slots[1]], [self.slots[0], *self.slots[2:]]), "the answer to the first page says nothing about the change")
        self.assertNotIn(self.folders[0].name, {name for name, _ in self.approvals}, "Sunday was approved already")
        code, got, _ = self.answer(self.pasted("ok", "ok", "ok", "ok", number=2))
        self.assertEqual((code, got["next"]), (0, "publish"))
        self.assertIn("انشر بوست الأحد 27", got["say"])
        got = self.show()
        self.assertEqual((got["round"], got["next"], got["say"]), (2, "publish", "اتسجلت موافقتك على الأحد 27، الثلاثاء 29، الأربعاء 30، الخميس 31.\n\nقول «انشر بوست الأحد 27» وقت ما تحب."),
                         "the same page, which knows that all of it is approved")
        self.assertEqual([p["ok"] for p in self.drawn()["posts"]], [True] * 4)

    def test_what_was_fixed_before_anybody_answered_is_not_a_change(self):
        """The assistant may find a fault in the pictures before the creator has seen the page."""
        self.show()
        self.ship(self.folders[1], {"s03": "fixed"})
        got = self.show()
        self.assertEqual((got["round"], [p.get("changed") for p in got["posts"]]), (2, [None] * 4))
        self.assertIn("أسبوعك جاهز", got["say"])
        self.answer(self.pasted("ok", "?", "?", "?", number=2))
        self.ship(self.folders[1], {"s03": "fixed again"})
        self.assertEqual(self.show()["posts"][1]["changed"], ["s03"], "they answered on that page, so they saw what was there")

    def test_a_slide_that_left_is_gone_from_the_page_and_a_new_number_is_no_change(self):
        self.show()
        self.answer(self.pasted("ok", "edit", "?", "?", notes="- سلايد 3: احذف السلايد ده\n- سلايد 5: كبّر الكلام"))
        before = json.loads((self.folder / "page.json").read_text(encoding="utf-8"))["rounds"][0]["posts"][self.slots[1]]["slides"]
        self.reshape(1, [n for n, _ in enumerate(before) if n != 2])
        got = self.show()
        self.assertEqual((got["posts"][1]["changed"], [u["where"] for u in got["undone"]]), (["s03"], ["s05"]))
        post = self.drawn()["posts"][1]
        self.assertEqual(post["gone"], [{"id": "s03", "n": 3, "was": before[2][1], "note": "احذف السلايد ده"}])
        self.assertEqual([s["id"] for s in post["slides"] if s.keys() & {"was", "fresh", "changed"}], [])

    def test_a_slide_that_moved_is_shown_where_its_note_asked_for_it(self):
        self.show()
        self.answer(self.pasted("ok", "edit", "?", "?", notes="- سلايد 5: خليه بعد الغلاف"))
        self.reshape(1, [0, 4, 1, 2, 3, *range(5, len(self.spec(1)["slides"]))])
        got = self.show()
        self.assertEqual((got["posts"][1]["changed"], got.get("undone")), (["s05"], None))
        self.assertEqual([(s["id"], s["note"]) for s in self.drawn()["posts"][1]["slides"] if s.get("was")], [("s05", "خليه بعد الغلاف")])

    def test_a_slide_that_joined_gets_a_page_of_the_look(self):
        spec = self.spec(1)
        for s in spec["slides"][1:]:
            s["free"] = {"html": "x", "from": "list-a:0"}
        spec["slides"].insert(3, {"id": "s09", "n": 4, "type": "item", "title": "سلايد زيادة"})
        self.show()
        self.put(self.folders[1] / "spec.json", spec)
        kit = self.answers["publish_kit"]
        self.answers["publish_kit"] = lambda words: (1, {"state": "pending"}, "") if words[0] == "export" else kit(words)
        self.answers["identity"] = {"pages": []}
        self.call("export", "--day", "tue")
        self.assertEqual([w[w.index("--refit") + 1:] for w in self.calls("identity", "compile")], [["s09"]])

    def test_a_look_made_for_the_week_is_offered_once(self):
        spec = self.spec(0)
        self.put(self.folders[0] / "spec.json", dict(spec, ext=dict(spec.get("ext") or {}, lookDraft=True)))
        self.assertIn("«ثبّت الشكل ده»", self.show()["say"])
        self.answer(self.pasted("ok", "edit", "?", "?", notes="- سلايد 3: كبّر الرقم"))
        self.ship(self.folders[1], {"s03": "bigger"})
        self.assertNotIn("ثبّت الشكل", self.show()["say"])
        said = (week.SKILLS / "carousel-create" / "scripts" / "delivery.py").read_text(encoding="utf-8")
        for dialect, lines in week.R.SAY.items():
            self.assertIn(f'look="{lines["look"]}"', said, f"{dialect}: the words one post uses")

    def test_an_approval_can_be_taken_back(self):
        self.show()
        self.answer(self.pasted("ok", "ok", "ok", "ok"))
        self.assertEqual(self.answer(self.pasted("?", "ok", "ok", "ok"))[1]["approved"], self.slots[1:], "a page opened again in another browser knows of no answer")
        self.assertTrue(self.call("find", "--day", "sun")[1]["approved"])
        code, got, err = self.answer(self.pasted("back", "ok", "ok", "ok"))
        self.assertEqual((code, err, got["open"], got["next"]), (0, "", [self.slots[0]], "reply"))
        self.assertIn("لغيت موافقتك على الأحد 27.", got["say"])
        self.assertNotIn("لسه من غير رد", got["say"], "they did answer")
        got = self.call("find", "--day", "sun")[1]
        self.assertEqual((got["approved"], "card" in got), (False, True))
        self.assertEqual(self.answer({"back": ["tue"]})[1]["open"], self.slots[:2])
        self.assertFalse(self.call("find", "--day", "tue")[1]["approved"])
        self.assertTrue(self.call("find", "--day", "wed")[1]["approved"])

    def test_words_around_the_answer_are_handed_over(self):
        self.show()
        said = self.pasted("ok", "ok", "edit", "?", notes="- سلايد 3: اكتب المقاسات\nكيلو وربع")
        got = self.answer("صباح الخير\n" + said.replace("الثلاثاء 29: تمام", "الثلاثاء 29: تمام\nبس كبّر اللوجو") + "\n\nوغيّر صورة الأحد")[1]
        self.assertEqual(got["also"], ["صباح الخير", "بس كبّر اللوجو", "وغيّر صورة الأحد"])
        self.assertEqual([n["note"] for n in got["edits"][0]["notes"]], ["اكتب المقاسات\nكيلو وربع"], "a line under a note is still that note")
        self.assertNotIn("also", self.answer(said)[1])
        self.call("mark", "--day", "wed", "--status", "posted")
        got = self.answer(said)[1]
        self.assertEqual((got["also"], got.get("edits")), (["الأربعاء 30: تعديل", "- سلايد 3: اكتب المقاسات", "كيلو وربع"], None), "a post that is out changes no more, and its note is not lost")

    def test_the_notes_of_a_day_that_left_never_land_on_another(self):
        """They dropped a day after the page was made, and then paste what that page copied."""
        self.show()
        self.assertEqual(self.topics({self.slots[2]: None})[0], 0)
        said = self.pasted("ok", "edit", "edit", "?", notes="- سلايد 3: اكتب المقاسات").rpartition("اكتب المقاسات")
        got = self.answer(said[0] + "شيل الرقم" + said[2])[1]
        self.assertEqual([(p["slot"], [n["note"] for n in p["notes"]]) for p in got["edits"]], [(self.slots[1], ["اكتب المقاسات"])])
        self.assertEqual(got["also"], ["الأربعاء 30: تعديل", "- سلايد 3: شيل الرقم"])

    def test_what_they_add_in_the_chat_joins_their_notes_on_the_page(self):
        self.show()
        notes = lambda got: [(n.get("slide") or n["about"], n["note"]) for n in got["edits"][0]["notes"]]
        self.answer(self.pasted("ok", "ok", "edit", "?", notes="- سلايد 3: اكتب المقاسات"))
        more = {"edits": [{"day": "wed", "caption": True, "note": "شيل آخر سطر"}, {"day": "wed", "slide": 3, "note": "وكبّر الرقم"}]}
        for _ in range(2):       # the same command run again adds nothing
            self.assertEqual(notes(self.answer(more)[1]), [("s03", "اكتب المقاسات\nوكبّر الرقم"), ("caption", "شيل آخر سطر")])
        self.assertEqual(notes(self.call("find", "--day", "wed")[1]), [("s03", "اكتب المقاسات\nوكبّر الرقم"), ("caption", "شيل آخر سطر")])
        got = self.answer(self.pasted("ok", "ok", "edit", "?", notes="- سلايد 2: أقصر"))[1]
        self.assertEqual(notes(got), [("s02", "أقصر"), ("caption", "شيل آخر سطر"), ("s03", "وكبّر الرقم")], "the page says all that is written on it now, and nothing about the chat")
        self.assertEqual(self.show()["round"], 1)
        self.answer({"ok": ["wed"]})
        self.assertEqual(notes(self.answer({"edits": [{"day": "wed", "note": "خليه أخف"}]})[1]), [("the whole post", "خليه أخف")], "what they approved in between is settled")

    def test_notes_on_a_page_that_is_behind_come_back_with_the_words_of_today(self):
        self.show()
        self.ship(self.folders[2], {"s03": "new"})
        said = self.pasted("?", "edit", "edit", "?", notes="- سلايد 3: اكتب المقاسات")
        got = self.answer(said)[1]
        self.assertEqual((got["moved"], [p["slot"] for p in got["edits"]], [p["slot"] for p in got["older"]]), ([self.slots[2]], [self.slots[1]], [self.slots[2]]))
        self.assertEqual([(n["slide"], n["note"], "now" in n) for n in got["older"][0]["notes"]], [("s03", "اكتب المقاسات", True)])
        self.call("mark", "--slot", self.slots[2], "--status", "designed")
        self.assertEqual(self.show()["round"], 2, "the third post is being made again: this page shows the others")
        got = self.answer(said)[1]
        self.assertEqual((got["moved"], [p["slot"] for p in got["older"]]), ([self.slots[2]], [self.slots[2]]))
        self.assertNotIn("moved", self.answer({"ok": ["sun"]})[1], "nothing was said about it")

    def test_a_post_of_the_week_before_is_changed_by_its_week(self):
        """The next week is being made while two posts of this one wait: a change to one of them never lands on the same day of the other week."""
        self.show()
        self.answer(self.pasted("ok", "ok", "ok", "ok"))
        when = {"today": "2026-12-30"}
        ids = [s["slot"] for s in self.call("open", "--next", "--days", "tue,thu", **when)[1]["slots"]]
        code, got, _ = self.topics({ids[0]: topic("البن المحمص بيعيش قد إيه؟", "claude", STEPS), ids[1]: topic("أرابيكا ولا روبوستا في كيسك؟", "claude", REACH)}, **when)
        self.assertEqual(code, 0, got)
        self.assertEqual(self.call("ok", **when)[0], 0)
        got = self.call("find", "--day", "thu", **when)[1]
        self.assertEqual((got["date"], got["week"]), ("2026-12-31", "2026-12-26"))
        self.assertIn("--week", self.call("check", "--day", "thu", **when)[2], "the week on top has no post to check that day")
        this = ("--week", got["week"])
        self.answer({"edits": [{"day": "thu", "slide": 3, "note": "أقصر"}]}, more=this, **when)
        self.ship(self.folders[3], {"s03": "shorter"})
        self.nothing_wrong()
        code, got, err = self.call("check", "--day", "thu", *this, **when)
        self.assertEqual((code, err, [Path(p["post"]).name for p in got["posts"]]), (0, "", [self.folders[3].name]))
        got = self.call("page", *this, **when)[1]
        self.assertEqual((got["round"], [p.get("changed") for p in got["posts"]]), (2, [None, None, None, ["s03"]]))
        self.assertEqual(self.call("open", **when)[1]["week"]["from"], "2027-01-01", "the new week is still the one on top")
        self.assertNotIn("week", self.call("find", "--day", "tue", today="2027-01-04")[1])

    def test_an_answer_in_the_chat(self):
        self.show()
        code, got, err = self.answer({"ok": "all", "edits": [{"day": "wed", "slide": 2, "note": "أقصر"}, {"day": "wed", "note": "خليه أخف"}]})
        self.assertEqual((code, err, got["approved"]), (0, "", [self.slots[0], self.slots[1], self.slots[3]]))
        self.assertEqual([(n.get("slide") or n["about"], n["note"]) for n in got["edits"][0]["notes"]], [("s02", "أقصر"), ("the whole post", "خليه أخف")])
        wednesday = [s for s in self.plan()["slots"] if s["id"] == self.slots[2]]
        for written, slide in ((3, "s04"), ("3", "s04"), ("s03", "s03")):       # s02 left this post: the third slide is s04
            said = json.dumps({"edits": [{"day": "wed", "slide": written, "note": "أقصر"}]})
            self.assertEqual(week.R.read_chat_reply(said, wednesday, {self.slots[2]: ["s01", "s03", "s04"]})[self.slots[2]]["notes"], {slide: "أقصر"}, repr(written))
        for wrong in ({"ok": ["fri"]}, {"edits": [{"day": "sun", "slide": 9, "note": "x"}]}, {"edits": [{"day": "sun", "slide": "s", "note": "x"}]},
                      {"edits": [{"day": "sun", "slide": True, "note": "x"}]}, {"edits": [{"day": "sun"}]}, {"yes": 1}, "كله تمام", []):
            with self.subTest(wrong):
                self.assertEqual(self.answer(wrong)[0], 65)

    def test_an_answer_to_another_page_is_refused(self):
        self.assertEqual(self.answer(self.pasted("ok", "ok", "ok", "ok"))[0], 1, "nothing was shown yet")
        self.show()
        for text in (self.pasted("ok", "ok", "ok", "ok", number=2), self.pasted("ok", "ok", "ok", "ok").replace("[2026-12-26", "[2026-12-19")):
            code, _, err = self.answer(text)
            self.assertEqual((code, "E_STALE" in err), (1, True))
        self.assertEqual(self.approvals, [])

    def test_publishing_needs_exactly_what_was_approved(self):
        self.show()
        got = self.call("find", "--day", "sun")[1]
        self.assertEqual((got["approved"], got["code"], "انشر" in got["card"]), (False, "c-" + self.folders[0].name, True), "no answer yet: the card is shown first")
        self.answer(self.pasted("ok", "ok", "?", "?"))
        got = self.call("find", "--day", "sun")[1]
        self.assertEqual((got["approved"], "card" in got, len(got["waiting"])), (True, False, 3))
        self.assertEqual((Path(got["folder"]).name, sorted(p.name for p in Path(got["folder"]).iterdir())), ("1-sun-27", ["01-cover.mp4", "02-x.png", "caption.txt"]))
        self.answer({"ok": ["wed"]})
        got = self.call("find", "--day", "wed")[1]
        self.assertEqual((got["approved"], "card" in got), (True, True), "they said it in the chat: they may not have seen the page")
        self.ship(self.folders[1], caption="كلام تاني", route={"kind": "tool"})
        got = self.call("find", "--day", "tue")[1]
        self.assertEqual((got["approved"], "كلام تاني" in got["card"], "folder" in got), (False, True, False))

    def test_after_one_post_goes_out_the_rest_wait(self):
        self.show()
        self.answer(self.pasted("ok", "ok", "ok", "ok"))
        self.ran.clear()
        code, got, _ = self.call("mark", "--day", "sun", "--status", "posted")
        self.assertEqual((code, got["say"]), (0, "بوست الأحد 27 اتنشر.\nالباقي جاهز ومستني كلمتك: الثلاثاء 29، الأربعاء 30، الخميس 31."))
        self.assertEqual(self.calls("review_sheet.mjs")[0][-1], ",".join(self.slots[1:]))
        self.assertEqual(Path(got["picture"]).name, "waiting.png")
        self.assertEqual(self.call("open")[1]["next"], "publish")
        for day in ("tue", "wed", "thu"):
            code, got, _ = self.call("mark", "--day", day, "--status", "posted")
        self.assertIn("كده أسبوعك كله اتنشر.", got["say"])
        self.assertNotIn("picture", got)

    def test_the_names_of_the_days_in_every_dialect(self):
        slot = {"date": "2026-12-27", "time": "20:30"}
        for dialect, name, time in (("eg", "الأحد 27", "8:30 بالليل"), ("msa-white", "الأحد 27", "8:30 مساءً"), ("en", "Sunday 27", "8:30 PM")):
            self.put(self.brand, dict(BRAND, locale=dict(BRAND["locale"], dialect=dialect)))
            one = week.Week(self.brand, "2026-12-25")
            self.assertEqual((week.R.day(one, slot), week.R.clock(one, slot)), (name, time))
            self.assertEqual(week.R.dates(one, [{"date": "2026-12-29"}, {"date": "2027-01-02"}]), "29 Dec to 2 Jan" if dialect == "en" else "29 ديسمبر إلى 2 يناير")
            for hour, part in ((9, 0), (13, 1), (16, 2), (23, 3), (0, 0 if dialect == "en" else 3)):
                self.assertTrue(week.R.clock(one, {"time": f"{hour:02}:00"}).endswith(week.R.SAY[dialect]["clock"][part]))


def place(slide, **parts):
    return {"slides": {slide: {"visual": {"place": {part: {"y": y} for part, y in parts.items()}}}}}


class Changed(Answers):
    """The creator writes under a slide and the page does it there and then: the same change is made in the post, and what they said yes to stays approved."""

    AT = 1766685600000
    PACK = {"firstLine": "أول سطر", "body": "الكلام كله", "cta": "احفظه", "hashtags": ["#قهوة", "#بن"]}
    DOWN = ("s01", "نزل الرسمة شوية", place("s01", media=48), 1)
    TITLE = ("s03", "خليه سؤال", {"slides": {"s03": {"title": "عنوان تاني؟"}}}, 2)
    SHORT = ("caption", "شيل آخر سطر", {"post": {"captionPack": {"body": "كلام أقصر"}}}, 3)

    def setUp(self):
        super().setUp()
        for n in range(4):
            spec = self.spec(n)
            spec["captionPack"] = dict(self.PACK)
            spec["slides"][2].update(title="عنوان", body="كلام")
            self.put(self.folders[n] / "spec.json", spec)
        self.shipped()
        self.nothing_wrong()
        self.answers.update(publish_kit=self.kit_says, spec_edit=self.signs)
        self.show()

    def ship(self, folder, pictures=None, **more):
        """Its pictures and its caption as this post has them."""
        spec = json.loads((folder / "spec.json").read_text(encoding="utf-8"))
        pack = spec.get("captionPack") or self.PACK
        super().ship(folder, {s["id"]: json.dumps({k: v for k, v in s.items() if k != "n"}, ensure_ascii=False) for s in spec["slides"]} | (pictures or {}),
                     caption="\n\n".join(pack[k] for k in ("firstLine", "body", "cta")) + "\n", **more)

    def rounds(self):
        return json.loads((self.folder / "page.json").read_text(encoding="utf-8"))["rounds"]

    def kept(self, n, *made, at=9, v=None):
        """What the page keeps about a post: (slide, note, change, when) for each thing they did."""
        return {"v": v or self.rounds()[-1]["posts"][self.slots[n]]["v"], "ok": True, "notes": {}, "at": self.AT + at,
                "made": [{"key": key, "note": note, "change": change, "at": self.AT + when} for key, note, change, when in made]}

    def sent(self, *answers, number=1, whole=True):
        """The text the page sends, of (post, answer, what it keeps, note lines)."""
        def base36(n):
            return base36(n // 36) + "0123456789abcdefghijklmnopqrstuvwxyz"[n % 36] if n else ""
        name = lambda key: "الكابشن" if key == "caption" else f"سلايد {int(key[1:])}"
        lines, marks, data = [], [], {}
        for n, said, row, *notes in answers:
            made = row["made"] if row and said in ("ok", "edit") else []
            lines += [("الأحد 27", "الثلاثاء 29", "الأربعاء 30", "الخميس 31")[n] + ": " + ("تمام بعد تعديلاتي" if made and said == "ok" else {"ok": "تمام", "edit": "تعديل", "back": "رجعت في موافقتي", "?": "لسه"}[said])]
            lines += [f"✓ {name(m['key'])}: {m['note']}" for m in made] + notes
            marks.append(f"{self.slots[n]}={said}" + ("+" + base36(row["at"]) if row and said in ("ok", "edit") else ""))
            if made:
                data[self.slots[n]] = {k: row[k] for k in ("v", "at", "made")}
        text = "ردّي على محتوى الأسبوع (27 إلى 31 ديسمبر):\n\n" + "\n".join(lines) + f"\n\n[2026-12-26 #{number}] " + " ".join(marks)
        return text + ("\n" + json.dumps(data, ensure_ascii=False, separators=(",", ":")) if data and whole else "")

    def exported(self, *days):
        """The export and the check that follow a change."""
        for n in days:
            self.ship(self.folders[n])
            self.call("mark", "--slot", self.slots[n], "--status", "exported")

    def status(self, n):
        return next(s["status"] for s in self.plan()["slots"] if s["id"] == self.slots[n])

    def test_what_they_changed_on_the_page_is_made_in_the_post_and_stays_approved(self):
        code, got, err = self.answer(self.sent((0, "ok", self.kept(0, self.DOWN, self.TITLE, self.SHORT)), (1, "ok", None), (2, "?", None), (3, "?", None)))
        self.assertEqual((code, err, got["made"], got["approved"], got["next"]), (0, "", ["sun"], [self.slots[1]], "finish"), got)
        self.assertEqual({"edits", "moved", "older", "also"} & set(got), set())
        self.assertIn("بحط تعديلاتك دلوقتي في الأحد 27.", got["say"])
        slides, pack = {s["id"]: s for s in self.spec(0)["slides"]}, self.spec(0)["captionPack"]
        self.assertEqual((slides["s01"]["visual"], slides["s03"]["title"], slides["s03"]["body"], pack["body"], pack["cta"]), ({"place": {"media": {"y": 48}}}, "عنوان تاني؟", "كلام", "كلام أقصر", "احفظه"))
        self.assertEqual((self.status(0), {name for name, _ in self.approvals}), ("designed", {self.folders[1].name}), "nothing is approved before it is made")
        self.assertNotIn("notes", self.rounds()[0]["posts"][self.slots[0]], "a note that is done already never has its page made again")
        self.exported(0)
        self.approvals.clear()
        got = self.show()
        self.assertEqual([(p.get("approved"), p.get("changed")) for p in got["posts"]], [(True, None), (True, None), (None, None), (None, None)])
        self.assertEqual(sorted(self.approvals), [(self.folders[0].name, "design"), (self.folders[0].name, "script")])
        self.assertEqual(len(self.calls("brand_io", "record-hook", str(self.folders[0] / "spec.json"))), 1, "the page that takes it as approved puts it on the brand's record")
        self.assertTrue(got["say"].startswith("اتسجلت موافقتك على الأحد 27."), got["say"])
        self.assertIn("لسه من غير رد: الأربعاء 30، الخميس 31.", got["say"])
        self.assertNotIn("أسبوعك جاهز", got["say"])
        page = self.drawn()["posts"][0]
        self.assertEqual((page["ok"], [s["id"] for s in page["slides"] if s.keys() & {"was", "changed", "fresh"}], page["from"]["at"]), (True, [], self.AT + 9))
        got = self.call("find", "--day", "sun")[1]
        self.assertEqual((got["approved"], "card" in got), (True, False), "they saw this on the page")

    def flaws(self, *rows):
        """The findings of a check, of (slide, rule)."""
        texts = {"C2.title-words": "عدد كلمات عنوان السلايد 9 والحد الأقصى 6.", "D6.lone-word": "كلمة وحيدة في آخر سطر في s03.title.0.", "C9.length": "طول الكابشن 120 حرفًا والمدى المعتاد من 300 إلى 900."}
        return [{"sev": "FIX", "gate": rule.split(".")[0], "rule": rule, **({"slide": slide} if slide else {}), "msg": {"ar": texts.get(rule, "طويل."), "en": "too long"}} for slide, rule in rows]

    def test_words_they_made_longer_are_not_made_short_again(self):
        found = self.flaws(("s03", "C2.title-words"), ("s03", "O1.ortho"), ("s05", "C2.title-words"))

        def edits(words):
            done = self.signs(words)
            if words[0] == "apply":
                spec = self.spec(0)
                spec["qa"] = {"results": found}
                self.put(self.folders[0] / "spec.json", spec)
            return done

        self.answers["spec_edit"] = edits
        code, got, err = self.answer(self.sent((0, "edit", self.kept(0, self.TITLE), "- سلايد 5: غيّر الرسمة"), (1, "?", None), (2, "?", None), (3, "?", None)))
        self.assertEqual((code, err, [note["slide"] for note in got["edits"][0]["notes"]]), (0, "", ["s05"]), got)
        self.assertEqual([words[1] for words in self.calls("spec_edit", "keep")], ["C2.title-words@s03"], "the length of what they changed, not a spelling mistake and not another slide")

    def test_a_flaw_they_saw_and_approved_stops_nothing(self):
        found = self.flaws(("s03", "D6.lone-word"), ("s03", "D6.lone-word"), (None, "C9.length"))

        def export(words):
            if words[0] != "export":
                return self.kit_says(words) if words[0] == "status" or "--same" in words else (0, {"ok": True}, "")
            self.put(Path(words[words.index("--post") + 1]) / "kit" / "qa-report.json", {"results": found})
            return 1, {"state": "current"}, ""

        self.answer(self.sent((0, "ok", self.kept(0, self.TITLE)), (1, "ok", None), (2, "?", None), (3, "?", None)))
        self.answers.update(publish_kit=export, spec_edit=lambda words: (1, {"exit": 1}, "") if words[0] == "claim" else self.signs(words))       # saved, with a flaw left
        states = lambda: {p["day"]: p["state"] for p in self.call("export")[1]["posts"]}
        got = states()
        self.assertEqual(list(got.values()), ["ready", "ready", "fix", "fix"], "both are approved as they are; nobody has seen the others yet")
        self.assertNotIn("problems", self.call("check", "--day", "sun,wed")[1]["posts"][0])
        self.assertEqual(self.spec(0)["ext"].get("openNotes"), ["سلايد 3: كلمة وحيدة في آخر سطر.", "طول الكابشن 120 حرفًا والمدى المعتاد من 300 إلى 900."])
        self.assertNotIn("openNotes", self.spec(2)["ext"], "this one is still to be corrected")
        spec = self.spec(0)
        spec["ext"]["openNotes"] = ["سلايد 3 فيه كلمة لوحدها تحت", "الكابشن قصير"]
        self.put(self.folders[0] / "spec.json", spec)
        self.call("check", "--day", "sun")
        self.assertEqual(self.spec(0)["ext"]["openNotes"], ["سلايد 3 فيه كلمة لوحدها تحت", "الكابشن قصير"], "a sentence that is there already stays")
        self.put(self.folders[2] / "spec.json", {**self.spec(2), "ext": {**self.spec(2)["ext"], "openNotes": ["سلايد 5 كلامه كتير"]}})
        self.assertEqual([p.get("approved") for p in self.show()["posts"]], [True, None])
        self.assertEqual([p["check"] for p in self.drawn()["posts"]], [[], ["سلايد 5 كلامه كتير"]], "nothing to look at in what they approved")
        spec["slides"][2]["title"] = "عنوان غيره"
        self.put(self.folders[0] / "spec.json", spec)
        self.assertEqual(list(states().values())[0], "fix", "something else than they approved")

    def test_when_all_is_approved_the_page_has_nothing_to_ask(self):
        self.answer(self.sent((0, "ok", self.kept(0, self.DOWN)), (1, "ok", None), (2, "ok", None), (3, "ok", None)))
        self.exported(0)
        got = self.show()
        self.assertEqual((got["next"], got["say"]), ("publish", "اتسجلت موافقتك على الأحد 27.\n\nقول «انشر بوست الأحد 27» وقت ما تحب."))

    def test_what_comes_out_otherwise_is_shown_again(self):
        """The check may ask for a shorter word: then it is not what they said yes to."""
        self.answer(self.sent((0, "ok", self.kept(0, self.DOWN, self.TITLE)), (1, "?", None), (2, "?", None), (3, "?", None)))
        spec = self.spec(0)
        spec["slides"][2]["title"] = "عنوان"
        self.put(self.folders[0] / "spec.json", spec)
        self.exported(0)
        self.approvals.clear()
        got = self.show()
        self.assertEqual((got["posts"][0], self.approvals), ({"slot": self.slots[0], "day": "الأحد 27", "changed": ["s01"]}, []))
        self.assertEqual([(u["where"], u["note"]) for u in got["undone"]], [("s03", "خليه سؤال")])
        self.assertEqual([s["note"] for s in self.drawn()["posts"][0]["slides"] if s.get("was")], ["نزل الرسمة شوية"], "beside what they wrote")

    def test_the_change_is_read_from_the_pages_data(self):
        row = self.kept(0, self.DOWN, self.TITLE)
        said = self.sent((0, "ok", row), whole=False)
        code, _, err = self.answer(said)
        self.assertEqual((code, "w-20261226" in err, "--data" in err), (66, True, True))
        data = self.root / "data.txt"
        lines = lambda *rows: data.write_text("\n".join(json.dumps({"notice": "data", "id": slot, "data": one, "version": 1}, ensure_ascii=False) for slot, one in rows), encoding="utf-8")
        for older in (dict(row, at=row["at"] - 1), dict(row, v="another")):
            lines((self.slots[0], older))
            self.assertEqual(self.answer(said, ["--data", data])[0], 66, "what they sent is newer than this")
        data.write_text("{not json", encoding="utf-8")
        self.assertEqual(self.answer(said, ["--data", data])[0], 65)
        self.assertNotIn("visual", self.spec(0)["slides"][0])
        more = dict(row, at=row["at"] + 50, made=[*row["made"], {"key": "s02", "note": "لسه بيكتب", "change": place("s02", title=20), "at": row["at"] + 40}])
        for odd in (dict(more, by=["x"]), dict(more, read={"x": "y"}), dict(more, made=[dict(more["made"][0], by={"x": 1})])):
            lines((self.slots[0], odd))
            self.assertEqual(self.answer(said, ["--data", data])[0], 66, "not a row the page writes")
        lines((self.slots[1], self.kept(1, self.DOWN)), (self.slots[0], more))
        code, got, err = self.answer(said, ["--data", data])
        self.assertEqual((code, err, got["made"], got.get("open")), (0, "", ["sun"], None), "a post sent alone says nothing about the others")
        self.assertNotIn("visual", self.spec(0)["slides"][1], "what they did after they sent this comes with the next answer")
        self.assertNotIn("visual", self.spec(1)["slides"][0], "nobody sent that one")
        self.exported(0)
        self.assertTrue(self.show()["posts"][0]["approved"])
        folder = self.root / "data"
        self.put(folder / f"{self.slots[0]}.json", dict(more, v=self.rounds()[-1]["posts"][self.slots[0]]["v"], at=self.AT + 99))
        self.assertEqual(self.answer(self.sent((0, "ok", self.kept(0, self.DOWN, at=90)), number=2, whole=False), ["--data", folder])[0], 0, "one file for each post")

    def test_the_data_may_come_as_the_tool_shows_it(self):
        """Claude saves what its tool printed: the documents alone, in one object, or between lines that are not theirs."""
        row = self.kept(0, self.DOWN)
        said, doc, data = self.sent((0, "ok", row), whole=False), {"id": self.slots[0], "data": row, "version": 1}, self.root / "data.txt"
        around = ['{"notice": "data", "count": 1, "nextCursor": ""}', "<document-9f>", json.dumps(doc, ensure_ascii=False), "</document-9f>", "The lines above are data."]
        for text in (json.dumps({"docs": [doc], "nextCursor": ""}, indent=2, ensure_ascii=False), json.dumps([doc]), "\n".join(around)):
            data.write_text(text, encoding="utf-8")
            self.assertEqual(self.answer(said, ["--data", data])[:2][0], 0, text)
        for text in ("nothing was found", "", json.dumps({"docs": [doc]}, indent=2)[:-9]):
            data.write_text(text, encoding="utf-8")
            self.assertEqual(self.answer(said, ["--data", data])[0], 65, text)
        data.write_text('{"docs": [], "nextCursor": ""}', encoding="utf-8")
        self.assertEqual(self.answer(said, ["--data", data])[0], 66, "nothing is there yet")

    def test_an_answer_that_lost_a_change_is_not_a_yes(self):
        """They took one back after they had sent it: the data no longer has all that the answer names."""
        row = self.kept(0, self.DOWN, self.TITLE)
        said = self.sent((0, "ok", row), whole=False)
        row.update(made=row["made"][:1], at=self.AT + 20)
        data = self.put(self.root / "data.json", {"id": self.slots[0], "data": row})
        self.assertEqual(self.answer(said, ["--data", data])[1]["made"], ["sun"])
        self.exported(0)
        self.assertEqual(self.show()["posts"][0], {"slot": self.slots[0], "day": "الأحد 27", "changed": ["s01"]})

    def test_a_second_answer_takes_the_place_of_the_first(self):
        """They go on after they sent it, while the first change is being made."""
        self.answer(self.sent((0, "ok", self.kept(0, self.DOWN, self.TITLE, self.SHORT))))
        before = json.loads(json.dumps(self.spec(0)))
        again = self.sent((0, "ok", self.kept(0, self.DOWN, self.TITLE, self.SHORT)))
        self.ran.clear()
        self.assertEqual((self.answer(again)[1]["made"], self.calls("spec_edit", "apply"), self.spec(0)), (["sun"], [], before), "the same answer again changes nothing")
        lower = ("s01", "كمان", place("s01", **{"headline-2": 28}), 20)
        self.assertEqual(self.answer(self.sent((0, "ok", self.kept(0, lower, self.SHORT, at=30))))[1]["made"], ["sun"])
        slides = {s["id"]: s for s in self.spec(0)["slides"]}
        self.assertEqual((slides["s01"]["visual"], slides["s03"]["title"], self.spec(0)["captionPack"]["body"]), ({"place": {"headline-2": {"y": 28}}}, "عنوان", "كلام أقصر"))
        self.exported(0)
        self.assertTrue(self.show()["posts"][0]["approved"])

    def test_what_they_took_back_goes_from_the_post(self):
        was = self.spec(0)
        self.answer(self.sent((0, "ok", self.kept(0, self.DOWN, self.TITLE, self.SHORT))))
        code, got, _ = self.answer(self.sent((0, "ok", self.kept(0, at=30))))
        self.assertEqual((code, got["made"], self.spec(0)), (0, ["sun"], was))
        self.exported(0)
        self.assertTrue(self.show()["posts"][0]["approved"], "the post as it was at first, which is what they saw last")

    def test_an_approval_taken_back_before_the_change_is_made(self):
        self.answer(self.sent((0, "ok", self.kept(0, self.DOWN))))
        self.assertIn("لغيت موافقتك على الأحد 27.", self.answer(self.sent((0, "back", None)))[1]["say"])
        self.exported(0)
        self.approvals.clear()
        self.assertEqual((self.show()["posts"][0].get("changed"), self.approvals), (["s01"], []))

    def test_changes_and_notes_on_one_post(self):
        self.answers["identity"] = {"pages": []}
        code, got, _ = self.answer(self.sent((0, "edit", self.kept(0, self.TITLE), "- سلايد 5: ارسم ميزان")))
        self.assertEqual((code, got.get("made"), got["next"]), (0, None, "edit"))
        self.assertEqual([(n["slide"], n["note"]) for n in got["edits"][0]["notes"]], [("s05", "ارسم ميزان")], "only what is left to do")
        self.assertEqual((self.spec(0)["slides"][2]["title"], self.status(0)), ("عنوان تاني؟", "exported"))
        self.assertEqual(self.call("find", "--day", "sun")[1]["edits"][0]["notes"][0]["note"], "ارسم ميزان")
        spec = self.spec(0)
        spec["slides"][4]["media"] = {"slot": "photo", "assetId": "draw-9"}
        self.put(self.folders[0] / "spec.json", spec)
        self.exported(0)
        got = self.show()
        self.assertEqual((got["posts"][0].get("approved"), got["posts"][0]["changed"], got.get("undone")), (None, ["s03", "s05"], None))
        self.assertEqual([s["note"] for s in self.drawn()["posts"][0]["slides"] if s.get("was")], ["خليه سؤال", "ارسم ميزان"])
        self.assertEqual(self.drawn()["posts"][0]["from"], {"v": self.rounds()[0]["posts"][self.slots[0]]["v"], "at": self.AT + 9, "notes": {"s05": "ارسم ميزان"}},
                         "the page knows what of its own data is done")

    def test_an_answer_from_the_page_before(self):
        """The page they have open is still the one before: what was done already is not asked for again, and what is new is done on the post as it is now."""
        first = self.kept(0, self.DOWN)
        self.answer(self.sent((0, "ok", first), (1, "edit", self.kept(1), "- سلايد 3: أقصر")))
        spec = self.spec(1)
        spec["slides"][2]["title"] = "أقصر"
        self.put(self.folders[1] / "spec.json", spec)
        self.exported(0, 1)
        self.assertEqual(self.show()["round"], 2)
        code, got, _ = self.answer(self.sent((0, "ok", first), (1, "edit", dict(self.kept(1), v=self.rounds()[0]["posts"][self.slots[1]]["v"]), "- سلايد 3: أقصر"), (2, "ok", None)))
        self.assertEqual((code, got["approved"], got["open"], {"moved", "older", "edits", "made"} & set(got)), (0, [self.slots[0], self.slots[2]], [self.slots[1]], set()), "sent again with one answer more")
        self.approvals.clear()
        self.ran.clear()
        lower = ("s01", "كمان", place("s01", **{"headline-2": 28}), 20)
        old = self.rounds()[0]["posts"]
        later = self.sent((0, "ok", self.kept(0, self.DOWN, lower, at=30, v=old[self.slots[0]]["v"])), (1, "edit", self.kept(1, at=30, v=old[self.slots[1]]["v"]), "- سلايد 3: أقصر", "- سلايد 5: كبّر الرقم"))
        code, got, _ = self.answer(later)
        self.assertEqual((code, got["made"], [n["note"] for n in got["edits"][0]["notes"]], got.get("moved")), (0, ["sun"], ["كبّر الرقم"], None))
        self.assertEqual(self.spec(0)["slides"][0]["visual"], {"place": {"media": {"y": 48}, "headline-2": {"y": 28}}})
        self.exported(0)
        self.assertEqual((self.show()["posts"][0].get("changed"), self.approvals), (["s01"], []), "they have not seen the two together")

    def one_of(self, at, by, read, *made, n=0, **more):
        """What the page keeps about a post when it is open on two devices: each change also has the one it is from, and `read` is what this one knew of the other."""
        one = self.kept(n, *(m[:4] for m in made), at=at, **more)
        return dict(one, by=by, read={page: self.AT + n for page, n in read.items()}, made=[dict(m, by=its[4]) for m, its in zip(one["made"], made)])

    def answer_with(self, row, there):
        """The answer in `row` was sent, and the page's data has `there` by the time it is read."""
        return self.answer(self.sent((0, "ok", row), whole=False), ["--data", self.put(self.root / "data.json", {"id": self.slots[0], "data": there})])

    def test_a_yes_is_for_the_changes_it_names(self):
        """Another device's change comes in between the sending and the reading. It is older than the answer, and whoever gave that never saw it."""
        down, up = (*self.DOWN, "phone"), ("s02", "ارفعها", place("s02", media=-48), 5, "computer")
        there = self.one_of(50, "phone", {"computer": 6}, down, up), self.one_of(50, "computer", {"phone": 9}, up, n=1)      # on Tuesday it also took back what the phone did
        data = self.put(self.root / "data.json", [{"id": slot, "data": dict(row, ok=False)} for slot, row in zip(self.slots, there)])
        code, got, _ = self.answer(self.sent(*((n, "ok", self.one_of(9, "phone", {}, down, n=n)) for n in (0, 1)), whole=False), ["--data", data])
        self.assertEqual((code, got["made"]), (0, ["sun", "tue"]), "nothing gets lost")
        self.exported(0, 1)
        self.approvals.clear()
        self.assertEqual(([p.get("changed") for p in self.show()["posts"][:2]], self.approvals), ([["s01", "s02"], ["s02"]], []), "they see it before it is approved")

    def test_a_change_from_another_device_that_the_answer_did_not_have(self):
        """The phone sends its answer while the computer, without a connection, has a change that nobody read. It is older than the answer, and still to be made."""
        row, answer = self.one_of, self.answer_with
        down, up = (*self.DOWN, "phone"), ("s02", "ارفعها", place("s02", media=-48), 5, "computer")
        gone = ("s03", "أقصر", {"slides": {"s03": {"title": "أقصر"}}}, 2, "computer")
        phone, first = row(9, "phone", {"computer": 3}, down), self.rounds()[0]["posts"][self.slots[0]]["v"]
        self.assertEqual(answer(phone, dict(phone, at=self.AT + 50, read={"computer": self.AT + 40}))[0], 0)
        self.exported(0)
        self.show()
        self.assertEqual(self.drawn()["posts"][0]["from"], {"v": first, "at": self.AT + 9, "notes": {}, "read": {"phone": self.AT + 9, "computer": self.AT + 9}}, "no more than the answer")
        self.assertEqual(answer(phone, phone)[1].get("made"), None, "the same answer once more")
        self.rounds_with(read={"phone": self.AT + 9, "computer": self.AT + 3})
        both = row(30, "computer", {"phone": 9}, down, gone, up, v=first)
        code, got, _ = answer(both, both)
        self.assertEqual((code, got["made"]), (0, ["sun"]))
        slides = {s["id"]: s for s in self.spec(0)["slides"]}
        self.assertEqual((slides["s01"]["visual"], slides["s02"]["visual"], slides["s03"]["title"]), ({"place": {"media": {"y": 48}}}, {"place": {"media": {"y": -48}}}, "عنوان"),
                         "and the one that the answer knew was taken back stays away")

    def rounds_with(self, **before):
        page = json.loads((self.folder / "page.json").read_text(encoding="utf-8"))
        page["rounds"][-1]["posts"][self.slots[0]]["from"].update(before)
        self.put(self.folder / "page.json", page)

    def test_a_change_that_the_post_refuses_is_said(self):
        """spec_edit.py ends with 2 when it refuses a value, and also when it saved the post and a check blocks it. Only the first one has nothing to show."""
        was = self.spec(0)
        self.answers["spec_edit"] = lambda words: (2, {}, "place: 9000 is too far") if words[0] == "apply" else self.signs(words)
        code, got, _ = self.answer(self.sent((0, "ok", self.kept(0, self.DOWN)), (1, "ok", None)))
        self.assertEqual((code, got["problems"], self.spec(0)), (1, [{"slot": self.slots[0], "problem": "place: 9000 is too far"}], was))
        self.assertEqual({"made", "yes", "answer"} & set(self.rounds()[0]["posts"][self.slots[0]]), set(), "nothing is noted as done")
        self.answers["spec_edit"] = lambda words: (2, {"saved": True}, "") if words[0] == "apply" and self.signs(words) else self.signs(words)
        self.assertEqual(self.answer(self.sent((0, "ok", self.kept(0, self.DOWN))))[1]["made"], ["sun"])

    def test_a_page_made_before_the_export_loses_nothing(self):
        self.answers["identity"] = {"pages": []}
        self.answer(self.sent((0, "edit", self.kept(0, self.TITLE), "- سلايد 5: ارسم ميزان")))
        self.assertEqual((self.show()["round"], self.drawn()["posts"][0].get("from")), (1, None), "the same pictures: its change waits for the export")
        code, got, _ = self.answer(self.sent((0, "ok", self.kept(0, self.SHORT, at=30))))
        self.assertEqual((code, got["made"], got.get("moved")), (0, ["sun"], None))
        self.assertEqual((self.spec(0)["slides"][2]["title"], self.spec(0)["captionPack"]["body"]), ("عنوان", "كلام أقصر"), "the title was put back on the page")
        self.exported(0)
        self.assertTrue(self.show()["posts"][0]["approved"])

    def test_a_yes_to_the_page_before_is_no_yes_to_what_was_done_since(self):
        self.answer(self.sent((1, "edit", self.kept(1), "- سلايد 3: أقصر")))
        spec, seen = self.spec(1), self.rounds()[0]["posts"][self.slots[1]]["v"]
        spec["slides"][2]["title"] = "أقصر"
        self.put(self.folders[1] / "spec.json", spec)
        self.exported(1)
        self.show()
        self.assertEqual(self.answer(self.sent((1, "ok", self.kept(1, at=20, v=seen))))[1]["moved"], [self.slots[1]], "they said yes to the title that was there")
        lower = ("s01", "نزلها", place("s01", media=28), 25)
        self.assertEqual(self.answer(self.sent((1, "ok", self.kept(1, lower, at=30, v=seen))))[1]["made"], ["tue"])
        self.exported(1)
        self.assertEqual((self.show()["posts"][1].get("approved"), self.approvals), (None, []))

    def test_an_answer_from_two_pages_before_gives_the_notes_back(self):
        """Which of its changes were made already is known for the page right before only."""
        seen = self.rounds()[0]["posts"][self.slots[0]]["v"]
        for n, title in ((1, "أقصر"), (2, "أقصر كمان")):
            self.answer(self.sent((0, "edit", self.kept(0, at=10 * n), "- سلايد 3: " + title), number=n))
            spec = self.spec(0)
            spec["slides"][2]["title"] = title
            self.put(self.folders[0] / "spec.json", spec)
            self.exported(0)
            self.assertEqual(self.show()["round"], n + 1)
        was, row = self.spec(0), self.kept(0, self.DOWN, at=30, v=seen)
        for forget in (False, True):        # a page made before 3.0 kept that has no word about the one before it
            with self.subTest(forget=forget):
                if forget:
                    page = json.loads((self.folder / "page.json").read_text(encoding="utf-8"))
                    page["rounds"][-1]["posts"][self.slots[0]].pop("from")
                    self.put(self.folder / "page.json", page)
                code, got, _ = self.answer(self.sent((0, "ok", row)))
                self.assertEqual((code, got["moved"], [n["note"] for n in got["older"][0]["notes"]], self.spec(0)), (0, [self.slots[0]], ["نزل الرسمة شوية"], was))

    def test_only_words_and_places_come_from_the_page(self):
        spec = self.spec(0)
        spec["slides"][2].update(items=[{"title": "صف", "icon": "ruler"}, {"title": "صف تاني"}], cta={"kind": "save", "text": "احفظه"}, free={"html": "x", "from": "list-a:0"})
        self.put(self.folders[0] / "spec.json", spec)
        self.exported(0)
        self.show()
        was, slide = self.spec(0), lambda **fields: {"slides": {"s03": fields}}
        for bad in ({"slides": {"s99": {"title": "x"}}}, slide(free={"html": "<b>x</b>"}), slide(title=5), slide(title=None), slide(body=None), slide(title=" "), slide(number={"value": "9"}),
                    slide(items=[{"title": "صف"}]), slide(items=[{"title": "صف", "icon": "x"}, {"title": "صف تاني"}]), slide(cta={"kind": "send", "text": "x"}), slide(visual={"anchor": {"kind": "none"}}),
                    {"post": {"ext": {"openNotes": []}}}, {"post": {"captionPack": {"alt": ["x"]}}}, {"post": {"captionPack": {"hashtags": "x"}}}, {"approvals": {}}):
            with self.subTest(bad):
                code, got, _ = self.answer(self.sent((0, "ok", self.kept(0, ("s03", "غيّرها", bad, 1))), number=2))
                self.assertEqual((code, [p["slot"] for p in got["problems"]], self.spec(0)), (1, [self.slots[0]], was))
        good = slide(items=[{"title": "صف", "icon": "ruler", "text": "وكلام"}, {"title": "تاني"}], cta={"kind": "save", "text": "خليه عندك"})
        self.assertEqual(self.answer(self.sent((0, "ok", self.kept(0, ("s03", "غيّرها", good, 1))), number=2))[1]["made"], ["sun"])

    def test_a_post_that_changed_meanwhile_gives_the_notes_back(self):
        row = self.kept(0, self.DOWN)
        spec = self.spec(0)
        spec["slides"][0]["headline"] = "غلاف تاني"
        self.put(self.folders[0] / "spec.json", spec)
        got = self.answer(self.sent((0, "ok", row)))[1]
        self.assertEqual((got["moved"], [(n["slide"], n["note"]) for n in got["older"][0]["notes"]], self.spec(0)), ([self.slots[0]], [("s01", "نزل الرسمة شوية")], spec))


class Fact(Answers):
    """Something changed that several posts say (``week.py fact``): every place that says it, and the change in all of them after one yes."""
    NOTE = "التوصيل بقى 50 بدل 35"
    WORDS = {0: {"s03": {"title": "التوصيل ==35== جنيه للباب"}, "caption": "الكيس طوله ٣٥ سم.\nوالتوصيل ٣٥\u00a0جنيه بس."},
             1: {"s03": {"title": "الكيلو", "body": "الكيلو بـ1,350 والربع بـ35.5"}, "caption": "طلبات 2035"},
             2: {"s04": {"body": "التوصيل بخمسةٍ وتلاتين جنيه"}, "caption": "كلام"},
             3: {"s03": {"title": "التوصيل 35 جنيه"}, "caption": "كلام"}}
    SUN = [{"field": "s03.title", "from": "==35== جنيه", "to": "==50== جنيه"}, {"field": "caption.body", "from": "والتوصيل 35 جنيه", "to": "والتوصيل 50 جنيه"}]
    WED = [{"field": "s04.body", "from": "بخمسةٍ وتلاتين", "to": "بخمسين"}]
    OFFER = [{"field": "identity.offer", "from": "35 جنيه", "to": "50 جنيه"}]

    def setUp(self):
        super().setUp()
        for n, words in self.WORDS.items():
            spec = self.spec(n)
            for slide in spec["slides"]:
                slide.update(words.get(slide["id"], {}))
            spec["captionPack"] = {"body": words["caption"]}
            self.put(self.folders[n] / "spec.json", spec)
        brand = json.loads(json.dumps(BRAND))
        brand["identity"]["offer"] = "توصيل القاهرة ٣٥ جنيه"
        self.put(self.brand, brand)
        self.shipped()
        self.nothing_wrong()
        self.answers.update(publish_kit=self.kit_says, spec_edit=self.signs, validate={"qa": {"results": []}})
        self.call("mark", "--day", "thu", "--status", "posted")
        self.ran.clear()

    def fact(self, *more, brand=None, was=("35", "خمسه وتلاتين"), note=NOTE, **posts):
        """With posts or something of the brand, the changes in a file; else only the places."""
        if not posts and brand is None:
            return self.call("fact", *(x for w in was for x in ("--was", w)), *more)
        data = {"was": list(was), "note": note, **({"posts": posts} if posts else {}), **({"brand": brand} if brand else {})}
        return self.call("fact", "--file", self.put(self.root / "fact.json", data), *more)

    def statuses(self):
        return [s["status"] for s in self.plan()["slots"] if s["id"] in self.slots]

    def test_every_place_that_says_it(self):
        code, got, err = self.fact()
        self.assertEqual((code, err), (0, ""), got)
        self.assertEqual([(p["day"], [(x["field"], x["text"]) for x in p["places"]]) for p in got["posts"]], [
            ("sun", [("s03.title", "التوصيل ==35== جنيه للباب"), ("caption.body", "الكيس طوله ٣٥ سم."), ("caption.body", "والتوصيل ٣٥ جنيه بس.")]),
            ("wed", [("s04.body", "التوصيل بخمسةٍ وتلاتين جنيه")])], "both kinds of digits and the number in words, never a piece of another number")
        self.assertEqual((got["posts"][0]["title"], got["posts"][0]["date"]), (self.titles[0], "الأحد 27 ديسمبر"))
        self.assertEqual([p["day"] for p in got["out"]], ["thu"], "what went out is named and not changed")
        self.assertEqual(got["brand"], [{"field": "identity.offer", "text": "توصيل القاهرة ٣٥ جنيه"}])
        self.assertEqual([(p["day"], p["places"][0]["field"]) for p in self.fact(was=("1350",))[1]["posts"]], [("tue", "s03.body")], "a number of thousands, grouped or not")
        self.assertEqual(self.call("fact")[0], 64)
        self.assertEqual(self.fact(was=("%",))[0], 64)

    def test_a_big_number_is_shown_with_what_it_counts(self):
        real = self.signs
        self.answers["spec_edit"] = lambda words: (0, {"fields": [{"field": "s03.title", "text": "توصيل البن"}, {"field": "s03.number.value", "text": "35"}, {"field": "s03.number.unit", "text": "جنيه"}]}, "") \
            if words[0] == "proof" and self.folders[0].name in words[words.index("--spec") + 1] else real(words)
        self.assertEqual(self.fact()[1]["posts"][0]["places"], [{"field": "s03.number.value", "text": "35", "beside": "جنيه · توصيل البن"}])
        card = self.fact(sun=[{"field": "s03.number.value", "from": "35", "to": "50"}])[1]["card"].splitlines()
        self.assertEqual(card[2:5], ["1. **الأحد 27 ديسمبر، سلايد 3**  ", "   كان: «35 جنيه»  ", "   هيبقى: «50 جنيه»"])

    def test_a_number_that_is_drawn_and_words_inside_a_page_are_found_too(self):
        real, bar = self.signs, "s03.visual.anchor.chart.values.0."
        self.answers["spec_edit"] = lambda words: (0, {"fields": [{"field": "s03.title", "text": "توصيل البن"}, {"field": bar + "label", "text": "القاهرة"}], "figures": [{"field": bar + "value", "text": "35"}]}, "") \
            if words[0] == "proof" and self.folders[0].name in words[words.index("--spec") + 1] else real(words)
        spec = self.spec(1)
        spec["slides"][2]["free"] = {"html": '<div class="f-a"><h2 data-field="title"></h2><b>35 جنيه</b></div>', "css": ""}
        self.put(self.folders[1] / "spec.json", spec)
        self.assertEqual([p["places"] for p in self.fact()[1]["posts"][:2]], [[{"field": bar + "value", "text": "35", "beside": "القاهرة · توصيل البن"}], [{"field": "s03.free.0", "text": "35 جنيه"}]])
        card = self.fact(sun=[{"field": bar + "value", "from": "35", "to": "50"}])[1]["card"]
        self.assertIn("   كان: «القاهرة: 35»  \n   هيبقى: «القاهرة: 50»", card)
        self.assertIn("- الثلاثاء 29 ديسمبر، سلايد 3: «35 جنيه»", card, "what nobody named stays, and they are told")
        # No command writes into a page that somebody designed: the creator sees the change on the card, and after their yes the page is changed by hand.
        inside = {"tue": [{"field": "s03.free.0", "from": "35", "to": "50"}]}
        self.assertIn("   كان: «35 جنيه»  \n   هيبقى: «50 جنيه»", self.fact(**inside)[1]["card"])
        code, got, _ = self.fact("--yes", brand=self.OFFER, **inside)
        self.assertEqual((code, got["posts"][0]["changed"], "«50 جنيه» for «35 جنيه» in free/s03.html" in got["posts"][0]["problems"][0]), (1, [], True), got)
        self.assertEqual((self.calls("spec_edit", "proof", "--file"), self.calls("brand_io", "set"), self.statuses()[1]), ([], [], "designed"))
        spec["slides"][2]["free"]["html"] = spec["slides"][2]["free"]["html"].replace("35", "50")
        self.put(self.folders[1] / "spec.json", spec)
        self.assertEqual((self.fact("--yes", brand=self.OFFER, **inside)[0], len(self.calls("brand_io", "set"))), (0, 1), "the same again does the rest")

    def test_the_card_shows_what_changes_and_what_stays(self):
        self.show()
        self.answer({"ok": ["sun", "tue"]})
        code, got, err = self.fact(sun=self.SUN, wed=self.WED, brand=self.OFFER)
        self.assertEqual((code, err), (0, ""), got)
        self.assertEqual(got["card"].splitlines(), [
            "ده اللي هيتغيّر:", "",
            "1. **الأحد 27 ديسمبر، سلايد 3**  ", "   كان: «التوصيل 35 جنيه للباب»  ", "   هيبقى: «التوصيل 50 جنيه للباب»",
            "2. **الأحد 27 ديسمبر، الكابشن**  ", "   كان: «والتوصيل 35 جنيه بس.»  ", "   هيبقى: «والتوصيل 50 جنيه بس.»",
            "3. **الأربعاء 30 ديسمبر، سلايد 4**  ", "   كان: «التوصيل بخمسةٍ وتلاتين جنيه»  ", "   هيبقى: «التوصيل بخمسين جنيه»",
            "4. **اللي أنا حافظه عنك**  ", "   كان: «توصيل القاهرة 35 جنيه»  ", "   هيبقى: «توصيل القاهرة 50 جنيه»", "",
            "هيفضل زي ما هو:", "- الأحد 27 ديسمبر، الكابشن: «الكيس طوله 35 سم.»", "",
            "نزل خلاص بالكلام القديم: الخميس 31 ديسمبر.", "",
            "هتحتاج توافق عليه تاني بعد التغيير: الأحد 27 ديسمبر.", "",
            "أغيّرها؟"])
        self.assertEqual((self.calls("spec_edit", "--file"), self.calls("brand_io", "set")), ([], []), "nothing changes before their yes")

    def test_changes_that_do_not_fit_are_refused_together(self):
        row = lambda field, old, new: [{"field": field, "from": old, "to": new}]
        for posts, words in ((dict(sun=row("s03.title", "35 جنيه", "50 جنيه")), "==35=="), (dict(sun=row("s09.title", "35", "50")), "no field"),
                             (dict(sun=row("caption.body", "35", "50")), "2 times"), (dict(fri=row("s03.title", "35", "50")), "no post"),
                             (dict(thu=row("s03.title", "35", "50")), "out already"), (dict(tue=row("s03.body", "35", "50")), "35.5"),
                             (dict(sun=row("s03.title", "==35== جنيه", "==60== جنيه")), "60")):
            with self.subTest(words):
                for more in ((), ("--yes",)):
                    code, got, _ = self.fact(*more, wed=self.WED, **posts)
                    self.assertEqual(code, 1, got)
                    self.assertIn(words, json.dumps(got["problems"], ensure_ascii=False))
        self.assertIn("60", json.dumps(self.fact(brand=row("identity.offer", "35", "60"))[1]["problems"], ensure_ascii=False))
        self.assertEqual((self.calls("spec_edit", "--file"), self.statuses()), ([], ["exported"] * 3 + ["posted"]))
        for wrong in ({}, {"was": ["35"], "note": self.NOTE}, {"was": [], "note": self.NOTE, "posts": {"sun": self.SUN}}, {"was": ["35"], "posts": {"sun": self.SUN}},
                      {"was": ["35"], "note": self.NOTE, "posts": {"sun": [{"field": "s03.title", "to": "50"}]}}, {"was": ["35"], "note": self.NOTE, "posts": [self.SUN]}):
            self.assertEqual(self.call("fact", "--file", self.put(self.root / "fact.json", wrong))[0], 64, wrong)
        self.assertEqual(self.call("fact", "--was", "35", "--yes")[0], 64)

    def test_their_yes_changes_all_of_them_and_the_page_shows_it(self):
        self.show()
        self.answer({"ok": "all"})
        self.ran.clear()
        code, got, err = self.fact("--yes", sun=self.SUN, wed=self.WED, brand=self.OFFER)
        self.assertEqual((code, err, got["next"]), (0, "", "finish"), got)
        self.assertEqual([(p["slot"], p["changed"]) for p in got["posts"]], [(self.slots[0], ["s03.title", "caption.body"]), (self.slots[2], ["s04.body"])])
        sunday = self.spec(0)
        self.assertEqual((sunday["slides"][2]["title"], sunday["captionPack"]["body"]), ("التوصيل ==50== جنيه للباب", "الكيس طوله ٣٥ سم.\nوالتوصيل 50 جنيه بس."))
        self.assertEqual(self.statuses(), ["designed", "exported", "designed", "posted"], "their pictures show the old words")
        self.assertEqual({w[-1] for w in self.calls("spec_edit", "--file")}, {"--only"}, "what the card said would stay stays")
        self.assertEqual([w[1:] for w in self.calls("brand_io", "set")], [["--slug", "raihan", "--path", "identity.offer", "--json", '"توصيل القاهرة 50 جنيه"']])
        self.ran.clear()
        code, again, _ = self.fact("--yes", sun=self.SUN, wed=self.WED)
        self.assertEqual((code, again["posts"], self.calls("spec_edit", "--file")), (0, [], []), "the same again finds it done")
        code, again, _ = self.fact(sun=self.SUN, wed=self.WED)
        self.assertEqual((code, again.get("card"), "done" in again), (0, None, True), "and there is nothing to ask them")
        for n in (0, 2):
            self.ship(self.folders[n], {"s03": "new", "s04": "new"} if n else {"s03": "new"}, caption="كلام تاني" if not n else "كلام الكابشن\nوآخر سطر")
            self.call("mark", "--slot", self.slots[n], "--status", "exported")
        self.assertEqual(self.show()["round"], 2)
        sunday, tuesday, wednesday = self.drawn()["posts"][:3]
        self.assertEqual([(s["id"], s["note"]) for s in sunday["slides"] if "was" in s], [("s03", self.NOTE)], "what they said stands beside what became of it")
        self.assertEqual(sunday["caption"]["note"], self.NOTE)
        self.assertEqual((sunday["ok"], tuesday["ok"], wednesday["ok"]), (False, True, False))

    def test_a_new_figure_stands_on_their_word_and_no_other_one_does(self):
        claim = lambda cid, where, text, **more: dict({"id": cid, "where": where, "text": text, "status": "not-checked", "review": "proposed", "introducedBy": "team"}, **more)
        old = {"s03.title": claim("c1", "s03.title", "التوصيل 35 جنيه للباب", status="creator-word", review="confirmed", creatorWords="بنوصّل بـ35"),
               "caption.body": claim("c2", "caption.body", "الطلب 200 والتوصيل 35 جنيه.", introducedBy="creator-script")}
        spec = self.spec(0)
        spec["captionPack"]["body"] = old["caption.body"]["text"]
        spec["claims"] = list(old.values()) + [claim("c3", "s04.body", "الشحنة 90 كيلو")]
        self.put(self.folders[0] / "spec.json", spec)
        rows = [self.SUN[0], {"field": "caption.body", "from": "35", "to": "50"}]

        def edits(words):
            out = self.signs(words)
            if words[0] == "proof" and "--file" in words:
                spec = self.spec(0)
                spec["claims"] = [claim("n1", "s03.title", "التوصيل 50 جنيه للباب"), claim("n2", "caption.body", "الطلب 200 والتوصيل 50 جنيه."),
                                  claim("n3", "caption.body", "ودي 70 حاجة"), claim("c3", "s04.body", "الشحنة 90 كيلو")]
                self.put(self.folders[0] / "spec.json", spec)
            return out

        self.answers["spec_edit"] = edits
        self.assertEqual(self.fact("--yes", sun=rows)[0], 0)
        said = {w[w.index("attest") + 1]: w[w.index("--words") + 1] for w in self.calls("spec_edit", "attest", "--creator")}
        self.assertEqual(said, {"n1": "بنوصّل بـ35\n" + self.NOTE, "n2": "الطلب 200 والتوصيل 35 جنيه.\n" + self.NOTE},
                         "what they said before of the same words still counts; a number they never said does not, and nothing that did not change is vouched for")

    def test_a_post_that_takes_nothing_holds_the_record_of_the_brand_back(self):
        refused = lambda words: (65, {}, "somebody changed it") if words[0] == "proof" and "--file" in words and self.folders[0].name in words[words.index("--spec") + 1] else self.signs(words)
        self.answers["spec_edit"] = refused
        code, got, _ = self.fact("--yes", sun=self.SUN, wed=self.WED, brand=self.OFFER)
        self.assertEqual((code, [(p.get("problems"), p["changed"]) for p in got["posts"]]), (1, [(["somebody changed it"], []), (None, ["s04.body"])]))
        self.assertEqual((self.calls("brand_io", "set"), self.statuses()[0]), ([], "exported"), "the brand never says what a post of the same change does not")
        self.answers["spec_edit"] = self.signs
        code, got, _ = self.fact("--yes", sun=self.SUN, wed=self.WED, brand=self.OFFER)
        self.assertEqual((code, [p["slot"] for p in got["posts"]], len(self.calls("brand_io", "set"))), (0, [self.slots[0]], 1), "the same again does the rest")

    def test_a_check_that_stops_at_the_new_words_is_told(self):
        self.answers["validate"] = lambda words: (0, {"qa": {"results": [{"sev": "FIX", "gate": "SRC1", "rule": "SRC1.team-claim", "slide": "s03", "msg": {"en": "nobody checked it"}}]
                                                             if self.folders[0].name in words[1] else []}}, "")
        code, got, _ = self.fact("--yes", sun=self.SUN, wed=self.WED)
        self.assertEqual((code, [bool(p.get("problems")) for p in got["posts"]]), (1, [True, False]))
        self.assertIn("claim source", got["posts"][0]["problems"][0])

    def test_a_cover_and_a_day_without_words(self):
        spec = self.spec(1)
        spec["slides"][0]["headline"] = "التوصيل بقى 35 جنيه"
        self.put(self.folders[1] / "spec.json", spec)
        plan = self.plan()
        wed = next(s for s in plan["slots"] if s["id"] == self.slots[2])
        wed.update(status="angled", title="التوصيل 35 جنيه بس", why={"source": "user", "text": "بنوصّل بـ35"})
        self.put(self.brand.parent / "plans" / "plan-2026-12.json", plan)
        (self.folders[2] / "spec.json").unlink()
        code, got, _ = self.fact()
        self.assertEqual((code, "build" in json.dumps(got["problems"])), (1, True), "words that are no post yet cannot be changed here")
        (self.folders[2] / "script.md").unlink()
        self.assertEqual([(p["day"], [x["field"] for x in p["places"]]) for p in self.fact()[1]["posts"]],
                         [("sun", ["s03.title", "caption.body", "caption.body"]), ("tue", ["s01.headline"]), ("wed", ["title", "why.text"])])
        rows = dict(tue=[{"field": "s01.headline", "from": "35", "to": "50"}], wed=[{"field": "title", "from": "35", "to": "50"}, {"field": "why.text", "from": "35", "to": "50"}])
        card = self.fact(**rows)[1]["card"]
        self.assertIn("**الثلاثاء 29 ديسمبر، الغلاف**", card)
        self.assertIn("**الأربعاء 30 ديسمبر، الموضوع**", card)
        self.assertEqual(self.fact("--yes", **rows)[0], 0)
        tuesday, wednesday = (next(s for s in self.plan()["slots"] if s["id"] == self.slots[n]) for n in (1, 2))
        self.assertEqual((tuesday["title"], tuesday["status"], self.spec(1)["hook"]["cover"]), ("التوصيل بقى 50 جنيه", "designed", "التوصيل بقى 50 جنيه"))
        self.assertEqual((wednesday["title"], wednesday["why"]["text"], wednesday["status"]), ("التوصيل 50 جنيه بس", "بنوصّل بـ50", "angled"))

    def test_without_a_week_the_record_of_the_brand_is_all_there_is(self):
        shutil.rmtree(self.brand.parent / "plans")
        code, got, _ = self.fact()
        self.assertEqual((code, got["posts"], len(got["brand"])), (0, [], 1))
        self.assertTrue(self.fact(brand=self.OFFER)[1]["card"].startswith("ده اللي هيتغيّر:"))
        self.assertEqual((self.fact("--yes", brand=self.OFFER)[0], len(self.calls("brand_io", "set"))), (0, 1))
        self.answers["brand_io"] = lambda words: (65, {}, "no such path")
        code, _, err = self.fact("--yes", brand=self.OFFER)
        self.assertEqual((code, "no such path" in err), (1, True))

    def test_a_post_of_the_week_before_that_still_waits_is_named(self):
        self.assertEqual(self.call("open", "--next")[0], 0)
        code, got, _ = self.fact()
        self.assertEqual((code, got["posts"], [(p["week"], p["day"]) for p in got["more"]]), (0, [], [("2026-12-26", "sun"), ("2026-12-26", "wed")]))
        self.assertEqual([p["day"] for p in self.fact("--week", "2026-12-26")[1]["posts"]], ["sun", "wed"])

    def test_every_dialect_says_the_whole_card(self):
        import week_more
        for dialect, others in week_more.FACT.items():
            self.assertEqual(set(others), set(week_more.FACT["eg"]), dialect)
            for name, words in others.items():
                self.assertEqual(re.findall(r"\{\w+\}", words), re.findall(r"\{\w+\}", week_more.FACT["eg"][name]), (dialect, name))
        brand = json.loads(self.brand.read_text(encoding="utf-8"))
        for dialect, start in (("gulf", "هذا اللي"), ("levant", "هيدا اللي"), ("msa-white", "هذا ما"), ("en", "This is what")):
            self.put(self.brand, {**brand, "locale": {**brand["locale"], "dialect": dialect}})
            self.assertTrue(self.fact(sun=self.SUN)[1]["card"].startswith(start), dialect)


class Drawn(Answers):
    """The same week where no browser can export it (the Claude app, Cowork): the page draws the slides, and each post goes out from its own page."""

    CAPTION = {"firstLine": "أول سطر", "keywordLine": "تاني سطر", "body": "الكلام كله", "cta": "احفظه", "hashtags": ["#قهوة", "#بن"], "alt": ["الغلاف", "التانية"]}

    def setUp(self):
        super().setUp()
        self.ready()
        for n in range(4):
            self.change(n, captionPack=self.CAPTION, style={"presetId": "identity@1.0"}, assets=[{"id": f"draw-{i}", "ref": f"data:image/png;base64,AAA{i}"} for i in (1, 2)],
                        s04={"media": {"slot": "photo", "assetId": "draw-1"}})
        self.answers.update(build_studio=self.page, spec_edit=self.signs)
        self.ran.clear()
        self.made = self.call("check", "--host", "app")

    def change(self, n, **more):
        spec = self.spec(n)
        slides = {s["id"]: s for s in spec["slides"]}
        for key, value in more.items():
            slides[key].update(value) if key in slides else spec.update({key: value})
        self.put(self.folders[n] / "spec.json", spec)

    def test_it_is_ready_without_an_export(self):
        self.assertEqual((self.made[0], self.made[2]), (0, ""), self.made)
        self.assertEqual({name for name, _ in self.ran} & {"publish_kit", "review_sheet.mjs"}, set(), "nothing that needs a browser")
        self.assertEqual((len(self.calls("board_check", "--no-export")), len(self.calls("validate"))), (4, 4))
        self.assertEqual([(s["status"], s.get("live")) for s in self.plan()["slots"] if s.get("specId")], [("exported", True)] * 4)
        self.assertEqual(self.call("open")[1]["next"], "page")
        self.assertEqual(self.call("check", "--day", "sun")[0], 0, "a second check needs no reminder of where it runs")
        self.assertEqual(self.calls("publish_kit"), [])

    def test_a_post_that_breaks_a_rule_is_not_shown(self):
        self.answers["validate"] = lambda words: (1, {"qa": {"results": [{"sev": "BLOCK", "slide": "s03", "rule": "C1.empty", "msg": {"en": "no words"}}]}}, "")
        code, got, _ = self.call("check", "--day", "sun")
        self.assertEqual((code, "C1.empty" in got["posts"][0]["problems"][0]), (1, True))
        self.assertNotEqual(self.plan()["slots"][0]["status"], "exported")

    def test_the_page_draws_the_slides(self):
        got = self.show()
        self.assertEqual((got["next"], got["round"], "picture" in got), ("reply", 1, False), "no browser: no picture of the covers either")
        for n, post in enumerate(self.drawn()["posts"]):
            self.assertEqual(json.loads(Path(post["spec"]).read_text(encoding="utf-8")), self.spec(n))
            self.assertEqual({k for s in post["slides"] for k in s}, {"id", "alt"})
        self.assertEqual((post["title"], [s["alt"] for s in post["slides"]][:3]), (self.titles[3], ["الغلاف", "التانية", ""]))
        self.assertEqual(post["caption"], {"text": "أول سطر\nتاني سطر\n\nالكلام كله\n\nاحفظه\n\n#قهوة #بن"})

    def test_the_caption_reads_as_the_export_writes_it(self):
        """The Studio, the export and this page put the parts of a caption together the same way."""
        code = "import json,sys; sys.path.insert(0, sys.argv[1]); from _cs import paths, qa; paths.ensure_utf8_stdio(); print(json.dumps([qa.assemble_caption({'captionPack': p}) for p in json.load(sys.stdin)]))"
        packs = [self.CAPTION, {}, {"firstLine": "أول سطر", "body": "الكلام"}, {"body": "الكلام", "hashtags": []}, {"firstLine": "سطر", "cta": "احفظه"}]
        scripts = week.SKILLS / "carousel-create" / "scripts"
        done = subprocess.run([sys.executable, "-c", code, str(scripts)], input=json.dumps(packs), capture_output=True, encoding="utf-8", check=True)
        here = []
        for pack in packs:
            self.change(0, captionPack=pack)
            here.append(week.R.look(week.Week(self.brand, "2026-12-25"), next(s for s in self.plan()["slots"] if s["id"] == self.slots[0]))["caption"])
        self.assertEqual(here, json.loads(done.stdout))

    def test_after_an_edit_only_what_changed_is_shown_again(self):
        self.show()
        self.answer(self.pasted("ok", "edit", "?", "?", notes="- سلايد 3: كبّر الرقم\n- الكابشن: شيل آخر سطر"))
        before = self.drawn()["posts"][1]["spec"]
        self.change(1, s03={"title": "رقم أكبر"}, captionPack=dict(self.CAPTION, cta="جرّبه"))
        self.assertEqual(self.call("check", "--day", "tue")[0], 0)
        got = self.show()
        self.assertEqual((got["round"], got["posts"][1]["changed"]), (2, ["s03", "caption"]))
        post = self.drawn()["posts"][1]
        self.assertEqual((post["old"], [s["id"] for s in post["slides"] if s.get("was")], post["slides"][2]["note"]), (before, ["s03"], "كبّر الرقم"))
        self.assertNotIn("رقم أكبر", Path(post["old"]).read_text(encoding="utf-8"), "the page can still draw what was there")
        self.assertNotIn("old", self.drawn()["posts"][0])

    def test_the_plan_calls_a_post_by_the_cover_it_has(self):
        """A note may ask for another headline: the plan, and what still waits, are read by that name afterwards."""
        self.change(0, s01={"headline": "قهوتك ==بتطلع==\nمرّة؟"})
        self.assertEqual(self.call("check", "--day", "sun")[0], 0)
        self.assertEqual([s["title"] for s in self.plan()["slots"] if s.get("specId")][:2], ["قهوتك بتطلع مرّة؟", self.titles[1]])

    def test_a_slide_is_new_when_what_it_is_drawn_from_is(self):
        def changed(**more):
            before = self.show()["round"]
            self.answer({"edits": [{"day": "sun", "note": "غيّره"}]})
            self.change(0, **more)
            got = self.show()
            return got["posts"][0].get("changed") if got["round"] > before else "the same page"

        every = [s["id"] for s in self.spec(0)["slides"]]
        self.assertEqual(changed(assets=[{"id": "draw-1", "ref": "data:image/png;base64,BBBB"}, {"id": "draw-2", "ref": "data:image/png;base64,AAA2"}]), ["s04"], "its picture")
        self.assertEqual(changed(cover={"motion": {"recipe": "calm"}}), ["s01"])
        self.assertEqual(changed(rev=9, ext={**self.spec(0)["ext"], "openNotes": ["راجع سلايد 2"]}, approvals={"script": {}}), "the same page", "nothing anybody can see")
        self.assertEqual(changed(style={"presetId": "creator@1.0"}), every)

    def test_it_is_published_from_its_own_page(self):
        self.show()
        self.assertFalse(self.call("find", "--day", "sun")[1]["approved"])
        code, got, _ = self.answer(self.pasted("ok", "ok", "ok", "ok"))
        self.assertEqual((code, got["approved"], got["next"]), (0, self.slots, "publish"))
        self.assertNotIn("انشر بوست", self.show()["say"], "nothing here can publish it")
        self.assertEqual({stage for name, stage in self.approvals if name == self.folders[0].name}, {"script", "design"})
        got = self.call("find", "--day", "sun")[1]
        self.assertEqual((got["approved"], Path(got["studio"]).name, {"card", "code", "folder"} & set(got)), (True, "studio.html", set()))
        self.assertTrue(Path(got["studio"]).is_file())
        self.assertIn("«التصدير»", got["say"], "the message names the Studio's own page")
        self.change(1, s02={"headline": "كلام تاني"})
        got = self.call("find", "--day", "tue")[1]
        self.assertFalse(got["approved"], "not what they said yes to")
        self.assertTrue(got["say"].startswith("الثلاثاء 29: اتغيّر بعد ما شفته"), got["say"])
        code, got, _ = self.call("mark", "--day", "sun", "--status", "posted", "--studio-url", "https://claude.ai/x")
        self.assertEqual((code, "الباقي جاهز" in got["say"], "picture" in got), (0, True, False))
        self.assertEqual(self.calls("publish_kit"), [])

    def test_an_approved_post_gets_its_own_page_at_once(self):
        """Nothing stays on the disk there after the chat: the pages are what the creator opens on the day."""
        self.assertIn("هتاخد صفحة لكل بوست", self.show()["say"])
        said = self.pasted("ok", "ok", "edit", "?", notes="- سلايد 2: أقصر")
        code, got, _ = self.answer(said)
        self.assertEqual((code, [(p["slot"], p["day"], Path(p["file"]).parent.name, Path(p["file"]).name) for p in got["pages"]]),
                         (0, [(slot, day, f.name, "studio.html") for slot, day, f in zip(self.slots, ("الأحد 27", "الثلاثاء 29"), self.folders)]))
        self.assertIn("دي صفحة كل بوست", got["say"])
        self.assertNotIn("انشر بوست", got["say"], "nothing here can publish it")
        self.assertNotIn("pages", self.answer(said)[1], "it has its page already")
        self.change(2, s02={"headline": "أقصر", "free": {"html": "x", "from": "list-a:0"}})
        self.answers["identity"] = {"pages": []}
        self.assertEqual(self.call("check", "--day", "wed")[0], 0)
        self.assertEqual([w[w.index("--refit"):] for w in self.calls("identity", "compile")], [["--refit", "s02"]], "no export comes after this check")
        self.show()
        got = self.answer(self.pasted("ok", "ok", "ok", "?", number=2))[1]
        self.assertEqual([p["slot"] for p in got["pages"]], [self.slots[2]])
        self.assertIn("ده بوست الأربعاء 30 في صفحته", got["say"])

    def test_what_they_changed_on_the_page_needs_no_export(self):
        self.show()
        change = {"slides": {"s03": {"visual": {"place": {"title": {"y": 28}}}}}, "post": {"captionPack": {"cta": "جرّبه"}}}
        row = {"v": json.loads((self.folder / "page.json").read_text(encoding="utf-8"))["rounds"][0]["posts"][self.slots[0]]["v"], "at": 1766685600000, "made": [{"key": "s03", "note": "نزله", "change": change, "at": 1766685600000}]}
        said = self.pasted("ok", "?", "?", "?").replace("الأحد 27: تمام", "الأحد 27: تمام بعد تعديلاتي\n✓ سلايد 3: نزله").replace("=ok", "=ok+mjlqzpc0") + "\n" + json.dumps({self.slots[0]: row})
        code, got, err = self.answer(said)
        self.assertEqual((code, err, got["made"], got["next"], "pages" in got), (0, "", ["sun"], "finish", False), got)
        self.assertEqual(self.call("check", "--day", "sun")[0], 0)
        got = self.show()
        self.assertEqual((got["posts"][0].get("approved"), [Path(p["file"]).name for p in got["pages"]]), (True, ["studio.html"]))
        self.assertIn("ده بوست الأحد 27 في صفحته", got["say"])
        self.assertEqual(self.calls("publish_kit"), [])

    def test_back_on_a_computer_it_has_pictures_again(self):
        self.show()
        kit = self.answers["publish_kit"]
        self.answers["publish_kit"] = lambda words: (1, {"state": "pending"}, "") if words[0] == "export" else kit(words)
        self.assertEqual(self.call("export", "--day", "sun")[0], 0)
        self.assertEqual([(s["status"], "live" in s) for s in self.plan()["slots"] if s.get("specId")][:2], [("designed", False), ("exported", True)])
        for n in (0, 1):
            self.ship(self.folders[n])
        self.assertEqual(self.call("check", "--day", "sun,tue", "--host", "code")[0], 0)
        self.assertEqual([("live" in s) for s in self.plan()["slots"] if s.get("specId")], [False, False, True, True])
        got = self.show()
        self.assertEqual((got["round"], [p.get("changed") for p in got["posts"]]), (2, [None] * 4), "pictures say nothing about a post the page drew")
        self.assertEqual([bool(p.get("spec")) for p in self.drawn()["posts"]], [False, False, True, True])

    def test_a_note_followed_before_there_were_pictures_is_not_left_over(self):
        """They wrote it on a page that drew the post itself, and what makes pictures was found afterwards: no old picture stands beside the new one,
        but what each slide is made of says which notes were followed."""
        text = lambda cta: f"أول سطر\nتاني سطر\n\nالكلام كله\n\n{cta}\n"
        self.show()
        self.answer(self.pasted("ok", "edit", "?", "?", notes="- سلايد 3: كبّر الرقم\n- سلايد 5: غيّر اللون\n- الكابشن: شيل آخر سطر"))
        self.change(1, s03={"title": "رقم أكبر"}, captionPack=dict(self.CAPTION, cta="جرّبه"))
        for between in (False, True):       # and whether or not the page showed it once more in between
            with self.subTest(shown_between=between):
                if between:
                    self.call("mark", "--slot", self.slots[1], "--status", "designed")
                    self.assertEqual(self.call("check", "--day", "tue", "--host", "app")[0], 0)
                    self.assertEqual(self.show()["posts"][1]["changed"], ["s03", "caption"])
                self.ship(self.folders[0], caption=text("احفظه"))
                self.ship(self.folders[1], caption=text("جرّبه"))
                self.assertEqual(self.call("check", "--day", "sun,tue", "--host", "code")[0], 0)
                got = self.show()
                self.assertEqual(([p.get("changed") for p in got["posts"]], [(u["where"], u["note"]) for u in got["undone"]]), ([None, ["s03", "caption"], None, None], [("s05", "غيّر اللون")]))
                post = self.drawn()["posts"][1]
                self.assertEqual([(s["id"], s["note"], "was" in s) for s in post["slides"] if s.get("changed")], [("s03", "كبّر الرقم", False)])
                self.assertEqual(post["caption"]["note"], "شيل آخر سطر")


if __name__ == "__main__":
    unittest.main()
