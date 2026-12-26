"""week_review.py - the page the creator reviews a week on, what they answered, and what publishing a post needs (week.py page, reply, find,
mark). A part of week.py, not a command of its own.

week-<first day>/ beside the posts holds page.json (what every round showed, and what was answered), week.json (what the page is made of),
week.html, covers.png and pages/ (the pictures of every round, so that a change is shown beside what was there; of a post without exported
pictures, its spec).
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

from _cs import paths, text as cstext

import plan as P
import week_changes as C

DESIGN = Path(__file__).resolve().parents[2] / "carousel-design"

# What the creator reads in the chat, in their own dialect. {ok} and {fine} are the page's own buttons.
SAY = {
    "eg": dict(ready="أسبوعك جاهز في صفحة واحدة. افتح أي بوست واكتب عايز تغيّر إيه، وهتشوفه بيتغيّر قدامك. دوس «{ok}» على اللي عجبك، وفي الآخر الزرار اللي تحت.",
               again="عدّلت اللي طلبته، والصفحة بتفتح على اللي اتغيّر. دوس «{fine}»، أو اكتب عايز إيه كمان، وفي الآخر الزرار اللي تحت.",
               chat="ولو مش عايز تفتح الصفحة، قول هنا «كله تمام»، أو «عدّل {day}» واكتب عايز إيه.",
               alone="مفيش حاجة بتتنشر لوحدها: كل بوست بينزل لما تقول «انشر» ويومه.",
               byhand="مفيش حاجة بتتنشر لوحدها: بعد موافقتك هتاخد صفحة لكل بوست، وتنشره بإيدك في يومه.",
               look="الشكل عاجبك؟ «ثبّت الشكل ده» يحفظه للبوستات الجاية.",
               approved="اتسجلت موافقتك على {days}.", go="قول «انشر بوست {day}» وقت ما تحب.", edits="هعدّل دلوقتي {days}.", made="بحط تعديلاتك دلوقتي في {days}.",
               back="لغيت موافقتك على {days}.", open="لسه من غير رد: {days}.", moved="{days}: اتغيّر بعد ما شفته، هعرضه عليك تاني.",
               studio="ده بوست {day} في صفحته. من «{export}» احفظ الصور، وانشرها بالترتيب ومعاها الكابشن من حسابك. ولما ينزل، قول لي.",
               pages="دي صفحة كل بوست. افتحها في يومه، ومن «{export}» احفظ الصور، وانشرها بالترتيب ومعاها الكابشن من حسابك. ولما ينزل، قول لي.",
               posted="بوست {day} اتنشر.", waiting="الباقي جاهز ومستني كلمتك: {days}.", done="كده أسبوعك كله اتنشر.",
               clock=("الصبح", "الضهر", "العصر", "بالليل"), to="إلى"),
    "gulf": dict(ready="أسبوعك جاهز في صفحة وحدة. افتح أي بوست واكتب وش تبي تغيّر، وتشوفه يتغيّر قدامك. اضغط «{ok}» على اللي يعجبك، وفي الآخر الزر اللي تحت.",
                 again="عدّلت اللي طلبته، والصفحة تفتح على اللي تغيّر. اضغط «{fine}»، أو اكتب وش تبي بعد، وفي الآخر الزر اللي تحت.",
                 chat="وإذا ما تبي تفتح الصفحة، قول هنا «كله تمام»، أو «عدّل {day}» واكتب وش تبي.",
                 alone="ما في شي ينزل لحاله: كل بوست ينزل لما تقول «انشر» ويومه.",
                 byhand="ما في شي ينزل لحاله: بعد موافقتك تاخذ صفحة لكل بوست، وتنشره بنفسك في يومه.",
                 look="عجبك الشكل؟ «ثبّت هالشكل» يحفظه للمنشورات الجاية.",
                 approved="تسجلت موافقتك على {days}.", go="قول «انشر بوست {day}» وقت ما تحب.", edits="بعدّل الحين {days}.", made="أحط تعديلاتك الحين في {days}.",
                 back="لغيت موافقتك على {days}.", open="باقي بدون رد: {days}.", moved="{days}: تغيّر بعد ما شفته، بعرضه عليك مرة ثانية.",
                 studio="هذا بوست {day} في صفحته. من «{export}» احفظ الصور، وانشرها بالترتيب ومعها الكابشن من حسابك. وإذا نزل، قول لي.",
                 pages="هذي صفحة كل بوست. افتحها في يومه، ومن «{export}» احفظ الصور، وانشرها بالترتيب ومعها الكابشن من حسابك. وإذا نزل، قول لي.",
                 posted="بوست {day} نزل.", waiting="الباقي جاهز وينتظر كلمتك: {days}.", done="كذا أسبوعك كله نزل.",
                 clock=("الصبح", "الظهر", "العصر", "بالليل"), to="إلى"),
    "levant": dict(ready="أسبوعك جاهز بصفحة وحدة. افتح أي بوست واكتب شو بدك تغيّر، وبتشوفه عم يتغيّر قدامك. اكبس «{ok}» على اللي عجبك، وبالآخر الزر اللي تحت.",
                   again="عدّلت اللي طلبته، والصفحة بتفتح على اللي تغيّر. اكبس «{fine}»، أو اكتب شو بدك كمان، وبالآخر الزر اللي تحت.",
                   chat="وإذا ما بدك تفتح الصفحة، قول هون «كله تمام»، أو «عدّل {day}» واكتب شو بدك.",
                   alone="ما في شي بينزل لحاله: كل بوست بينزل لما تقول «انشر» ويومه.",
                   byhand="ما في شي بينزل لحاله: بعد موافقتك بتاخد صفحة لكل بوست، وبتنشره بإيدك بيومه.",
                   look="عجبك الشكل؟ «ثبّت هالشكل» بيحفظه للبوستات الجاية.",
                   approved="تسجلت موافقتك على {days}.", go="قول «انشر بوست {day}» وقت ما بدك.", edits="رح عدّل هلق {days}.", made="عم حطّ تعديلاتك هلق ب{days}.",
                   back="لغيت موافقتك على {days}.", open="لسا بلا رد: {days}.", moved="{days}: تغيّر بعد ما شفته، رح اعرضه عليك مرة تانية.",
                   studio="هيدا بوست {day} بصفحته. من «{export}» احفظ الصور، وانشرها بالترتيب ومعها الكابشن من حسابك. ولما ينزل، قول لي.",
                   pages="هيدي صفحة كل بوست. افتحها بيومه، ومن «{export}» احفظ الصور، وانشرها بالترتيب ومعها الكابشن من حسابك. ولما ينزل، قول لي.",
                   posted="بوست {day} نزل.", waiting="الباقي جاهز وناطر كلمتك: {days}.", done="هيك أسبوعك كله نزل.",
                   clock=("الصبح", "الضهر", "العصر", "بالليل"), to="إلى"),
    "msa-white": dict(ready="أسبوعك جاهز في صفحة واحدة. افتح أي منشور واكتب ما تريد تغييره، وستراه يتغيّر أمامك. اضغط «{ok}» على ما يعجبك، ثم اضغط الزر في الأسفل.",
                      again="نُفّذ ما طلبته، وتفتح الصفحة على ما تغيّر. اضغط «{fine}»، أو اكتب ما تريده أيضًا، ثم اضغط الزر في الأسفل.",
                      chat="وإن لم ترد فتح الصفحة، فاكتب هنا «موافق على الكل»، أو «عدّل {day}» مع ما تريده.",
                      alone="لا يُنشر شيء من تلقاء نفسه: يُنشر كل منشور حين تقول «انشر» مع يومه.",
                      byhand="لا يُنشر شيء من تلقاء نفسه: بعد موافقتك تصلك صفحة لكل منشور، وتنشره بنفسك في يومه.",
                      look="هل أعجبك الشكل؟ عبارة «ثبّت هذا الشكل» تحفظه للمنشورات المقبلة.",
                      approved="سُجّلت موافقتك على {days}.", go="قل «انشر منشور {day}» متى شئت.", edits="سأعدّل الآن {days}.", made="أضع تعديلاتك الآن في {days}.",
                      back="أُلغيت موافقتك على {days}.", open="بلا رد حتى الآن: {days}.", moved="{days}: تغيّر بعد أن رأيته، وسأعرضه عليك من جديد.",
                      studio="هذا منشور {day} في صفحته. من «{export}» احفظ الصور، ثم انشرها بالترتيب مع الوصف من حسابك. وأخبرني حين يُنشر.",
                      pages="هذه صفحة كل منشور. افتحها في يومه، ومن «{export}» احفظ الصور، ثم انشرها بالترتيب مع الوصف من حسابك. وأخبرني حين يُنشر.",
                      posted="نُشر منشور {day}.", waiting="البقية جاهزة وتنتظر كلمتك: {days}.", done="نُشر أسبوعك كله.",
                      clock=("صباحًا", "ظهرًا", "عصرًا", "مساءً"), to="إلى"),
    "en": dict(ready="Your week is ready on one page. Open any post and type what you want changed: it changes in front of you. Choose “{ok}” on the ones you like, "
                     "then press the button at the bottom.",
               again="Your edits are done, and the page opens on what changed. Choose “{fine}”, or type what else you want, then press the button at the bottom.",
               chat="If you’d rather not open the page, say “all good” here, or “edit {day}” and what you want.",
               alone="Nothing goes out by itself: a post is published when you say “publish” and its day.",
               byhand="Nothing goes out by itself: once you approve, you get a page for each post and publish it yourself on its day.",
               look="Like this look? Say “Save this look” to keep it.",
               approved="Approved: {days}.", go="Say “publish {day}” whenever you like.", edits="Editing now: {days}.", made="Putting your changes into {days} now.",
               back="Approval taken back: {days}.", open="No answer yet: {days}.", moved="{days}: it changed after you saw it, so I’ll show it to you again.",
               studio="Here is {day}’s post on its own page. Under “{export}” save the pictures, then post them in order with the caption from your account. "
                      "Tell me when it’s up.",
               pages="Here is each post’s own page. On its day open it, save the pictures under “{export}”, and post them in order with the caption from your "
                     "account. Tell me when it’s up.",
               posted="{day} is published.", waiting="The rest is ready and waits for your word: {days}.", done="Your whole week is published.",
               clock=("AM", "PM", "PM", "PM"), to="to"),
}
FORM = '{"ok": ["sun", "tue"] or "all", "edits": [{"day": "wed", "slide": 6, "note": "..."}, {"day": "wed", "caption": true, "note": "..."}], "back": ["thu"]}'
MARK = re.compile(r"\[(\d{4}-\d{2}-\d{2}) #(\d+)\]((?: +[\w-]+=(?:(?:ok|edit)(?:\+[0-9a-z]+)?|back|\?))+)")      # +: when they answered, in base 36
WORDS = ("headline", "sub", "kicker", "title", "body", "bridge", "number", "items", "bullets", "sides", "demo", "attribution", "cta")   # what a note can be about
ENGLISH = dict(zip(P.WEEKDAYS, ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")))      # the month plan shortens them
KEPT = ("answer", "notes", "chat", "via", "heard", "from", "made", "yes")      # what a post that looks the same on the next page takes along


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()[:16]


def strings(file: str = "ui-strings-week.json") -> dict:
    return paths.read_json(DESIGN / "runtime" / file)["strings"]


def button(week, name: str, *file: str) -> str:
    return strings(*file)[name][week.dialect if week.dialect in SAY else "eg"]


def words(week) -> dict:
    return SAY.get(week.dialect, SAY["eg"])


# ------------------------------------------------------------------ names
def day(week, slot: dict) -> str:
    """«الأحد 27»"""
    d = date.fromisoformat(slot["date"])
    names = ENGLISH if week.lang == "en" else P.LABELS["ar"]["weekday"]
    return cstext.convert_digits(f"{names[P.weekday_code(d)]} {d.day}", week.digits)


def days(week, slots: list[dict]) -> str:
    return ("، ", ", ")[week.lang == "en"].join(day(week, s) for s in slots)


def clock(week, slot: dict) -> str:
    """«8:30 بالليل»"""
    hour, _, minutes = (slot.get("time") or "").partition(":")
    if not hour.isdigit():
        return ""
    hour, morning = int(hour), 0 if week.lang == "en" else 4
    part = words(week)["clock"][0 if morning <= hour < 12 else 1 if 12 <= hour < 15 else 2 if 15 <= hour < 18 else 3]
    return cstext.convert_digits(f"{hour % 12 or 12}{':' + minutes if minutes not in ('', '00') else ''} {part}", week.digits)


def dates(week, slots: list[dict]) -> str:
    """«27 إلى 31 ديسمبر», «29 ديسمبر إلى 2 يناير»"""
    a, b = slots[0]["date"], slots[-1]["date"]
    if a == b:
        return week.short_day(a)
    first = cstext.convert_digits(str(date.fromisoformat(a).day), week.digits) if a[:7] == b[:7] else week.short_day(a)
    return f"{first} {words(week)['to']} {week.short_day(b)}"


# ------------------------------------------------------------------ one post
def packed(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True)


def made_of(week, spec: dict) -> list[str]:
    """Everything each slide is drawn from, but its place in the post: when a slide leaves, the others only get another number."""
    around = packed([{k: spec.get(k) for k in ("style", "canvas", "locale", "format")}, {k: week.brand.get(k) for k in ("handle", "name", "visual")}])
    assets = {packed(a["id"]): [a["id"], digest(str(a.get("ref")).encode()), a.get("mirror")] for a in spec.get("assets") or []}

    def one(n: int, slide: dict) -> str:
        own = packed([{k: v for k, v in slide.items() if k not in ("n", "ord")}, None if n else spec.get("cover")]) + around
        return digest((own + packed([row for name, row in assets.items() if name in own])).encode())

    return [one(n, s) for n, s in enumerate(spec["slides"])]


def caption_of(spec: dict) -> str:
    """The caption as it is posted, put together from its parts."""
    pack = spec.get("captionPack") or {}
    head = "\n".join(filter(None, (pack.get("firstLine"), pack.get("keywordLine"))))
    return "\n\n".join(filter(None, (head, pack.get("body"), pack.get("cta"), " ".join(pack.get("hashtags") or []))))


def content(slides: list, caption: str) -> str:
    """All that a reader gets of a post in one digest, from [slide, what it is made of]: the same before its pictures are exported and after."""
    return digest(packed([[list(row) for row in slides], caption]).encode())


def content_now(week, slot: dict) -> str:
    try:
        spec = paths.read_json(week.post(slot) / "spec.json")
        return content(zip([s["id"] for s in spec["slides"]], made_of(week, spec)), caption_of(spec))
    except (OSError, ValueError, KeyError):
        return ""


def content_shown(row: dict) -> str:
    """The same of a post as a page showed it."""
    return content([(r[0], r[2]) for r in row["slides"]], row["caption"])


def look_live(week, slot: dict) -> dict:
    """The same for a post its page draws itself: a slide is known by everything it is drawn from, and there is no card."""
    file = week.post(slot) / "spec.json"
    spec = paths.read_json(file)
    slides, caption = spec["slides"], caption_of(spec)
    seen = [[s["id"], made] for s, made in zip(slides, made_of(week, spec))]
    alt = (spec.get("captionPack") or {}).get("alt") or []
    return {"id": slot["specId"], "v": content(seen, caption), "slides": [[*row, row[1]] for row in seen], "caption": caption, "live": str(file),
            "page": {"title": title_of(slot, slides), "check": (spec.get("ext") or {}).get("openNotes") or [], "caption": {"text": caption},
                     "slides": [{"id": s["id"], "alt": alt[n] if n < len(alt) else ""} for n, s in enumerate(slides)]}}


def title_of(slot: dict, slides: list[dict]) -> str:
    cover = next((s for s in slides if s.get("type") == "cover"), slides[0])
    return " ".join(cstext.strip_markup(str(cover.get("headline") or slot.get("title") or "")).split())


def look(week, slot: dict) -> dict:
    """A post as its creator sees it now: its pictures, its caption, and the card of what will be published. `v` changes when any of them does."""
    if slot.get("live"):
        return look_live(week, slot)
    post = week.post(slot)
    spec, handoff, card = (paths.read_json(post / name) for name in ("spec.json", "publish/handoff.json", "publish/card.json"))
    pictures, slides = sorted((post / "kit" / "3x4").glob("*.png")), spec["slides"]
    if len(pictures) != len(slides):
        raise P.Fail("E_NO_POST", f"{slot['id']}: {len(pictures)} pictures for {len(slides)} slides; run week.py export and week.py check on it again", 1)
    caption, tags = handoff["caption"]["text"], handoff.get("hashtags") or []
    body = caption.rpartition("\n")[0].rstrip() if tags and caption.rpartition("\n")[2].split() == list(tags) else caption
    before, _, after = card["text"].partition(body)
    after = after.strip("\n").split("\n")[body != caption:-1]       # without the hashtags, which the caption shows, and the question, which is for the chat
    film = next((post / "publish" / f["path"] for f in handoff["files"][:1] if f["kind"] == "video"), None)
    seen = [[s["id"], digest(p.read_bytes())] for s, p in zip(slides, pictures)]
    alt = (handoff.get("altText") or {}).get("perFile") or [""] * len(slides)
    return {"id": slot["specId"], "v": digest(json.dumps([seen, card["text"]], ensure_ascii=False).encode()), "caption": caption,
            "slides": [[*row, made] for row, made in zip(seen, made_of(week, spec))],
            "code": card["code"], "card": card["text"], "manual": ((handoff.get("route") or {}).get("kind") or "manual") == "manual",
            "page": {"title": title_of(slot, slides), "source": str(post / "spec.json"),
                     "check": (spec.get("ext") or {}).get("openNotes") or [],
                     "caption": {"before": before.strip("\n"), "text": caption, "after": "\n".join(line for line in after if line not in studio_lines())},
                     "slides": [{"id": s["id"], "alt": a, "file": str(p), **({"clip": str(film)} if film and not n else {})}
                                for n, (s, p, a) in enumerate(zip(slides, pictures, alt))]}}


def studio_lines() -> tuple:
    """The card's line about the picture descriptions names the Studio, which a week does not open."""
    return tuple(paths.read_json(DESIGN / "data" / "publish-card.json")["labels"]["altReady"].values())


def seen_now(week, slot: dict) -> str:
    """`v` of the post as it is on the disk, or nothing while something of it is missing."""
    try:
        return look(week, slot)["v"]
    except (OSError, ValueError, KeyError, P.Fail):
        return ""


def kit_state(week, slot: dict) -> tuple[str, str]:
    """"current" while the pictures of a post show what it says, and what is wrong. A post its page draws itself always does."""
    if slot.get("live"):
        return "current", ""
    ended, out, why = week.tool("carousel-design", "publish_kit", "status", "--post", week.post(slot), "--brand", week.file)
    return out.get("state") or "", "" if out else why or f"publish_kit.py ended with {ended}"


class Review:
    """What the page of one week showed, round by round, and what the creator answered."""

    def __init__(self, week, record: dict):
        self.week, self.record, self.home = week, record, week.folder(record)
        self.file = self.home / "page.json"
        data = paths.read_json(self.file) if self.file.is_file() else {}
        self.rounds, self.link = data.get("rounds") or [], data.get("link") or ""

    @classmethod
    def of(cls, week, slot: dict) -> Review | None:
        """The page that showed this post: its week may not be the newest one."""
        for file in sorted(week.posts.glob("week-*/page.json"), reverse=True):
            data = paths.read_json(file)
            if any((r["posts"].get(slot["id"]) or {}).get("id") == slot.get("specId") for r in data["rounds"]):
                return cls(week, {"from": data["week"], "to": data["to"]})
        return None

    def save(self) -> None:
        self.home.mkdir(parents=True, exist_ok=True)
        paths.write_json(self.file, {"week": self.record["from"], "to": self.record["to"], **({"link": self.link} if self.link else {}), "rounds": self.rounds})

    def rows(self, slot: dict) -> list[dict]:
        """Every time this post was shown, newest first."""
        found = [r["posts"].get(slot["id"]) or {} for r in reversed(self.rounds)]
        return [r for r in found if r.get("id") == slot["specId"]]

    def shown(self, slot: dict) -> dict:
        return next(iter(self.rows(slot)), {})

    def base(self, slot: dict) -> dict:
        """What the round on top is compared with: the post as it was when the creator last answered about it, else on the last page they answered.
        Nothing before their first answer: a fault may have been put right before they saw the page."""
        seen = [r["posts"].get(slot["id"]) or {} for r in reversed(self.rounds[:-1]) if r.get("answered")]
        return next((r for r in self.rows(slot) if r.get("answer") or r.get("made")), next((r for r in seen if r.get("id") == slot["specId"]), {}))

    def step(self, slots: list[dict]) -> str:
        """What the exported posts of the week wait for."""
        with ThreadPoolExecutor(max_workers=len(slots)) as pool:
            now = list(pool.map(lambda s: seen_now(self.week, s), slots))
        if not all(now):
            return "finish"
        rows = [self.shown(s) for s in slots]
        if [r.get("v") for r in rows] != now:
            return "page"
        said = [r.get("answer") for r in rows]
        return "edit" if "edit" in said else "reply" if not all(said) else "publish"


def agreed(week, slot: dict) -> bool:
    """Whether a post is exactly what the creator last said yes to, with what a check would rather have otherwise: they saw it and left it."""
    review = Review.of(week, slot)
    row = review.shown(slot) if review else {}
    yes = row.get("yes") or (content_shown(row) if row.get("answer") == "ok" else "")
    return bool(yes) and yes == content_now(week, slot)


# ------------------------------------------------------------------ the page
def before_each(slides: list, others) -> dict:
    """The slide in front of each one, among those that are in both posts."""
    both = [row[0] for row in slides if row[0] in others]
    return dict(zip(both, [None, *both]))


def compare(row: dict, now: dict, old: dict) -> tuple[list[str], dict[str, str]]:
    """Mark on the page what is new since the creator answered, each with the note that asked for it. Returns what changed and the notes left over."""
    notes, new = joined((old.get("made") or {}).get("notes") or {}, old.get("notes") or {}), []
    if not old or old["v"] == now["v"]:
        return [], notes
    was, ids = {r[0]: r[1:] for r in old["slides"]}, [r[0] for r in now["slides"]]
    drawn = bool(old.get("live")) != bool(now.get("live"))      # one with pictures and one its page draws: only what a slide is made of tells
    stood, stands = before_each(old["slides"], ids), before_each(now["slides"], was)
    for slide, (sid, *made) in zip(row["slides"], now["slides"]):
        seen = was.get(sid)
        same = seen and (seen[0] == made[0] or (drawn or list(was) != ids) and seen[1:] == made[1:])     # another number on it is not a change
        if same and (sid not in notes or stood[sid] == stands[sid]):
            continue
        slide.update({"fresh": True} if not seen else {"changed": True} if drawn or seen[0] == made[0] else {"was": seen[0]}, note=notes.pop(sid, ""))
        new.append(slide)
    gone = [{"id": sid, "n": n, **({} if drawn else {"was": seen[0]}), "note": notes.pop(sid, "")} for n, (sid, seen) in enumerate(was.items(), 1) if sid not in ids]
    if gone:
        row["gone"] = gone
    new += gone
    whole = notes.pop("post", "")
    if new and not any(s["note"] for s in new):
        new[0]["note"] = whole
    changed = [s["id"] for s in new]
    if old["caption"] != now["caption"]:
        row["caption"].update(was=old["caption"], note=notes.pop("caption", "") or ("" if new else whole))
        changed.append("caption")
    return changed, notes


def page(week, record: dict, slots: list[dict], left: list[dict], standalone: bool) -> tuple[int, dict]:
    review = Review(week, record)
    with ThreadPoolExecutor(max_workers=len(slots)) as pool:
        behind = [s for s, (state, _) in zip(slots, pool.map(lambda s: kit_state(week, s), slots)) if state != "current"]
        if behind:      # a yes to the old pictures would count for words nobody saw
            codes = ",".join(P.weekday_code(date.fromisoformat(s["date"])) for s in behind)
            raise P.Fail("E_NO_POST", f"{days(week, behind)}: changed after the last export. Run week.py export --day {codes}, then week.py check --day {codes}, then this again", 1)
        looks = list(pool.map(lambda s: look(week, s), slots))
        last = {name: (r["id"], r["v"]) for name, r in review.rounds[-1]["posts"].items()} if review.rounds else None
        kept, agreed = {}, []
        for slot, now in zip(slots, looks):
            old = review.shown(slot)
            said = {k: old[k] for k in KEPT if k in old} if old.get("v") == now["v"] else {"from": {"v": old["v"], **(old.get("heard") or {"at": 0, "notes": {}})}} if old else {}
            kept[slot["id"]] = {**{k: now[k] for k in ("id", "v", "slides", "caption")}, **({"live": True} if now.get("live") else {}), **said}
            if old.get("yes") == content_shown(now):       # what came out is what they made on the page and said yes to
                agreed.append((slot, now.get("code") or ""))
        agreed = [slot for (slot, _), (result, wrong) in zip(agreed, list(pool.map(lambda one: approve(week, *one), agreed))) if result == "approved" and not wrong]
    on_record(week, agreed)
    if last == {s["id"]: (now["id"], now["v"]) for s, now in zip(slots, looks)}:
        review.rounds[-1]["posts"] = kept
    else:
        review.rounds.append({"at": week.now().isoformat(timespec="seconds"), "posts": kept})
    for slot in agreed:
        kept[slot["id"]].update(answer="ok", via="page")
    with ThreadPoolExecutor(max_workers=len(slots)) as pool:
        behind_words = list(pool.map(lambda s: evidence(week, s), slots))
    number, posts, told, undone = len(review.rounds), [], [], []
    for slot, now, (sources, warnings) in zip(slots, looks, behind_words):
        row, ok = now["page"], kept[slot["id"]].get("answer") == "ok"
        row.update(slot=slot["id"], v=now["v"], day=day(week, slot), when=clock(week, slot), ok=ok, check=[] if ok else [*row["check"], *warnings])
        if sources:
            row["caption"]["after"] = "\n".join(filter(None, [row["caption"].get("after"), *sources]))
        if "from" in kept[slot["id"]]:
            row["from"] = kept[slot["id"]]["from"]
        before = review.base(slot)
        changed, notes = compare(row, now, before)
        if now.get("live"):
            row.update(spec=keep_spec(review, slot, now), **({"old": str(spec_file(review, slot, before["v"]))} if changed and before.get("live") else {}))
        undone += [{"slot": slot["id"], "where": key, "note": note} for key, note in notes.items() if note and not ok]
        told.append({"slot": slot["id"], "day": row["day"], **({"changed": changed} if changed else {}), **({"approved": True} if ok else {})})
        posts.append(row)
    paths.write_json(review.home / "week.json", {"week": record["from"], "round": number, "dates": dates(week, slots), "posts": posts})
    file, covers = review.home / "week.html", review.home / "covers.png"
    code, out, why = week.tool("carousel-design", "build_studio", "--week", review.home / "week.json", "--brand", week.file, "--out", file,
                               *(["--standalone"] if standalone else []))
    if code:
        raise P.Fail("E_NO_PAGE", why or f"build_studio.py ended with {code}", 70)
    review.save()
    drawn = not any(now.get("live") for now in looks) and not week.tool("carousel-design", "review_sheet.mjs", "--page", file, "--out", covers)[0]
    say, names = words(week), {k: button(week, "week." + k) for k in ("ok", "fine")}
    first, more = not any(t.get("changed") for t in told), [s for s in slots if kept[s["id"]].get("answer") != "ok"]
    lines = [say["ready" if first else "again"].format(**names), say["chat"].format(day=day(week, slots[len(slots) // 2]))]
    if first:
        lines.append(say["byhand" if any(now.get("live") for now in looks) else "alone"])
    given = {s["id"]: own_page(week, s) for s in agreed if s.get("live")}
    if agreed:
        then = given_pages(week, agreed) if given else say["go"].format(day=day(week, slots[0])) if not more else ""
        lines = list(filter(None, [say["approved"].format(days=days(week, agreed)), then])) + ([say["open"].format(days=days(week, more))] if more and first else lines if more else [])
    elif not more:      # they said yes to all of it before: the page is made again to say so
        lines = [say["approved"].format(days=days(week, slots))] + ([] if any(now.get("live") for now in looks) else [say["go"].format(day=day(week, slots[0]))])
    if not any(r.get("answered") for r in review.rounds) and any((paths.read_json(week.post(s) / "spec.json").get("ext") or {}).get("lookDraft") is True for s in slots):
        lines.append(say["look"])
    return 0, {k: v for k, v in {
        "page": str(file), "capabilities": out.get("capabilities"), "link": review.link, "picture": str(covers) if drawn else "", "say": "\n\n".join(lines), "round": number, "posts": told,
        "pages": [{"slot": s["id"], "day": day(week, s), "file": given[s["id"]]} for s in agreed if s["id"] in given],
        "undone": undone, "left": [{"slot": s["id"], "day": day(week, s), "status": s["status"]} for s in left]}.items() if v}


def evidence(week, slot: dict) -> tuple[list[str], list[str]]:
    """Where the figures and claims of a post come from, and the warnings that came with a source. The check records that the creator was told: they
    are, on this page. The card of a post with pictures says the rest."""
    code, out, why = week.tool("carousel-create", "delivery", "--post", week.post(slot), "--brand", week.file, "--sources", *(["--no-card"] if slot.get("live") else []))
    if code:
        raise P.Fail("E_NO_PAGE", why or f"delivery.py ended with {code}", 70)
    return out.get("sources") or [], out.get("notes") or []


def spec_file(review: Review, slot: dict, v: str) -> Path:
    return review.home / "pages" / f"{slot['id']}-{v}.json"


def keep_spec(review: Review, slot: dict, now: dict) -> str:
    """The post as this round shows it, so that the next round can draw what was there."""
    file = spec_file(review, slot, now["v"])
    file.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(now["live"], file)
    return str(file)


# ------------------------------------------------------------------ the answer
def plain(line: str) -> str:
    return " ".join(cstext.convert_digits(cstext.render_input(line), "western").split())


def week_of(file: Path) -> str:
    """The first day of the week whose page this answer was copied from, or nothing for an answer in the creator's own words."""
    mark = MARK.search(cstext.render_input(paths.read_text(file)))
    return mark[1] if mark else ""


def read_page_reply(week, mark, text: str, slots: list[dict], order: dict[str, list[str]]) -> tuple[dict[str, dict], list[str]]:
    """The text the page copies: each day with its answer, its notes under it, and in the last line the round it answers. Then what they typed
    around it themselves, and notes on a post that is out. `slots` are all the days of the week, `order` the slides of the posts that can change."""
    first, label = date.fromisoformat(mark[1]), strings()
    names = {plain(day(week, {"date": (first + timedelta(days=n)).isoformat()})): "" for n in range(7)}      # a day may have left the week since
    names.update((plain(day(week, s)), s["id"]) for s in slots)
    captions = {plain(v) for v in label["week.caption"].values()}
    numbers = {plain(v.replace("{n}", str(n))): n for v in label["week.slide"].values() for n in range(1, 21)}
    edit = {plain(v) for v in label["week.reply.edit"].values()}
    answers = edit | {plain(v) for name in ("ok", "back", "open") for v in label["week.reply." + name].values()}
    heads = tuple(plain(v.partition("{dates}")[0]) for v in label["week.reply.head"].values())
    done = {plain(v) for v in label["week.reply.done"].values()}
    found = {name: {"answer": said.partition("+")[0].strip("?"), "notes": {}, "at": int(said.partition("+")[2] or "0", 36), "done": []}
             for name, _, said in (pair.partition("=") for pair in mark[3].split())}
    slot, key, also = None, None, []

    def part(name: str) -> str:
        """The slide a line of this post is about, or its caption."""
        return "caption" if name in captions else order[slot][numbers[name] - 1] if numbers.get(name, 99) <= len(order[slot]) else ""

    for line in text[:mark.start()].splitlines():
        head, colon, rest = line.partition(":")
        if line.startswith("\u2713 ") and slot in order and slot in found:      # done on the page already: the change itself is in its data
            found[slot]["done"].append((part(plain(head[1:])), plain(rest)))
            key = None
            continue
        item = re.match(r"\s*[-–•*]\s+(.+)", head)
        what = plain(item[1]) if item and colon else ""
        if colon and plain(head) in names:
            slot, key = names[plain(head)], None
            if plain(rest) not in answers | done or plain(rest) in edit | done and slot not in order:
                also.append(line.strip())
        elif slot in order and (found.get(slot) or {}).get("answer") == "edit" and part(what):
            key = part(what)
            found[slot]["notes"][key] = rest.strip()
        elif key and line.strip():
            found[slot]["notes"][key] += "\n" + line.strip()
        elif line.strip() and not plain(line).startswith(heads):
            also.append(line.strip())
    return found, also


def read_chat_reply(text: str, slots: list[dict], order: dict[str, list[str]]) -> dict[str, dict]:
    """The same answer, written by the assistant from what the creator said in the chat."""
    try:
        data = json.loads(text)
    except ValueError:
        raise P.Fail("E_SCHEMA", "this is not the text the page copies; put what the creator said in the chat as " + FORM, 65) from None
    edits = data.get("edits", []) if isinstance(data, dict) and set(data) <= {"ok", "edits", "back"} else None
    if not isinstance(edits, list) or not all(isinstance(e, dict) for e in edits) or not isinstance(data.get("ok") or [], (list, str)) or not isinstance(data.get("back") or [], list):
        raise P.Fail("E_SCHEMA", "the answer is " + FORM, 65)
    by = {**{P.weekday_code(date.fromisoformat(s["date"])): s["id"] for s in slots}, **{s["id"]: s["id"] for s in slots}}
    approved, back, found = [s["id"] for s in slots] if data.get("ok") == "all" else data.get("ok") or [], data.get("back") or [], {}
    unknown = [str(name) for name in [e.get("day") for e in edits] + list(approved) + back if name not in by]
    if unknown:
        raise P.Fail("E_SCHEMA", f"{', '.join(unknown)}: not a day on the page, which shows {', '.join(k for k in by if k in P.WEEKDAYS)}. The answer is {FORM}", 65)
    for edit in edits:
        name, note, slide = by[edit["day"]], str(edit.get("note") or "").strip(), edit.get("slide")
        places = {str(n): sid for n, sid in enumerate(order.get(name) or [], 1)}        # "5" is the fifth slide on the page, "s05" the one of that name
        places.update({sid: sid for sid in places.values()})
        if not note or slide is not None and str(slide) not in places:
            raise P.Fail("E_SCHEMA", f"{edit['day']}: an edit needs the creator's own note, and a slide (a number between 1 and {len(places) // 2}), caption: true, or neither for the whole post", 65)
        key, notes = places[str(slide)] if slide is not None else "caption" if edit.get("caption") else "post", found.setdefault(name, {"answer": "edit", "notes": {}})["notes"]
        notes[key] = f"{notes[key]}\n{note}" if key in notes else note
    for names, answer in ((back, "back"), (approved, "ok")):
        for name in names:
            found.setdefault(by[name], {"answer": answer, "notes": {}})
    return found


def joined(notes: dict, more: dict) -> dict:
    """The notes with others on top of them. What is there already is not said twice."""
    return {**notes, **{key: note if key not in notes else notes[key] if f"\n{note}\n" in f"\n{notes[key]}\n" else f"{notes[key]}\n{note}" for key, note in more.items()}}


def approve(week, slot: dict, code: str) -> tuple[str, str]:
    """The creator's yes on one post, recorded on exactly what they saw: ("approved" or "moved", what is wrong)."""
    post, brand, live = week.post(slot), week.file, slot.get("live")
    state, why = kit_state(week, slot)
    if state != "current":      # its words changed after these pictures were made
        return "moved", why
    for stage in ("script", "design"):
        ended, out, why = week.tool("carousel-create", "spec_edit", "approve", stage, "--spec", post / "spec.json", "--brand", brand)
        if not out.get("approval"):
            return "moved", why or f"spec_edit.py approve {stage} ended with {ended}"
    if live:
        return "approved", ""
    ended, out, why = week.tool("carousel-design", "publish_kit", "card", "--same", code, "--post", post, "--brand", brand)
    return "approved", "" if not ended else "; ".join(r["message"] for r in out.get("refusals") or []) or why or f"publish_kit.py card ended with {ended}"


def on_record(week, slots: list[dict]) -> None:
    """The covers they said yes to go on the brand's record, one after another: a later post repeats neither the cover nor the word its comments ask
    for, and the address each one gets is kept there."""
    for slot in slots:
        week.tool("brand-setup", "brand_io", "record-hook", "--slug", week.slug, "--spec", week.post(slot) / "spec.json", "--approved")


def reply(week, record: dict, slots: list[dict], file: Path, data: Path | None = None) -> tuple[int, dict]:
    review, text = Review(week, record), paths.read_text(file)
    if not review.rounds:
        raise P.Fail("E_NO_PAGE", "nothing was shown yet; run week.py page first", 1)
    copied = cstext.render_input(text)
    last, mark, number = review.rounds[-1]["posts"], MARK.search(copied), len(review.rounds)
    if mark and (mark[1] != record["from"] or not 0 < int(mark[2]) <= number):
        raise P.Fail("E_STALE", f"this is the answer to page {mark[2]} of the week of {mark[1]}, and the open one is page {number} of {record['from']}: show it again", 1)
    answered = review.rounds[int(mark[2]) - 1 if mark else -1]
    on_page = answered["posts"]

    def on(posts: dict, slot: dict) -> bool:
        return (posts.get(slot["id"]) or {"id": ""})["id"] == slot.get("specId")

    days_of_week, slots = slots, [s for s in slots if s["status"] != "posted" and (on(last, s) or on(on_page, s))]
    order = {s["id"]: [row[0] for row in (on_page.get(s["id"]) or {}).get("slides", [])] for s in slots}
    if mark:
        answers, also = read_page_reply(week, mark, copied, days_of_week, order)
        made_there, rest = C.rows_after(copied[mark.end():])
        also += rest
    else:
        answers, also, made_there = read_chat_reply(text, slots, order), [], {}
    if data:
        try:
            made_there.update(C.rows_in(data))
        except ValueError:
            raise P.Fail("E_SCHEMA", f"{data.name}: the documents of the page's data as its tool saves them, one JSON object on each line", 65) from None
    here = {s["id"]: (on_page.get(s["id"]) or {}).get("v") for s in slots}      # the version of each post that they answered

    def known(slot: dict) -> bool:
        row = made_there.get(slot["id"])
        return bool(row) and row["at"] >= answers[slot["id"]]["at"] and row["v"] in (here[slot["id"]], review.shown(slot).get("v"))

    unknown = [s for s in slots if (answers.get(s["id"]) or {}).get("done") and not known(s)]
    if unknown:
        raise P.Fail("E_NO_DATA", f"{days(week, unknown)}: changed on the page itself, and the change is in the page's data. Save its collection "
                     f"w-{record['from'].replace('-', '')} as it is now to a file, and run the same command with --data FILE", 66)
    pages: dict[str, str] = {}      # nothing stays on the disk where the page draws the posts: an approved one gets its own page at once

    def put_in(slot: dict, said: dict, row: dict) -> tuple[str, str]:
        """An answer about a post that was changed on the page itself: the same change is made in the post. When what comes out of it is what they said
        yes to, the next page takes it as approved; else it shows the post again."""
        before, there, late = row.get("from") or {}, made_there.get(slot["id"]) or {"v": "", "made": []}, here[slot["id"]] != row["v"]
        if late and before.get("v", "") != here[slot["id"]]:        # an older page still: what of it was made already is not known
            said["notes"] = joined(C.notes_of(there["made"]), said["notes"])
            return "moved", ""
        done = late and there["v"] != row["v"]      # the page before this one, whose answer this version was made from
        made = [m for m in there["made"] if m["at"] <= said["at"] and not (done and C.had(before, m))]
        notes = {k: note for k, note in said["notes"].items() if not late or before["notes"].get(k) != note}
        if late and not made and not notes:
            return "approved" if row.get("answer") == "ok" else "moved" if said["answer"] == "ok" else "open", ""
        taken = row.get("made") or {}
        if content_now(week, slot) != (taken.get("content") or content_shown(row)):
            said["notes"] = joined(C.notes_of(made), notes)
            return "moved", ""
        now = C.parts(paths.read_json(week.post(slot) / "spec.json"))
        want = base = C.put(now, taken.get("back") or {})       # what they took back on the page since goes from the post too
        for m in made:
            if not C.fits(want, m["change"]):
                return "", f"«{m['note']}»: the page's data has something else than words or a place for this note. Nothing of this post was changed"
            want = C.put(want, m["change"])
        change = C.between(now, want)
        wrong = week.edit(slot, "apply", change)[2] if change else ""
        if wrong:
            return "", wrong
        spec = week.post(slot) / "spec.json"
        for r in (paths.read_json(spec).get("qa") or {}).get("results") or []:      # how long their own words are is theirs to say
            if r["sev"] == "FIX" and r["gate"] in ("C1", "C2") and r.get("slide") in change.get("slides", {}) and not r.get("overridden"):
                week.tool("carousel-create", "spec_edit", "keep", f"{r['rule']}@{r['slide']}", "--spec", spec, "--brand", week.file)
        for key in ("made", "yes", "answer", "notes"):
            row.pop(key, None)
        row["heard"] = C.heard(said, made_there.get(slot["id"]))
        if want != base:
            row["made"] = {"notes": C.notes_of(made), "back": C.between(want, base), "content": content_now(week, slot)}
        if notes:
            row.update(answer="edit", notes=joined(notes, row.get("chat") or {}), via="page")
            return "edits", ""
        row.pop("chat", None)
        if said["answer"] == "ok" and not late and sorted(said["done"]) == sorted((m["key"], plain(m["note"])) for m in made):      # all they saw, and nothing else
            row["yes"] = content_now(week, slot)
        week.moves[slot["specId"]] = {"status": "designed"}     # its pictures are the ones before
        return "made", ""

    def settle(slot: dict) -> tuple[str, str]:
        """What became of one post, and what is wrong with it."""
        said, row, via = answers.get(slot["id"]) or {}, review.shown(slot), "page" if mark else "chat"
        if mark and not said:       # they sent what they said about another post
            return "", ""
        now = seen_now(week, slot)
        answer = said.get("answer") if said.get("answer") != "edit" or said["notes"] else ""
        if answer == "back":
            if not row.pop("yes", "") and row.get("answer") != "ok":
                return "open", ""
            row.pop("answer", None)
            return "back", ""
        if answer and mark and row and (said["done"] or row.get("made") or here[slot["id"]] == (row.get("from") or {}).get("v")):
            return put_in(slot, said, row)
        if not answer:
            return "" if not on(last, slot) or row.get("answer") == "ok" and row["v"] == now else "open", ""
        if not now or not on(last, slot) or slot["status"] != "exported" or here[slot["id"]] != now:
            return "moved", ""
        heard = {"heard": C.heard(said, made_there.get(slot["id"]))} if mark else {}
        if answer == "edit":
            # A page says all that is written on it now. What they said in the chat comes on top of it, and stays when they paste the page again.
            notes, more = (said["notes"], row.get("chat") or {}) if mark else (row.get("notes") or {}, said["notes"])
            if not mark:
                row["chat"] = joined(row.get("chat") or {}, more)
            row.update(answer="edit", notes=joined(notes, more), via=via, **heard)
            return "edits", ""
        if row.get("answer") != "ok":
            result, wrong = approve(week, slot, look(week, slot).get("code") or "")
            if wrong or result == "moved":
                return result, wrong
            if slot.get("live"):
                pages[slot["id"]] = own_page(week, slot)
        row["via"] = "page" if row.get("answer") == "ok" and row.get("via") == "page" else via
        row.update(answer="ok", **heard)
        for key in ("notes", "chat"):
            row.pop(key, None)
        return "approved", ""

    with ThreadPoolExecutor(max_workers=max(1, len(slots))) as pool:
        settled = list(pool.map(settle, slots))
    on_record(week, [s for s, (what, wrong) in zip(slots, settled) if what == "approved" and not wrong])
    answered["answered"] = True
    review.save()
    wrong = [{"slot": s["id"], "problem": text} for s, (_, text) in zip(slots, settled) if text]
    if wrong:
        return 1, {"problems": wrong}
    groups = {key: [s for s, (what, _) in zip(slots, settled) if what == key] for key in ("approved", "made", "edits", "moved", "back", "open")}
    say = [words(week)[key].format(days=days(week, some)) for key, some in groups.items() if some]
    given = [s for s in slots if s["id"] in pages]
    if given:
        say.append(given_pages(week, given))
    elif groups["approved"] and not any(groups[k] for k in ("made", "edits", "moved", "back", "open")):
        say.append(words(week)["go"].format(day=day(week, slots[0])))
    behind = [asked(week, s, answers[s["id"]]["notes"]) for s in groups["moved"] if on(on_page, s) and answers[s["id"]]["notes"]]
    return 0, {k: v for k, v in {
        "say": "\n".join(say), "pages": [{"slot": s["id"], "day": day(week, s), "file": pages[s["id"]]} for s in given],
        "approved": [s["id"] for s in groups["approved"]], "made": [P.weekday_code(date.fromisoformat(s["date"])) for s in groups["made"]],
        "edits": [asked(week, s, review.shown(s)["notes"]) for s in groups["edits"]],
        "moved": [s["id"] for s in groups["moved"]], "older": behind, "open": [s["id"] for s in slots if s in groups["back"] + groups["open"]], "also": also}.items() if v or k == "say"}


def told(week, record: dict, posts: list[tuple[dict, list[dict]]], note: str) -> None:
    """One sentence of theirs that changes several posts, on the page beside each place it is about: the next page shows them what became of it. Only for a
    post that is still as the page showed it, and before its words change."""
    review, edits = Review(week, record), []
    last = review.rounds[-1]["posts"] if review.rounds else {}
    for slot, rows in posts:
        shown = last.get(slot["id"]) or {}
        if shown and shown.get("id") == slot.get("specId") and slot["status"] == "exported" and shown["v"] == seen_now(week, slot):
            edits += [{"day": slot["id"], "note": note, **({"caption": True} if place == "caption" else {"slide": place})}
                      for place in dict.fromkeys(row["field"].partition(".")[0] for row in rows)]
    if edits:
        with tempfile.TemporaryDirectory() as temp:
            file = Path(temp) / "said.json"
            paths.write_json(file, {"edits": edits})
            reply(week, record, [slot for slot, _ in posts], file)


def asked(week, slot: dict, notes: dict) -> dict:
    """What the creator wants changed on one post, beside the words that are there now."""
    spec, rows = paths.read_json(week.post(slot) / "spec.json"), []
    slides = {s["id"]: (n, s) for n, s in enumerate(spec["slides"], 1)}
    for key, note in notes.items():
        if key in slides:
            n, slide = slides[key]
            rows.append({"slide": key, "n": n, "note": note, "now": {k: slide[k] for k in WORDS if slide.get(k)}, **({"free": True} if (slide.get("free") or {}).get("html") and not slide["free"].get("from") else {})})
        else:
            pack = spec.get("captionPack") or {}
            about = {"post": "the whole post", "caption": "caption"}.get(key, f"slide {key}, which is gone")
            rows.append({"about": about, "note": note, **({"now": {k: pack[k] for k in C.CAPTION if pack.get(k)}} if key == "caption" else {})})
    return {"slot": slot["id"], "day": P.weekday_code(date.fromisoformat(slot["date"])), "post": str(week.post(slot)), "notes": rows}


# ------------------------------------------------------------------ publishing one of them
def given_pages(week, slots: list[dict]) -> str:
    """What to say with the own pages of these posts."""
    return words(week)["studio" if len(slots) == 1 else "pages"].format(day=day(week, slots[0]), export=button(week, "export.title", "ui-strings.json"))


def own_page(week, slot: dict) -> str:
    """The Studio page of one post, where its creator saves the pictures nobody could export here."""
    file = week.post(slot) / "studio.html"
    code, _, why = week.tool("carousel-design", "build_studio", "--spec", week.post(slot) / "spec.json", "--brand", week.file, "--view", "design", "--out", file)
    if code:
        raise P.Fail("E_NO_PAGE", why or f"build_studio.py ended with {code}", 70)
    return str(file)


def ready(week, slot: dict) -> dict:
    """What publishing this post needs. "approved" with the code of its card when the creator approved exactly this on the page; else the card, to
    show them first. "folder" holds its files in order for whoever posts by hand. A post without exported pictures has "studio" instead of both:
    its own page, where its creator exports it. A post they asked to change has only those "edits", until they are made."""
    review = Review.of(week, slot)
    try:
        now = look(week, slot)
    except (OSError, ValueError, KeyError, P.Fail):
        return {"approved": False}
    row = review.shown(slot) if review else {}
    same = row.get("v") == now["v"]
    yes = same and row.get("answer") == "ok"
    if same and row.get("answer") == "edit":
        return {"approved": False, "edits": [asked(week, slot, row["notes"])], "say": words(week)["edits"].format(days=day(week, slot))}
    if slot.get("live"):
        first = [] if yes else [words(week)["open" if same or not row else "moved"].format(days=day(week, slot))]
        say = words(week)["studio"].format(day=day(week, slot), export=button(week, "export.title", "ui-strings.json"))
        return {"approved": yes, "studio": own_page(week, slot), "say": "\n".join([*first, say])}
    return {"approved": yes, "code": now["code"], **({} if yes and row.get("via") == "page" else {"card": now["card"]}),
            **({"folder": by_hand(week, slot, review.record if review else None)} if now["manual"] else {})}


def dated(week, slot: dict) -> dict:
    """A post that goes out on another day than its own: the texts that name a day, to read before it goes, and its occasion when that is over."""
    _, out, _ = week.tool("carousel-create", "delivery", "--post", week.post(slot), "--brand", week.file, "--dated", "--on", week.today, "--made", slot["date"])
    occasion = week.occasions.get(slot.get("occasionId") or "")
    return {**({"dated": out["lines"]} if out.get("lines") else {}),
            **({"over": occasion["names"][week.lang]} if occasion and out.get("goes", "") > occasion["end"] else {})}


def by_hand(week, slot: dict, record: dict | None) -> str:
    """The files of one post in a folder named by its place in the week and its day, 1-sun-27: the pictures in order, the caption, the descriptions."""
    source, d = week.post(slot) / "publish", date.fromisoformat(slot["date"])
    made = [s["id"] for s in week.slots(record["from"], record["to"]) if s.get("specId")] if record else [slot["id"]]
    folder = (week.folder(record) if record else week.post(slot)) / f"{made.index(slot['id']) + 1}-{P.weekday_code(d)}-{d.day}"
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    for row in paths.read_json(source / "handoff.json")["files"]:
        file = paths.confine(source / row["path"], source)
        shutil.copy2(file, folder / file.name)
    for name in ("caption.txt", "alt-text.txt"):
        if (source / name).is_file():
            shutil.copy2(source / name, folder / name)
    return str(folder)


def after_posting(week, slot: dict, waiting: list[dict], finished: bool) -> str:
    """One post is out: what to say about it and about the rest."""
    more = [words(week)["waiting"].format(days=days(week, waiting))] if waiting else [words(week)["done"]] if finished else []
    return "\n".join([words(week)["posted"].format(day=day(week, slot)), *more])


def draw_waiting(week, slot: dict, waiting: list[dict]) -> dict:
    """The covers that still wait for their word, as one picture for the chat."""
    review = Review.of(week, slot)
    on_page = review.rounds[-1]["posts"] if review else {}
    names = [s["id"] for s in waiting if (on_page.get(s["id"]) or {}).get("id") == s["specId"]]
    if not names or any(row.get("live") for row in on_page.values()):
        return {}
    out = review.home / "waiting.png"
    code = week.tool("carousel-design", "review_sheet.mjs", "--page", review.home / "week.html", "--out", out, "--only", ",".join(names))[0]
    return {} if code else {"picture": str(out)}


if __name__ == "__main__":
    import argparse
    paths.ensure_utf8_stdio()
    argparse.ArgumentParser(usage="python week.py page | reply | find | mark ... (this file is a part of week.py)").parse_args()
