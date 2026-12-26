#!/usr/bin/env python3
"""Schema-checked, revision-aware edits to a finished spec. Intent is saved beside it in spec.edits.json.

Use --help or COMMAND --help. Exit 0/1/2 is the resulting QA status; a saved edit can leave BLOCKs to resolve.
Usage errors (64), malformed input (65), missing files (66), write failures (73) and conflicts (75) never replace the spec.
"""
from __future__ import annotations

import argparse
import contextlib
import copy
import json
import math
from pathlib import Path
import re
import sys

from _cs import usage as stats  # first: it also sees a failure to load the rest
import hook_features as hooks
from team_budget import CREATOR_HEADING, CREATOR_ID, read_notes, read_record as budget_record
import script_to_spec as lane
from _cs import CSError, paths, schema, text as cstext
from _cs import approval, claims as csclaims, lint as cslint

PRESETS = ("creator", "notebook", "poster", "swiss", "interface", "heritage", "presence")
FONT_IDS = ("ibm-plex-sans-arabic", "readex-pro", "alexandria", "playpen-sans-arabic", "noto-kufi-arabic", "reem-kufi",
            "el-messiri", "noto-sans-arabic", "cairo", "ibm-plex-sans", "inter")
# Same closed token paths and scalar values as core/resolve.js. No runtime access outside this skill.
ENUMS = {
    "layout.align": ("start", "center"), "layout.coverAnchor": ("top", "center"),
    "decor.highlight": ("bar", "underline", "marker", "color"), "decor.numbering": ("ghost", "pill", "plain"),
    "decor.texture": ("none", "grain", "ruled", "grid", "dots", "paper", "pattern"),
    "background.kind": ("solid", "gradient", "paper", "photo", "pattern"),
    "chrome.counter.format": ("{i} من {n}", "{i}/{n}", "{i}"),
    "chrome.swipe.style": ("label+chevron", "chevron", "label", "none"),
}
OVERRIDE_KEYS = (
    ["roles." + k for k in ("bg", "surface", "ink", "inkMuted", "accent", "accent2")]
    + ["type." + role + "." + field for role in ("display", "heading", "body") for field in ("family", "wght", "lh")]
    + ["type.latin.family", "type.latin.wght"]
    + ["type.scale." + k for k in ("hero", "heroTarget", "h1", "h2", "title", "body", "small", "micro", "numeral")]
    + list(ENUMS) + ["layout.headlineWidth", "decor.motif"]
)


def usage(message):
    raise CSError("E_USAGE", message)


def parser():
    def shared(default):
        """The options every command takes. Each parser gets its own copy: argparse shares the Action objects of a parent, so one
        copy with real defaults on the top parser would overwrite, in a sub-command, what was given before the command."""
        c = argparse.ArgumentParser(add_help=False)
        keep = argparse.SUPPRESS
        c.add_argument("--format", choices=("text", "json"), default="text" if default else keep)
        c.add_argument("--expect-rev", type=int, default=None if default else keep)
        c.add_argument("--brand", default=None if default else keep, help="brand.json for QA")
        # --spec is accepted before or after the command: `spec_edit.py show --spec F` is what people type first.
        c.add_argument("--spec", default=None if default else keep, help="the post's spec.json (before or after the command)")
        return c
    p = lane._Parser(description=__doc__, parents=[shared(True)])
    commands = p.add_subparsers(dest="command", required=True, parser_class=lane._Parser)
    def command(name, help_text):
        return commands.add_parser(name, help=help_text, parents=[shared(False)])
    command("show", "outline, word counts, style, sources and current QA")
    sign = command("approve", "record the creator's chat approval of this script or design")
    sign.add_argument("stage", choices=("script", "design"))
    claim = command("claim", "the claims record: list, add, source, attest, dismiss, present")
    claim.add_argument("action", choices=("list", "add", "source", "attest", "dismiss", "present"))
    claim.add_argument("ref", nargs="?", help="a claim id from: claim list")
    claim.add_argument("--where", help="add: the place, e.g. s03.body or caption.body")
    claim.add_argument("--text", help="add: the words, exactly as they appear there")
    claim.add_argument("--kind", choices=csclaims.KINDS)
    claim.add_argument("--type", choices=("official", "third-party"), help="source: who published it")
    claim.add_argument("--url")
    claim.add_argument("--title")
    claim.add_argument("--quote", help="source: the sentence that says it")
    claim.add_argument("--page-date", help="source: the date on the page")
    claim.add_argument("--caveat", help="source: a warning that came with the source, in the creator's language")
    claim.add_argument("--reason", choices=tuple(csclaims.REASONS), help="dismiss: why a helper false positive is not a claim ("
                       + "; ".join("%s = %s" % kv for kv in csclaims.REASONS.items()) + "). Nothing else: ask the creator")
    claim.add_argument("--creator", action="store_true", help="attest or dismiss: the creator vouches for it in his own words")
    claim.add_argument("--words", help="with --creator: what the creator typed in this conversation, exactly as he wrote it")
    command("reset-record", "back up the saved edits and start a new record without changing the spec")
    style = command("style", "change the preset")
    style.add_argument("preset")
    cover = command("cover", "change the hook and its quotes in captions and alt text")
    cover.add_argument("--headline", required=True)
    cover.add_argument("--sub")
    cover.add_argument("--kicker")
    pick = command("choose-hook", "lock one of the three scored, fitted covers")
    for name in ("batch", "lab", "pick", "checks"):
        pick.add_argument("--" + name, required=True)
    pick.add_argument("--judge", help="judge scores keyed by candidate id")
    pick.add_argument("--sourced", help="comma-separated verified figures")
    check = command("check-hook", "print the final one-line hook check without changing the spec")
    check.add_argument("--checks", required=True, help="review for the current hook id")
    check.add_argument("--lab", required=True, help="cover lab JSON for the current cover and style")
    proof = command("proof", "every word of the post by field, or --file to set an editor's corrections in one go")
    proof.add_argument("--file", help='[{"field": "s03.body", "from": "the words there now", "to": "the corrected words"}]')
    proof.add_argument("--only", action="store_true", help="these places and no other: what the caption repeats of the cover stays")
    text = command("text", "change a slide's title, body or bridge")
    text.add_argument("slide")
    text.add_argument("--field", required=True, choices=("title", "body", "bridge"))
    text.add_argument("value", nargs="?")
    text.add_argument("--text")
    source = command("source", "add a source or explicitly attest the creator's figures")
    sources = source.add_subparsers(dest="action", required=True, parser_class=lane._Parser)
    add = sources.add_parser("add", parents=[shared(False)])
    ref = add.add_mutually_exclusive_group(required=True)
    ref.add_argument("--url")
    ref.add_argument("--ref")
    add.add_argument("--kind", choices=("url", "file", "user", "ownData", "calc"), default="url")
    add.add_argument("--label", help="source label (stored in location, as required by the schema)")
    add.add_argument("--excerpt")
    add.add_argument("--verified", action="store_true", help="only after the reference was verified")
    add.add_argument("--slide", action="append", nargs="+", required=True, help="stable slide ids or positions; repeat to attach to several")
    sources.add_parser("attest", parents=[shared(False)], help="only after the creator vouches for currently unsourced figures")
    alt = command("alt", "change one slide's alt text")
    alt.add_argument("slide")
    alt.add_argument("value")
    caption = command("caption", "change one caption pack field")
    caption.add_argument("--field", required=True, choices=("firstLine", "keywordLine", "body", "cta", "hashtags", "perSlide", "asset"))
    caption.add_argument("--slide")
    caption.add_argument("value", nargs="*")
    caption.add_argument("--keyword")
    caption.add_argument("--delivery", choices=("instant", "manual"))
    caption.add_argument("--description")
    cta = command("cta", "set the creator's closing line or record their choice to keep no CTA")
    kind = cta.add_mutually_exclusive_group(required=True)
    kind.add_argument("--kind", choices=("save", "send", "question", "keyword-dm", "follow"))
    kind.add_argument("--keep", action="store_true")
    for flag in ("text", "title", "slide", "keyword", "description", "reason"):
        cta.add_argument("--" + flag)
    cta.add_argument("--delivery", choices=("instant", "manual"))
    cta.add_argument("--creator-words", help="the creator asked for this closing: what he typed in this conversation, exactly; the variety checks then do not repeat it")
    override = command("override", "set one supported scalar token override")
    override.add_argument("target", help="post or a slide id")
    override.add_argument("assignment", help="key=value; use --help for the command shape")
    keep = command("keep", "record the creator's decision on an overridable copy finding")
    keep.add_argument("rule", help="a rule id, optionally @sNN")
    keep.add_argument("--reason", default=lane.KEEP_REASON)
    # Presence part 3 (own block): the creator's choice for the person on one slide, written to slide.visual.person.
    person = command("person", "Presence: choose the pose, the side, or no person on one slide (what you do not name is dropped; --auto clears the choice)")
    person.add_argument("slide")
    person.add_argument("--pose", choices=("arms-crossed", "presenting", "pointing", "thinking", "talking"))
    person.add_argument("--side", choices=("left", "right"), help="the edge the person stands on; not on the cover or a hand-designed slide")
    shown = person.add_mutually_exclusive_group()
    shown.add_argument("--hide", action="store_true", help="no person on this slide")
    shown.add_argument("--add", action="store_true", help="add the person where the layout has room")
    shown.add_argument("--auto", action="store_true", help="back to the engine's own choice")
    note = command("note", "save what the creator said while the team works, word for word, in the post's board.md")
    note.add_argument("words", help="exactly what the creator wrote")
    command("notes", "print the creator's words saved so far; paste them at the top of every dispatch brief")
    items = command("items", "add, change or remove one row of a slide's item list")
    items.add_argument("slide")
    which = items.add_mutually_exclusive_group(required=True)
    which.add_argument("--add", metavar="TITLE", help="append a row with this title")
    which.add_argument("--set", type=int, metavar="N", help="change row N (from 1)")
    which.add_argument("--remove", type=int, metavar="N", help="remove row N (from 1)")
    items.add_argument("--title")
    items.add_argument("--text", help="the row's second line")
    bullets = command("bullets", "replace a slide's bullet list")
    bullets.add_argument("slide")
    bullets.add_argument("lines", nargs="+")
    shape = command("slide", "take a slide out, move it or add one; the line that leads to a slide stays in front of it")
    shape.add_argument("action", choices=("drop", "move", "add"))
    shape.add_argument("slide", nargs="?", help="drop, move: a stable id or a position")
    shape.add_argument("--after", help="move, add: the slide it comes after")
    shape.add_argument("--file", help='add: its words, {"title": "...", "body": "...", "bridge": "its line to the next slide"}')
    teamlog = command("log", "set one line of the team log the Studio shows (spec.ext.teamLog)")
    teamlog.add_argument("key", choices=("director", "pitch", "duel", "swipe", "editor", "design"))
    teamlog.add_argument("text")
    known = command("accept-note", "accept a NOTE the team has seen: later reports give it one line, not a row each run")
    known.add_argument("rule", help="a rule id, optionally @sNN (V1.still-hold, D6.orphan-connector@s05)")
    known.add_argument("--reason", required=True, help="why it is accepted, in a few words")
    link = command("studio-url", "record the Studio link (and the Brand Home link) in the spec")
    link.add_argument("url")
    link.add_argument("--brand-home")
    apply = command("apply", "import approved design fields, assets or media from a JSON file")
    apply.add_argument("--file", required=True, help='{"post": {...}, "slides": {"s02": {...}}}; no ids, rev, frozen or QA fields')
    return p


def scalar_override(assignment):
    key, sep, raw = assignment.partition("=")
    if not sep or key not in OVERRIDE_KEYS:
        usage("unknown override key %s; valid keys: %s" % (key, ", ".join(sorted(OVERRIDE_KEYS))))
    try:
        value = json.loads(raw)
    except ValueError:
        value = raw
    if value is None or isinstance(value, (dict, list)) or (isinstance(value, float) and not math.isfinite(value)):
        usage("override values must be finite scalars (string, number or boolean)")
    valid = False
    numeric = isinstance(value, (int, float)) and not isinstance(value, bool)
    if key.startswith("roles."):
        valid = isinstance(value, str) and bool(re.fullmatch(r"#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?", value))
    elif key in ENUMS:
        valid = value in ENUMS[key]
    elif key.endswith(".family"):
        valid = value in FONT_IDS
    elif key.endswith(".wght"):
        valid = numeric and 100 <= value <= 900
    elif key.endswith(".lh"):
        valid = numeric and 1 <= value <= 2.2
    elif key.startswith("type.scale."):
        valid = numeric and 12 <= value <= (640 if key == "type.scale.numeral" else 400)
        if isinstance(value, str) and key not in ("type.scale.heroTarget", "type.scale.small", "type.scale.micro"):
            pieces = re.split(r"[\s,;\-–—]+", value.strip())
            try:
                numbers = [float(n) for n in pieces]
                valid = len(numbers) in (1, 2) and min(numbers) >= 12 and max(numbers) <= (640 if key == "type.scale.numeral" else 400)
            except ValueError:
                valid = False
    elif key == "layout.headlineWidth":
        try:
            values = [float(v) for v in re.split(r"[\s,;]+", value.strip())] if isinstance(value, str) else []
            valid = len(values) == 2 and 0.5 <= values[0] <= values[1] <= 1
        except ValueError:
            valid = False
    elif key == "decor.motif":
        valid = value is False or (isinstance(value, str) and (value == "" or bool(re.fullmatch(r"[a-z0-9][a-z0-9-]{0,39}", value))))
    if not valid:
        usage("invalid value for %s%s" % (key, "; valid values: " + ", ".join(ENUMS[key]) if key in ENUMS else ""))
    return key, value


CHECKS = ("concrete", "reader", "payoff", "size", "open")
CHECK_LABELS = {
    "en": ("number or object", "reader is the subject", "slide 2 pays off", "130 px size floor", "second line keeps the gap"),
    "eg": ("رقم أو حاجة ملموسة", "القارئ هو البطل", "الوعد في سلايد 2", "مقروء عند 130 بكسل", "السطر التاني بيسيب السؤال مفتوح"),
    "gulf": ("رقم أو شي ملموس", "القارئ هو البطل", "الوعد في السلايد الثاني", "واضح عند 130 بكسل", "السطر الثاني يخلّي السؤال مفتوح"),
    "levant": ("رقم أو شي ملموس", "القارئ هو البطل", "الوعد بالسلايد التاني", "واضح عند 130 بكسل", "السطر التاني بيترك السؤال مفتوح"),
    "msa-white": ("رقم أو شيء ملموس", "القارئ هو البطل", "الوعد في الشريحة الثانية", "مقروء عند 130 بكسل", "السطر الثاني يترك السؤال مفتوحًا"),
}
SHORTLIST = {
    "en": ("Choose from these eligible covers in rank order", "Fewer than three families fit. Kept two alternative headlines."),
    "eg": ("اختار من الأغلفة المناسبة بالترتيب", "اللي نفع أقل من تلات أنواع. احتفظت بعنوانين بديلين."),
    "gulf": ("اختر من هالأغلفة المناسبة بالترتيب", "اللي ناسب أقل من ثلاثة أنواع. خلّيت لك عنوانين بديلين."),
    "levant": ("اختار من هالأغلفة المناسبة بالترتيب", "اللي زبط أقل من تلات أنواع. خلّيتلك عنوانين بديلين."),
    "msa-white": ("اختر من الأغلفة المناسبة بالترتيب", "ناسب الغلاف أقل من ثلاثة أنواع. احتفظت بعنوانين بديلين."),
}


def hook_check(ctx, row, checks, dialect):
    en = dialect == "en"
    verdicts = {**checks, "size": row.get("fit", {}).get("hero130Px", 0) >= 14}
    ok = all(verdicts.get(key) is True for key in CHECKS)
    family = ctx.families[row["family"]]
    items = " · ".join(("✓ " if verdicts.get(k) is True else "□ ") + label
                       for k, label in zip(CHECKS, CHECK_LABELS[dialect]))
    label = ("PASS" if ok else "FIX") if en else ("سليم" if ok else "تعديل")
    # The library's Arabic family names and cautions are Egyptian copy.
    name = family["code"]
    if dialect in ("en", "eg"):
        lang = "en" if en else "ar"
        name += " %s | %s" % (family["label"][lang], family["fails"][lang])
    return ok, "%s | %s | %s" % (name, items, label)


def ineligible(row, checks, dialect, ui):
    en = ui == "en"
    if row.get("provenanceError"):
        reason = row["provenanceError"]
        if en:
            return "template refused: " + reason
        key = next((k for k in ("family", "role", "templateId", "dialect", "skeleton", "freeReason") if k in reason), "cover")
        return "رفض القالب العنوان لاختلاف " + key + (" " + reason.split(": ", 1)[1] if ": " in reason else "")
    if row["failed"]:
        return ", ".join(row["failed"])
    if row["dialect"] != dialect:
        return "dialect differs from the post" if en else "اللهجة مختلفة عن المنشور"
    if not row["slide2"].strip():
        return "missing slide2" if en else "نص الشريحة الثانية ناقص"
    if "fit" not in row:
        reason = row.get("fitError", "not rendered yet")
        if en:
            return reason
        if "measured" in row:
            return "لا يناسب عرض 130 بكسل (القياس %s بكسل)" % row["measured"]
        if reason == "not rendered yet":
            return "لم يُعرض بعد"
        return "تعذّر العرض" if reason.startswith("render error") else "العنوان المعروض مختلف"
    marks = checks.get(row["id"])
    marks = marks if isinstance(marks, dict) else {}
    unchecked = [k for k in CHECKS if k != "size" and k not in marks]
    failed = [k for k in CHECKS if k != "size" and k in marks and marks[k] is not True]
    issues = []
    if unchecked:
        issues.append(("not checked: " if en else "لم يُراجع بعد: ") + ", ".join(unchecked))
    if failed:
        issues.append(("FIX: failed: " if en else "لم يجتز المراجعة: ") + ", ".join(failed))
    return " / ".join(issues) or None


def plain_title(value):
    """The hook's text and cover are shown as titles (the PDF's, the report's): no emphasis marks in them. `fitted` keeps the cover's own fields."""
    return " ".join(cstext.strip_markup(value or "").split())


def chosen_hook(args, spec):
    if (spec.get("ext") or {}).get("source") == "creator-script":
        usage("The ready-script opening is kept at import. Use check-hook to review it.")
    if not args.brand:
        usage("choose-hook needs the post's --brand")
    if lane.read_json(Path(args.brand)).get("slug") != spec["brand"]["slug"]:
        usage("the supplied brand belongs to a different post")
    dialect = spec["locale"]["dialect"]
    # The spec keeps fast copy limits. Re-score with the same lane that selected these covers.
    scoring_lane = spec.get("mode", "guided")
    if scoring_lane == "fast" and budget_record(Path(args.spec).resolve().parent, "fast")["lane"] == "one":
        scoring_lane = "one"
    opts = argparse.Namespace(**{**vars(args), "library": None, "history": None, "role": "cover", "family": None,
                                 "lane": scoring_lane, "dialect": dialect, "preset": spec["style"]["presetId"],
                                 "intent": spec.get("intent"), "awareness": spec.get("awareness")})
    ctx = hooks.Context(opts)
    scored = hooks.score_batch(ctx, opts)
    locale = ctx.brand.get("locale") or {}
    ui = next(d for d in (locale.get("uiDialect"), locale.get("dialect"), dialect) if d in CHECK_LABELS)
    if scored["labSpecId"] != spec["id"]:
        usage("Render covers for this post" if ui == "en" else "اعرض أغلفة هذا المنشور أولًا")
    review = lane.read_json(Path(args.checks))
    if not isinstance(review, dict):
        usage("checks must map candidate ids to checklist items" if ui == "en" else "اربط كل غلاف بنتيجة مراجعته")
    by_id = {r["id"]: r for r in scored["results"]}
    reasons = {cid: ineligible(row, review, dialect, ui) for cid, row in by_id.items()}
    eligible = [by_id[cid] for cid in scored["ranking"] if not reasons[cid]]
    top = hooks.fitted_offer(eligible)
    if not scored["summary"]["ok"] or len(top) < 2 or args.pick not in top:
        details = ["%s (%s)" % (cid, reason) for cid, reason in reasons.items() if reason]
        if not scored["summary"]["ok"]:
            problems = [p for p in scored["summary"]["problems"] if not p.startswith("Check these candidates")]
            details.extend(problems if ui == "en" else ["راجع عدد العناوين وتنوّعها وتفرّدها"])
        if len(top) < 2:
            details.append("Need at least two eligible covers" if ui == "en" else "نحتاج إلى غلافين مناسبين على الأقل")
        usage("%s: %s. %s" % (SHORTLIST[ui][0], ", ".join(top) or "—", "; ".join(details)))
    order = [args.pick] + [cid for cid in top if cid != args.pick]
    # With exactly two fits keep one more scored title as text only. Never
    # present a failed or unmeasured layout as a fitted Studio alternative.
    if len(order) == 2:
        reserve = next((cid for cid in scored["ranking"] if cid not in top and by_id[cid]["dialect"] == dialect
                        and by_id[cid]["slide2"].strip()), None)
        if not reserve:
            usage("Keep a third scored headline" if ui == "en" else "احتفظ بعنوان ثالث اجتاز اختبار النص")
        order.append(reserve)
    choices = []
    for cid in order:
        row = by_id[cid]
        if cid == args.pick:
            args.hook_check_line = hook_check(ctx, row, review[cid], ui)[1]
            if len({r["family"] for r in eligible}) < 3:
                args.hook_check_line += " | " + SHORTLIST[ui][1]
        hid = row.get("templateId") or "free-" + cid
        choice = {"id": hid, "candidateId": cid, "family": row["family"], "text": plain_title(row["text"] or row["coverText"]),
                  "cover": plain_title(row["coverText"]), "slide2": row["slide2"],
                  "score": {"R": row["rules"]["R"], "P": row["prior"]["P"], "J": row["J"], "total": row["total"]}}
        if cid in top:
            choice["fitted"] = row["fit"]["fields"]
        choice.update({k: row[k] for k in ("source", "templateId", "pack", "freeReason") if k in row})
        choices.append(choice)
    winner = choices[0]
    winner["alternates"] = choices[1:]
    fields = {"sub": "", "kicker": "", **winner["fitted"]}
    original = {k: v for k, v in spec["slides"][0].items() if k in fields}
    return {"kind": "cover", "fields": fields, "original": original, "hook": winner}


def check_current_hook(args, spec):
    hook = spec.get("hook") or {}
    dialect = spec["locale"]["dialect"]
    ctx = hooks.Context(argparse.Namespace(brand=args.brand, library=None, history=None, sourced=None))
    if hook.get("family") not in ctx.families or hook.get("source") not in ("pack", "library", "free", "creator"):
        usage("lock the scored hook or import the creator's opening first")
    lab = lane.read_json(Path(args.lab))
    visible = hooks.hook_history.cover_key(hooks.hook_history.cover_text(spec["slides"][0]))
    if visible != hooks.hook_history.cover_key(hook["cover"]) or lab.get("specId") != spec["id"] or lab.get("mode") != "covers":
        usage("the hook, cover and measured post must agree")
    preset = spec["style"]["presetId"].split("@")[0]
    fits = [r for r in lab.get("rows", []) if r.get("preset") == preset and not r.get("error") and
            r.get("counts", {}).get("block") == 0 and r["counts"].get("fix") == 0 and
            all(hooks.hook_history.cover_key(r.get("arrangement", {}).get("fields", {}).get(k)) ==
                hooks.hook_history.cover_key(spec["slides"][0].get(k)) for k in ("headline", "sub", "kicker"))]
    review = lane.read_json(Path(args.checks))
    marks = review.get(hook.get("candidateId"), review.get(hook["id"], {})) if isinstance(review, dict) else {}
    if not isinstance(marks, dict):
        usage("checks must map each hook id to checklist items")
    locale = ctx.brand.get("locale") or {}
    ui = next(d for d in (locale.get("uiDialect"), locale.get("dialect"), dialect) if d in CHECK_LABELS)
    ok, line = hook_check(ctx, {**hook, "fit": {"hero130Px": max((r["hero130Px"] for r in fits), default=0)}}, marks, ui)
    if args.format == "json":
        lane.output_json({"ok": ok, "hookCheck": line})
    else:
        lane.output(line + "\n")
    return 0 if ok else 2


CLAIM_LABEL = {"ar": {"caveat": "تنبيه جاي مع المصدر"}, "en": {"caveat": "A note that came with the source"}}


def claim_command(args, spec):
    """One review step on the claims record. The helper proposes; a person decides."""
    action, notes = args.action, []
    if "claims" not in spec:
        csclaims.seed(spec)
    else:
        csclaims.refresh(spec, "team")
    try:
        if action == "add":
            if not (args.where and args.text):
                usage("claim add needs --where and --text")
            row = csclaims.add_manual(spec, args.where, args.text, args.kind or "other")
            notes.append("added claim %s" % row["id"])
        elif action == "source":
            if not (args.ref and args.type):
                usage("claim source needs a claim id and --type")
            if not args.url and (args.type == "official" or not (args.title and args.quote)):
                usage("a source needs its address (--url); only a third-party source with no address may give a --title and a --quote instead")
            row = csclaims.parse_ref(spec, args.ref)
            source = {"type": args.type}
            for key, value in (("url", args.url), ("title", args.title), ("quote", args.quote), ("pageDate", args.page_date)):
                if value:
                    source[key] = value
            row.update(status=args.type, review="confirmed", source=source, decidedBy="team", decidedAt=lane.now())
            row.pop("creatorWords", None)
            if args.caveat:
                row["caveat"] = args.caveat
            notes.append("sourced %s as %s" % (row["id"], args.type))
            slide, _, field = row["where"].partition(".")
            if args.url and field == "number":  # the page shows its source under a big number
                shown = {"kind": "url", "ref": args.url, "location": args.title or lane.urlsplit(args.url).hostname or args.url}
                args.shown = {"kind": "source", "slides": [slide], "source": dict(shown, **({"excerpt": args.quote} if args.quote else {}))}
                lane.apply_edit(spec, args.shown)
                notes.append("%s has this source too" % slide)
        elif action in ("attest", "dismiss") and args.creator:
            if not (args.words or "").strip():
                usage("the creator's own words are needed: --creator --words \"what he typed\"")
            rows = [csclaims.parse_ref(spec, args.ref)] if args.ref else [
                c for c in spec["claims"] if c.get("introducedBy") == "creator-script" and c.get("status") == "not-checked"
                and c.get("review") != "dismissed"]
            for row in rows:
                row.update(status="creator-word", review="confirmed", creatorWords=args.words, decidedBy="creator", decidedAt=lane.now())
                row.pop("reason", None)
            notes.append("recorded %d claim(s) as the creator's own word" % len(rows))
        elif action == "attest":
            usage("only the creator vouches for a claim: pass --creator and the exact words he typed in this conversation")
        elif action == "dismiss":
            if not (args.ref and args.reason):
                usage("claim dismiss needs a claim id and --reason (%s); to wave a figure through, ask the creator and use --creator --words"
                      % ", ".join(csclaims.REASONS))
            row = csclaims.parse_ref(spec, args.ref)
            row.update(review="dismissed", reason=args.reason, decidedBy="team", decidedAt=lane.now())
            notes.append("set %s aside as not a claim (%s); it stays listed in claim present" % (row["id"], csclaims.REASONS[args.reason]))
        elif action == "present":
            label = CLAIM_LABEL["en" if (spec.get("locale") or {}).get("dialect") == "en" else "ar"]
            args.presented = csclaims.present(spec, label)
    except ValueError as exc:
        usage(str(exc))
    return notes


def claim_result(args, spec):
    if args.action == "present":
        return getattr(args, "presented", {"addedMaterial": [], "caveats": []})
    return {"claims": spec.get("claims", [])}


def person_edit(args, spec, fields):
    """slide.visual.person from the flags alone: the old choice is replaced, never merged into (a replay of the record merges, so every
    key the old choice had and the new one lacks is sent as null, which removes it)."""
    slide = lane.find_slide(spec, args.slide)
    old = ((slide.get("visual") or {}).get("person")) or {}
    if args.auto:
        if not old:
            usage("slide %s has no choice to clear" % args.slide)
        # a visual left holding nothing would read as a stored (empty) plan: drop it with the choice
        return fields(slide, {"visual": None} if set(slide.get("visual") or {}) == {"person"} else {"visual": {"person": None}})
    new = {}
    if args.pose:
        new["pose"] = args.pose
    if args.side:
        new["side"] = args.side
    if args.hide:
        new["show"] = False
    elif args.add:
        new["show"] = True
    if not new:
        usage("name a pose, a side, --hide, --add or --auto")
    if new.get("show") is False and (new.get("pose") or new.get("side")):
        usage("--hide cannot be combined with --pose or --side")
    if slide.get("type") == "cover" and (new.get("show") is False or new.get("side")):
        usage("the cover keeps its person and its side; change its layout in the Studio instead")
    return fields(slide, {"visual": {"person": {key: new.get(key) for key in set(old) | set(new) if key in new or key in old}}})


def edit_for(args, spec, brand_ext=None):
    digits = spec["locale"]["digits"]
    def text(value):
        return cstext.convert_digits(value, digits)
    def fields(slide, values):
        return {"kind": "fields", "slides": {slide["id"]: values}}
    if args.command == "choose-hook":
        return chosen_hook(args, spec)
    if args.command == "style":
        name, _, version = args.preset.partition("@")
        if name not in PRESETS or (version and version != "1.0"):
            usage("unknown preset; valid presets: %s" % ", ".join(PRESETS))
        return {"kind": "fields", "post": {"style": {"presetId": name + "@1.0"}}}
    if args.command == "cover":
        cover = next((s for s in spec["slides"] if s["type"] in ("cover", "poster")), {})
        return {"kind": "cover", "fields": {k: text(getattr(args, k)) for k in ("headline", "sub", "kicker") if getattr(args, k) is not None},
                "original": {k: cover[k] for k in ("headline", "sub", "kicker") if cover.get(k)}}
    if args.command == "text":
        value = args.text if args.text is not None else args.value
        if value is None or (args.text is not None and args.value is not None):
            usage("supply the new text once, as a quoted argument or --text")
        slide = lane.find_slide(spec, args.slide)
        if args.field == "title" and slide["type"] in ("cover", "poster", "rehook", "share"):
            usage("this slide renders a headline; use cover for the cover hook")
        return fields(slide, {args.field: text(value)})
    if args.command == "source":
        if args.action == "attest":
            return lane.attestation_edit(spec)
        kind = "url" if args.url else args.kind
        ref = args.url or args.ref
        if kind == "url":
            ref = lane.normalize_url(ref)
        source = {"kind": kind, "ref": ref}
        label = args.label or (lane.urlsplit(ref).hostname if kind == "url" else None)
        if label:
            source["location"] = label
        if args.excerpt:
            source["excerpt"] = args.excerpt
        if args.verified:
            source["verified"] = True
        slides = list(dict.fromkeys(lane.find_slide(spec, s)["id"] for group in args.slide for s in group))
        return {"kind": "source", "source": source, "slides": slides}
    if args.command == "alt":
        return {"kind": "caption", "field": "alt", "slide": lane.find_slide(spec, args.slide)["id"], "value": text(args.value)}
    if args.command == "caption":
        value = [text(v) for v in args.value]
        if args.field == "asset":
            if not args.keyword or not args.delivery or args.value or args.slide:
                usage("caption --field asset needs --keyword and --delivery, with optional --description")
            value = {"keyword": args.keyword, "delivery": args.delivery}
            if args.description:
                value["description"] = args.description
        elif args.field != "hashtags":
            if len(value) != 1:
                usage("supply one quoted caption field value")
            value = value[0]
        if (args.field == "perSlide") != bool(args.slide):
            usage("--slide is required for perSlide and is only valid with perSlide")
        edit = {"kind": "caption", "field": args.field, "value": value}
        if args.slide:
            edit["slide"] = lane.find_slide(spec, args.slide)["id"]
        return edit
    if args.command == "cta":
        if args.keep:
            if any(s.get("cta") for s in spec["slides"]) or any(getattr(args, k) for k in ("text", "title", "slide", "keyword", "delivery", "description")):
                usage("cta --keep only records an ending without a CTA; do not combine it with CTA fields")
            return {"kind": "keep-cta", "reason": args.reason or "the creator kept the ending without a CTA", "at": lane.now()}
        slide = lane.find_slide(spec, args.slide) if args.slide else spec["slides"][-1]
        title = args.title or slide.get("title")
        if not args.text or not title:
            usage("cta needs --text and a --title when the last slide has no title")
        edit = fields(slide, {"type": "cta", "title": text(title), "cta": {"kind": args.kind, "text": text(args.text)}})
        edit["captionCtaIfEmpty"] = text(lane.one_line(title + "\n" + args.text))
        edit["post"] = {}
        if args.creator_words:
            edit["post"]["ext"] = {"ctaChoice": {"by": "creator", "kind": args.kind, "words": " ".join(args.creator_words.split())[:300]}}
        elif (brand_ext or {}).get("ctaKind") == args.kind:
            edit["post"]["ext"] = {"ctaChoice": {"by": "brand", "kind": args.kind}}   # the brand's standing kind: nobody sets a flag by hand
        if args.kind == "keyword-dm":
            asset = copy.deepcopy((spec.get("captionPack") or {}).get("asset") or {})
            asset.update({k: getattr(args, k) for k in ("keyword", "delivery", "description") if getattr(args, k) is not None})
            if not asset.get("keyword") or not asset.get("delivery"):
                usage("keyword-dm needs --keyword and --delivery (instant or manual)")
            edit["post"]["captionPack"] = {"asset": asset}
        return edit
    if args.command == "items":
        slide = lane.find_slide(spec, args.slide)
        rows = copy.deepcopy(slide.get("items") or [])
        if args.add is not None:
            row = {"title": text(args.add)}
            if args.text:
                row["text"] = text(args.text)
            rows.append(row)
        else:
            number = args.set if args.set is not None else args.remove
            if not 1 <= number <= len(rows):
                usage("%s has %d item row(s); row %s does not exist" % (slide["id"], len(rows), number))
            if args.remove is not None:
                del rows[number - 1]
                if not rows:
                    usage("a slide cannot end with no rows; use text to change the slide instead")
            else:
                if args.title is None and args.text is None:
                    usage("items --set needs --title or --text")
                if args.title is not None:
                    rows[number - 1]["title"] = text(args.title)
                if args.text is not None:
                    rows[number - 1]["text"] = text(args.text)
        if len(rows) > 6:
            usage("a slide holds at most 6 item rows")
        return fields(slide, {"items": rows})
    if args.command == "bullets":
        return fields(lane.find_slide(spec, args.slide), {"bullets": [text(line) for line in args.lines]})
    if args.command == "log":
        line = " ".join(args.text.split())
        if not line or len(line) > 160:
            usage("a team-log line is a decision and its reason, at most 160 characters")
        current = [e for e in ((spec.get("ext") or {}).get("teamLog") or []) if isinstance(e, dict) and e.get("k") != args.key]
        current.append({"k": args.key, "t": line})
        order = ("director", "pitch", "duel", "swipe", "editor", "design")
        current.sort(key=lambda e: order.index(e["k"]) if e["k"] in order else len(order))
        return {"kind": "fields", "post": {"ext": {"teamLog": current}}}
    if args.command == "accept-note":
        rule, _, slide = args.rule.partition("@")
        if not re.fullmatch(r"[A-Z]{1,3}[0-9]{1,2}(?:\.[a-z0-9-]+)?", rule):
            usage("%r is not a rule id (V1.still-hold, D6.orphan-connector)" % rule)
        if slide:
            lane.find_slide(spec, slide)
        reason = " ".join(args.reason.split())
        if not reason:
            usage("say why the note is accepted")
        entry = {"rule": rule, "reason": reason[:200], "at": lane.now()}
        if slide:
            entry["slide"] = slide
        current = [k for k in ((spec.get("ext") or {}).get("knownNotes") or []) if isinstance(k, dict) and (k.get("rule"), k.get("slide")) != (rule, slide or None)]
        return {"kind": "fields", "post": {"ext": {"knownNotes": current + [entry]}}}
    if args.command == "studio-url":
        meta = {"studioUrl": args.url}
        if args.brand_home:
            meta["brandHomeUrl"] = args.brand_home
        for value in meta.values():
            if not re.fullmatch(r"https://\S{4,480}", value):
                usage("the link must be an https address")
        return {"kind": "fields", "post": {"meta": meta}}
    if args.command == "override":
        key, value = scalar_override(args.assignment)
        if args.target == "post":
            return {"kind": "fields", "post": {"style": {"overrides": {key: value}}}}
        return fields(lane.find_slide(spec, args.target), {"overrides": {key: value}})
    if args.command == "keep":
        rule, _, slide = args.rule.partition("@")
        if not lane.csreport.is_overridable(rule):
            usage("%s is not overridable; the check must pass" % rule)
        if slide:
            lane.find_slide(spec, slide)
        return {"kind": "keep", "rule": rule, "slide": slide, "reason": args.reason, "at": lane.now()}
    if args.command == "person":
        return person_edit(args, spec, fields)
    if args.command == "apply":
        data = lane.read_json(Path(args.file))
        if not isinstance(data, dict) or set(data) - {"post", "slides"} or not data:
            usage('apply expects {"post": {...}, "slides": {"s02": {...}}}')
        post, slides = data.get("post", {}), data.get("slides", {})
        if not isinstance(post, dict) or set(post) - {"style", "cover", "captionPack", "sources", "assets", "compat", "meta", "ext", "hook"}:
            usage("apply post fields: style, cover, captionPack, sources, assets, compat, meta, ext, hook")
        if post.get("ext") is not None and (not isinstance(post["ext"], dict) or set(post["ext"]) & set(lane.TRUST_EXT)):
            usage("apply cannot write %s in ext: they belong to the approval and claims commands (approve, claim)"
                  % ", ".join(sorted(set(lane.TRUST_EXT))))
        if "meta" in post and (not isinstance(post["meta"], dict) or set(post["meta"]) - {"studioUrl", "brandHomeUrl"}):
            usage("apply meta fields: studioUrl, brandHomeUrl")
        if not isinstance(slides, dict):
            usage("apply slides must be an object keyed by stable slide id")
        valid_fields = set(schema.load_schema("spec")["$defs"]["slide"]["properties"]) - {"id", "n"}
        for sid, values in slides.items():
            lane.find_slide(spec, sid)
            if not isinstance(values, dict) or set(values) - valid_fields:
                usage("apply cannot change slide identities; valid fields: " + ", ".join(sorted(valid_fields)))
        for obj in [post.get("style", {})] + list(slides.values()):
            if isinstance(obj, dict) and isinstance(obj.get("overrides"), dict):
                for key, value in obj["overrides"].items():
                    scalar_override(key + "=" + json.dumps(value, ensure_ascii=False))
        return {"kind": "fields", "via": "apply", **data}
    usage("unknown command")


LABEL = r"(\D{1,12})(\d{1,2})(\s*:\s*)"        # «صفحة 2: » before a slide's own caption


def reshape(args, spec, record):
    """A slide leaves, moves or joins the post. What is about a slide goes with it, and the line at the end of one slide that leads to the next
    stays in front of the slide it leads to. ``(edits, notes)``"""
    old, slides = spec["slides"], list(spec["slides"])
    wanted = {"drop": ("slide",), "move": ("slide", "after"), "add": ("after", "file")}[args.action]
    if [k for k in ("slide", "after", "file") if getattr(args, k)] != list(wanted):
        usage("slide %s needs %s" % (args.action, " and ".join("SLIDE" if k == "slide" else "--" + k for k in wanted)))
    one = lane.find_slide(spec, args.slide) if args.slide else None
    after = lane.find_slide(spec, args.after) if args.after else None
    closing = old[-1] if old[-1].get("cta") or old[-1]["type"] == "cta" else None
    if one is old[0]:
        usage("the cover stays; change it with: cover")
    if after is not None and (after is one or after is closing or (one is not None and one is closing)):
        usage("the closing slide stays last, and a slide cannot follow itself")
    leads = {b["id"]: a.get("bridge") for a, b in zip(old[1:], old[2:])}
    if one is not None:
        slides.remove(one)
    if args.action == "add":
        fields = lane.read_json(Path(args.file))
        allowed = set(schema.load_schema("spec")["$defs"]["slide"]["properties"]) - {"id", "n", "ord"}
        if not isinstance(fields, dict) or not fields or set(fields) - allowed:
            usage("slide add expects the fields of one slide: " + ", ".join(sorted(allowed)))
        if len(old) >= lane.max_slides():
            usage("a post holds at most %d slides: drop one first" % lane.max_slides())
    top = max([int(s["id"][1:]) for s in old] + [((spec.get("ext") or {}).get("cs") or {}).get("slideIdMax") or 0])
    if args.action == "add":
        one = {"id": "s%02d" % (top + 1), "type": "item" if fields.get("title") else "story-beat", **fields}
        top += 1
    if args.action != "drop":
        at = slides.index(after) + 1
        slides.insert(at, one)
        if args.action == "add" and one.get("bridge") and at + 1 < len(slides):
            leads.update({slides[at + 1]["id"]: one["bridge"], one["id"]: after.get("bridge")})     # it brought its own: the line before it stays
    spec.setdefault("ext", {}).setdefault("cs", {})["slideIdMax"] = top      # the Studio's own mark: an id is never given twice
    was, run, counted = {s["id"]: s["n"] for s in old}, 0, any("ord" in s for s in old)
    for n, slide in enumerate(slides, 1):
        slide["n"], listed = n, slide["type"] in ("item", "step")
        run += listed
        if counted and listed:
            slide["ord"] = run
    spec["slides"], ids = slides, [s["id"] for s in slides]
    lane.follow_slides(record, ids)

    edits, line = [], {a["id"]: leads.get(b["id"]) for a, b in zip(slides[1:], slides[2:])}
    moved = {s["id"]: {"bridge": line.get(s["id"])} for s in slides[1:] if s.get("bridge") != line.get(s["id"])}
    pack = spec.get("captionPack") or {}
    for field in ("perSlide", "alt"):
        rows = dict(zip(was, pack.get(field) or []))
        if not rows:
            continue
        label = next((m for m in (re.match(LABEL, r) for r in rows.values()) if m), None)
        for sid in ids:
            text, m = rows.get(sid, ""), re.match(LABEL, rows.get(sid, ""))
            if sid not in was:
                said = next((plain_title(one[k]) for k in ("title", "headline", "body") if one.get(k)), "")
                text = (label[1] + cstext.convert_digits(str(one["n"]), spec["locale"]["digits"]) + label[3] if label else "") + said
            elif m and int(m[2]) == was[sid]:
                text = m[1] + cstext.convert_digits(str(ids.index(sid) + 1), spec["locale"]["digits"]) + m[3] + text[m.end():]
            if text != rows.get(sid, ""):
                edits.append({"kind": "caption", "field": field, "slide": sid, "value": text})
        pack[field] = [rows.get(sid, "") for sid in ids]
        if field in record["fill"]:
            record["fill"][field] = list(pack[field])
    gone = []
    if args.action == "drop":       # its pictures are nobody else's
        rest, own = json.dumps({k: v for k, v in spec.items() if k != "assets"}), json.dumps(one)
        gone = [a["id"] for a in spec.get("assets") or [] if json.dumps(a["id"]) in own and json.dumps(a["id"]) not in rest]
    checks = {a: None for a in gone if a in ((spec.get("ext") or {}).get("assetChecks") or {})}
    edits.append({"kind": "fields", "slides": moved, **({"dropAssets": gone} if gone else {}), **({"post": {"ext": {"assetChecks": checks}}} if checks else {})})
    notes = ["%s leads on with «%s» now: read it beside the slide after it" % (s["id"], line[s["id"]]) for s in slides[1:]
             if line.get(s["id"]) and (s["id"] in moved or args.action == "add" and s is after)]
    if any(leads.values()):
        notes += ["%s has no line to the next slide: text %s --field bridge \"…\"" % (s["id"], s["id"]) for s in slides[1:-1] if not line.get(s["id"])]
    return edits, notes


READ = ("kicker", "headline", "title", "sub", "number", "body", "items", "bullets", "sides", "demo", "visual", "attribution", "cta", "bridge",
        "firstLine", "keywordLine", "hashtags", "perSlide")


def words_of(spec):
    """Every field a reader sees, in reading order: ``{name: (slide id, path, text)}``. Names look like s03.body and caption.firstLine. A
    slide's own caption is listed only when it says something the slide does not."""
    order, rows, on_slide = [s["id"] for s in spec["slides"]] + [None], [], {}
    single = lambda text: {cstext.skeleton(w) for w in cstext.strip_markup(text).split()} - {""}
    for sid, path, text, _ in cslint.iter_spec_fields(spec):
        caption = path.startswith("captionPack.")
        if not text.strip() or path.startswith(("hook.", "captionPack.alt")) or not cslint.copy_field(sid, path):
            continue
        if not caption:
            on_slide.setdefault(sid, set()).update(single(text))
        key = path.removeprefix("captionPack.")
        rows.append((order.index(None if caption else sid), READ.index(key.split(".")[0]), ("caption." if caption else sid + ".") + key, sid, path, text))
    return {name: (None if at == len(order) - 1 else sid, path, text) for at, _, name, sid, path, text in sorted(rows, key=lambda r: r[:2])
            if not (name.startswith("caption.perSlide.") and single(text) <= on_slide.get(sid, set()))}


def figures_of(spec):
    """The numbers a slide shows as a drawing or a chart, which are no words of it. As ``words_of``."""
    whole, rows = lambda v: int(v) if isinstance(v, float) and v.is_integer() else v, []
    for slide in spec["slides"]:
        anchor = (slide.get("visual") or {}).get("anchor") or {}
        rows += [(slide["id"], "visual.anchor.value", anchor.get("value")),
                 *((slide["id"], "visual.anchor.chart.values.%d.value" % n, v["value"]) for n, v in enumerate((anchor.get("chart") or {}).get("values") or []))]
    return {sid + "." + path: (sid, path, str(whole(v))) for sid, path, v in rows if v not in (None, "")}


def corrections(args, spec):
    """``(edits, names)`` of the rows of --file. All of them are set or none: a row whose words are not there now stops the list."""
    rows = lane.read_json(Path(args.file))
    keys = ("field", "from", "to")
    if not isinstance(rows, list) or not all(isinstance(r, dict) and all(isinstance(r.get(k), str) and r[k].strip() for k in keys) for r in rows):
        usage('proof --file expects [{"field": "s03.body", "from": "...", "to": "..."}]')
    words, new, names, wrong = {**words_of(spec), **figures_of(spec)}, copy.deepcopy(spec), [], []
    cover = next((s["id"] for s in spec["slides"] if s["type"] in ("cover", "poster")), None)
    same = lambda a, b: a.replace(" / ", " ").split() == b.replace(" / ", " ").split()      # a line break is read as " / "
    for row in rows:
        sid, path, now = words.get(row["field"]) or (None, None, None)
        value = cstext.convert_digits(row["to"].strip(), spec["locale"]["digits"])
        bar = ".chart.values." in (path or "") and path.endswith(".value")
        if bar or path in ("number.value", "visual.anchor.value"):      # a figure is kept in Western digits, and drawn in the brand's
            value = re.sub(r"(?<=\d)[,٬](?=\d{3}(?!\d))", "", cstext.convert_digits(value, "western")).replace("٫", ".")
        breaks = re.findall(r"\s*\n\s*", now or "")      # an empty line between two paragraphs stays one
        if breaks or " / " not in (now or ""):      # one that is among the words themselves stays a slash
            value = re.sub(r" / ", lambda _: breaks.pop(0) if breaks else "\n", value)
        if now is None:
            wrong.append("%s: no such field" % row["field"])
        elif same(now, value) and value.count("\n") <= now.count("\n"):
            continue
        elif not same(now, row["from"]):
            wrong.append("%s: the words there now are «%s»" % (row["field"], lane.one_line(now)))
        elif (bar or path == "number.value") and not re.fullmatch(r"\d+(\.\d+)?", value):
            wrong.append("%s: it takes a number alone, not «%s»" % (row["field"], lane.one_line(value)))
        else:
            cslint.set_spec_field(new, sid, path, (float if "." in value else int)(value) if bar else value)
            names.append(row["field"])
    if wrong:
        raise CSError("E_INPUT", "nothing was changed. " + "; ".join(wrong))
    if not names:
        return [], []
    moved = lambda old, now: {k: v for k, v in now.items() if v != old.get(k)}
    pack = moved(spec.get("captionPack") or {}, new.get("captionPack") or {})
    fields = {"kind": "fields", "slides": {}, **({"post": {"captionPack": pack}} if pack else {})}
    edits = [fields]
    for old, slide in zip(spec["slides"], new["slides"]):
        changed = moved(old, slide)
        front = {k: changed.pop(k) for k in ("headline", "sub", "kicker") if k in changed and slide["id"] == cover}
        if changed:
            fields["slides"][slide["id"]] = changed
        if front:       # the caption and the descriptions quote it
            edits.append({"kind": "cover", "fields": front, "original": {k: old[k] for k in ("headline", "sub", "kicker") if old.get(k)},
                          **({"quotes": False} if args.only else {})})
    return edits, names


def own_captions(old, new):
    """The slides' own captions and descriptions once the words on the slides changed: one that repeats its slide repeats the new words, any other
    is named. ``(edits, notes)``"""
    def shown(spec):
        rows = {}
        for sid, path, text in words_of(spec).values():
            if sid:
                rows.setdefault(sid, {})[path] = plain_title(text)
        for row in rows.values():       # a number and its unit are one
            if "number.unit" in row:
                row["number.value"] = " ".join(filter(None, (row.get("number.value"), row.pop("number.unit"))))
        return rows

    said = lambda text: re.compile(lane.quoted(text))
    bag = lambda text: {cstext.skeleton(w) for w in text.split()} - {""}
    row = lambda spec, field, sid: dict(zip((s["id"] for s in spec["slides"]), (spec.get("captionPack") or {}).get(field) or [])).get(sid, "")
    before, after, edits, notes = shown(old), shown(new), [], []
    for slide in new["slides"]:
        was, now, left = before.get(slide["id"]) or {}, after.get(slide["id"]) or {}, []
        if not was or was == now:
            continue
        for field in ("perSlide", "alt"):
            line = row(new, field, slide["id"])
            if not line or line.split() != row(old, field, slide["id"]).split():      # none, or a new one came with the words
                continue
            label = re.match("(?:%s)?" % LABEL, line)[0]
            says, fresh = bag(line[len(label):]), line
            if says <= set().union(*map(bag, was.values())):
                kinds = {path.split(".")[0] for path, text in was.items() if bag(text) <= says}
                texts = [text for path, text in now.items() if path.split(".")[0] in kinds]
                while texts:
                    fresh = label + "".join(t + ("" if t is texts[-1] else " " if t[-1] in ".؟?!…" else ". ") for t in texts)
                    if field == "alt" or len(fresh) <= 100 or len(texts) == 1:
                        break
                    texts.pop()
            else:
                for path in was.keys() & now.keys():
                    fresh = said(was[path]).sub(lambda _, new=now[path]: new, fresh)
                if was.keys() != now.keys() or any(not said(text).search(line) for path, text in was.items() if now[path] != text):
                    left.append((field, line))
            if fresh != line:
                edits.append({"kind": "caption", "field": field, "slide": slide["id"], "value": fresh})
        if left:
            notes.append("%s: its own caption still speaks of the old words: %s. If it no longer fits: %s" % (
                slide["id"], " / ".join("«%s»" % line for _, line in left),
                ", ".join(("alt" if field == "alt" else "caption --field perSlide") + " --slide %s \"…\"" % slide["id"] for field, _ in left)))
    return edits, notes


def board_path(spec_path):
    return spec_path.parent / "board.md"


def add_note(board_text, words, at, title):
    """The board with one more creator entry. The section is created when the board has none (three of four lanes keep no other
    board), and an existing board keeps everything else untouched."""
    entry = "- [%s] %s" % (at, words.replace("\r\n", "\n").replace("\n", "\n  "))
    text = board_text.replace("\r\n", "\n")
    if not text.strip():
        text = "# لوحة الإنتاج — %s\n<!-- cs-board v1 -->\n" % title
    lines = text.rstrip("\n").split("\n")
    start = next((i for i, line in enumerate(lines) if line.startswith("## ") and CREATOR_ID in line), None)
    if start is None:
        return "\n".join(lines + ["", CREATOR_HEADING, entry]) + "\n"
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    while end > start + 1 and not lines[end - 1].strip():
        end -= 1
    return "\n".join(lines[:end] + [entry] + lines[end:]) + "\n"


def board_notes(args, spec_path):
    """note / notes: the creator's mid-work messages, kept in the post's board.md and read back for every dispatch brief."""
    board = board_path(spec_path)
    with paths.post_lock(spec_path, wait=3.0):
        old = paths.read_text(board) if board.exists() else ""
        if args.command == "note":
            if not args.words.strip():
                usage("note needs the creator's words, exactly as written")
            paths.write_text(board, add_note(old, args.words.strip("\r\n"), lane.now(), spec_path.parent.name))
            old = paths.read_text(board)
    notes = read_notes(old)
    if args.format == "json":
        lane.output_json({"notes": notes})
    elif args.command == "note":
        lane.output("saved note %d in %s\n" % (len(notes), board))
    elif notes:
        lane.output("كلام المبدع لحد دلوقتي (حرفيًا):\n" + "\n\n".join(n["text"] for n in notes) + "\n")
    else:
        lane.output("none\n")
    return 0


def outline(spec, rep):
    slides = []
    for slide in spec["slides"]:
        strings = lane.csqa.slide_strings(slide, False, True)
        title = slide.get("headline") or slide.get("title") or slide.get("body") or ""
        slides.append({"id": slide["id"], "type": slide["type"], "text": lane.one_line(cstext.strip_markup(title))[:80],
                       "words": sum(lane.words(s) for s in strings), "sourceIds": slide.get("sourceIds", [])})
    return {"id": spec["id"], "rev": spec["rev"], "style": spec["style"]["presetId"], "slides": slides,
            "sources": spec.get("sources", []), "structure": rep["structure"],
            "qa": {k: v for k, v in rep["qa"].items() if k != "results"}}


def main(argv=None):
    paths.ensure_utf8_stdio()
    cli = parser()
    args, extra = cli.parse_known_args(argv)
    # argparse's optional positional cannot resume after --field in a subparser.
    if args.command == "text" and args.value is None and len(extra) == 1 and not extra[0].startswith("--"):
        args.value, extra = extra[0], []
    if extra:
        cli.error("unrecognized arguments: " + " ".join(extra))
    if not args.spec:
        cli.error("the following arguments are required: --spec FILE (before or after the command)")
    raw_spec = Path(args.spec)
    spec_path = raw_spec.resolve()
    try:
        paths.refuse_foreign_link(raw_spec, "the spec")
        if args.command in ("note", "notes"):
            return board_notes(args, spec_path)
        brand = lane.read_json(Path(args.brand)) if args.brand else None
        if brand is not None and not isinstance(brand, dict):
            raise CSError("E_INPUT", "the brand must be a JSON object")
        with lane.post_lock(spec_path):
            spec = lane.read_json(spec_path)
            before = spec_path.read_bytes()
            errors = lane.schema_errors(spec, legacy=True)
            if errors:
                raise CSError("E_SCHEMA", "; ".join(e["path"] + " " + e["message"] for e in errors[:8]))
            if args.expect_rev is not None and spec.get("rev") != args.expect_rev:
                raise CSError("E_CONFLICT", "expected rev %s, found %s" % (args.expect_rev, spec.get("rev")))
            if args.command == "check-hook":
                return check_current_hook(args, spec)
            notes = []
            fixes = corrections(args, spec) if args.command == "proof" and args.file else ([], [])
            if args.command == "reset-record":
                fresh = lane.new_record(spec, lane.own_lines(spec_path))
                lane.discard_record(spec_path, spec.get("locale"))
                paths.write_json(lane.record_path(spec_path), fresh)
                notes.append("saved edits backed up as spec.edits.json.bak; the spec is unchanged")
                rep = lane.check_spec(copy.deepcopy(spec), brand, legacy=True)
            elif args.command == "claim":
                notes.extend(claim_command(args, spec))
                rep = lane.check_spec(spec, brand, legacy=True)
                if args.action != "list":
                    if spec_path.read_bytes() != before:
                        raise CSError("E_CONFLICT", "spec changed during the claim review; run it again")
                    spec["rev"] = int(spec.get("rev") or 0) + 1
                    spec.setdefault("meta", {}).update({"updatedAt": lane.now(), "updatedBy": "tool"})
                    if getattr(args, "shown", None) and lane.record_path(spec_path).exists():
                        with contextlib.suppress(CSError):  # slides changed in the Studio: the next edit says so
                            record = lane.read_record(spec_path, spec)
                            record["edits"].append(args.shown)  # writing the post again keeps it
                            paths.write_json(lane.record_path(spec_path), record)
                    paths.write_json(spec_path, spec)
            elif args.command == "approve":
                if args.stage == "design" and not brand:
                    usage("approve design needs --brand <the post's brand.json>: the approval covers the brand's look, so a brand change must clear it")
                if args.stage == "script":
                    if "claims" not in spec:
                        csclaims.seed(spec)
                    csclaims.refresh(spec, "team")
                    open_items = csclaims.unpresented(spec)
                    if open_items["added"] or open_items["caveats"] or open_items["decided"]:
                        raise CSError("E_CONFLICT", "اعرض للمبدع الأول اللي الفريق ضافه على كلامه (%d) وتنبيهات المصادر (%d) وقرارات الفريق على الادعاءات (%d) بالأمر claim present، وبعدين وافق على السكريبت. "
                                      "Show the creator what the team added to his words (%d), the source caveats (%d) and the team's decisions on claims (%d) with claim present, then approve the script."
                                      % tuple(len(open_items[k]) for k in ("added", "caveats", "decided", "added", "caveats", "decided")))
                # Approval is an observation of the current file, never replayable editing intent.
                previous = copy.deepcopy(spec)
                media = approval.media_digests(spec, spec_path.parent, required=args.stage == "design")
                if args.stage == "design" and approval.verify_shots(spec, spec_path.parent):
                    bad = approval.verify_shots(spec, spec_path.parent)
                    raise CSError("E_INPUT", "لقطة الشاشة (%s) مش مطابقة لأصلها المحفوظ في shots/original أو لسجلها: سجّلها من جديد بالأمر shot register. "
                                  "A screenshot (%s) does not match the original kept in shots/original or its record: register it again with shot register." % ("، ".join(bad), ", ".join(bad)))
                lane.bump(spec, previous, brand, spec_path.parent)
                spec["approvals"][args.stage] = approval.stamp(spec, args.stage, lane.now(), "chat", brand, media)
                approval.clear_pending(spec, args.stage)
                if args.stage == "design" and spec.get("frozen"):
                    spec["checkpoint"] = "ready"  # ready means an approved layout that verifies; only the Studio captures one
                elif spec.get("checkpoint") in ("angle", "script"):
                    spec["checkpoint"] = "design"
                rep = lane.check_spec(spec, brand, legacy=True)
                if args.stage == "design" and (rep["structure"] or rep["qa"]["counts"]["block"]):
                    raise CSError("E_SCHEMA", "resolve the design's open BLOCKs before approval: " +
                                  "; ".join([e["message"] for e in rep["structure"]] +
                                            [r["rule"] for r in rep["qa"]["results"] if r["sev"] == "BLOCK" and not r.get("overridden")]))
                if spec_path.read_bytes() != before:
                    raise CSError("E_CONFLICT", "spec changed before approval; review it again")
                paths.write_json(spec_path, spec)
                notes.append("approved %s at %s" % (args.stage, spec["approvals"][args.stage]["at"]))
            elif args.command != "show" and (args.command != "proof" or fixes[0]):
                previous = copy.deepcopy(spec)
                if "claims" not in spec:
                    csclaims.seed(spec)  # the words the post already had
                    previous = copy.deepcopy(spec)
                record = lane.read_record(spec_path, spec)
                managed = lane.managed_plates(spec_path)
                if not lane.record_path(spec_path).exists():
                    lane.migrate_record(spec, record, managed)
                else:
                    lane.reconcile_fill(spec, record, managed)
                    lane.capture_design(spec, spec, record, managed=managed)
                shaped = []
                if args.command == "slide":
                    edits, shaped = reshape(args, spec, record)
                else:
                    edits = fixes[0] or [edit_for(args, spec, (brand or {}).get("ext"))]
                if edits[0].get("kind") == "keep-cta" or (args.command == "cta" and args.kind):
                    record["edits"] = [e for e in record["edits"] if e.get("kind") != "keep-cta"]
                record["edits"].extend(edits)
                notes = lane.replay_edits(spec, record, managed)
                follow, stale = own_captions(previous, spec)
                record["edits"].extend(follow)
                notes += [n for e in follow for n in lane.apply_edit(spec, e)] + stale + shaped
                lane.bind_all(spec)
                lane.bump(spec, previous, brand, spec_path.parent)
                csclaims.refresh(spec, "team", previous)
                keep = lane.recorded_keeps(record, spec)
                rep = lane.check_spec(spec, brand, keep, legacy=True)
                lane.saved_keep_marks(spec, rep, record)
                lane.save_post(spec_path, spec, record, before, legacy=True)
            else:
                rep = lane.check_spec(spec, brand, legacy=True)
        result = outline(spec, rep)
        if args.command == "approve":
            result["approval"] = spec["approvals"][args.stage]
        if args.command == "claim":
            result.update(claim_result(args, spec))
        result["notes"] = notes
        if args.command == "proof":
            listed = lambda some: [{"field": k, "text": v[2]} for k, v in some.items()]
            result.update({"changed": fixes[1]} if args.file else {"fields": listed(words_of(spec)), **({"figures": listed(figures_of(spec))} if figures_of(spec) else {})})
        if args.command == "choose-hook":
            result["hookCheck"] = args.hook_check_line
        status = 2 if rep["structure"] else rep["qa"]["exitCode"]
        result["exit"] = status
        if args.format == "json":
            lane.output_json(result)
        elif args.command == "claim" and args.action == "list":
            for row in result["claims"]:
                state = "dismissed" if row.get("review") == "dismissed" else row["status"]
                lane.output("%s · %s · %s · %s\n" % (row["id"], row["where"], " ".join(row["text"].split()), state))
        else:
            lines = ["%s: rev %d · %s" % (spec["id"], spec["rev"], result["style"])]
            if args.command == "show":
                lines += ["%s %-12s %d words · %s · sources %s" % (s["id"], s["type"], s["words"], s["text"], ", ".join(s["sourceIds"]) or "none") for s in result["slides"]]
                lines += ["source %s %s %s" % (s["id"], s["kind"], s.get("ref", "")) for s in result["sources"]]
            if args.command == "proof":
                lines += ["changed " + n for n in result["changed"]] if args.file else ["%s: %s" % (r["field"], lane.one_line(r["text"])) for r in result["fields"] + result.get("figures", [])]
            lines += ["note: " + n for n in notes]
            lines += lane.report(status, rep)
            if args.command == "choose-hook":
                lines.append(args.hook_check_line)
            lane.output("\n".join(lines) + "\n")
        return status
    except CSError as exc:
        return lane.error_status(exc)
    except OSError as exc:
        lane.output("cs-error: E_WRITE: %s\n" % exc, sys.stderr)
        return 73


if __name__ == "__main__":
    sys.exit(stats.run(main))
