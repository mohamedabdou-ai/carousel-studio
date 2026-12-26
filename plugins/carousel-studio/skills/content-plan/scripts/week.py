#!/usr/bin/env python3
"""A week of posts from one message (references/week.md): the days, the topics, the creator's yes, and where a stopped week goes on.

  week.py open   --brand B [--posts N | --days sun,tue] [--from DATE | --next]   the week, what is saved to write about, and the next step
  week.py topics --brand B --file T.json      set the topics and print the list to show the creator (exit 1: what to change first)
  week.py ok     --brand B                    the creator said yes: open one post folder per day
  week.py build  --brand B [--style NAME]     every post's script.md and fill.json become a post in the creator's look
  week.py brief  --brand B editor             one page with the week's words, and the brief of whoever proofreads them
  week.py words  --brand B --file words.json  the editor's corrections, set on every post
  week.py brief  --brand B art --draw sun=THING --draw tue=THING   one brief per post for its pictures, each cover with its own thing to draw
  week.py export --brand B [--day sun,tue]    the pictures of the posts, side by side; one that fails does not stop the others
  week.py check  --brand B [--day sun,tue] [--host app|cowork]   is each post ready to send, and do the neighbours differ. On those two
                                              hosts no browser can export: the page draws the slides itself
  week.py page   --brand B                    the page the creator reviews the week on, one picture of its covers, and what to say with them
  week.py reply  --brand B --file F [--data D]   what the creator answered: the text of the page, with the page's data when they changed a post
                                              there, or their words from the chat as JSON
  week.py budget --brand B [--day sun] WORDS  the same team_budget.py command on every open post: dispatch ROLE, round fix, clock wait
  week.py mark   --brand B (--slot ID | --day sun) --status scripted|designed|exported|posted [--studio-url URL]
  week.py asked  --brand B --messages M.txt [--mine NAME] [--file Q.json [--keep]]   what people write to the creator: the messages with their
                                              numbers, then how often each question came, then the questions on the brand's record
  week.py shoot  --brand B [--file S.json]    the slides of the week a photo of the creator's can stand on, then the list of photos to take
  week.py fact   --brand B --was 35 [--was WORDS] [--file F.json [--yes]]   something changed that the posts say, a price or an address: every
                                              place that says it, then the card of what changes, then the change in all of them
  week.py find   --brand B --day sun          the post of that day, what publishing it needs, and its words about a day when it goes out on another

T.json is {"slots": {"w5-1": TOPIC, "w5-2": null, "w5-3": "spare"}, "spare": TOPIC}. A TOPIC is {"title", "family", "hook" or "free",
"others", "why" or "idea", "intent", "architecture", "cta"}: null drops the day, "spare" gives it the spare topic, and a day left out keeps
what it has; a post that is made already starts again only with "replace": true beside its new topic. "hook" is the library entry the
headline follows, "free" one line on why it follows none, and "others" two more headlines for the same topic, each {"title", "family",
"hook" or "free"}. "intent" is save|send|reach|sell, "cta" save|send|question|keyword-dm|follow, and "architecture" listicle|steps|
framework|comparison|myth-fact|opinion|story|news|case-study|offer|results|lead-magnet: left out, the day keeps what open gave it. Two
neighbours share no architecture, family or cta, and one post of the week is a save with one of the first four architectures. A "closing" in
what open prints is the cta they want on every post; a keyword-dm still needs something to send.
"why" is {"source": "audience-faq|user|occasion|news|repurposed|claude", "text"}: the question as the brand keeps it, the creator's own idea,
the occasion's id, what happened, the older post, or, for a suggestion of yours (claude), what the reader gets from the post in at most ten
words. News also needs "name", "url" and "date" from the page itself. "idea" is an id from the idea bank.
Q.json is [{"question", "messages": [1, 4, 9], "example": 4, "post": ID}]: one question in the creator's dialect, the numbers of the messages
that ask it, the clearest of them, and the id of a post that answers it already, when "posts" has one.
S.json is [{"shot": what the photo shows, "for": {"sun": "s01", "thu": "s03"}}]: one photo may serve several days, and each day one slide of it.
F.json is {"was": ["35"], "note": the creator's own sentence, "posts": {"sun": [{"field", "from", "to"}]}, "brand": [{"field", "from", "to"}]}:
"from" is the words that go, or as many around them as stand there once, and "to" what stands there then.
An answer from the chat is {"ok": ["sun"] or "all", "edits": [{"day", "slide" or "caption": true, "note"}], "back": ["mon"]}: "back" are
days whose approval they take back.

A week is the posting days of the next seven days. It lives in the month plans (plan-YYYY-MM.json), so one across two months sits in both.
Every command is about the newest week; --week DATE, on all but open and find, is about the older one that started on that day.
Exit codes: 0 ok, 1 something to change, 64 usage, 65 unreadable data, 66 missing file, 73 cannot write, 75 the brand is busy.
"""
from __future__ import annotations

import argparse
import contextlib
import functools
import hashlib
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _cs import usage  # noqa: E402  first: it also sees a failure to load the rest
from _cs import CSError, paths, text as cstext  # noqa: E402

import plan as P  # noqa: E402  the month planner next to this script
import week_more as M  # noqa: E402  their messages, their photos, and a fact that changed
import week_review as R  # noqa: E402  the page, the answers and the day of publishing

paths.ensure_utf8_stdio()

SKILLS = Path(__file__).resolve().parents[2]
LANE = "one"                    # each post keeps the one-message budget; nothing here raises it
UNFINISHED = ("angled", "scripted", "designed")
MADE = ("scripted", "designed", "exported")
NEWS_DAYS = 14                  # older than this is not news for a week that starts tomorrow
EXPORT_SECONDS = 120            # one post's pictures; a second try, alone on the computer, gets three times as long
DAYS = tuple(P.WEEKDAYS)
CLAIMED = re.compile(r"تريند|ترند|رائج|منتشر|سؤال|بيسأل|بتسأل|يسأل|عم يسأل|trend|viral|popular|\bask", re.I)    # what only a record may say


def platform() -> dict:
    return paths.read_json(paths.data_path("platform-instagram.json"))["plugin"]


# The list of topics, in the creator's own dialect. {who} is their customers, or their followers when they are a person.
CARD = {
    "eg": dict(head="دي مواضيع أسبوعك. بدّل اللي مش عاجبك، أو قول تمام.", spare="احتياطي", who=("متابعينك", "زباينك"), faq="سؤال بيتكرر من {who}",
               asked="سؤال {who}: {text}", user="من أفكارك: {text}", plan="من خطتك", claude="اقتراح مني", repurposed="من بوست قديم ليك: {text}",
               news="خبر: {text}", source="المصدر: {name}، يوم {date}"),
    "gulf": dict(head="هذي مواضيع أسبوعك. بدّل اللي ما عجبك، أو قول تمام.", spare="احتياطي", who=("متابعينك", "زباينك"), faq="سؤال يتكرر من {who}",
                 asked="سؤال {who}: {text}", user="من أفكارك: {text}", plan="من خطتك", claude="اقتراح مني", repurposed="من منشور قديم لك: {text}",
                 news="خبر: {text}", source="المصدر: {name}، يوم {date}"),
    "levant": dict(head="هيدي مواضيع أسبوعك. بدّل اللي ما عجبك، أو قول تمام.", spare="احتياطي", who=("متابعينك", "زباينك"), faq="سؤال عم يتكرر من {who}",
                   asked="سؤال {who}: {text}", user="من أفكارك: {text}", plan="من خطتك", claude="اقتراح مني", repurposed="من بوست قديم إلك: {text}",
                   news="خبر: {text}", source="المصدر: {name}، يوم {date}"),
    "msa-white": dict(head="هذه مواضيع أسبوعك. بدّل ما لا يعجبك، أو قل تمام.", spare="احتياطي", who=("متابعيك", "عملائك"), faq="سؤال يتكرر من {who}",
                      asked="سؤال {who}: {text}", user="من أفكارك: {text}", plan="من خطتك", claude="اقتراح مني", repurposed="من منشور سابق لك: {text}",
                      news="خبر: {text}", source="المصدر: {name}، يوم {date}"),
    "en": dict(head="Here are this week’s topics. Change any you don’t like, or say “go”.", spare="Spare", who=("followers", "customers"),
               faq="A question your {who} keep asking", asked="Your {who} ask: {text}", user="From your ideas: {text}", plan="From your plan",
               claude="My suggestion", repurposed="From an older post of yours: {text}", news="News: {text}", source="Source: {name}, {date}"),
}


# ------------------------------------------------------------------ the week and its files
def flat(value) -> str:
    """One line of plain words: no highlight marks, no line breaks."""
    return " ".join(cstext.strip_markup(str(value or "")).split())


def iso(d: date) -> str:
    return d.isoformat()


def sibling(skill: str, name: str):
    """A script of another skill of this plugin, loaded by its path."""
    target = SKILLS / skill / "scripts" / (name + ".py")
    spec = importlib.util.spec_from_file_location("cs_" + name, target)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Week:
    """The month plans a week touches. Nothing is written before save()."""

    def __init__(self, brand_file, today: str | None, only: str | None = None):
        self.file = Path(brand_file).resolve()
        self.only = iso(P.calendar_module().parse_date(only, "week")) if only else None     # the first day of an older week a command is about
        self.brand = P.read_json_file(self.file, "brand file")
        self.slug = self.brand.get("slug") or ""
        self.plans: dict[str, dict] = {}
        self.changed: set[str] = set()
        self.today = P.calendar_module().parse_date(today, "today") if today else self.now().date()
        locale = self.brand.get("locale") or {}
        self.dialect = locale.get("uiDialect") or locale.get("dialect") or "eg"
        self.words = CARD.get(self.dialect, CARD["eg"])
        self.lang = "en" if self.dialect == "en" else "ar"
        self.digits = locale.get("digits") or "western"
        home = self.file.parents[2] if self.file.parent.parent.name == "brands" else paths.workspace_dir()
        self.home, self.posts = home, home / "posts" / self.slug
        self.moves: dict[str, dict] = {}    # specId -> what a long command found for its slot (None: remove), written once it is over
        self.after = dict       # what is left to do once the brand is free again: a function that returns more of the answer

    def now(self) -> datetime:
        tz = ((self.brand.get("strategy") or {}).get("bestHours") or {}).get("tz")
        try:
            from zoneinfo import ZoneInfo

            return datetime.now(ZoneInfo(tz)) if tz else datetime.now()
        except Exception:  # noqa: BLE001 - no time-zone data on this computer: its own clock is the next best
            return datetime.now()

    def tool(self, skill: str, name: str, *args) -> tuple[int, dict, str]:
        """A script of another skill, in a process of its own: its exit code, the JSON it printed and what went wrong in one line."""
        env = {**os.environ, "CS_WORKSPACE": str(self.home), "PYTHONIOENCODING": "utf-8"}
        start = ["node", name] if name.endswith(".mjs") else [sys.executable, name + ".py"]
        try:
            run = subprocess.run([start[0], str(SKILLS / skill / "scripts" / start[1]), *map(str, args), "--format", "json"],
                                 capture_output=True, encoding="utf-8", errors="replace", env=env)
        except FileNotFoundError:
            return 70, {}, start[0] + " is not on this computer"
        try:
            out = json.loads(run.stdout)
        except ValueError:
            out = {}
        said = re.findall(r"(?m)^cs-error: E_[A-Z0-9_]+: (.+)$", run.stderr) or run.stderr.strip().splitlines()
        return run.returncode, out if isinstance(out, dict) else {}, (said or [""])[-1]

    def edit(self, slot: dict, command: str, data, *more) -> tuple[int, dict, str]:
        """One spec_edit.py command on a post that reads a file. It ends with 2 for what a check blocks in the post it saved, and for what it refused."""
        with tempfile.TemporaryDirectory() as temp:
            file = Path(temp) / "edit.json"
            paths.write_json(file, data)
            code, out, why = self.tool("carousel-create", "spec_edit", command, "--spec", self.post(slot) / "spec.json", "--brand", self.file, "--file", file, *more)
        return code, out, (why or f"spec_edit.py ended with {code}") if code > 2 or code and not out else ""

    # ---- plans
    def path(self, period: str) -> Path:
        return P.out_path(self.file, self.slug, period, None)

    def folder(self, record: dict) -> Path:
        """What belongs to the whole week, beside its posts: the words the editor reads, and the page the creator reviews it on."""
        return self.posts / ("week-" + record["from"].replace("-", ""))

    def plan(self, period: str, create: bool = False) -> dict | None:
        if period not in self.plans:
            file = self.path(period)
            if file.is_file():
                self.plans[period] = P.read_json_file(file, "plan file")
            elif create:
                year, month = P.parse_month(period)
                self.plans[period] = P.build_plan(self.brand, year, month, {})[0]
                self.changed.add(period)
            else:
                return None
        return self.plans[period]

    def every_plan(self) -> list[tuple[str, dict]]:
        """All the brand's month plans, newest first: an idea saved in October is still an idea."""
        for file in sorted(self.path("0000-00").parent.glob("plan-*.json")):
            period = file.stem[5:]
            if P.MONTH_RE.match(period) and period not in self.plans:
                with contextlib.suppress(P.Fail):
                    self.plans[period] = P.read_json_file(file, "plan file")
        return sorted(self.plans.items(), reverse=True)

    def periods(self, start: str, end: str) -> list[str]:
        return sorted({start[:7], end[:7]})

    def slots(self, start: str, end: str) -> list[dict]:
        found = [s for period in self.periods(start, end) for s in (self.plan(period) or {}).get("slots", []) if start <= s["date"] <= end]
        return sorted(found, key=lambda s: (s["date"], s.get("time", "")))

    def touch(self, slot: dict) -> None:
        self.changed.add(slot["date"][:7])

    def remove(self, slot: dict) -> None:
        plan = self.plans[slot["date"][:7]]
        plan["slots"] = [s for s in plan["slots"] if s is not slot]
        self.leave(slot)
        self.touch(slot)

    def leave(self, slot: dict) -> None:
        """Its post stays on the disk, and no longer counts as one of the brand's topics."""
        if slot.get("specId"):
            self.plans[slot["date"][:7]].setdefault("ext", {}).setdefault("left", []).append(slot["specId"])

    def save(self) -> None:
        for period in sorted(self.changed):
            P.write_plan(self.path(period), self.plans[period])
        self.changed.clear()

    # ---- the week record: its first and last day and the spare topic, in the plan of its first month as "week"; "weeks" are the made ones before it
    def weeks(self, older: bool = True) -> list[dict]:
        """The weeks this brand opened lately, oldest first."""
        near = {iso(self.today + timedelta(days=n))[:7] for n in (-31, 0, 31)} | ({self.only[:7]} if self.only else set())
        found = [(self.plan(period) or {}).get("ext") or {} for period in near]
        return sorted((r for ext in found for r in [*(ext.get("weeks") or [] if older else []), ext.get("week")] if r), key=lambda r: r["from"])

    def record(self) -> dict | None:
        """The newest week this brand opened, or the older one that was named."""
        if self.only:
            named = next((r for r in self.weeks() if r["from"] == self.only), None)
            if not named:
                raise P.Fail("E_NO_WEEK", f"no week starts on {self.only}; week.py find names the week of a post", 1)
            return named
        return next(reversed(self.weeks(older=False)), None)

    def week_of(self, slot: dict) -> dict | None:
        return next((r for r in reversed(self.weeks()) if r["from"] <= slot["date"] <= r["to"]), None)

    def keep(self, start: str, end: str) -> dict:
        """The record of these days. A week that reaches into them ends the day before, one that starts later gives way unless its posts are made,
        and the spare topic of either goes on here."""
        ext = self.plan(start[:7]).setdefault("ext", {})
        top, spares = ext.get("week"), []
        if top and (top["from"], top["to"]) == (start, end):
            return top
        for old in self.weeks():
            its, made = self.plan(old["from"][:7])["ext"], any(s.get("specId") for s in self.slots(old["from"], old["to"]))
            leaves = old is top or its.get("week") is old and old["from"] > start and not made
            if not leaves and (old["from"] > end or old["to"] < start):
                continue
            spares += [old.pop("spare")] if old.get("spare") else []
            if old["from"] < start <= old["to"]:
                old["to"] = iso(date.fromisoformat(start) - timedelta(days=1))
            if leaves:
                its.pop("week")
                if made:        # its posts may still wait for their word
                    its.setdefault("weeks", []).append(old)
            self.changed.add(old["from"][:7])
        ext["week"] = {"from": start, "to": end, **({"spare": spares[-1]} if spares else {})}
        for spare in spares[:-1]:
            let_go(self, spare, start[:7])
        self.changed.add(start[:7])
        return ext["week"]

    def standing(self) -> dict | None:
        """The week that was approved and still has a post to make or to publish: it goes on until its last day."""
        record = self.record()
        if record and record["to"] >= iso(self.today) and any(s["status"] in (*UNFINISHED, "exported") for s in self.slots(record["from"], record["to"])):
            return record
        return None

    def first_free(self) -> date:
        """Tomorrow, or the day after the last post of the weeks before: a new week never starts among posts that are made."""
        made = [s["date"] for r in self.weeks() for s in self.slots(r["from"], r["to"]) if s.get("specId")]
        return max([self.today, *map(date.fromisoformat, made)]) + timedelta(days=1)

    def need_record(self) -> dict:
        record = self.record()
        if not record:
            raise P.Fail("E_NO_WEEK", "no week is open; run week.py open first", 1)
        return record

    @functools.cached_property
    def closing(self) -> str | None:
        """The call to action they want on every post, if they fixed one when the brand was set up."""
        kind = (self.brand.get("ext") or {}).get("ctaKind")
        return kind if kind in P.AR["cta"] else None

    # ---- what a slot is
    def occasion_title(self, slot: dict) -> bool:
        """The planner writes an occasion's bare name on its slot: a date to write about, not a topic."""
        occasion = self.occasions.get(slot.get("occasionId") or "")
        return bool(occasion) and flat(slot.get("title")) in occasion["names"].values()

    def has_topic(self, slot: dict) -> bool:
        return bool(slot.get("why") or (slot.get("title") and not self.occasion_title(slot)))

    @functools.cached_property
    def occasions(self) -> dict[str, dict]:
        C = P.calendar_module()
        try:
            return {o["id"]: o for o in C.flatten(C.load_calendar(), sorted(C.load_countries()))}
        except C.Fail:
            return {}

    def occasions_in(self, start: str, end: str) -> list[dict]:
        """The occasions a post of these days can be about: happening in them, or in the week after."""
        C, countries = P.calendar_module(), set((self.brand.get("locale") or {}).get("countries") or [])
        a, b = date.fromisoformat(start), date.fromisoformat(end)
        return [o for o in self.occasions.values() if (countries & set(o["countries"]) if countries else o["regionWide"])
                and {"in-range", "pre"} & set(C.phases_for(o, a, b))]

    def post(self, slot: dict) -> Path | None:
        return self.posts / slot["specId"] if slot.get("specId") else None

    @functools.cached_property
    def recent(self) -> list[tuple[str, list[str]]]:
        """The covers of the last month."""
        return self.covers(iso(self.today - timedelta(days=30)))

    def covers(self, month: str) -> list[tuple[str, list[str]]]:
        """The covers since that day, newest first: (post, its headline). First the posts on this computer, then what only the brand's record knows,
        where the line under the headline follows it: the whole text, then its first lines."""
        since, found = month.replace("-", ""), []
        left = {name for _, plan in self.every_plan() for name in (plan.get("ext") or {}).get("left", [])}
        for folder in sorted(self.posts.glob("post-*"), reverse=True):
            stamp = folder.name[5:13]
            if stamp.isdigit() and stamp >= since and folder.name not in left and (folder / "spec.json").is_file():
                with contextlib.suppress(OSError, ValueError, AttributeError):
                    cover = next((s for s in paths.read_json(folder / "spec.json").get("slides") or [] if s.get("type") == "cover"), {})
                    if flat(cover.get("headline")):
                        found.append((folder.name, [flat(cover["headline"])]))
        kept, here = (self.brand.get("ext") or {}).get("hookHistory") or {}, {name for name, _ in found} | left
        for row in reversed((self.brand.get("hooks") or {}).get("history") or []):
            lines = str((kept.get(row["postId"]) or {}).get("text") or "").split("\n")
            if flat(lines[0]) and row["date"] >= month and row["postId"] not in here:
                found.append((row["postId"], [flat(" ".join(lines[:n])) for n in range(len(lines), 0, -1)]))
        return found

    # ---- words
    def day(self, day: str) -> str:
        return cstext.convert_digits(P.date_label(day, self.lang), self.digits)

    def short_day(self, day: str) -> str:
        d, names = date.fromisoformat(day), P.LABELS[self.lang]
        return cstext.convert_digits(f"{d.day} {names['month'][d.month - 1]}", self.digits)

    def reason(self, title: str, why: dict) -> list[str]:
        """Why this topic, from what was recorded and nothing else."""
        words, source = self.words, why["source"]
        who = words["who"][(self.brand.get("kind") or "creator") != "creator"]
        about = flat(why.get("text"))
        if source == "audience-faq":
            same = not about or cstext.similarity(title, about) >= 0.6
            return [words["faq" if same else "asked"].format(who=who, text=about)]
        if source == "news":
            return [words["news"].format(text=about), words["source"].format(name=flat(why["name"]), date=self.short_day(why["date"]))]
        if source == "occasion":
            occasion = self.occasions.get(about)
            return [occasion["names"][self.lang] if occasion else about]
        if source in ("user", "repurposed") and about:
            return [words[source].format(text=about)]
        return [words["plan"] if source == "user" else ": ".join(filter(None, (words["claude"], about)))]

    def why(self, slot: dict) -> dict:
        return slot.get("why") or {"source": "user"}

    def lines(self, slots: list[dict], spare: dict | None) -> tuple[list[str], str]:
        shown = []
        for n, slot in enumerate(slots, 1):
            title = flat(slot["title"])
            rows = [f"{n}. **{self.day(slot['date'])}:** {title}"] + ["   " + r for r in self.reason(title, self.why(slot))]
            shown.append("  \n".join(rows))
        extra = "  \n".join([f"**{self.words['spare']}:** {flat(spare['title'])}"] + self.reason(flat(spare["title"]), spare["why"])) if spare else ""
        return shown, extra


# ------------------------------------------------------------------ open
def suggested(week: Week, days: list[str], dates: list[date]) -> dict[str, dict]:
    """What the planner would put on these dates: intent, shape, hook family and call to action, already rotated."""
    found = {}
    for period in sorted({iso(d)[:7] for d in dates}):
        plan, _, _ = P.build_plan(week.brand, *P.parse_month(period), {"days": days, "per_week": len(days)})
        found.update({s["date"]: s for s in plan["slots"]})
    return {iso(d): found[iso(d)] for d in dates}


def settle(week: Week, start: str, end: str) -> None:
    """The planner rotates over a whole month and keeps a place for news. A week may take some of its days, or cross two months, and whether there is news
    is known only after a look: each day without a topic gets a shape, a hook family and a call to action other than its neighbours', and one post is
    worth saving. A closing that they want on every post is on every post."""
    row, before, offered = week.slots(start, end), last_before(week, start), platform()["cta"]["allowedByIntent"]
    new = [s for s in row if s["status"] == "idea" and not week.has_topic(s)]
    if not new:
        return
    closing = week.closing if week.closing != "keyword-dm" else None      # a word in the comments needs something to send: a topic that has it says so
    if len(row) > 1 and closing in (None, *offered["save"]) and not any(s.get("intent") == "save" and s.get("architecture") in P.LIST_ARCHS for s in row):
        next((s for s in new if not s.get("occasionId")), new[0]).update(intent="save", architecture="news")
    for n, slot in enumerate(row):
        if not any(slot is s for s in new):
            continue
        near = [s for s in (row[n - 1] if n else before, row[n + 1] if n + 1 < len(row) else None) if s]
        if closing and closing not in offered[slot["intent"]]:
            slot.update(intent=next(i for i in P.INTENTS if closing in offered[i]), architecture="news")

        def another(key: str, options, fits: bool) -> None:
            taken = [s.get(key) for s in near]
            if not fits or slot.get(key) in taken:
                slot[key] = next((o for o in options if o not in taken), next((o for o in options if o != taken[0]), options[0]))

        another("architecture", [a for a in P.ARCH_BY_INTENT[slot["intent"]] if a not in ("news", "lead-magnet")], slot.get("architecture") != "news")
        if slot.get("family"):
            families = P.FAMILIES_BY_ARCH[slot["architecture"]]
            another("family", families, slot["family"] in families)
        kinds = [closing] if closing else [c for c in P.CTA_PREFERENCE[slot["intent"]] if c in offered[slot["intent"]]]
        another("ctaKind", kinds, slot.get("ctaKind") in kinds if closing else slot.get("ctaKind") in offered[slot["intent"]])
        week.touch(slot)


def free_id(plan: dict, day: date) -> str:
    number = (P.week_start(day) - P.week_start(day.replace(day=1))).days // 7 + 1
    taken = {s["id"] for s in plan["slots"]}
    return next(name for n in range(1, 100) if (name := f"w{number}-{n}") not in taken)


def set_days(week: Week, start: str, end: str, days: list[str]) -> None:
    """Exactly these weekdays, except a day that already has a topic: it stays."""
    a = date.fromisoformat(start)
    dates = [d for n in range(7) if P.weekday_code(d := a + timedelta(days=n)) in days and iso(d) <= end]
    have = {s["date"] for s in week.slots(start, end)}
    for slot in week.slots(start, end):
        if slot["date"] not in {iso(d) for d in dates} and slot["status"] == "idea" and not week.has_topic(slot):
            week.remove(slot)
    missing = [d for d in dates if iso(d) not in have]
    if missing:
        for day, slot in suggested(week, days, missing).items():
            plan = week.plan(day[:7], create=True)
            plan["slots"] = sorted(plan["slots"] + [dict(slot, id=free_id(plan, date.fromisoformat(day)))], key=lambda s: (s["date"], s.get("time", "")))
            week.changed.add(day[:7])


def clear_past(week: Week, start: str) -> None:
    """Topics that were proposed for days now gone, and never approved: the creator's own ideas go back to the bank, however long ago it was."""
    for month, plan in week.every_plan():
        record = (plan.get("ext") or {}).get("week") or {}
        if record.get("spare") and record["to"] < start:
            let_go(week, record.pop("spare"), start[:7])
            week.changed.add(month)
        for slot in plan.get("slots", []):
            if slot["date"] < start and slot["status"] == "idea" and slot.get("why"):
                let_go(week, slot, start[:7])
                for key in ("why", "title"):
                    slot.pop(key, None)
                week.touch(slot)


def next_step(week: Week, slots: list[dict]) -> str:
    if not slots or any(not week.has_topic(s) for s in slots):
        return "topics"
    made = [week.post(s) for s in slots if s.get("specId") and s["status"] != "posted"]
    if made and not any(folder.is_dir() for folder in made):
        return "elsewhere"      # the plan came with the brand, the posts stayed where they were made
    for status, step in (("idea", "approval"), ("angled", "write"), ("scripted", "design"), ("designed", "finish")):
        if any(s["status"] == status for s in slots):
            return step
    waiting_ = [s for s in slots if s["status"] == "exported"]
    return R.Review(week, week.need_record()).step(waiting_) if waiting_ else "done"


def pool(week: Week, start: str, end: str) -> dict:
    """What there is to write about, in the order it is offered: the creator's ideas, their audience's questions, the occasions."""
    used = [flat(s["why"].get("text")) for _, plan in week.every_plan() for s in plan.get("slots", []) if (s.get("why") or {}).get("text")]
    main = week.periods(start, end)
    ideas = [{"id": i["id"] if period in main else f"{period}:{i['id']}", "text": i["text"], "source": i.get("source", "user")}
             for period, plan in week.every_plan() for i in plan.get("ideaBank", []) if i.get("source") != "audience-faq" and flat(i["text"]) not in used]
    questions = [q for q in ((week.brand.get("audience") or {}).get("faq") or []) if flat(q) not in used]
    return {"ideas": ideas[:40], "questions": [{"text": q} for q in questions],
            "occasions": [{"id": o["id"], "name": o["names"][week.lang], "start": o["start"], "tone": o.get("tone"),
                           **({"approximate": True} if o["confidence"] != "exact" else {})} for o in week.occasions_in(start, end)],
            "recent": [cover[0] for _, cover in week.recent][:20]}


def shown(week: Week, slot: dict) -> dict:
    keys = {"ctaKind": "cta", "occasionId": "occasion", "pillarId": "pillar"}
    row = {"slot": slot["id"], "date": slot["date"], "day": week.day(slot["date"])}
    row.update({keys.get(k, k): slot[k] for k in ("time", "status", "title", "why", "intent", "architecture", "family", "ctaKind", "occasionId",
                                                  "pillarId", "pack", "note", "studioUrl", "live") if slot.get(k)})
    if week.occasion_title(slot):
        row.pop("title", None)
    if week.post(slot):
        row["post"] = str(week.post(slot))
        home = week.week_of(slot)
        if home and home is not week.record():
            row["week"] = home["from"]
    return row


def cmd_open(week: Week, args) -> tuple[int, dict]:
    asked = args.days or (P.DEFAULT_DAYS[args.posts] if args.posts else None)
    record = None if args.start or args.next else week.standing()
    if record:
        start, end = record["from"], record["to"]
    else:
        first = P.calendar_module().parse_date(args.start, "from") if args.start else week.first_free()
        start, end = iso(first), iso(first + timedelta(days=6))
        for period in week.periods(start, end):
            week.plan(period, create=True)
        clear_past(week, start)
        rhythm = (week.brand.get("strategy") or {}).get("postsPerWeek") or 4
        if asked or not week.slots(start, end):
            set_days(week, start, end, asked or P.DEFAULT_DAYS[min(rhythm, 7)])
        settle(week, start, end)
        record = week.keep(start, end)
    slots = week.slots(start, end)
    week.save()
    step = next_step(week, slots)
    out = {"week": {"from": start, "to": end}, "next": step, "slots": [shown(week, s) for s in slots]}
    if record.get("spare"):
        out["spare"] = record["spare"]
    if week.closing:
        out["closing"] = week.closing
    if week.record() is not record:
        out["note"] = f"a later week is made already: add --week {start} to every command about this one"
    if step in ("topics", "approval"):
        out["pool"] = pool(week, start, end)
    return 0, out


# ------------------------------------------------------------------ topics
def cover_words() -> int:
    return int(platform()["cover"]["heroMaxWords"])


def find_idea(week: Week, ref: str, main: list[str]):
    period, _, name = str(ref).rpartition(":")
    for month, plan in week.every_plan():
        if month == period or (not period and month in main):
            for idea in plan.get("ideaBank", []):
                if idea.get("id") == name:
                    return month, plan, idea
    return None


def give_back(week: Week, topic: dict, month: str, keep: bool = False) -> None:
    """A topic that lost its place, a day's or the spare's. What came out of the bank goes back to it, and so does the creator's own idea, by its
    headline when nothing else was written. A suggestion goes there only to `keep` it: the spare that no day was left for."""
    why, text = week.why(topic), ""
    if why["source"] == "user" or keep and why["source"] in ("claude", "repurposed"):
        text = (why["source"] != "claude" and flat(why.get("text")) or flat(topic.get("title")))[:300]
    idea = why.get("idea") or {"text": text, "source": why["source"], "createdAt": P.now_iso()}
    if not idea["text"] or any(flat(i["text"]) == flat(idea["text"]) for _, plan in week.every_plan() for i in plan.get("ideaBank", [])):
        return
    plan = week.plan(month)
    numbers = [int(m.group(1)) for i in plan.setdefault("ideaBank", []) if (m := re.match(r"^i([0-9]+)$", i["id"]))]
    plan["ideaBank"].append({**idea, "id": f"i{max(numbers, default=0) + 1}"})
    week.changed.add(month)


def let_go(week: Week, slot: dict, month: str, new: dict | None = None) -> None:
    """The topic of a day, or of the spare, makes room for another one, or for none. A title the month plan gave a day is the creator's own idea too."""
    if not week.has_topic(slot):
        return
    why = week.why(slot)
    if new and (flat(why.get("text")) or flat(slot.get("title"))) in (flat(new["why"].get("text")), new["title"]):
        new["why"].update({"idea": why["idea"]} if why.get("idea") else {})      # the same one, in other words
    else:
        give_back(week, slot, month)


def read_headline(entry: dict) -> tuple[dict, list[str]]:
    """A headline as the plan keeps it, and what is wrong with its shape. What it says is checked by scored()."""
    title, most = flat(entry.get("title")), cover_words()
    kept = {"title": title, **({"hook": entry["hook"]} if entry.get("hook") else {})}
    if not title:
        return kept, ["needs a title: the headline that will be on the cover"]
    words = cstext.word_count(title)
    return kept, [f"the headline «{title}» has {words} words and a cover holds {most}"] if words > most else []


def sure(issue: dict) -> bool:
    """A spelling rule that knows, not one that only suspects a word («صوره» may be his pictures)."""
    return (issue.get("confidence") or 1) > 0.65


def scored(week: Week, rows: list[tuple[str, dict]]) -> list[tuple[str, str]]:
    """The hook checks on every new headline before the creator reads one: a gap, no figure without a source, the spelling, the house rules."""
    if not rows:
        return []
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder) / "hooks.json"
        paths.write_json(file, [dict(row, id=f"h{n}") for n, (_, row) in enumerate(rows, 1)])
        code, out, said = week.tool("carousel-create", "hook_features", "--batch", file, "--lane", LANE, "--brand", week.file,
                                    "--dialect", (week.brand.get("locale") or {}).get("dialect") or "eg")
    if len(out.get("results") or []) != len(rows):
        raise P.Fail("E_HOOKS", "the headlines could not be checked: " + (said or f"exit {code}"), 65)
    found = []
    for (name, row), result in zip(rows, out["results"]):
        wrong = [result["provenanceError"] if k == "provenance" else result["gates"][k]["reason"]["en"] for k in result["failed"]]
        wrong += [f"«{i['original']}» → «{i['fix']}» ({i['rule']})" for i in result.get("spelling") or [] if "HG4" not in result["failed"] and sure(i)]
        if wrong:
            found.append((name, f"the headline «{row['cover']}»: " + " ".join(wrong)))
    return found


def read_topic(week: Week, entry, start: str, end: str) -> tuple[dict, list[str], object]:
    """One topic checked against what is on record: (fields, what is wrong, the bank idea it uses)."""
    if not isinstance(entry, dict):
        return {}, ["must be a topic, null or \"spare\""], None
    (main, problems), idea, why = read_headline(entry), None, entry.get("why")
    others = entry.get("others")
    if not isinstance(others, list) or len(others) != 2 or not all(isinstance(o, dict) and o.get("family") for o in others):
        problems.append("needs others: two more headlines for this topic, each with title, family and hook or free")
        others = []
    more = []
    for other in others:
        kept, wrong = read_headline(other)
        more.append(dict(kept, family=other["family"]))
        problems += wrong
    if len({main["title"], *(o["title"] for o in more)}) != 1 + len(more):
        problems.append("the three headlines must be different")
    if entry.get("idea"):
        idea = find_idea(week, entry["idea"], week.periods(start, end))
        if idea is None:
            problems.append(f"no idea {entry['idea']} in the idea bank")
        else:
            why = why or {"source": idea[2].get("source", "user"), "text": idea[2]["text"]}
    known = {"intent": P.INTENTS, "architecture": tuple(P.FAMILIES_BY_ARCH), "cta": tuple(P.AR["cta"]),
             "family": tuple(sorted({f for row in (*P.FAMILIES_BY_ARCH.values(), *P.INTENT_FAMILIES.values()) for f in row} | {"P5", "P6"}))}
    fields = {}
    for key, allowed in known.items():
        if entry.get(key) is not None:
            fields[key] = entry[key]
            if entry[key] not in allowed:
                problems.append(f"{key} {entry[key]!r} is not one of {', '.join(allowed)}")
    if isinstance(why, dict) and why.get("source") in P.SOURCES:
        why = {k: (flat(v) if k in ("text", "name") else v) for k, v in why.items() if k in ("source", "text", "name", "url", "date") and v}
        problems += check_why(week, why, start, end, fields.get("intent"))
        why.update({"idea": idea[2]} if idea else {})
    elif idea or not entry.get("idea"):
        problems.append("needs why.source: one of " + ", ".join(P.SOURCES))
    return dict(fields, **main, others=more, why=why), problems, idea


def to_score(name: str, entry: dict, fields: dict) -> list[tuple[str, dict]]:
    """The headlines of a topic for the hook checks. The creator's own words are theirs."""
    why, rows = fields["why"], []
    for given in [entry, *entry["others"]]:
        if given is entry and why["source"] == "user" and fields["title"] == why.get("text"):
            continue
        rows.append((name, {"cover": flat(given["title"]), "family": given.get("family") or "", "intent": fields.get("intent") or "save",
                            "sourced": [why["text"]] if why["source"] in ("news", "user") and why.get("text") else [],
                            **({"templateId": given["hook"]} if given.get("hook") else {"freeReason": str(given.get("free") or "")})}))
    return rows


def check_why(week: Week, why: dict, start: str, end: str, intent) -> list[str]:
    source, about = why["source"], why.get("text") or ""
    if source == "claude" and (not about or cstext.word_count(about) > 10 or CLAIMED.search(about)):
        return ["why.text must say what the reader gets from this post, in at most 10 words, and never that people ask for it or that it is trending"]
    if source == "audience-faq":
        recorded = [flat(q) for q in (week.brand.get("audience") or {}).get("faq") or []]
        if about not in recorded:
            return ["why.text must be a question the brand keeps in audience.faq, word for word; with none, use another source"]
    if source == "occasion":
        occasion = next((o for o in week.occasions_in(start, end) if o["id"] == about), None)
        if not occasion:
            return [f"no occasion {about or '(why.text is empty)'} in these days; use an id from pool.occasions"]
        if occasion.get("tone") == "solemn" and intent == "sell":
            return ["a solemn occasion sells nothing"]
    if source == "news":
        missing = [k for k in ("text", "name", "url", "date") if not why.get(k)]
        if missing or not str(why.get("url")).startswith(("http://", "https://")):
            return ["news needs why.text, name, url and date from the page you opened; missing: " + (", ".join(missing) or "url")]
        try:
            age = (week.today - date.fromisoformat(why["date"])).days
        except ValueError:
            return ["why.date must look like YYYY-MM-DD"]
        if age > NEWS_DAYS:
            return [f"this news is {age} days old; the limit is {NEWS_DAYS}"]
        if age < 0:
            return ["why.date is in the future"]
    return []


def rotation(slots: list[dict], before: dict | None = None, closing: str | None = None) -> list[tuple[str, str]]:
    """What a week may not do: two neighbours alike, or nothing worth saving. Posts that are made already are left as they are, and so is the ``closing``
    that they want on every post."""
    found, row = [], ([before] if before else []) + slots
    for a, b in zip(row, row[1:]):
        if "idea" not in (a.get("status"), b.get("status")):
            continue
        for key, name in (("architecture", "architecture"), ("ctaKind", "call to action"), ("family", "hook family")):
            if a.get(key) and a.get(key) == b.get(key) and (key != "ctaKind" or a[key] != closing):
                found.append((b["id"], f"the same {name} ({a[key]}) as {a['date']}, the post before it"))
        if (a["date"], a.get("time")) == (b["date"], b.get("time")):
            found.append((b["id"], f"two posts at the same time, {b['date']} {b.get('time', '')}"))
    keeps = closing in (None, *platform()["cta"]["allowedByIntent"]["save"])
    if keeps and len(slots) >= 2 and any(s.get("status") == "idea" for s in slots) and not any(s.get("intent") == "save" and s.get("architecture") in P.LIST_ARCHS for s in slots):
        found.append(("week", "nothing worth saving: give one post the intent save and one of " + ", ".join(P.LIST_ARCHS)))
    return found


def alike(week: Week, topics: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """The same topic twice in the week, or one already posted this month."""
    most = float(platform()["similarity"]["hookReuseMax"])
    found = []
    for n, (name, title) in enumerate(topics):
        twin = next((other for other, text in topics[:n] if cstext.similarity(title, text) >= most), None)
        twin = twin or next((post for post, cover in week.recent if any(cstext.similarity(title, text) >= most for text in cover)), None)
        if twin:
            found.append((name, f"the same topic as {twin}"))
    return found


def cmd_topics(week: Week, args) -> tuple[int, dict]:
    record = week.need_record()
    start, end = record["from"], record["to"]
    data = P.read_json_file(args.file, "topics file")
    if not isinstance(data, dict) or not isinstance(data.get("slots", {}), dict) or not set(data) <= {"slots", "spare"}:
        raise P.Fail("E_USAGE", 'the topics file must be {"slots": {ID: topic, null or "spare"}, "spare": topic}', P.EXIT_USAGE)
    slots = {s["id"]: s for s in week.slots(start, end)}
    fits = platform()["cta"]["allowedByIntent"]
    problems: list[tuple[str, str]] = []
    new, headlines = [], []
    for name, entry in data.get("slots", {}).items():
        slot = slots.get(name)
        if not slot:
            problems.append((name, "is not a day of this week; its days are " + ", ".join(slots)))
        elif slot["status"] == "posted":
            problems.append((name, "is already published"))
        elif slot["status"] != "idea" and entry is not None and not (isinstance(entry, dict) and entry.get("replace") is True):
            problems.append((name, 'is already being made: change the post itself, or add "replace": true to start again from this topic'))
        elif entry is None:
            let_go(week, slot, start[:7])
            week.remove(slot)
        elif entry == "spare" and not record.get("spare"):
            problems.append((name, "there is no spare topic to use"))
        else:
            checked = entry == "spare"
            entry = record.pop("spare") if checked else entry
            fields, wrong, idea = read_topic(week, entry, start, end)
            problems += [(name, w) for w in wrong]
            if wrong:
                continue
            headlines += [] if checked else to_score(name, entry, fields)
            week.leave(slot)
            for key in ("hook", "others", *(("specId", "studioUrl", "live") if slot["status"] != "idea" else ())):
                slot.pop(key, None)
            slot["status"] = "idea"
            let_go(week, slot, start[:7], fields)
            use_idea(week, idea)
            slot.update({{"cta": "ctaKind"}.get(k, k): v for k, v in fields.items()})
            for key in ("note", "occasionId"):
                if key == "note" or not (week.occasions.get(slot.get(key)) or {}).get("tagAllSlots"):
                    slot.pop(key, None)
            if fields["why"]["source"] == "occasion":
                slot["occasionId"] = fields["why"]["text"]
            week.touch(slot)
            new.append(name)
    slots = week.slots(start, end)
    if data.get("spare") is not None:
        fields, wrong, idea = read_topic(week, data["spare"], start, end)
        problems += [("spare", w) for w in wrong]
        if not wrong:
            headlines += to_score("spare", data["spare"], fields)
            use_idea(week, idea)
            if record.get("spare"):
                let_go(week, record["spare"], start[:7], fields)
            record["spare"] = fields
    week.changed.add(start[:7])
    wanting = [s for s in slots if not week.has_topic(s)]
    problems += [(s["id"], f"{s['date']} has no topic yet") for s in wanting if s["id"] not in {n for n, _ in problems}]
    for s in slots:
        if s["id"] in new and s.get("ctaKind") not in fits.get(s["intent"], []):
            problems.append((s["id"], f"the call to action {s.get('ctaKind')} does not fit a {s['intent']} post; use {', '.join(fits[s['intent']])}"))
    if not wanting:
        problems += rotation(slots, last_before(week, start), week.closing)
        problems += alike(week, [(s["id"], flat(s["title"])) for s in slots if s["status"] == "idea"]
                          + ([("spare", record["spare"]["title"])] if record.get("spare") else []))
    if not slots:
        problems.append(("week", "no day is left; open the week again with --days"))
    problems += scored(week, headlines)
    if problems:
        return 1, {"problems": [{"slot": name, "problem": text} for name, text in problems]}
    week.save()
    lines, spare = week.lines(slots, record.get("spare"))
    return 0, {"card": "\n".join([week.words["head"], ""] + lines + (["", spare] if spare else [])),
               "lines": {s["id"]: line for s, line in zip(slots, lines)}, "next": next_step(week, slots)}


def use_idea(week: Week, idea) -> None:
    if idea:
        month, plan, used = idea
        plan["ideaBank"] = [i for i in plan["ideaBank"] if i is not used]
        week.changed.add(month)


def last_before(week: Week, start: str) -> dict | None:
    """The last post made before this week, in a plan or on the brand's record: the first day may not repeat it."""
    a = date.fromisoformat(start)
    made = [s for s in week.slots(iso(a - timedelta(days=7)), iso(a - timedelta(days=1))) if s["status"] != "idea"]
    planned = {s.get("specId") for _, plan in week.every_plan() for s in plan.get("slots", [])}
    made += [dict(r, id=r["postId"], ctaKind=r.get("cta"), status="posted") for r in ((week.brand.get("hooks") or {}).get("history") or [])[-1:] if r["postId"] not in planned]
    return max(made, key=lambda s: s["date"], default=None)


# ------------------------------------------------------------------ yes
def new_post(week: Week, slot: dict) -> Path:
    """The post's own folder, named after the day it goes out, with its budget and clock started."""
    stamp = slot["date"].replace("-", "")
    taken = {s.get("specId") for _, plan in week.every_plan() for s in plan.get("slots", [])}
    name = next(n for i in range(1, 10000) if (n := f"post-{stamp}-{i:04d}") not in taken and not (week.posts / n).exists())
    folder = week.posts / name
    folder.mkdir(parents=True)
    for words in (["clock", "start"], ["round", "post"]):
        code, why = on_budget(week, dict(slot, specId=name), words)
        if code:
            raise P.Fail("E_WRITE", f"cannot start the budget of {folder}: {why}", 73)
    return folder


def cmd_ok(week: Week, args) -> tuple[int, dict]:
    record = week.need_record()
    start, end = record["from"], record["to"]
    slots = week.slots(start, end)
    if next_step(week, slots) == "topics":
        return 1, {"problems": [{"slot": s["id"], "problem": f"{s['date']} has no topic yet"} for s in slots if not week.has_topic(s)]}
    for slot in slots:
        if slot["status"] == "idea":
            slot.setdefault("why", {"source": "user"})
            slot["specId"] = new_post(week, slot).name
            slot["status"] = "angled"
            week.touch(slot)
    if record.get("spare"):
        spare = record.pop("spare")
        give_back(week, spare, start[:7], keep=True)
        week.changed.add(start[:7])
    week.save()
    return 0, {"posts": [shown(week, s) for s in slots], "next": next_step(week, slots)}


# ------------------------------------------------------------------ one day
def by_day(week: Week, day: str) -> dict:
    """The post of a weekday: today or the next one, else the one that has just passed. One that waits for its word comes first. When the one that
    was missed waits as well as the next one, only the creator knows which they mean."""
    named = week.record() if week.only else {"from": iso(week.today - timedelta(days=6)), "to": iso(week.today + timedelta(days=7))}
    near = [s for s in week.slots(named["from"], named["to"]) if s.get("specId") and P.weekday_code(date.fromisoformat(s["date"])) == day]
    if not near:
        raise P.Fail("E_NO_POST", f"no post on {day}", 1)
    today, ready = iso(week.today), [s for s in near if s["status"] == "exported"]
    if len(ready) > 1 and all(s["date"] != today for s in ready):
        named = [(s, week.week_of(s)) for s in ready]
        raise P.Fail("E_WHICH", "more than one post of that weekday is ready: " + ", ".join(f"{s['date']} «{s.get('title', '')}»" + (f" (--week {w['from']})" if w else "") for s, w in named)
                     + ". Ask the creator which one, by its date and title, then run this again with its --week", 1)
    return min(near, key=lambda s: (s["status"] == "posted", s["date"] < today, s["date"]))


def pick(week: Week, args) -> dict:
    if args.day:
        return by_day(week, args.day)
    record = week.need_record()
    slot = next((s for s in week.slots(record["from"], record["to"]) if s["id"] == args.slot), None)
    if not slot:
        raise P.Fail("E_USAGE", f"{args.slot} is not a day of this week", P.EXIT_USAGE)
    return slot


def waiting(week: Week) -> list[dict]:
    """The posts that are made and wait for their word, of this week and the next."""
    return [s for s in week.slots(iso(week.today - timedelta(days=6)), iso(week.today + timedelta(days=14))) if s["status"] == "exported" and s.get("specId")]


def vouch(week: Week, slot: dict, before: list[dict], note: str) -> None:
    """What a post claims now that something in it changed stands on the creator's word: their sentence, after what they said before of the words that went.
    A claim with a number they never said stays open, and the check names it."""
    spec = week.post(slot) / "spec.json"
    now = paths.read_json(spec).get("claims") or []
    was, still = {c["id"] for c in before}, {c["id"] for c in now}
    for claim in now:
        if claim["id"] in was or claim.get("status") != "not-checked" or claim.get("review") == "dismissed":
            continue
        gone = [c for c in before if c["where"] == claim["where"] and c["id"] not in still]
        words = "\n".join(dict.fromkeys([*(c.get("creatorWords") or c["text"] for c in gone if c.get("creatorWords") or c.get("introducedBy") == "creator-script"), note]))
        if M.numbers(claim["text"]) <= M.numbers(words):
            week.tool("carousel-create", "spec_edit", "claim", "attest", claim["id"], "--creator", "--words", words, "--spec", spec)


def renew(week: Week, slot: dict, rows_: list[dict], note: str) -> tuple[list[str], list[str]]:
    """The new words on one post, there and nowhere else: ``(problems, the fields that changed)``."""
    spec = week.post(slot) / "spec.json" if slot.get("specId") else None
    if not spec or not spec.is_file():      # only its topic so far
        for row in rows_:
            holder, key = (slot, "title") if row["field"] == "title" else (slot["why"], "text")
            holder[key] = row["to"]
        return [], [row["field"] for row in rows_]
    by_hand = [f"{sid}: these words are written into the page of the slide. Put «{flat(r['to'])}» for «{flat(r['from'])}» in free/{sid}.html, then node D/merge-free.mjs, "
               "then this command once more" for r in rows_ for sid, _, rest in [r["field"].partition(".")] if rest.startswith("free.")]
    rows_, before = [r for r in rows_ if ".free." not in r["field"]], paths.read_json(spec).get("claims") or []
    _, out, wrong = week.edit(slot, "proof", rows_, "--only") if rows_ else (0, {}, "")
    if wrong:
        return [wrong], []
    if slot["status"] == "exported":
        slot["status"] = "designed"     # its pictures say what it said before
    if not rows_:
        return by_hand, []
    vouch(week, slot, before, note)
    return by_hand + reworded(week, slot, out.get("changed") or []) + lint(week, slot, read=True), out.get("changed") or []


def cmd_fact(week: Week, args) -> tuple[int, dict]:
    """Something the posts say is not so any more: where they say it, what the creator says yes to, and the change in all of these places. A change that does
    not fit stops all of them, and a post that takes none leaves the brand's record as it is: the same again does the rest."""
    record = week.record()
    review = R.Review(week, record) if record else None
    code, out, todo = M.fact(week, args, lambda slot: bool(slot.get("specId")) and review.shown(slot).get("answer") == "ok")
    if not todo:
        return code, out
    slots = [slot for slot, _ in todo["posts"]]
    if slots:
        R.told(week, record, todo["posts"], todo["note"])
    found = side_by_side(lambda one: renew(week, *one, todo["note"]), todo["posts"]) if slots else []
    done = rows(week, [s for s in slots if s.get("specId")], [problems for slot, (problems, _) in zip(slots, found) if slot.get("specId")])
    for slot, (_, changed) in zip(slots, found):
        week.touch(slot)
        for row in done:
            if row["slot"] == slot["id"]:
                row["changed"] = changed
    week.save()
    if todo["brand"] and not any(problems and not changed for problems, changed in found):
        week.after = lambda: M.on_brand(week, todo["brand"])        # brand_io.py takes the brand's lock itself
    return outcome(done, next=next_step(week, week.slots(record["from"], record["to"])) if record else "")


def cmd_find(week: Week, args) -> tuple[int, dict]:
    slot = by_day(week, args.day)
    return 0, dict(shown(week, slot), **({**R.dated(week, slot), **R.ready(week, slot)} if slot["status"] == "exported" else {}),
                   waiting=[shown(week, s) for s in waiting(week) if s is not slot])


# ------------------------------------------------------------------ the posts, made together
def chosen(week: Week, args, statuses: tuple) -> list[dict]:
    """The week's posts at this step, or only the days that were named."""
    record = week.need_record()

    def these(a_week: dict, at: tuple) -> list[dict]:
        return [s for s in week.slots(a_week["from"], a_week["to"]) if s.get("specId") and s["status"] in at
                and (not args.day or P.weekday_code(date.fromisoformat(s["date"])) in args.day)]

    found = these(record, statuses)
    if not found:
        other = next((r["from"] for r in reversed(week.weeks()) if r is not record and these(r, (*UNFINISHED, "exported"))), "")
        raise P.Fail("E_NO_POST", "no post of this week is at this step; week.py open says what comes next"
                     + (f". For the posts of the week that started on {other} add --week {other}" if other else ""), 1)
    return found


def side_by_side(work, slots: list[dict]) -> list:
    with ThreadPoolExecutor(max_workers=len(slots)) as pool:
        return list(pool.map(work, slots))


def rows(week: Week, slots: list[dict], problems: list[list[str]]) -> list[dict]:
    return [{"slot": s["id"], "day": week.day(s["date"]), "post": str(week.post(s)), "problems": p} for s, p in zip(slots, problems)]


def said(results, *levels: str) -> list[str]:
    """The findings of a check that still count, one line each."""
    return [f"{r.get('slide') or 'post'} {r.get('rule') or r.get('gate')}: {(r.get('msg') or {}).get('en') or ''}"
            for r in results or [] if r.get("sev") in levels and not r.get("overridden")]


def outcome(posts: list[dict], **more) -> tuple[int, dict]:
    """Exit 1 while any post lacks something. A post that lacks nothing says nothing."""
    for row in posts:
        if not row["problems"]:
            row.pop("problems")
    return int(any("problems" in row for row in posts)), dict(posts=posts, **{k: v for k, v in more.items() if v})


def start_over(week: Week, slot: dict) -> bool:
    """The words have other slides now, and what was done on the first ones does not fit them. Until somebody saw the post nothing on it is the
    creator's but a photo: it is made anew. What an earlier start left behind keeps its place under a number."""
    spec = week.post(slot) / "spec.json"
    if R.Review.of(week, slot) or any(a.get("tool") != "drawing" for a in paths.read_json(spec).get("assets") or []):
        return False
    kept = spec.with_name("spec.edits.json.bak")
    if kept.exists():
        kept.rename(next(f for f in (spec.with_name(f"spec.edits.{n}.json.bak") for n in range(2, 1000)) if not f.exists()))
    return True


def write_post(week: Week, slot: dict, style: str | None) -> list[str]:
    """One post's words, from script.md and fill.json to its spec, with the headline the creator approved. What is wrong comes back."""
    folder = week.post(slot)
    spec, script, fill = (folder / name for name in ("spec.json", "script.md", "fill.json"))
    absent = [f.name for f in (script, fill) if not f.is_file()]
    if absent:
        return [f"{' and '.join(absent)} not written yet"]
    first = not spec.is_file()
    if first or max(f.stat().st_mtime_ns for f in (script, fill)) > spec.stat().st_mtime_ns:
        shape = ["--architecture", slot["architecture"]] if slot.get("architecture") else []
        for step in (["--script", script, "--out", folder, "--team-mode", "fast", "--lane", LANE, *shape, "--intent", slot["intent"],
                      *(["--style", style] if style else [])], ["--spec", spec, "--fill", fill]):
            code, out, why = week.tool("carousel-create", "script_to_spec", *step, "--brand", week.file)
            if "slide structure" in why and start_over(week, slot):
                code, out, why = week.tool("carousel-create", "script_to_spec", *step, "--discard-edits", "--brand", week.file)
            if not out:
                return [why or f"script_to_spec.py ended with {code}"]
    post = paths.read_json(spec)
    cover = next((s for s in post["slides"] if s.get("type") == "cover"), {})
    if cstext.skeleton(flat(cover.get("headline"))) != cstext.skeleton(flat(slot["title"])):     # a break, a mark or a shadda may differ
        if first:       # writing it again would keep these words where they are
            for file in (spec, spec.with_name("spec.edits.json")):
                file.unlink(missing_ok=True)
        return [f"s01: the creator approved «{flat(slot['title'])}» and the cover says «{flat(cover.get('headline'))}»: "
                "in script.md the headline stands alone, with an empty line before the line under it"]
    if flat(cover["headline"]) != flat(slot["title"]):
        slot["title"] = flat(cover["headline"])
        week.moves[slot["specId"]] = {"title": slot["title"]}
    return keep_hook(week, slot, post)


def keep_hook(week: Week, slot: dict, post: dict) -> list[str]:
    """The headline the creator chose and the two beside it, on the post's own record, and the week whose posts it was chosen with."""
    ref = lambda n, h, title: {"id": f"h{n}", "family": h["family"], "cover": title, **({"templateId": h["hook"]} if h.get("hook") else {})}
    hook = dict(ref(1, slot, flat(slot["title"])), alternates=[ref(n, o, o["title"]) for n, o in enumerate(slot.get("others") or [], 2)])
    of = {"week": week.need_record()["from"]}
    wrong = week.edit(slot, "apply", {"post": {"hook": hook, "ext": of}})[2] if post.get("hook") != hook or not of.items() <= (post.get("ext") or {}).items() else ""
    return [wrong] if wrong else []


def the_look(week: Week, style: str | None) -> list:
    """What compiles the posts: the creator's saved look, one drafted now and kept for the whole week, or nothing for a ready look."""
    ext, sections = week.brand.get("ext") or {}, (week.brand.get("onboarding") or {}).get("sections") or {}
    if style or not ext.get("identity") and (ext.get("styleChoice") not in (None, "", "ask") or sections.get("visual") == "done"):
        return []
    if ext.get("identity"):
        return ["--brand", week.file]
    record = week.need_record()
    first = next(s for s in week.slots(record["from"], record["to"]) if s.get("specId"))
    draft = week.post(first) / "look" / "1.identity.json"
    if not draft.is_file():
        code, _, why = week.tool("carousel-design", "identity", "propose", "--slug", week.slug, "--count", 1, "--out", draft.parent)
        if code:
            raise P.Fail("E_LOOK", "no look could be drafted for this brand: " + (why or f"exit {code}"), 65)
    return ["--file", draft]


def beside(slide: dict, at: str | None) -> str:
    """The words a drawing stands next to: a slide's own, or those of one row or side of it (``items.1``, ``bullets.0``)."""
    part = slide
    for key in at.split(".") if at else ():
        part = part[int(key)] if isinstance(part, list) else part[key]
    return flat(next((part[k] for k in ("title", "headline", "label", "text", "body") if part.get(k)), "") if isinstance(part, dict) else part)


def dress(week: Week, slot: dict, row: dict, look: list, before: str | None) -> str | None:
    """The look on one post. The slide somebody designs by hand is the one the script marked, else one of plain words (the look has only an
    icon for it), else one in the middle; of two that would do, not the place the post before has. Returns that slide."""
    spec = week.post(slot) / "spec.json"
    slides = {s["id"]: s for s in paths.read_json(spec)["slides"]}
    inner = [s for s in slides.values() if s.get("type") not in ("cover", "cta")]
    ids = [s["id"] for s in inner]
    written = {i: (e or {}).get("visual") or {} for i, e in (paths.read_json(spec.with_name("fill.json")).get("edits") or {}).items()}
    marked = [i for i in ids if written.get(i, {}).get("signature")]
    plain = [s["id"] for s in inner if s.get("title") and s.get("body") and not any(s.get(k) for k in ("items", "bullets", "sides", "demo", "number", "media"))]
    photos = [s["id"] for s in inner if (s.get("media") or {}).get("assetId")]
    if photos:      # they came after the slide by hand was made: it stays the one it is, or a photo has its place
        row["signature"] = next((s["id"] for s in inner if (s.get("visual") or {}).get("signature")), None)
    else:
        row["signature"] = (marked or [i for i in plain if i != before and i != ids[0]] or plain[::-1] or [i for i in ids[1:] if i != before] or ids or [None])[0]
    if look and ids:
        code, out, why = week.tool("carousel-design", "identity", "compile", "--spec", spec, *look, *([] if photos else ["--signature", row["signature"]]))
        if code:
            row["problems"].append("the look: " + str(out.get("detail") or out.get("message") or why))
        row["toDraw"] = [p["id"] for p in out.get("pages") or [] if p.get("status") == "needs-design"]
        wanted = {i: (v.get("anchor") or {}).get("icon") for i, v in written.items()}
        row["guessed"], taken = [], {icon: i for i, icon in wanted.items() if icon}      # the icons of the post, each with its first place
        for g in out.get("guessed") or []:
            place = ".".join(filter(None, (g["id"], g.get("at"))))
            again = "" if slides[g["id"]].get("type") == "cover" else taken.setdefault(g["icon"], place)
            row["guessed"].append(f"{place} «{beside(slides[g['id']], g.get('at'))}»: {g['icon']}"
                                  + (f", there is no icon {wanted[g['id']]}" if wanted.get(g["id"]) and not g.get("at") else "")
                                  + (f", as on {again}" if again not in ("", place) else ""))
    else:
        row["toDraw"] = [i for i in ids if i != row["signature"] and i not in photos]
    return row["signature"]


def cmd_build(week: Week, args) -> tuple[int, dict]:
    slots = chosen(week, args, ("angled", "scripted"))
    posts = rows(week, slots, side_by_side(lambda s: write_post(week, s, args.style), slots))
    look, before = the_look(week, args.style), None
    made = [(s, row) for s, row in zip(slots, posts) if not row["problems"]]     # words that were refused have nothing to dress or to check
    for slot, row in made:      # one after the other: each post avoids the shapes of the two before it
        before = dress(week, slot, row, look, before)
    if made:
        checks = side_by_side(lambda s: (*valid(week, s), lint(week, s)), [s for s, _ in made])
        for (slot, row), (stops, fix, words) in zip(made, checks):
            row["problems"] += stops + words
            row["fix"] = fix
            if not row["problems"]:
                week.moves[slot["specId"]] = {"title": slot["title"], "status": "scripted", "live": None}
    for row in posts:
        for key in ("guessed", "fix", "signature"):
            if not row.get(key):
                row.pop(key, None)
    return outcome(posts, look=str(look[1]) if look and look[0] == "--file" else "")


def valid(week: Week, slot: dict) -> tuple[list[str], list[str]]:
    """The post as it is written: what must change before it goes on, and what is worth a change."""
    code, out, why = week.tool("carousel-create", "validate", "spec", week.post(slot) / "spec.json", "--checkpoint", "design", "--lint", "--brand", week.file)
    found = (out.get("qa") or {}).get("results")
    stops = [f"{e.get('path', '')} {e.get('message', '')}".strip() for e in (out.get("errors") or []) + (out.get("structure") or [])]
    return stops + (said(found, "BLOCK") or ([] if out else [why or f"validate.py ended with {code}"])), said(found, "FIX")


def lint(week: Week, slot: dict, read: bool = False) -> list[str]:
    """Spelling, punctuation and direction, before anybody reads the words or draws them. A rule that is not sure() leaves the word to the editor.
    Once they have ``read`` it, it needs other words: the last check of a finished post stops at it."""
    found = []
    for name, more in (("ortho_lint", ("--brand", week.file)), ("bidi_lint", ())):
        code, out, why = week.tool("arabic-proofread", name, "--spec", week.post(slot) / "spec.json", *more)
        rows_ = [f"{i.get('slide') or 'caption'}.{i.get('el')}: «{i.get('original')}» → «{i.get('fix')}» ({i.get('rule')})" + ("" if sure(i) else "; if it is right as it is, say it in other words")
                 for i in out.get("issues") or [] if i.get("sev") in ("BLOCK", "FIX") and (read or sure(i))]
        found += rows_ or ([why or f"{name}.py ended with {code}"] if code and not out else [])
    return found


# ---- the briefs: whoever does a pass gets one file with everything it needs
ROLES = {"editor": "cs-arabic-editor", "art": "cs-art-director"}
UNREAD = "nobody has proofread these words yet: week.py brief editor, then week.py words"


def copy_page(week: Week, slots: list[dict]) -> str:
    """Every word a reader of these posts meets, under the name of its field: no pictures, no design, no reasons, and no headline that was not chosen."""
    read, out = side_by_side(lambda s: week.tool("carousel-create", "spec_edit", "proof", "--spec", week.post(s) / "spec.json"), slots), []
    for slot, (code, found, why) in zip(slots, read):
        if code > 2:
            raise P.Fail("E_SCHEMA", f"{slot['id']}: {why}", 65)
        out.append(f"\n# {slot['id']} ({week.day(slot['date'])})\n")
        out += [f"{r['field']}: " + " / ".join(" ".join(part.split()) for part in r["text"].splitlines() if part.strip()) for r in found.get("fields") or []]
    return "\n".join(out).lstrip() + "\n"


def editor_brief(week: Week, slots: list[dict], folder: Path) -> str:
    locale, voice = week.brand.get("locale") or {}, week.brand.get("voice") or {}
    dialect, proof = locale.get("dialect") or "eg", SKILLS / "arabic-proofread" / "data" / "rules"
    allowed = "، ".join(voice.get("allow") or []) or "none"
    return "\n".join([
        f"Pass: review. {len(slots)} posts of one week, read together, as a follower reads them.",
        f"Copy file: {folder / 'copy.md'}",
        f"Answer file: {folder / 'words.json'}",
        f"Dialect: {dialect}. Digits: {week.digits}. Allowed words: {allowed}." + (f" Strength: {voice['dialectStrength']}." if voice.get("dialectStrength") else ""),
        f"Dialect file: {SKILLS / 'carousel-create' / 'references' / 'dialects' / (dialect + '.md')}",
        f"Spelling rules file: {proof / 'ortho.json'}",
        f"Copy rules file: {proof / 'copy.json'}",
        "Both lints ran on every post and are clean. Do not run them again.",
        "The creator approved every s01.headline: correct a mistake in one, never its words. The same opening, joke or closing line in two posts is a finding.",
        "May write: the answer file and nothing else, with Bash. Pen holder: the main session, which sets your corrections. The answer is JSON, an entry for every post:",
        '{"posts": {"' + slots[0]["id"] + '": {"verdict": "PASS", "fixes": [{"field": "s03.body", "from": "the line in the copy file", "to": "the whole line corrected", "why": "…"}]}}}',
        '" / " is a line break and ==word== a highlighted word: keep both. "from" and "to" are the whole line after the field\'s name. Leave "to" out only when the '
        "writer has to find new words. VETO: the post cannot go out even with your corrections.",
        "Then reply with one line, no card: how many posts passed, and how many corrections."])


def reworded(week: Week, slot: dict, changed: list[str]) -> list[str]:
    """Some words of a post are new: its day is called what the cover says now. Returns what stops it, and each figure nobody answers for any more."""
    left = []
    if "s01.headline" in changed:
        post = paths.read_json(week.post(slot) / "spec.json")
        slot["title"] = flat(next(s for s in post["slides"] if s.get("type") == "cover")["headline"])
        left = keep_hook(week, slot, post)
    stops, worth = valid(week, slot)
    return left + stops + [row + " Its source again: spec_edit.py claim list, then claim source" for row in worth if " SRC1." in row]


def correct(week: Week, slot: dict, answer) -> tuple[list[str], list[str]]:
    """The editor's answer on one post: ``(problems, the fields that changed)``. PASS is written only when nothing is left open."""
    if not isinstance(answer, dict) or answer.get("verdict") not in ("PASS", "VETO"):
        return ["no verdict from the editor"], []
    fixes = [f for f in answer.get("fixes") or [] if isinstance(f, dict)]
    ready = [f for f in fixes if flat(f.get("to"))]
    for f in ready:
        if f.get("field") == "s01.headline" and cstext.similarity(f.get("from"), f["to"]) < 0.7:
            return [f"s01.headline: the creator approved «{flat(slot['title'])}»; a correction may not say something else"], []
    left = [f"{f.get('field')}: {f.get('why') or 'needs other words'}" for f in fixes if f not in ready]
    if answer["verdict"] == "VETO" and not fixes:
        left = ["VETO from the editor, and no line named"]
    changed = []
    if ready:
        _, out, wrong = week.edit(slot, "proof", ready)
        if wrong:
            return [wrong, *left], []
        changed = out.get("changed") or []
    if changed:
        slot["status"] = "scripted"     # pictures made before this show the old words
        left += reworded(week, slot, changed)
    left += lint(week, slot, read=True)
    if not left:
        said_ = f"PASS: read every word, corrected {len(ready)}" if week.lang == "en" else f"PASS: قرأ كل الكلمات وصحّح {len(ready)}"
        code, _, why = week.tool("carousel-create", "spec_edit", "log", "editor", said_, "--spec", week.post(slot) / "spec.json", "--brand", week.file)
        left += [why or f"spec_edit.py ended with {code}"] if code > 2 else []
    return left, changed


def cmd_words(week: Week, args) -> tuple[int, dict]:
    slots, data = chosen(week, args, MADE), P.read_json_file(args.file, "the editor's answer")
    answers = data.get("posts") if isinstance(data, dict) else None
    if not isinstance(answers, dict) or not set(answers) <= {s["id"] for s in slots}:
        raise P.Fail("E_SCHEMA", 'the answer is {"posts": {"' + slots[0]["id"] + '": {"verdict": "PASS", "fixes": []}}}, with the posts of this week', 65)
    slots = [s for s in slots if s["id"] in answers or "editor" not in team_log(paths.read_json(week.post(s) / "spec.json"))]     # a brief for one day leaves out what was read
    found = side_by_side(lambda s: correct(week, s, answers.get(s["id"])), slots)
    posts = rows(week, slots, [problems for problems, _ in found])
    for slot, row, (_, changed) in zip(slots, posts, found):
        if changed:
            row["changed"] = changed
            week.touch(slot)
    week.save()
    record = week.need_record()
    return outcome(posts, next=next_step(week, week.slots(record["from"], record["to"])))


def team_log(spec: dict) -> dict:
    return {r.get("k"): r.get("t") for r in (spec.get("ext") or {}).get("teamLog") or [] if isinstance(r, dict)}


def compact(found: dict, *without: str) -> str:
    return json.dumps({k: v for k, v in found.items() if k not in ("ok", "needed", "post", *without)}, ensure_ascii=False)


def art_brief(week: Week, slot: dict, draw: dict[str, str], look: list, cover: dict) -> str:
    post, guide = week.post(slot), Path(__file__).resolve().parents[1] / "references" / "week-art.md"
    file, design = post / "spec.json", SKILLS / "carousel-design"
    spec = paths.read_json(file)
    by_hand = [s["id"] for s in spec["slides"] if s.get("type") not in ("cover", "cta") and not s.get("free") and not (s.get("media") or {}).get("assetId")]
    pages = [f"{s['id']}={s['free']['from'].split(':')[0]}" for s in spec["slides"] if (s.get("free") or {}).get("from")]
    thing, others = draw.get(slot["id"]), [v for k, v in draw.items() if k != slot["id"]]
    scenes = side_by_side(lambda sid: week.tool("carousel-design", "draw", "brief", "--spec", file, "--slide", sid)[1], by_hand) if by_hand else []
    return "\n".join([
        f"One post of a week: «{flat(slot['title'])}», {week.day(slot['date'])}. Do all of the guide, in its order.",
        f"Guide file: {guide}",
        f"Drawings guide file: {design / 'references' / 'drawings.md'}",
        f"Free design guide file: {design / 'references' / 'free-design.md'}",
        f"W: {post}", f"F: {file}", f"BFILE: {week.file}",
        f"C: {SKILLS / 'carousel-create' / 'scripts'}", f"D: {design / 'scripts'}",
        f"Cover: draw {thing}." + (f" The other covers of this week draw: {'، '.join(others)}." if others else "") if thing else "Cover: nothing to draw.",
        *([f"Cover brief: {compact(cover, 'headline', 'sub', 'topic', 'drawn')}"] if thing else []),
        "By hand: " + (" ".join(by_hand) or "nothing"),
        *(f"{sid} brief: {compact(scene, 'cover', 'title', 'body', 'use')}" for sid, scene in zip(by_hand, scenes) if scene.get("needed")),
        "Pages of the look: " + (" ".join(pages) or "none"),
        "LOOK: " + (f'{look[0]} "{look[1]}"' if look else "none"),
        "Write only inside W. The words are final:",
        "", copy_page(week, [slot]).rstrip()])


def cmd_brief(week: Week, args) -> tuple[int, dict]:
    slots, problems = [s for s in chosen(week, args, MADE) if (week.post(s) / "spec.json").is_file()], []
    draw, covers = {}, {}
    if args.who == "art":
        given = {day: thing for day, thing in args.draw or []}
        unread = [s for s in slots if "editor" not in team_log(paths.read_json(week.post(s) / "spec.json"))]
        if unread:
            return 1, {"problems": [{"slot": s["id"], "problem": UNREAD} for s in unread]}
        briefs = side_by_side(lambda s: week.tool("carousel-design", "draw", "brief", "--spec", week.post(s) / "spec.json")[1], slots)
        for slot, brief in zip(slots, briefs):
            covers[slot["id"]] = brief
            thing = given.get(P.weekday_code(date.fromisoformat(slot["date"])))
            if not brief.get("needed"):
                continue
            if not thing:
                problems.append({"slot": slot["id"], "problem": f"name one thing to draw on the cover of «{flat(slot['title'])}»: --draw DAY=THING"})
            elif any(cstext.similarity(thing, other) >= 0.7 for other in draw.values()):
                problems.append({"slot": slot["id"], "problem": f"another cover of this week already draws «{thing}»: choose another thing"})
            else:
                draw[slot["id"]] = thing
    if problems:
        return 1, {"problems": problems}
    look = the_look(week, None) if args.who == "art" else []
    folder = week.folder(week.need_record())
    # One agent for one state of the post: a brief written again before anything changed is still that agent's.
    pages = [copy_page(week, [s]) for s in slots] if args.who == "editor" else []
    about = [hashlib.sha256(p.encode("utf-8")).hexdigest()[:12] for p in pages] or [f"rev {paths.read_json(week.post(s) / 'spec.json').get('rev')}" for s in slots]
    blocks, alone, refused = [], [], []
    for slot, key in zip(slots, about):
        code, text = on_budget(week, slot, ["dispatch", ROLES[args.who], "--about", key])
        alone.append(bool(code) and "ceiling" in text)      # no agent more for it: the work is done all the same, by whoever reads this
        if code and not alone[-1]:
            refused.append({"slot": slot["id"], "problem": text})
        blocks.append(on_budget(week, slot, ["brief"])[1] if alone[-1] else text.partition("---\n")[2])
    if refused:
        return 1, {"problems": refused}
    if args.who == "editor":
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "copy.md").write_text("\n".join(pages), encoding="utf-8", newline="\n")
        files = [(None, folder / "editor-brief.md", blocks[0], all(alone), editor_brief(week, slots, folder))]
    else:
        files = [(slot, week.post(slot) / "art-brief.md", block, by_you, art_brief(week, slot, draw, look, covers[slot["id"]]))
                 for slot, block, by_you in zip(slots, blocks, alone)]
    briefs = []
    for slot, file, block, by_you, text in files:
        file.write_text(block.strip() + "\n\n" + text + "\n", encoding="utf-8", newline="\n")
        briefs.append({**({"slot": slot["id"], "day": week.day(slot["date"])} if slot else {}), "file": str(file), **(
            {"yours": "there is no agent left for this one: read the file and do all of it yourself"} if by_you else
            {"agent": ROLES[args.who], "prompt": f"Read {file} and do what it says."})})
    return 0, {"briefs": briefs}


def refit(week: Week, slots: list[dict]) -> list[list[str]]:
    """The words of a post changed after the look was put on it: a point more, another figure, a slide more. Its pages that no longer hold them are made
    again, with the ones the creator wrote a note about; the rest of the post stays as it is. Its record says what its cover says now."""
    inner = {s["id"]: [x for x in paths.read_json(week.post(s) / "spec.json")["slides"] if x.get("type") != "cover"] for s in slots}
    pages = {name: [x["id"] for x in slides if (x.get("free") or {}).get("from")] for name, slides in inner.items()}
    look = the_look(week, None) if any(pages.values()) else []
    review = R.Review(week, week.need_record())

    def one(slot: dict) -> list[str]:
        spec = paths.read_json(week.post(slot) / "spec.json")
        headline = " ".join(str(next((s.get("headline") for s in spec["slides"] if s.get("type") == "cover"), None) or "").split())
        if headline and spec.get("hook") and spec["hook"].get("cover") != flat(headline):
            wrong = week.edit(slot, "apply", {"post": {"hook": {"text": headline, "cover": flat(headline)}}})[2]
            if wrong:
                return [wrong]
        if not look or not pages[slot["id"]]:
            return []
        shown = review.shown(slot)
        notes, known = shown.get("notes") or {}, [row[0] for row in shown.get("slides") or []]
        added = [x["id"] for x in inner[slot["id"]] if known and x["id"] not in known and not x.get("free")]
        code, out, why = week.tool("carousel-design", "identity", "compile", "--spec", week.post(slot) / "spec.json", *look, "--refit",
                                   *(i for i in pages[slot["id"]] if i in notes), *added)
        if code:
            return ["the look: " + str(out.get("detail") or out.get("message") or why)]
        return [f"{p['id']}: no page of the look holds these words. Shorten them, or design the slide by hand" for p in out.get("pages") or [] if p.get("status") == "needs-design"]

    return side_by_side(one, slots) if slots else []


def findings(post: Path) -> list | None:
    """What the last export found, or None without one."""
    report = post / "kit" / "qa-report.json"
    return (paths.read_json(report).get("results") or []) if report.is_file() else None


def export_one(week: Week, slot: dict, seconds: int) -> dict:
    post = week.post(slot)
    code, out, why = week.tool("carousel-design", "publish_kit", "export", "--post", post, "--brand", week.file, "--contact-sheet", "--timeout", seconds)
    if not out.get("state"):
        return {"state": "failed", "problems": [why or f"publish_kit.py ended with {code}"], "again": code not in (64, 65, 66)}
    found = findings(post)
    blocked = said(found, "BLOCK") or ([r["message"] for r in out.get("reasons") or []] or [out["state"]] if out["state"] in ("red", "stale", "missing") else [])
    fixes = [] if R.agreed(week, slot) else said(found, "FIX")
    return {"state": "block" if blocked else "fix" if fixes else "ready", "problems": blocked + fixes}


def cmd_export(week: Week, args) -> tuple[int, dict]:
    slots = chosen(week, args, MADE)
    lost = refit(week, slots)
    results = side_by_side(lambda s: export_one(week, s, EXPORT_SECONDS), slots)
    for n, slot in enumerate(slots):
        if results[n].pop("again", False):      # alone this time: the first try shared the computer
            results[n] = export_one(week, slot, EXPORT_SECONDS * 3)
            results[n].pop("again", None)
        week.moves[slot["specId"]] = {"status": "designed" if results[n]["state"] in ("ready", "fix") else "scripted", "live": None}
    return outcome([dict(row, state=r["state"]) for row, r in zip(rows(week, slots, [why + r["problems"] for why, r in zip(lost, results)]), results)])


def flaws(found: list, notes: list[str], lang: str) -> list[str]:
    """A plain sentence for each slide and rule that an export would rather have otherwise, in the order of its report, as the last check wants them: those
    that are there already when they fit, else the rule's own words."""
    rows: dict = {}
    for r in found:
        if r.get("sev") == "FIX" and not r.get("overridden"):
            rows.setdefault((r.get("slide") or "", r.get("rule")), r)
    at = [int(slide[1:]) if re.fullmatch(r"s\d+", slide) else 0 for slide, _ in rows]
    if len(notes) == len(rows) and all(not n or n in map(int, re.findall(r"\d+", note)) for n, note in zip(at, notes)):
        return notes
    text = lambda r: re.sub(r"\s+(?:(?:في|at|in)\s+)?\(?s\d\d(?:[\w-]|\.(?=\w))*\)?", "", r["msg"][lang])       # without the part's own name
    return [((f"Slide {n}: " if lang == "en" else f"سلايد {n}: ") if n else "") + text(r)[:140] for n, r in zip(at, rows.values())]


def sign_log(week: Week, slot: dict) -> list[str]:
    """The three lines the Studio shows about how this post was made: the topic the creator approved, the proofread, and what was drawn. A note about a
    flaw goes once the export finds none, and comes by itself for one that they saw and approved."""
    spec = paths.read_json(week.post(slot) / "spec.json")
    log, en = team_log(spec), week.lang == "en"
    if "editor" not in log:
        return [UNREAD]
    cover = next((s for s in spec["slides"] if s.get("type") == "cover"), {})
    drawn = next((a.get("alt") for a in spec.get("assets") or [] if a["id"] == (cover.get("media") or {}).get("assetId")), None)
    by_hand = [str(n) for n, s in enumerate(spec["slides"], 1) if (s.get("free") or {}).get("html") and not s["free"].get("from")]
    parts = [("Cover: " if en else "الغلاف: ") + flat(drawn)] if drawn else []
    parts += [("designed for this post: slide " if en else "تصميم خاص: شريحة ") + ("، ", ", ")[en].join(by_hand)] if by_hand else []
    want = {"director": ("Topic approved: “%s”" if en else "موضوع وافق عليه صاحب الحساب: «%s»") % flat(slot["title"]), "editor": log["editor"],
            "design": ("، ", ", ")[en].join(parts) or ("The brand's look" if en else "شكل البراند")}
    want = [{"k": k, "t": t[:160]} for k, t in want.items()]
    ext, found = spec.get("ext") or {}, findings(week.post(slot))
    have = notes = ext.get("openNotes") or []
    if found is not None and (R.agreed(week, slot) or not said(found, "FIX")):
        notes = flaws(found, have, week.lang)
    change = {**({"teamLog": want} if ext.get("teamLog") != want else {}), **({"openNotes": notes} if notes != have else {})}
    wrong = week.edit(slot, "apply", {"post": {"ext": change}})[2] if change else ""
    return [wrong] if wrong else []


SEALED = re.compile(r"([\w-]+\.png):([0-9a-f]{12})")


def unseen(post: Path) -> list[str] | None:
    """The pictures made since the review opened them, by the hashes in its own list. None while there is no such list."""
    review = post / "review-one.md"
    seen = dict(SEALED.findall(review.read_text(encoding="utf-8-sig"))) if review.is_file() else {}
    return [p.name for p in sorted((post / "kit" / "3x4").glob("*.png")) if seen.get(p.name) != hashlib.sha256(p.read_bytes()).hexdigest()[:12]] if seen else None


def described(week: Week, slot: dict, kit) -> list[str]:
    """The pictures of an export: each one opened, and its description set."""
    post = week.post(slot)
    words, manifest, new = post / "alt.json", post / "kit" / "kit-manifest.json", unseen(post)
    if new:
        listed = (post / "review-one.md").read_text(encoding="utf-8-sig")
        more = [name for name in new if name not in listed]
        return [f"{', '.join(new)} changed: open each one, correct its words in alt.json, " + (f"add {', '.join(more)} to its «فتحت:» line, " if more else "")
                + "then board_check.py --seal review-one.md"]
    state, why = kit("status")[1], ""
    fresh = new == [] or not manifest.is_file() or words.is_file() and words.stat().st_mtime_ns >= manifest.stat().st_mtime_ns
    if state.get("state") == "pending" and words.is_file() and fresh:
        why = kit("alt", "--file", words)[2]
        state = kit("status")[1]
    if state.get("state") == "pending":
        return [f"alt.json: describe the new pictures of {', '.join(state.get('needsAlt') or ['every slide'])}. {why}".strip()]
    return []


def finish(week: Week, slot: dict, live: bool) -> list[str]:
    """Everything one post needs before it is shown: its descriptions, the last check, and the card the creator will say yes to. A post that the
    page draws has no pictures to describe and no card: its creator exports it from its own Studio page. An export would have checked its words
    and its shape once more, so that is done here."""
    post = week.post(slot)
    spec = post / "spec.json"
    kit = lambda *step: week.tool("carousel-design", "publish_kit", *step, "--post", post, "--brand", week.file)
    found = (valid(week, slot)[0] if live else described(week, slot, kit)) or sign_log(week, slot)
    if found:
        return found
    code, out, why = week.tool("carousel-create", "board_check", "--stage", LANE, "--spec", spec, "--brand", week.file, *(["--no-export"] if live else []))
    found = [f"{f['where']}: {f['message']}" for f in out.get("findings") or []] or ([] if not code else [why or f"board_check.py ended with {code}"])
    if found:
        return found
    steps = (lambda: week.tool("carousel-create", "spec_edit", "claim", "present", "--spec", spec), lambda: kit("handoff"), lambda: kit("card", "--for-approval"))
    for n, run in enumerate(steps[:1] if live else steps):
        code, out, why = run()
        if code and (n or code > 1 or not out):     # spec_edit.py ends with 1 for a post it saved with a flaw, and the check above let that one pass
            return [r["message"] for r in out.get("refusals") or []] or [why or f"exit {code}"]
    return []


def cover_picture(week: Week, slot: dict) -> tuple[str, dict]:
    """What the cover shows, and the creator's own cover picture if the look has one."""
    spec = paths.read_json(week.post(slot) / "spec.json")
    cover = next((s for s in spec["slides"] if s.get("type") == "cover"), {})
    own = ((spec.get("style") or {}).get("identity") or {}).get("cover") or {}
    icon = ((cover.get("visual") or {}).get("anchor") or {}).get("icon")
    return (cover.get("media") or {}).get("assetId") or own.get("photo") or (f"icon {icon}" if icon else ""), own


def cmd_check(week: Week, args) -> tuple[int, dict]:
    slots = chosen(week, args, MADE)
    live = {s["id"]: args.host != "code" if args.host else bool(s.get("live")) for s in slots}
    drawn = [s for s in slots if live[s["id"]]]     # no export comes before this check
    lost = dict(zip([s["id"] for s in drawn], refit(week, drawn)))
    posts, notes = rows(week, slots, side_by_side(lambda s: lost.get(s["id"]) or finish(week, s, live[s["id"]]), slots)), []
    record = week.need_record()
    row_of = {row["slot"]: row for row in posts}
    whole = [s for s in week.slots(record["from"], record["to"]) if s["status"] in (*MADE, "posted")]
    for a, b in zip(whole, whole[1:]):
        (shown_a, _), (shown_b, own) = cover_picture(week, a), cover_picture(week, b)
        if shown_a and shown_a == shown_b and own.get("photoKind") != "person":
            text = f"the cover shows the same picture as {a['date']}, the post before it"
            if shown_b == own.get("photo"):
                notes.append(f"{b['id']}: {text}")      # the creator's own picture: a drawing would be better, but it is theirs
            elif b["id"] in row_of:
                row_of[b["id"]]["problems"].append(text)
    for slot, row in zip(slots, posts):
        cover = next((s for s in paths.read_json(week.post(slot) / "spec.json")["slides"] if s.get("type") == "cover"), {})
        week.moves[slot["specId"]] = {"status": "exported" if not row["problems"] else "scripted" if slot["status"] == "scripted" else "designed",
                                      "live": live[slot["id"]] or None, "title": flat(cover.get("headline")) or slot["title"]}      # a note may have changed it
    return outcome(posts, notes=notes)


def on_budget(week: Week, slot: dict, words: list[str]) -> tuple[int, str]:
    """team_budget.py on one post's own record."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        code = sibling("carousel-create", "team_budget").main(["--post", str(week.post(slot)), "--lane", LANE, *words])
    return code, out.getvalue().strip()


def cmd_budget(week: Week, args) -> tuple[int, dict]:
    slots = chosen(week, args, (*UNFINISHED, "exported"))
    done = [(slot["id"], *on_budget(week, slot, args.words)) for slot in slots]
    refused = [{"slot": name, "problem": text} for name, code, text in done if code]
    return (1, {"problems": refused}) if refused else (0, {"said": done[0][2]})


def cmd_page(week: Week, args) -> tuple[int, dict]:
    record = week.need_record()
    if args.link:
        review = R.Review(week, record)
        review.link = args.link
        review.save()
        return 0, {"link": args.link}
    every = [s for s in week.slots(record["from"], record["to"]) if s.get("specId")]
    ready = [s for s in every if s["status"] == "exported"]
    if not ready:
        raise P.Fail("E_NO_POST", "no post of this week is ready to show; run week.py check first", 1)
    return R.page(week, record, ready, [s for s in every if s["status"] in UNFINISHED], args.standalone)


def cmd_reply(week: Week, args) -> tuple[int, dict]:
    on_page = R.week_of(args.file)
    if any(r["from"] == on_page for r in week.weeks()):
        args.week = week.only = on_page     # the page they answered says which week it showed
    record = week.need_record()
    return R.reply(week, record, week.slots(record["from"], record["to"]), args.file, args.data)


def cmd_mark(week: Week, args) -> tuple[int, dict]:
    slot = pick(week, args)
    if not slot.get("specId"):
        raise P.Fail("E_NOT_APPROVED", f"{slot['id']} was not approved yet; run week.py ok after the creator's yes", 1)
    slot["status"] = args.status
    if args.studio_url:
        slot["studioUrl"] = args.studio_url
    week.touch(slot)
    week.save()
    out, left = shown(week, slot), waiting(week)
    if args.status == "posted":
        out["say"] = R.after_posting(week, slot, left, not week.standing())
        week.after = lambda: R.draw_waiting(week, slot, left)
    return 0, dict(out, waiting=[shown(week, s) for s in left])


# ------------------------------------------------------------------ CLI
def weekdays(value: str) -> list[str]:
    days = [d.strip().lower() for d in value.split(",") if d.strip()]
    if not days or not set(days) <= set(DAYS):
        raise argparse.ArgumentTypeError("a comma list of " + ", ".join(DAYS))
    return days


def drawing(value: str) -> tuple[str, str]:
    day, _, thing = value.partition("=")
    if day.strip().lower() not in DAYS or not flat(thing):
        raise argparse.ArgumentTypeError("DAY=THING, for example sun=a kettle")
    return day.strip().lower(), flat(thing)


def parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--brand", type=Path, required=True, metavar="FILE", help="the brand's brand.json")
    common.add_argument("--today", metavar="YYYY-MM-DD", help="the day to count from (default: today where the brand is)")
    common.add_argument("--format", choices=("json", "text"), default="text")
    root = P.Parser(prog="week.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = root.add_subparsers(dest="cmd", required=True, parser_class=P.Parser)
    o = commands.add_parser("open", parents=[common], help="the week, what there is to write about, and the next step")
    size = o.add_mutually_exclusive_group()
    size.add_argument("--posts", type=int, choices=range(1, 8), metavar="N", help="how many posts this week, 1 to 7")
    size.add_argument("--days", type=weekdays, help="the weekdays the creator named, e.g. sun,tue,thu")
    first = o.add_mutually_exclusive_group()
    first.add_argument("--from", dest="start", metavar="YYYY-MM-DD", help="first day (default: tomorrow, or the unfinished week)")
    first.add_argument("--next", action="store_true", help="a new week after the last post that is made, while this one waits for its word")
    o.set_defaults(run=cmd_open)
    of = argparse.ArgumentParser(add_help=False)
    of.add_argument("--week", metavar="YYYY-MM-DD", help="the first day of an older week whose posts still wait (default: the newest week)")
    t = commands.add_parser("topics", parents=[common, of], help="set the topics and print the list for the creator")
    t.add_argument("--file", type=Path, required=True, help="the topics (see above)")
    t.set_defaults(run=cmd_topics)
    commands.add_parser("ok", parents=[common, of], help="the creator approved the topics").set_defaults(run=cmd_ok)
    some = argparse.ArgumentParser(add_help=False, parents=[of])
    some.add_argument("--day", type=weekdays, help="only these weekdays, e.g. sun,tue (default: the whole week)")
    b = commands.add_parser("build", parents=[common, some], help="script.md and fill.json of every post become posts in the creator's look")
    b.add_argument("--style", help="a ready look the creator named for this week, e.g. notebook")
    b.set_defaults(run=cmd_build, long=True)
    r = commands.add_parser("brief", parents=[common, some], help="one file per helper with everything it needs")
    r.add_argument("who", choices=tuple(ROLES), help="editor: one page with the week's words; art: one brief per post")
    r.add_argument("--draw", type=drawing, action="append", metavar="DAY=THING", help="art: the one thing a cover shows, e.g. \"sun=a kettle\"; all different")
    r.set_defaults(run=cmd_brief)
    w = commands.add_parser("words", parents=[common, some], help="set the editor's corrections on every post")
    w.add_argument("--file", type=Path, required=True, help='{"posts": {"w5-1": {"verdict": "PASS", "fixes": [{"field", "from", "to", "why"}]}}}')
    w.set_defaults(run=cmd_words)
    commands.add_parser("export", parents=[common, some], help="the pictures of the posts, side by side").set_defaults(run=cmd_export, long=True)
    c = commands.add_parser("check", parents=[common, some], help="is each post ready to send")
    c.add_argument("--host", choices=("code", "app", "cowork"), help="where this runs: app and cowork have no browser to export with (default: as last time)")
    c.set_defaults(run=cmd_check, long=True)
    g = commands.add_parser("page", parents=[common, of], help="the page the creator reviews the week on")
    g.add_argument("--standalone", action="store_true", help="a whole HTML file, for a browser on this computer")
    g.add_argument("--link", metavar="URL", help="only keep the address the page was published at, for the next round")
    g.set_defaults(run=cmd_page, long=True)
    a = commands.add_parser("reply", parents=[common, of], help="record what the creator answered")
    a.add_argument("--file", type=Path, required=True, help="the text they pasted, or " + R.FORM.replace("%", "%%"))
    a.add_argument("--data", type=Path, metavar="FILE", help="the page's own data, for posts that were changed on the page itself: its documents, one JSON object on each line")
    a.set_defaults(run=cmd_reply, long=True)
    u = commands.add_parser("budget", parents=[common, some], help="one team_budget.py command on every open post")
    u.add_argument("words", nargs="+", help="its command, e.g. dispatch cs-arabic-editor")
    u.set_defaults(run=cmd_budget)
    m = commands.add_parser("mark", parents=[common, of], help="move one post along")
    which = m.add_mutually_exclusive_group(required=True)
    which.add_argument("--slot", help="its id, e.g. w5-1")
    which.add_argument("--day", choices=DAYS, help="its weekday")
    m.add_argument("--status", required=True, choices=P.STATUSES[1:])
    m.add_argument("--studio-url", dest="studio_url", help="the link of its Studio page")
    m.set_defaults(run=cmd_mark)
    q = commands.add_parser("asked", parents=[common], help="the messages people sent the creator: numbered, then counted by question")
    q.add_argument("--messages", type=Path, required=True, metavar="FILE", help="one message a line, a chat copied or exported from WhatsApp, or a JSON list")
    q.add_argument("--mine", metavar="NAME", help="the creator's own name in that chat: what they wrote is left out")
    q.add_argument("--file", type=Path, help="the questions those messages come to (see above): prints the list for the creator")
    q.add_argument("--keep", action="store_true", help="after their yes: the questions without a post are the first to write about")
    q.set_defaults(run=M.asked)
    h = commands.add_parser("shoot", parents=[common, some], help="what to photograph for the week: the slides that take a photo, then the list")
    h.add_argument("--file", type=Path, help="the photos and their places (see above): prints the list for the creator")
    h.set_defaults(run=lambda week, args: M.shoot(week, chosen(week, args, (*UNFINISHED, "exported")), args))
    x = commands.add_parser("fact", parents=[common, of], help="something changed that the posts say: where they say it, then the change in all of them")
    x.add_argument("--was", action="append", metavar="WORDS", help="what they say now, once for each way to say it: 35, and again in words")
    x.add_argument("--file", type=Path, help="the changes (see above): prints the card for the creator")
    x.add_argument("--yes", action="store_true", help="after their yes: all of the changes are made, or none when one does not fit")
    x.set_defaults(run=cmd_fact)
    f = commands.add_parser("find", parents=[common, of], help="the post of a weekday, and what else waits")
    f.add_argument("--day", choices=DAYS, required=True)
    f.set_defaults(run=cmd_find)
    return root


@contextlib.contextmanager
def held(brand, wait: float = 5.0):
    """The brand's lock, after a short wait for another command that is about to finish."""
    until = time.monotonic() + wait
    with contextlib.ExitStack() as stack:
        while True:
            try:
                stack.enter_context(paths.brand_lock(brand))
                break
            except CSError:
                if time.monotonic() >= until:
                    raise
                time.sleep(0.1)
        yield


def move(week: Week, moves: dict[str, dict]) -> str:
    """What a long command found, written into the plan as it is now. Returns the next step."""
    record = week.need_record()
    slots = week.slots(record["from"], record["to"])
    for slot in slots:
        if slot.get("specId") in moves and slot["status"] != "posted":
            found = {**slot, **moves[slot["specId"]]}
            slot.clear()
            slot.update({k: v for k, v in found.items() if v is not None})
            week.touch(slot)
    week.save()
    return next_step(week, slots)


def main(argv=None) -> int:
    try:
        args = parser().parse_args(argv)
    except SystemExit as exc:
        return int(exc.code or 0)
    try:
        if getattr(args, "long", False):    # minutes of work: the brand is held only while the result is written
            week = Week(args.brand, args.today, args.week)
            code, out = args.run(week, args)
            with held(args.brand):
                out["next"] = move(Week(args.brand, args.today, args.week), week.moves)
        else:
            with held(args.brand):
                week = Week(args.brand, args.today, getattr(args, "week", None))
                code, out = args.run(week, args)
            out.update(week.after())
    except (P.Fail, CSError) as exc:
        code = getattr(exc, "exit_code", None) or {"E_CONFLICT": 75, "E_USAGE": 64}.get(exc.code, 65)
        sys.stderr.write(f"cs-error: {exc.code}: {exc}\n")
        return code
    except OSError as exc:
        sys.stderr.write(f"cs-error: E_WRITE: {exc}\n")
        return 73
    out = dict(ok=code == 0, **out)
    if args.format == "json":
        print(json.dumps(out, ensure_ascii=False, indent=1))
    elif out.get("problems"):
        print("\n".join(f"- {p['slot']}: {p['problem']}" for p in out["problems"]))
    elif out.get("card"):
        print(out["card"])
    else:
        print("\n".join(f"{k}: {json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v}" for k, v in out.items()))
    return code


if __name__ == "__main__":
    sys.exit(usage.run(main))
