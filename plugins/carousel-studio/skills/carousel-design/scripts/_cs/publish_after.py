"""The record after publishing (CONTRACT 8.10): the live post compared with the handoff in one line, its address and date kept."""
from __future__ import annotations

import re

from . import CSError, paths, route as routes
from .publish import folded, load_handoff, now_iso, post_paths, read_json, say, _num


def file_count(count, spec, dialect):
    number = _num(count, spec)
    if dialect == "en":
        return number + (" file" if count == 1 else " files")
    if count == 1:
        return "ملف واحد"
    if count == 2:
        return "ملفان" if dialect == "msa-white" else "ملفين"
    if 3 <= count <= 10:
        return number + " ملفات"
    return number + (" ملفًا" if dialect == "msa-white" else " ملف")


def record_published(post_dir, spec: dict, brand, *, url: str, date: str, live: dict | None = None, now=None, dialect="eg") -> dict:
    """Compares the live post with the handoff in one line, records the address and date in ``published.json`` (the post's record)
    and in the brand's hook history. Does not need the kit to be current: publishing may happen long after the last export."""
    from urllib.parse import urlsplit
    parts = urlsplit(url or "")
    if parts.scheme != "https" or not parts.hostname or "@" in parts.netloc or len(url) > 300 or " " in url:
        raise CSError("E_USAGE", "the address of the live post is a plain https link")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date or ""):
        raise CSError("E_USAGE", "the date is written YYYY-MM-DD")
    if parts.query or parts.fragment:
        if routes.looks_secret(parts.query + " " + parts.fragment):
            raise CSError("E_USAGE", "the address carries something that looks like a key or a token: give the plain address of the post, the plugin stores no secret")
        from urllib.parse import urlunsplit
        url = urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))           # the address is kept without its query
    handoff = load_handoff(post_dir)
    if handoff is None:
        raise CSError("E_CONFLICT", "no publish/handoff.json: the post was not prepared with the kit, so there is nothing to compare or record against")
    diffs, checked = [], False
    if live:
        checked = True
        kinds, want_kinds = live.get("kinds"), [f["kind"] for f in handoff["files"]]
        count = live.get("count", len(kinds) if isinstance(kinds, list) else None)
        if count is not None and count != len(want_kinds):
            diffs.append(("diffCount", {"live": _num(count, spec), "want": _num(len(want_kinds), spec)}))
        elif isinstance(kinds, list) and kinds != want_kinds:
            diffs.append(("diffOrder", {}))
        if isinstance(kinds, list) and kinds and kinds[0] != want_kinds[0] and ("diffOrder", {}) not in diffs:
            diffs.append(("diffCover", {}))
        if live.get("caption") is not None and folded(live["caption"]) != folded(handoff["caption"]["text"]):
            diffs.append(("diffCaption", {}))
        if count is None and kinds is None and live.get("caption") is None:
            checked = False
    pretty = [say("after", k, dialect, **v) if v else say("after", k, dialect) for k, v in diffs]
    video = handoff["files"][0]["kind"] == "video"
    if not checked:
        line = say("after", "unchecked", dialect)
    elif diffs:
        line = say("after", "differs", dialect, what=("، " if dialect != "en" else ", ").join(pretty))
    else:
        line = say("after", "match", dialect, files=file_count(len(handoff["files"]), spec, dialect), cover=say("after", "coverVideo" if video else "coverImage", dialect))
    pp = post_paths(post_dir)
    log = read_json(pp["published"]) if pp["published"].is_file() else {"published": []}
    entry = {"url": url, "date": date, "platform": (handoff["platforms"] or [{"name": "instagram"}])[0]["name"], "kitRevision": handoff["kit"]["revision"],
             "scriptFingerprint": handoff["kit"]["scriptFingerprint"], "designFingerprint": handoff["kit"]["designFingerprint"],
             "comparison": {"checked": checked, "differences": [k for k, _ in diffs]}, "recordedAt": now or now_iso()}
    log["published"] = [e for e in log["published"] if e.get("url") != url] + [entry]
    paths.write_json(pp["published"], log)
    history = "no-brand"
    if brand is not None:
        detail = ((brand.get("ext") or {}).get("hookHistory") or {}).get(spec["id"])
        if detail is None:
            history = "no-entry"
        else:
            detail["published"] = {"url": url, "date": date}
            brand["updatedAt"] = now or now_iso()
            history = "recorded"
    if history == "no-entry":
        line += " " + say("after", "noHistory", dialect)
    return {"line": line, "entry": entry, "hookHistory": history}
