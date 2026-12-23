#!/usr/bin/env python3
"""Build an offline Arabic news desk from an editor's items and the display palette of a brand."""

import argparse
import json
import os
import re
import sys
from datetime import date
from html import escape
from pathlib import Path
from string import Template
from tempfile import NamedTemporaryFile

from _cs import usage  # first: it also sees a failure to load the rest
from validate_items import parse_day, read_json, report_error, validate_items


TEMPLATE = Path(__file__).resolve().parents[1] / "templates" / "news.html"
DEFAULT_COLORS = {
    "bg": "#f4f2eb", "surface": "#fffefa", "ink": "#182d2a",
    "inkMuted": "#4c605c", "accent": "#b75130",
}
LTR_WORD = r"[#@]?[A-Za-z0-9٠-٩][A-Za-z0-9٠-٩_.@/+#:%?&=~-]*"
LTR_RUN = re.compile(LTR_WORD + "(?:[ \t]+" + LTR_WORD + ")*")


def text_html(value):
    """Escape all source text and isolate Latin runs without changing the copyable text."""
    parts = []
    start = 0
    for match in LTR_RUN.finditer(value):
        parts.append(escape(value[start:match.start()]))
        parts.append(f'<bdi dir="ltr">{escape(match.group())}</bdi>')
        start = match.end()
    parts.append(escape(value[start:]))
    return "".join(parts)


def readable_ink(foreground, background):
    def luminance(color):
        channels = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        linear = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in channels]
        return sum(x * weight for x, weight in zip(linear, (0.2126, 0.7152, 0.0722)))

    ground = luminance(background) + 0.05
    ink = luminance(foreground) + 0.05
    if max(ink, ground) / min(ink, ground) >= 4.5:
        return foreground
    return "#000000" if ground / 0.05 > 1.05 / ground else "#ffffff"


def hex_color(mapping, key):
    color = mapping.get(key) if isinstance(mapping, dict) else None
    return color if isinstance(color, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", color) else None


def brand_display(brand):
    if not isinstance(brand, dict):
        raise ValueError("brand must be a JSON object")
    visual = brand.get("visual", {})
    palette = visual.get("palette", {}) if isinstance(visual, dict) else {}
    locale = brand.get("locale", {})
    supplied = {key: color for key in DEFAULT_COLORS if (color := hex_color(palette, key))}
    ext = brand.get("ext")
    saved = ext.get("savedLook") if isinstance(ext, dict) else None
    if isinstance(saved, dict):
        # A personal override sits above the brand palette. Older palette-only looks supply a fallback.
        accent = (hex_color(saved.get("overrides"), "roles.accent") or supplied.get("accent")
                  or hex_color(saved.get("palette"), "accent"))
        if accent:
            supplied["accent"] = accent
    colors = DEFAULT_COLORS | supplied
    if "bg" in supplied and "surface" not in supplied:
        colors["surface"] = colors["bg"]
    if "ink" in supplied and "inkMuted" not in supplied:
        colors["inkMuted"] = colors["ink"]
    colors["pageInk"] = readable_ink(colors["ink"], colors["bg"])
    colors["ink"] = readable_ink(colors["ink"], colors["surface"])
    colors["inkMuted"] = readable_ink(colors["inkMuted"], colors["surface"])
    colors["onAccent"] = readable_ink("#ffffff", colors["accent"])
    name = brand.get("name", "")
    digits = isinstance(locale, dict) and locale.get("digits") == "arabic-indic"
    return name if isinstance(name, str) else "", colors, digits


MONTHS = ("يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر")


def date_html(iso, arabic_indic):
    year, month, day = (int(part) for part in iso.split("-"))
    visible = f"{day} {MONTHS[month - 1]} {year}"
    if arabic_indic:
        visible = visible.translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"))
    return f'<time datetime="{iso}">{visible}</time>'


def card_html(item, arabic_indic, rank=0):
    source = item["source"]
    hook = item["hook"]
    url = source["url"]
    request = f'اعملي كاروسيل عن: {item["headline"]} (المصدر: {url})'
    warning = ""
    if item["verification"] == "unverified":
        note = item["verificationNote"]
        warning = f'<p class="warning"><strong>غير مؤكد</strong> · {text_html(note)}</p>'
        request += f"\nالخبر غير مؤكد. {note} تحقّق من المصدر قبل كتابة أي ادعاء."
    kind = "مصدر رسمي" if source["kind"] == "official" else "مصدر خارجي"
    why = "".join(f"<p>{text_html(line)}</p>" for line in item["why"])
    badge = ""
    if rank:
        shown = str(rank).translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")) if arabic_indic else str(rank)
        badge = f'<span class="rank" aria-hidden="true">{shown}</span>'
    return f"""<article>
  {badge}<div class="meta">{kind}<span aria-hidden="true">·</span>{date_html(source["date"], arabic_indic)}</div>
  {warning}<h3>{text_html(item["headline"])}</h3>
  <div class="why">{why}</div>
  <p class="source">اقرأ المصدر · <a href="{escape(url)}" target="_blank" rel="noopener noreferrer"><bdi dir="auto">{escape(source["title"])}</bdi></a></p>
  <div class="hook">
    <p class="hook-label">هوك مقترح · {text_html(hook["familyLabel"])}</p>
    <p>{text_html(hook["text"])}</p>
  </div>
  <div class="actions">
    <button type="button" hidden>اعمل منه كاروسيل</button>
    <details><summary>نص الطلب</summary><textarea aria-label="طلب الكاروسيل" readonly>{escape(request)}</textarea></details>
    <span class="status" role="status"></span>
  </div>
</article>"""


def build_html(items_doc, brand, today):
    validate_items(items_doc, today)
    name, colors, arabic_indic = brand_display(brand)
    items = items_doc["items"]
    verified = [item for item in items if item["verification"] == "verified"]
    unverified = [item for item in items if item["verification"] == "unverified"]
    sections = []
    for key, title, group in (
        ("top", "أقوى اختيارات اليوم", verified[:3]),
        ("more", "باقي الأخبار", verified[3:]),
        ("unverified", "أخبار قيد التحقق", unverified),
    ):
        if group:
            cards = "\n".join(card_html(item, arabic_indic, n if key == "top" else 0) for n, item in enumerate(group, 1))
            sections.append(f'<section id="{key}"><h2>{title}</h2><div class="cards">{cards}</div></section>')
    shortfall = items_doc.get("shortfall", "")
    return Template(TEMPLATE.read_text(encoding="utf-8")).substitute(
        colors="\n".join(f"  --{key}: {value};" for key, value in colors.items()),
        brand=text_html(name), date=date_html(today.isoformat(), arabic_indic),
        notice=f'<p class="notice">{text_html(shortfall)}</p>' if shortfall else "",
        sections="\n".join(sections),
    )


def write_html(path, page):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with NamedTemporaryFile("w", encoding="utf-8", newline="\n", dir=path.parent, delete=False) as output:
            temporary = Path(output.name)
            output.write(page)
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main():
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", newline="\n")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--items", required=True, help="Items JSON file or - for stdin")
    parser.add_argument("--brand", help="Brand JSON file or - for stdin (default: neutral colours)")
    parser.add_argument("--out", required=True, help="Destination HTML file or - for stdout")
    parser.add_argument("--today", type=parse_day, default=date.today(), help="Issue day YYYY-MM-DD (default: today)")
    parser.add_argument("--format", choices=("text", "json"), default="text", help="Build summary format")
    try:
        args = parser.parse_args()
        if args.items == args.brand == "-":
            parser.error("only one input can use stdin")
        if args.out == "-" and args.format == "json":
            parser.error("HTML and a JSON summary cannot both use stdout")
        if args.out != "-" and any(
            Path(value).resolve() == Path(args.out).resolve() for value in (args.items, args.brand) if value and value != "-"
        ):
            parser.error("--out must differ from the input files")
    except SystemExit as exc:
        return 64 if exc.code else 0
    try:
        doc = read_json(args.items)
        brand = read_json(args.brand) if args.brand else {}
    except OSError as exc:
        return report_error(args.format, 66, f"cs-error: E_INPUT: {exc}")
    except ValueError as exc:
        return report_error(args.format, 65, f"cs-error: E_DATA: {exc}")
    try:
        page = build_html(doc, brand, args.today)
    except OSError as exc:
        return report_error(args.format, 66, f"cs-error: E_INPUT: {exc}")
    except ValueError as exc:
        return report_error(args.format, 2, f"cs-error: E_INVALID: {exc}")
    try:
        if args.out == "-":
            sys.stdout.write(page)
            return 0
        output = Path(args.out).resolve()
        write_html(output, page)
    except (OSError, UnicodeError) as exc:
        return report_error(args.format, 73, f"cs-error: E_WRITE: {exc}")
    summary = {"out": str(output), "items": len(doc["items"]), "date": args.today.isoformat()}
    print(json.dumps(summary, ensure_ascii=False) if args.format == "json" else f"صفحة الأخبار: {output}")
    return 0


if __name__ == "__main__":
    sys.exit(usage.run(main))
