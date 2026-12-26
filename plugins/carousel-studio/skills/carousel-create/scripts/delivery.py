#!/usr/bin/env python3
"""Compose a one-message handoff from this post. --format json separates the message from the files to attach. --sources: only where its figures come from."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _cs import usage  # noqa: E402  first: it also sees a failure to load the rest
from _cs import CSError, claims, paths, publish, qa, text  # noqa: E402

paths.ensure_utf8_stdio()

# These lines are chat copy. The creator's caption and the publishing card are copied verbatim.
LINES = {
    "eg": dict(ready="البوست جاهز في {n} سلايدات", moving="من ضمنها غلاف متحرك", alt="عنوانين تانيين للغلاف", source="مصدر", own="كلامك",
               left="شلت من البوست", look="الشكل عاجبك؟ «ثبّت الشكل ده» يحفظه للبوستات الجاية.",
               note="للمراجعة", caption="الكابشن", save="الملفات جاهزة للحفظ من الاستوديو، وأي تعديل ممكن."),
    "gulf": dict(ready="المنشور جاهز في {n} سلايدات", moving="من ضمنها غلاف متحرك", alt="عنوانين بديلة للغلاف", source="مصدر", own="كلامك",
                 left="شلت من المنشور", look="عجبك الشكل؟ «ثبّت هالشكل» يحفظه للمنشورات الجاية.",
                 note="للمراجعة", caption="الكابشن", save="الملفات جاهزة للحفظ من الاستوديو، وأي تعديل ممكن."),
    "levant": dict(ready="البوست جاهز بـ{n} سلايدات", moving="من ضمنها غلاف متحرّك", alt="عنوانين تانين للغلاف", source="مصدر", own="كلامك",
                   left="شلت من البوست", look="عجبك الشكل؟ «ثبّت هالشكل» بيحفظه للبوستات الجاية.",
                   note="للمراجعة", caption="الكابشن", save="الملفات جاهزة للتنزيل من الاستوديو، وفينا نعدّلها."),
    "msa-white": dict(ready="المنشور جاهز في {n} شرائح", moving="منها غلاف متحرك", alt="عنوانان آخران للغلاف", source="مصدر", own="كلامك",
                      left="حذفت من المنشور", look="هل أعجبك الشكل؟ عبارة «ثبّت هذا الشكل» تحفظه للمنشورات المقبلة.",
                      note="للمراجعة", caption="وصف المنشور", save="الملفات جاهزة للحفظ من الاستوديو، ويمكن طلب تعديلات."),
    "en": dict(ready="Your {n} slides are ready", moving="including the animated cover", alt="Two other cover headlines", source="Source for",
               own="your own words", left="Left out", look="Like this look? Say “Save this look” to keep it.",
               note="Worth a look", caption="Caption", save="Save the files from Studio or tell me what to change."),
}

INTERNAL = re.compile(r"(?:\b(?:BLOCK|FIX|PASS|SHIP|cs-[a-z-]+|s\d\d|[A-Z]{1,4}\d+\.[\w.-]+)\b|[A-Za-z]:[\\/]|(?:^|\s)(?:/|\.\.?/)|\S+\.(?:json|md|png|mp4|jpe?g|webp|pdf|py|html)\b)")
LATIN = re.compile(r"[A-Za-z][A-Za-z0-9._+-]*")
URL = re.compile(r"https?://[^\s<>«»]+", re.I)
UNSAFE_LINE = re.compile(r"[\r\n\v\f\x1c-\x1e\x85\u061c\u200e\u200f\u2028-\u202e\u2066-\u2069]")


def plain(value):
    return isinstance(value, str) and bool(value.strip()) and not INTERNAL.search(value) and not UNSAFE_LINE.search(value)


def short_source(source):
    for key in ("title", "location", "label"):
        label = source.get(key)
        if plain(label) and not URL.search(label):
            return " ".join(label.split())[:60]
    url = source.get("url") or source.get("ref") or ""
    return (urlsplit(url).hostname or "").removeprefix("www.") if url.startswith(("http://", "https://")) else ""


def figures(spec):
    """Yield (field, figure, short source). None means missing evidence. Empty label means the creator's words."""
    env = claims.numeric_env(spec)
    records = spec.get("claims") or []
    sources = {s["id"]: s for s in spec.get("sources") or [] if s.get("verified") is not False}
    slides = {s["id"]: s for s in spec.get("slides") or []}
    fields = claims.present_texts(spec, lines=True)
    for slide in slides.values():
        if slide.get("bridge"):
            fields[slide["id"] + ".bridge"] = slide["bridge"]
    for where, words in fields.items():
        slide = slides.get(where.split(".")[0], {})
        stat = slide.get("number") or {}
        linked = list(slide.get("sourceIds") or [])
        hits = qa.find_claims(words, *env)
        if where.endswith(".number") and stat.get("value"):
            linked.append(stat.get("sourceId"))
            hits = [{"text": words, "value": qa.norm_number(stat["value"])}]
        rows = [r for r in records if r.get("where") == where and r.get("text") and
                " ".join(r["text"].split()) in " ".join(words.split())]
        for row in rows:
            if row.get("kind") in ("number", "price") and row.get("review") != "dismissed" and not qa.find_claims(row["text"], *env):
                for value in sorted(qa.numbers_in(row["text"])):
                    if not any(h["value"] == value for h in hits):
                        hits.append({"text": row["text"], "value": value})
        for hit in hits:
            value = hit["value"]
            matching = [r for r in rows if value in qa.numbers_in(r["text"])]
            label = None
            for row in matching:
                if qa.creator_attested(row) and value in qa.numbers_in(row["creatorWords"]):
                    label = ""
                    break
                src = row.get("source") or {}
                if row.get("status") in ("official", "third-party") and (src.get("url") or (src.get("title") and src.get("quote"))):
                    if not src.get("quote") or value in qa.numbers_in(src["quote"]):
                        label = short_source(src) or None
                        if label:
                            break
            if label is None:
                for sid in linked if slide else sources:
                    src = sources.get(sid)
                    if not src or value not in qa.numbers_in(qa.source_material(src)):
                        continue
                    if src.get("kind") == "user":
                        if value in qa.numbers_in(src.get("ref", "")):
                            label = ""
                    elif src.get("verified") or src.get("kind") in ("ownData", "calc"):
                        label = short_source(src) or None
                    if label is not None:
                        break
            yield where, hit["text"], label


def evidence(spec, dialect, no_card):
    """For the page of a week: the source of each figure and claim that stands in the post, and every warning that came with one. The publishing
    card names what the creator vouched for and what was set aside, so without a card that is said here too."""
    en, copy, grouped, notes = dialect == "en", LINES[dialect], {}, []
    quoted = lambda words: ("“%s”" if en else "«%s»") % words.strip(" .،")      # a bare figure before a colon trades places with it in Arabic
    fields = {where: " ".join(words.split()) for where, words in claims.present_texts(spec, lines=True).items()}
    rows = [r for r in spec.get("claims") or [] if r.get("text") and " ".join(r["text"].split()) in fields.get(r.get("where"), "")]
    aside, rows = [r for r in rows if r.get("review") == "dismissed"], [r for r in rows if r.get("review") != "dismissed"]
    found = [(figure, label, where) for where, figure, label in figures(spec)]
    for row in rows:
        named = short_source(row.get("source") or {}) if row.get("status") in ("official", "third-party") else ""
        if row.get("caveat"):
            notes.append(f"{named}: {row['caveat']}" if named else row["caveat"])
        if not any(label is not None and where == row["where"] and figure in row["text"] for figure, label, where in found):
            found.append((row["text"], "" if qa.creator_attested(row) else named or None, row["where"]))
    for what, label, _ in found:
        if label or no_card and label == "":
            grouped.setdefault(label or copy["own"], {})[quoted(what)] = None
    comma = ", " if en else "، "
    lines = ["%s %s: %s" % (copy["source"], comma.join(values), label) for label, values in grouped.items()]
    if no_card and aside:
        lines.append(publish.say("labels", "quietClaims", dialect, items=comma.join(quoted(r["text"]) for r in aside)))
    return {"sources": lines, "notes": list(dict.fromkeys(notes))}


def chat_line(prefix, value, english, tail="للمراجعة", *, headline=False):
    """Split at the words between names. Never insert bidi controls or change the stored headline."""
    if not isinstance(value, str) or UNSAFE_LINE.search(value):
        raise ValueError("Use a single line without bidi controls for " + prefix)
    value = " ".join(qa.strip(value).split())
    if not value:
        raise ValueError("Missing text for " + prefix)
    if not headline:
        blocked = [word for word in value.split() if INTERNAL.search(word)]
        if blocked or URL.search(value):
            raise ValueError("Use plain wording for %s. Remove %s" % (prefix, ", ".join(blocked) or "the URL"))
    if english:
        return value if headline else prefix + " — " + value
    if headline:
        if not LATIN.search(value):
            return "«%s»" % value
        # Preserve a single Latin phrase inside an Arabic frame, even at either edge.
        if not re.search(r"[\u0621-\u064a]", value):
            return "عنوان «%s» للغلاف" % value
        prefix = "عنوان" if re.match(r"^[^ء-ي]*[A-Za-z]", value) else ""
    pieces, start, last = [], 0, None
    for match in LATIN.finditer(value):
        if last:
            pieces.append(value[start:last.end()])
            start = last.end()
        last = match
    pieces.append(value[start:])
    lines = []
    for i, piece in enumerate(pieces):
        label = "وتكملته" if i else prefix
        last_word = re.sub(r"[\W_]+$", "", piece)
        suffix = " " + tail if re.search(r"[A-Za-z0-9]$", last_word) and LATIN.search(piece) else ""
        lines.append(("%s «%s»%s" % (label, piece.strip(), suffix)).strip())
    return "\n".join(lines)


def studio_address(value):
    error = "Pass an http(s) link or an existing local .html path or file:// URL on one line with --studio"
    if not isinstance(value, str) or UNSAFE_LINE.search(value):
        raise ValueError(error)
    if URL.fullmatch(value) and urlsplit(value).hostname:
        return value
    if value.lower().startswith("file://"):
        uri = urlsplit(value)
        if uri.netloc.lower() not in ("", "localhost") or uri.query or uri.fragment:
            raise ValueError(error)
        value = unquote(uri.path, errors="strict")
        if sys.platform == "win32":
            value = re.sub(r"^/([a-zA-Z]:/)", r"\1", value)
    if UNSAFE_LINE.search(value) or value.replace("\\", "/").startswith("//"):
        raise ValueError(error)
    file = Path(value).resolve()
    if file.suffix.lower() != ".html" or not file.is_file():
        raise ValueError(error)
    return str(file)


def note_words(value, dialect):
    """Only the assistant's notes use the UI slide noun, and only where it names a slide. Leave quoted post copy intact: a SIM card is «شريحة» too."""
    if dialect == "msa-white":
        return re.sub(r"\b([وف]?(?:ال|بال|لل|ب|ل)?)سلايد(ات)?\b",
                      lambda m: m[1] + ("شرائح" if m[2] else "شريحة"), value)
    if dialect in ("eg", "gulf", "levant"):
        return re.sub(r"\b([وف]?(?:ال|بال|لل|ب|ل)?)شر(يحة|ائح)\b(?=\s+(?:رقم\s+)?(?:[0-9٠-٩]|ال(?:أول|اول|ثان|تان|ثالث|تالت|رابع|خامس|سادس|سابع|ثامن|تامن|تاسع|عاشر|أخير|اخير|غلاف|ختام|خاتمة)))",
                      lambda m: m[1] + ("سلايدات" if m[2] == "ائح" else "سلايد"), value)
    return value


still_cover = publish.still_cover


def compose(post, brand, studio=None, no_card=False):
    spec = paths.read_json(post / "spec.json")
    ext = spec.get("ext") or {}
    dialect = publish.dialect_of(spec, brand)
    en, copy = dialect == "en", LINES[dialect]
    studio = studio or (spec.get("meta") or {}).get("studioUrl")
    if studio:
        studio = studio_address(studio)
    card = None if no_card else publish.delivery_text(post, spec, brand, dialect)
    kit = post / "kit"
    # The phone contact sheet carries internal plan labels. Prefer the clean sheet made from this export.
    sheet = post / "slides.png"
    contact = kit / "contact-sheet.png"
    if not sheet.is_file() or (contact.is_file() and sheet.stat().st_mtime_ns < contact.stat().st_mtime_ns):
        sheet = contact
    clip = kit / "3x4/01-cover.mp4"
    still = still_cover(spec, brand)
    moving = not still and (publish.expects_video(spec) if no_card else clip.is_file())
    pictures = [] if no_card else [str(p) for p in ((sheet, clip) if moving else (sheet,)) if p.is_file()]
    ready = copy["ready"].format(n=len(spec["slides"]))
    lines = [ready + ((", " if en else "، ") + copy["moving"] if moving else "") + "."]
    alternates = (spec.get("hook") or {}).get("alternates") or []
    if len(alternates) < 2:
        raise ValueError("Keep two scored alternatives in hook.alternates before delivery")
    lines.append(copy["alt"])
    for alt in alternates[:2]:
        headline = alt if isinstance(alt, str) else alt.get("cover") or alt.get("text")
        lines.append(chat_line(copy["alt"], headline, en, "للغلاف", headline=True))
    grouped = {}
    for where, figure, label in figures(spec):
        if label is None:
            raise ValueError("Source or remove %s in %s before delivery" % (figure, where))
        grouped.setdefault(label or copy["own"], {})[figure] = None
    for label, values in grouped.items():
        nums = (", " if en else "، ").join(values)
        lines.append(chat_line(copy["source"] + " " + nums, label, en, "المذكور"))
    caveats = [r["caveat"] for r in spec.get("claims") or [] if r.get("caveat") and r.get("review") != "dismissed"]
    left = [note_words(item, dialect) for item in ext.get("leftOut") or []]
    for key, items in (("left", left), ("note", caveats)):
        if items:
            lines.append(chat_line(copy[key], (" · ".join(dict.fromkeys(items))), en))
    if ext.get("lookDraft") is True:
        lines.append(copy["look"])
    notes = ext.get("openNotes") or []
    if not isinstance(notes, list) or len(notes) > 3:
        raise ValueError("Resolve extra findings before delivery. Keep at most three plain notes.")
    for note in notes:
        lines.append(chat_line(copy["note"], note_words(note, dialect), en))
    digits = (spec.get("locale") or {}).get("digits", "western")
    lines = [text.convert_digits(line, digits) for line in lines]
    if studio:
        lines.insert(1, studio)
    if card:
        lines.append(card)
    else:
        lines.extend([copy["caption"], qa.assemble_caption(spec), copy["save"]])
    return {"message": "\n".join(lines), "attachments": pictures}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--post", type=Path, required=True)
    parser.add_argument("--brand", type=Path, required=True)
    parser.add_argument("--studio", help="Studio link, local .html path or file:// URL (defaults to spec.meta.studioUrl)")
    parser.add_argument("--no-card", action="store_true", help="Studio-only handoff, without local attachments or a publishing card")
    parser.add_argument("--sources", action="store_true", help="only the source of each figure and claim, and what came with one, for the page of a week")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args(argv)
    try:
        brand = paths.read_json(args.brand)
        if args.sources:
            spec = paths.read_json(args.post / "spec.json")
            data = evidence(spec, publish.dialect_of(spec, brand), args.no_card)
            said = "\n".join([*data["sources"], *data["notes"]])
        else:
            data = compose(args.post, brand, args.studio, args.no_card)
            said = data["message"]
    except (OSError, ValueError, KeyError, TypeError, CSError) as exc:
        print("Cannot prepare delivery: %s" % exc, file=sys.stderr)
        return 65
    print(json.dumps(data, ensure_ascii=False) if args.format == "json" else said)
    return 0


if __name__ == "__main__":
    sys.exit(usage.run(main))
