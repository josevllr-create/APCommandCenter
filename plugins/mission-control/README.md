# Mission Control

A Claude Code mod that opens a live dashboard pane beside the chat.

- **Container**: memory and disk bars (green, then yellow above 60%, red above 85%), CPU load and uptime, refreshed every 5 seconds.
- **Repo**: current branch, commits ahead of or behind the remote, uncommitted change count and the last commit.
- **Session**: elapsed time, prompts sent, total tool calls, the tool running now, a bar chart of the most-used tools and the most recent calls.

The pane opens when a session starts. If you close it, run `/mission-control` to reopen it.

## Install

At the prompt of a Claude Code session:

```
/plugin install mission-control --marketplace josevllr-create/apcommandcenter
```

Answer `y` to add the marketplace, then choose a scope. From a shell:

```
claude plugin install mission-control --marketplace josevllr-create/apcommandcenter
```

The repository is private, so installing it needs GitHub access to it.

## Note on disk

The disk bar reads `df` for the working folder. In Claude Code cloud sessions the writable disk is a per-session allowance, so the bar is a rough guide only.
