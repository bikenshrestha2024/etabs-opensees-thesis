"""Saved_Project_V156/ is a preserved, read-only historical snapshot (repo class IMMUTABLE_HISTORICAL_PROJECT;
managed writers refuse it; test_wall_boundary_mapping pins its model-data hash). This test makes that
enforceable: every file must exist with the recorded content, and no file may be added or removed.

Baseline: tests/fixtures/saved_project_v156_frozen_sha256.json, recorded 2026-12-09 from the tracked tree.
Hashes are taken after normalising CRLF to LF (binary files, which contain NUL bytes, are hashed raw), so the
result is the same on a Windows (CRLF) checkout and a Linux (LF) checkout. __pycache__ is ignored.

Note: MANIFEST_V167.json also lists these files but its V156 hashes are CRLF-based and 40 of them differ
by content; it is not used here (see docs/review/20261209_SAVED_PROJECT_V156_DECISION.md).

If a change to the snapshot is genuinely intended, regenerate the baseline in the same PR and say why:
    python tests/test_saved_project_v156_frozen_20261209.py --write-baseline
"""
import hashlib, json, sys, unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
ROOT = REPO / "Saved_Project_V156"
BASELINE = Path(__file__).resolve().parent / "fixtures" / "saved_project_v156_frozen_sha256.json"


def _digest(path):
    data = path.read_bytes()
    if b"\x00" not in data:
        data = data.replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def current_tree():
    return {p.relative_to(ROOT).as_posix(): _digest(p)
            for p in sorted(ROOT.rglob("*")) if p.is_file() and "__pycache__" not in p.parts}


class SavedProjectV156Frozen(unittest.TestCase):
    def test_tree_matches_recorded_baseline(self):
        baseline = json.loads(BASELINE.read_text(encoding="utf-8"))["files"]
        now = current_tree()
        self.assertEqual(sorted(set(baseline) - set(now)), [], "files removed from the frozen snapshot")
        self.assertEqual(sorted(set(now) - set(baseline)), [], "files added to the frozen snapshot")
        changed = sorted(p for p in baseline if baseline[p] != now[p])
        self.assertEqual(changed, [], "files modified in the frozen snapshot")

    def test_baseline_is_not_empty(self):
        self.assertGreater(len(json.loads(BASELINE.read_text(encoding="utf-8"))["files"]), 400)


if __name__ == "__main__":
    if "--write-baseline" in sys.argv:
        BASELINE.parent.mkdir(exist_ok=True)
        BASELINE.write_text(json.dumps(dict(
            note="SHA-256 of Saved_Project_V156 files after CRLF->LF normalisation (binary raw). Regenerate only for an intended change.",
            files=current_tree()), indent=1, sort_keys=True) + "\n", encoding="utf-8")
        print("wrote", BASELINE, len(current_tree()), "files")
    else:
        unittest.main()
