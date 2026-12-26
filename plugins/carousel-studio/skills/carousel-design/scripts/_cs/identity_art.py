"""Local pictures, sampling and design choices for identity.py. No image library or network."""

from __future__ import annotations

import base64
import copy
import hashlib
import json
import os
import re
import struct
import subprocess
import tempfile
import zlib
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree

from . import canon, color, identity as I, paths, publish

CAP = 2_000_000
MIME = {"png": "image/png", "svg": "image/svg+xml", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp"}


class Refusal(Exception):
    def __init__(self, key, detail="", **data):
        self.key, self.detail, self.data = key, detail, data
        super().__init__(key, detail)


def _palette(pixels):
    # Count near colours together (JPEG edges), then return a real colour from each winning bin.
    counts, samples = Counter(), {}
    for rgb in pixels:
        key = tuple(v // 16 for v in rgb)
        counts[key] += 1
        samples.setdefault(key, rgb)
    total = sum(counts.values())
    chromatic = [k for k in counts if max(k) - min(k) > 1 and counts[k] >= total * 0.005]
    return [color.to_hex(samples[k]) for k in sorted(chromatic or counts, key=counts.get, reverse=True)[:3]]


def _size(w, h):
    if not (1 <= w <= 16384 and 1 <= h <= 16384 and w * h <= 64 * 1024 * 1024):
        raise Refusal("picture")
    return w, h


def png_pixels(data):
    """Read standard PNG scanlines, including palette/transparency, filters, sub-byte samples and Adam7."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise Refusal("picture")
    chunks, pos = {}, 8
    while pos + 12 <= len(data):
        n, key = struct.unpack_from(">I4s", data, pos)
        blob = data[pos + 8 : pos + 8 + n]
        if len(blob) != n or struct.unpack_from(">I", data, pos + 8 + n)[0] != zlib.crc32(key + blob):
            raise Refusal("picture")
        chunks.setdefault(key, []).append(blob)
        pos += 12 + n
        if key == b"IEND":
            break
    w, h, bits, kind, comp, fil, adam = struct.unpack(">IIBBBBB", chunks[b"IHDR"][0])
    _size(w, h)
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(kind)
    if not channels or bits not in (1, 2, 4, 8, 16) or (bits < 8 and kind not in (0, 3)) or comp or fil or adam > 1:
        raise Refusal("picture")
    plte = chunks.get(b"PLTE", [b""])[0]
    tr = chunks.get(b"tRNS", [b""])[0]
    transparent = tuple(v[0] for v in struct.iter_unpack(">H", tr)) if tr and kind in (0, 2) else None
    bpp = (channels * bits + 7) // 8
    passes = (
        [(0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4), (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2)] if adam else [(0, 0, 1, 1)]
    )
    stream = zlib.decompressobj()
    buf = b"".join(chunks[b"IDAT"])
    pixels, edge, clear = [], 0, 0
    stride = max(1, max(w, h) // 100)
    for x, y, dx, dy in passes:
        width = len(range(x, w, dx))
        if not width:
            continue
        size = (width * channels * bits + 7) // 8
        prev = bytearray(size)
        for j in range(y, h, dy):
            raw = stream.decompress(buf, size + 1)
            buf = stream.unconsumed_tail
            if len(raw) != size + 1 or raw[0] > 4:
                raise Refusal("picture")
            mode, row = raw[0], bytearray(raw[1:])
            if mode:
                for i, v in enumerate(row):
                    a, b, c = (row[i - bpp] if i >= bpp else 0), prev[i], (prev[i - bpp] if i >= bpp else 0)
                    if mode == 4:
                        pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                        pred = a if pa <= pb and pa <= pc else b if pb <= pc else c
                    else:
                        pred = a if mode == 1 else b if mode == 2 else (a + b) // 2
                    row[i] = (v + pred) & 255
            prev = row
            if j % stride and j not in (y, h - 1):
                continue
            for i in sorted(set(range(0, width, stride)) | {width - 1}):
                if bits < 8:
                    vals = ((row[i * bits // 8] >> (8 - bits - (i * bits % 8))) & ((1 << bits) - 1),)
                elif bits == 16:
                    vals = struct.unpack_from(">" + "H" * channels, row, i * bpp)
                else:
                    vals = tuple(row[i * bpp : i * bpp + channels])
                if kind == 3:
                    k = vals[0]
                    rgb = tuple(plte[k * 3 : k * 3 + 3])
                    alpha = tr[k] if k < len(tr) else 255
                    if len(rgb) != 3:
                        raise Refusal("picture")
                else:
                    scaled = tuple(v * 255 // ((1 << bits) - 1) for v in vals)
                    rgb = scaled[:3] if kind in (2, 6) else (scaled[0],) * 3
                    alpha = scaled[-1] if kind in (4, 6) else 0 if vals == transparent else 255
                if min(i, width - 1 - i) < max(1, width * 0.04) or min(j, h - 1 - j) < max(1, h * 0.04):
                    edge += 1
                    clear += alpha < 64
                if alpha >= 128:
                    pixels.append(rgb)
    if not stream.eof or not pixels:
        raise Refusal("picture")
    return _palette(pixels), clear >= 0.12 * max(edge, 1)


def svg_info(data):
    source = data.decode("utf-8-sig")
    if re.search(r"<!DOCTYPE|<!ENTITY|@import|url\s*\(\s*[^#]|javascript:|\\", source, re.I):
        raise Refusal("picture")
    root = ElementTree.fromstring(source)
    if root.tag.split("}")[-1] != "svg":
        raise Refusal("picture")
    view = re.split(r"[,\s]+", root.get("viewBox", "0 0 512 512").strip())

    def dim(key, fallback):
        v = root.get(key, "")
        return round(float(v.removesuffix("px") if v and "%" not in v else fallback))

    w, h = _size(dim("width", view[2]), dim("height", view[3]))
    colors = []
    for el in root.iter():
        if el.tag.split("}")[-1].lower() in ("script", "foreignobject", "image", "iframe", "animate", "set"):
            raise Refusal("picture")
        for attr, v in el.attrib.items():
            key = attr.split("}")[-1].lower()
            if key.startswith("on") or key in ("href", "src") and not v.startswith("#"):
                raise Refusal("picture")
        for v in [el.get(k, "") for k in ("fill", "stroke", "color", "stop-color")] + [el.get("style", ""), el.text or ""]:
            for match in re.finditer(r"#[a-f0-9]{6}\b|#[a-f0-9]{3}\b|rgb\(\s*(\d+)[, ]+\s*(\d+)[, ]+\s*(\d+)\s*\)", v, re.I):
                colors.append(tuple(map(int, match.groups())) if match[1] else color.parse(match[0]))
    return w, h, _palette(colors)


def inspect_browser(file, mode):
    try:
        result = subprocess.run(
            ["node", str(Path(__file__).resolve().parents[1] / "pose_image.mjs"), mode, str(file)],
            capture_output=True,
            encoding="utf-8",
            timeout=35,
            check=True,
        )
        return json.loads(result.stdout)
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        colours, broken = mode == "sample", getattr(e, "returncode", 0) == 65      # 65: the browser opened it and it is no picture
        why = "" if broken else ("no browser here can read the colours of this picture: look at it and give one to three of them with --colors" if colours
                                 else "without a local browser a picture may be up to 1.4 MB: make a smaller copy")
        raise Refusal("colors" if colours else "picture", why, missing=["colors"] if colours else ["photo"]) from e


def picture(file, *, sample=False, photo=False, key=None):
    """Return the file row, original bytes, palette and measured transparency. Content ids bind the photo to the look."""
    file = Path(file)
    ext = file.suffix.lower()[1:]
    mime = MIME.get(ext)
    if not file.is_file():
        raise Refusal("picture", "missing image", file=str(file), exit=66)
    if not mime:
        raise Refusal("picture", "unsupported image extension " + file.suffix, file=str(file))
    if not 0 < file.stat().st_size <= CAP:
        raise Refusal("picture", "image must be 1 to %d bytes" % CAP, file=str(file))
    data = file.read_bytes()
    colors, cut, clear = [], False, False       # clear: it may be see-through. A JPEG never is
    try:
        if ext == "svg":
            w, h, colors = svg_info(data)
            if photo:
                raise Refusal("photo")
        elif ext == "png":
            if not (publish.png_info(data) or {}).get("complete") or data[12:16] != b"IHDR":
                raise Refusal("picture")
            w, h = struct.unpack_from(">II", data, 16)
            if sample or photo:
                colors, cut = png_pixels(data)
        elif ext == "webp":
            if data[:4] != b"RIFF" or data[8:12] != b"WEBP":
                raise Refusal("picture")
            if data[12:16] == b"VP8X":
                w, h = (1 + int.from_bytes(data[i : i + 3], "little") for i in (24, 27))
                clear = bool(data[20] & 16)
            elif data[12:16] == b"VP8L":
                v = struct.unpack_from("<I", data, 21)[0]
                w, h = 1 + (v & 16383), 1 + ((v >> 14) & 16383)
                clear = bool(v >> 28 & 1)
            else:
                w, h = struct.unpack_from("<HH", data, 26)
        else:
            info = publish.jpeg_info(data)
            if not info or not info["complete"]:
                raise Refusal("picture")
            w, h = info["w"], info["h"]
        if ext in ("jpg", "jpeg", "webp") and (sample or photo and clear):      # nobody asks a photo for its colours
            info = inspect_browser(file, "sample")
            colors, cut = _palette(info["pixels"]), info["cutout"]
        _size(w, h)
    except Refusal as e:
        e.data["file"] = str(file)
        if not e.detail:
            e.detail = "invalid or unsupported %s image" % ext.upper()
        raise
    except (ValueError, TypeError, KeyError, IndexError, ElementTree.ParseError, zlib.error, struct.error) as e:
        raise Refusal("picture", "invalid %s image: %s" % (ext.upper(), e), file=str(file)) from e
    name = "im-" + hashlib.sha256(data).hexdigest()[:20]
    return {"id": key or name, "file": name + "." + ext, "mime": mime, "width": w, "height": h}, data, colors, cut


def write_picture(folder, row, data):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    target = paths.confine(folder / row["file"], folder)
    if target.exists():
        if target.read_bytes() != data:
            raise Refusal("picture", row["file"])
        return
    fd, tmp = tempfile.mkstemp(dir=folder)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
        os.replace(tmp, target)
    finally:
        Path(tmp).unlink(missing_ok=True)


def unpack_picture(folder, uri):
    """Restore a public post image or brand logo without retaining any other registry entry."""
    match = re.fullmatch(r"data:image/(png|jpeg|webp|svg\+xml);base64,([a-zA-Z0-9+/=]+)", uri)
    if not match:
        raise Refusal("picture")
    ext = match[1].split("+")[0]
    payload = base64.b64decode(match[2], validate=True)
    if not 0 < len(payload) <= CAP:
        raise Refusal("picture")
    name = "im-" + hashlib.sha256(payload).hexdigest()[:20]
    file = name + "." + ext
    write_picture(folder, {"file": file}, payload)
    return folder / file


def embedded(row, file, data):
    ref = "data:" + row["mime"] + ";base64," + base64.b64encode(data).decode("ascii")
    result = {k: v for k, v in row.items() if k != "file"}
    if len(ref) > CAP:
        if row["mime"] == "image/svg+xml":
            raise Refusal("picture")
        ref = inspect_browser(file, "framed")["portrait"]
        result.update(mime="image/webp")
        scale = min(1, 960 / max(row["width"], row["height"]))
        result.update(width=max(1, round(row["width"] * scale)), height=max(1, round(row["height"] * scale)))
    return dict(result, ref=ref, kind="svg" if row["mime"] == "image/svg+xml" else "image", aiGenerated=False)


def roles(palette, tint=False):
    """Keep even luminous brand paint intact. Only the ink and secondary text serve as small type."""
    if not 1 <= len(palette) <= 3 or any(not re.fullmatch(r"#[a-f0-9A-F]{3}(?:[a-f0-9A-F]{3})?", v) for v in palette):
        raise Refusal("colors")
    primary, *other = [color.to_hex(color.parse(v)) for v in palette]

    def mix(a, b, v):
        return color.to_hex(tuple(round(x * (1 - v) + y * v) for x, y in zip(color.parse(a), color.parse(b))))

    dark = color.luminance(primary) < 0.09
    second = other[0] if other else color.from_oklch(0.76, 0.14, (color.to_oklch(primary)[2] + 145) % 360)
    if color.contrast(primary, second) < 1.18:
        second = mix(primary, "#151023" if not dark else "#FFFDF9", 0.55)
    base = mix(primary, other[1], 0.35) if len(other) > 1 else primary
    bg = mix("#FFFFFF", base, 0.145 if tint else 0.058)
    ink = mix("#0B0C14", primary, 0.16)
    # A solid field and its inset surface carry the same ink. At middle luminance
    # no foreground works on both. Retain the supplied paint on the second field.
    surface = color.mix(primary, ink, 0.22)
    on = color.on_color(primary)
    if min(color.contrast(on, ground) for ground in (primary, surface)) < 4.5:
        primary, second = color.ensure_contrast(primary, "#FFFFFF", 4.65)["hex"], primary
    return dict(bg=bg, surface="#FFFFFF", ink=ink, inkMuted=mix(ink, bg, 0.23), accent=primary, accent2=second)


def night(palette):
    """The roles of a brand whose own ground is dark: the ground stays, and the paint that shows best on it leads."""
    bg = color.to_hex(color.parse(palette["bg"]))
    ink = color.ensure_contrast(palette["ink"], bg, 11)["hex"]
    surface = color.mix(bg, ink, 0.022)
    paints = [color.to_hex(color.parse(palette[k])) for k in ("accent", "accent2") if palette.get(k)]
    paints.sort(key=lambda paint: color.contrast(paint, bg) < 3)
    accent = color.ensure_contrast(paints[0], bg, 3)["hex"]
    if min(color.contrast(color.on_color(accent), ground) for ground in (accent, color.mix(accent, ink, 0.22))) < 4.5:
        accent = color.ensure_contrast(accent, bg, 7)["hex"]
    second = paints[1] if len(paints) > 1 else color.from_oklch(0.76, 0.14, (color.to_oklch(accent)[2] + 145) % 360)
    second = color.ensure_contrast(second, accent, 1.25)["hex"]
    muted = palette.get("inkMuted") or color.mix(ink, bg, 0.28)
    return dict(bg=bg, surface=surface, ink=ink, inkMuted=color.ensure_contrast(muted, surface, 4.6)["hex"], accent=accent, accent2=second)


def proposals(brand, *, count=2, pair=None, current=None, colors=None, logo=None, photo=None, photo_kind=None, out=None):
    """One or two looks for a brand. A creator who asks for another look (``current`` is the saved one) sees neither it nor the one shown beside it."""
    recipes = paths.read_json(paths.data_path("identity-recipes.json"))
    vis, voice = brand.get("visual", {}), brand.get("voice", {})
    palette = vis.get("palette") or {}
    dark = False
    if colors:
        colors = [c.strip() for c in colors]
    else:
        dark = bool(palette.get("bg")) and color.luminance(palette["bg"]) < 0.09
        colors = [palette[k] for k in ("accent", "accent2", "bg")[:2 if dark else 3] if palette.get(k)]
    logo_row = photo_row = None
    filled = False
    builtin = (vis.get("logo") or {}).get("dataUri")
    if not logo and builtin and out:
        logo = unpack_picture(out, builtin)
    if logo:
        logo_row, raw, found, _ = picture(logo, sample=not colors)
        write_picture(out, logo_row, raw)
        colors = colors or found
    if photo:
        if not photo_kind:
            raise Refusal("photo", missing=["photoKind"])
        photo_row, raw, _, cut = picture(photo, photo=True)
        write_picture(out, photo_row, raw)
        filled = not cut
    info = brand.get("identity") or {}
    slug = brand["slug"]
    field = " ".join(str(info.get(k, "")) for k in ("niche", "field", "who")) + " " + str(brand.get("field", ""))
    seed = int(canon.fnv1a64(field + slug), 16)
    tone = voice.get("tone", {})
    words = (field + " " + str(voice.get("use", "")) + " " + str(tone)).casefold()

    def rank(k):
        r = recipes[k]
        score = sum(4 for v in r["match"] if re.search(r"(?<![a-z])" + re.escape(v) + r"(?![a-z])", words))
        if vis.get("presetId", "").split("@")[0] in r["match"]:
            score += 3
        if isinstance(tone, dict):
            score += (tone.get("seriousPlayful", 3) - 3) * (1 if k == "playful" else -1 if k == "crisp" else 0)
            score += (tone.get("calmEnergetic", 3) - 3) * (1 if k == "bold" else -1 if k == "calm" else 0)
        if photo_row and (r["variant"] == "id-frame") == filled:
            score += 2
        return score, canon.fnv1a64(str(seed) + k)

    ranked = sorted(recipes, key=rank, reverse=True)
    if pair:
        ranked = pair.split(",")
        if len(ranked) != 2 or len(set(ranked)) != 2 or any(k not in recipes for k in ranked):
            raise Refusal("pair")
    else:
        def apart(keys):
            first = recipes[keys[0]]
            return [keys[0]] + [k for k in keys[1:] if recipes[k]["variant"] != first["variant"]
                                and recipes[k]["chrome"]["arrangement"] != first["chrome"]["arrangement"]]

        font = ((current or {}).get("tokens") or {}).get("type", {}).get("display", {}).get("family")
        now = next((k for k in ranked if recipes[k]["type"]["display"]["family"] == font), None)
        shown = apart(ranked)[:2]
        ranked = apart([k for k in ranked if k != now and not (now in shown and k in shown)])
    chosen = [recipes[k] for k in ranked[:2]]
    variants = [r["variant"] for r in chosen]
    if filled:
        variants[0] = "id-frame"
    if variants[1] == variants[0]:
        variants[1] = "id-stage" if variants[0] != "id-stage" else "id-band"
    templates = I.shipped()["templates"]
    drafts = []
    for n, r in enumerate(chosen[:count]):
        use_photo = photo_row if not filled or n == 0 else None
        chrome = dict(r["chrome"], own="name")
        if not n and chrome["arrangement"] == chosen[1]["chrome"]["arrangement"]:
            chosen[1]["chrome"]["arrangement"] = "split" if chrome["arrangement"] != "split" else "pill"
        cover = {"variant": variants[n]}
        if logo_row:
            chrome.update(logo=logo_row["id"], own="logo+name")
        if use_photo:
            cover.update(photo=use_photo["id"], photoKind=photo_kind)
        prefs = r["prefer"]
        ordered = sorted(templates, key=lambda t: prefs.index(t["id"]) if t["id"] in prefs else len(prefs))
        paint = night(palette) if dark and not n else roles(colors or r["palettes"][seed % len(r["palettes"])], bool(n))
        if logo_row and color.contrast(paint["accent"], paint["bg"]) < 1.6:
            chrome["ground"] = "ink"
        drafts.append(
            dict(
                schemaVersion=1,
                id=slug + "-" + str(n + 1),
                name=ranked[n].capitalize() if brand.get("locale", {}).get("dialect") == "en" else r["label"],
                rev=1,
                source="kit",
                base="identity@1.0",
                tokens=dict(roles=paint, type=r["type"], art=r["art"]),
                chrome=chrome,
                cover=cover,
                closing="closing-b" if use_photo and not filled and "closing-b" in prefs else "closing-a",
                templates=copy.deepcopy(ordered),
                assets=list({a["id"]: a for a in (logo_row, use_photo) if a}.values()),
                products=[],
            )
        )
    return drafts
