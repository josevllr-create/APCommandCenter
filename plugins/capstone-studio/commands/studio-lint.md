---
description: Check files or a document title against the teaching studio house style
argument-hint: <file or folder ...> | --title "<Document> - <YYYY-MM-DD> - <Author>"
---

Run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/studio_lint.py" $ARGUMENTS` and show the findings grouped by file.

For each finding, propose the fixed sentence. Do not change any file until the user says yes, unless the user asked you to fix them. Text quoted word for word from a source stays as it is: wrap it in `studio-lint: off` and `studio-lint: on` lines instead of rewriting it.
