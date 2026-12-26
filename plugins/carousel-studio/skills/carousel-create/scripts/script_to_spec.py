#!/usr/bin/env python3
"""script_to_spec.py: turn the creator's finished script into a spec, without the writers' room.

The creator pasted a numbered script (① … ⑥, «1.», «Slide 1», «سلايد 1», or sections split by «---»). Their words are the
script: this keeps them as written and only gives them the spec's structure, so Claude does not read the team manuals.

Step 1, the structure (writes spec.json at checkpoint "design", mode "fast"):
    python script_to_spec.py --script script.md --brand brand.json --out POST_DIR [--style notebook] [--architecture news]
Step 2, the parts only Claude writes (bridges, caption pack, per-slide captions, alt text, optional emphasis and edits):
    python script_to_spec.py --spec POST_DIR/spec.json --fill fill.json --brand brand.json
    It merges them, bumps rev and runs validate.py --checkpoint design --lint; it prints only what is still open.
    When the creator keeps their own words over a check that allows it (a cover over 6 words, say), fill.json adds
    "keep": ["C1.hero-words"] (a rule id, a gate such as "C1", or "C2.body-words@s06" for one slide). Step 2 records it as the
    creator's override («تجاوز»), the same mark the Studio writes, so the check and the export stop raising it.

Team-written scripts add --team-mode guided|fast to step 1; subsequent runs inherit an existing team mode.
Guided preserves the approved angle/hook and stays at checkpoint script until the creator approves, including after fill or edits.

What step 1 does, and says it did: section 1 is the cover (a label such as «الغلاف» or «Cover» is not copy: the first paragraph is
the headline, the next one the sub); each middle section is an item (title + body), or a checklist when it holds two or more bullet
lines; slide 2 over 12 words is split into a rehook (its title and the first lines that fit) and a story-beat, in the creator's order (unless --no-split2,
or --lane one, where the team wrote the words and shortens them instead);
any other slide whose text is longer than a slide holds (bodyMaxWords in the platform data) runs on into the next slide at a paragraph or
sentence end, every word kept and in order (unless --no-split, which keeps every slide as written);
in the last section a question becomes the cta slide's title and a «احفظ / شارك / تابع / save / follow …» line its call to action.
It never makes a grid or a timeline (a script names no cards or nodes): the art director or the Studio turns a slide into one.
Emoji are removed from slides, digits follow the brand, bold and heading marks go. The cover motion is picked by the Studio's own
order (urgency, spread, verdict, mistakes, change, number, how-to, product news/question, launch, story, short emphasis,
then highlight-sweep), kept to what the preset allows. It avoids repeating the newest earlier sibling post's recipe.

Exit codes: 0 done (FIX or NOTE may remain), 1 something to fill or a FIX, 2 a BLOCK or an invalid spec, 64 usage, 65 bad input.
"""
from __future__ import annotations

import argparse
import copy
from contextlib import contextmanager
import datetime as _dt
import hashlib
import importlib.util
import json
import math
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
try:
    from _cs import usage  # first: it also sees a failure to load the rest
    from _cs import CSError, __version__, approval, claims as csclaims, drawing, hook_history, paths, qa as csqa, report as csreport, rules as cs_rules, schema, text as cstext
except ImportError as exc:  # the shared package is synced next to the scripts
    sys.stderr.write("cs-error: E_DEP_LOAD: the shared _cs package is missing next to this script: %s\n" % exc)
    sys.exit(70)

paths.ensure_utf8_stdio()

SEPARATOR = re.compile(r"^\s*(?:-{3,}|_{3,}|\*{3,}|—{2,}|={3,})\s*$")
CIRCLED = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"
NUMBER = r"(?:[%s]|[0-9٠-٩]{1,2})" % CIRCLED
HEADER = re.compile(
    r"^\s*(?:#{1,6}\s*)?(?:\*\*|__)?\s*(?:(?:slide|سلايد|شريحة|الشريحة|السلايد)\s*(?:رقم\s*)?%s\s*[:.)|\-–—]?|[%s]\s*[:.)|\-–—]?|[0-9٠-٩]{1,2}\s*[:.)|\-–—](?![0-9٠-٩])|\(%s\))\s*(?P<rest>.*?)\s*(?:\*\*|__)?\s*$"
    % (NUMBER, CIRCLED, NUMBER), re.IGNORECASE)  # a bare digit needs its separator («١ — …», «1.»): «٩٠ دقيقة…» is copy
CIRCLED_ONLY = re.compile(r"^\s*(?:#{1,6}\s*)?(?:\*\*|__)?\s*[%s]" % CIRCLED)
BOLD_LINE = re.compile(r"^\s*(?:\*\*|__)(?P<rest>.+?)(?:\*\*|__)\s*$")
HEADING = re.compile(r"^\s*#{1,6}\s+(?P<rest>.+?)\s*$")
BULLET = re.compile(r"^\s*(?:[-•·▪◦–]|\*(?!\*))\s+(?P<rest>.+)$")
COVER_WORD = r"(?:الغلاف|غلاف|الكوفر|كوفر|الكافر|كافر|الكفر|الكڤر|cover)"
COVER_ROLE = rf"(?:{COVER_WORD}|الهوك|هوك|البداية|hook|intro)"
COVER_LABEL = re.compile(COVER_ROLE + r"\s*[:：.\-–—]?", re.IGNORECASE)
COVER_PREFIX = re.compile(rf"^(?:{COVER_WORD}|[0-9٠-٩]{{1,2}}\s*\.\s*{COVER_ROLE})\s*[:：]\s*", re.IGNORECASE)
END_ROLE = r"(?:(?:الـ|ال)?\s*CTA|call\s+to\s+action|الخاتمة|الختام|القفلة|السلايد الأخير|السلايد الاخير|الأخير|outro)"
END_LABEL = re.compile(rf"^{END_ROLE}\s*[:.\-–—]?$", re.IGNORECASE)
END_PREFIX = re.compile(rf"^{END_ROLE}\s*[:：]\s*(?=\S)", re.IGNORECASE)
CAPTION_LABEL = re.compile(r"^\s*(?:#{1,6}\s*)?(?:\*\*|__)?\s*(?:caption|الكابشن|كابشن)\s*[:：]?\s*(?:\*\*|__)?\s*$", re.IGNORECASE)
EMOJI = re.compile("[\U0001F000-\U0001FAFF☀-➿⬀-⯿⌚⌛⏩-⏺️‍⃣]")
EMOJI_LEAD = re.compile(r"^\s*(?:\*\*|__)?\s*(?:" + EMOJI.pattern + ")")  # «🎮 الألعاب: …» marks a list item
ITALIC = re.compile(r"(?<![*\w])\*(?=\S)([^*\n]+?)(?<=\S)\*(?![*\w])")
QUESTION_END = re.compile(r"[؟?]\s*$")
ENDED = re.compile(r"[.،,؛;:!?؟…][»”\")\]]*$")  # the marks that say a line ends here; without one, the next line run on after it reads as the same sentence
FIGURE = re.compile(r"[^\w\s]*[0-9٠-٩][0-9٠-٩.,٫٬]*\s*[%٪×xKMBk+]?")  # a line with only a figure: «3.5M», and «مشاهدة» under it
CTA_LABEL = re.compile(r"(?:save|send|share|follow|question|keyword-dm|dm)\s*[:.]?")  # the name of an ask over the last slide, as «CTA» is
RUNS_ON = re.compile(r"[.،,؛;…][»”\")\]]*$")  # and those a title does not end with
# Where one closing line turns from what to do to the rest of it: «احفظ البوست | وارجعله قبل ما تسقي», "Save this | for your next setup".
TURN = re.compile(r"(?<=[.،,!؟?…])\s+|\s+(?=(?:عشان|علشان|مشان|قبل|بعد|كل|اللي|يلي|الذي|التي|إذا|اذا|حتى|كي|مع|في|على|من|عند\S*|لو|[وفل]\S{2,}|"
                  r"before|until|when|while|so|for|and|to|with|if|or|next)(?:\s|$))", re.IGNORECASE)
CTA_KINDS = (  # first match wins; the order is the order a line is read in
    ("save", r"احفظ|احفظه|احفظها|سيّف|سيف|\bsave\b|bookmark"),
    ("send", r"شارك|ابعت|ابعته|ابعتها|أرسل|ارسل|ابعث|منشن|\bshare\b|\bsend\b|\btag\b"),
    ("keyword-dm", r"اكتب\s*(?:[«\"]|كلمة\s)|علّ?ق\s*بكلمة|كومنت\s*بكلمة|\bcomment\s+(?:[\"«“]|the word\b|[\w-]+\s+(?:for\b|to (?:get|receive|download)\b))|\bDM\b"),
    ("follow", r"تابع|تابعني|تابعنا|فولو|\bfollow\b"),
    ("question", r"قولّي|قولي|قول لي|اكتب|علّق|علق|كومنت|ردّ|رد عليا|\bcomment\b|\breply\b"),
)
FAMILY_BY_ARCH = {"news": "P12", "story": "P9", "case-study": "P9", "myth-fact": "P4", "comparison": "P2", "listicle": "P1",
                  "steps": "P11", "framework": "F17", "opinion": "F21", "results": "P7", "offer": "S1", "lead-magnet": "P11"}
LENS_BY_ARCH = {"news": "news", "story": "story", "case-study": "story", "myth-fact": "myth", "framework": "framework",
                "comparison": "free-vs-paid", "opinion": "contrarian", "steps": "setup"}
STORY_FEEL = {"stamp", "reorder", "story", "drop-clock", "map-dots", "curtain", "zoom", "notify", "split"}
# Same normalized dialect tokens as src/motion/topics.js; kept local so the installed skill is self-contained.
MOTION_LEXICON = {
    "mistakes": ["اخطاء","خطا","غلط","اغلاط","غلطه","تموت*","يموت*","تقتل*","يقتل*","قاتل*","تدمر*","يدمر*","تخرب*","يخرب*","فشل*","تفشل*","يفشل*","تضيع*","يضيع*","خساير*","خساره","تخسر*","يخسر*","mistake*","wrong","kill*","fail*","ruin*","wreck*","destroy*","blunder*"],
    "urgency": ["عاجل","فورا","حالا","دلوقتي","دلوقت","الان","الحين","هالحين","هلق","هسا","ينتهي*","تنتهي*","يفوت*","تفوت*","ساعات","دقايق","دقائق","ثواني","سباق","متاخر*","تاخر*","محدود*","سارع*","اخر فرصه","ينتهي الوقت","الوقت بينتهي","الوقت يمر","الوقت ينفد","ضيق الوقت","قبل فوات الوقت","urgent","deadline","hurry","hours","minutes","seconds","race","running out","last chance"],
    "spread": ["انتشار","ينتشر*","تنتشر*","انتشرت","عالمي*","العالم","دول العالم","كل الدول","عدة دول","دوله","مدن","مدينه","محافظات","فروع","كل مكان","حول العالم","spread*","global*","worldwide","countries","cities","everywhere"],
    "decision": ["قرار","قرارات","احسم*","حسم*","اختار*","اختيار","الحقيقه","خرافه","خرافات","اسطوره","ايهما","الافضل","مقابل","ضد","الحكم","صح ولا غلط","vs","versus","myth*","truth","decide*","decision*","choose*","verdict","better"],
    "money": ["فلوس","مال","ربح*","ارباح","ادفع*","تدفع*","سعر","اسعار","ميزانيه","رخيص*","غالي*","ببلاش","مجاني*","تكلفه","دخل","راتب","ثروه","اموال","مصاري","مصروف*","ريال*","درهم","دراهم","دينار*","دولار*","جنيه","money","cash","profit*","price*","cost*","budget","free","paid","income","salary","revenue"],
    "growth": ["نمو","تنمو","زياده","ارتفاع","تضاعف*","مضاعف*","اضعاف","ضعف","ارتفع*","يرتفع*","تزيد*","يزيد*","مبيعات","نتايج","نتائج","growth","grow*","double*","rise*","increase*","boost*","results","sales"],
    "steps": ["خطوه","خطوات","طريقه","طرق","كيف","ازاي","شلون","كيفيه","دليل","شرح","نظام","اسلوب","framework","steps","step","how","guide","system","method"],
    "news": ["خبر","اخبار","جديد","جديده","اطلاق","اطلقت","تحديث","اعلان","اعلنت","launch*","new","announced","update","released","breaking"],
    "story": ["قصه","قصتي","حكايه","تجربتي","تجربه","رحلتي","story","journey","case"],
    "change": ["بقي","بقت","بقوا","اتغير*","بدل","صار","صارت","صاروا","بدال","تبدل*","اصبح","اصبحت","اصبحوا","تغير*","تحول*","استبدل*","مقابل","ضد","vs","versus","now","rename*","instead"],
    "launch": ["دخلت","اطلق*","نزلت","رسمي*","جديد","جديده","اطلاق","يديد","يديده","نزل","دش*","طلع","صدور","اصدار","launch*","new","released","debut*"],
    "product": ["claude","chatgpt","gemini","higgsfield","instagram","openai","anthropic","canva","perplexity","grok","copilot","midjourney","figma","notion","capcut","seedance","sora","veo","kling","cursor","replit","elevenlabs","photoshop","adobe","deepseek","runway","davinci","leonardo","ideogram","krea","flux","lovable","manus","windsurf","vscode","n8n","zapier"],
    "question": [],
    "emphasis": [],
}
ARCHITECTURES = ("listicle", "steps", "myth-fact", "story", "case-study", "framework", "comparison", "opinion", "news", "offer",
                 "results", "lead-magnet")
SENTENCE_END = re.compile(r"(?<=[.!?؟…])\s+")
MARKDOWN_LINK = re.compile(r"\[([^\]\n]+)\]\((https?://(?:[^\s()]|\([^\s()]*\))+)(?:\s+\"[^\"]*\")?\)")
URL = re.compile(r"https?://[^\s<>`\"*]+", re.IGNORECASE)
SOURCE_NAME = r"[A-Z][A-Za-z0-9&.-]*(?: [A-Z][A-Za-z0-9&.-]*){0,3}"
SOURCE_TAIL = re.compile(r"(?:^|\s)(?P<source>" + SOURCE_NAME + r" by " + SOURCE_NAME + r"|(?:www\.)?[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[a-z]{2,24})\s*$")


def max_slides() -> int:
    return int(cs_rules.platform("plugin.slides.hardMax", 10))


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        output("cs-error: E_USAGE: %s\n" % message, sys.stderr)
        sys.exit(64)


def fail(code: str, message: str, status: int = 65):
    output("cs-error: %s: %s\n" % (code, message), sys.stderr)
    sys.exit(status)


def now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")


def words(s) -> int:
    return cstext.word_count(s or "")


# ---------------------------------------------------------------- parsing

def clean(line: str, digits: str, removed: list) -> str:
    out = EMOJI.sub("", line)
    if out != line:
        removed.append(True)
    out = re.sub(r"\*\*|__", "", out)
    out = ITALIC.sub(lambda m: m.group(1), out)  # «*فكرة توضيحية*» is emphasis in the chat, not copy
    out = re.sub(r"`([^`]+)`", r"\1", out)
    out = re.sub(r"[ \t ]+", " ", out).strip()
    return cstext.convert_digits(out, digits)


def header_text(line: str):
    """The text of a section header line, or None when the line is copy."""
    m = HEADER.match(line)
    if m and (m.group("rest") or CIRCLED_ONLY.match(line) or re.match(r"^\s*(?:#|\*\*|__)", line) or
              re.match(r"^\s*(?:slide|سلايد|شريحة|الشريحة|السلايد)", line, re.IGNORECASE)):
        return m.group("rest").strip()
    for rx in (BOLD_LINE, HEADING):
        m = rx.match(line)
        if m:
            return m.group("rest").strip()
    return None


BARE_NUMBER = re.compile(r"^\s*(?P<n>[0-9٠-٩]{1,2})\s*(?P<sep>[:.)|\-–—])")
INDIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def section_boundaries(lines: list[str]) -> list[bool]:
    """For each line, whether it opens a new slide. A header that names itself (a slide word, a circled digit, a bold or # line) always
    does. A bare «1.» or «٣ —» is a slide number only when the script numbers its slides that way: there are no --- separators between
    numbered headings, and the numbers run in order from 1 (or from 2 over an unnumbered cover), in one digit system and separator
    style. Intro/caption rules outside that span do not disable numbering. A title may itself start with a digit."""
    caption_at = next((i for i, line in enumerate(lines) if SEPARATOR.match(line) and
                       CAPTION_LABEL.fullmatch(next((s for s in lines[i + 1:] if s.strip()), ""))), len(lines))
    numbered = [i for i, line in enumerate(lines[:caption_at]) if BARE_NUMBER.match(line) and HEADER.match(line) and header_text(line) is not None]
    has_sep = bool(numbered) and any(SEPARATOR.match(line) for line in lines[numbered[0]:numbered[-1]])
    if numbered and not has_sep:
        before = [i for i in range(numbered[0]) if SEPARATOR.match(lines[i])]
        # A titled section after a rule can contain a numbered list. Its title is copy too;
        # an intro rule followed immediately by slide 1 has no such intervening title.
        if before and any(line.strip() for line in lines[before[-1] + 1:numbered[0]]):
            has_sep = True
    style, expected, out = None, None, []
    for i, l in enumerate(lines):
        if i >= caption_at or not (HEADER.match(l) and header_text(l) is not None):
            out.append(False)
            continue
        m = BARE_NUMBER.match(l)
        if not m:
            out.append(True)
            continue
        system = "indic" if re.search("[٠-٩]", m.group("n")) else "western"
        sep = "dash" if m.group("sep") in "-–—" else m.group("sep")
        n = int(m.group("n").translate(INDIC_DIGITS))
        # A digit-leading title is valid. If the same ordinal is named again with a
        # nonnumeric title, however, the earlier dash form is a range inside the copy.
        range_copy = sep == "dash" and re.match(r"\s*[0-9٠-٩]", l[m.end():]) and any(
            int(other.group("n").translate(INDIC_DIGITS)) == n and other.group("sep") in "-–—" and
            not re.match(r"\s*[0-9٠-٩]", lines[j][other.end():])
            for j in numbered if j > i for other in [BARE_NUMBER.match(lines[j])])
        if has_sep or range_copy:
            out.append(False)
        elif style is None:
            ok = n in (1, 2)
            if ok:
                style, expected = (system, sep), n + 1
            out.append(ok)
        elif (system, sep) == style and n == expected:
            expected += 1
            out.append(True)
        else:
            out.append(False)
    return out


def split_sections(raw: str, notes: list | None = None) -> list[list[str]]:
    lines = raw.replace("\r\n", "\n").replace("\r", "\n").lstrip("﻿").split("\n")
    lines = [l for l in lines if not re.fullmatch(r"\s*</?pasted_content\b[^>]*>\s*", l)]
    opens = section_boundaries(lines)
    first = next((i for i, b in enumerate(opens) if b), None)
    m = BARE_NUMBER.match(lines[first]) if first is not None else None
    if first is not None and not (m and int(m.group("n").translate(INDIC_DIGITS)) != 1) and not any(SEPARATOR.match(l) for l in lines[:first]):
        # chat instructions and a post label before slide 1 are not slide copy; lines over «2.» are an unnumbered cover and stay
        dropped = [l.strip() for l in lines[:first] if l.strip()]
        if dropped and notes is not None:
            notes.append("%d line(s) before the first slide heading were read as instructions, not copy: «%s»" % (len(dropped), dropped[0][:60]))
        lines, opens = lines[first:], opens[first:]
    out, cur = [], []
    for l, boundary in zip(lines, opens):
        if SEPARATOR.match(l) or (boundary and any(x.strip() for x in cur)):
            out.append(cur)
            cur = []
        if not SEPARATOR.match(l):
            cur.append(l)
    out.append(cur)
    return [s for s in out if any(x.strip() for x in s)]


def normalize_url(ref: str) -> str:
    """Canonical HTTP(S) reference, offline. Remove tracking only; retain meaningful query values and anchors."""
    try:
        u = urlsplit(ref)
        if u.scheme.lower() not in ("http", "https") or not u.hostname or u.username or u.password:
            raise ValueError("use an http(s) URL without credentials")
        host = u.hostname.lower()
        port = u.port
        netloc = ("[" + host + "]" if ":" in host else host)
        if port and (u.scheme.lower(), port) not in (("http", 80), ("https", 443)):
            netloc += ":%d" % port
        query = [(k, v) for k, v in parse_qsl(u.query, keep_blank_values=True)
                 if not k.lower().startswith("utm_") and k.lower() not in ("fbclid", "gclid", "dclid", "msclkid", "mc_cid", "mc_eid")]
        return urlunsplit((u.scheme.lower(), netloc, u.path or "/", urlencode(query), u.fragment))
    except ValueError as exc:
        raise CSError("E_USAGE", "invalid source URL: %s" % exc) from exc


def extract_sources(line: str, refs: list, mentions: list) -> str:
    def link(m):
        refs.append({"ref": normalize_url(m.group(2)), "label": m.group(1)})
        return m.group(1)
    line = MARKDOWN_LINK.sub(link, line)
    def bare(m):
        raw = m.group(0)
        ref = raw.rstrip(".,،؛;!؟")
        while ref and ref[-1] in ")]}":
            close = ref[-1]
            if ref.count(close) <= ref.count({")": "(", "]": "[", "}": "{"}[close]):
                break
            ref = ref[:-1]
        refs.append({"ref": normalize_url(ref), "label": urlsplit(ref).hostname})
        return raw[len(ref):]
    line, bare_count = URL.subn(bare, line)
    if bare_count:
        line = re.sub(r"\(\s*\)", "", line)
    line = re.sub(r"[ \t]{2,}", " ", line).strip()
    m = SOURCE_TAIL.search(line) if not HEADER.match(line) else None
    if m:
        prefix = line[:m.start()].strip()
        if not prefix or re.fullmatch(r"(?:المصدر|مصدر|source|via|عن)\s*:", prefix, re.IGNORECASE):
            mentions.append(m.group("source"))
            line = ""
    return line


def parse_section(lines: list[str], digits: str, removed: list, first: bool, emoji_list: bool = False) -> dict:
    refs, mentions = [], []
    body = [extract_sources(l, refs, mentions) for l in lines]
    while body and not body[0].strip():
        body.pop(0)
    if first and body and header_text(body[0]) is None and re.match(r"^\s*(?:اعملي|اعمل|اعمللي|سوّ لي|سو لي|عايز|ابغى|make|create)\b", body[0], re.IGNORECASE):
        body = body[1:]  # «اعملي كاروسيل عن» before the cover is the request, not copy
        while body and not body[0].strip():
            body.pop(0)
    head = None
    if body:
        h = header_text(body[0])
        if h is not None:
            head = clean(h, digits, removed)
            if COVER_LABEL.fullmatch(head) or END_LABEL.fullmatch(head):
                head = ""  # the heading names the slide; its own words follow
            elif first:
                # In «1. Hook: …» the slide marker is also the number of the role label.
                marker = BARE_NUMBER.match(body[0].lstrip(" \t#*_"))
                if marker and COVER_PREFIX.match(marker[0] + head):
                    head = marker[0] + head
            opened, body = body[0].count("**") % 2 == 1, body[1:]
            if opened:  # a bold title over two or three lines («**مستنّي ردّك؟» / «بيئة التنفيذ تاخد استراحة.**») stays one title
                close = next((i for i, l in enumerate(body[:2]) if "**" in l), None)
                if close is not None and all(l.strip() for l in body[:close + 1]):
                    head = "\n".join([head] + [t for t in (clean(l, digits, removed) for l in body[:close + 1]) if t])
                    body = body[close + 1:]
            if not head:  # «**سلايد ٢**» alone: the bold line under it is the title
                while body and not body[0].strip():
                    body.pop(0)
                if body and (BOLD_LINE.match(body[0]) or HEADING.match(body[0]) or re.match(r"^\s*\*\*", body[0])):
                    title = [body.pop(0)]
                    if title[0].count("**") % 2:
                        while body and body[0].strip():
                            title.append(body.pop(0))
                            if "**" in title[-1]:
                                break
                    head = "\n".join(clean(l, digits, removed) for l in title)
    items = []
    for l in body:
        if not l.strip():
            items.append(("break", ""))
            continue
        b = BULLET.match(l)
        kind = "bullet" if b else ("emoji" if EMOJI_LEAD.match(l) else "line")
        items.append((kind, clean(b.group("rest") if b else l, digits, removed)))
    emoji_bullets = emoji_list and sum(1 for k, _ in items if k == "emoji") >= 2  # «🎮 …» «🎬 …» lines are a list
    paras, cur, bullets, open_item, ordered = [], [], [], False, []
    for kind, t in items + [("break", "")]:
        if kind == "break":
            open_item = False
            if cur:
                paras.append("\n".join(cur))
                ordered.append(("para", paras[-1]))
                cur = []
        elif t and (kind == "bullet" or (kind == "emoji" and emoji_bullets)):
            if cur:
                paras.append("\n".join(cur))
                ordered.append(("para", paras[-1]))
                cur = []
            bullets.append(t)
            ordered.append(("bullet", t))
            open_item = kind == "emoji"
        elif t and open_item:  # «🎮 **Playable Games**» then «متاح على كل خطط…» under it: one item
            bullets[-1] = bullets[-1] + " " + t
            ordered[-1] = ("bullet", bullets[-1])
        elif t:
            cur.append(t)
    return {"head": head, "paras": paras, "bullets": bullets, "ordered": ordered, "sources": refs, "mentions": mentions}


def cta_kinds(line: str) -> list[str]:
    # Delivery by the writer is not another action requested from the reader.
    reader_action = re.sub(r"\b(?:we|I)(?:['’]ll| will) send\b", "", line, flags=re.IGNORECASE)
    return [k for k, rx in CTA_KINDS if re.search(rx, reader_action if k == "send" else line, re.IGNORECASE)]


def one_line(s: str) -> str:
    return re.sub(r"\s*\n\s*", " ", s or "").strip()


def open_span(text: str) -> bool:
    """Does the text stop inside a quotation, a bracket or a marked word?"""
    return any(text.count(a) > text.count(b) for a, b in ("«»", "“”", "()")) or any(text.count(m) % 2 for m in ("==", '"'))


def flowing(parts: list[str], own: bool = False) -> str:
    """The lines of a slide as one text. The team writes sentences that run on. In the creator's own script a line that no mark ends keeps
    a line to itself: «دخّل صباعك في التربة» and «لو طلع ناشف اسقي» are two things to say. A figure stays with the few words under it."""
    if not own:
        return " ".join(one_line(p) for p in parts)
    text = last = ""
    for line in (line.strip() for p in parts for line in p.split("\n")):
        if line:
            on = ENDED.search(last) or text.count("==") % 2 or (FIGURE.fullmatch(last) and words(line) <= 3 and not re.search(r"[0-9٠-٩]", line))
            text, last = text + ("" if not text else " " if on else "\n") + line, line
    return text


def with_title(section: dict) -> dict:
    """A creator's slide with no heading: a short first line over more text is its title, as «سلايد 3 — …» would have named it."""
    blocks = section.get("ordered") or []
    if section["head"] or not blocks or blocks[0][0] != "para":
        return section
    first, _, rest = blocks[0][1].partition("\n")
    if not (rest.strip() or blocks[1:]) or words(first) > text_max("titleMaxWords", 6) or RUNS_ON.search(first.strip()) or open_span(first):
        return section
    blocks = ([("para", rest)] if rest.strip() else []) + blocks[1:]
    return {**section, "head": first.strip(), "ordered": blocks, **{k + "s": [t for kind, t in blocks if kind == k] for k in ("para", "bullet")}}


def parted(line: str) -> tuple[str, str] | None:
    """One closing line as a title and the words that follow it, in the creator's order; None when it has no place to turn."""
    for turn in TURN.finditer(line):
        left, right = line[:turn.start()].strip(), line[turn.end():].strip()
        alone = re.search(r"(?:ه|ها|هم|ني|نا)$", left)  # «احفظها» says what; «احفظ» does not
        if (2 if not alone else 1) <= words(left) <= text_max("titleMaxWords", 6) and not open_span(left):
            return left, right
    return None


# ---------------------------------------------------------------- building

def build_slides(sections: list[dict], split2: bool, notes: list, split_more: bool = True, english: bool = False, split_cover: bool = True, team: bool = False, own_lines: bool = True) -> list[dict]:
    slides, own = [], own_lines and not team
    if own:
        sections = sections[:1] + [with_title(s) for s in sections[1:]]
    limit = max_slides()
    cover = sections[0]
    head, paras = cover["head"], list(cover["paras"])
    # A pasted «1. الغلاف:» may prefix a heading or the first line under a separate slide marker.
    if head:
        head = COVER_PREFIX.sub("", head, count=1)
    elif paras:
        paras[0] = COVER_PREFIX.sub("", paras[0], count=1)
        if not paras[0]:
            paras.pop(0)
    if head:
        headline, sub = head, (one_line(paras.pop(0)) if paras else None)
    else:
        headline = paras.pop(0) if paras else (head or "")
        # Two lines typed under one another with no paragraph after them are the cover's two beats: the first is the headline, the rest the
        # sub. Left in the headline they overflowed the hero and showed twice (cover and title). A creator who wrote a paragraph for the sub
        # (a blank line) already said which line is what, and a break inside one bold or marked span is their own break in the headline.
        first, _, below = headline.strip().partition("\n")
        if split_cover and below.strip() and not paras and first.count("**") % 2 == 0 and first.count("==") % 2 == 0:
            headline, sub = first, one_line(below)
        else:
            sub = one_line(paras.pop(0)) if paras else None
    s = {"type": "cover", "headline": headline.strip()}
    if sub:
        s["sub"] = sub
    if paras or cover["bullets"]:
        s["sub"] = "\n".join(([s["sub"]] if s.get("sub") else []) + paras + cover["bullets"])
    s["_sources"] = cover.get("sources", [])
    slides.append(s)

    middle, last = sections[1:-1], (sections[-1] if len(sections) > 1 else None)
    for sec in middle:
        slides.append(content_slide(sec, own))
    if last is not None:
        closing = closing_slides(last, limit - len(slides), split_more, notes, english, team, own_lines)
        for slide in closing:
            slide["_sources"] = last.get("sources", [])
        slides.extend(closing)

    if split2 and len(slides) < limit and len(slides) > 2 and slides[1]["type"] == "item" and words(slides[1].get("title", "") + " " + slides[1].get("body", "")) > 12:
        s2 = slides[1]
        paras2 = s2.pop("_paras", [s2.get("body", "")])
        title_w = words(s2.get("title", ""))
        rehook = {"type": "rehook", "headline": s2.get("title") or one_line(paras2[0])}
        lead, used = [], title_w
        if s2.get("title"):
            for p in paras2:  # the first lines that fit, in the creator's order: a later line never moves before an earlier one
                if used + words(p) > 12:
                    break
                lead.append(p)
                used += words(p)
        if lead:
            rehook["sub"] = flowing(lead, own)
        rest = paras2[len(lead):] if s2.get("title") else paras2[1:]
        new = [rehook]
        if rest:
            new.append({"type": "story-beat", "body": flowing(rest, own), "_paras": [flowing([p], own) for p in rest]})
        slides[1:2] = new
        for slide in new:
            slide["_sources"] = s2.get("_sources", [])
        notes.append("slide 2 had %d words (a second cover holds 12): split into a rehook and a story-beat; --no-split2 keeps it" %
                     (title_w + sum(words(p) for p in paras2)))
    elif split2 and len(slides) >= limit and len(slides) > 2 and words(slides[1].get("title", "") + " " + slides[1].get("body", "")) > 12:
        notes.append("slide 2: not split at the %d-slide limit; offer a shorter version" % limit)
    runs = split_long(slides, body_max(), 1 if split2 else 2, own) if split_more else []  # --no-split2 keeps slide 2 whole
    number(slides)
    for first, parts, total, long_one in runs:
        if len(parts) > 1:
            notes.append("%s had %d words (a slide holds %d): its words now run over %s, in the creator's order and unchanged; --no-split keeps it" %
                         (first["id"], total, body_max(), ", ".join(p["id"] for p in parts)))
        if long_one:
            notes.append("%s: one sentence of %d words is longer than a slide holds (%d); offer the creator a shorter version in one line (fill.edits)" %
                         (long_one[0]["id"], long_one[1], body_max()))
        if not parts:
            notes.append("%s had %d words: the carousel already has %d slides, so it was not split; offer a shorter version (fill.edits)" %
                         (first["id"], total, limit))
    if len(slides) > limit:
        pairs = sorted(((sum(words(t) for t in csqa.slide_strings(a, False, True) + csqa.slide_strings(b, False, True)), a["id"], b["id"])
                        for a, b in zip(slides, slides[1:])), key=lambda x: (x[0], x[1]))
        notes.extend("merge candidate: %s + %s (%d words together); offer the creator, do not merge automatically" % (a, b, count)
                     for count, a, b in pairs)
        notes.append("%d slides exceed the platform limit of %d; none were truncated" % (len(slides), limit))
    return [dict([("id", s["id"]), ("n", s["n"])] + [(k, v) for k, v in s.items() if k not in ("id", "n")]) for s in slides]


def closing_slides(section: dict, available: int, may_split: bool, notes: list, english: bool = False, team: bool = False, own_lines: bool = True) -> list[dict]:
    """Map the ending in its reading order: title, optional body, then the creator's action lines. Never add copy. The first of two lines is the title
    also when it asks for something, and one line alone gives its first words as the title (an older post keeps the way its own script was read)."""
    own = own_lines and not team
    if own and section["head"] and CTA_LABEL.fullmatch(section["head"]) and (section["paras"] or section["bullets"]):
        section = {**section, "head": ""}
    blocks = section.get("ordered") or [("para", p) for p in section["paras"]] + [("bullet", b) for b in section["bullets"]]
    lines = ([section["head"]] if section["head"] else []) + [l for _, block in blocks for l in block.split("\n") if l.strip()]
    asks = [i for i, line in enumerate(lines) if any(re.match(r"^(?:و|ف)?(?:" + rx + r")", line, re.IGNORECASE)
            for _, rx in CTA_KINDS) and not line.lstrip().startswith(("«", '"'))]
    missing = "last slide: no explicit call to action found; offer the creator one closing line (save, send, question, keyword-dm or follow). Never invent it. On «زي ما هو», record it with spec_edit.py cta --keep; C4.count stays open unless the shared gate permits an override"
    if not asks:
        notes.append(missing)
        return [content_slide(section, own)]
    action = asks[0]
    asked = lines[action:]
    if own_lines and not action and len(lines) > 1:
        action = asks[1] if len(asks) > 1 else 1
        asked = lines[action:] if team else asked
    elif own_lines and not action and parted(lines[0]):
        action, lines = 1, list(parted(lines[0]))
    before, after = lines[:action], lines[action:]
    out = []
    # A question after the information can open a separate closing tile, but never beyond the post's budget.
    question = next((i for i, line in enumerate(before) if QUESTION_END.search(line) and words(line) <= 14), None)
    if question and available >= 2 and may_split:
        prefix, before = before[:question], before[question:]
        head = prefix.pop(0) if section["head"] else None
        out.append(content_slide({"head": head, "paras": prefix, "bullets": []}, own))
    elif question and available < 2:
        notes.append("last slide: not split at the %d-slide limit; all closing copy kept together" % max_slides())
    if before:
        title, body = before[0], flowing(before[1:], own)
    else:
        # Keep the action intact in its CTA slot; the title is a neutral label.
        # The label follows the post's language, not the letters of the ask: an Arabic post with a Latin keyword in its last line is still Arabic.
        title, body = ("Next step" if english else "الخلاصة"), ""
        notes.append("last slide: the neutral label «%s» stands over the ask; nobody wrote it: say so and offer a title in the creator's words (spec_edit.py cta)" % title)
    text = " ".join(one_line(l) for l in after)
    if len(text) > 160:
        notes.append("last slide: the action is longer than the CTA field; offer one shorter closing line, never truncate it")
        return [content_slide(section, own)]
    kinds = list(dict.fromkeys(k for line in asked for k in cta_kinds(line))) or cta_kinds(lines[0])
    slide = {"type": "cta", "title": title, "cta": {"kind": kinds[0], "text": text}}
    if body:
        slide["body"] = body
        notes.append("last slide: %d line(s) after the ask kept as its body, in order" % max(1, len(before) - 1))
    total = words(title) + words(body) + words(text)
    if total > cta_max():
        notes.append("last slide: %d words; offer a shorter last slide in one line, never cut it yourself (spec_edit.py cta on yes, keep on no)" % total)
    many = [k for k in kinds if k != "question"]
    if len(many) > 1:
        notes.append("last slide: one line asks for %s; it stays as written: offer one action in one line, never cut it yourself (spec_edit.py cta on yes, keep on no)" % " + ".join(many))
    return out + [slide]


def number(slides: list[dict]) -> None:
    run = 0
    for i, s in enumerate(slides):
        s.pop("_paras", None)
        s["id"], s["n"] = "s%02d" % (i + 1), i + 1
        run = run + 1 if (s["type"] == "item" and i and slides[i - 1]["type"] == "item") else (1 if s["type"] == "item" else 0)
        if s["type"] == "item":  # alternate the look so a run of items keeps a rhythm (gate D8) even before the free design
            s["variant"] = "base" if run % 2 else "ghost-number"


def text_max(name: str, fallback: int) -> int:
    """A comfortable length from the platform data (plugin.text); the fallback when the file cannot be read."""
    try:
        data = json.loads((HERE.parent / "data" / "platform-instagram.json").read_text(encoding="utf-8"))
        return int(data["plugin"]["text"][name])
    except (OSError, ValueError, KeyError, TypeError):
        return fallback


def cta_max() -> int:
    return text_max("ctaMaxWords", 12)


def body_max() -> int:
    return text_max("bodyMaxWords", 25)


def pieces(s: dict, limit: int, own: bool = False) -> list[str]:
    """The slide's text as the creator's own pieces: its paragraphs, and the sentences (and lines) of a paragraph that alone is too long."""
    out = []
    for p in s.get("_paras") or [s.get("body", "")]:
        p = flowing([p], own)
        for unit in (SENTENCE_END.split(p) if words(p) > limit else [p]):
            out.extend(x.strip() for x in (unit.split("\n") if words(unit) > limit else [unit]) if x.strip())
    return out


def halves(units: list[str], limit: int) -> list[list[str]]:
    """Cut at the piece boundary that makes the two sides most even, again on a side still too long; order never changes."""
    total = sum(words(u) for u in units)
    if total <= limit or len(units) < 2:
        return [units]
    best, left = None, 0
    for i in range(1, len(units)):
        left += words(units[i - 1])
        if best is None or abs(total - 2 * left) < best[0]:
            best = (abs(total - 2 * left), i)
    return halves(units[:best[1]], limit) + halves(units[best[1]:], limit)


def split_long(slides: list[dict], limit: int, start: int = 1, own: bool = False) -> list[tuple]:
    """Over-long item and story-beat slides run on into story-beat slides. The words are the creator's, so this only moves them:
    a slide too long for any layout is a design problem, and splitting it is the design answer. Returns, per long slide, the
    slides it became, its word count, and a sentence that is still too long on its own (to offer a shorter version for)."""
    out, i = [], start
    while i < len(slides) - 1:
        s = slides[i]
        total = words(s.get("body"))
        if s["type"] not in ("item", "story-beat") or total <= limit:
            i += 1
            continue
        chunks = halves(pieces(s, limit, own), limit)
        if len(chunks) > 1 and len(slides) + len(chunks) - 1 > max_slides():
            out.append((s, [], total, None))
            i += 1
            continue
        if len(chunks) > 1:
            s["body"] = flowing(chunks[0], own)
            s.pop("_paras", None)
        parts = [s] + [{"type": "story-beat", "body": flowing(c, own), "_sources": s.get("_sources", [])} for c in chunks[1:]]
        slides[i + 1:i + 1] = parts[1:]
        long_one = next(((p, words(u)) for p, c in zip(parts, chunks) for u in c if words(u) > limit), None)
        out.append((s, parts, total, long_one))
        i += len(parts)
    return out


def content_slide(sec: dict, own: bool = False) -> dict:
    head, paras, bullets = sec["head"], [flowing([p], own) for p in sec["paras"]], sec["bullets"]
    ordered = sec.get("ordered") or [("para", p) for p in paras] + [("bullet", b) for b in bullets]
    # A checklist has no prose slot in the engine. Mixed lists stay in body order, including the words between bullets.
    if bullets and (paras or len(bullets) > 8):
        body = flowing([t for _, t in ordered], own)
        s = {"type": "item", "title": head, "body": body, "_paras": [body]} if head else {"type": "story-beat", "body": body}
        return {**s, "_sources": sec.get("sources", [])}
    if len(bullets) >= 2 and head:
        s = {"type": "checklist", "title": head, "bullets": bullets}
        if paras:
            s["body"] = flowing(paras, own)
        return {**s, "_sources": sec.get("sources", [])}
    if head:
        return {"type": "item", "title": head, "body": flowing(paras + bullets, own), "_paras": paras + bullets, "_sources": sec.get("sources", [])}
    return {"type": "story-beat", "body": flowing(paras + bullets, own), "_sources": sec.get("sources", [])}


def guess_architecture(slides: list[dict]) -> str:
    cover = re.sub(r"==", "", slides[0].get("headline", "") + " " + slides[0].get("sub", ""))
    allt = " ".join(json.dumps(s, ensure_ascii=False) for s in slides)
    if re.search(r"خطوة|خطوات|\bsteps?\b", allt, re.IGNORECASE):
        return "steps"
    if re.search(r"خرافة|غلط شائع|\bmyth\b", allt, re.IGNORECASE):
        return "myth-fact"
    if re.search(r"[0-9٠-٩]", re.sub(r"\b(19|20)[0-9]{2}\b", "", cover)):
        return "listicle"
    return "story"


def motion_normalize(text: str) -> str:
    text = re.sub(r"[ً-ٰٟـ]", "", str(text or "").lower())
    text = re.sub(r"[أإآٱ]", "ا", text)
    return re.sub(r"\s+", " ", text.translate(str.maketrans("ىةؤئ", "يهوي"))).strip()


def motion_stem(token: str, entry: str) -> bool:
    prefix, stem = entry.endswith("*"), entry.rstrip("*")
    bare = re.sub(r"^(?:وال|بال|كال|فال|لل|ال|بي|و|ف|ب|ل|ك|ه|ح)", "", token, count=1)
    return any(t.startswith(stem) if prefix else t == stem for t in (token, bare))


def motion_change(text: str) -> bool:
    norm = motion_normalize(text)
    tokens = re.findall(r"[a-z0-9ء-ي]+", norm)
    return ("→" in norm or any(motion_stem(t, e) for t in tokens for e in MOTION_LEXICON["change"]) or
            any(a in tokens and b in tokens and tokens.index(b) > tokens.index(a) for a, b in (("قبل", "بعد"), ("before", "after"))))


def motion_question(text: str) -> bool:
    return bool(re.search(r"[؟?]", text or "") and re.search(
        r"(?:^|[^a-zء-ي])(?:عندك|معاك|معك|انت|انتم|انتي|انتا|لديك|لديكم|بتستخدم|تستخدم|تستعمل|تبي|تبغي|بدك|بدكم|you|your)(?=$|[^a-zء-ي])", motion_normalize(text)))


def motion_topics(text: str) -> dict:
    norm = motion_normalize(text)
    tokens = re.findall(r"[a-z0-9ء-ي]+", norm)
    padded = " " + " ".join(tokens) + " "
    return {tag: sum(2 * (" " + e + " " in padded) if " " in e else int(any(motion_stem(t, e) for t in tokens)) for e in entries)
            for tag, entries in MOTION_LEXICON.items()}


def pick_motion(spec: dict, preset: dict, post_dir: Path | None = None, notes: list | None = None) -> dict:
    """First matching Studio rule, restricted to the preset. Optionally avoid the last earlier sibling post's recipe."""
    arch, hook = spec.get("architecture"), spec.get("hook") or {}
    cover = next((s for s in spec["slides"] if s.get("type") in ("cover", "poster")), spec["slides"][0])
    cover_text = re.sub(r"==", "", (cover.get("headline") or hook.get("cover") or "") + " " + (cover.get("sub") or ""))
    text = " ".join(str(s) for s in [hook.get("cover"), hook.get("text"), (spec.get("brief") or {}).get("topic"),
                                    (spec.get("angle") or {}).get("title"), cover.get("kicker"), cover.get("headline"), cover.get("sub"),
                                    (spec.get("captionPack") or {}).get("firstLine")] if s)
    scores = motion_topics(text)
    western = cover_text.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
    numeral = bool(re.search(r"[0-9]", re.sub(r"\b(19|20)[0-9]{2}\b", "", western, flags=re.ASCII))) or any(
        s.get("type") == "stat" or (s.get("number") or {}).get("value") for s in spec["slides"])
    short_em = any(1 <= len(m.split()) <= 2 for m in re.findall(r"==([^=]+)==", cover.get("headline") or hook.get("cover") or ""))
    rules = [(scores["urgency"] >= 2, "drop-clock"), (scores["spread"] >= 2, "map-dots"),
             (arch == "myth-fact" or hook.get("family") == "P4" or scores["decision"] >= 2, "stamp"),
             (scores["mistakes"] > 0, "story"), (motion_change(cover_text), "split"), (numeral, "counter"),
             (arch in ("steps", "framework") or scores["steps"] > 0, "reorder"),
             (((arch == "news" or scores["news"] > 0) and motion_topics(cover_text)["product"] > 0) or motion_question(cover_text), "notify"),
             (scores["launch"] > 0, "curtain"), (arch in ("news", "story", "case-study") or scores["news"] > 0 or scores["story"] > 0, "story"),
             (short_em, "zoom"), (True, "highlight-sweep")]
    matches = [recipe for match, recipe in rules if match]
    recipe = matches[0]
    motion = (preset or {}).get("motion") or {}
    allowed = motion.get("allowed") or []
    if allowed and recipe not in allowed:
        recipe = "reorder" if (recipe == "story" and "reorder" in allowed) else (motion.get("default") or "highlight-sweep")
        if recipe not in allowed:
            recipe = allowed[0]
    previous = None
    if post_dir is not None and Path(post_dir).name.startswith("post-"):
        current = Path(post_dir)
        try:
            siblings = sorted((p for p in current.parent.glob("post-*") if p.is_dir() and p.name < current.name), key=lambda p: p.name, reverse=True)
        except OSError:
            siblings = []
        for p in siblings:
            try:
                earlier = json.loads((p / "spec.json").read_text(encoding="utf-8"))
                previous = earlier["cover"]["motion"]["recipe"]
                if isinstance(previous, str):
                    break
            except (OSError, ValueError, KeyError, TypeError):
                continue
    if previous == recipe:
        start = matches.index(recipe) + 1 if recipe in matches else 0
        alternate = next((r for r in matches[start:] if r != recipe and (not allowed or r in allowed)), None)
        alternate = alternate or next((r for r in allowed if r != recipe), None)
        if alternate:
            recipe = alternate
            if notes is not None:
                notes.append("motion: %s (the last post used %s)" % (recipe, previous))
    return {"recipe": recipe, "feel": "story" if recipe in STORY_FEEL else "calm", "seconds": 6, "fps": 30, "source": "internal"}


def load_preset(preset_id: str) -> dict:
    name = preset_id.split("@")[0]
    p = HERE.parent.parent / "carousel-design" / "styles" / name / "preset.json"
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def next_id(out_dir: Path) -> str:
    m = re.match(r"^post-\d{8}-\d{4}$", out_dir.name)
    return out_dir.name if m else "post-%s-0001" % _dt.date.today().strftime("%Y%m%d")


def ready_look(brand: dict, named: str | None) -> bool:
    """Does this post wear one of the ready looks: the one its creator named now, or the one they keep and have no look of their own beside it?"""
    ext = brand.get("ext") or {}
    kept = ext.get("styleChoice") not in (None, "", "ask") or ((brand.get("onboarding") or {}).get("sections") or {}).get("visual") == "done"
    return bool(named) or kept and not ext.get("identity")


def make_spec(args, raw: str, brand: dict) -> tuple[dict, list]:
    loc = dict(brand.get("locale") or {})
    digits = loc.get("digits") or "western"
    removed, notes = [], []
    raw_sections = split_sections(raw, notes)
    sections = [parse_section(s, digits, removed, i == 0, 0 < i < len(raw_sections) - 1) for i, s in enumerate(raw_sections)]
    sections = [s for s in sections if s["head"] or s["paras"] or s["bullets"]]
    role = END_PREFIX.match(sections[-1]["head"] or "") if sections and getattr(args, "team_mode", None) else None      # a creator's own script keeps every word
    if role:
        sections[-1]["head"] = sections[-1]["head"][role.end():]
        notes.append("last slide: «%s» names the slide and is left out: its title is only what a follower reads" % role[0].strip())
    for section in sections:
        notes.extend("source mention (not verified): %s; supply a reference with spec_edit.py source add" % s for s in section.get("mentions", []))
    if len(sections) < 2:
        fail("E_SCRIPT", "found %d section(s); number the slides (①, 1., Slide 1) or split them with a line of ---" % len(sections))
    post_dialect = args.dialect or (brand.get("locale") or {}).get("dialect") or "eg"
    # In one, the team wrote the words: a slide 2 that is too long is reported and shortened, so the post keeps the slides that were planned.
    split2 = not (args.no_split2 or args.no_split or getattr(args, "lane", None) == "one")
    slides = build_slides(sections, split2, notes, not args.no_split, post_dialect == "en", getattr(args, "first_import", True), bool(getattr(args, "team_mode", None)),
                          getattr(args, "own_lines", True))
    if removed:
        notes.append("emoji removed from the slides (no emoji on slides; keep them for the caption)")
    warn_below = int(cs_rules.platform("plugin.slides.warnBelow", 4))
    if len(slides) < warn_below:
        notes.append("%d slides: fewer than %d slides can read thin; consider another useful slide, without padding" % (len(slides), warn_below))
    fixed = (brand.get("ext") or {}).get("styleChoice")  # the look the creator keeps for every post; "ask" means none
    full = lambda style: style if "@" in style else style + "@1.0"
    own = full((fixed if fixed != "ask" else None) or ((brand.get("visual") or {}).get("presetId")) or "creator")
    kept = getattr(args, "post_style", None)  # a post written again keeps the look it has
    preset_id = full(args.style) if args.style else kept or own
    named = args.style or (kept if kept != own else None)
    arch = args.architecture or guess_architecture(slides)
    cover = slides[0]
    cover_line = one_line(cover.get("headline", ""))
    stamp = now()
    spec = {
        "specVersion": 1, "id": args.id or next_id(Path(args.out)), "rev": 1,
        "brand": {"slug": brand.get("slug") or "brand"},
        "brief": {"topic": cover_line[:600], "input": "notes", "note": "the creator's own script, kept as written"},
        "format": "carousel", "mode": "fast", "checkpoint": "design",
        "canvas": {"preset": "ig-3x4", "w": 1080, "h": 1440, "safe": [34, 45, 1012, 1350], "exports": ["3x4", "4x5"]},
        "locale": {k: loc[k] for k in ("dialect", "register", "digits", "appLanguage", "swipeCue", "uiDialect") if loc.get(k)},
        "intent": args.intent, "awareness": args.awareness, "contentType": "soft-sell" if arch in ("offer", "results", "lead-magnet") else "value",
        "architecture": arch,
        "angle": {"id": "a1", "title": cover_line[:200], "lens": LENS_BY_ARCH.get(arch, "story"), "why": "نص صاحب الحساب زي ما هو"},
        "hook": {"id": "creator-script", "family": "P6" if QUESTION_END.search(cover_line) else FAMILY_BY_ARCH.get(arch, "P12"),
                 "text": cover_line[:400], "cover": hook_history.cover_text(cover)},
        "style": {"presetId": preset_id},
        "slides": slides,
        "approvals": {},
        "meta": {"createdAt": stamp, "updatedAt": stamp, "updatedBy": "claude", "generator": {"skill": "carousel-create", "version": __version__}},
        "ext": {"source": "creator-script"},
    }
    team_mode = getattr(args, "team_mode", None)
    if team_mode:
        spec.update(mode=team_mode, checkpoint="script" if team_mode == "guided" else "design", approvals={})
        spec["ext"]["source"] = "team-script"
        spec["brief"]["note"] = "team-written script"
        spec["angle"]["why"] = "مسودة الفريق"
        spec["hook"]["id"] = "team-script"
    else:
        spec["hook"]["source"] = "creator"
    if args.dialect:
        spec["locale"]["dialect"] = args.dialect
    spec["locale"].setdefault("dialect", "eg")
    en = spec["locale"]["dialect"] == "en"
    spec["locale"].setdefault("register", "white" if spec["locale"]["dialect"] in ("en", "msa-white") else "dialect")
    spec["locale"].setdefault("digits", digits)
    spec["locale"].setdefault("appLanguage", "en" if en else "ar")
    spec["locale"].setdefault("swipeCue", "arrow-ltr" if spec["locale"]["appLanguage"] == "en" else "arrow-rtl")
    if getattr(args, "lane", None) == "one" and ready_look(brand, named) and not (preset_id.startswith("presence@") and (brand.get("visual") or {}).get("presenter")):
        # One message has nobody to dress the cover of a ready look: it shows what the post is about under its words. A photo or a portrait takes that place.
        cover["visual"] = {"anchor": dict({"kind": "field"}, **drawing.cover_art(spec, spec["locale"]["dialect"]))}
    spec["cover"] = {"motion": pick_motion(spec, load_preset(preset_id), Path(args.out), notes)}
    standing = {k: (brand.get("ext") or {}).get(k) for k in ("coverKind", "logoChoice", "ctaKind", "firstComment") if (brand.get("ext") or {}).get(k) not in (None, "", "ask")}
    if standing:
        spec.setdefault("ext", {})["standing"] = standing   # the creator's saved answers, readable by every role that holds the spec
        if standing.get("coverKind") == "still":
            spec["cover"]["motion"] = {"recipe": "calm", "feel": "story", "seconds": 6, "fps": 30, "source": "internal"}   # a standing «still» is the creator asking for calm
    for slide in slides:
        for ref in slide.pop("_sources", []):
            sid = add_source(spec, {"kind": "url", "ref": ref["ref"], "location": ref["label"]})
            slide.setdefault("sourceIds", [])
            if sid not in slide["sourceIds"]:
                slide["sourceIds"].append(sid)
    if not team_mode:
        bind_all(spec)
        # The import is a record of what the creator handed over, never his approval. His own words are his claims.
        spec["ext"]["scriptImport"] = {"at": stamp, "fingerprint": approval.fingerprint(spec, "script"),
                                       "cover": " ".join(cstext.strip_markup(hook_history.cover_text(cover)).split())}
    csclaims.refresh(spec, "team" if team_mode else "creator-script")
    if not team_mode:
        spec["ext"]["scriptImport"]["words"] = csclaims.import_words(spec)
    return spec, notes


def add_source(spec: dict, source: dict) -> str:
    source = copy.deepcopy(source)
    if source["kind"] == "url":
        source["ref"] = normalize_url(source["ref"])
    sources = spec.setdefault("sources", [])
    found = next((s for s in sources if s.get("kind") == source["kind"] and s.get("ref") == source.get("ref")), None)
    if found is not None:
        # A later bare URL does not erase the first, more useful Markdown label.
        for key, value in source.items():
            if key not in ("id", "location") or not found.get(key):
                found[key] = value
        return found["id"]
    source.setdefault("id", "src-" + hashlib.sha256((source["kind"] + ":" + source.get("ref", "")).encode("utf-8")).hexdigest()[:12])
    if any(s["id"] == source["id"] for s in sources):
        raise CSError("E_CONFLICT", "source id %s is already used by a different reference" % source["id"])
    sources.append(source)
    return source["id"]


# --------------------------------------------------------- durable edits and shared writer

def output(value: str, stream=None) -> None:
    """A wrapped legacy console may lack reconfigure(); never let its code page abort a completed write."""
    stream = sys.stdout if stream is None else stream
    try:
        stream.write(value)
    except UnicodeEncodeError:
        stream.write(value.encode(getattr(stream, "encoding", None) or "ascii", errors="backslashreplace").decode(
            getattr(stream, "encoding", None) or "ascii"))


def output_json(value) -> None:
    body = json.dumps(value, ensure_ascii=False)
    try:
        body.encode(getattr(sys.stdout, "encoding", None) or "utf-8")
    except (UnicodeEncodeError, LookupError):
        body = json.dumps(value, ensure_ascii=True)
    output(body + "\n")


def read_json(path: Path):
    try:
        return paths.read_json(path, strict_keys=True)
    except FileNotFoundError as exc:
        raise CSError("E_MISSING", "input file missing: %s" % path) from exc
    except (ValueError, UnicodeError) as exc:
        raise CSError("E_INPUT", "cannot read JSON %s: %s" % (path, exc)) from exc


@contextmanager
def post_lock(spec_path: Path, wait: float = 0.0):
    """Every writer of a post uses this one lock (``paths.post_lock``); a busy or abandoned lock is a conflict, never silently stolen."""
    with paths.post_lock(spec_path, wait):
        yield


def record_path(spec_path: Path) -> Path:
    return spec_path.with_name(spec_path.stem + ".edits.json")


def new_record(spec: dict, own: bool = False) -> dict:
    return {"schemaVersion": 1, "specId": spec["id"], "slideIds": [s["id"] for s in spec["slides"]], "fill": {}, "fillAsSaid": True,
            **({"ownLines": True} if own else {}), "edits": []}


def own_lines(spec_path: Path) -> bool:
    """Was the script of this post read line by line (3.0)? Its record says so. A post from before is read again the way it was."""
    try:
        record = read_json(record_path(spec_path))
    except CSError:  # there is none yet, or it cannot be read
        return False
    return isinstance(record, dict) and record.get("ownLines") is True


def follow_slides(record: dict, ids: list[str]) -> None:
    """The record of a post that has other slides now: what it keeps about a slide stays with that slide, and goes when the slide does."""
    old, fill, kept = record.get("slideIds") or [], record["fill"], []
    here = lambda rows: {sid: value for sid, value in rows.items() if sid in ids}
    lined_up = lambda pack: {**pack, **{f: [dict(zip(old, pack[f])).get(sid, "") for sid in ids] for f in ("perSlide", "alt") if isinstance(pack.get(f), list)}}
    if isinstance(fill.get("bridges"), list):
        fill["bridges"] = dict(zip(old[1:-1], fill["bridges"]))
    for field in ("bridges", "edits", "emphasis"):
        if isinstance(fill.get(field), dict):
            fill[field] = here(fill[field])
    fill.update(lined_up(fill))
    fill["keep"] = [k for k in fill.get("keep", []) if not isinstance(k, str) or "@" not in k or k.partition("@")[2] in ids]
    for edit in record["edits"]:
        named, pack = edit.get("slides"), (edit.get("post") or {}).get("captionPack")
        if named is not None:
            edit = {**edit, "slides": here(named) if isinstance(named, dict) else [sid for sid in named if sid in ids]}
        if pack:
            edit = {**edit, "post": {**edit["post"], "captionPack": lined_up(pack)}}
        if (edit["kind"] in ("source", "attest") and not edit["slides"]) or (edit["kind"] in ("caption", "keep") and edit.get("slide") and edit["slide"] not in ids):
            continue
        kept.append(edit)
    record.update(edits=kept, slideIds=ids)
    record.pop("fillState", None)


def read_record(spec_path: Path, spec: dict) -> dict:
    p = record_path(spec_path)
    if not p.exists():
        return new_record(spec)
    record = read_json(p)
    if not isinstance(record, dict) or record.get("schemaVersion") != 1 or not isinstance(record.get("edits"), list) or not isinstance(record.get("fill"), dict):
        raise CSError("E_INPUT", "invalid edit record: %s" % p)
    if any(not isinstance(e, dict) or e.get("kind") not in ("fields", "cover", "caption", "source", "attest", "keep-cta", "keep") for e in record["edits"]):
        raise CSError("E_INPUT", "invalid saved edit in %s" % p)
    ids = [s["id"] for s in spec["slides"]]
    old_ids = record.get("slideIds") or []
    # Fast's two-slide lab draft grows after hook/style lock. Only cover/post design
    # locks are safe to carry: the provisional final s02 is about to become an inner slide.
    team_growth = (spec.get("mode") in ("guided", "fast") and (spec.get("ext") or {}).get("source") == "team-script" and
                   len(old_ids) == 2 and len(ids) >= 4 and ids[:2] == old_ids and all(
                       e["kind"] == "cover" or (e["kind"] == "fields" and
                       isinstance(e.get("post", {}), dict) and isinstance(e.get("slides", {}), dict) and
                       set(e.get("post", {})) <= {"style", "cover", "hook"} and
                       set(e.get("slides", {})) <= {old_ids[0]}) for e in record["edits"]))
    if record.get("specId") == spec["id"] and (not record["edits"] or team_growth):
        if old_ids != ids:
            follow_slides(record, ids)
        record["slideIds"] = ids
    if record.get("specId") != spec["id"] or record.get("slideIds") != [s["id"] for s in spec["slides"]]:
        raise CSError("E_CONFLICT", "the saved edits belong to a different post or slide structure; use script_to_spec.py --discard-edits or spec_edit.py reset-record to back them up and start a new record")
    return record


def discard_record(spec_path: Path, locale: dict | None = None) -> None:
    """Keep the exact old intent for review; never replace an earlier backup."""
    path = record_path(spec_path)
    if path.exists():
        backup = path.with_name(path.name + ".bak")
        if backup.exists():
            locale = locale or {}
            if locale.get("appLanguage", "en" if locale.get("dialect", "en") == "en" else "ar") == "en":
                message = "edit backup already exists: %s; move it aside before discarding another record"
            else:
                message = "النسخة الاحتياطية موجودة في «%s». انقل الملف إلى مجلد آخر، ثم أعد المحاولة."
            raise CSError("E_CONFLICT", message % backup)
        path.rename(backup)


def merge_fields(target: dict, fields: dict) -> None:
    for key, value in fields.items():
        if value is None:
            target.pop(key, None)
        elif isinstance(value, dict) and isinstance(target.get(key), dict):
            merge_fields(target[key], value)
        elif key in ("sources", "assets") and isinstance(value, list) and isinstance(target.get(key), list):
            for entry in value:
                existing = next((s for s in target[key] if isinstance(s, dict) and s.get("id") == entry.get("id")), None) if isinstance(entry, dict) else None
                if existing is None:
                    target[key].append(copy.deepcopy(entry))
                else:
                    existing.update(copy.deepcopy(entry))
        else:
            target[key] = copy.deepcopy(value)


def find_slide(spec: dict, selector: str) -> dict:
    if selector.isascii() and selector.isdigit():
        position = int(selector)
        slide = spec["slides"][position - 1] if 1 <= position <= len(spec["slides"]) else None
    else:
        slide = next((s for s in spec["slides"] if s["id"] == selector), None)
    if slide is None:
        raise CSError("E_USAGE", "unknown slide %s; valid ids: %s" % (selector, ", ".join(s["id"] for s in spec["slides"])))
    return slide


def pack_entry(spec: dict, field: str, sid: str, value: str) -> None:
    slide = find_slide(spec, sid)
    pack = spec.setdefault("captionPack", {})
    entries = pack.setdefault(field, [])
    while len(entries) < len(spec["slides"]):
        entries.append("")
    entries[spec["slides"].index(slide)] = value


def quoted(words: str) -> str:
    """A pattern for some words where another text repeats them: any space between two of them, never a piece of a longer number, and never a piece of a
    longer word. Only two words or more may have a letter joined to their front, as «و» or «ال»."""
    letters, parts = r"\w\u064b-\u0652", words.split()
    first = r"(?<!\d)(?<!\d[.,٫٬])" if parts[0][0].isdigit() else rf"(?<![{letters}])" if len(parts) == 1 and parts[0][0].isalpha() else ""
    last = r"(?!\d|[.,٫٬]\d)" if parts[-1][-1].isdigit() else rf"(?![{letters}])" if re.match(f"[{letters}]", parts[-1][-1]) else ""
    return first + r"\s+".join(map(re.escape, parts)) + last


def cover_edit(spec: dict, fields: dict, original: dict | None = None, hook: dict | None = None, quotes: bool = True) -> None:
    """New words on the cover. What repeats the old ones follows: the caption and every description, or without ``quotes`` only those of the cover itself."""
    cover = next((s for s in spec["slides"] if s["type"] in ("cover", "poster")), None)
    if cover is None:
        raise CSError("E_USAGE", "the post has no cover")
    if hook is not None:
        # A fitted choice owns the cover row only. Do this during replay too.
        cover.update(fields)
        spec["hook"] = copy.deepcopy(hook)
        headline = " ".join(cstext.strip_markup(fields["headline"]).split())
        for field in ("perSlide", "alt"):
            rows = (spec.get("captionPack") or {}).get(field)
            if isinstance(rows, list) and rows:
                rows[0] = headline[:100] if field == "perSlide" else headline
        return
    replacements = []
    for key, value in fields.items():
        old = cover.get(key)
        if old:
            replacements.append((cstext.strip_markup(old), cstext.strip_markup(value or "")))
        cover[key] = value
        if (original or {}).get(key):
            replacements.append((cstext.strip_markup(original[key]), cstext.strip_markup(value or "")))
    def replace(text):
        mapping = {" ".join(old.split()): new for old, new in replacements if old.strip()}
        if not mapping:
            return text
        return re.sub("|".join(map(quoted, sorted(mapping, key=len, reverse=True))), lambda m: mapping[" ".join(m.group(0).split())], text)
    pack, at = spec.get("captionPack") or {}, spec["slides"].index(cover)
    for field in ("firstLine", "keywordLine", "body", "cta"):
        if quotes and isinstance(pack.get(field), str):
            pack[field] = replace(pack[field])
    for field in ("alt", "perSlide"):
        if isinstance(pack.get(field), list):
            pack[field] = [replace(s) if quotes or n == at else s for n, s in enumerate(pack[field])]
    hook = spec.setdefault("hook", {})
    visible = hook_history.cover_text(cover)
    if hook_history.cover_key(visible) != hook_history.cover_key(hook.get("cover")):
        if hook.get("source") in ("pack", "library", "free"):
            # A new manual headline needs a fresh scored choice before it can claim this template.
            for key in ("source", "candidateId", "templateId", "pack", "freeReason", "score", "alternates", "fitted"):
                hook.pop(key, None)
            hook["id"] = "edited-cover"
        hook["text"] = one_line(visible)[:400]
    hook["cover"] = visible


def numeric_signature(slide: dict) -> list[str]:
    return sorted(csqa.numbers_in(" ".join(csqa.slide_strings(slide, True, True))))


def attestation_edit(spec: dict) -> dict:
    # Run SRC1 with no sources to discover claims using the same exclusions as QA (dates, ordinals, counts).
    bare = copy.deepcopy(spec)
    bare["sources"] = []
    bare.pop("claims", None)  # the figures that would block a post without the claims record
    claims = {r.get("slide") for r in csqa.run_text_gates(bare, gates=["SRC1"]) if r["rule"] == "SRC1.missing" and r.get("slide")}
    by_id = {s["id"]: s for s in spec.get("sources", [])}
    targets = {}
    for slide in spec["slides"]:
        ids = slide.get("sourceIds", []) + ([slide["number"]["sourceId"]] if (slide.get("number") or {}).get("sourceId") else [])
        if slide["id"] in claims and not any(sid in by_id for sid in ids):
            targets[slide["id"]] = numeric_signature(slide)
    return {"kind": "attest", "slides": targets, "at": now()}


# Keys of spec.ext that the approval and claims code own: only their own commands write them, never a recorded or applied edit.
TRUST_EXT = ("claimsPresented", "scriptImport", "reviewPending", "assetChecks", "source", "readyScript")


def apply_edit(spec: dict, edit: dict, managed=()) -> list[str]:
    kind, notes = edit.get("kind"), []
    if kind == "fields":
        # Pictures that plates/plates.json manages are refitted by plates apply/restyle, never
        # restored from an old JPEG captured by the legacy migration. Every other picture is kept.
        fields_edit = without_plates(edit, managed)
        ext = (fields_edit.get("post") or {}).get("ext")
        if isinstance(ext, dict):
            for key in TRUST_EXT:
                if key != "assetChecks":
                    ext.pop(key, None)
        gone = set(fields_edit.get("dropAssets") or ())
        if gone and isinstance(spec.get("assets"), list):
            spec["assets"] = [a for a in spec["assets"] if a.get("id") not in gone]
        merge_fields(spec, fields_edit.get("post", {}))
        for sid, fields in fields_edit.get("slides", {}).items():
            merge_fields(find_slide(spec, sid), fields)
        if any(s.get("cta") for s in spec["slides"]):
            (spec.get("ext", {}).get("readyScript") or {}).pop("keepWithoutCta", None)
    elif kind == "cover":
        fields = dict(edit["fields"])
        if "original" in edit:
            # A locked one-beat cover must stay one beat when the provisional script grows.
            for key in ("sub", "kicker"):
                fields.setdefault(key, edit["original"].get(key, ""))
        cover_edit(spec, fields, edit.get("original"), edit.get("hook"), edit.get("quotes", True))
        for key in ("sub", "kicker"):
            if key in fields and not fields[key]:
                spec["slides"][0].pop(key, None)
    elif kind == "caption":
        if edit.get("slide"):
            pack_entry(spec, edit["field"], edit["slide"], edit["value"])
        else:
            spec.setdefault("captionPack", {})[edit["field"]] = copy.deepcopy(edit["value"])
    elif kind == "source":
        sid = add_source(spec, edit["source"])
        for selector in edit["slides"]:
            slide = find_slide(spec, selector)
            if sid not in slide.setdefault("sourceIds", []):
                slide["sourceIds"].append(sid)
    elif kind == "attest":
        valid = []
        for sid, signature in edit["slides"].items():
            slide = find_slide(spec, sid)
            if numeric_signature(slide) == signature:
                valid.append(slide)
            else:
                notes.append("%s: figures changed; ask for a new attestation" % sid)
        other = {s["id"] for s in spec.get("sources", []) if s["kind"] != "user"}
        valid = [s for s in valid if not any(i in other for i in s.get("sourceIds", []) +
                 ([(s.get("number") or {})["sourceId"]] if (s.get("number") or {}).get("sourceId") else []))]
        if valid:
            values = sorted({n for slide in valid for n in numeric_signature(slide)})
            sid = add_source(spec, {"kind": "user", "ref": "creator-attested:" + edit["at"], "verified": True,
                                    "excerpt": "Creator-attested figures: " + ", ".join(values)})
            for slide in valid:
                if sid not in slide.setdefault("sourceIds", []):
                    slide["sourceIds"].append(sid)
    elif kind == "keep-cta":
        if not any(s.get("cta") for s in spec["slides"]):
            spec.setdefault("ext", {}).setdefault("readyScript", {})["keepWithoutCta"] = {"reason": edit["reason"], "at": edit["at"]}
            notes.append("the creator kept the ending without a call to action: C4.count and C5.skeleton are recorded as their override («تجاوز»)")
    elif kind == "keep":
        pass  # applied to fresh QA findings after every content edit
    else:
        raise CSError("E_INPUT", "unknown saved edit kind: %s" % kind)
    return notes


def replay_edits(spec: dict, record: dict, managed=()) -> list[str]:
    notes = []
    refs = {"creator-attested:" + e["at"] for e in record["edits"] if e.get("kind") == "attest"}
    expired = {s["id"] for s in spec.get("sources", []) if s.get("kind") == "user" and s.get("ref") in refs}
    if expired:
        spec["sources"] = [s for s in spec["sources"] if s["id"] not in expired]
        for slide in spec["slides"]:
            if "sourceIds" in slide:
                slide["sourceIds"] = [sid for sid in slide["sourceIds"] if sid not in expired]
    try:
        # Only remove our own last fallback. A fill, a Studio change, or a recorded caption edit takes precedence.
        if record.pop("captionCtaGenerated", False):
            pack = spec.get("captionPack") or {}
            saved = (record.get("fillState") or {}).get("captionPack") or {}
            written = ((record.get("fill") or {}).get("caption") or {}).get("cta")
            if not (written or "").strip() and pack.get("cta") == saved.get("cta"):
                pack.pop("cta", None)
        fallback = None
        for edit in record["edits"]:
            if edit.get("kind") != "attest":
                notes.extend(apply_edit(spec, edit, managed))
                fallback = edit.get("captionCtaIfEmpty") or fallback
        if fallback and not ((spec.get("captionPack") or {}).get("cta") or "").strip():
            spec.setdefault("captionPack", {})["cta"] = fallback
            record["captionCtaGenerated"] = True
        for edit in record["edits"]:
            if edit.get("kind") == "attest":
                notes.extend(apply_edit(spec, edit, managed))
    except (KeyError, TypeError, AttributeError, ValueError) as exc:
        raise CSError("E_INPUT", "invalid saved edit: %s" % exc) from exc
    if any(s.get("cta") for s in spec["slides"]):
        (spec.get("ext", {}).get("readyScript") or {}).pop("keepWithoutCta", None)
        notes = [n for n in notes if not n.startswith("the creator kept the ending")]
    return notes


def managed_plates(spec_path) -> set:
    """Asset ids that plates/plates.json refits. A post without a manifest manages none of its pictures."""
    try:
        data = json.loads((Path(spec_path).parent / "plates" / "plates.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return set()
    rows = data.get("plates") if isinstance(data, dict) else None
    return {"plate-" + r["slideId"] for r in rows or [] if isinstance(r, dict) and isinstance(r.get("slideId"), str)}


def without_plates(edit: dict, managed=()) -> dict:
    out = copy.deepcopy(edit)
    if not managed:
        return out
    post = out.get("post", {})
    if isinstance(post.get("assets"), list):
        post["assets"] = [a for a in post["assets"] if a.get("id") not in managed]
    checks = (post.get("ext") or {}).get("assetChecks")
    if isinstance(checks, dict):
        post["ext"]["assetChecks"] = {key: value for key, value in checks.items() if key not in managed}
    for fields in out.get("slides", {}).values():
        if (fields.get("media") or {}).get("assetId") in managed:
            for key in ("media", "type", "variant"):
                fields.pop(key, None)
    return out


LIVE_SLIDE_FIELDS = ("media", "sourceIds", "overrides", "free", "visual", "bridge")


def legacy_edit(spec: dict, managed=()) -> dict:
    """Migrate existing hand repairs once, without freezing all the body copy from the original script."""
    post = {k: copy.deepcopy(spec[k]) for k in ("assets", "sources", "captionPack", "style", "cover", "hook", "compat", "ext") if k in spec}
    urls = {k: spec["meta"][k] for k in ("studioUrl", "brandHomeUrl") if (spec.get("meta") or {}).get(k)}
    if urls:
        post["meta"] = urls
    slides = {s["id"]: {k: copy.deepcopy(v) for k, v in s.items() if k in LIVE_SLIDE_FIELDS or
                       (s["type"] in ("cover", "poster") and k in ("headline", "sub", "kicker")) or
                       (s.get("media") and k in ("type", "variant"))} for s in spec["slides"]}
    return without_plates({"kind": "fields", "post": post, "slides": {sid: fields for sid, fields in slides.items() if fields}}, managed)


WORDS = ("kicker", "headline", "sub", "title", "body", "bridge", "attribution", "quote", "bullets", "items", "sides", "demo", "number", "cta")


def design_state(spec: dict, managed=()) -> dict:
    """Only replayable design fields; no copy, approvals, hashes or managed plate bytes."""
    fields = legacy_edit(spec, managed)
    checks = (fields["post"].get("ext") or {}).get("assetChecks")
    fields["post"] = {k: v for k, v in fields["post"].items() if k in ("style", "cover", "assets", "compat")}
    if checks:
        fields["post"]["ext"] = {"assetChecks": checks}
    fields["post"].get("style", {}).pop("resolvedHash", None)
    fields["slides"] = {sid: {k: v for k, v in values.items() if k in ("overrides", "media", "free", "visual", "type", "variant")}
                        for sid, values in fields["slides"].items()}
    return fields


def authored_design(spec: dict, managed=()) -> dict:
    """What a person or a tool (Studio, plates, free designs) put on the post. The script generator never writes these."""
    state = design_state(spec, managed)
    return {"slides": state["slides"],
            "assets": {a["id"]: a for a in state["post"].get("assets", [])},
            "checks": (state["post"].get("ext") or {}).get("assetChecks") or {}}


def newer_words(live: dict, then: dict, record: dict) -> list[dict]:
    """Edits for the words a recorded edit once set and somebody changed since, in the Studio or with another tool. ``then`` is what the record would
    make of them. Words no edit set are the script's and the fill's."""
    then, given, pack, edits = copy.deepcopy(then), {}, set(), []
    bind_all(then)
    cover = next((s["id"] for s in live["slides"] if s["type"] in ("cover", "poster")), None)
    for edit in record["edits"]:
        if edit.get("kind") == "fields":
            for sid, fields in (edit.get("slides") or {}).items():
                given.setdefault(sid, set()).update(fields)
            pack |= set((edit.get("post") or {}).get("captionPack") or {})
        elif edit.get("kind") == "cover":
            given.setdefault(cover, set()).update(edit["fields"])
        elif edit.get("kind") == "caption":
            pack.add(edit["field"])

    def change(now, old):
        if isinstance(now, dict) and isinstance(old, dict):     # a merge keeps what is not named
            return {k: change(now.get(k), old.get(k)) for k in sorted(now.keys() | old.keys()) if now.get(k) != old.get(k)}
        return copy.deepcopy(now)

    was = {s["id"]: s for s in then["slides"]}
    slides = {}
    for slide in live["slides"]:
        old = was.get(slide["id"], slide)
        moved = {k: change(slide.get(k), old.get(k)) for k in WORDS if k in given.get(slide["id"], ()) and slide.get(k) != old.get(k)}
        front = {k: moved.pop(k) or "" for k in ("headline", "sub", "kicker") if k in moved and slide["id"] == cover}
        if front:       # the caption quotes it
            edits.append({"kind": "cover", "fields": front, "original": {k: old[k] for k in ("headline", "sub", "kicker") if old.get(k)}})
        if moved:
            slides[slide["id"]] = moved
    now, old = live.get("captionPack") or {}, then.get("captionPack") or {}
    texts = {k: change(now.get(k), old.get(k)) for k in sorted(pack - {"perSlide", "alt"}) if now.get(k) != old.get(k)}
    if slides or texts:
        edits.append({"kind": "fields", **({"slides": slides} if slides else {}), **({"post": {"captionPack": texts}} if texts else {})})
    for field in sorted(pack & {"perSlide", "alt"}):
        for slide, line, before in zip(live["slides"], now.get(field) or [], old.get(field) or []):
            if line != before:
                edits.append({"kind": "caption", "field": field, "slide": slide["id"], "value": line})
    return edits


def capture_design(previous: dict, fresh: dict, record: dict, explicit_style: bool = False, managed=()) -> None:
    """A recorded edit must never undo a newer choice. Anything on the live post that the record would not
    reproduce, a picture, a free design, a removal or newer words, is recorded again as the newest edit."""
    if record.get("savedRev", 0) > previous.get("rev", 0):
        return  # an interrupted save: the record already holds the newer intent
    predicted = copy.deepcopy(fresh)
    if record["fill"]:
        apply_fill(predicted, copy.deepcopy(record["fill"]))
    replay_edits(predicted, record, managed)
    live, then = authored_design(previous, managed), authored_design(predicted, managed)
    # The drawing on the cover is the script's own: as long as nobody touched it, it follows the words.
    first = previous["slides"][0]["id"]
    if record.get("coverArt") and live["slides"].get(first, {}).get("visual") == record["coverArt"]:
        live["slides"][first]["visual"] = then["slides"].get(first, {}).get("visual")
    change, here = {"post": {}, "slides": {}}, {s["id"] for s in fresh["slides"]}
    for sid, row in live["slides"].items():
        if sid not in here:     # the script has a slide less now, and what stood on that one went with it
            continue
        old, diff = then["slides"].get(sid, {}), {}
        for key in sorted(row.keys() | old.keys()):
            if row.get(key) != old.get(key):
                diff[key] = copy.deepcopy(row[key]) if key in row else None
        if diff:
            change["slides"][sid] = diff
    assets = [a for aid, a in live["assets"].items() if then["assets"].get(aid) != a]
    if assets:
        change["post"]["assets"] = copy.deepcopy(assets)
    checks = {k: copy.deepcopy(live["checks"].get(k)) for k in live["checks"].keys() | then["checks"].keys()
              if live["checks"].get(k) != then["checks"].get(k)}
    if checks:
        change["post"]["ext"] = {"assetChecks": checks}
    # Style, cover motion and compat are generated too, so only what changed since the last save is a new choice. Where an edit set the field
    # before, it is one as soon as the record would give back something else: a look compiled again must not lose to the first one.
    current, replayed = design_state(previous, managed)["post"], design_state(predicted, managed)["post"]
    baseline = (record.get("designState") or design_state(fresh, managed))["post"]
    covered, newest = {"post": {}, "slides": {}}, {}
    for edit in record["edits"]:
        if edit.get("kind") == "fields":
            merge_fields(covered, {k: edit[k] for k in ("post", "slides") if k in edit})
    if (record["fill"].get("motion")):
        newest["cover"] = {"motion": record["fill"]["motion"]}
    if explicit_style:
        newest["style"] = {"presetId": True}
    def uncovered(now_fields, old_fields, given, owned, final):
        out = {}
        for key in sorted(now_fields.keys() | old_fields.keys()):
            value, old, again = now_fields.get(key), old_fields.get(key), given.get(key)
            if all(isinstance(v, dict) for v in (value, old, owned.get(key, {}), final.get(key, {}))):
                nested = uncovered(value, old, again if isinstance(again, dict) else {}, owned.get(key, {}), final.get(key, {}))
                if nested:
                    out[key] = nested
            elif value != old and key not in final and (key not in owned or value != again):
                out[key] = copy.deepcopy(value)
        return out
    wanted = ("style", "cover", "compat")
    now, old = ({k: state[k] for k in wanted if k in state} for state in (current, baseline))
    moved = uncovered(now, old, replayed, covered["post"], newest)
    change["post"].update(moved)
    edit = {"kind": "fields", **{k: v for k, v in change.items() if v}}
    dropped = sorted(then["assets"].keys() - live["assets"].keys())
    if dropped:
        edit["dropAssets"] = dropped
    words = newer_words(previous, predicted, record)
    if len(edit) > 1:
        record["edits"].append(edit)
    record["edits"].extend(words)


def carry_pictures(previous: dict | None, spec: dict, managed) -> None:
    """Pictures that plates/plates.json refits are not kept in the record, so a rebuild brings them over from the live post."""
    if not previous or not managed:
        return
    have = {a.get("id") for a in spec.get("assets", [])}
    for asset in previous.get("assets", []):
        if asset.get("id") in managed and asset.get("id") not in have:
            spec.setdefault("assets", []).append(copy.deepcopy(asset))
    for key, value in ((previous.get("ext") or {}).get("assetChecks") or {}).items():
        if key in managed:
            spec.setdefault("ext", {}).setdefault("assetChecks", {}).setdefault(key, copy.deepcopy(value))
    by_id = {s["id"]: s for s in spec["slides"]}
    for slide in previous.get("slides", []):
        target = by_id.get(slide["id"])
        if target is not None and (slide.get("media") or {}).get("assetId") in managed and not target.get("media"):
            for key in ("media", "type", "variant"):
                if key in slide:
                    target[key] = copy.deepcopy(slide[key])


def fill_state(spec: dict) -> dict:
    return {"captionPack": copy.deepcopy(spec.get("captionPack") or {}),
            "bridges": {s["id"]: s["bridge"] for s in spec["slides"] if "bridge" in s}}


def capture_hook_choice(previous: dict, record: dict) -> None:
    """Carry a later Studio swap across either a full rebuild or a fill-only replay."""
    saved = record.get("hookState")
    live = previous.get("hook") or {}
    if (saved and previous.get("rev", 0) > saved["rev"] and live.get("id") != saved["id"] and
            live.get("source") in ("pack", "library", "free") and
            hook_history.cover_key(live.get("cover")) == hook_history.cover_key(hook_history.cover_text(previous["slides"][0]))):
        fields = {k: previous["slides"][0].get(k, "") for k in ("headline", "sub", "kicker")}
        record["edits"].append({"kind": "cover", "fields": fields, "hook": copy.deepcopy(live)})


def restore_split_caption(spec: dict, record: dict) -> None:
    """Older cta commands recorded their second line as an unconditional caption edit."""
    caption = record["fill"].get("caption")
    if not isinstance(caption, dict) or not isinstance(caption.get("cta"), str):
        return
    written = caption["cta"]
    for edit in record["edits"]:
        slides = edit.get("slides")
        if edit.get("kind") != "fields" or edit.get("via") or not isinstance(slides, dict) or len(slides) != 1:
            continue
        match next(iter(slides.values())), edit.get("post"):
            case ({"type": "cta", "title": str(title), "cta": {"kind": _, "text": str(text)}, **other_fields},
                  {"captionPack": {"cta": str(tail)} as patch, **other_post}):
                if other_fields or other_post.keys() - {"ext"} or patch.keys() - {"cta", "asset"}:
                    continue
                if tail != text or written != one_line(title + "\n" + text):
                    continue
                # The saved fill proves these two slide fields were one written call. Keep any other explicit edit.
                del patch["cta"]
                edit["captionCtaIfEmpty"] = written
                live = spec.get("captionPack") or {}
                if live.get("cta") == tail and (record.get("fillState") or {}).get("captionPack", {}).get("cta") == tail:
                    live["cta"] = written


def reconcile_fill(spec: dict, record: dict, managed=()) -> None:
    """A saved Studio caption/bridge wins over the old fill; this run's incoming fill still wins after it."""
    capture_hook_choice(spec, record)
    fill = record["fill"]
    if not fill and not record.get("captionCtaGenerated"):
        return
    restore_split_caption(spec, record)
    baseline = record.get("fillState")
    if baseline is None:  # upgrade older records by reproducing their last fill result
        predicted = copy.deepcopy(spec)
        apply_fill(predicted, copy.deepcopy(fill))
        replay_edits(predicted, dict(record), managed)
        bind_all(predicted)
        baseline = fill_state(predicted)
    current = fill_state(spec)
    cap = fill.get("caption") or {}
    caption_fields = {"firstLine", "keywordLine", "body", "cta", "hashtags", "asset"}
    for key in sorted((cap.keys() | current["captionPack"].keys() | baseline["captionPack"].keys()) & caption_fields):
        if current["captionPack"].get(key) != baseline["captionPack"].get(key):
            if key in current["captionPack"]:
                cap[key] = copy.deepcopy(current["captionPack"][key])
            else:
                cap.pop(key, None)
    if cap or "caption" in fill:
        fill["caption"] = cap
    for key in ("perSlide", "alt"):
        if current["captionPack"].get(key) != baseline["captionPack"].get(key):
            if key in current["captionPack"]:
                fill[key] = copy.deepcopy(current["captionPack"][key])
            else:
                fill.pop(key, None)
    bridges = fill.get("bridges") or {}
    if isinstance(bridges, list):
        bridges = dict(zip(record["slideIds"][1:-1], bridges))
    for sid in sorted(bridges.keys() | current["bridges"].keys() | baseline["bridges"].keys()):
        if current["bridges"].get(sid) != baseline["bridges"].get(sid):
            if sid in current["bridges"]:
                bridges[sid] = current["bridges"][sid]
            else:
                bridges.pop(sid, None)
    if bridges or "bridges" in fill:
        fill["bridges"] = bridges


def give_way(saved: dict, said: dict, before: dict, sure: bool) -> None:
    """Take out of a saved edit what the fill now names otherwise than it did ``before``. A record from before 3.0 (not ``sure``) can have the edit's own value
    in its copy of the fill: there nobody can tell which came first, and the edit stays. An edit saves a list whole: of one with as many lines as before, only
    the lines that are new in the fill give way."""
    def line(was, new, old):
        if all(isinstance(v, dict) for v in (was, new, old)):
            was = {k: v for k, v in was.items() if k in new or k not in old}
            give_way(was, new, old, sure)
            return {**new, **was}
        return was if new == old or not sure and was == old else new

    for key in saved.keys() & said.keys():
        rows = was, new, old = saved[key], said[key], before.get(key, give_way)     # a value no field has
        if isinstance(was, dict) and isinstance(new, dict):
            give_way(was, new, old if isinstance(old, dict) else {}, sure)
        elif new == old or not sure and was == old:
            continue
        elif all(isinstance(v, list) for v in rows) and len(set(map(len, rows))) == 1:
            saved[key] = [line(*row) for row in zip(*rows)]
        else:
            del saved[key]


def merge_fill(record: dict, incoming: dict, stored: dict) -> None:
    """Reusing an old fill is a replay, not an instruction to undo a Studio save."""
    incoming, stored = copy.deepcopy(incoming), copy.deepcopy(stored)
    for fill in (incoming, stored):
        if isinstance(fill.get("bridges"), list):
            fill["bridges"] = dict(zip(record["slideIds"][1:-1], fill["bridges"]))
    def changed(values, old, current):
        out = {}
        for key, value in values.items():
            if key in old and value == old[key] and current.get(key) != old[key]:
                continue
            if isinstance(value, dict) and isinstance(old.get(key), dict) and isinstance(current.get(key), dict):
                out[key] = changed(value, old[key], current[key])
            elif key in ("perSlide", "alt") and all(isinstance(v, list) for v in (value, old.get(key), current.get(key))) and len(value) == len(old[key]) == len(current[key]):
                out[key] = [seen if new == was else new for new, was, seen in zip(value, old[key], current[key])]
            else:
                out[key] = value
        return out
    fresh = changed(incoming, stored, record["fill"])
    merge_fields(record["fill"], fresh)
    for sid, fields in (incoming.get("edits") or {}).items():
        for edit in record["edits"]:
            row = (edit.get("slides") or {}).get(sid) if edit.get("kind") == "fields" else None
            if isinstance(row, dict) and isinstance(fields, dict):
                give_way(row, fields, (stored.get("edits") or {}).get(sid) or {}, record.get("fillAsSaid") is True)
    for sid, fields in (fresh.get("edits") or {}).items():
        for key, value in fields.items() if isinstance(fields, dict) else ():
            if value is None:       # "take this field out" is an edit too: the next rebuild has to do it again
                record["fill"]["edits"][sid][key] = None


def migrate_record(spec: dict, record: dict, managed=()) -> None:
    record["edits"].append(legacy_edit(spec, managed))
    for finding in (spec.get("qa") or {}).get("results", []):
        if finding.get("overridden") and csreport.is_overridable(finding.get("rule", "")):
            mark = finding["overridden"]
            record["edits"].append({"kind": "keep", "rule": finding["rule"], "slide": finding.get("slide", ""),
                                    "reason": mark["reason"], "at": mark["at"]})


def bump(spec: dict, previous: dict | None = None, brand=None, directory=None) -> None:
    previous = previous if previous is not None else copy.deepcopy(spec)
    spec["rev"] = int((previous if previous is not None else spec).get("rev") or 0) + 1
    # The version a post was made in decides how its pages are drawn, so writing it again does not move it.
    made = {k: copy.deepcopy(v) for k, v in (previous.get("meta") or {}).items() if k in ("createdAt", "generator")}
    spec.setdefault("meta", {}).update({**made, "updatedAt": now(), "updatedBy": "tool"})
    spec["approvals"] = copy.deepcopy(previous.get("approvals", {}))
    spec["checkpoint"] = previous.get("checkpoint", "design")
    if spec.get("mode") == "guided" and previous.get("checkpoint") in ("angle", "script"):
        spec["checkpoint"] = "script"
    if "frozen" in previous:
        spec.setdefault("frozen", copy.deepcopy(previous["frozen"]))
    if previous.get("ext", {}).get("reviewPending"):
        spec.setdefault("ext", {})["reviewPending"] = list(previous["ext"]["reviewPending"])
    media = approval.media_digests(spec, directory) if directory is not None else None
    approval.reconcile(previous, spec, brand, media)


def reconcile_sources(spec: dict) -> None:
    """Legacy posts can use a different id for the same URL. Keep one reference and update all its links."""
    sources, by_ref, aliases, seen = [], {}, {}, set()
    for source in spec.get("sources", []):
        if source["id"] in seen:
            raise CSError("E_SCHEMA", "duplicate source id: %s" % source["id"])
        seen.add(source["id"])
        if source["kind"] != "url":
            sources.append(source)
            continue
        if not isinstance(source.get("ref"), str) or not source["ref"]:
            raise CSError("E_SCHEMA", "URL source %s needs a reference" % source["id"])
        source["ref"] = normalize_url(source["ref"])
        if source["ref"] in by_ref:
            original = by_ref[source["ref"]]
            aliases[source["id"]] = original["id"]
            original.update({k: v for k, v in source.items() if k != "id"})
        else:
            by_ref[source["ref"]] = source
            sources.append(source)
    if "sources" in spec:
        spec["sources"] = sources
    for slide in spec["slides"]:
        if "sourceIds" in slide:
            slide["sourceIds"] = list(dict.fromkeys(aliases.get(sid, sid) for sid in slide["sourceIds"]))
        num = slide.get("number") or {}
        if num.get("sourceId") in aliases:
            num["sourceId"] = aliases[num["sourceId"]]


def saved_keep_marks(spec: dict, rep: dict, record: dict) -> None:
    for edit in record["edits"]:
        if edit.get("kind") == "keep":
            for finding in rep["qa"]["results"]:
                if finding.get("overridden") and finding.get("rule") == edit["rule"] and (not edit.get("slide") or finding.get("slide") == edit["slide"]):
                    finding["overridden"] = {"reason": edit.get("reason", KEEP_REASON), "at": edit.get("at", now())}
    store_qa(spec, rep)


def schema_errors(spec: dict, legacy: bool = False) -> list:
    return [e for e in schema.validate_named("spec", spec)
            if not (legacy and e["path"] == "/slides" and e["keyword"] == "maxItems")]


def check_spec(spec: dict, brand: dict | None = None, keep=(), legacy: bool = False) -> dict:
    errors = schema_errors(spec, legacy)
    if errors:
        raise CSError("E_SCHEMA", "; ".join("%s %s" % (e["path"], e["message"]) for e in errors[:8]))
    reconcile_sources(spec)
    module = importlib.util.spec_from_file_location("_ready_script_validate", HERE / "validate.py")
    validator = importlib.util.module_from_spec(module)
    module.loader.exec_module(validator)
    results = csqa.run_text_gates(spec, brand)
    checkpoint = "script" if spec.get("mode") == "guided" and spec.get("checkpoint") in ("angle", "script") else "design"
    rep = {"errors": [], "structure": validator.structure_checks(spec, checkpoint, brand),
           "qa": {**csreport.summarize(results), "engine": csreport.ENGINE, "results": results}}
    free_errors, _ = validator.free_checks(spec)
    rep["structure"].extend(free_errors)
    clip = (spec.get("cover", {}).get("motion") or {}).get("clip")
    if clip is not None:
        if spec.get("format") == "single":
            rep["structure"].append({"path": "/cover/motion/clip",
                                     "message": "A single post cannot carry a clip cover. Choose a carousel for a video cover."})
        if not (math.isfinite(clip["in"]) and math.isfinite(clip["out"]) and 0 <= clip["in"] < clip["out"]):
            rep["structure"].append({"path": "/cover/motion/clip",
                                     "message": "The clip out point must be after its non-negative in point."})
    if keep:
        rep["notes"] = apply_keep(spec, rep, list(keep))
        results = csqa.run_text_gates(spec, brand)
        rep["qa"] = {**csreport.summarize(results), "engine": csreport.ENGINE, "results": results}
    store_qa(spec, rep)
    errors = schema_errors(spec, legacy)
    if errors:
        raise CSError("E_SCHEMA", "; ".join("%s %s" % (e["path"], e["message"]) for e in errors[:8]))
    return rep


def save_post(spec_path: Path, spec: dict, record: dict, before: bytes | None, discard: bool = False, legacy: bool = False) -> None:
    errors = schema_errors(spec, legacy)
    if errors:
        raise CSError("E_SCHEMA", "; ".join("%s %s" % (e["path"], e["message"]) for e in errors[:8]))
    current = spec_path.read_bytes() if spec_path.exists() else None
    if current != before:
        raise CSError("E_CONFLICT", "spec changed during this command; re-read it before retrying")
    record["fillState"] = fill_state(spec)
    record["designState"] = design_state(spec, managed_plates(spec_path))
    record["savedRev"] = spec["rev"]
    if (spec.get("hook") or {}).get("source") in ("pack", "library", "free"):
        record["hookState"] = {"rev": spec["rev"], "id": spec["hook"]["id"]}
    if discard:
        discard_record(spec_path, spec.get("locale"))
    # The record is the write-ahead intent. If interrupted between atomic replacements, replay recovers the edit.
    paths.write_json(record_path(spec_path), record)
    paths.write_json(spec_path, spec)


def error_status(exc: CSError) -> int:
    output("cs-error: %s: %s\n" % (exc.code, exc), sys.stderr)
    return {"E_USAGE": 64, "E_MISSING": 66, "E_INPUT": 65, "E_SCHEMA": 2, "E_CONFLICT": 75}.get(exc.code, 70)


# ---------------------------------------------------------------- fill

def wrap_once(s: str, word: str):
    if not s or not word or "==" in s or word not in s:
        return None
    return s.replace(word, "==%s==" % word, 1)


def ask_once(pack: dict, creators: bool) -> bool:
    """The caption prints `cta` right under `body`. A body that ends with the same ask gives that line up; of a creator's own caption only the very same words."""
    body, ask = pack.get("body"), pack.get("cta")
    if not (isinstance(body, str) and isinstance(ask, str)):
        return False
    before, _, line = body.rstrip().rpartition("\n")
    *kept, last = SENTENCE_END.split(line.strip())
    last, ask = cstext.skeleton(last), cstext.skeleton(ask)
    left = "\n".join(filter(None, (before.rstrip(), " ".join(kept))))
    if not (left and ask) or not (last == ask or not creators and last.startswith(ask)):
        return False
    pack["body"] = left
    return True


def apply_fill(spec: dict, fill: dict) -> list:
    if not isinstance(fill, dict):
        raise CSError("E_INPUT", "the fill must be a JSON object")
    for key, allowed in (("bridges", (dict, list)), ("emphasis", (dict,)), ("edits", (dict,)), ("caption", (dict,)),
                         ("motion", (dict,)), ("creatorCaption", (bool,)), ("perSlide", (list,)), ("alt", (list,)), ("keep", (list,)), ("teamLog", (list,))):
        if fill.get(key) is not None and not isinstance(fill[key], allowed):
            raise CSError("E_INPUT", "invalid fill.%s value" % key)
    if any(value is not None and not isinstance(value, str) for value in (fill.get("emphasis") or {}).values()):
        raise CSError("E_INPUT", "fill.emphasis values must be text")
    notes = []
    slides = spec["slides"]
    by_id = {s["id"]: s for s in slides}
    creator_caption = fill.get("creatorCaption") is True
    bridges = fill.get("bridges") or {}
    if isinstance(bridges, list):
        bridges = {s["id"]: b for s, b in zip(slides[1:-1], bridges)}
    for sid, b in bridges.items():
        if sid in by_id and isinstance(b, str) and b.strip():
            by_id[sid]["bridge"] = b.strip()
    for sid, word in (fill.get("emphasis") or {}).items():
        s = by_id.get(sid)
        if not s:
            continue
        for field in ("headline", "title", "sub", "body"):
            w = wrap_once(s.get(field), word)
            if w:
                s[field] = w
                break
        else:
            notes.append("%s: «%s» is not in its text, no emphasis added" % (sid, word))
    for sid, fields in (fill.get("edits") or {}).items():
        s = by_id.get(sid)
        if s and isinstance(fields, dict):
            for k, v in fields.items():
                if k in ("id", "n"):
                    continue
                if v is None:
                    s.pop(k, None)
                else:
                    s[k] = copy.deepcopy(v)     # a saved edit is laid over the post, never over the record's fill
    pack = dict(spec.get("captionPack") or {})
    cap = fill.get("caption") or {}
    for k in ("firstLine", "keywordLine", "body", "cta", "hashtags", "asset"):
        if k in cap:
            pack[k] = cap[k]
    for k in ("perSlide", "alt"):
        if k in fill:
            pack[k] = fill[k]
    if ask_once(pack, creator_caption):
        notes.append("caption: the body ended with the ask that `cta` says; it would have stood there twice in a row, so the body stops before it")
    if pack:
        spec["captionPack"] = pack
    if isinstance(fill.get("motion"), dict):
        spec.setdefault("cover", {})["motion"] = {**(spec.get("cover", {}).get("motion") or {}), **fill["motion"]}
    if isinstance(fill.get("teamLog"), list):
        spec.setdefault("ext", {})["teamLog"] = fill["teamLog"][:6]
    if creator_caption:
        csclaims.add_caption_words(spec)  # a caption the creator wrote is his words
    return notes


def bind_all(spec: dict) -> None:
    """A number and its Arabic noun (and a label such as «يوم» and its number) never split across lines: gate B1 wants the
    no-break space in the text itself. Idempotent, keeps ==emphasis== and line breaks."""
    for s in spec.get("slides") or []:
        for k in ("kicker", "headline", "sub", "title", "body", "bridge"):
            if isinstance(s.get(k), str):
                s[k] = cstext.bind(s[k])
        if isinstance(s.get("bullets"), list):
            s["bullets"] = [cstext.bind(b) if isinstance(b, str) else b for b in s["bullets"]]
        if isinstance(s.get("cta"), dict) and isinstance(s["cta"].get("text"), str):
            s["cta"]["text"] = cstext.bind(s["cta"]["text"])
    pack = spec.get("captionPack")
    if isinstance(pack, dict):
        for k in ("firstLine", "keywordLine", "body", "cta"):
            if isinstance(pack.get(k), str):
                pack[k] = cstext.bind(pack[k])
        for k in ("perSlide", "alt"):
            if isinstance(pack.get(k), list):
                pack[k] = [cstext.bind(x) if isinstance(x, str) else x for x in pack[k]]


def todo(spec: dict) -> list[str]:
    slides, pack = spec["slides"], spec.get("captionPack") or {}
    need = []
    missing = [s["id"] for s in slides[1:-1] if not s.get("bridge")]
    if missing:
        need.append("bridges for %s (8 words or fewer, each opens the next slide)" % ", ".join(missing))
    caption = [k for k in ("firstLine", "keywordLine", "body", "cta", "hashtags") if not pack.get(k)]
    if caption:
        need.append("caption: %s (line 1 ≤ 125 characters, 300 to 900 in all, ≤ 5 hashtags, no handle of the tool)" % ", ".join(caption))
    for k, what in (("perSlide", "perSlide: one short caption per slide (≤ 100 characters)"), ("alt", "alt: one alt text per slide, in the post's language")):
        v = pack.get(k)
        if not (isinstance(v, list) and len(v) == len(slides) and all(isinstance(x, str) and x.strip() for x in v)):
            need.append("%s, %d entries" % (what, len(slides)))
    return need


FILL_SHAPE = ('{"bridges": {"s02": "…"}, "emphasis": {"s04": "word"}, "caption": {"firstLine": "…", "keywordLine": "…", "body": "…", '
              '"cta": "…", "hashtags": ["#…"]}, "perSlide": ["…"], "alt": ["…"], "edits": {"s08": {"cta": {"kind": "question", "text": "…"}}}}')


def run_validate(spec_path: Path, brand: str | None) -> tuple[int, dict]:
    cmd = [sys.executable, str(HERE / "validate.py"), "spec", str(spec_path), "--checkpoint", "design", "--lint", "--format", "json"]
    if brand:
        cmd += ["--brand", brand]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    try:
        return res.returncode, json.loads(res.stdout)
    except ValueError:
        return 2, {"errors": [{"message": (res.stderr or res.stdout).strip()[:400]}]}


QA_RESULT_KEYS = ("gate", "rule", "sev", "slide", "el", "msg", "fix", "autofixed", "overridden", "prospect")
KEEP_REASON = "the creator kept their own words"
KEEP_CTA_RULES = ("C4.count", "C5.skeleton")  # what `spec_edit.py cta --keep` waives: the creator kept an ending with no call to action
COVER_LENGTH = ("C1.hero-words", "C1.total-words", "C1.lines")  # one decision («keep my long hook»), as in _cs.qa


def store_qa(spec: dict, rep: dict) -> None:
    """Keep the check's findings, with their override marks, in spec.qa (the Studio and the export carry them forward)."""
    qa = rep.get("qa") or {}
    results = [{k: r[k] for k in QA_RESULT_KEYS if k in r} for r in qa.get("results") or []
               if isinstance(r, dict) and r.get("gate") and r.get("sev") and r.get("msg")][:400]
    open_ = [r for r in results if not r.get("overridden")]
    spec["qa"] = {"status": "block" if any(r["sev"] == "BLOCK" for r in open_) else "fix" if any(r["sev"] == "FIX" for r in open_)
                  else "pass", "runAt": now(), "results": results}
    if re.match(r"^cs-[0-9]+\.[0-9]+\.[0-9]+$", str(qa.get("engine") or "")):
        spec["qa"]["engine"] = qa["engine"]


def recorded_keeps(record: dict, spec: dict | None = None) -> list[tuple[str, str]]:
    """Every rule the creator chose to keep, from fill.json and from the recorded edits. «زي ما هو» on a script that ends without a
    call to action (`spec_edit.py cta --keep`) is the creator's decision too: it keeps both rules that ask for one."""
    keep = keep_list(record.get("fill") or {}) + [(e["rule"], e.get("slide", "")) for e in record.get("edits") or [] if e.get("kind") == "keep"]
    if not any(s.get("cta") for s in (spec or {}).get("slides", [])) and any(e.get("kind") == "keep-cta" for e in record.get("edits") or []):
        keep += [(rule, "") for rule in KEEP_CTA_RULES if (rule, "") not in keep]
    return keep


def keep_list(fill: dict) -> list[tuple[str, str]]:
    """fill["keep"]: rule ids, gate ids or rule@sNN the creator chose to keep as written."""
    out = []
    for k in fill.get("keep") or []:
        if isinstance(k, str) and k.strip():
            rule, _, slide = k.strip().partition("@")
            out.append((rule.strip(), slide.strip()))
    return out


def apply_keep(spec: dict, rep: dict, keep: list[tuple[str, str]]) -> list[str]:
    """Mark the kept findings as the creator's override in spec.qa.results (the shape the Studio and the export read)."""
    qa = rep.get("qa") or {}
    results = [r for r in qa.get("results") or [] if isinstance(r, dict) and r.get("gate") and r.get("sev") and r.get("msg")]
    notes, at, used = [], now(), set()
    cover = {r.get("slide") for r in results for rule, slide in keep
             if rule in COVER_LENGTH and r.get("rule") in COVER_LENGTH and (not slide or r.get("slide") == slide)}
    for r in results:
        for rule, slide in keep:
            sibling = rule in COVER_LENGTH and r.get("rule") in COVER_LENGTH and r.get("slide") in cover
            if not sibling and (rule not in (r.get("rule"), r.get("gate")) or (slide and r.get("slide") != slide)):
                continue
            used.add((rule, slide))
            if r.get("overridden"):
                break
            if csreport.is_overridable(r.get("rule") or r.get("gate")):
                r["overridden"] = {"reason": KEEP_REASON, "at": at}
            else:
                notes.append("%s %s cannot be kept as written: this check must pass" % (r.get("rule"), r.get("slide", "")))
            break
    for rule, slide in keep:
        if (rule, slide) not in used:
            notes.append("keep %s%s: the check does not raise it, nothing to keep" % (rule, "@" + slide if slide else ""))
    store_qa(spec, {"qa": {**qa, "results": results}})
    return notes


def report(code: int, rep: dict, lang: str = "en") -> list[str]:
    out, kept, keepable = [], [], []
    for e in rep.get("errors") or []:
        out.append("  ERROR %s %s" % (e.get("path", ""), e.get("message", "")))
    for e in rep.get("structure") or []:
        out.append("  MISSING %s %s" % (e.get("path", ""), e.get("message", "")))
    qa = rep.get("qa") or {}
    for r in qa.get("results") or []:
        if r.get("overridden"):
            kept.append("%s %s" % (r.get("rule"), r.get("slide", "")))
            continue
        if r.get("sev") == "NOTE":
            continue
        msg = (r.get("msg") or {}).get(lang) or (r.get("msg") or {}).get("en") or ""
        out.append("  %s %s %s %s" % (r.get("sev"), r.get("slide", ""), r.get("rule"), msg))
        if r.get("sev") == "BLOCK" and csreport.is_overridable(r.get("rule") or r.get("gate")) \
                and not (r.get("rule") in COVER_LENGTH and any(k in COVER_LENGTH for k in keepable)):
            keepable.append(r.get("rule"))
    c = qa.get("counts") or {}
    out.insert(0, "check: %d BLOCK, %d FIX, %d NOTE%s" % (c.get("block", 0), c.get("fix", 0), c.get("note", 0),
                                                        "" if not (rep.get("errors") or rep.get("structure")) else ", spec incomplete"))
    if kept:
        out.append("  kept as the creator wrote it: " + ", ".join(sorted(set(k.strip() for k in kept))))
    if keepable:
        out.append('  the creator may keep their words over %s: ask once; on yes add "keep": [%s] to fill.json and run step 2 again'
                   % (", ".join(dict.fromkeys(keepable)), ", ".join('"%s"' % k for k in dict.fromkeys(keepable))))
    return out


def summary(spec: dict) -> str:
    kinds = []
    for s in spec["slides"]:
        if kinds and kinds[-1][0] == s["type"]:
            kinds[-1][1] += 1
        else:
            kinds.append([s["type"], 1])
    shape = ", ".join(k if n == 1 else "%s ×%d" % (k, n) for k, n in kinds)
    m = (spec.get("cover") or {}).get("motion") or {}
    return "%d slides (%s) · %s · %s · motion %s" % (len(spec["slides"]), shape, spec["style"]["presetId"], spec.get("architecture"), m.get("recipe"))


def main(argv=None) -> int:
    p = _Parser(description="Turn the creator's finished script into a Carousel Studio spec (step 1), then merge the parts Claude writes (step 2).")
    p.add_argument("--script", help="step 1: the creator's script, as a UTF-8 text or markdown file")
    p.add_argument("--lane", choices=("one",), help="step 1: use the one-message budget with --team-mode fast")
    p.add_argument("--team-mode", choices=("guided", "fast"), help="step 1: team-written copy; keep guided script approval pending (default: ready-script, or inherit the existing team mode)")
    p.add_argument("--out", help="step 1: the post folder; spec.json is written there")
    p.add_argument("--spec", help="step 2: the spec.json written by step 1")
    p.add_argument("--fill", help="step 2: a JSON file with bridges, caption, perSlide, alt and optional emphasis / edits / motion")
    p.add_argument("--brand", help="brand.json (locale, digits, preset; also used by the check)")
    p.add_argument("--style", help="preset id, e.g. notebook or notebook@1.0 (default: the look the brand keeps, then its preset, else creator)")
    p.add_argument("--architecture", choices=ARCHITECTURES, help="the post's shape (default: guessed: steps, myth-fact, listicle or story)")
    p.add_argument("--intent", choices=("reach", "save", "send", "sell"), help="what the post is for (default: what it has, else save)")
    p.add_argument("--awareness", choices=("unaware", "problem", "solution", "product"), help="what its readers know (default: what it has, else problem)")
    p.add_argument("--dialect", help="override the brand's dialect (eg, gulf, levant, msa-white, en)")
    p.add_argument("--id", help="post id (default: the folder name when it looks like post-YYYYMMDD-NNNN)")
    p.add_argument("--no-split2", action="store_true", help="keep a long slide 2 as written")
    p.add_argument("--no-split", action="store_true", help="keep every slide as written: no split of slide 2 or of a slide too long to hold")
    p.add_argument("--attest-numbers", action="store_true", help="only after the creator confirms: attest their currently unsourced figures")
    p.add_argument("--expect-rev", type=int, help="refuse a stale writer (exit 75)")
    p.add_argument("--discard-edits", action="store_true", help="back up spec.edits.json as spec.edits.json.bak and start a new record")
    p.add_argument("--format", choices=("text", "json"), default="text")
    a = p.parse_args(argv)
    aim = {k for k in ("intent", "awareness", "architecture") if getattr(a, k)} | ({"contentType"} if a.architecture else set())      # named now, so not the old one
    a.intent, a.awareness = a.intent or "save", a.awareness or "problem"
    if a.lane and (not a.script or a.team_mode != "fast"):
        p.error("--lane one requires --script and --team-mode fast")
    if not ((a.script and a.out and not a.spec) or (a.spec and a.fill and not a.script)):
        p.error("use --script FILE --out DIR (step 1) or --spec FILE --fill FILE (step 2)")
    spec_path = (Path(a.out) / "spec.json" if a.script else Path(a.spec)).resolve()
    try:
        if a.script:
            paths.confine(a.out, Path(a.script).resolve().parent, "--out")  # the post folder is the script's folder (or inside it)
        paths.refuse_foreign_link(Path(a.out) / "spec.json" if a.script else Path(a.spec), "the spec")
        brand = read_json(Path(a.brand)) if a.brand else {}
        if not isinstance(brand, dict):
            raise CSError("E_INPUT", "the brand must be a JSON object")
        with post_lock(spec_path):
            budget_file = spec_path.with_name("team-budget.json")
            lane = read_json(budget_file).get("lane") if budget_file.exists() else a.lane
            if a.lane and lane != a.lane:
                raise CSError("E_CONFLICT", "This post already has a different lane. Record a creator decision with team_budget.py change-lane first.")
            before = spec_path.read_bytes() if spec_path.exists() else None
            previous = read_json(spec_path) if before is not None else None
            if previous is not None:
                errors = schema_errors(previous, legacy=True)
                if errors:
                    raise CSError("E_SCHEMA", "; ".join("%s %s" % (e["path"], e["message"]) for e in errors[:8]))
            if a.expect_rev is not None and (previous or {}).get("rev") != a.expect_rev:
                raise CSError("E_CONFLICT", "expected rev %s, found %s" % (a.expect_rev, (previous or {}).get("rev")))
            notes = []
            if a.script:
                try:
                    raw = Path(a.script).read_text(encoding="utf-8")
                except FileNotFoundError as exc:
                    raise CSError("E_MISSING", "input file missing: %s" % a.script) from exc
                except UnicodeError as exc:
                    raise CSError("E_INPUT", "the script must be UTF-8") from exc
                if not a.team_mode and previous and (previous.get("mode") == "guided" or (previous.get("ext") or {}).get("source") == "team-script"):
                    a.team_mode = previous["mode"]
                # The cover is split into headline and sub only the first time a script is imported: a rebuild keeps the shape the post has,
                # because a changed cover would clear the script approval of a post that was fine.
                # In one, a deliberate headline break belongs to the hero. The creator-script importer still splits two beats.
                a.first_import = not a.lane and previous is None and not record_path(spec_path).exists()
                a.own_lines = a.discard_edits or own_lines(spec_path) or previous is None and not record_path(spec_path).exists()
                if lane == "one":
                    a.lane = lane   # a post written again keeps the lane it was made in
                look = ((previous or {}).get("style") or {}).get("presetId") or ""
                a.post_style = None if look.startswith("identity@") else look or None   # a creator's own look is compiled again after the words
                spec, notes = make_spec(a, raw, brand)
                drawn = copy.deepcopy(spec["slides"][0].get("visual"))
                if previous is not None and previous.get("slides") and spec.get("slides"):
                    # The same words keep the shape the post already has (a rebuild never re-splits an old cover, nor joins a split one).
                    old, new = previous["slides"][0], spec["slides"][0]
                    flat = lambda c: one_line((c.get("headline") or "") + " " + (c.get("sub") or ""))
                    if flat(old) == flat(new) and old.get("type") == new.get("type"):
                        for key in ("headline", "sub"):
                            if old.get(key) is None:
                                new.pop(key, None)
                            else:
                                new[key] = old[key]
                        # Its cover also keeps moving the way it does: the look it wears now could pick another motion for these words.
                        kind = lambda s: ((s.get("ext") or {}).get("standing") or {}).get("coverKind")
                        moving = (previous.get("cover") or {}).get("motion")
                        if moving and not a.style and not a.discard_edits and kind(previous) == kind(spec):
                            spec["cover"]["motion"] = copy.deepcopy(moving)
                            notes = [n for n in notes if not n.startswith("motion: ")]
                if previous is None:
                    spec.setdefault("ext", {})["lighterTeam"] = {"v": 1}   # a post made by the 2.0 team is expected to carry a budget record
                elif (previous.get("ext") or {}).get("lighterTeam"):
                    spec.setdefault("ext", {})["lighterTeam"] = copy.deepcopy(previous["ext"]["lighterTeam"])
            else:
                if previous is None:
                    raise CSError("E_MISSING", "input file missing: %s" % spec_path)
                spec = copy.deepcopy(previous)
            record = new_record(spec) if a.discard_edits else read_record(spec_path, spec)
            stored_fill = copy.deepcopy(record["fill"])
            managed = managed_plates(spec_path)
            if previous and not a.discard_edits and not record_path(spec_path).exists():
                migrate_record(previous, record, managed)
                notes.append("existing sources, caption pack, cover and picture assets saved in spec.edits.json")
            elif previous and not a.discard_edits:
                reconcile_fill(previous, record, managed)
                if a.script:
                    capture_design(previous, spec, record, bool(a.style), managed)
            if a.script:
                record["coverArt"] = drawn
                record.update({"ownLines": True} if a.own_lines else {})
            if a.fill:
                fill = read_json(Path(a.fill))
                if not isinstance(fill, dict):
                    raise CSError("E_INPUT", "the fill file must be a JSON object: " + FILL_SHAPE)
                merge_fill(record, fill, stored_fill)
            elif previous and not a.discard_edits and not record_path(spec_path).exists() and (spec_path.parent / "fill.json").exists():
                record["fill"] = read_json(spec_path.parent / "fill.json")
            if a.script and a.team_mode and previous and previous.get("hook"):
                spec["hook"] = copy.deepcopy(previous["hook"])
            if record["fill"]:
                notes.extend(apply_fill(spec, record["fill"]))
            notes.extend(replay_edits(spec, record, managed))
            carry_pictures(previous, spec, managed)
            if a.script and a.team_mode:
                if previous:
                    for field in ("brief", "angle", "intent", "awareness", "contentType", "architecture", "approvals"):
                        if field in previous and field not in aim:
                            spec[field] = copy.deepcopy(previous[field])
                spec["ext"]["source"] = "team-script"
            if a.attest_numbers:
                edit = attestation_edit(spec)
                if edit["slides"]:
                    record["edits"].append(edit)
                    notes.extend(apply_edit(spec, edit))
            bind_all(spec)
            if previous:
                bump(spec, previous, brand or None, spec_path.parent)
            # Whatever the tools wrote after the creator's own words is the team's; a decision already taken on a claim stays.
            if previous is not None and "claims" not in previous:
                csclaims.seed(previous)  # a post made before the claims record: its words were already there
            csclaims.refresh(spec, "team", previous)
            csclaims.carry_review(spec, previous)
            if (previous or {}).get("ext", {}).get("claimsPresented") is not None:
                spec.setdefault("ext", {})["claimsPresented"] = previous["ext"]["claimsPresented"]
            keep = recorded_keeps(record, spec)
            try:
                rep = check_spec(spec, brand, keep, legacy=bool(previous and len(previous["slides"]) > max_slides()))
            except CSError as exc:
                if exc.code == "E_SCHEMA" and len(spec["slides"]) > max_slides():
                    advice = [n for n in notes if n.startswith("merge candidate:")][:3]
                    raise CSError("E_SCHEMA", str(exc) + "; " + "; ".join(advice)) from exc
                raise
            saved_keep_marks(spec, rep, record)
            save_post(spec_path, spec, record, before, discard=a.discard_edits,
                      legacy=bool(previous and len(previous["slides"]) > max_slides()))
            if (spec.get("ext") or {}).get("lighterTeam") and not budget_file.exists():
                # The post's budget record starts with the post (lane from the way it was made); team_budget.py fills it in.
                paths.write_json(budget_file, {"schemaVersion": 1, "lane": a.lane or a.team_mode or "ready", "agents": True, "dispatches": [], "rounds": []})
        if previous is None:
            usage.step("post", lane=a.lane or a.team_mode or "ready")
    except CSError as exc:
        return error_status(exc)
    except OSError as exc:
        output("cs-error: E_WRITE: %s\n" % exc, sys.stderr)
        return 73
    need, lines = todo(spec), []
    lines.append("%s: rev %d · %s" % (spec_path.as_posix(), spec["rev"], summary(spec)))
    lines += ["note: " + n for n in notes]
    lines += ["note: " + n for n in rep.get("notes", [])]
    status = rep["qa"]["exitCode"]
    if need:
        lines.append("to fill (write fill.json, then run step 2 with --spec and --fill):")
        lines += ["  - " + n for n in need]
        lines.append("  shape: " + FILL_SHAPE)
        status = max(status, 1)
    if rep["structure"]:
        status = 2
    lines += report(status, rep, "en")
    if a.format == "json":
        output_json({"spec": spec_path.as_posix(), "rev": spec["rev"], "summary": summary(spec), "notes": notes, "toFill": need,
                     "qa": rep["qa"], "exit": status})
    else:
        output("\n".join(lines) + "\n")
    return status


if __name__ == "__main__":
    sys.exit(usage.run(main))
