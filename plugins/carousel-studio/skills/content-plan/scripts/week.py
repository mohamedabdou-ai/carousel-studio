#!/usr/bin/env python3
"""A week of posts from one message (references/week.md): the days, the topics, the creator's yes, and where a stopped week goes on.

  week.py open   --brand B [--posts N | --days sun,tue] [--from DATE]   the week, what is saved to write about, and the next step
  week.py topics --brand B --file T.json      set the topics and print the list to show the creator (exit 1: what to change first)
  week.py ok     --brand B                    the creator said yes: open one post folder per day
  week.py mark   --brand B (--slot ID | --day sun) --status scripted|designed|exported|posted [--studio-url URL]
  week.py find   --brand B --day sun          the post of that day

T.json is {"slots": {"w5-1": TOPIC, "w5-2": null, "w5-3": "spare"}, "spare": TOPIC}. A TOPIC is {"title", "why" or "idea", "intent",
"architecture", "family", "cta"}: null drops the day, "spare" gives it the spare topic, and a day left out keeps what it has.
"why" is {"source": "audience-faq|user|occasion|news|repurposed|claude", "text"}: the question as the brand keeps it, the creator's own idea,
the occasion's id, or what happened; news also needs "name", "url" and "date" from the page itself. "idea" is an id from the idea bank.

A week is the posting days of the next seven days. It lives in the month plans (plan-YYYY-MM.json), so one across two months sits in both.
Exit codes: 0 ok, 1 something to change, 64 usage, 65 unreadable data, 66 missing file, 73 cannot write, 75 the brand is busy.
"""
from __future__ import annotations

import argparse
import contextlib
import functools
import importlib.util
import io
import json
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _cs import usage  # noqa: E402  first: it also sees a failure to load the rest
from _cs import CSError, paths, text as cstext  # noqa: E402

import plan as P  # noqa: E402  the month planner next to this script

paths.ensure_utf8_stdio()

SKILLS = Path(__file__).resolve().parents[2]
LANE = "one"                    # each post keeps the one-message budget; nothing here raises it
UNFINISHED = ("angled", "scripted", "designed")
NEWS_DAYS = 14                  # older than this is not news for a week that starts tomorrow
DAYS = tuple(P.WEEKDAYS)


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

    def __init__(self, brand_file, today: str | None):
        self.file = Path(brand_file).resolve()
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
        self.posts = home / "posts" / self.slug

    def now(self) -> datetime:
        tz = ((self.brand.get("strategy") or {}).get("bestHours") or {}).get("tz")
        try:
            from zoneinfo import ZoneInfo

            return datetime.now(ZoneInfo(tz)) if tz else datetime.now()
        except Exception:  # noqa: BLE001 - no time-zone data on this computer: its own clock is the next best
            return datetime.now()

    # ---- plans
    def path(self, period: str) -> Path:
        return P.out_path(self.file, self.slug, period, None)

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
        self.touch(slot)

    def save(self) -> None:
        for period in sorted(self.changed):
            P.write_plan(self.path(period), self.plans[period])
        self.changed.clear()

    # ---- the week record: its first and last day and the spare topic, in the plan of its first month
    def record(self) -> dict | None:
        """The newest week this brand opened."""
        near = {iso(self.today + timedelta(days=n))[:7] for n in (-31, 0, 31)}
        found = [plan["ext"]["week"] for period in near if (plan := self.plan(period)) and (plan.get("ext") or {}).get("week")]
        return max(found, key=lambda r: r["from"], default=None)

    def keep(self, start: str, end: str) -> dict:
        plan = self.plan(start[:7])
        record = plan.setdefault("ext", {}).get("week")
        if not record or (record["from"], record["to"]) != (start, end):
            plan["ext"]["week"] = {"from": start, "to": end, **({"spare": record["spare"]} if record and record.get("spare") and record["to"] >= start else {})}
            self.changed.add(start[:7])
        return plan["ext"]["week"]

    def standing(self) -> dict | None:
        """The week that was approved and is not finished: it goes on until its last day."""
        record = self.record()
        if record and record["to"] >= iso(self.today) and any(s["status"] in UNFINISHED for s in self.slots(record["from"], record["to"])):
            return record
        return None

    def need_record(self) -> dict:
        record = self.record()
        if not record:
            raise P.Fail("E_NO_WEEK", "no week is open; run week.py open first", 1)
        return record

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
    def recent(self) -> list[tuple[str, str]]:
        """The covers of the last month's posts on this computer, newest first: (post, headline)."""
        since, found = iso(self.today - timedelta(days=30)).replace("-", ""), []
        for folder in sorted(self.posts.glob("post-*"), reverse=True):
            stamp = folder.name[5:13]
            if stamp.isdigit() and stamp >= since and (folder / "spec.json").is_file():
                with contextlib.suppress(OSError, ValueError, AttributeError):
                    cover = next((s for s in paths.read_json(folder / "spec.json").get("slides") or [] if s.get("type") == "cover"), {})
                    if flat(cover.get("headline")):
                        found.append((folder.name, flat(cover["headline"])))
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
        return [words["plan" if source == "user" else "claude"]]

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
    """A topic that was proposed for a day now gone, and never approved: the creator's own idea goes back to the bank."""
    first = date.fromisoformat(start)
    for slot in week.slots(iso(first - timedelta(days=14)), iso(first - timedelta(days=1))):
        if slot["status"] == "idea" and slot.get("why"):
            give_back(week, slot["why"], month=start[:7])
            for key in ("why", "title"):
                slot.pop(key, None)
            week.touch(slot)


def next_step(week: Week, slots: list[dict]) -> str:
    if not slots or any(not week.has_topic(s) for s in slots):
        return "topics"
    for status, step in (("idea", "approval"), ("angled", "write"), ("scripted", "build"), ("designed", "finish")):
        if any(s["status"] == status for s in slots):
            return step
    return "publish"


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
            "recent": [title for _, title in week.recent][:20]}


def shown(week: Week, slot: dict) -> dict:
    keys = {"ctaKind": "cta", "occasionId": "occasion", "pillarId": "pillar"}
    row = {"slot": slot["id"], "date": slot["date"], "day": week.day(slot["date"])}
    row.update({keys.get(k, k): slot[k] for k in ("time", "status", "title", "why", "intent", "architecture", "family", "ctaKind", "occasionId",
                                                  "pillarId", "pack", "note", "studioUrl") if slot.get(k)})
    if week.occasion_title(slot):
        row.pop("title", None)
    if week.post(slot):
        row["post"] = str(week.post(slot))
    return row


def cmd_open(week: Week, args) -> tuple[int, dict]:
    asked = args.days or (P.DEFAULT_DAYS[args.posts] if args.posts else None)
    record = None if args.start else week.standing()
    if record:
        start, end = record["from"], record["to"]
    else:
        first = P.calendar_module().parse_date(args.start, "from") if args.start else week.today + timedelta(days=1)
        start, end = iso(first), iso(first + timedelta(days=6))
        for period in week.periods(start, end):
            week.plan(period, create=True)
        clear_past(week, start)
        rhythm = (week.brand.get("strategy") or {}).get("postsPerWeek") or 4
        if asked or not week.slots(start, end):
            set_days(week, start, end, asked or P.DEFAULT_DAYS[min(rhythm, 7)])
        record = week.keep(start, end)
    slots = week.slots(start, end)
    week.save()
    step = next_step(week, slots)
    out = {"week": {"from": start, "to": end}, "next": step, "slots": [shown(week, s) for s in slots]}
    if record.get("spare"):
        out["spare"] = record["spare"]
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


def give_back(week: Week, why: dict | None, title: str = "", month: str = "") -> None:
    """The creator's own idea goes back to the bank when its day is dropped or given to another topic."""
    text = flat((why or {}).get("text") or title)
    if not why or why["source"] not in ("user", "claude", "repurposed") or not text or (why["source"] != "user" and not title):
        return
    if any(flat(i["text"]) == text for _, plan in week.every_plan() for i in plan.get("ideaBank", [])):
        return
    plan = week.plan(month)
    numbers = [int(m.group(1)) for i in plan.setdefault("ideaBank", []) if (m := re.match(r"^i([0-9]+)$", i["id"]))]
    plan["ideaBank"].append({"id": f"i{max(numbers, default=0) + 1}", "text": text[:300], "source": why["source"], "createdAt": P.now_iso()})
    week.changed.add(month)


def read_topic(week: Week, entry, start: str, end: str) -> tuple[dict, list[str], object]:
    """One topic checked against what is on record: (fields, what is wrong, the bank idea it uses)."""
    if not isinstance(entry, dict):
        return {}, ["must be a topic, null or \"spare\""], None
    problems, idea = [], None
    title, why = flat(entry.get("title")), entry.get("why")
    most = cover_words()
    if not title:
        problems.append("needs a title: the headline that will be on the cover")
    elif cstext.word_count(title) > most:
        problems.append(f"the title has {cstext.word_count(title)} words and a cover holds {most}")
    if entry.get("idea"):
        idea = find_idea(week, entry["idea"], week.periods(start, end))
        if idea is None:
            problems.append(f"no idea {entry['idea']} in the idea bank")
        else:
            why = why or {"source": idea[2].get("source", "user"), "text": idea[2]["text"]}
    known = {"intent": P.INTENTS, "architecture": tuple(P.FAMILIES_BY_ARCH), "cta": tuple(P.AR["cta"]),
             "family": tuple(sorted({f for row in P.FAMILIES_BY_ARCH.values() for f in row} | {"P5", "P6"}))}
    fields = {}
    for key, allowed in known.items():
        if entry.get(key) is not None:
            fields[key] = entry[key]
            if entry[key] not in allowed:
                problems.append(f"{key} {entry[key]!r} is not one of {', '.join(allowed)}")
    if isinstance(why, dict) and why.get("source") in P.SOURCES:
        why = {k: (flat(v) if k in ("text", "name") else v) for k, v in why.items() if k in ("source", "text", "name", "url", "date") and v}
        problems += check_why(week, why, start, end, fields.get("intent"))
    elif idea or not entry.get("idea"):
        problems.append("needs why.source: one of " + ", ".join(P.SOURCES))
    return dict(fields, title=title, why=why), problems, idea


def check_why(week: Week, why: dict, start: str, end: str, intent) -> list[str]:
    source, about = why["source"], why.get("text") or ""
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


def rotation(slots: list[dict], before: dict | None = None) -> list[tuple[str, str]]:
    """What a week may not do: two neighbours alike, or nothing worth saving."""
    found, row = [], ([before] if before else []) + slots
    for a, b in zip(row, row[1:]):
        for key, name in (("architecture", "architecture"), ("ctaKind", "call to action"), ("family", "hook family")):
            if a.get(key) and a.get(key) == b.get(key):
                found.append((b["id"], f"the same {name} ({a[key]}) as {a['date']}, the post before it"))
        if (a["date"], a.get("time")) == (b["date"], b.get("time")):
            found.append((b["id"], f"two posts at the same time, {b['date']} {b.get('time', '')}"))
    if len(slots) >= 2 and not any(s.get("intent") == "save" and s.get("architecture") in P.LIST_ARCHS for s in slots):
        found.append(("week", "nothing worth saving: give one post the intent save and one of " + ", ".join(P.LIST_ARCHS)))
    return found


def alike(week: Week, topics: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """The same topic twice in the week, or one already posted this month."""
    most = float(platform()["similarity"]["hookReuseMax"])
    found = []
    for n, (name, title) in enumerate(topics):
        twin = next((other for other, text in topics[:n] if cstext.similarity(title, text) >= most), None)
        twin = twin or next((post for post, text in week.recent if cstext.similarity(title, text) >= most), None)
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
    new = []
    for name, entry in data.get("slots", {}).items():
        slot = slots.get(name)
        if not slot:
            problems.append((name, "is not a day of this week; its days are " + ", ".join(slots)))
        elif slot["status"] != "idea":
            problems.append((name, "is already being made; change the post itself"))
        elif entry is None:
            give_back(week, slot.get("why"), month=start[:7])
            week.remove(slot)
        elif entry == "spare" and not record.get("spare"):
            problems.append((name, "there is no spare topic to use"))
        else:
            entry = record.pop("spare") if entry == "spare" else entry
            fields, wrong, idea = read_topic(week, entry, start, end)
            problems += [(name, w) for w in wrong]
            if wrong:
                continue
            if slot.get("why") and slot["why"] != fields["why"]:
                give_back(week, slot["why"], month=start[:7])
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
            use_idea(week, idea)
            if record.get("spare"):
                give_back(week, record["spare"]["why"], month=start[:7])
            record["spare"] = fields
    week.changed.add(start[:7])
    wanting = [s for s in slots if not week.has_topic(s)]
    problems += [(s["id"], f"{s['date']} has no topic yet") for s in wanting if s["id"] not in {n for n, _ in problems}]
    for s in slots:
        if s["id"] in new and s.get("ctaKind") not in fits.get(s["intent"], []):
            problems.append((s["id"], f"the call to action {s.get('ctaKind')} does not fit a {s['intent']} post; use {', '.join(fits[s['intent']])}"))
    if not wanting:
        problems += rotation(slots, last_before(week, start))
        problems += alike(week, [(s["id"], flat(s["title"])) for s in slots if s["status"] == "idea"]
                          + ([("spare", record["spare"]["title"])] if record.get("spare") else []))
    if not slots:
        problems.append(("week", "no day is left; open the week again with --days"))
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
    """The last post made before this week: the first day may not repeat it."""
    a = date.fromisoformat(start)
    made = [s for s in week.slots(iso(a - timedelta(days=7)), iso(a - timedelta(days=1))) if s["status"] != "idea"]
    return made[-1] if made else None


# ------------------------------------------------------------------ yes
def new_post(week: Week, slot: dict) -> Path:
    """The post's own folder, named after the day it goes out, with its budget and clock started."""
    stamp = slot["date"].replace("-", "")
    taken = {s.get("specId") for _, plan in week.every_plan() for s in plan.get("slots", [])}
    name = next(n for i in range(1, 10000) if (n := f"post-{stamp}-{i:04d}") not in taken and not (week.posts / n).exists())
    folder = week.posts / name
    folder.mkdir(parents=True)
    team = sibling("carousel-create", "team_budget")
    for words in (["clock", "start"], ["round", "post"]):
        with contextlib.redirect_stdout(io.StringIO()):
            code = team.main(["--post", str(folder), "--lane", LANE, *words])
        if code:
            raise P.Fail("E_WRITE", f"cannot start the budget of {folder}", 73)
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
        give_back(week, spare["why"], spare["title"], start[:7])
        week.changed.add(start[:7])
    week.save()
    return 0, {"posts": [shown(week, s) for s in slots], "next": next_step(week, slots)}


# ------------------------------------------------------------------ one day
def by_day(week: Week, day: str) -> dict:
    """The post of a weekday: today or the next one, else the one that has just passed. One that waits for its word comes first."""
    near = [s for s in week.slots(iso(week.today - timedelta(days=6)), iso(week.today + timedelta(days=7)))
            if s.get("specId") and P.weekday_code(date.fromisoformat(s["date"])) == day]
    if not near:
        raise P.Fail("E_NO_POST", f"no post on {day}", 1)
    today = iso(week.today)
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
    record = week.record()
    return [shown(week, s) for s in week.slots(record["from"], record["to"]) if s["status"] == "exported"] if record else []


def cmd_find(week: Week, args) -> tuple[int, dict]:
    return 0, dict(shown(week, by_day(week, args.day)), waiting=waiting(week))


def cmd_mark(week: Week, args) -> tuple[int, dict]:
    slot = pick(week, args)
    if not slot.get("specId"):
        raise P.Fail("E_NOT_APPROVED", f"{slot['id']} was not approved yet; run week.py ok after the creator's yes", 1)
    slot["status"] = args.status
    if args.studio_url:
        slot["studioUrl"] = args.studio_url
    week.touch(slot)
    week.save()
    return 0, dict(shown(week, slot), waiting=waiting(week))


# ------------------------------------------------------------------ CLI
def weekdays(value: str) -> list[str]:
    days = [d.strip().lower() for d in value.split(",") if d.strip()]
    if not days or not set(days) <= set(DAYS):
        raise argparse.ArgumentTypeError("a comma list of " + ", ".join(DAYS))
    return days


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
    o.add_argument("--from", dest="start", metavar="YYYY-MM-DD", help="first day (default: tomorrow, or the unfinished week)")
    o.set_defaults(run=cmd_open)
    t = commands.add_parser("topics", parents=[common], help="set the topics and print the list for the creator")
    t.add_argument("--file", type=Path, required=True, help="the topics (see above)")
    t.set_defaults(run=cmd_topics)
    commands.add_parser("ok", parents=[common], help="the creator approved the topics").set_defaults(run=cmd_ok)
    m = commands.add_parser("mark", parents=[common], help="move one post along")
    which = m.add_mutually_exclusive_group(required=True)
    which.add_argument("--slot", help="its id, e.g. w5-1")
    which.add_argument("--day", choices=DAYS, help="its weekday")
    m.add_argument("--status", required=True, choices=P.STATUSES[1:])
    m.add_argument("--studio-url", dest="studio_url", help="the link of its Studio page")
    m.set_defaults(run=cmd_mark)
    f = commands.add_parser("find", parents=[common], help="the post of a weekday, and what else waits")
    f.add_argument("--day", choices=DAYS, required=True)
    f.set_defaults(run=cmd_find)
    return root


def main(argv=None) -> int:
    try:
        args = parser().parse_args(argv)
    except SystemExit as exc:
        return int(exc.code or 0)
    try:
        with paths.brand_lock(args.brand):
            code, out = args.run(Week(args.brand, args.today), args)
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
