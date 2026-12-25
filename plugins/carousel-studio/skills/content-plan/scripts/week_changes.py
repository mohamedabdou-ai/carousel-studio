"""week_changes.py - what the creator changed on the page of their week by writing under a slide. A part of week_review.py, not a command of its own.

The page keeps every answer in its own data, one document per post: {"v": the version of the post they looked at, "at": when they answered,
"made": [{"key": the slide or "caption", "note": their words, "change": what the page made of them, "at", "by"}], "by": the page it is from,
"read": {another page that was open somewhere: the time of its newest answer that is in this one}}. An answer that was copied carries the same
rows in its last line. A change is in the shape spec_edit.py apply reads, and holds other words and places, nothing else.
"""
from __future__ import annotations

import json
from pathlib import Path

from _cs import paths

WORDS = ("kicker", "headline", "sub", "title", "body", "bridge", "attribution")
ROWS = {"items": ("title", "text"), "sides": ("label", "text")}
CAPTION = ("firstLine", "keywordLine", "body", "cta", "hashtags")


# ------------------------------------------------------------------ the rows
def is_row(row) -> bool:
    kinds = {"key": str, "note": str, "change": dict, "at": int}
    return (isinstance(row, dict) and isinstance(row.get("v"), str) and isinstance(row.get("at"), int) and isinstance(row.get("made"), list)
            and all(isinstance(m, dict) and isinstance(m.get("by", ""), str) and all(isinstance(m.get(k), kind) for k, kind in kinds.items()) for m in row["made"])
            and isinstance(row.get("by", ""), str) and isinstance(row.get("read") or {}, dict) and all(isinstance(at, int) for at in (row.get("read") or {}).values()))


def heard(said: dict, row: dict | None) -> dict:
    """What the next page is told of an answer, `row` being what the page's data has: when it was given, its notes, and whose answers it knew. What another
    device did without being heard is still to be done there, however old it is."""
    known = {**(row.get("read") or {}), **({row["by"]: row["at"]} if row.get("by") else {})} if row and row["at"] >= said["at"] > 0 else {}
    return {"at": said["at"], "notes": said["notes"], **({"read": {page: min(at, said["at"]) for page, at in known.items()}} if known else {})}


def had(before: dict, change: dict) -> bool:
    """The answer in `before` had this change in it, or knew that it was taken back."""
    return change["at"] <= (before["read"].get(change["by"], 0) if before.get("read") and change.get("by") else before["at"])


def rows_in(source: Path) -> dict[str, dict]:
    """The page's data as its tool gave it, {slot: row}: the documents on a line each, with or without other lines around them, a list of them, or a folder."""
    found = {}
    for file in sorted(source.glob("*.json")) if source.is_dir() else [source]:
        text = paths.read_text(file)
        try:
            docs = json.loads(text)
        except ValueError:
            docs = [json.loads(line) for line in text.splitlines() if line.startswith("{")]
            if not docs:
                raise
        docs = docs.get("docs", docs) if isinstance(docs, dict) else docs
        for doc in docs if isinstance(docs, list) else [docs]:
            row = doc.get("data", doc) if isinstance(doc, dict) else None
            if is_row(row):
                found[str(doc.get("id") or file.stem)] = row
    return found


def rows_after(text: str) -> tuple[dict[str, dict], list[str]]:
    """The rows in what follows the last line of a copied answer, and the other lines there."""
    found, rest = {}, []
    for line in filter(None, map(str.strip, text.splitlines())):
        try:
            data = json.loads(line) if line.startswith("{") else None
        except ValueError:
            data = None
        if isinstance(data, dict) and data and all(map(is_row, data.values())):
            found.update(data)
        else:
            rest.append(line)
    return found, rest


# ------------------------------------------------------------------ a change
def parts(spec: dict) -> dict:
    """The things of a post a change can be about, laid out as a change is."""
    return {"slides": {s["id"]: s for s in spec["slides"]}, "post": {"captionPack": spec.get("captionPack") or {}}}


def put(now: dict, change: dict) -> dict:
    """`now` with a change on it, as spec_edit.py apply makes it: objects are joined, a null takes a field away, everything else is replaced."""
    out = {k: v for k, v in now.items() if k not in change or change[k] is not None}
    for k, v in change.items():
        if v is not None:
            out[k] = put(out.get(k) if isinstance(out.get(k), dict) else {}, v) if isinstance(v, dict) else v
    return out


def between(now: dict, want: dict) -> dict:
    """The change that makes `want` out of `now`."""
    out = {k: None for k in now if k not in want}
    for k, v in want.items():
        if now.get(k) != v:
            out[k] = between(now[k], v) if isinstance(v, dict) and isinstance(now.get(k), dict) else v
    return out


def fits(now: dict, change: dict) -> bool:
    """Other words where there are words, and where a part stands: all that the page changes. The numbers of a place are the schema's to judge."""
    def said(value) -> bool:
        return isinstance(value, str) and bool(value.strip())

    def reworded(old, new, words) -> bool:
        kept = lambda row: {k: v for k, v in row.items() if k not in words}
        return isinstance(old, dict) and isinstance(new, dict) and kept(old) == kept(new) and all(said(v) for k, v in new.items() if k in words)

    def field(slide: dict, k: str, new) -> bool:
        old = slide.get(k)
        if k == "visual":
            return isinstance(new, dict) and set(new) == {"place"} and isinstance(new["place"], dict)
        if k in WORDS:
            return isinstance(old, str) and (said(new) or new is None and k not in ("headline", "title") and not slide.get("free"))
        if k == "cta":
            return reworded(old, new, ("text",))
        if not isinstance(old, list) or not isinstance(new, list) or len(old) != len(new):
            return False
        return all(map(said, new)) if k == "bullets" else k in ROWS and all(reworded(a, b, ROWS[k]) for a, b in zip(old, new))

    slides, post = change.get("slides", {}), change.get("post", {})
    if not set(change) <= {"slides", "post"} or not isinstance(slides, dict) or not isinstance(post, dict) or not set(post) <= {"captionPack"}:
        return False
    pack = post.get("captionPack", {})
    return (isinstance(pack, dict) and all(k in CAPTION and (said(v) if k != "hashtags" else isinstance(v, list) and all(map(said, v))) for k, v in pack.items())
            and all(sid in now["slides"] and isinstance(new, dict) and all(field(now["slides"][sid], k, v) for k, v in new.items()) for sid, new in slides.items()))


def notes_of(made: list[dict]) -> dict[str, str]:
    """What they wrote, by the slide it is about."""
    out: dict[str, str] = {}
    for m in made:
        out[m["key"]] = f"{out[m['key']]}\n{m['note']}" if m["key"] in out else m["note"]
    return out


if __name__ == "__main__":
    import argparse
    paths.ensure_utf8_stdio()
    argparse.ArgumentParser(usage="python week.py reply ... (this file is a part of week.py)").parse_args()
