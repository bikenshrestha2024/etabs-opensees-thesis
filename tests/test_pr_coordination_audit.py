"""Exercise the GitHub coordination audit without credentials or network access."""

from io import StringIO
from urllib.error import HTTPError

from tools import audit_pr_coordination as audit


MAIN = "a" * 40
FRESH = "b" * 40
BEHIND = "c" * 40
OTHER = "d" * 40


class GitHubFixture:
    def __init__(self, responses):
        self.responses = responses
        self.writes = []

    def request(self, path, query=None, payload=None):
        if payload is not None:
            self.writes.append((path, payload))
            return {}
        result = self.responses[path]
        if query is not None and path.endswith("/files"):
            result = result[query["page"] - 1]
        if isinstance(result, HTTPError):
            raise result
        return result


def pull(number, sha, base="main", draft=False):
    return {
        "number": number,
        "head": {"sha": sha},
        "base": {"ref": base},
        "draft": draft,
    }


def test_audit_flags_draft_rename_and_stacked_branch_overlap():
    api = GitHubFixture({
        "/git/ref/heads/main": {"object": {"sha": MAIN}},
        "/pulls": [pull(12, BEHIND, "feature/parent"), pull(11, FRESH, draft=True)],
        "/pulls/11/files": [[{"filename": "src/new.py", "previous_filename": "src/old.py"}]],
        "/pulls/12/files": [[{"filename": "src/old.py"}]],
        f"/compare/{MAIN}...{FRESH}": {"behind_by": 0},
        f"/compare/{MAIN}...{BEHIND}": {"behind_by": 7},
        f"/commits/{FRESH}/status": {"statuses": []},
        f"/commits/{BEHIND}/status": {"statuses": []},
    })
    summary = StringIO()

    audit.run_audit(api, "https://github.com/owner/repo", summary)

    statuses = dict(api.writes)
    assert statuses[f"/statuses/{BEHIND}"]["description"] == (
        "Advisory — behind main by 7 commits, shared paths with 1 open PR"
    )
    assert statuses[f"/statuses/{FRESH}"]["description"] == (
        "Advisory — shared paths with 1 open PR"
    )
    assert statuses[f"/statuses/{FRESH}"]["state"] == "success"
    report = summary.getvalue()
    assert "[#11](https://github.com/owner/repo/pull/11) (draft)" in report
    assert "feature/parent" in report
    assert "<code>src/old.py</code>" in report


def test_audit_paginates_file_lists_and_publishes_once_per_head():
    first_page = [{"filename": f"src/file{index}.py"} for index in range(100)]
    shared = {"filename": "later/storage.md"}
    api = GitHubFixture({
        "/git/ref/heads/main": {"object": {"sha": MAIN}},
        "/pulls": [pull(11, FRESH), pull(12, FRESH, "feature/parent")],
        "/pulls/11/files": [first_page, [shared]],
        "/pulls/12/files": [[shared]],
        f"/compare/{MAIN}...{FRESH}": {"behind_by": 0},
        f"/commits/{FRESH}/status": {"statuses": []},
    })
    summary = StringIO()

    audit.run_audit(api, "https://github.com/owner/repo", summary)

    assert len(api.writes) == 1
    assert api.writes[0][1]["description"] == "Advisory — shared paths among open PRs"
    assert "<code>later/storage.md</code>" in summary.getvalue()


def test_audit_reports_unavailable_comparison_and_incomplete_file_search():
    unavailable = HTTPError("https://api.github.com", 404, "Not found", {}, None)
    api = GitHubFixture({
        "/git/ref/heads/main": {"object": {"sha": MAIN}},
        "/pulls": [pull(11, FRESH), pull(12, OTHER)],
        "/pulls/11/files": [[]],
        "/pulls/12/files": [unavailable],
        f"/compare/{MAIN}...{FRESH}": {"behind_by": 0},
        f"/compare/{MAIN}...{OTHER}": unavailable,
        f"/commits/{FRESH}/status": {"statuses": []},
        f"/commits/{OTHER}/status": {"statuses": []},
    })
    summary = StringIO()

    audit.run_audit(api, "https://github.com/owner/repo", summary)

    descriptions = [payload["description"] for _, payload in api.writes]
    assert descriptions == [
        "Advisory — file comparison incomplete",
        "Advisory — main comparison unavailable, file comparison incomplete",
    ]
    assert "File list incomplete or unavailable" in summary.getvalue()


def test_changed_paths_marks_github_file_limit_incomplete():
    page = [{"filename": f"item_{index}"} for index in range(audit.PAGE_SIZE)]
    api = GitHubFixture({"/pulls/11/files": [page] * (audit.FILE_LIMIT // audit.PAGE_SIZE)})

    paths, complete = audit.changed_paths(api, 11)

    assert paths == {entry["filename"] for entry in page}
    assert complete is False


def test_audit_does_not_repost_unchanged_status():
    repo_url = "https://github.com/owner/repo"
    api = GitHubFixture({
        "/git/ref/heads/main": {"object": {"sha": MAIN}},
        "/pulls": [pull(11, FRESH)],
        "/pulls/11/files": [[]],
        f"/compare/{MAIN}...{FRESH}": {"behind_by": 0},
        f"/commits/{FRESH}/status": {"statuses": [{
            "context": "coordination/open-prs",
            "description": "Up to date with main and no shared paths with open PRs",
            "state": "success",
            "target_url": f"{repo_url}/actions/workflows/pr-coordination.yml",
        }]},
    })

    audit.run_audit(api, repo_url, StringIO())

    assert api.writes == []
