#!/usr/bin/env python3
"""The team's budget for one post: what a lane may spend, and how much this post has spent.

The ceilings are data (data/lane-budget.json): dispatches (Agent calls, resumes included) and rounds per lane. The director runs
`dispatch` before every Agent call and `round` before every pass. At a ceiling the command refuses, and the director stops adding
work, ships what passes and says in one line what was left out. The record is `<post>/team-budget.json`.

Usage:
    python team_budget.py --post POST_DIR --lane one|ready|fast|guided|redesign dispatch ROLE [--resume]
    python team_budget.py --post POST_DIR --lane L round NAME
    python team_budget.py --post POST_DIR --lane NEW change-lane --creator-words "the creator's exact decision"
    python team_budget.py --post POST_DIR --lane L clock start|wait|resume|deliver
    python team_budget.py --post POST_DIR --lane L status
    python team_budget.py --post POST_DIR --lane L report [--dialect eg] [--left TEXT --why TEXT]

Exit codes: 0 allowed (or printed); 3 refused: at a ceiling or over a per-round limit; 64 usage; 65 bad record; 75 the post is busy.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _cs import usage  # noqa: E402  first: it also sees a failure to load the rest
from _cs import CSError, paths  # noqa: E402

paths.ensure_utf8_stdio()

BUDGET = Path(__file__).resolve().parents[1] / "data" / "lane-budget.json"
SKILLS = Path(__file__).resolve().parents[2]
DIALECTS = ("eg", "gulf", "levant", "msa-white", "en")
RECORD = "team-budget.json"
EXIT_REFUSED = 3
ROLES = ("cs-creative-director", "cs-strategist", "cs-copywriter", "cs-arabic-editor", "cs-art-director", "cs-motion-designer",
         "cs-visual-artist", "cs-audience-panel", "cs-qa-producer")   # the nine agents of team/charter.md; a typo must not skip a per-round rule

CREATOR_ID = "{#creator}"
CREATOR_HEADING = "## كلام المبدع " + CREATOR_ID


def read_notes(board_text):
    """The entries of the board's creator section: [{"at", "text"}], the words exactly as saved, oldest first."""
    notes, inside, current = [], False, None
    for line in board_text.replace("\r\n", "\n").split("\n"):
        if line.startswith("## "):
            inside, current = CREATOR_ID in line, None
            continue
        if not inside:
            continue
        entry = re.match(r"^- \[([^\]]+)\] (.*)$", line)
        if entry:
            current = {"at": entry.group(1), "text": entry.group(2)}
            notes.append(current)
        elif current is not None and line.startswith("  "):
            current["text"] += "\n" + line[2:]
    return notes


def post_notes(post: Path) -> list:
    board = post / "board.md"
    return read_notes(board.read_text(encoding="utf-8-sig")) if board.exists() else []


def block(post: Path, budget: dict, lane: str, record: dict, dialect: str = "eg") -> str:
    """What every dispatch brief starts with: the creator's words so far, newest first and word for word, and the lane's budget line."""
    notes = post_notes(post)
    lines = ["Creator notes (verbatim, newest first):" if dialect == "en" else "كلام المبدع لحد دلوقتي (حرفيًا، الأحدث أول):"]
    lines += ["%d. %s" % (i, n["text"]) for i, n in enumerate(reversed(notes), 1)] if notes else ["None" if dialect == "en" else "مفيش"]
    lines.append(used_line(budget, lane, record, dialect))
    return "\n".join(lines)


def editor_files(post: Path, locale: dict) -> str:
    """What the Arabic editor's pass runs and reads. A fresh agent knows no folder of the plugin, and without these it judges by eye."""
    proof, said = SKILLS / "arabic-proofread", locale.get("dialect")
    files = [("Post folder", post), ("Proofread scripts", proof / "scripts"), ("Spelling rules", proof / "data" / "rules" / "ortho.json"),
             ("Copy rules", proof / "data" / "rules" / "copy.json"),
             ("Dialect file", SKILLS / "carousel-create" / "references" / "dialects" / ((said if said in DIALECTS else "eg") + ".md"))]
    return "".join("\n%s: %s" % (name, file.as_posix()) for name, file in files)


def load_budget() -> dict:
    return json.loads(BUDGET.read_text(encoding="utf-8"))


def record_path(post: Path) -> Path:
    return post / RECORD


def read_record(post: Path, lane: str) -> dict:
    path = record_path(post)
    if not path.exists():
        return {"schemaVersion": 1, "lane": lane, "dispatches": [], "rounds": []}
    try:
        record = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        raise CSError("E_INPUT", "cannot read %s: %s" % (path, exc)) from exc
    if (not isinstance(record, dict) or not isinstance(record.get("lane"), str)
            or not isinstance(record.get("dispatches"), list) or not isinstance(record.get("rounds"), list)):
        raise CSError("E_INPUT", "%s is not a team budget record" % path)
    return record


def ceilings(budget: dict, lane: str) -> dict:
    if lane not in budget["lanes"]:
        raise CSError("E_USAGE", "unknown lane %r; lanes: %s" % (lane, ", ".join(budget["lanes"])))
    return budget["lanes"][lane]


def counts(record: dict) -> tuple[int, int]:
    return len(record["dispatches"]), len(record["rounds"])


def current_round(record: dict) -> int:
    return len(record["rounds"])


def check_dispatch(budget: dict, lane: str, record: dict, role: str, resume: bool) -> str | None:
    """None when the dispatch may go, else the reason it may not (one line)."""
    cap = ceilings(budget, lane)["dispatches"]
    used, _ = counts(record)
    reserve = ceilings(budget, lane).get("reserve", budget["reserve"])
    if used >= cap:
        return "the %s lane is at its ceiling of %d dispatches" % (lane, cap)
    if role not in reserve:
        spent_outside = sum(1 for d in record["dispatches"] if d["role"] not in reserve)
        if spent_outside >= cap - len(reserve):
            return "the last %d dispatches of the %s lane are kept for QA and the reviewer" % (len(reserve), lane)
    rnd = current_round(record)
    in_round = [d for d in record["dispatches"] if d.get("round") == rnd and d["role"] == role]
    allowed_resume = budget.get("resumePerRound", {}).get(role, 0)
    if resume:
        if not any(not d.get("resume") for d in in_round):
            return "%s has no pass in this round to resume" % role
        if sum(1 for d in in_round if d.get("resume")) >= allowed_resume:
            return "%s has no resume left in this round" % role
        return None
    limit = budget.get("perRound", {}).get(role)
    if limit is not None and sum(1 for d in in_round if not d.get("resume")) >= limit:
        return "%s runs once per round; this round already has its pass" % role
    return None


def stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def local_now() -> datetime:
    return datetime.now().astimezone().replace(microsecond=0)


def clock_at(clock: dict, now: datetime, action: str | None = None) -> dict:
    """Snapshot the local clock. Count an active wait once, including when reading a live report."""
    if action == "start":
        if clock:
            raise CSError("E_USAGE", "the clock already started; use clock resume after a wait")
        clock = {"startedAt": now.isoformat(), "waitingSeconds": 0}
    if not clock:
        raise CSError("E_USAGE", "run clock start first")
    if clock.get("deliveredAt"):
        if action:
            raise CSError("E_USAGE", "already delivered; read the final time with report")
        return clock
    paused = clock.get("waitingSince")
    if action == "wait" and paused:
        raise CSError("E_USAGE", "already waiting; run clock resume when the creator replies")
    if action == "resume" and not paused:
        raise CSError("E_USAGE", "clock is running; use clock wait before pausing for a reply")
    try:
        total = int((now - datetime.fromisoformat(clock["startedAt"])).total_seconds())
        interval = int((now - datetime.fromisoformat(paused)).total_seconds()) if paused else 0
        waiting = clock["waitingSeconds"] + interval
        if interval < 0 or waiting < 0 or total < waiting or total < clock.get("totalSeconds", 0):
            raise ValueError("clock moved backwards")
    except (KeyError, ValueError, TypeError) as exc:
        raise CSError("E_INPUT", "check the clock timestamps in team-budget.json: %s" % exc) from exc
    result = dict(clock, totalSeconds=total, waitingSeconds=waiting, workingSeconds=total - waiting)
    if action == "wait":
        result["waitingSince"] = now.isoformat()
    if action in ("resume", "deliver"):
        result.pop("waitingSince", None)
    if action == "deliver":
        result["deliveredAt"] = now.isoformat()
    return result


def used_line(budget: dict, lane: str, record: dict, dialect: str) -> str:
    cap = ceilings(budget, lane)
    used, rounds = counts(record)
    templates = budget["lines"]["used"]
    return templates.get(dialect, templates["eg"]).format(d=used, D=cap["dispatches"], r=rounds, R=cap["rounds"])


def over_ceiling(budget: dict, lane: str, record: dict) -> list[str]:
    cap = ceilings(budget, lane)
    used, rounds = counts(record)
    problems = []
    if used > cap["dispatches"]:
        problems.append("%d dispatches against a ceiling of %d" % (used, cap["dispatches"]))
    if rounds > cap["rounds"]:
        problems.append("%d rounds against a ceiling of %d" % (rounds, cap["rounds"]))
    return problems


def change_lane(budget, record, destination, words):
    """Record the creator's explicit decision at the current totals. An ordinary board note cannot change a ceiling."""
    current = record["lane"]
    if not words.strip():
        raise CSError("E_USAGE", "change-lane needs the creator's own words choosing the new lane")
    decisions = record.get("laneChanges", [])
    if not isinstance(decisions, list) or not all(isinstance(d, dict) and isinstance(d.get("creatorWords"), str) for d in decisions):
        raise CSError("E_INPUT", "the budget record has an unreadable lane decision")
    if any(d["creatorWords"].strip() == words.strip() and d.get("to") != destination for d in decisions):
        return "those words chose a different lane; record the creator's decision for this destination"
    if current == destination:
        return None
    for lane in (current, destination):
        problems = over_ceiling(budget, lane, record)
        if problems:
            return "the recorded work exceeds the %s lane: %s" % (lane, ", ".join(problems))
    used, rounds = counts(record)
    record.setdefault("laneChanges", []).append({"from": current, "to": destination, "at": stamp(), "creatorWords": words,
                                                "dispatches": used, "rounds": rounds})
    record["lane"] = destination
    return None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="team_budget.py", description=__doc__.split("\n\n")[0],
                                 epilog='Record the creator\'s lane change with: team_budget.py --post DIR --lane NEW change-lane --creator-words "their exact words".')
    ap.add_argument("--post", required=True, help="the post folder (the one with spec.json)")
    ap.add_argument("--lane", required=True, help="one, ready, fast, guided or redesign")
    ap.add_argument("--format", choices=("text", "json"), default="text")
    sub = ap.add_subparsers(dest="command", required=True)
    d = sub.add_parser("dispatch", help="record one Agent call, or refuse it at a ceiling")
    d.add_argument("role")
    d.add_argument("--resume", action="store_true", help="a re-check by the same reviewer after REVISE (counts as a dispatch)")
    d.add_argument("--about", metavar="KEY", help="what the call is about; the same role with the same KEY again is the same call and is not counted twice")
    r = sub.add_parser("round", help="open the next round, or refuse at the ceiling")
    r.add_argument("name")
    timer = sub.add_parser("clock", help="measure working time locally, excluding waits for the creator")
    timer.add_argument("action", choices=("start", "wait", "resume", "deliver"))
    sub.add_parser("status", help="print what has been used")
    i = sub.add_parser("init", help="start the post's budget record (a post made by 2.0 is expected to have one)")
    i.add_argument("--no-agents", action="store_true", help="the Agent tool is not available: the roles are played as role passes")
    change = sub.add_parser("change-lane", help="record the creator's explicit change to --lane; all previous work counts")
    change.add_argument("--creator-words", required=True, help="the creator's words choosing this destination, quoted exactly")
    b = sub.add_parser("brief", help="print the block every dispatch brief starts with (the creator's words, the budget line)")
    b.add_argument("--dialect", choices=DIALECTS)
    rep = sub.add_parser("report", help="the one line for the creator-facing report")
    rep.add_argument("--dialect", choices=DIALECTS)
    rep.add_argument("--left", help="what was left out because a ceiling was reached")
    rep.add_argument("--why", help="why shipping what passes was the right call")
    try:
        args = ap.parse_args(argv)
    except SystemExit as exc:
        return 64 if exc.code else 0
    post = Path(args.post).resolve()
    try:
        budget = load_budget()
        ceilings(budget, args.lane)
        spec = post / "spec.json"
        paths.refuse_foreign_link(record_path(post), "the budget record")
        paths.refuse_foreign_link(spec, "the spec")
        if args.command == "dispatch" and args.role not in ROLES:
            sys.stderr.write("cs-error: E_USAGE: %r is not one of the team's roles: %s\n" % (args.role, ", ".join(ROLES)))
            return 64
        dialect, locale = getattr(args, "dialect", None), {}
        if not dialect and args.command in ("dispatch", "report", "brief"):
            try:
                locale = paths.read_json(spec).get("locale") or {}
            except (OSError, ValueError, AttributeError):
                locale = {}
            dialect = locale.get("uiDialect") or locale.get("dialect") or "eg"
        shown = ""
        if args.command in ("dispatch", "round", "init", "change-lane", "clock"):
            with paths.post_lock(spec, wait=3.0):
                if args.command == "change-lane" and not record_path(post).exists():
                    return refuse("record the post's first lane with init before changing it", stop=False)
                record = read_record(post, args.lane)
                previous_lane = record["lane"]
                if args.command == "change-lane":
                    why = change_lane(budget, record, args.lane, args.creator_words)
                    if why:
                        return refuse(why, stop=False)
                elif record["lane"] != args.lane:
                    return refuse("this post uses --lane %s. To record a new decision, use --lane NEW change-lane --creator-words \"...\"" % record["lane"], stop=False)
                elif args.command == "clock":
                    record["clock"] = clock_at(record.get("clock", {}), local_now(), args.action)
                elif args.command == "init":
                    record["agents"] = not args.no_agents
                elif args.command == "dispatch":
                    same = args.about and any(d.get("role") == args.role and d.get("about") == args.about for d in record["dispatches"])
                    why = None if same else check_dispatch(budget, args.lane, record, args.role, args.resume)
                    if why:
                        if (args.role == "cs-creative-director" and not args.resume
                                and check_dispatch(budget, args.lane, record, args.role, True) is None):
                            return refuse("Use --resume for a same-round re-check by %s after REVISE" % args.role, stop=False)
                        return refuse(why)
                    if not same:
                        record["dispatches"].append({"role": args.role, "round": current_round(record), "resume": bool(args.resume), "at": stamp(),
                                                     "carried": len(post_notes(post)), **({"about": args.about} if args.about else {})})
                    shown = block(post, budget, args.lane, record, dialect) + (editor_files(post, locale) if args.role == "cs-arabic-editor" else "")
                else:
                    if len(record["rounds"]) >= ceilings(budget, args.lane)["rounds"]:
                        return refuse("the %s lane is at its ceiling of %d rounds" % (args.lane, ceilings(budget, args.lane)["rounds"]))
                    record["rounds"].append({"name": args.name, "at": stamp()})
                if args.command != "change-lane" or previous_lane != record["lane"]:
                    paths.write_json(record_path(post), record)
        else:
            record = read_record(post, args.lane)
        lane = record["lane"]
        if args.command == "brief":
            print(block(post, budget, lane, record, dialect))
            return 0
        cap = ceilings(budget, lane)
        used, rounds = counts(record)
        out = {"lane": lane, "dispatches": used, "dispatchCeiling": cap["dispatches"], "rounds": rounds, "roundCeiling": cap["rounds"],
               "atCeiling": used >= cap["dispatches"] or rounds >= cap["rounds"]}
        if record.get("clock"):
            out["clock"] = clock_at(record["clock"], local_now())
        if args.command == "report":
            lines = [used_line(budget, lane, record, dialect)]
            if args.left and args.why:
                stopped = budget["lines"]["stopped"]
                lines.append(stopped.get(dialect, stopped["eg"]).format(left=args.left, why=args.why))
            out["lines"] = lines
        if args.format == "json":
            print(json.dumps(out, ensure_ascii=False))
        elif args.command == "report":
            print("\n".join(out["lines"]))
            if "clock" in out:
                print("Local timing: %.1f working minutes" % (out["clock"]["workingSeconds"] / 60))
        else:
            print("dispatches %d of %d · rounds %d of %d%s" % (used, cap["dispatches"], rounds, cap["rounds"], " · at a ceiling" if out["atCeiling"] else ""))
            if shown:
                print("--- paste this at the top of the brief ---" + chr(10) + shown)
        return 0
    except CSError as exc:
        sys.stderr.write("cs-error: %s: %s\n" % (exc.code, exc))
        return 75 if exc.code == "E_CONFLICT" else 65 if exc.code == "E_INPUT" else 64
    except OSError as exc:
        sys.stderr.write("cs-error: E_WRITE: %s\n" % exc)
        return 73


def refuse(why: str, *, stop=True) -> int:
    message = "REFUSED: %s." % why
    if stop:
        message += " Stop adding work: ship what passes and tell the creator, in one line, what was left out and why (`report --left … --why …`)."
    print(message)
    return EXIT_REFUSED


if __name__ == "__main__":
    sys.exit(usage.run(main))
