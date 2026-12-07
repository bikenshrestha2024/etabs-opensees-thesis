"""Static inventory of the ACTIVE OpenSeesPy thesis research repository.

No native OpenSees execution; never edits/moves/renames model files.
Reads local source filenames, parses AST and compiles without execution. JSON is reproducible,
but source counts are version-specific. Run from the repository root:
    python tools/audit_active_repository.py --output audit/active_inventory.json

Do not confuse executable helpers, preserved V156 copies, and historical
result snapshots with the canonical execution workflow.
"""
from __future__ import annotations
import argparse
import ast
import hashlib
import json
import re
import subprocess
from collections import defaultdict
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
SOURCE_ROOTS = ("components", "src", "tests", "tools")
PROGRAM_INDEX = Path("docs/programs/00_PROGRAM_INDEX.md")
# Support both direct script and package import from a fresh checkout.
import sys
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from components.shared.workflow_registry import OPERATIONS, CANONICAL, proposed_migration
_REFERENCE_NAMES = {name: name for op in OPERATIONS for name in (op.launcher, *op.compatibility_aliases)}
_REFERENCE_NAMES.update({name[:-3]: name for name in tuple(_REFERENCE_NAMES) if "_" in name})
_REFERENCE_PATTERN = re.compile(
    r"(?<![A-Za-z0-9_])(?:" + "|".join(re.escape(name) for name in
        sorted(_REFERENCE_NAMES, key=lambda name: (-len(name), name))) + r")(?![A-Za-z0-9_]|\.[A-Za-z0-9])")


def launcher_references(source):
    """Return literal filename/stem candidates, including comments and strings.

    This deliberately does not claim to resolve dynamically built paths or
    distinguish every live dependency from documentation or fixture text.
    """
    return [{"launcher": name, "line": number}
            for number, line in enumerate(source.splitlines(), 1)
            for name in sorted({_REFERENCE_NAMES[m.group()] for m in _REFERENCE_PATTERN.finditer(line)})]

STAGE = [
    ("00", "Target and source provenance", "Target workbook, soil C, Z/I, SeismoMatch SHA"),
    ("01", "ETABS export/input readiness", "Actual geometry/mass, floor diaphragms, openings, rebar register"),
    ("02", "Section/material/device evidence", "RC/steel/FSAM/FVD/BRB coupons and experimental benchmarks"),
    ("03", "Gravity, constraints and P-Delta", "Equilibrium and converged geometric nonlinearity"),
    ("04", "Modal/Tn90/damping", "Participation in X/Y, Rayleigh mode basis and device exclusion"),
    ("05", "ESM, MRSM and linear dynamics", "Cross-model geometry/mass/source response checks"),
    ("06", "Isolated NLTHA diagnostics", "ZERO, X, Y; first nonlinear step wall failure traces"),
    ("07", "Full paired nonlinear inputs", "8 source pairs, XY/YX, all samples, dt + source SHA"),
    ("08", "M0–M6 comparison", "Common model/input invariants and completed ULS/SLS cases"),
    ("09", "Acceptance and thesis results", "Drift, torsion, wall strains, FVD/BRB demands, energy + citations"),
]
HISTORICAL_PREFIXES = ("Saved_Project_", "archive/", "Recovered_", "Regression_",
                       "Verification_", "Worked_Example_", "Viewer_", "Research_Components/")

def _git_revision(root):
    """Identify this checkout's HEAD without requiring Git for loose source trees."""
    if not (root / '.git').exists():
        return None
    try:
        result = subprocess.run(
            ['git', '-C', str(root), 'rev-parse', '--verify', 'HEAD'],
            capture_output=True, text=True, check=False,
        )
    except OSError:
        return None
    return result.stdout.strip() if result.returncode == 0 else None

def inspect_one_python(path, root=ROOT):
    """Parse and compile Python syntax and return symbols; never execute it."""
    rel = path.relative_to(root).as_posix()
    # Malformed source is a failed audit, not silently repaired source code.
    try:
        if path.is_symlink():
            raise OSError("Linked source is not trusted")
        source_bytes = path.read_bytes()
        source = source_bytes.decode("utf-8-sig")
        digest = hashlib.sha256(source_bytes).hexdigest()
    except (OSError, UnicodeError) as exc:
        return dict(path=rel, lines=None, sha256=None,
                    parse_status="SOURCE_READ_ERROR", classes=[], functions=[],
                    imports=[], source_error=type(exc).__name__)
    data = dict(path=rel, lines=len(source.splitlines()), sha256=digest,
                parse_status="OK", classes=[], functions=[], imports=[],
                launcher_references=launcher_references(source))
    try:
        parsed = ast.parse(source, filename=str(path))
        # AST parsing alone accepts repeated keywords and misplaced break/return.
        # Compilation catches those import failures without running model code.
        compile(parsed, str(path), "exec", dont_inherit=True)
    except SyntaxError as exc:
        data.update(parse_status="SYNTAX_ERROR", syntax_line=exc.lineno,
                    syntax_error=str(exc.msg))
        return data
    for node in parsed.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            data["functions"].append({"name": node.name, "line": node.lineno})
        elif isinstance(node, ast.ClassDef):
            data["classes"].append({"name": node.name, "line": node.lineno})
        elif isinstance(node, ast.Import):
            data["imports"].extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            data["imports"].append(node.module or "<relative>")
    return data

def inspect_root_numbering(root):
    """Audit numbered root Python paths without inferring alias equivalence.

    The current two-digit display policy covers 01–99. Legacy aliases are
    reported as unregistered paths; no source files are executed or moved.
    """
    groups = defaultdict(list)
    folded = defaultdict(list)
    invalid = []
    linked = []
    names = set()
    for path in sorted(Path(root).iterdir(), key=lambda item: item.name):
        name = path.name
        match = re.fullmatch(r"([0-9]+).*\.py", name, flags=re.IGNORECASE)
        if not match or not (path.is_file() or path.is_symlink()):
            continue
        prefix = int(match.group(1))
        if path.is_symlink():
            linked.append(name)
        names.add(name)
        groups[prefix].append(name)
        folded[name.casefold()].append(name)
        if not re.fullmatch(r"(?:0[1-9]|[1-9][0-9])_[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)*\.py", name):
            invalid.append(name)
    registered = set(CANONICAL.values())
    highest = max((n for n in groups if 1 <= n <= 99), default=0)
    findings = {
        "duplicate_prefixes": {f"{n:02d}": paths for n, paths in sorted(groups.items()) if len(paths) > 1},
        "missing_prefixes": [f"{n:02d}" for n in range(1, highest + 1) if n not in groups],
        "invalid_filenames": invalid,
        "linked_launchers": linked,
        "unregistered_root_files": sorted(names - registered),
        "missing_registered_files": sorted(registered - names),
        "case_insensitive_collisions": [paths for _, paths in sorted(folded.items()) if len(paths) > 1],
        "registry_prefix_mismatches": [name for n, name in sorted(CANONICAL.items())
                                      if not name.startswith(f"{n:02d}_")],
    }
    return {"status": "VIOLATIONS" if any(findings.values()) else "CLEAN",
            "numbered_file_count": len(names), **findings}


def _inline_links(source):
    return set(re.findall(r"\[[^\]\n]+\]\(([^)\s]+)\)", source))


def _broken_local_links(document, links, root):
    """Find unresolved paths in the inline Markdown links used by launcher guides."""
    broken = []
    for link in sorted(links):
        try:
            parts = urlsplit(link)
            if parts.scheme or parts.netloc or not parts.path:
                continue
            target = (document.parent / unquote(parts.path)).resolve()
            if target.is_relative_to(root) and target.exists():
                continue
        except (OSError, RuntimeError, ValueError):
            pass  # Report invalid or unresolvable local paths consistently.
        broken.append(link)
    return broken


def inspect_program_index(root):
    """Validate the live launcher table and its local guide targets, read-only.

    The registry owns the order; historical guide filenames may remain stable.
    [REF docs/source/tools/audit_active_repository.py.md] Navigation audit.
    """
    root = Path(root).resolve()
    index = root / PROGRAM_INDEX
    findings = dict(index_read_error=None, registry_order_mismatch=False,
                    invalid_launcher_links=[], invalid_guide_links=[],
                    unreadable_program_guides=[], broken_program_links={})
    rows = []
    try:
        if index.is_symlink():
            raise OSError("Linked program index is not trusted")
        source = index.read_text(encoding="utf-8-sig")
        rows = re.findall(
            r"^\| (\d{2}) \| \[`([^`]+)`\]\(([^)]+)\) \| \[Guide\]\(([^)]+)\)",
            source, re.M)
    except (OSError, UnicodeError) as exc:
        findings["index_read_error"] = type(exc).__name__
    expected = [(f"{number:02d}", name) for number, name in sorted(CANONICAL.items())]
    findings["registry_order_mismatch"] = [(n, name) for n, name, _, _ in rows] != expected
    for number, name, launcher, guide in rows:
        registered = CANONICAL.get(int(number)) == name
        try:
            target = (index.parent / launcher).resolve()
            if not registered or target != root / name or not target.is_file():
                findings["invalid_launcher_links"].append(name)
        except (OSError, RuntimeError, ValueError):
            findings["invalid_launcher_links"].append(name)
        try:
            target = (index.parent / guide).resolve()
            if not target.is_relative_to(root / "docs") or target.suffix != ".md" or not target.is_file():
                raise ValueError("Program guide must be a local Markdown file under docs/")
            if registered:
                launcher_file = root / name
                if launcher_file.is_symlink():
                    raise OSError("Linked launcher is not trusted")
                launcher_source = launcher_file.read_text(encoding="utf-8-sig")
                docstring = ast.get_docstring(ast.parse(launcher_source)) or ""
                guide_path = target.relative_to(root).as_posix()
                if f"[REF {guide_path}]" not in docstring:
                    findings["invalid_guide_links"].append(name)
        except (OSError, RuntimeError, ValueError, SyntaxError):
            findings["invalid_guide_links"].append(name)
    for guide in sorted(index.parent.glob("*.md")):
        relative = guide.relative_to(root).as_posix()
        try:
            if guide.is_symlink():
                raise OSError("Linked program guide is not trusted")
            source = guide.read_text(encoding="utf-8-sig")
            links = _broken_local_links(guide, _inline_links(source), root)
        except (OSError, UnicodeError):
            findings["unreadable_program_guides"].append(relative)
        else:
            if links:
                findings["broken_program_links"][relative] = links
    return {"status": "VIOLATIONS" if any(findings.values()) else "CLEAN",
            "row_count": len(rows), **findings}


def inspect_launcher_readme(root):
    """Check that the launcher README points to the single numbered index.

    [REF docs/source/tools/audit_active_repository.py.md] Navigation audit.
    """
    root = Path(root).resolve()
    readme = root / "launchers/README.md"
    findings = dict(read_error=None, missing_program_index_link=False, duplicate_launcher_rows=[],
                    broken_local_links=[])
    try:
        if readme.is_symlink():
            raise OSError("Linked launcher README is not trusted")
        source = readme.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as exc:
        findings["read_error"] = type(exc).__name__
        source = ""

    # Links in comments and fenced examples do not navigate to the program index.
    visible = re.sub(
        r"<!--.*?(?:-->|\Z)|^ {0,3}(?P<fence>(?P<mark>[`~])(?P=mark){2,})[^\n]*\n"
        r".*?(?:^ {0,3}(?P=fence)(?P=mark)*[ \t]*$|\Z)",
        "", source, flags=re.M | re.S,
    )
    links = _inline_links(visible)
    findings["missing_program_index_link"] = f"../{PROGRAM_INDEX.as_posix()}" not in links
    findings["duplicate_launcher_rows"] = re.findall(
        r"^ {0,3}\|?[ \t]*\d{2}[ \t]*\|[ \t]*\[?`?([0-9]{2}_[A-Z0-9_]+\.py)\b",
        visible, re.M)
    findings["broken_local_links"] = _broken_local_links(readme, links, root)
    return {"status": "VIOLATIONS" if any(findings.values()) else "CLEAN", **findings}


def tracked_launcher_references(root=ROOT):
    """Read tracked text and OOXML members; report only paths and reference names.

    Historical mentions remain candidates. Binary, oversized, missing and
    undecodable files are explicitly listed rather than treated as reviewed.
    No workbooks, source files or engineering evidence are modified.
    """
    import os
    import zipfile

    root = Path(root).resolve()
    paths = sorted(os.fsdecode(raw) for raw in subprocess.check_output(
        ["git", "-C", str(root), "ls-files", "-z"], stderr=subprocess.PIPE
    ).split(b"\0") if raw)
    text_types = {".py", ".md", ".rst", ".txt", ".json", ".jsonl", ".csv", ".tsv",
                  ".yml", ".yaml", ".toml", ".ini", ".cfg", ".bat", ".cmd", ".ps1",
                  ".sh", ".ipynb", ".xml", ".tcl", ".html", ".js"}
    limit = 8 * 1024 * 1024
    references, not_scanned = [], []
    scanned = 0
    for name in paths:
        path = root / name
        suffix = path.suffix.lower()
        try:
            if path.is_symlink() or not path.is_file():
                raise ValueError("not a regular tracked file")
            if suffix in {".xlsx", ".xlsm", ".xltx", ".xltm"}:
                with zipfile.ZipFile(path) as book:
                    members = [m for m in book.infolist() if m.filename.startswith("xl/")
                               and m.filename.endswith((".xml", ".rels"))]
                    if sum(m.file_size for m in members) > limit:
                        raise ValueError("OOXML scan exceeds size limit")
                    for member in sorted(members, key=lambda m: m.filename):
                        for hit in launcher_references(book.read(member).decode("utf-8-sig")):
                            references.append(dict(path=name, part=member.filename, **hit))
            elif suffix in text_types or path.name in {"Makefile", "Dockerfile"}:
                if path.stat().st_size > limit:
                    raise ValueError("text scan exceeds size limit")
                raw = path.read_bytes()
                encoding = "utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
                for hit in launcher_references(raw.decode(encoding)):
                    references.append(dict(path=name, **hit))
            else:
                raise ValueError("unsupported file type")
            scanned += 1
        except (OSError, UnicodeError, ValueError, zipfile.BadZipFile, RuntimeError) as exc:
            not_scanned.append(dict(path=name, reason=type(exc).__name__ if not isinstance(exc, ValueError) else str(exc)))
    return dict(scope="TRACKED_LITERAL_CANDIDATES_NOT_RUNTIME_DEPENDENCY_PROOF",
                tracked_paths=len(paths), scanned_paths=scanned,
                references=references, not_scanned=not_scanned)


def inventory(root=ROOT):
    root = Path(root)
    revision = _git_revision(root)
    entries = []
    entries.extend(inspect_one_python(p, root) for p in sorted(root.glob("*.py")) if p.is_file())
    for folder in SOURCE_ROOTS:
        target = root / folder
        if target.exists():
            entries += [inspect_one_python(p, root) for p in sorted(target.rglob("*.py"))
                        if p.is_file() and "__pycache__" not in p.parts]
    numbered = defaultdict(list)
    for p in root.glob("*.py"):
        match = re.match(r"^(\d{2})_.+\.py$", p.name)
        if match:
            numbered[match.group(1)].append(p.name)
    duplication = {step: sorted(paths) for step,paths in numbered.items()
                   if len(paths)>1}
    canonical_missing = [name for name in CANONICAL.values() if not (root/name).is_file()]
    docs_missing = [
        e["path"] for e in entries if e["path"].startswith("components/")
        and not (root/"docs"/"source"/(e["path"]+".md")).is_file()
    ]
    important = ("components/model/assembly.py",
                 "components/nonlinear_time_history/building_exploratory.py",
                 "components/nonlinear_time_history/wall_topology.py",
                 "components/nonlinear_time_history/device_recording.py",
                 "components/model/reinforcement_mapping.py",
                 "components/nonlinear_time_history/soil_c_physics_preflight.py")
    important_entries = [e for e in entries if e["path"] in important]
    reverse_references = defaultdict(list)
    for entry in entries:
        for reference in entry.get("launcher_references", []):
            reverse_references[reference["launcher"]].append(
                {"path": entry["path"], "line": reference["line"]})
    return {
        "kind": "STATIC_REPOSITORY_REVIEW_NOT_NATIVE_ENGINEERING_VALIDATION",
        "source_scope": "WORKING_TREE",
        "git_revision": revision,
        "proposed_launcher_migration": proposed_migration(),
        "workflow_operations": [
            dict(module_id=op.module_id, display_number=op.display_number,
                 current_launcher=op.launcher, proposed_launcher=op.proposed_launcher, phase=op.phase,
                 aliases=list(op.compatibility_aliases), exists=(root/op.launcher).is_file())
            for op in OPERATIONS],
        "launcher_reverse_references": dict(sorted(reverse_references.items())),
        "launcher_reference_scope": "ACTIVE_PYTHON_LITERAL_CANDIDATES_NOT_RUNTIME_DEPENDENCY_PROOF",
        "canonical_workflow": [
            dict(step=f"{i:02d}", launch_file=name, exists=(root/name).is_file())
            for i,name in sorted(CANONICAL.items())],
        "numbered_alias_conflicts": duplication,
        "root_numbering": inspect_root_numbering(root),
        "program_index": inspect_program_index(root),
        "launcher_readme": inspect_launcher_readme(root),
        "active_python_module_count": len(entries),
        "active_python_modules": entries,
        "missing_source_guides": docs_missing,
        "canonical_missing": canonical_missing,
        "syntax_errors": [e for e in entries if e["parse_status"] != "OK"],
        "high_priority_code_index": important_entries,
        "stages": [{"step": n, "name": name, "evidence": evidence}
                   for n,name,evidence in STAGE],
        "warnings": [
            "Duplicate prefixes may include both aliases and independent tools: verify dependencies before renaming.",
            "Static parsing/compilation is not a line-by-line semantic/engineering review.",
            "Archived Saved_Project_ trees are not the currently maintained modules.",
            "First-step X core-wall failure and member experimental calibration remain unresolved.",
            "Do not label a passing source-PGA/spectrum check NBC compliant NLTHA."
        ],
    }

def main(argv=None):
    from components.inputs.output_contract import atomic_json

    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output", type=Path, default=Path("audit/active_inventory.json"))
    cli.add_argument("--fail-on-missing-canonical", action="store_true")
    cli.add_argument("--strict-numbering", action="store_true",
                     help="Fail on any numbered root path or registry inconsistency.")
    cli.add_argument("--strict-navigation", action="store_true",
                     help="Fail on an inconsistent program index or broken launcher navigation.")
    cli.add_argument("--tracked-launcher-references", action="store_true",
                     help="Scan tracked text and workbook XML for literal launcher references.")
    args = cli.parse_args(argv)
    result = inventory()
    if args.tracked_launcher_references:
        result["tracked_launcher_references"] = tracked_launcher_references()
    atomic_json(args.output, result)
    print(json.dumps({key: result[key] for key in (
        "kind", "active_python_module_count",
        "canonical_missing", "missing_source_guides", "syntax_errors")}, indent=2))
    if args.strict_numbering and result["root_numbering"]["status"] != "CLEAN":
        print(json.dumps(result["root_numbering"], indent=2))
        return 2
    if args.strict_navigation:
        violations = {key: result[key] for key in ("program_index", "launcher_readme")
                      if result[key]["status"] != "CLEAN"}
        if violations:
            print(json.dumps(violations, indent=2))
            return 2
    return 2 if (args.fail_on_missing_canonical and
                 (result["canonical_missing"] or result["syntax_errors"])) else 0

if __name__ == "__main__":
    raise SystemExit(main())
