"""Which drawing a slide gets when nobody named one: the subject its words name, found with ``_cs/icons.py``.

``art`` is one slide's, ``cover_art`` is the cover's. Both answer ``{"icon": name}`` or ``{"object": name}``, the shape ``visual.anchor`` takes."""
from . import icons, text

# Marks that say yes, no, again or why, and nothing about the subject: drawn only when the words name nothing better.
SIGNS = frozenset("check check-check circle-check x circle-x circle-question-mark circle-alert info octagon repeat repeat-2 refresh-cw infinity ellipsis type hash".split())
# So are the ideas a title wraps around any subject (3 mistakes in, a plan for, the fastest way to): concepts in Arabic, the words themselves in English.
FRAMES = frozenset("calendar experiment-test failure-loss free mistake schedule-plan secret speed-fast".split())
FRAME_WORDS = frozenset("before best better choose day fast fastest first learn love mistake mistakes month need no plan same secret start stop time today truth try watch way week".split())


def said(slide):
    """What a slide says, as the search reads it: the title in full, the line under it for less."""
    pairs = (("title", "headline"), 100), (("body", "sub"), 60)
    words = ((next((str(slide[k]) for k in keys if str(slide.get(k) or "").strip()), None), w) for keys, w in pairs)
    return [{"text": text.strip_markup(v), "w": w} for v, w in words if v]


def _names_a_thing(hit):
    """Studying is a subject; «اتعلم …» only opens a title."""
    if hit["concept"]:
        return hit["concept"] not in FRAMES and not (hit["concept"] == "learning-study" and "تعلم" in hit["via"])
    return str(hit["via"]).lower() not in FRAME_WORDS


def hits(words, dialect="eg", k=30, topic=()):
    """The search's answers that may be drawn unasked. A lone word an icon carries is no subject when the sentence denies it («مش بيقطع») or it is a verb."""
    return [h for h in icons.find(words, dialect, k, topic=topic) if h["concept"] or not (h["neg"] or icons.in_a_verb(h["via"], dialect))]


def art(slide, dialect="eg", topic=(), subject=False):
    """The drawing of a slide's subject: the plan's own choice, else the pack's best match for its words. {} when nothing fits.

    ``topic`` is the subject of the whole post: it settles a word with two meanings, and it is what a slide draws when its own words name nothing.
    ``subject=True`` answers only when the words name a thing: no sign, no frame.
    """
    a = (slide.get("visual") or {}).get("anchor") or {}
    if a.get("kind") == "none":
        return {}
    if a.get("object"):
        return {"object": a["object"]}
    if a.get("icon") and icons.has(a["icon"]):
        return {"icon": a["icon"]}
    words, subjects = said(slide), [t for t in ([topic] if isinstance(topic, str) else topic or ()) if t != "arrows-ui"]     # an arrow is no subject
    found = hits(words, dialect, topic=subjects) if words else []
    found = [h for h in found if (h["name"], str(h["via"]).lower()) != ("turkish-lira", "try")]   # TRY is a currency code; a title means the verb
    if not found:
        return {}
    top = max(h["score"] for h in found)
    strong = [h for h in found if h["name"] not in SIGNS and h["score"] >= 0.4 * top]
    named = [h for h in strong if _names_a_thing(h)]
    if subject and not named:
        return {}
    named = named or strong or found
    line, drawn = " ".join(w["text"] for w in words), {c["id"]: c["icons"] for c in icons.concepts(words, dialect, subjects)}

    def order(hit):
        """The strongest match; of equals, the word the reader meets first (no word: what the post is about most), then the drawing that shows it best."""
        at, own = line.find(hit["via"]) if hit["via"] else -1, drawn.get(hit["concept"]) or []
        if at < 0:
            at = len(line) + (subjects.index(hit["via"]) if hit["via"] in subjects else 0)
        return -hit["score"], at, own.index(hit["name"]) if hit["name"] in own else 0

    return {"icon": min(named, key=order)["name"]}


def cover_art(spec, dialect="eg", subject=None):
    """The drawing of a post's cover: what its headline names, then what the post is about, then the line under the headline, then the other slides.

    A light bulb, legible and easy to replace, when no word names a thing to draw.
    """
    slides = spec.get("slides") or []
    cover = next((s for s in slides if s.get("type") == "cover"), {})
    if subject is None:
        subject = icons.topic([f for s in slides for f in said(s)], dialect)
    for named in True, False:
        for about in {"title": cover.get("headline")}, {"title": (spec.get("brief") or {}).get("topic")}, cover:
            if found := art(about, dialect, subject=named):
                return found
    return art(cover, dialect, subject) or {"icon": "lightbulb"}
