"""The claims record: every statement on a post that could be wrong, and where it stands.

The helper only proposes. It reads the slide and caption text, finds sentences that carry a number, a date,
a price or "free", who can use something, a line somebody said, or a comparison, and writes them to
``spec["claims"]``. A person (the writer, the strategist, or the creator) then sources, confirms or dismisses
each one. The gates (SRC1) read the record; they never guess on their own.
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter
from functools import lru_cache

from . import canon, qa, rules

KINDS = ("number", "count", "date", "price", "availability", "attribution", "comparison", "other")
# The only reasons the team may give for setting a helper's false positive aside; anything else goes to the creator.
REASONS = {"name": "a version or product name", "count": "a count of items on the slide", "step": "a step number",
           "date-line": "a date that is today's date line"}

_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_RIGHTS_NUM = re.compile(r"\b(?:more|less|fewer|higher|lower|greater)\s+than\s+\d|(?:أكتر|اكتر|أكثر|اكثر|أقل|اقل)\s+من\s+\d|\b\w+er\s+than\b|(?:أفضل|افضل|أحسن|احسن)\s+من", re.I)
_NAMED = re.compile(r"\b[A-Z][A-Za-z]+|^[^؀-ۿ]*$")   # a Latin name, or a sentence with no Arabic in it
_SPLIT = qa.CLAIM_BREAK


@lru_cache(maxsize=1)
def _data() -> dict:
    """The marker lists and the clitic prefixes: data/qa-rules.json, SRC1.team-claim params, read by both engines' gates too."""
    params = rules.index()["checks"]["SRC1.team-claim"]["def"]["params"]
    return {"prefixes": tuple(params["prefixes"]), "markers": {k: frozenset(v) for k, v in params["markers"].items()}}


def _forms(word: str):
    yield word
    for p in _data()["prefixes"]:
        if len(word) > len(p) + 1 and word.startswith(p):
            yield word[len(p):]


def _tokens(sentence: str) -> list[str]:
    plain = qa.strip(sentence).translate(_DIGITS).lower()
    plain = re.sub(r"[ً-ٰٟـ]", "", plain)  # tashkeel and tatweel
    return re.findall(r"[a-z]+(?:-[a-z]+)*|[؀-ۿ]+", plain)


def _has(tokens: list[str], group: str) -> bool:
    words = _data()["markers"][group]
    return any(form in words for t in tokens for form in _forms(t))


def numeric_env(spec: dict) -> tuple:
    """What the number gate itself uses to tell a claimed figure from a count: its units, and the step-label words."""
    ctx = qa.Ctx(spec, None, None, None, False, None)
    P = ctx.param("SRC1.missing")
    return P, qa._unit_index(P.get("units")), qa._bind_labels(ctx)


_CLAUSE = re.compile(r"[،,:؛;]\s*")
_QUOTE = re.compile(r"[«“\"]")
_QUESTION = re.compile(r"[؟?]\s*$")


def _starts(tokens: list[str], group: str) -> bool:
    return bool(tokens) and any(form in _data()["markers"][group] for form in _forms(tokens[0]))


def _kind_of_clause(clause: str, whole: str, env: tuple | None) -> str | None:
    tokens = _tokens(clause)
    if _starts(tokens, "imperatives"):
        return None   # an instruction to the reader ("write it", "split it in two") says nothing that could be wrong
    plain = qa.strip(clause).translate(_DIGITS)
    digits = re.search(r"\d", plain) is not None
    has_number = _has(tokens, "numbers")
    if re.search(r"[$€£]\s*\d|\d\s*[$€£]", plain) or _has(tokens, "free") or _has(tokens, "price") or             ((digits or has_number) and _has(tokens, "currency")):
        return "price"
    if _has(tokens, "available") and not _has(tokens, "ui"):
        return "availability"   # who can use it; the state of a button or a bar is not a claim
    if _has(tokens, "said") and (_QUOTE.search(whole) or _NAMED.search(qa.strip(whole)) or _has(_tokens(whole), "sources")):
        return "attribution"    # said by somebody who can be named, or a report that can be found
    if (_has(tokens, "compare") and not _has(tokens, "quantity")) or _RIGHTS_NUM.search(plain):
        return "comparison"
    if _has(tokens, "months") or re.search(r"(?:19|20)\d\d", plain) or re.search(r"\d{1,2}[/-]\d{1,2}[/-]\d{2,4}", plain):
        return "date"
    if has_number:
        # a number word with a unit is a figure the number gate would stop; without one it is only a count of things, which is no claim
        idx = env[1] if env is not None else {}
        return "number" if any(qa._word_unit(t, idx) for t in tokens) else None
    if digits and env is not None and qa.find_claims(qa.strip(clause), *env):
        return "number"  # a figure with a unit, a percent or a currency sign; a bare count of items is not a claim
    return None


def kind_of(sentence: str, env: tuple | None = None) -> str | None:
    """The kind of claim a sentence carries, or None when it carries none. A question, an example, an instruction and a count of items or
    steps are not claims; the sentence is read clause by clause so that an instruction beside a fact does not hide the fact."""
    whole_tokens = _tokens(sentence)
    if not sentence.strip() or _QUESTION.search(qa.strip(sentence).strip()) or (whole_tokens and whole_tokens[0] in _data()["markers"]["examples"]):
        return None
    for clause in _CLAUSE.split(sentence):
        kind = _kind_of_clause(clause, sentence, env)
        if kind:
            return kind
    return None


def claim_id(where: str, text: str) -> str:
    return "clm-" + canon.hash16(where + "|" + " ".join(text.split()))[:8]


def _fields(spec: dict) -> list[dict]:
    rows = []
    for s in spec.get("slides") or []:
        if isinstance(s, dict):
            rows.extend(f for f in qa.slide_fields(s) if f["field"] not in ("sides.label", "bridge"))
            n = s.get("number")
            if isinstance(n, dict) and n.get("value") not in (None, ""):
                rows.append({"key": s.get("id", "s00") + ".number", "text": qa.number_text(s)})
    rows.extend(f for f in qa.caption_fields(spec, False) if f["field"] != "perSlide")
    return rows


def candidates(spec: dict) -> list[dict]:
    """Proposed claims: [{where, text, kind}] in reading order, one per sentence."""
    found, seen, env = [], set(), numeric_env(spec)
    for f in _fields(spec):
        for sentence in _SPLIT.split(qa.claim_text(f["text"]).strip()):
            sentence = sentence.strip()
            if not sentence:
                continue
            kind = kind_of(sentence, env) or ("number" if f["key"].endswith(".number") and re.search(r"\d", sentence) else None)  # SRC1 asks for its source, whatever its unit
            key = (f["key"], " ".join(sentence.split()))
            if kind and key not in seen:
                seen.add(key)
                found.append({"where": f["key"], "text": sentence, "kind": kind})
    return found


def present_texts(spec: dict, *, lines=False) -> dict:
    """{where: whole plain text of that field}, to test that a claim still stands where it was found."""
    if lines:
        return {f["key"]: qa.claim_text(f["text"]) for f in _fields(spec)}
    return {f["key"]: " ".join(qa.strip(f["text"]).split()) for f in _fields(spec)}


_LEAD_IN = re.compile(r"^(?:باختصار|ببساطة|الخلاصة|in short|simply put|in other words)\s*[،,:]\s+", re.I)


def _figure_key(row: dict):
    """Keep the whole proposition, including signs, ratios, units, subjects and qualifiers. Only presentation may vary."""
    text = unicodedata.normalize("NFC", row["text"]).translate(_DIGITS)
    if not re.search("[0-9]", text) and not _has(_tokens(text), "numbers"):
        return None
    text = _LEAD_IN.sub("", " ".join(text.split())).rstrip(".!۔")
    text = re.sub(r"\s*[%٪]", "%", text.replace("٫", "."))
    return row["where"], row["kind"], text


def _figure_context(spec: dict) -> dict:
    """The material behind SRC1's links, and the surrounding copy that identifies a standalone stat."""
    sources = {s["id"]: s for s in spec.get("sources") or [] if isinstance(s, dict)}
    result = {}
    for slide in spec.get("slides") or []:
        ids = list(slide.get("sourceIds") or [])
        if (slide.get("number") or {}).get("sourceId"):
            ids.append(slide["number"]["sourceId"])
        linked = {i: sources.get(i) for i in ids}
        fields = [f for f in qa.slide_fields(slide) if f["field"] not in ("number", "bridge")]
        copy = {f["key"]: " ".join(qa.strip(f["text"]).split()) for f in fields}
        labels = {f["key"]: copy[f["key"]] for f in fields if f["field"] in ("title", "headline", "kicker", "sub")}
        for where in copy:
            result[where] = linked, {k: v for k, v in labels.items() if k != where}
        if slide.get("number"):
            result[slide["id"] + ".number"] = linked, copy
    return result


def _containers(field: str, words: str) -> list[str]:
    """Never let a manual figure span survive solely because it occurs in a different sentence."""
    return [s for s in (" ".join(t.split()) for t in _SPLIT.split(field)) if words in s]


def _restore(spec: dict, old: list, previous: dict | None) -> None:
    """Restore only one-to-one matches in the same field. Keep the new sentence's identity and authorship on edits."""
    if not old:
        return
    now = present_texts(spec, lines=True)
    prior = present_texts(previous, lines=True) if previous is not None else {}
    rows = {c["id"]: c for c in spec["claims"]}
    old_ids = {c["id"] for c in old}
    before = _figure_context(previous) if previous is not None else {}
    after = _figure_context(spec) if previous is not None else {}
    counts = Counter(_figure_key(c) for c in old)
    forms = Counter(_figure_key(c) for c in rows.values())
    by_form = {_figure_key(c): c for c in rows.values()}
    for c in old:
        where, key = c["where"], _figure_key(c)
        words = " ".join(c["text"].split())
        if key and c.get("decidedBy") and before.get(where) != after.get(where):
            continue
        row = rows.get(c["id"])
        if row and row["where"] == where and " ".join(row["text"].split()) == words:
            row.update({k: v for k, v in c.items() if k not in ("where", "text")})
        elif key and counts[key] == forms[key] == 1 and c.get("decidedBy") and c.get("reason") != "legacy":
            by_form[key].update({k: v for k, v in c.items() if k not in ("id", "where", "text", "kind", "introducedBy")})
        elif words in " ".join(now.get(where, "").split()):
            # A manual span may live inside an unchanged sentence. A previous whole claim becoming a substring of
            # a newly qualified one ("up to 37%") must never answer for the new words.
            if key and previous is not None and _containers(prior.get(where, ""), words) != _containers(now[where], words):
                continue
            if key and any(r["where"] == where and r["id"] not in old_ids and words in " ".join(r["text"].split())
                           for r in rows.values()):
                continue
            spec["claims"].append(dict(c))


def refresh(spec: dict, origin: str, previous: dict | None = None) -> None:
    """Keep the record in line with the text: reviewed claims stay, new sentences are proposed, gone ones leave.

    ``origin`` says who wrote what is new: ``creator-script`` for the creator's own words at import,
    ``team`` for anything written or changed by a tool after that."""
    old = [c for c in spec.get("claims") or [] if isinstance(c, dict)]
    spec["claims"] = [{"id": claim_id(c["where"], c["text"]), **c, "introducedBy": origin,
                       "review": "proposed", "status": "not-checked"} for c in candidates(spec)]
    _restore(spec, old, previous)


def carry_review(spec: dict, previous: dict | None) -> None:
    """Rebuilding and editing use the same decision and source matching rules."""
    before = [c for c in (previous or {}).get("claims") or [] if isinstance(c, dict) and c.get("id")]
    _restore(spec, before, previous)


def parse_ref(spec: dict, ref: str) -> dict:
    row = next((c for c in spec.get("claims") or [] if isinstance(c, dict) and c.get("id") == ref), None)
    if row is None:
        raise ValueError("unknown claim %s; list them with: claim list" % ref)
    return row


def add_manual(spec: dict, where: str, text: str, kind: str) -> dict:
    fields = present_texts(spec)
    spelt = re.fullmatch(r"(s[0-9]+\.[a-z]+)\.([0-9]+)\.([a-z]+)", where)   # "s04.items.2.text", the way the spec spells the place
    if spelt:
        where = next((w for w in ("%s-%s.%s" % spelt.group(1, 3, 2), "%s.%s" % spelt.group(1, 2)) if w in fields), where)
    if where not in fields:
        raise ValueError("no text at %s; valid places: %s" % (where, ", ".join(sorted(fields)[:12])))
    if " ".join(text.split()) not in fields[where]:
        raise ValueError("the words are not in %s; copy them exactly as they appear there" % where)
    cid = claim_id(where, text)
    row = next((c for c in spec.setdefault("claims", []) if c.get("id") == cid), None)
    if row is None:
        row = {"id": cid, "where": where, "text": text, "kind": kind, "introducedBy": "team",
               "review": "confirmed", "status": "not-checked"}
        spec["claims"].append(row)
    else:
        row.update(kind=kind, review="confirmed")
    return row


def seed(spec: dict) -> None:
    """The first claims record of a post made before it existed. The words were already there, so they do not gate:
    a ready script's are the creator's own; a team post keeps the old rule for its figures and sets the rest aside."""
    ready = spec.get("ext", {}).get("source") == "creator-script"
    refresh(spec, "creator-script" if ready else "team")
    if not ready:
        for c in spec["claims"]:
            if c["kind"] != "number":
                c.update(review="dismissed", reason="legacy", decidedBy="team")


def fold(text: str) -> str:
    """The form on which \"is this the creator's own sentence\" is decided, for that comparison only: NFC, tashkeel and tatweel
    removed, Arabic-Indic and Persian digits unified, punctuation removed, whitespace collapsed. Twin of fold in approval.js."""
    t = unicodedata.normalize("NFC", text)
    t = re.sub("[\\u064b-\\u065f\\u0670\\u0640]", "", t).translate(_DIGITS)
    t = "".join(c for c in t if not unicodedata.category(c).startswith("P"))
    return " ".join(t.split())


def _text_fields(spec: dict) -> list[tuple[str, str]]:
    """The words a reader sees, for the comparison with the creator's own: (where, text) in reading order."""
    out = []
    for s in spec.get("slides") or []:
        if not isinstance(s, dict):
            continue
        sid = s.get("id", "s00")
        for f in ("kicker", "headline", "title"):
            out.append((sid + "." + f, s.get(f)))
        n = s.get("number")
        if isinstance(n, dict) and n.get("value") not in (None, ""):
            out.append((sid + ".number", qa.number_text(s)))
        for f in ("sub", "body"):
            out.append((sid + "." + f, s.get(f)))
        for i, b in enumerate(s.get("bullets") or []):
            out.append((sid + ".bullets." + str(i), b))
        for i, side in enumerate(s.get("sides") or []):
            if isinstance(side, dict):
                out.append((sid + ".sides." + str(i), side.get("text")))
        out.append((sid + ".attribution", s.get("attribution")))
        if isinstance(s.get("cta"), dict):
            out.append((sid + ".cta", s["cta"].get("text")))
        out.extend((sid + "." + k, v) for k, v in text_visual(s))
    pack = spec.get("captionPack")
    if isinstance(pack, dict):
        out.extend(("caption." + k, pack.get(k)) for k in ("firstLine", "keywordLine", "body", "cta"))
    return [(k, v) for k, v in out if isinstance(v, str) and v.strip()]


def text_visual(slide: dict):
    from . import text as cstext
    return cstext.visual_fields(slide)


def sentences(spec: dict, caption: bool = True) -> list[dict]:
    """Every sentence of the slides (and the caption): [{where, text, key}], key = a short hash of the folded words."""
    out = []
    for where, text in _text_fields(spec):
        if not caption and where.startswith("caption."):
            continue
        for sentence in _SPLIT.split(qa.strip(text).strip()):
            folded = fold(sentence)
            if folded:
                out.append({"where": where, "text": " ".join(sentence.split()), "key": canon.hash16(folded)[:8]})
    return out


def import_words(spec: dict, caption: bool = False) -> list[str]:
    """What the creator handed over, kept so that everything else in a ready script can be called the team's."""
    return sorted({s["key"] for s in sentences(spec, caption)})


def add_caption_words(spec: dict) -> None:
    """The creator wrote the caption himself and it was split in through fill: his caption is his words."""
    imp = (spec.get("ext") or {}).get("scriptImport")
    if isinstance(imp, dict) and "words" in imp:
        imp["words"] = sorted(set(imp["words"]) | {s["key"] for s in sentences(spec) if s["where"].startswith("caption.")})


def additions(spec: dict) -> list[dict]:
    """In a ready script: every sentence that is not in the creator's imported words, a claim or not."""
    ext = spec.get("ext") or {}
    words = (ext.get("scriptImport") or {}).get("words")
    if ext.get("source") != "creator-script" or words is None:
        return []
    return [s for s in sentences(spec) if s["key"] not in set(words)]


def _decision_key(c: dict) -> str:
    return "%s:%s:%s:%s" % (c["id"], c.get("decidedAt", ""), c.get("status"), c.get("review"))


def team_decisions(spec: dict) -> list[dict]:
    """Every decision the team took on a claim (a source attached, set aside as not a claim), all kinds."""
    return [c for c in spec.get("claims") or [] if isinstance(c, dict) and c.get("decidedBy") == "team" and c.get("reason") != "legacy"]


def _caveat_key(c: dict) -> str:
    return c["id"] + ":" + canon.hash16(c.get("caveat", ""))[:8]


def unpresented(spec: dict) -> dict:
    """What the creator has not been shown yet: team additions to his script, caveats that came with sources, and every
    decision the team took on a claim since the last presentation."""
    shown = (spec.get("ext") or {}).get("claimsPresented") or {}
    added = [s for s in additions(spec) if s["key"] not in set(shown.get("added") or ())]
    caveats = [c for c in spec.get("claims") or [] if isinstance(c, dict) and c.get("caveat")
               and c.get("review") != "dismissed" and _caveat_key(c) not in set(shown.get("caveats") or ())]
    decided = [c for c in team_decisions(spec) if _decision_key(c) not in set(shown.get("decided") or ())]
    return {"added": added, "caveats": caveats, "decided": decided}


def _decision_label(c: dict) -> str:
    if c.get("review") == "dismissed":
        return "not a claim: " + REASONS.get(c.get("reason"), c.get("reason", ""))
    return "sourced as " + str(c.get("status"))


def present(spec: dict, label: dict) -> dict:
    """What the creator is told: the words the team added (once), every caveat that came with a source, and every decision
    the team took on a claim (every time)."""
    pending = unpresented(spec)
    claims = [c for c in spec.get("claims") or [] if isinstance(c, dict)]
    decisions = team_decisions(spec)
    result = {
        "addedMaterial": [{"where": s["where"], "text": s["text"]} for s in pending["added"]],
        "caveats": [{"where": c["where"], "text": "%s «%s»: %s" % (label["caveat"], c["text"], c["caveat"])}
                    for c in claims if c.get("caveat") and c.get("review") != "dismissed"],
        "teamDecisions": [{"where": c["where"], "text": c["text"], "decision": _decision_label(c)} for c in decisions],
        "teamDismissed": [{"where": c["where"], "text": c["text"], "reason": REASONS.get(c.get("reason"), c.get("reason", ""))}
                          for c in decisions if c.get("review") == "dismissed"],
    }
    shown = spec.setdefault("ext", {}).setdefault("claimsPresented", {"added": [], "caveats": []})
    shown["added"] = sorted({s["key"] for s in additions(spec)})
    shown["caveats"] = sorted(_caveat_key(c) for c in claims if c.get("caveat") and c.get("review") != "dismissed")
    shown["decided"] = sorted(_decision_key(c) for c in decisions)
    return result
