"""The pre-publish card and the reasons it is refused (CONTRACT 8.10). Built from the handoff plus live creator confirmations; at the moment it is shown
everything on it is compared with its source again. Every refusal is a plain sentence for the creator with its next step."""
from __future__ import annotations

from . import CSError, paths
from .publish import (_card_code, _saved_card, card_file, load_handoff, now_iso, post_paths,
                      refusals, render_card, say)


def new_card_required(dialect, found=None):
    line = say("labels", "newCard", dialect)
    return {"ok": False, "text": line, "refusals": found or [{"code": "card-changed", "message": line, "step": "publish_kit.py card --for-approval"}]}


def already_live(post_dir, handoff, dialect):
    file = post_paths(post_dir)["published"]
    if not file.is_file() or not handoff:
        return None
    paths.confine(file, post_dir, "the publication record")
    records = paths.read_json(file, strict_keys=True)
    if not isinstance(records, dict) or not isinstance(records.get("published"), list):
        raise CSError("E_SCHEMA", "published.json needs a published list")
    platforms = {p["name"] for p in handoff["platforms"]}
    for row in reversed(records["published"]):
        if not isinstance(row, dict):
            raise CSError("E_SCHEMA", "invalid entry in published.json")
        if row.get("platform") in platforms and all(row.get(k) == handoff["kit"][k] for k in ("scriptFingerprint", "designFingerprint")):
            line = say("refusals", "already-live", dialect, url=row["url"], date=row["date"])
            return {"ok": False, "text": line, "refusals": [{"code": "already-live", "message": line,
                    "step": "Use --again only if the creator explicitly asked for another copy."}]}
    return None


def card(post_dir, spec: dict, brand, dialect: str, now=None, *, for_approval=False, same=None, again=False) -> dict:
    """Regular cards require both approvals. Only the delivery preview may precede them.
    A matching code checks a local snapshot, never the creator's permission."""
    result = _build_card(post_dir, spec, brand, dialect, now, for_approval, same, again)
    # A plain card only asks whether everything is recorded: its refusal leaves the card the creator is reading.
    if not result["ok"] and (for_approval or same is not None):
        card_file(post_dir).unlink(missing_ok=True)
    return result


def _build_card(post_dir, spec, brand, dialect, now, for_approval, same, again):
    handoff = load_handoff(post_dir)
    found = refusals(post_dir, spec, brand, dialect, now, for_approval=for_approval and same is None, handoff=handoff)
    if not again and not any(r["code"].startswith(("kit-", "handoff-")) for r in found):
        duplicate = already_live(post_dir, handoff, dialect)
        if duplicate:
            return duplicate
    if found:
        if same is not None:
            return new_card_required(dialect, found)
        return {"ok": False, "text": "\n".join("• " + r["message"] for r in found), "refusals": found}
    delivery = for_approval or same is not None
    if same is not None:
        saved = _saved_card(post_dir, handoff)
        if not saved or same != saved["code"]:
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
        paths.write_json(card_file(post_dir), {"code": result["code"], "text": built["text"], "at": at})
    return result
