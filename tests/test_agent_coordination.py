"""[REF docs/source/tools/build_agent_edit_index.py.md]"""
import unittest
from pathlib import Path
from tools import build_agent_edit_index as b

ROOT = b.ROOT
ENTRY_FILES = ["AGENTS.md", "CLAUDE.md", "GEMINI.md", ".github/copilot-instructions.md", "ai/chatgpt/PROJECT_CONTEXT.md",
               "ai/deepseek/PROJECT_RULES.md", "engineering/rules/CORE_RULES.md"]


class Coordination(unittest.TestCase):
    def test_every_tool_entry_file_points_to_the_board(self):
        for rel in ENTRY_FILES:
            self.assertIn("HANDOFF.md", (ROOT / rel).read_text(encoding="utf-8"), rel)

    def test_board_has_required_sections(self):
        text = (ROOT / "engineering/agent_edits/HANDOFF.md").read_text(encoding="utf-8")
        for head in ("## Protocol", "## In progress", "## Recently finished", "## Open items", "L018"):
            self.assertIn(head, text)

    def test_index_current_and_complete(self):
        rows = b.build()
        self.assertGreater(len(rows), 600)
        self.assertEqual(len({r["Path"] for r in rows}), len(rows))
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            b.write(rows, Path(d))
            for n in ("INDEX.csv", "INDEX.md"):
                self.assertEqual((Path(d) / n).read_text(encoding="utf-8"), (b.DIR / n).read_text(encoding="utf-8"), n)

    def test_unknown_editor_is_not_guessed(self):
        self.assertEqual(b.family("", ""), "UNKNOWN")
        self.assertEqual(b.family("OpenAI Codex", "GPT-6"), "Codex")
