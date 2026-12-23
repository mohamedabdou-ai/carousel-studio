#!/usr/bin/env python3
"""Compose a one-message handoff from this post. --format json separates the message from the files to attach."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _cs import CSError, claims, paths, publish, qa, text  # noqa: E402

paths.ensure_utf8_stdio()

# These lines are chat copy. The creator's caption and the publishing card are copied verbatim.
LINES = {
    "eg": dict(ready="جهزت لك {n} سلايدات", moving="وغلاف متحرك", alt="عنوانين تانيين للغلاف لو حبيت:", source="مصدر", own="كلامك",
               left="شلت من البوست", look="ده شكل اقترحته ليك. عاجبك؟ قول: ثبّت الشكل ده",
               note="خد بالك", link="شوف البوست في الاستوديو", caption="الكابشن",
               send="ولو عايز تغيّر حاجة، قولي.", save="احفظ الملفات من الاستوديو، أو قولي عايز تغيّر إيه."),
    "gulf": dict(ready="جهزت لك {n} سلايدات", moving="وغلاف متحرك", alt="هذي عنوانين للغلاف إذا حبيت تغيّر:", source="مصدر", own="كلامك",
                 left="شلت من المنشور", look="اقترحت لك هالشكل. عجبك؟ قل «ثبّت هالشكل».",
                 note="انتبه", link="شوف المنشور في الاستوديو", caption="الكابشن",
                 send="وإذا تبي تعدّل شي، قل لي.", save="احفظ الملفات من الاستوديو، أو قل لي وش تبي تغيّر."),
    "levant": dict(ready="جهزتلك {n} سلايدات", moving="وغلاف متحرك", alt="وهدول عنوانين تانين للغلاف إذا بتحب:", source="مصدر", own="كلامك",
                   left="شلت من البوست", look="اقترحتلك هالشكل. عجبك؟ قول «ثبّت هالشكل».",
                   note="دير بالك", link="شوف البوست بالاستوديو", caption="الكابشن",
                   send="وإذا بدك تغيّر شي، خبرني.", save="نزّل الملفات من الاستوديو، أو خبرني شو بدك تغيّر."),
    "msa-white": dict(ready="جهزت لك {n} شرائح", moving="وغلافًا متحركًا", alt="عنوانان آخران للغلاف إن أحببت:", source="مصدر", own="كلامك",
                      left="حذفت من المنشور", look="اقترحت هذا الشكل. هل أعجبك؟ قل «ثبّت هذا الشكل».",
                      note="للمراجعة", link="راجع المنشور في الاستوديو", caption="الكابشن",
                      send="وإن أردت تعديل شيء، فأخبرني.", save="احفظ الملفات من الاستوديو أو أخبرني بما تريد تغييره."),
    "en": dict(ready="Your {n} slides are ready", moving="with an animated cover", alt="Two other cover headlines:", source="Source for",
               own="your own words", left="Left out", look="Here’s a look I suggest. If you like it, say “Save this look”.",
               note="Worth a look", link="Review the post in Studio", caption="Caption",
               send="Tell me if you’d like any changes.", save="Save the files from Studio or tell me what to change."),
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
    """Only the assistant's notes use the UI slide noun. Leave quoted post copy intact."""
    if dialect == "msa-white":
        return re.sub(r"\b([وف]?(?:ال|بال|لل|ب|ل)?)سلايد(ات)?\b",
                      lambda m: m[1] + ("شرائح" if m[2] else "شريحة"), value)
    return value


def still_cover(spec, brand):
    ext = spec.get("ext") or {}
    choice = ext.get("coverKind") or (ext.get("standing") or {}).get("coverKind") or (brand.get("ext") or {}).get("coverKind")
    return choice == "still"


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
    lines = [ready + (" " + copy["moving"] if moving else "") + "."]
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
        lines.extend([copy["link"], studio])
    if card:
        lines.append(card)
    else:
        lines.extend([copy["caption"], qa.assemble_caption(spec)])
    lines.append(copy["send" if card else "save"])
    return {"message": "\n".join(lines), "attachments": pictures}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--post", type=Path, required=True)
    parser.add_argument("--brand", type=Path, required=True)
    parser.add_argument("--studio", help="Studio link, local .html path or file:// URL (defaults to spec.meta.studioUrl)")
    parser.add_argument("--no-card", action="store_true", help="Studio-only handoff, without local attachments or a publishing card")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args(argv)
    try:
        data = compose(args.post, paths.read_json(args.brand), args.studio, args.no_card)
    except (OSError, ValueError, KeyError, TypeError, CSError) as exc:
        print("Cannot prepare delivery: %s" % exc, file=sys.stderr)
        return 65
    print(json.dumps(data, ensure_ascii=False) if args.format == "json" else data["message"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
