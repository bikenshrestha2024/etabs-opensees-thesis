"""Report shared paths and main ancestry for open pull requests."""

from collections import defaultdict
from dataclasses import dataclass
from html import escape
from itertools import combinations, islice
import json
import os
from typing import TextIO
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


STATUS_CONTEXT = "coordination/open-prs"
WORKFLOW_PATH = "actions/workflows/pr-coordination.yml"
PAGE_SIZE = 100
FILE_LIMIT = 3000  # GitHub's pull request files endpoint limit.
DISPLAY_PATH_LIMIT = 10


class GitHub:
    """Use GitHub's repository API with the workflow's scoped token."""

    def __init__(self, api_url: str, repository: str, token: str):
        self.url = f"{api_url}/repos/{repository}"
        self.headers = {
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "X-GitHub-Api-Version": "2022-11-28",
        }

    def request(self, path, query=None, payload=None):
        url = f"{self.url}{path}"
        if query is not None:
            url += "?" + urlencode(query)
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        with urlopen(Request(url, data=data, headers=self.headers), timeout=30) as response:
            return json.load(response)


@dataclass(frozen=True)
class Pull:
    number: int
    sha: str
    base: str
    draft: bool
    paths: set[str]
    files_complete: bool


def paginated(api: GitHub, path: str, **query):
    page = 1
    while True:
        items = api.request(path, query={**query, "per_page": PAGE_SIZE, "page": page})
        yield from items
        if len(items) < PAGE_SIZE:
            return
        page += 1


def changed_paths(api: GitHub, number: int) -> tuple[set[str], bool]:
    paths = set()
    count = 0
    try:
        for entry in islice(paginated(api, f"/pulls/{number}/files"), FILE_LIMIT):
            count += 1
            paths.add(entry["filename"])
            if previous := entry.get("previous_filename"):
                paths.add(previous)
    except HTTPError as error:
        if error.code in (404, 422):
            return paths, False
        raise
    return paths, count < FILE_LIMIT


def behind_main(api: GitHub, main: str, head: str) -> int | None:
    if main == head:
        return 0
    try:
        comparison = api.request(f"/compare/{main}...{head}", query={"per_page": 1})
    except HTTPError as error:
        if error.code in (404, 422):
            return None
        raise
    return comparison["behind_by"]


def code(value: str) -> str:
    safe = escape(" ".join(value.splitlines())).translate(str.maketrans({
        "|": "&#124;", "[": "&#91;", "]": "&#93;", "`": "&#96;",
        "*": "&#42;", "_": "&#95;", "~": "&#126;",
    }))
    return f"<code>{safe}</code>"


def pr_link(repo_url: str, number: int) -> str:
    return f"[#{number}]({repo_url}/pull/{number})"


def advisory(behind: int | None, peer_count: int, files_complete: bool, shared_head: bool) -> str:
    warnings = []
    if behind is None:
        warnings.append("main comparison unavailable")
    elif behind:
        unit = "commit" if behind == 1 else "commits"
        warnings.append(f"behind main by {behind} {unit}")
    if peer_count:
        if shared_head:
            warnings.append("shared paths among open PRs")
        else:
            unit = "PR" if peer_count == 1 else "PRs"
            warnings.append(f"shared paths with {peer_count} open {unit}")
    if not files_complete:
        warnings.append("file comparison incomplete")
    if warnings:
        return "Advisory — " + ", ".join(warnings)
    return "Up to date with main and no shared paths with open PRs"


def publish_status(api: GitHub, sha: str, description: str, repo_url: str) -> None:
    fields = {
        "state": "success",
        "context": STATUS_CONTEXT,
        "description": description,
        "target_url": f"{repo_url}/{WORKFLOW_PATH}",
    }
    # GitHub keeps a bounded history for each SHA and context.
    current = api.request(f"/commits/{sha}/status", query={"per_page": PAGE_SIZE})["statuses"]
    if any(all(status.get(key) == value for key, value in fields.items()) for status in current):
        return
    api.request(f"/statuses/{sha}", payload=fields)


def run_audit(api: GitHub, repo_url: str, summary: TextIO) -> None:
    main = api.request("/git/ref/heads/main")["object"]["sha"]
    pulls = []
    for entry in sorted(paginated(api, "/pulls", state="open"), key=lambda pr: pr["number"]):
        number = entry["number"]
        paths, complete = changed_paths(api, number)
        pulls.append(Pull(number, entry["head"]["sha"], entry["base"]["ref"],
                          entry["draft"], paths, complete))

    by_head = defaultdict(list)
    for pull in pulls:
        by_head[pull.sha].append(pull.number)
    behind = {sha: behind_main(api, main, sha) for sha in by_head}

    overlaps = {}
    neighbors = defaultdict(set)
    for left, right in combinations(pulls, 2):
        shared = left.paths & right.paths
        if shared:
            overlaps[left.number, right.number] = sorted(shared)
            neighbors[left.number].add(right.number)
            neighbors[right.number].add(left.number)

    incomplete = [pr_link(repo_url, pr.number) for pr in pulls if not pr.files_complete]
    summary.write(f"# Open PR coordination\n\nCompared {len(pulls)} open PRs against "
                  f"[main at {main[:12]}]({repo_url}/commit/{main}).\n\n")
    if incomplete:
        summary.write(f"File list incomplete or unavailable for {', '.join(incomplete)}. "
                      "Additional overlaps may exist.\n\n")
    summary.write("| PR | Target | Commits behind main | PRs with shared paths |\n"
                  "| --- | --- | ---: | --- |\n")
    for pr in pulls:
        label = pr_link(repo_url, pr.number)
        if pr.draft:
            label += " (draft)"
        missing = behind[pr.sha]
        count = missing if missing is not None else "Unavailable"
        peers = ", ".join(pr_link(repo_url, number) for number in sorted(neighbors[pr.number]))
        summary.write(f"| {label} | {code(pr.base)} | {count} | {peers or '—'} |\n")

    if overlaps:
        summary.write("\n## Shared paths\n\n")
        for (left, right), paths in overlaps.items():
            names = ", ".join(code(path) for path in paths[:DISPLAY_PATH_LIMIT])
            if len(paths) > DISPLAY_PATH_LIMIT:
                names += f" and {len(paths) - DISPLAY_PATH_LIMIT} more"
            summary.write(f"- {pr_link(repo_url, left)} and {pr_link(repo_url, right)} — {names}\n")

    failed = []
    for sha, numbers in by_head.items():
        # GitHub commit statuses are shared by every PR with the same head.
        peer_count = max(len(neighbors[number]) for number in numbers)
        description = advisory(behind[sha], peer_count, not incomplete, len(numbers) > 1)
        if description.startswith("Advisory"):
            for number in numbers:
                print(f"::warning::PR #{number} — {description}")
        try:
            publish_status(api, sha, description, repo_url)
        except HTTPError as error:
            if error.code not in (404, 422):
                raise
            failed.extend(numbers)

    print(f"Audited {len(pulls)} open PRs and found {len(overlaps)} overlapping pairs.")
    if failed:
        links = ", ".join(pr_link(repo_url, number) for number in failed)
        summary.write(f"\nGitHub rejected the status update for {links}.\n")
        raise RuntimeError(f"GitHub rejected status updates for PRs {failed}")


def main() -> None:
    repository = os.environ["GITHUB_REPOSITORY"]
    repo_url = f"{os.environ['GITHUB_SERVER_URL']}/{repository}"
    api = GitHub(os.environ["GITHUB_API_URL"], repository, os.environ["GITHUB_TOKEN"])
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
        run_audit(api, repo_url, summary)


if __name__ == "__main__":
    main()
