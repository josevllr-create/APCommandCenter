# Capstone Studio

studio-lint-disable: abbrev

A Claude Code plugin for AP Seminar and AP Research teachers. It gives Claude sourced course facts and checks the house style of everything it writes.

## What it adds

- **Course reference (skill `capstone-reference`).** AP Seminar and AP Research assessment facts, each marked verified, computed, reported or not found, with the College Board page it came from and the date it was checked. Covers the 2026-27 weights, word counts, time limits and deadlines, and the AP Seminar redesign that starts in 2027-28 (two editions, a secure writing platform, the Individual Research Report no longer scored, new weights).
- **House-style checker (`scripts/studio_lint.py`).** Flags em and en dashes, curly quotes, emoji, course abbreviations that should be written out, personal forbidden terms, and weekdays that do not match their dates (`Monday, December 8, 2026` is wrong; it is a Tuesday). Checks document titles against `[Document] - [YYYY-MM-DD] - [Author]`.
- **Automatic check (hook).** After Claude writes or edits a `.md`, `.txt`, `.html` or `.csv` file, the checker runs and Claude sees any findings so it can fix them. The write is never undone.
- **Auditor (agent `studio-auditor`).** A read-only fresh-eyes review that returns Proven, Wrong or Not proven yet for each item, with the evidence.
- **Command `/studio-lint`.** Run the checker on files, folders or a title.

## Install

```
/plugin install capstone-studio --marketplace josevllr-create/apcommandcenter
```

## Personal settings

This repository is public. Names, forbidden terms and your author tag go in a private file that is never committed: copy `scripts/private.example.json` to `~/.config/capstone-studio/private.json`, or point the `CAPSTONE_STUDIO_PRIVATE` environment variable at your copy. Settings:

- `title_author_tag`: the author part of every title, for example `Smith J`
- `school_year_start`: the year the current school year began; used for dates written without a year (default: worked out from today, with the school year starting in August)
- `hook_only_under`: folders the automatic check covers (default: everywhere)
- `forbidden_terms`: terms that must never appear, each with optional `allowed_in` contexts such as an email address
- `abbreviations`: more abbreviations to flag, with the full wording

Turn the automatic check off for a session with `CAPSTONE_STUDIO_HOOK=off`.

## Quoted text

Text quoted word for word from a source keeps its original punctuation. Put a line with `studio-lint: off` before it and `studio-lint: on` after it. A line with `studio-lint-disable: abbrev,quotes` turns those rules off for the whole file. Code in backticks or fences is never checked.

## Keeping the reference current

Each reference file lists its sources and a "Last checked" date. The skill tells Claude to re-read the College Board page when the file is more than 60 days old or the question goes beyond it. When a page changes, update the file and the date in the same commit.

## Tests

```
python3 -m unittest discover -s plugins/capstone-studio/tests
```
