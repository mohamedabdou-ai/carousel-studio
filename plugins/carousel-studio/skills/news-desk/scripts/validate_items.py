#!/usr/bin/env python3
"""Validate the News Desk's ranked shortlist against the supplied local calendar day."""
import argparse
import json
import re
import sys
import unicodedata
from datetime import date
from pathlib import Path
from urllib.parse import unquote, urlsplit

from _cs import usage  # first: it also sees a failure to load the rest


SCHEMA = json.loads((Path(__file__).resolve().parents[1] / "data" / "items.schema.json").read_text(encoding="utf-8"))
DEFS = SCHEMA["$defs"]


def _unique_keys(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate JSON key {key!r}")
        obj[key] = value
    return obj


def _invalid_constant(value):
    raise ValueError(f"{value} is not a JSON number")


def read_json(path):
    """Read a UTF-8 JSON document from a file or stdin (-)."""
    text = sys.stdin.read() if str(path) == "-" else Path(path).read_text(encoding="utf-8")
    try:
        return json.loads(text, object_pairs_hook=_unique_keys, parse_constant=_invalid_constant)
    except RecursionError:
        raise ValueError("JSON nesting is too deep") from None


def parse_day(value):
    """Return a calendar date, accepting only YYYY-MM-DD."""
    if isinstance(value, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        try:
            return date.fromisoformat(value)
        except ValueError:
            pass
    raise ValueError("expected a valid calendar date in YYYY-MM-DD")


def _check_text(value, rule, path):
    if not isinstance(value, str) or not re.search(DEFS["nonblank"]["pattern"], value):
        raise ValueError(f"{path} must be nonempty text")
    if re.search(r"[\ud800-\udfff]", value):
        raise ValueError(f"{path} contains an unpaired Unicode surrogate")
    if "maxLength" in rule and len(value) > rule["maxLength"]:
        raise ValueError(f"{path} must have at most {rule['maxLength']} characters")
    if "enum" in rule and value not in rule["enum"]:
        raise ValueError(f"{path} must be one of {', '.join(rule['enum'])}")
    if "pattern" in rule:
        # For an anchored schema pattern, a trailing newline is outside the match.
        match = re.fullmatch if rule["pattern"].startswith("^") else re.search
        if not match(rule["pattern"], value):
            raise ValueError(f"{path} is invalid. {rule['description']}")


def _check_object(value, schema, path):
    if not isinstance(value, dict):
        raise ValueError(f"{path or 'document'} must be an object")
    for name in schema["required"]:
        if name not in value:
            raise ValueError(f"{path}/{name} is required")
    for name, field in value.items():
        rule = schema["properties"].get(name)
        if rule is None:
            raise ValueError(f"{path or 'document'} has an unsupported field {name!r}")
        if rule.get("type") == "string" or rule.get("$ref") == "#/$defs/nonblank":
            _check_text(field, rule, f"{path}/{name}")


def _headline_key(text):
    # Ignore display differences in vocalisation, elongation, digits, punctuation and spacing.
    letters = []
    for char in unicodedata.normalize("NFKC", text).casefold():
        if char == "ـ" or unicodedata.combining(char):
            continue
        if char.isdecimal():
            char = str(unicodedata.decimal(char))
        letters.append(char if char.isalnum() else " ")
    return " ".join("".join(letters).split())


def _page_key(url, path):
    try:
        address = urlsplit(url)
        host, port = address.hostname, address.port
    except ValueError:
        raise ValueError(f"{path} must have a valid HTTP(S) host and port") from None
    if not host:
        raise ValueError(f"{path} needs a host")
    decoded = unquote(url)
    if "\\" in decoded or any(unicodedata.category(ch) in ("Cc", "Cf") for ch in decoded):
        raise ValueError(f"{path} must be free of backslashes and control characters")
    if address.netloc.startswith("["):
        suffix = address.netloc.partition("]")[2]
        if suffix and not suffix.startswith(":"):
            raise ValueError(f"{path} has an invalid bracketed host")
    else:
        host = unquote(host).lower()
        if any(ch.isspace() or ch in '#%/:<>?@[\\]^|{}"' for ch in host):
            raise ValueError(f"{path} has an invalid host")
    effective_port = port if port is not None else (443 if address.scheme == "https" else 80)
    return address.scheme, host, effective_port, address.path or "/", address.query


def _evidence_key(source, path, today):
    try:
        published = parse_day(source["date"])
    except ValueError as exc:
        raise ValueError(f"{path}/date {exc}") from None
    if not 0 <= (today - published).days <= 3:
        raise ValueError(f"{path}/date must be today or one of the three preceding calendar days")
    # A fragment names a location within this page. The quoted passage identifies the evidence.
    excerpt = " ".join(unicodedata.normalize("NFC", source["excerpt"]).split())
    if _headline_key(excerpt) in _headline_key(source["title"]):
        raise ValueError(f"{path}/excerpt: استخدم اقتباسًا من متن المصدر يتجاوز عنوانه.")
    return _page_key(source["url"], f"{path}/url"), excerpt


def validate_items(document, today):
    """Raise ValueError for an invalid shortlist. Array order is the editor's ranking."""
    if type(today) is not date:
        raise ValueError("today must be a calendar date")
    _check_object(document, SCHEMA, "")
    items = document["items"]
    size = SCHEMA["properties"]["items"]
    if not isinstance(items, list) or not size["minItems"] <= len(items) <= size["maxItems"]:
        raise ValueError("/items must be an array of 1–12 stories")
    if len(items) < 8 and "shortfall" not in document:
        raise ValueError("/shortfall must explain why fewer than 8 stories qualified")
    if len(items) >= 8 and "shortfall" in document:
        raise ValueError("/shortfall is only used for 1–7 stories")

    seen = {"storyId": {}, "headline": {}, "source": {}}
    for index, item in enumerate(items):
        path = f"/items/{index}"
        _check_object(item, DEFS["item"], path)
        why = item["why"]
        why_rule = DEFS["item"]["properties"]["why"]
        if not isinstance(why, list) or len(why) != why_rule["minItems"]:
            raise ValueError(f"{path}/why must have exactly two lines")
        for line_no, line in enumerate(why):
            _check_text(line, why_rule["items"], f"{path}/why/{line_no}")
        if item["verification"] == "unverified" and "verificationNote" not in item:
            raise ValueError(f"{path}/verificationNote is required for an unverified story")
        _check_object(item["hook"], DEFS["hook"], f"{path}/hook")
        _check_object(item["source"], DEFS["source"], f"{path}/source")
        keys = {
            "storyId": item["storyId"],
            "headline": _headline_key(item["headline"]),
            "source": _evidence_key(item["source"], f"{path}/source", today),
        }
        for field, key in keys.items():
            if key in seen[field]:
                raise ValueError(f"{path}/{field} duplicates /items/{seen[field][key]}/{field}")
            seen[field][key] = index


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(64, f"{self.prog}: {message}\n")


def report_error(mode, code, message):
    """Print the CLI error in the requested format and return its exit code."""
    if mode == "json":
        print(json.dumps({"ok": False, "error": str(message)}, ensure_ascii=False))
    else:
        print(message, file=sys.stderr)
    return code


def main():
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", newline="\n")
    parser = _Parser(description=__doc__)
    parser.add_argument("items", help="UTF-8 shortlist JSON file, or - for stdin")
    parser.add_argument("--today", help="override the current local day with YYYY-MM-DD")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args()
    try:
        today = parse_day(args.today) if args.today is not None else date.today()
    except ValueError as exc:
        return report_error(args.format, 64, f"--today {exc}")
    try:
        document = read_json(args.items)
    except OSError as exc:
        return report_error(args.format, 66, exc)
    except ValueError as exc:
        return report_error(args.format, 65, f"Invalid JSON input: {exc}")
    try:
        validate_items(document, today)
    except ValueError as exc:
        return report_error(args.format, 2, exc)
    count = len(document["items"])
    if args.format == "json":
        print(json.dumps({"ok": True, "count": count}))
    else:
        print(f"عدد الأخبار المقبولة {count}.")
    return 0


if __name__ == "__main__":
    sys.exit(usage.run(main))
