"""The creator's publishing route, kept in the brand's ``ext`` space (CONTRACT 8.10).

``ext.publish`` keeps the 1.2.0 meaning (the string ``manual`` or ``tool``); the details live in ``ext.publishRoute``, a closed object
with these keys only: ``kind``, ``tool``, ``profile``, ``platforms``, ``staging``, ``never``, ``savedAt``. A route is a preference: it
never grants permission to publish, and it holds no secret. A value shaped like a key, token or password is refused, so nothing of the
kind can be written even by mistake.
"""
from __future__ import annotations

import re

from . import CSError

KINDS = ("manual", "tool")
PLATFORMS = ("instagram", "facebook", "threads", "tiktok", "youtube", "linkedin", "x", "pinterest", "bluesky")
KEYS = ("kind", "tool", "profile", "platforms", "staging", "never", "savedAt")
NEVER_MAX = 5
NEVER_LEN = 140
NAME_LEN = 60

_NAME = re.compile(r"^[^\s/\\:@=<>?#&%][^/\\:@=<>?#&%\r\n\t]{0," + str(NAME_LEN - 1) + r"}$")
_SECRET_WORDS = re.compile(r"(?i)(api[ _-]?key|secret|passw(?:or)?d|bearer|authorization|access[ _-]?token|refresh[ _-]?token|private[ _-]?key|client[ _-]?secret|\btoken\s*[:=])")
_SECRET_PREFIX = re.compile(r"(?i)\b(?:sk|pk|rk|ghp|gho|xox[abp]|eyJ|AKIA|AIza|ya29|shpat)[-_.A-Za-z0-9]{8,}")
_LONG_RUN = re.compile(r"[A-Za-z0-9_\-+/=.]{28,}")
_ASSIGNED = re.compile(r"(?i)\b(?:api[ _-]?key|secret|passw(?:or)?d|token|authorization)\s*[:=]\s*\S{4,}|\bbearer\s+[A-Za-z0-9._~+/=-]{8,}")


def _blob(value: str) -> bool:
    """A long hex run, or a long mixed letters-and-digits run (base64, a key id), as one word: never a name, never a sentence of the creator's."""
    for word in value.split():
        w = word.strip(".,;:()[]{}\"'")
        if re.fullmatch("[A-Fa-f0-9]{16,}", w):
            return True
        if len(w) >= 20 and re.fullmatch("[A-Za-z0-9+/=_-]+", w) and re.search("[0-9]", w) and re.search("[A-Za-z]", w):
            return True
    return False


def looks_secret(value, words: bool = True) -> bool:
    """True for a string shaped like a credential: a known prefix, a credential assigned a value («token=…», «Bearer …»), a long unbroken run of key characters and, for
    names (``words``), a bare credential word. A sentence the creator writes («never ask for my password») is held only to the first three."""
    if not isinstance(value, str):
        return False
    return bool((words and _SECRET_WORDS.search(value)) or _ASSIGNED.search(value) or _SECRET_PREFIX.search(value) or _LONG_RUN.search(value) or _blob(value))


def _name(label: str, value, required: bool):
    if value is None or value == "":
        if required:
            raise CSError("E_USAGE", "the route needs the %s" % label)
        return None
    value = " ".join(str(value).split())
    if len(value) > NAME_LEN or not _NAME.match(value):
        raise CSError("E_USAGE", "%s: a plain name of at most %d characters, no address and no symbols such as / : @ =" % (label, NAME_LEN))
    if looks_secret(value):
        raise CSError("E_USAGE", "the %s looks like a key or a token. The plugin never stores a secret: keep it in the tool's own settings, never here or in chat" % label)
    return value


def build(kind, tool=None, profile=None, platforms=None, staging=None, never=None, now=None) -> dict:
    """The route object, checked. Raises CSError (E_USAGE) with a message that says what to change."""
    if kind not in KINDS:
        raise CSError("E_USAGE", "the route is one of: %s" % ", ".join(KINDS))
    route = {"kind": kind}
    if kind == "tool":
        route["tool"] = _name("tool name", tool, True)
        route["profile"] = _name("profile name", profile, False) or ""
        if not route["profile"]:
            del route["profile"]
        if staging is not None:                       # only what the creator said: nothing is assumed
            route["staging"] = bool(staging)
    elif tool or profile:
        raise CSError("E_USAGE", "a manual route has no tool or profile; choose the tool route to name them")
    chosen = list(dict.fromkeys(str(p).strip().lower() for p in (platforms or ["instagram"]) if str(p).strip()))
    bad = [p for p in chosen if p not in PLATFORMS]
    if bad or not chosen:
        raise CSError("E_USAGE", "platforms: choose from %s (Instagram only unless the creator named others)" % ", ".join(PLATFORMS))
    route["platforms"] = chosen
    rules = [" ".join(str(r).split()) for r in (never or []) if str(r).strip()]
    if len(rules) > NEVER_MAX or any(len(r) > NEVER_LEN for r in rules):
        raise CSError("E_USAGE", "what the assistant must never do: at most %d lines of %d characters" % (NEVER_MAX, NEVER_LEN))
    if any(looks_secret(r, words=False) for r in rules):
        raise CSError("E_USAGE", "a line looks like a key or a token. The plugin never stores a secret")
    if rules:
        route["never"] = rules
    if now:
        route["savedAt"] = now
    return route


def check(route) -> list[str]:
    """Problems with a stored route (empty when it is sound). Used when a brand is read, never to change it."""
    if not isinstance(route, dict):
        return ["the route is not an object"]
    problems = ["unknown key %s" % k for k in route if k not in KEYS]
    try:
        build(route.get("kind"), route.get("tool"), route.get("profile"), route.get("platforms"), route.get("staging"), route.get("never"))
    except CSError as exc:
        problems.append(str(exc))
    return problems


def apply(brand: dict, route: dict | None) -> None:
    """Write (or clear) the route in ``brand.ext`` and keep ``ext.publish`` as 1.2.0 reads it."""
    ext = brand.setdefault("ext", {})
    if route is None:
        ext.pop("publishRoute", None)
        ext.pop("publish", None)
        if not ext:
            brand.pop("ext", None)
        return
    ext["publishRoute"] = route
    ext["publish"] = route["kind"]


def read(brand) -> dict | None:
    """The saved route, or what an older brand says (the bare ``manual``/``tool`` string), or None when nothing was saved. When the two
    disagree (1.2.0's ``set --path ext.publish`` ran after the route was saved) the plain string wins and the details are not trusted."""
    ext = (brand or {}).get("ext") or {}
    saved, legacy = ext.get("publishRoute"), ext.get("publish")
    if isinstance(saved, dict) and saved.get("kind") in KINDS and legacy in (None, saved["kind"]):
        return saved
    if legacy in KINDS:
        return {"kind": legacy, "platforms": ["instagram"]}
    return None
