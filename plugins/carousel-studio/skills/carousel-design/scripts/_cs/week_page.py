"""The page a creator reviews a week on (build_studio.py --week FILE).

FILE is written by content-plan's week.py: {"week", "round", "dates", "posts": [{"slot", "v", "day", "when", "title", "ok", "check": [...],
"caption": {"before", "text", "after", "was", "note"}, "slides": [{"id", "alt", "note", "file": a PNG, "clip": the moving cover's MP4,
"was": the name of the picture the creator saw before, "fresh"}]}]}.
Every picture is kept once beside FILE as pages/<name>.webp, named by the bytes it was made from: the next round only converts what changed,
and what the creator saw before is still there to compare with. The page carries the words and pictures listed here and nothing else of a post.
"""
from __future__ import annotations

import base64
import hashlib
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import paths, studio_page

PNG = b"\x89PNG\r\n\x1a\n"
CSS = "runtime/week.css"
STRINGS = "runtime/ui-strings-week.json"
POST = {"slot": str, "v": str, "day": str, "when": str, "title": str, "ok": bool}
SLIDE = {"id": str, "alt": str, "note": str, "fresh": bool}
CAPTION = {k: str for k in ("before", "text", "after", "was", "note")}
MIME = {".webp": "data:image/webp;base64,", ".mp4": "data:video/mp4;base64,"}


def only(obj, kinds: dict) -> dict:
    return {k: obj[k] for k, kind in kinds.items() if isinstance(obj.get(k), kind) and obj[k] not in ("", False)}


def refuse(B, message: str):
    raise B.BuildError("E_SCHEMA", f"--week: {message}", B.EX_INVALID)


def name_of(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()[:16]


def read_week(B, file: Path) -> tuple[dict, dict[str, Path], dict[str, Path]]:
    """The page's own copy of the week, and the pictures and moving covers it needs: {name: where its bytes come from}."""
    data = B.read_json(file)
    posts = data.get("posts") if isinstance(data, dict) else None
    if not isinstance(posts, list) or not posts or not all(isinstance(data.get(k), t) for k, t in (("week", str), ("round", int), ("dates", str))):
        refuse(B, "needs week, round, dates and at least one post")
    kept, pictures, clips, out = file.parent / "pages", {}, {}, []
    for post in posts:
        slides = []
        for slide in post.get("slides") or []:
            row, source = only(slide, SLIDE), Path(slide.get("file") or "")
            if not source.is_file() or (raw := source.read_bytes())[:8] != PNG:
                refuse(B, f"{post.get('slot')} {slide.get('id')}: no picture at {source}; export the post first")
            row["pic"] = name_of(raw)
            pictures[row["pic"]] = source
            if slide.get("clip") and (film := Path(slide["clip"])).is_file():
                row["clip"] = name_of(film.read_bytes())
                clips[row["clip"]] = film
            was = str(slide.get("was") or "")
            if was and was != row["pic"]:       # what they saw is gone from this computer: the slide is new to them all the same
                row.update({"was": was} if was.isalnum() and (kept / f"{was}.webp").is_file() else {"changed": True})
            slides.append(row)
        if not slides or not post.get("slot") or not post.get("day"):
            refuse(B, "every post needs slot, day and slides")
        out.append({**only(post, POST), "slides": slides, "caption": only(post.get("caption") or {}, CAPTION),
                    "check": [n for n in post.get("check") or [] if isinstance(n, str)]})
    return {"week": data["week"], "round": data["round"], "dates": data["dates"], "posts": out}, pictures, clips


def keep(file: Path, raw: bytes) -> None:
    half = file.with_suffix(".tmp")
    half.write_bytes(raw)
    half.replace(file)


def keep_pictures(B, folder: Path, pictures: dict[str, Path]) -> None:
    new = {name: str(source) for name, source in pictures.items() if not (folder / f"{name}.webp").is_file()}
    if not new:
        return
    try:
        made = studio_page.helper("pages", new)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        raise B.BuildError("E_NO_CAPABILITY", f"the pictures of the week could not be prepared: {exc}", B.EX_INTERNAL) from exc
    for name, source in new.items():
        if not made.get(name):
            raise B.BuildError("E_NO_CAPABILITY", f"{source} could not be prepared for the page", B.EX_INTERNAL)
        keep(folder / f"{name}.webp", base64.b64decode(made[name]))


def keep_clip(folder: Path, name: str, source: Path) -> None:
    """A small copy of a moving cover. Without one the page shows its picture."""
    target, half = folder / f"{name}.mp4", folder / f"{name}.half.mp4"
    if target.is_file():
        return
    try:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(source), "-vf", "scale=540:-2", "-c:v", "libx264", "-crf", "30", "-preset", "slow",
                        "-pix_fmt", "yuv420p", "-an", "-movflags", "+faststart", str(half)], capture_output=True, timeout=60, check=True)
        half.replace(target)
    except (OSError, subprocess.SubprocessError):
        half.unlink(missing_ok=True)


def logo_of(B, brand: dict, home: Path) -> str:
    """The creator's logo, small: the one their saved look carries, else the brand's own."""
    logo = ((brand.get("visual") or {}).get("logo") or {}).get("dataUri") or ""
    look = home / "identity" / "identity.json"
    if (brand.get("ext") or {}).get("identity") and look.is_file():
        doc = B.read_json(look)
        row = next((a for a in doc.get("assets") or [] if a["id"] == (doc.get("chrome") or {}).get("logo")), None)
        if row and (file := paths.confine(look.parent / row["file"], look.parent)).is_file():
            logo = f"data:{row['mime']};base64,{base64.b64encode(file.read_bytes()).decode('ascii')}"
    if not logo.startswith("data:image/"):
        return ""
    try:
        small = studio_page.helper("logos", {"logo": logo}).get("logo")
    except (OSError, ValueError, subprocess.SubprocessError):
        small = None
    return studio_page.WEBP + small if small else logo


def words(B, root: Path) -> dict:
    """The page's own words, and the few it shares with the Studio."""
    shared = {k: v for k, v in B.read_json(root / "runtime" / "ui-strings.json")["strings"].items() if k.startswith("common.")}
    return {**shared, **B.read_json(root / STRINGS)["strings"]}


def build(B, args) -> tuple[str, dict]:
    """The page and what to say about it. `B` is build_studio, whose helpers assemble every page of the plugin."""
    root = Path(args.skill_root).resolve() if args.skill_root else Path(__file__).resolve().parents[2]
    if not args.brand:
        raise B.BuildError("E_USAGE", "--week needs --brand", B.EX_USAGE)
    file, profile = Path(args.week).resolve(), Path(args.brand).resolve()
    brand, folder = B.read_json(profile), file.parent / "pages"
    week, pictures, clips = read_week(B, file)
    folder.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=4) as pool:
        films = [pool.submit(keep_clip, folder, name, source) for name, source in clips.items()]
        logo = pool.submit(logo_of, B, brand, profile.parent)
        keep_pictures(B, folder, pictures)
        for film in films:
            film.result()
    files = {f"{name}.webp" for name in pictures} | {f"{s['was']}.webp" for p in week["posts"] for s in p["slides"] if s.get("was")}
    files |= {f"{name}.mp4" for name in clips if (folder / f"{name}.mp4").is_file()}
    media = {(p := Path(f)).stem: MIME[p.suffix] + base64.b64encode((folder / f).read_bytes()).decode("ascii") for f in sorted(files)}
    for post in week["posts"]:
        for slide in post["slides"]:
            if slide.get("clip") not in media:
                slide.pop("clip", None)
    strings = words(B, root)
    dialect = B.pick_ui_dialect(args, None, brand, B.read_json(root / "data" / "locale-defaults.json"))
    fonts, _, used = B.build_fonts(root, [], check_hash=not args.no_validate)
    code = B.js_safe(B.read_text(root / "runtime" / "cs-week.js"), "cs-week.js")
    css = B.read_text(root / "runtime" / "studio.css") + B.read_text(root / CSS)
    config = {"engine": B.ENGINE, "view": "week", "uiDialect": dialect, "digits": (brand.get("locale") or {}).get("digits") or "western"}
    blocks = [B.json_block("cs-config", config), B.json_block("cs-brand", {"name": str(brand.get("name") or ""), "logo": logo.result()}),
              B.json_block("cs-week", week), B.json_block("cs-week-pictures", media), B.json_block("cs-ui-strings", {"strings": strings})]
    page = B.fill_template(B.read_text(root / "templates" / "week.html"), strings, dialect, brand.get("name", ""))
    page = B.fill_markers(page, {"NOTICE": B.html_comment(B.NOTICE), "STUDIO_CSS": css, "ICONS": B.icon_symbols(root), "FONTS": fonts,
                                 "BLOCKS": "\n".join(blocks), "CHUNKS": f'<script id="cs-chunk-week">\n{code}</script>'})
    size = lambda text: len(text.encode("utf-8"))
    parts = {"pictures": sum(map(len, media.values())), "fonts": size(fonts), "code": size(code)}
    parts["data"] = size(page) - sum(parts.values())
    return B.standalone(page, dialect) if args.standalone else page, {
        "bytesByPart": parts, "uiDialect": dialect, "view": "week", "rev": week["round"], "fonts": used, "presets": [], "chunks": ["week"],
        "buildId": hashlib.sha256(page.encode("utf-8")).hexdigest()[:12], "capabilities": {}, "warnings": []}
