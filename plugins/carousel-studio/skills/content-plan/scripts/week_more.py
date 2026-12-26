"""week_more.py - what a creator brings to a week besides its topics: the messages people send them (week.py asked) and photos of their own
(week.py shoot). A part of week.py, not a command of its own.

The messages are other people's. They are counted, and one of each kind is quoted back to the creator; no file keeps them, and no error repeats them.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from _cs import text as cstext

import plan as P

MESSAGES = 300                  # the newest ones; more than that is too long to read and group in one go
LISTED, ALSO = 7, 5             # the questions of a card: with an example, and only named
NAMES = 12
QUESTION, EXAMPLE = 120, 90     # letters
FAQ = 30                        # audience.faq of the brand
SHOTS, SHOT = 8, 90             # photos of one list, more is no longer one sitting; letters of what one shows

# What the creator reads. "many" is one message, two, three to ten, and more.
ASKED = {
    "eg": dict(head="ده اللي الناس محتاجة تعرفه أكتر، من {total}:", last="آخر {total}", times="في {many}", example="مثال: «{text}»",
               have="عندك بوست عنه: «{title}»، {date}", also="وكمان: {list}", start="أبدأ بـ«{question}»، أكتر سؤال لسه مالوش بوست.",
               keep="أحفظهم لمواضيعك الجاية؟", covered="كل الأسئلة دي ليها بوستات عندك.",
               kept="حفظتهم. لما تقول «اعمل محتوى الأسبوع» هيبقوا أول حاجة أبص فيها.", many=("رسالة واحدة", "رسالتين", "{n} رسايل", "{n} رسالة")),
    "gulf": dict(head="هذا اللي الناس تبي تعرفه أكثر، من {total}:", last="آخر {total}", times="في {many}", example="مثال: «{text}»",
                 have="عندك منشور عنه: «{title}»، {date}", also="وكمان: {list}", start="أبدأ بـ«{question}»، أكثر سؤال ما له منشور للحين.",
                 keep="أحفظها لمواضيعك الجاية؟", covered="كل هالأسئلة لها منشورات عندك.",
                 kept="حفظتها. لما تقول «سوّ لي محتوى الأسبوع» بتكون أول شي أشوفه.", many=("رسالة وحدة", "رسالتين", "{n} رسايل", "{n} رسالة")),
    "levant": dict(head="هيدا اللي الناس بدها تعرفه أكتر، من {total}:", last="آخر {total}", times="ب{many}", example="مثلًا: «{text}»",
                   have="عندك بوست عنه: «{title}»، {date}", also="وكمان: {list}", start="ببلّش بـ«{question}»، أكتر سؤال لسا ما إله بوست.",
                   keep="احفظهم لمواضيعك الجاية؟", covered="كل هالأسئلة إلها بوستات عندك.",
                   kept="حفظتهم. لما تقول «بدّي بوستات الأسبوع» بيكونوا أول شي بشوفه.", many=("رسالة وحدة", "رسالتين", "{n} رسايل", "{n} رسالة")),
    "msa-white": dict(head="هذا أكثر ما يريد الناس معرفته، من {total}:", last="آخر {total}", times="في {many}", example="مثال: «{text}»",
                      have="لديك منشور عنه: «{title}»، {date}", also="وأيضًا: {list}", start="أبدأ بـ«{question}»، وهو أكثر سؤال بلا منشور حتى الآن.",
                      keep="هل أحفظها لمواضيعك المقبلة؟", covered="لكل هذه الأسئلة منشورات لديك.",
                      kept="حفظتها. عند طلب «محتوى الأسبوع» سأبدأ بها.", many=("رسالة واحدة", "رسالتين", "{n} رسائل", "{n} رسالة")),
    "en": dict(head="What people want to know most, from {total}:", last="the last {total}", times="in {many}", example="Example: “{text}”",
               have="You have a post on it: “{title}”, {date}", also="Also: {list}", start="I’d start with “{question}”, the most asked one without a post.",
               keep="Keep them for your next topics?", covered="You already have a post on each of these.",
               kept="Saved. Say “make this week’s posts” and I’ll look at them first.", many=("1 message", "2 messages", "{n} messages", "{n} messages")),
}

# "head" is one photo, two, and more.
SHOOT = {
    "eg": dict(head=("صورة واحدة تكفّي أسبوعك:", "صورتين يكفّوا أسبوعك:", "{n} صور تكفّي أسبوعك:"), wide="بالعرض", tall="بالطول", both="مرة بالعرض ومرة بالطول",
               cover="{day}، الغلاف", slide="{day}، سلايد {n}", without="من غير صور: {days}.", tip="صوّر في نور النهار، وسيب مكان فاضي حوالين الحاجة.",
               send="ابعتهم هنا وأنا أحط كل صورة في مكانها. ولو مالحقتش، البوستات بتكمّل من غيرهم."),
    "gulf": dict(head=("صورة وحدة تكفي أسبوعك:", "صورتين تكفي أسبوعك:", "{n} صور تكفي أسبوعك:"), wide="بالعرض", tall="بالطول", both="مرة بالعرض ومرة بالطول",
                 cover="{day}، الغلاف", slide="{day}، سلايد {n}", without="بدون صور: {days}.", tip="صوّر في نور النهار، وخلّ مكان فاضي حول الشي.",
                 send="أرسلها هنا وأنا أحط كل صورة في مكانها. وإذا ما لحقت، المنشورات تكمل بدونها."),
    "levant": dict(head=("صورة وحدة بتكفّي أسبوعك:", "صورتين بيكفّوا أسبوعك:", "{n} صور بيكفّوا أسبوعك:"), wide="بالعرض", tall="بالطول", both="مرة بالعرض ومرة بالطول",
                   cover="{day}، الغلاف", slide="{day}، سلايد {n}", without="بلا صور: {days}.", tip="صوّر بضو النهار، واترك مكان فاضي حوالين الشي.",
                   send="ابعتهم لهون وأنا بحط كل صورة بمكانها. وإذا ما لحقت، البوستات بتكمّل بلاهم."),
    "msa-white": dict(head=("صورة واحدة تكفي أسبوعك:", "صورتان تكفيان أسبوعك:", "{n} صور تكفي أسبوعك:"), wide="بالعرض", tall="بالطول", both="مرة بالعرض ومرة بالطول",
                      cover="{day}، الغلاف", slide="{day}، شريحة {n}", without="بلا صور: {days}.", tip="صوّر في ضوء النهار، واترك مساحة فارغة حول الشيء.",
                      send="أرسلها هنا وسأضع كل صورة في مكانها. وإن لم يتسع وقتك، فالمنشورات تكتمل من دونها."),
    "en": dict(head=("One photo covers your week:", "Two photos cover your week:", "{n} photos cover your week:"), wide="landscape", tall="portrait",
               both="once in landscape, once in portrait", cover="{day}, cover", slide="{day}, slide {n}", without="No photo: {days}.",
               tip="Shoot in daylight, with some empty space around the subject.", send="Send them here and I’ll put each one in its place. If you don’t get to it, the posts go on without them."),
}

DIGITS = {first + i: str(i) for first in (0x660, 0x6F0) for i in range(10)}
MARKS = re.compile("[\u200e\u200f\u202a-\u202e\u2066-\u2069\ufeff]")
# A line of a chat copied or exported from WhatsApp: [25/12/2026, 9:14:03 PM] NAME: TEXT, or 25/12/2026, 21:14 - NAME: TEXT. Its notices name nobody.
CHAT = re.compile(r"(?=.{0,30}\d[:.]\d\d)(?=.{0,30}\d[/.-]\d{1,2}[/.-]\d)\[?[\d/.:,،\s\-apmصم]{10,32}?(?:\]\s*|\s-\s)(.*)", re.I)
NOTICE = re.compile(r"\W*(?:.{0,14}omitted|.{0,4}تم (?:استبعاد|حذف|إدراج).{0,30}|(?:صورة|فيديو|ملصق|مستند|رسالة صوتية|ملف) مرفق.{0,4}|(?:this message was|you) deleted.{0,16}|missed .{0,6}call.{0,30})\W*", re.I)


def flat(value) -> str:
    return " ".join(cstext.strip_markup(str(value or "")).split())


# ------------------------------------------------------------------ what people ask
def clean(message: str) -> str:
    """One line, without what leads to a person: phone and order numbers, addresses, account names and links."""
    kept = "".join(" " if t["kind"] in ("url", "email", "handle", "phone") else t["text"] for t in cstext.tokenize(message))
    return re.sub(r"\s+([؟?!.,،؛:])", r"\1", " ".join(re.sub(r"\d{6,}", " ", kept).split()))


def chat(lines: list[str]) -> list[tuple[str, str]]:
    """(who, what they wrote) for each message of a WhatsApp chat; nothing when the lines are no such chat."""
    rows = []
    for line in lines:
        head = CHAT.fullmatch(line)
        if head:
            who, named, said = head[1].partition(":")
            rows.append([" ".join(who.split()), said.strip()] if named else ["", ""])
        elif rows:
            rows[-1][1] += " " + line
    return [(who, said) for who, said in rows if who and not NOTICE.fullmatch(said)]


def read_messages(file: Path, mine: str | None) -> tuple[list[str], dict]:
    """The messages, oldest first, and who wrote them when a chat holds both sides."""
    if not file.is_file():
        raise P.Fail("E_SCHEMA", f"messages file not found: {file}", P.EXIT_MISSING)
    try:
        raw = MARKS.sub("", file.read_text(encoding="utf-8-sig")).translate(DIGITS)
    except ValueError as exc:
        raise P.Fail("E_SCHEMA", "the messages file is not UTF-8 text", P.EXIT_DATA) from exc
    try:
        rows = json.loads(raw)
    except ValueError:
        rows = None
    if isinstance(rows, list):
        return [str((r.get("text") if isinstance(r, dict) else r) or "") for r in rows], {}
    lines = [line.strip() for line in raw.splitlines() if line.strip()]
    said = chat(lines)
    if not said:
        return lines, {}
    names = Counter(who for who, _ in said)
    if mine:
        own = {who for who in names if who.casefold() == " ".join(mine.split()).casefold()}
        if not own:
            raise P.Fail("E_USAGE", "nobody in this chat has that name; without --mine its names are listed", P.EXIT_USAGE)
        return [words for who, words in said if who not in own], {}
    return [words for _, words in said], dict(names.most_common(NAMES)) if len(names) > 1 else {}


def made(week) -> dict[str, tuple[str, str]]:
    """{id: (headline, day)} of the posts there are, newest first: made here, planned, or only on the brand's record."""
    days = {s["specId"]: s for _, plan in week.every_plan() for s in plan.get("slots", []) if s.get("specId")}
    found = {name: lines[0] for name, lines in week.covers("")}
    found.update({name: flat(s["title"]) for name, s in days.items() if name not in found and s.get("title")})
    stamp = lambda name: f"{name[5:9]}-{name[9:11]}-{name[11:13]}"
    rows = {name: (title, days[name]["date"] if name in days else stamp(name)) for name, title in found.items() if re.match(r"post-\d{8}-", name)}
    return dict(sorted(rows.items(), key=lambda row: row[1][1], reverse=True))


def read_groups(data, total: int, posts: dict) -> tuple[list[dict], list[dict]]:
    """The questions with the numbers of their messages, most asked first, and what is wrong with them. Nothing here repeats a message."""
    if not isinstance(data, list) or not data or not all(isinstance(g, dict) and set(g) <= {"question", "messages", "example", "post"} for g in data):
        raise P.Fail("E_USAGE", 'the questions file must be a list of {"question", "messages": [1, 4], "example": 4, "post": ID}', P.EXIT_USAGE)
    seen, wrong = {}, []
    for n, group in enumerate(data, 1):
        question, numbers = flat(group.get("question")), group.get("messages")
        group["question"] = question
        out = next((x for x in numbers if type(x) is not int or not 1 <= x <= total), None) if isinstance(numbers, list) and numbers else None
        key = cstext.skeleton(question)
        for bad, why in ((not question, 'needs a "question"'), (len(question) > QUESTION, f"is longer than {QUESTION} letters"),
                         (key in seen, f"is the same question as group {seen.get(key)}"),
                         (not isinstance(numbers, list) or not numbers, 'needs its "messages", by their numbers'),
                         (out is not None, f"{out if type(out) is int else 'one entry'} is no number of a message; they go from 1 to {total}"),
                         (isinstance(numbers, list) and len(set(map(str, numbers))) < len(numbers), "counts one message twice"),
                         ("example" in group and group["example"] not in (numbers or []), "its example is not one of its messages"),
                         (group.get("post") is not None and group["post"] not in posts, 'its "post" is none of the ids in "posts"')):
            if bad:
                wrong.append({"slot": f"group {n}", "problem": why})
        seen.setdefault(key, n)
    return ([] if wrong else sorted(data, key=lambda g: -len(g["messages"]))), wrong


def many(words: dict, n: int) -> str:
    one, two, few, more = words["many"]
    return (one if n == 1 else two if n == 2 else few if 3 <= n % 100 <= 10 else more).format(n=n)


def card(week, groups: list[dict], texts: list[str], older: int, posts: dict) -> str:
    """The list for the creator: each question that came back with how often, one message in its own words, and the post they have on it."""
    w = ASKED.get(week.dialect, ASKED["eg"])
    listed = [g for g in groups if len(g["messages"]) > 1][:LISTED] or groups[:LISTED]
    also = [g["question"] for g in groups if g not in listed][:ALSO]
    total = many(w, len(texts))
    lines = [w["head"].format(total=w["last"].format(total=total) if older else total), ""]
    for n, group in enumerate(listed, 1):
        said = texts[group.get("example", group["messages"][0]) - 1]
        row = [f"{n}. **{group['question']}** " + w["times"].format(many=many(w, len(group["messages"]))),
               "   " + w["example"].format(text=said if len(said) <= EXAMPLE else said[:EXAMPLE].rsplit(" ", 1)[0] + "…")]
        if group.get("post"):
            title, day = posts[group["post"]]
            row.append("   " + w["have"].format(title=title, date=week.day(day)))
        lines += [line + "  " for line in row[:-1]] + row[-1:]
    if also:
        lines += ["", w["also"].format(list=" · ".join(also))]
    start = next((g["question"] for g in groups if not g.get("post")), "")
    lines += ["", w["start"].format(question=start) + " " + w["keep"] if start else w["covered"]]
    return cstext.convert_digits("\n".join(lines), week.digits)


def keep(week, questions: list[str]) -> dict:
    """The questions first in what the brand knows its audience asks, before those that were there. What finds no room is said, never dropped."""
    before = list((week.brand.get("audience") or {}).get("faq") or [])
    new = {cstext.skeleton(q) for q in questions}
    rest = [q for q in before if cstext.skeleton(q) not in new]
    kept = questions[:max(0, FAQ - len(rest))]
    if kept:
        code, _, why = week.tool("brand-setup", "brand_io", "set", "--slug", week.slug, "--path", "audience.faq", "--json", json.dumps(kept + rest, ensure_ascii=False))
        if code:
            raise P.Fail("E_NOT_KEPT", why or f"brand_io.py ended with {code}", 1)
    full = questions[len(kept):]
    return {"kept": len(kept), **({"full": full} if full else {}), **({"say": ASKED.get(week.dialect, ASKED["eg"])["kept"]} if kept else {})}


def asked(week, args) -> tuple[int, dict]:
    """Without --file the messages with their numbers; with it the card of the questions they come to; with --keep, those questions on the record."""
    said, names = read_messages(args.messages, args.mine)
    said = [line for line in map(clean, said) if re.search(r"[^\W\d_]", line)]
    texts, posts = said[-MESSAGES:], made(week)
    older = len(said) - len(texts)
    if not texts:
        return 1, {"problems": [{"slot": "messages", "problem": "there are no words in this file"}]}
    if args.file is None:
        if args.keep:
            raise P.Fail("E_USAGE", "--keep needs --file with the questions they saw", P.EXIT_USAGE)
        return 0, {"total": len(texts), **({"older": older} if older else {}), **({"names": names} if names else {}),
                   "messages": {str(n): line for n, line in enumerate(texts, 1)},
                   "posts": [{"post": name, "title": title, "date": day} for name, (title, day) in list(posts.items())[:40]]}
    groups, wrong = read_groups(P.read_json_file(args.file, "questions file"), len(texts), posts)
    if wrong:
        return 1, {"problems": wrong}
    if args.keep:
        week.after = lambda: keep(week, [g["question"] for g in groups if not g.get("post")])      # brand_io.py takes the brand's lock itself
        return 0, {}
    return 0, {"card": card(week, groups, texts, older, posts)}


# ------------------------------------------------------------------ what to photograph
def places(week, slot: dict) -> dict:
    """Where a photo of theirs can stand in one post: {"day", "date", "title", "places"}, and under "why" what keeps one off its other slides."""
    spec = week.post(slot) / "spec.json"
    if not spec.is_file():
        return {"problem": "its words are not written yet, and they say what there is to photograph; --day names the posts that have theirs"}
    code, out, why = week.tool("carousel-design", "draw", "photo", "--spec", spec, "--brand", week.file)
    if code or "places" not in out:
        return {"problem": why or f"draw.py ended with {code}"}
    order = [s["id"] for s in P.read_json_file(spec, "post")["slides"]]
    return {"day": P.weekday_code(date.fromisoformat(slot["date"])), "date": week.day(slot["date"]), "title": flat(slot["title"]), "places": out["places"],
            "why": {r["slide"]: r["why"] for r in out.get("rest") or []}, "order": order}


def read_shots(data, posts: dict[str, dict]) -> tuple[list[tuple], list[dict]]:
    """(what it shows, [(day, slide, shape)]) for each photo of the list, and what is wrong with them: each has a place that takes it, and no place has two."""
    if not (isinstance(data, list) and data and all(isinstance(s, dict) and set(s) == {"shot", "for"} and isinstance(s["for"], dict) and s["for"]
                                                    and all(isinstance(v, str) for v in s["for"].values()) for s in data)):
        raise P.Fail("E_USAGE", 'the list must be [{"shot": what the photo shows, "for": {"sun": "s01", "thu": "s03"}}]', P.EXIT_USAGE)
    shots, wrong, taken, seen = [], [], {}, {}
    if len(data) > SHOTS:
        wrong.append({"slot": "list", "problem": f"{len(data)} photos are no longer one sitting: {SHOTS} at most, and one photo may serve several days"})
    for n, row in enumerate(data, 1):
        shot, at = flat(row["shot"]).rstrip("."), []
        key = cstext.skeleton(shot)
        problems = [] if shot else ['needs its "shot": what the photo shows']
        problems += [f"its shot is longer than {SHOT} letters"] if len(shot) > SHOT else []
        problems += [f"is the same photo as {seen[key]}: name both days in one"] if key in seen else []
        seen.setdefault(key, n)
        for day, sid in row["for"].items():
            post = posts.get(day)
            found = next((p for p in (post or {}).get("places", []) if p["slide"] == sid), None)
            if not post:
                problems.append(f"no post on {day}")
            elif not found:
                problems.append(f"{day} {sid}: {post['why'][sid]}" if sid in post["why"] else f"{day} has no slide {sid}")
            elif (day, sid) in taken:
                problems.append(f"{day} {sid} has photo {taken[day, sid]} already")
            else:
                taken[day, sid] = n
                at.append((day, sid, found["shape"]))
        if sum(posts[day]["order"][0] == sid for day, sid, _ in at) > 1:
            problems.append("is on two covers: each cover of the week shows a photo of its own")
        wrong += [{"slot": f"photo {n}", "problem": p} for p in problems]
        shots.append((shot, at))
    return shots, wrong


def shot_card(week, shots: list[tuple], posts: dict[str, dict]) -> str:
    w = SHOOT.get(week.dialect, SHOOT["eg"])
    lines, used = [w["head"][min(len(shots), 3) - 1].format(n=len(shots)), ""], set()
    for n, (shot, at) in enumerate(shots, 1):
        ways = {shape for _, _, shape in at} & {"wide", "tall"}
        rows = [f"{n}. **{shot}**" + (f" ({w['both' if len(ways) > 1 else ways.pop()]})" if ways else "")]
        for day, sid, _ in sorted(at, key=lambda place: list(posts).index(place[0])):
            place = posts[day]["order"].index(sid)
            rows.append("   " + w["slide" if place else "cover"].format(day=posts[day]["date"], n=place + 1))
            used.add(day)
        lines += [row + "  " for row in rows[:-1]] + rows[-1:]
    without = [post["date"] for day, post in posts.items() if day not in used]
    if without:
        lines += ["", w["without"].format(days=", ".join(without) if week.lang == "en" else "، ".join(without))]
    return cstext.convert_digits("\n".join([*lines, "", w["tip"] + " " + w["send"]]), week.digits)


def shoot(week, slots: list[dict], args) -> tuple[int, dict]:
    """Without --file the slides of the week's posts a photo of theirs can stand on; with it the card of the photos to take."""
    with ThreadPoolExecutor(max_workers=len(slots)) as pool:
        found = list(pool.map(lambda slot: places(week, slot), slots))
    wrong = [{"slot": slot["id"], "problem": post["problem"]} for slot, post in zip(slots, found) if "problem" in post]
    if wrong:
        return 1, {"problems": wrong}
    if args.file is None:
        return 0, {"posts": [{k: post[k] for k in ("day", "date", "title", "places")} for post in found]}
    posts = {post["day"]: post for post in found}
    shots, wrong = read_shots(P.read_json_file(args.file, "list of photos"), posts)
    return (1, {"problems": wrong}) if wrong else (0, {"card": shot_card(week, shots, posts)})


if __name__ == "__main__":
    import argparse
    from _cs import paths
    paths.ensure_utf8_stdio()
    argparse.ArgumentParser(usage="python week.py asked|shoot ... (this file is a part of week.py)").parse_args()
