"""Check shared agent entry points and the generated edit index.

[REF engineering/agent_edits/HANDOFF.md; docs/source/tools/build_agent_edit_index.py.md]
"""
import re
import unittest
from pathlib import Path
from tools import build_agent_edit_index as b

ROOT = b.ROOT
HANDOFF = ROOT / "engineering/agent_edits/HANDOFF.md"
ENTRY_FILES = (
    "AGENTS.md",
    "CLAUDE.md",
    "GEMINI.md",
    ".github/copilot-instructions.md",
    ".github/agents/etabs-opensees-engineer.agent.md",
    "ai/README.md",
    "ai/chatgpt/PROJECT_CONTEXT.md",
    "ai/deepseek/PROJECT_RULES.md",
    "engineering/rules/CORE_RULES.md",
)


class Coordination(unittest.TestCase):
    def test_every_tool_entry_file_points_to_the_board(self):
        for rel in ENTRY_FILES:
            with self.subTest(entry=rel):
                path = ROOT / rel
                text = path.read_text(encoding="utf-8")
                links = re.findall(r"\]\(([^)\s]+/HANDOFF\.md)\)", text)
                self.assertIn(HANDOFF.resolve(), [(path.parent / link).resolve() for link in links])

    def test_board_has_required_sections(self):
        text = HANDOFF.read_text(encoding="utf-8")
        for head in ("## Protocol", "## In progress", "## Recently finished", "## Open items", "L018"):
            self.assertIn(head, text)
        repo_url = "https://github.com/bikenshrestha2024/etabs-opensees-thesis"
        for destination in ("/issues", "/pulls", "/commits/main"):
            self.assertIn(repo_url + destination, text)

    def test_pull_request_template_carries_the_shared_handoff_fields(self):
        path = ROOT / ".github/pull_request_template.md"
        text = path.read_text(encoding="utf-8")
        for field in ("Work item", "Base SHA", "File scope", "Overlap check", "Handoff record"):
            self.assertIn(field, text)
        self.assertIn("../engineering/agent_edits/HANDOFF.md", text)

    def test_unfiltered_integrity_workflow_runs_coordination_checks(self):
        workflow = ROOT / ".github/workflows/integrated-repository-audit.yml"
        self.assertIn("python -m unittest -v tests.test_agent_coordination", workflow.read_text(encoding="utf-8"))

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
