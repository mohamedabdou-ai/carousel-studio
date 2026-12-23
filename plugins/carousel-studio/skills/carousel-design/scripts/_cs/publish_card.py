"""The pre-publish card and the reasons it is refused (CONTRACT 8.10). Built from the handoff plus live creator confirmations; at the moment it is shown
everything on it is compared with its source again. Every refusal is a plain sentence for the creator with its next step."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from . import CSError, claims, paths, qa
from .text import format_number
from .publish import (approval_problems, blocking_claims, count_chars, explain, handoff_differs, handoff_problem, kit_state, load_handoff, recheck_kit, route_line, say,
                      _mb, _num, _digits, now_iso, post_paths)

CARD_CAPTION_SHOWN = 900          # characters of the caption the card shows before it says it is cut
CARD_ALT_SHOWN = 200
PLATFORM_NAMES = {"instagram": "Instagram", "facebook": "Facebook", "threads": "Threads", "tiktok": "TikTok", "youtube": "YouTube", "linkedin": "LinkedIn",
                  "x": "X", "pinterest": "Pinterest", "bluesky": "Bluesky"}


_UNREAD = object()


def refusals(post_dir, spec: dict, brand, dialect: str, now=None, *, for_approval=False, handoff=_UNREAD) -> list[dict]:
    """Every reason the card cannot be shown, each as ``{code, message, step}``: the message is for the creator, the step for the assistant."""
    out = []

    def add(code, step, **values):
        out.append({"code": code, "message": say("refusals", code, dialect, **values), "step": step})

    for code in approval_problems(spec, brand, post_dir):
        if for_approval and code in ("approval-script-missing", "approval-script-stale", "approval-design-missing", "approval-design-stale"):
            continue
        kind = code.split("-")[1]
        add(code, "spec_edit.py --spec <post>/spec.json --brand <brand> approve %s (after the creator says so in chat)" % kind)
    blocking = blocking_claims(spec, brand)
    if blocking:
        add("claim-blocking", "spec_edit.py claim list; source the figure, or the creator vouches for it with claim attest --creator --words", n=_num(len(blocking), spec))
    state = kit_state(post_dir, spec, brand, now=now)
    if state["state"] == "missing":
        add("kit-missing", "publish_kit.py export")
    elif state["state"] == "stale":
        add("kit-stale", "publish_kit.py export")
    elif state["state"] == "red":
        why = ("; " if dialect == "en" else "؛ ").join(explain(c, dialect, spec) for c in state["reasons"] if c["state"] == "red")
        add("kit-red", "fix what the manifest lists, then publish_kit.py export", why=why)
    elif state["state"] == "pending":
        add("kit-pending", "publish_kit.py alt-brief, write the alt text from the exported slides, then publish_kit.py alt")
    else:
        again = recheck_kit(post_dir, spec, brand, state["manifest"])          # the content checks again, not only the hashes
        if again:
            add("kit-red", "fix what the manifest lists, then publish_kit.py export", why=("; " if dialect == "en" else "؛ ").join(explain(c, dialect, spec) for c in again))
            return out
        if handoff is _UNREAD:
            handoff = load_handoff(post_dir)
        problem = handoff_problem(post_dir, handoff, state["manifest"])
        if problem:
            code, values = problem
            add(code, "publish_kit.py handoff", **values)
        else:
            what = handoff_differs(post_dir, spec, brand, handoff)
            if what:
                add("handoff-source", "publish_kit.py handoff", what=say("sources", what, dialect))
    return out


def render_card(handoff: dict, dialect: str, spec=None, *, for_approval=False) -> dict:
    """The card, built from the handoff and current claim decisions. One message, compact: the slide list and the per-file alt text are counts, rows with nothing
    to show are left out, the caption is shown in full unless it passes CARD_CAPTION_SHOWN characters, and then the cut is marked and the full
    count given. Nothing on it is an internal code: no revision number, no hash."""
    L = lambda key, **v: say("labels", key, dialect, **v)
    spec_like = {"locale": {"digits": _digits(spec)}}
    num = lambda v: _num(v, spec_like)
    arabic = dialect != "en"
    files, route = handoff["files"], handoff.get("route")
    video = bool(files) and files[0]["kind"] == "video"
    single = handoff["post"]["format"] == "single"
    unit = say("units", "mb", dialect)
    handle = ((handoff.get("account") or {}).get("handle") or "").strip()
    account = ("@" + handle) if handle else L("accountNone")
    staging = ""
    if route and route["kind"] == "tool" and route.get("staging") is not None:      # shown only when the creator set it
        staging = L("stagingYes" if route["staging"] else "stagingNo")
    names = ("، " if arabic else ", ").join(PLATFORM_NAMES.get(p["name"], p["name"]) for p in handoff.get("platforms") or [{"name": "instagram"}])
    platform_line = "%s%s %s" % (names, "،" if arabic else ",", L("kindSingle") if single else L("kindCarousel"))
    caption = handoff["caption"]
    body, tags = caption["text"], handoff.get("hashtags") or []
    lines_of = body.split("\n")
    if tags and lines_of and lines_of[-1].split() == list(tags):
        body = "\n".join(lines_of[:-1]).rstrip()                   # the hashtags have their own line below
    cut = not for_approval and count_chars(body) > CARD_CAPTION_SHOWN
    if cut:
        body = body[:CARD_CAPTION_SHOWN].rsplit(" ", 1)[0].rstrip() + "\n" + L("captionCut", shown=num(CARD_CAPTION_SHOWN), chars=num(caption["chars"]))
    total = sum(f["bytes"] for f in files)
    lines = [L("title"), "", L("platformAccount", platform=platform_line, account=account),
             L("routeLine", route=route_line(route, dialect), staging=staging)]
    if single:
        lines.append(L("filesLineSingle", w=num(files[0]["width"]), h=num(files[0]["height"]), mb=_mb(total, spec_like, dialect), unit=unit))
    else:
        lines.append(L("filesLine", n=num(len(files)), first=L("firstVideo") if video else L("firstImage"), w=num(files[-1]["width"]), h=num(files[-1]["height"]),
                       mb=_mb(total, spec_like, dialect), unit=unit))
    lines += ["", "%s:" % L("caption", chars=num(caption["chars"])), body, ""]
    if tags:
        lines.append("%s: %s" % (L("hashtags", n=num(len(tags))), " ".join(tags)))
    if handoff.get("firstComment"):
        lines.append("%s: «%s»" % (L("firstComment"), handoff["firstComment"]["text"]))
    if handoff.get("commentKeyword"):
        lines.append("%s: «%s»" % (L("commentKeyword"), handoff["commentKeyword"]))
    whole = handoff["altText"]["whole"]
    shown = whole if count_chars(whole) <= CARD_ALT_SHOWN else whole[:CARD_ALT_SHOWN].rsplit(" ", 1)[0].rstrip("،, ") + "…"
    lines.append("%s: %s" % (L("alt"), L("altValue", chars=num(count_chars(whole)), whole=shown)))
    schedule = handoff.get("schedule") or {"mode": "now"}
    when = L("whenNow") if schedule["mode"] == "now" else L("whenAt", at=schedule["at"], tz=schedule["timezone"])
    stamp = handoff["kit"]["exportedAt"]
    try:
        exported_at = datetime.fromisoformat(stamp)
        if exported_at.tzinfo is None:
            raise ValueError("missing offset")
        export_zone = None  # with no schedule, use the device's local zone at the export instant
        if schedule["mode"] == "scheduled":
            try:
                export_zone = ZoneInfo(schedule["timezone"])
            except ZoneInfoNotFoundError:
                # Some standalone Python installs have no regional time-zone database.
                export_zone = datetime.fromisoformat(schedule["at"]).tzinfo
                if export_zone is None:
                    raise ValueError("scheduled time is missing its offset")
        exported = exported_at.astimezone(export_zone).isoformat(sep=" ", timespec="minutes")
    except (TypeError, ValueError, OverflowError) as exc:
        raise CSError("E_SCHEMA", "the handoff's kit.exportedAt needs a date, time and UTC offset; rebuild the handoff") from exc
    lines.append(L("whenLine", when=when, exported=format_number(exported, _digits(spec))))
    aside = handoff.get("claimsSetAside") or []
    tail = []
    if aside:
        items = ("، " if arabic else ", ").join(("«%s»" if arabic else "\"%s\"") % a["text"] for a in aside[:3])
        tail.append(L("quietClaims", items=items))
    # A confirmation can come after the handoff was built. Show the claim from the current post, never the creator's private reply.
    rows = [c for c in (spec or {}).get("claims") or [] if isinstance(c, dict)]
    confirmed = [c for c in rows if qa.creator_attested(c)]
    if confirmed:
        fields = claims.present_texts(spec, lines=True)
        live = [c["text"] for c in confirmed if " ".join(c["text"].split()) in
                qa.live_attestations(rows, c["where"], fields.get(c["where"], ""))]
        if live:
            items = ("، " if arabic else ", ").join(("«%s»" if arabic else "\"%s\"") % t for t in live[:3])
            tail.append(L("creatorClaims", items=items))
    never = (route or {}).get("never") or []
    if never:
        tail.append(L("never", list=("؛ " if arabic else "; ").join(never)))        # his own words, under his own label
    ask = "approve" if for_approval else "ask"
    if not route or route["kind"] == "manual":
        ask += "Manual"
    elif for_approval and route.get("staging"):
        ask = "approveDraft"
    lines += [""] + tail + [L(ask)]
    return {"text": "\n".join(lines), "captionChars": caption["chars"], "truncated": cut}


def _card_code(handoff, text, at):
    # Includes both checked fingerprints, the complete posting order, account, route and schedule.
    # Approving bumps the live spec revision, which is deliberately not an input.
    payload = json.dumps([handoff, text, at], ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:12]


def new_card_required(dialect, found=None):
    line = say("labels", "newCard", dialect)
    return {"ok": False, "text": line, "refusals": found or [{"code": "card-changed", "message": line, "step": "publish_kit.py card --for-approval"}]}


def card(post_dir, spec: dict, brand, dialect: str, now=None, *, for_approval=False, same=None) -> dict:
    """Regular cards require both approvals. Only the delivery preview may precede them.
    A matching code checks a local snapshot, never the creator's permission."""
    handoff = load_handoff(post_dir)
    found = refusals(post_dir, spec, brand, dialect, now, for_approval=for_approval and same is None, handoff=handoff)
    if found:
        if same is not None:
            return new_card_required(dialect, found)
        return {"ok": False, "text": "\n".join("• " + r["message"] for r in found), "refusals": found}
    delivery = for_approval or same is not None
    if delivery:
        file = post_paths(post_dir)["publish"] / "card.json"
        paths.confine(file, post_dir, "the delivery card")
    if same is not None:
        # Compare the handoff before formatting it. A partially edited time or comment must never become a send.
        try:
            saved = paths.read_json(file, strict_keys=True)
        except (ValueError, OSError):
            return new_card_required(dialect)
        if (not isinstance(saved, dict) or set(saved) != {"code", "text", "at"}
                or not all(isinstance(v, str) for v in saved.values())
                or same != saved["code"] or same != _card_code(handoff, saved["text"], saved["at"])):
            return new_card_required(dialect)
    built = render_card(handoff, dialect, spec, for_approval=delivery)
    result = {"ok": True, **built, "refusals": [], "exportedAt": handoff["kit"]["exportedAt"]}
    if same is not None:
        if saved["text"] != built["text"]:
            return new_card_required(dialect)
        result["code"] = same
    elif for_approval:
        at = now or now_iso()
        result["code"] = _card_code(handoff, built["text"], at)
        paths.write_json(file, {"code": result["code"], "text": built["text"], "at": at})
    return result
