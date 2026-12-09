#!/usr/bin/env python3
"""PostToolUse hook: run studio_lint on a file Claude just wrote or edited.

Reads the hook event JSON on stdin. If the file is a text format the house style
covers and has findings, returns a "block" decision so Claude sees the findings
and fixes them. The write itself has already happened; nothing is undone.
Any error inside the hook is swallowed so a hook problem never stops work.
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

MAX_REPORTED = 25


def main() -> int:
    try:
        event = json.load(sys.stdin)
        tool_input = event.get("tool_input") or {}
        path = tool_input.get("file_path") or tool_input.get("notebook_path")
        if not path or os.environ.get("CAPSTONE_STUDIO_HOOK") == "off":
            return 0
        import studio_lint as sl

        settings = sl.load_settings()
        p = Path(path)
        if p.suffix.lower() not in settings["lint_extensions"] or not p.is_file():
            return 0
        roots = settings.get("hook_only_under") or []
        if roots and not any(str(p.resolve()).startswith(str(Path(r).expanduser().resolve())) for r in roots):
            return 0
        findings = sl.check_text(p.read_text(encoding="utf-8"), str(p), settings, set(sl.ALL_RULES))
        if not findings:
            return 0
        lines = [f"line {f.line}: [{f.rule}] {f.message} | {f.excerpt}" for f in findings[:MAX_REPORTED]]
        more = len(findings) - MAX_REPORTED
        if more > 0:
            lines.append(f"... and {more} more. Run studio_lint.py on the file for the full list.")
        reason = (
            f"House style check found {len(findings)} issue(s) in {p.name}. Fix them unless the text is "
            "quoted word for word from a source (then mark the range with 'studio-lint: off' and 'studio-lint: on'):\n"
            + "\n".join(lines)
        )
        print(json.dumps({"decision": "block", "reason": reason}))
    except Exception as exc:  # never break the session over a style check
        print(f"capstone-studio lint hook skipped: {exc}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
