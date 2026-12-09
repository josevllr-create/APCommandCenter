#!/usr/bin/env python3
"""Deterministic house-style checker for AP Capstone teaching materials.

Checks plain text, Markdown, HTML and CSV for:
  dash        em dashes and en dashes
  quotes      curly quotes and apostrophes (house style is straight quotes)
  emoji       emoji and pictographs
  abbrev      course abbreviations that should be written out in full
  forbidden   personal forbidden terms from the private settings file
  weekday     a weekday that does not match its date ("Monday, Dec 8, 2026")

Also checks document titles against "[Document] - [YYYY-MM-DD] - [Author]".

Usage:
  studio_lint.py FILE [FILE ...] [--json] [--rules dash,emoji]
  studio_lint.py --title "Unit 3 Exit Tickets - 2026-12-08 - Smith J"

Opt-outs inside a file:
  a line containing "studio-lint: off" ... "studio-lint: on" skips that range
  a line containing "studio-lint-disable: abbrev,quotes" turns rules off for the file
  text inside Markdown code fences and inline backticks is never checked

Exit status: 0 clean, 1 findings, 2 usage error.
"""
from __future__ import annotations

import argparse
import calendar
import datetime as dt
import json
import os
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULTS = HERE / "house_style.json"
ALL_RULES = ("dash", "quotes", "emoji", "abbrev", "forbidden", "weekday")

EMOJI_RE = re.compile(
    "[\U0001F300-\U0001FAFF\U0001F000-\U0001F2FF☀-➿⬀-⯿️]"
)
DASHES = {"—": "em dash", "–": "en dash"}
CURLY = {"‘": "'", "’": "'", "“": '"', "”": '"'}

WEEKDAYS = {d.lower(): i for i, d in enumerate(calendar.day_name)}
WEEKDAYS.update({d.lower(): i for i, d in enumerate(calendar.day_abbr)})
WEEKDAYS.update({"tues": 1, "weds": 2, "thur": 3, "thurs": 3})
MONTHS = {m.lower(): i for i, m in enumerate(calendar.month_name) if m}
MONTHS.update({m.lower(): i for i, m in enumerate(calendar.month_abbr) if m})
MONTHS["sept"] = 9
_wd = "|".join(sorted(WEEKDAYS, key=len, reverse=True))
_mo = "|".join(sorted(MONTHS, key=len, reverse=True))
DATE_RE = re.compile(
    rf"\b(?P<wd>{_wd})\.?,?\s+(?P<mo>{_mo})\.?\s+(?P<day>\d{{1,2}})(?:st|nd|rd|th)?"
    rf"(?:,?\s+(?P<yr>\d{{4}}))?\b",
    re.IGNORECASE,
)
ISO_DATE_RE = re.compile(
    rf"\b(?P<wd>{_wd})\.?,?\s+(?P<yr>\d{{4}})-(?P<mo>\d{{2}})-(?P<day>\d{{2}})\b",
    re.IGNORECASE,
)
TITLE_RE = re.compile(r"^(?P<doc>.+?) - (?P<date>\d{4}-\d{2}-\d{2}) - (?P<author>.+)$")


@dataclass
class Finding:
    path: str
    line: int
    col: int
    rule: str
    message: str
    excerpt: str


def private_settings_path() -> Path:
    env = os.environ.get("CAPSTONE_STUDIO_PRIVATE")
    if env:
        return Path(env).expanduser()
    return Path("~/.config/capstone-studio/private.json").expanduser()


def load_settings() -> dict:
    settings = json.loads(DEFAULTS.read_text(encoding="utf-8"))
    private = private_settings_path()
    if private.is_file():
        extra = json.loads(private.read_text(encoding="utf-8"))
        for key, value in extra.items():
            if key == "abbreviations":
                settings["abbreviations"].update(value)
            elif key in ("forbidden_terms", "title_banned_prefixes"):
                settings[key] = list(settings.get(key) or []) + list(value)
            else:
                settings[key] = value
    return settings


def school_year_for(month: int, settings: dict, today: dt.date | None = None) -> int:
    """Year a month/day without a year falls in, using the August-to-July school year."""
    today = today or dt.date.today()
    start = settings.get("school_year_start")
    if not start:
        start = today.year if today.month >= 8 else today.year - 1
    return int(start) if month >= 8 else int(start) + 1


def mask_code(lines: list[str]) -> list[str]:
    """Blank out fenced code blocks and inline code so they are not checked."""
    out, fenced = [], False
    for line in lines:
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
            out.append("")
            continue
        if fenced:
            out.append("")
            continue
        out.append(re.sub(r"`[^`]*`", lambda m: " " * len(m.group(0)), line))
    return out


def abbrev_pattern(abbr: str) -> re.Pattern:
    left = r"(?<![\w/.])" if abbr[0].isalnum() else ""
    right = r"(?![\w/])" if abbr[-1].isalnum() or abbr[-1] == "/" else ""
    flags = 0 if abbr.isupper() or any(c.isdigit() for c in abbr) else re.IGNORECASE
    return re.compile(left + re.escape(abbr) + right, flags)


def check_text(text: str, path: str, settings: dict, rules: set[str],
               today: dt.date | None = None) -> list[Finding]:
    raw_lines = text.splitlines()
    for line in raw_lines:
        m = re.search(r"studio-lint-disable:\s*([\w, ]+)", line)
        if m:
            rules = rules - {r.strip() for r in m.group(1).split(",")}
    lines = mask_code(raw_lines)
    findings: list[Finding] = []
    abbrevs = [(a, full, abbrev_pattern(a)) for a, full in settings["abbreviations"].items()]
    forbidden = settings.get("forbidden_terms") or []
    skipping = False

    def add(n, col, rule, msg, line):
        start = max(col - 20, 0)
        findings.append(Finding(path, n, col + 1, rule, msg, line[start:col + 30].strip()))

    for n, line in enumerate(lines, start=1):
        if "studio-lint: off" in raw_lines[n - 1]:
            skipping = True
            continue
        if "studio-lint: on" in raw_lines[n - 1]:
            skipping = False
            continue
        if skipping or "studio-lint-disable" in raw_lines[n - 1]:
            continue
        if "dash" in rules:
            for ch, name in DASHES.items():
                for m in re.finditer(ch, line):
                    add(n, m.start(), "dash", f"{name}: rewrite with a comma, colon, period or the word 'to'", line)
        if "quotes" in rules:
            for m in re.finditer("[" + "".join(CURLY) + "]", line):
                add(n, m.start(), "quotes", f"curly quote: use {CURLY[m.group(0)]}", line)
        if "emoji" in rules:
            for m in EMOJI_RE.finditer(line):
                add(n, m.start(), "emoji", "emoji: remove it", line)
        if "abbrev" in rules:
            for abbr, full, pat in abbrevs:
                for m in pat.finditer(line):
                    add(n, m.start(), "abbrev", f"'{abbr}': write '{full}'", line)
        if "forbidden" in rules:
            for item in forbidden:
                term = item["term"] if isinstance(item, dict) else item
                allowed = item.get("allowed_in", []) if isinstance(item, dict) else []
                reason = item.get("reason", "forbidden term") if isinstance(item, dict) else "forbidden term"
                for m in re.finditer(re.escape(term), line, re.IGNORECASE):
                    if any(_inside(line, m.start(), m.end(), ctx) for ctx in allowed):
                        continue
                    add(n, m.start(), "forbidden", f"{reason}", line)
        if "weekday" in rules:
            for m in list(DATE_RE.finditer(line)) + list(ISO_DATE_RE.finditer(line)):
                msg = _weekday_problem(m, settings, today)
                if msg:
                    add(n, m.start(), "weekday", msg, line)
    return findings


def _inside(line: str, start: int, end: int, context: str) -> bool:
    for c in re.finditer(re.escape(context), line, re.IGNORECASE):
        if c.start() <= start and end <= c.end():
            return True
    return False


def _weekday_problem(m: re.Match, settings: dict, today: dt.date | None) -> str | None:
    wd = WEEKDAYS[m.group("wd").lower()]
    mo_raw = m.group("mo")
    month = int(mo_raw) if mo_raw.isdigit() else MONTHS[mo_raw.lower()]
    day = int(m.group("day"))
    year = int(m.group("yr")) if m.group("yr") else school_year_for(month, settings, today)
    try:
        real = dt.date(year, month, day)
    except ValueError:
        return f"no such date: {calendar.month_name[month] if 1 <= month <= 12 else mo_raw} {day}, {year}"
    if real.weekday() != wd:
        guessed = "" if m.group("yr") else " (year assumed from the school year)"
        return (f"{real:%B} {day}, {year} is a {calendar.day_name[real.weekday()]}, "
                f"not a {calendar.day_name[wd]}{guessed}")
    return None


def check_title(title: str, settings: dict) -> list[str]:
    problems = []
    m = TITLE_RE.match(title.strip())
    if not m:
        return ["title must read '[Document] - [YYYY-MM-DD] - [Author]'"]
    try:
        dt.date.fromisoformat(m.group("date"))
    except ValueError:
        problems.append(f"date {m.group('date')} is not a real date")
    tag = settings.get("title_author_tag")
    if tag and m.group("author") != tag:
        problems.append(f"author tag should be '{tag}'")
    doc = m.group("doc").lower()
    for prefix in settings.get("title_banned_prefixes") or []:
        if doc.startswith(prefix.lower()):
            problems.append(f"title starts with '{prefix.strip()}': lead with the most telling detail")
    for ch in DASHES:
        if ch in title:
            problems.append(f"title contains an {DASHES[ch]}")
    return problems


def lint_paths(paths: list[str], settings: dict, rules: set[str]) -> list[Finding]:
    findings = []
    for p in paths:
        path = Path(p)
        if path.is_dir():
            files = [f for f in sorted(path.rglob("*"))
                     if f.is_file() and f.suffix.lower() in settings["lint_extensions"]]
        else:
            files = [path]
        for f in files:
            try:
                text = f.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError) as exc:
                print(f"skipped {f}: {exc}", file=sys.stderr)
                continue
            findings.extend(check_text(text, str(f), settings, rules))
    return findings


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--json", action="store_true", help="print findings as JSON")
    ap.add_argument("--rules", help=f"comma list from {','.join(ALL_RULES)}")
    ap.add_argument("--title", action="append", default=[], help="check a document title")
    args = ap.parse_args(argv)
    if not args.paths and not args.title:
        ap.print_usage(sys.stderr)
        return 2
    rules = set(ALL_RULES)
    if args.rules:
        rules = {r.strip() for r in args.rules.split(",")}
        unknown = rules - set(ALL_RULES)
        if unknown:
            print(f"unknown rules: {', '.join(sorted(unknown))}", file=sys.stderr)
            return 2
    settings = load_settings()
    findings = lint_paths(args.paths, settings, rules)
    title_problems = {t: check_title(t, settings) for t in args.title}
    if args.json:
        print(json.dumps({"findings": [asdict(f) for f in findings],
                          "titles": title_problems}, indent=2))
    else:
        for f in findings:
            print(f"{f.path}:{f.line}:{f.col}: [{f.rule}] {f.message}  | {f.excerpt}")
        for t, probs in title_problems.items():
            for p in probs:
                print(f"title '{t}': {p}")
        total = len(findings) + sum(len(p) for p in title_problems.values())
        print(f"{total} finding(s)" if total else "clean", file=sys.stderr)
    return 1 if findings or any(title_problems.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
