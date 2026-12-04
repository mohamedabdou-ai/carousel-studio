"""Cover identity and local history, shared by the choice and approval commands."""
import re

from . import text


def cover_text(slide):
    return "\n".join(text.strip_markup(slide[k]).strip() for k in ("headline", "sub") if slide.get(k))


def cover_key(value):
    """Studio can split the ellipsis, wrap the line, bind spaces or move emphasis."""
    plain = text.convert_digits(text.strip_markup(value or ""), "western")
    return " ".join(re.sub(r"…|\.{3}", " ", plain).split())


def history(brand):
    """Join the 1.2.0-compatible rows with private details, in approval order."""
    details = (brand.get("ext") or {}).get("hookHistory") or {}
    memory = {e["postId"]: e for e in brand.get("creativeMemory") or [] if e.get("verdict") != "killed"}
    for row in (brand.get("hooks") or {}).get("history") or []:
        post = row["postId"]
        old = memory.get(post, {})
        cover = old.get("hook") if old.get("family", row.get("family")) == row.get("family") else None
        yield {"text": cover, **row, **details.get(post, {})}
