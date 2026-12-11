# build_agent_edit_index.py

Builds `engineering/agent_edits/INDEX.csv` and `INDEX.md`, one row per edit record, so Claude Code, Codex, ChatGPT, Gemini, GitHub Copilot and DeepSeek can see each other's work. It reads only the records in `engineering/agent_edits/` (JSON with `editor`/`model`, or Markdown with an `Editor:`/`Model:` line). Unknown editor or model stays `UNKNOWN`; nothing is inferred from Git authors ([AI_ATTRIBUTION.md](../../../engineering/rules/AI_ATTRIBUTION.md)).

```bash
python tools/build_agent_edit_index.py          # rewrite the index
python tools/build_agent_edit_index.py --check  # exit 1 if the committed index is out of date
```

Output has no timestamps, so it is reproducible. The companion file [HANDOFF.md](../../../engineering/agent_edits/HANDOFF.md) is the hand-written board for claims and open items. An index row is a pointer, not evidence that a change was correct or that any engineering gate passed.
