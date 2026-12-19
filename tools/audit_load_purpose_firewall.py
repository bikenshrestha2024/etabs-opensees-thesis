"""Static audit of the load-purpose firewall: where every code factor and the 32 support tags are defined.

[REF NBC 105:2025 §5.2 Table 5-1 (printed p. 30), §3.6 (printed pp. 19-20), Table 3-1 (printed p. 19)]
[REF IS 16700:2023 §7.2(d) and Table 5 (printed p. 7), project-adopted exceptions only]
[REF engineering/registry/CODE_VALUE_LOCATORS.csv (value, clause, table, printed and PDF page, source SHA-256)]
[REF docs/source/tools/audit_load_purpose_firewall.py.md]

Read-only and static: parses tracked ``*.py`` with ``ast``; never imports or runs project code, ETABS or OpenSees.
Detects and classifies only. A duplicate literal is a *review candidate* for a later tested migration, never an
automatic delete instruction, and a MATCH means "the number equals the printed code value", not engineering acceptance.

Units: factors are dimensionless. Checks: Table 5-1 / §3.6 lambda maps, IS 16700 §7.2(d) P-Delta initial factors,
slab stiffness multipliers, and integer-tag sets against the 32 physical foundation supports of the READ-FIRST contract.
"""
from __future__ import annotations

import argparse
import ast
import csv
import difflib
import hashlib
import json
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

_REPO = Path(__file__).resolve().parents[1]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from tools.module_import_edges import import_targets  # noqa: E402

LOCATORS = "engineering/registry/CODE_VALUE_LOCATORS.csv"
CONTRACT = "engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md"
CANONICAL_OWNER = "components/model/load_case_purpose.py"  # owner of the load-PURPOSE logic
VALUE_OWNER = "components/nbc105/constants.py"  # single definition of each printed NBC factor
# The only places a factor literal may be typed (file, assigned name). Every other module derives its copy.
CANONICAL_DEFINITIONS = frozenset({
    (VALUE_OWNER, "NBC105_TABLE_5_1_SEISMIC_WEIGHT_FACTORS"),
    (VALUE_OWNER, "NBC105_3_6_LAMBDA"),
    (VALUE_OWNER, "NBC105_3_6_1_COMBINATIONS"),
    (VALUE_OWNER, "NBC105_3_6_1_S_MULTIPLIERS"),
    (CANONICAL_OWNER, "GRAVITY_ONLY_FACTORS"),  # contract B1 full gravity, not a code-table value
    ("components/model/analysis_basis.py", "IS16700_INITIAL_PDELTA_FACTORS"),
})
HUB_MODULES = frozenset({"components/shared/workflow_registry.py"})  # lists every workflow; not expanded
MIRROR_PREFIXES = ("Saved_Project_V156/", "archive/", "TO_BE_REVIEWED/", "Research_Components/")
ACTIVE_PREFIXES = ("components/", "src/", "tools/")
_PREFILTER = re.compile(r"storage|roof|live|\bDL\b|snow|[\"']IL[\"']|slab|\b\d+\s*,\s*\d+\s*,\s*\d+", re.I)
TOL = 1e-9


def tracked_python(root: Path) -> list[str]:
    """Sorted tracked ``*.py`` paths (git), or a filesystem walk outside a work tree."""
    try:
        out = subprocess.run(["git", "ls-files", "*.py"], cwd=root, capture_output=True,
                             text=True, check=True).stdout.split("\n")
        return sorted(p for p in out if p)
    except (OSError, subprocess.CalledProcessError):
        return sorted(p.relative_to(root).as_posix() for p in root.rglob("*.py"))


def classify_path(rel: str) -> str:
    """ACTIVE (live source), MIRROR_OR_ARCHIVE (stale copy), TEST, or OTHER_EVIDENCE."""
    if rel.startswith(MIRROR_PREFIXES) or "wall_mesh_fixture" in rel:
        return "MIRROR_OR_ARCHIVE"
    if rel.startswith("tests/"):
        return "TEST"
    if rel.startswith(ACTIVE_PREFIXES) or "/" not in rel:
        return "ACTIVE"
    return "OTHER_EVIDENCE"


def load_locators(root: Path) -> dict[str, dict]:
    with open(root / LOCATORS, newline="", encoding="utf-8") as fh:
        return {row["value_id"]: row for row in csv.DictReader(fh)}


def contract_support_tags(root: Path) -> list[int]:
    """The 32 tags are read from the contract's ```text block, never retyped here."""
    text = (root / CONTRACT).read_text(encoding="utf-8")
    block = re.search(r"```text\s*\n((?:[\d,\s]+\n)+)```", text)
    if not block:
        raise ValueError("support-tag block not found in the READ-FIRST contract")
    return sorted(int(t) for t in re.findall(r"\d+", block.group(1)))


def _num(node):
    """Numeric constant (int/float, optional unary minus) else None; bools excluded."""
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        inner = _num(node.operand)
        return None if inner is None else -inner
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return float(node.value)
    return None


def _category(key: str) -> str | None:
    k = key.lower()
    if "storage" in k:
        return "STORAGE"
    if "roof" in k:
        return "ROOF"
    if "other" in k:
        return "OTHER"
    if k.startswith("dead") or k == "dl":
        return "DEAD"
    return None


def _parents(tree: ast.AST) -> dict:
    return {child: parent for parent in ast.walk(tree) for child in ast.iter_child_nodes(parent)}


def _assigned_name(node, parents) -> str:
    cur = node
    while cur in parents:
        cur = parents[cur]
        if isinstance(cur, ast.Assign) and cur.targets and isinstance(cur.targets[0], ast.Name):
            return cur.targets[0].id
        if isinstance(cur, ast.AnnAssign) and isinstance(cur.target, ast.Name):
            return cur.target.id
        if isinstance(cur, (ast.FunctionDef, ast.ClassDef, ast.Module)):
            break
    return "(expression)"


# NBC 105:2025 §3.6.1 non-unity coefficients (printed pp. 19-20), searched for wherever they are typed.
_COMBO_KEYS = {"DL": (1.2, 0.9), "LL": (1.5, 0.5)}
_S_KEYS = ("snow", "liquid", "earth")
_COMBO_NAMES = re.compile(r"^(d|l|dl|ll|dead|live)$", re.I)


def _combination_literals(tree, parents) -> list[dict]:
    """§3.6.1 coefficients typed as a dict value, keyword argument, (name, value) pair or product."""
    hits = []

    def add(node, key, val, form):
        hits.append({"line": node.lineno, "name": _assigned_name(node, parents), "key": key, "value": val,
                     "form": form})

    for node in ast.walk(tree):
        if isinstance(node, ast.Dict):
            if any(isinstance(k, ast.Constant) and k.value == "IL" for k in node.keys):
                continue  # IS 16700 §7.2(d) P-Delta map (DL 1.2 is IS, not NBC); judged as PDELTA_INIT_FACTORS
            for k, v in zip(node.keys, node.values):
                val = _num(v)
                if val is None or not (isinstance(k, ast.Constant) and isinstance(k.value, str)):
                    continue
                if k.value in _COMBO_KEYS and any(_close(val, c) for c in _COMBO_KEYS[k.value]):
                    add(node, k.value, val, "dict")
                elif any(t in k.value.lower() for t in _S_KEYS) and any(_close(val, c) for c in (1.2, 1.5)):
                    add(node, k.value if k.value.startswith("S_") else "S_" + k.value, val, "dict")
        elif isinstance(node, ast.Call):
            for kw in node.keywords:
                val = _num(kw.value)
                if kw.arg in _COMBO_KEYS and val is not None and any(_close(val, c) for c in _COMBO_KEYS[kw.arg]):
                    add(node, kw.arg, val, "keyword")
        elif isinstance(node, ast.Tuple) and len(node.elts) == 2:
            k, val = node.elts[0], _num(node.elts[1])
            if (isinstance(k, ast.Constant) and isinstance(k.value, str) and val is not None
                    and any(t in k.value.lower() for t in _S_KEYS) and any(_close(val, c) for c in (1.2, 1.5))):
                add(node, "S_" + k.value, val, "pair")
        elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mult):
            for a, b in ((node.left, node.right), (node.right, node.left)):
                val = _num(a)
                if (val is not None and isinstance(b, ast.Name) and _COMBO_NAMES.match(b.id)
                        and any(_close(val, c) for c in (1.2, 1.5, 0.9, 0.5))):
                    add(node, "DL" if b.id.lower().startswith("d") else "LL", val, "product")
                    break
    return hits


def scan_source(rel: str, text: str) -> dict:
    """Findings for one file: factor maps, P-Delta factor sets, slab multipliers, tag-set literals."""
    out = {"factors": [], "tags": []}
    if not _PREFILTER.search(text):
        return out
    try:
        tree = ast.parse(text)
    except SyntaxError:
        out["parse_error"] = True
        return out
    parents = None
    for node in ast.walk(tree):
        if isinstance(node, ast.Dict):
            const = [(k.value, _num(v)) for k, v in zip(node.keys, node.values)
                     if isinstance(k, ast.Constant) and isinstance(k.value, str) and _num(v) is not None]
            if not const:
                continue
            parents = parents or _parents(tree)
            cats = {}
            for key, val in const:
                cat = _category(key)
                if cat and cat not in cats:
                    cats[cat] = val
            live = {c: v for c, v in cats.items() if c != "DEAD"}
            base = {"file": rel, "line": node.lineno, "name": _assigned_name(node, parents)}
            if len(live) >= 2:
                out["factors"].append({**base, "kind": "LIVE_FACTOR_MAP", "values": cats})
            keys = {k for k, _ in const}
            if {"DL", "IL"} <= keys:
                extra = [abs(_num(v)) for k, v in zip(node.keys, node.values)
                         if not isinstance(k, ast.Constant) and _num(v) is not None]
                extra += [abs(v) for k, v in const if k not in ("DL", "IL")
                          and re.search(r"(^|_)(EL|WL|EQ[XY]?)(_|$)", k.upper())]
                vals = dict(const)
                out["factors"].append({**base, "kind": "PDELTA_INIT_FACTORS",
                                       "values": {"DL": vals["DL"], "IL": vals["IL"],
                                                  "EL": extra[0] if extra else None}})
            slab = {k: v for k, v in const if "slab" in k.lower()}
            if slab:
                out["factors"].append({**base, "kind": "SLAB_MULTIPLIER", "values": slab})
        elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mult):
            # inline copies such as ``0.60*storage + 0.30*other`` (hidden from the dict scan)
            for num_side, other_side in ((node.left, node.right), (node.right, node.left)):
                val = _num(num_side)
                if val is None or not any(_close(val, c) for c in _INLINE_FACTORS):
                    continue
                expr = ast.unparse(other_side).lower()
                if not re.search(r"storage|live|(^|[^a-z])(ll|other)([^a-z]|$)", expr):
                    continue
                parents = parents or _parents(tree)
                cat = "STORAGE" if "storage" in expr else ("ROOF" if "roof" in expr else "OTHER")
                out["factors"].append({"file": rel, "line": node.lineno, "name": _assigned_name(node, parents),
                                       "kind": "INLINE_ARITHMETIC_FACTOR", "values": {cat: val},
                                       "expression": ast.unparse(node)[:120]})
                break
        elif isinstance(node, ast.IfExp) and {_num(node.body), _num(node.orelse)} == {0.6, 0.3}:
            # lambda chosen inline, e.g. ``.6 if occ == "storage" else .3``
            parents = parents or _parents(tree)
            out["factors"].append({"file": rel, "line": node.lineno, "name": _assigned_name(node, parents),
                                   "kind": "INLINE_CONDITIONAL_LAMBDA",
                                   "values": dict(zip(("STORAGE", "OTHER"),
                                                      sorted((_num(node.body), _num(node.orelse)), reverse=True))),
                                   "expression": ast.unparse(node)[:120]})
        elif isinstance(node, (ast.List, ast.Tuple, ast.Set)) and len(node.elts) >= 20:
            ints = [e.value for e in node.elts if isinstance(e, ast.Constant) and isinstance(e.value, int)
                    and not isinstance(e.value, bool)]
            if len(ints) == len(node.elts) and all(1 <= i <= 76 for i in ints):
                parents = parents or _parents(tree)
                out["tags"].append({"file": rel, "line": node.lineno, "name": _assigned_name(node, parents),
                                    "tags": sorted(set(ints)), "count": len(ints)})
    parents = parents or _parents(tree)
    for hit in _combination_literals(tree, parents):
        out["factors"].append({"file": rel, "line": hit["line"], "name": hit["name"],
                               "kind": "COMBINATION_COEFFICIENT", "values": {hit["key"]: hit["value"]},
                               "expression": hit["form"]})
    return out


def _close(a, b) -> bool:
    return a is not None and abs(a - b) <= TOL


_INLINE_FACTORS = (0.6, 0.3)  # Table 5-1 / §3.6 live fractions searched for in arithmetic


def evaluate_factor(item: dict, truth: dict[str, float], role_canonical: bool) -> dict:
    """Compare one finding against the printed-code values; return status, citation and note.

    Test files are fixtures (kN rows, deliberately wrong inputs), so they are listed but not judged.
    Component-importance tables are not live-load factors and are excluded by name.
    """
    vals, kind = item["values"], item["kind"]
    if item.get("scope") == "TEST":
        return {"status": "TEST_FIXTURE_NOT_EVALUATED", "citation": "", "note": "fixture input, not a factor authority"}
    if "IMPORTANCE" in item["name"].upper():
        return {"status": "NOT_A_LIVE_LOAD_MAP", "citation": "", "note": "component importance factors"}
    if kind == "LIVE_FACTOR_MAP":
        live = {c: v for c, v in vals.items() if c != "DEAD"}
        if all(_close(v, 1.0) for v in live.values()):
            return {"status": "GRAVITY_1D_1L_FULL_FACTORS", "citation": "READ-FIRST contract B1 (full gravity 1.0D+1.0L)",
                    "note": "Full gravity benchmark; must never be used as seismic weight."}
        t51 = {"STORAGE": truth["NBC-5.2-T5.1-STORAGE"], "OTHER": truth["NBC-5.2-T5.1-OTHER"],
               "ROOF": truth["NBC-5.2-T5.1-ROOF"]}
        if "ROOF" in live:
            ok = all(_close(live.get(c), t51[c]) for c in live)
            missing = sorted(set(t51) - set(live))
            status = "MISMATCH_NBC_TABLE_5_1" if not ok else ("MATCH_NBC_TABLE_5_1_PARTIAL" if missing else "MATCH_NBC_TABLE_5_1")
            return {"status": status, "citation": "NBC 105:2025 §5.2 Table 5-1, printed p. 30 (PDF p. 53)",
                    "note": (f"printed values {t51}" if not ok else (f"categories absent: {missing}" if missing else ""))}
        l36 = {"STORAGE": truth["NBC-3.6-LAMBDA-STORAGE"], "OTHER": truth["NBC-3.6-LAMBDA-OTHER"]}
        ok = all(_close(live.get(c), l36[c]) for c in live)
        return {"status": "MATCH_NBC_3.6_LAMBDA_NO_ROOF_CATEGORY" if ok else "MISMATCH_NBC_3.6_LAMBDA",
                "citation": "NBC 105:2025 §3.6 lambda, printed p. 20 (PDF p. 41)",
                "note": "§3.6 prints no roof category; roof live is not taken with E (project decision, OPEN_N1 closed)." if ok else f"printed values {l36}"}
    if kind == "COMBINATION_COEFFICIENT":
        (key, v), = vals.items()
        if key.startswith("S_"):
            printed = {truth["NBC-3.6.1-S-SNOW"], truth["NBC-3.6.1-S-LIQUID"], truth["NBC-3.6.1-S-EARTH"]}
        else:
            printed = {"DL": {truth["NBC-3.6.1-C1-DL"], truth["NBC-3.6.1-C4-DL"]},
                       "LL": {truth["NBC-3.6.1-C1-LL"], truth["NBC-3.6.1-C2-LL"]}}[key]
        return {"status": "INLINE_VALUE_EQUALS_PRINTED" if any(_close(v, c) for c in printed)
                else "REVIEW_COMBINATION_VALUE",
                "citation": "NBC 105:2025 §3.6.1 Eq. 3.6(1), printed p. 19 (PDF p. 40); S multipliers pp. 19-20",
                "note": f"{key}={v} typed as {item.get('expression', '')}; derive from {VALUE_OWNER}"}
    if kind == "INLINE_CONDITIONAL_LAMBDA":
        return {"status": "INLINE_VALUE_EQUALS_PRINTED",
                "citation": "NBC 105:2025 §3.6 lambda, printed p. 20 (PDF p. 41)",
                "note": f"typed inline: {item.get('expression', '')}; derive from {VALUE_OWNER}"}
    if kind == "INLINE_ARITHMETIC_FACTOR":
        (cat, v), = vals.items()
        printed = {"STORAGE": truth["NBC-5.2-T5.1-STORAGE"], "OTHER": truth["NBC-5.2-T5.1-OTHER"],
                   "ROOF": truth["NBC-5.2-T5.1-ROOF"]}[cat]
        return {"status": "INLINE_VALUE_EQUALS_PRINTED" if _close(v, printed) else "REVIEW_INLINE_VALUE",
                "citation": "NBC 105:2025 §5.2 Table 5-1, printed p. 30 / §3.6 lambda, printed p. 20",
                "note": f"typed inline: {item.get('expression', '')}; derive from {VALUE_OWNER}"}
    if kind == "PDELTA_INIT_FACTORS":
        ok = (_close(vals["DL"], truth["IS-7.2d-DL"]) and _close(vals["IL"], truth["IS-7.2d-IL"])
              and (vals["EL"] is None or _close(vals["EL"], truth["IS-7.2d-EL"])))
        return {"status": "MATCH_IS16700_7.2d" if ok else "MISMATCH_IS16700_7.2d",
                "citation": "IS 16700:2023 §7.2(d), printed p. 7 (PDF p. 9)",
                "note": "EL/WL coefficient not found in this literal" if vals["EL"] is None else ""}
    if kind == "SLAB_MULTIPLIER":
        allowed = {truth["IS-T5-SLAB-I-SERV"], truth["IS-T5-SLAB-I-STR"], truth["NBC-T3.1-FLAT-SLAB-ULT"],
                   truth["NBC-T3.1-FLAT-SLAB-SERV"]}
        ok = all(any(_close(v, a) for a in allowed) for v in vals.values() if v is not None and v < 1.0)
        return {"status": "VALUE_IN_PRINTED_SLAB_SET" if ok else "REVIEW_SLAB_VALUE",
                "citation": "IS 16700:2023 Table 5 (printed p. 7) / NBC 105:2025 Table 3-1 (printed p. 19)",
                "note": "Only presence in the printed set is tested; which table applies is an engineering choice."}
    return {"status": "UNEVALUATED", "citation": "", "note": ""}


def duplicate_families(findings: list[dict]) -> list[dict]:
    """Group ACTIVE factor findings with identical normalised values defined in more than one file."""
    groups = defaultdict(list)
    for f in findings:
        if f["scope"] != "ACTIVE":
            continue
        key = (f["kind"], json.dumps({k: v for k, v in sorted(f["values"].items())}, sort_keys=True))
        groups[key].append(f)
    families = []
    for (kind, values), members in sorted(groups.items()):
        files = sorted({m["file"] for m in members})
        if len(files) < 2:
            continue
        families.append({
            "kind": kind, "values": json.loads(values), "file_count": len(files), "files": files,
            "canonical_owner_present": bool({file for file, _ in CANONICAL_DEFINITIONS} & set(files)),
            "classification_label": "REPLACE_WITH_MIGRATION_CANDIDATE",
            "action": "detect only; a later task imports from the canonical owner with a parity test",
        })
    return families


def clone_pairs(root: Path, files: list[str], threshold: float = 0.7) -> list[dict]:
    """Near-identical file pairs among files that define factors (review candidates, not delete orders)."""
    pairs = []
    texts = {f: (root / f).read_text(encoding="utf-8", errors="replace").splitlines() for f in files}
    names = sorted(texts)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if Path(a).name.replace("legacy_", "") != Path(b).name.replace("legacy_", "") and \
                    Path(a).parent != Path(b).parent:
                continue
            ratio = difflib.SequenceMatcher(None, texts[a], texts[b], autojunk=False).ratio()
            if ratio >= threshold:
                pairs.append({"a": a, "b": b, "line_similarity": round(ratio, 3),
                              "sha256_equal": hashlib.sha256("\n".join(texts[a]).encode()).hexdigest()
                              == hashlib.sha256("\n".join(texts[b]).encode()).hexdigest()})
    return pairs


def _module_to_path(root: Path, module: str) -> str | None:
    base = root.joinpath(*module.split("."))
    for cand in (base.with_suffix(".py"), base / "__init__.py"):
        if cand.is_file():
            return cand.relative_to(root).as_posix()
    return None


def launcher_reach(root: Path, defining: set[str]) -> list[dict]:
    """For each numbered root launcher, which factor-defining modules are statically reachable.

    Follows import statements, the ``Owner:`` module named in the launcher docstring, and string literals that name a
    root ``*.py`` (launchers delegate with ``runpy``).
    Conditional and deferred imports are followed too, and the workflow registry is not expanded (it lists every
    workflow, so expanding it would make every launcher reach everything). Dynamic or computed loads are not
    guessed. The result is static import reachability, not proof that a launcher uses a module at run time.
    """
    launchers = sorted(p.name for p in root.glob("[0-9][0-9]_*.py"))
    cache: dict[str, tuple[list[str], list[str]]] = {}

    def edges(rel: str) -> list[str]:
        if rel in cache:
            return cache[rel][0]
        try:
            text = (root / rel).read_text(encoding="utf-8", errors="replace")
            tree = ast.parse(text)
        except (OSError, SyntaxError):
            cache[rel] = ([], [])
            return []
        out = set()
        for mod in import_targets(tree, rel, root=root):
            p = _module_to_path(root, mod)
            if p:
                out.add(p)
        doc = ast.get_docstring(tree) or ""
        for owner in re.findall(r"^Owner:\s*(\S+\.py)", doc, re.M):  # launcher convention: declared owner module
            if (root / owner).is_file():
                out.add(owner)
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value.endswith(".py"):
                cand = node.value.replace("\\", "/")
                if "/" not in cand and (root / cand).is_file():
                    out.add(cand)
        cache[rel] = (sorted(out), [])
        return cache[rel][0]

    result = []
    for launcher in launchers:
        seen, stack = {launcher}, [launcher]
        while stack:
            cur = stack.pop()
            if cur in HUB_MODULES:
                continue
            for nxt in edges(cur):
                if nxt not in seen:
                    seen.add(nxt)
                    stack.append(nxt)
        reached = sorted(seen & defining)
        result.append({"launcher": launcher, "reachable_modules": len(seen),
                       "factor_defining_modules_reached": reached,
                       "note": "" if reached else "NO_STATIC_PATH_FOUND (not proof the launcher is independent of the factors)"})
    return result


def run_audit(root: Path = _REPO) -> dict:
    root = Path(root)
    truth_rows = load_locators(root)
    truth = {k: float(v["encoded_value"]) for k, v in truth_rows.items()
             if re.fullmatch(r"-?\d+(\.\d+)?", v["encoded_value"] or "")}
    contract = contract_support_tags(root)
    files = tracked_python(root)
    findings, tag_sets = [], []
    for rel in files:
        text = (root / rel).read_text(encoding="utf-8", errors="replace")
        res = scan_source(rel, text)
        scope = classify_path(rel)
        for f in res["factors"]:
            f["scope"] = scope
            f["role"] = "CANONICAL_OWNER" if (rel, f["name"]) in CANONICAL_DEFINITIONS else "INDEPENDENT_LITERAL"
            if f["role"] == "INDEPENDENT_LITERAL" and f["name"] == "(expression)":
                f["role"] = "INDEPENDENT_LITERAL_INLINE"
            f.update(evaluate_factor(f, truth, f["role"] == "CANONICAL_OWNER"))
            findings.append(f)
        for t in res["tags"]:
            t["scope"] = scope
            only_c, only_f = sorted(set(contract) - set(t["tags"])), sorted(set(t["tags"]) - set(contract))
            t["status"] = "EQUAL_TO_CONTRACT_32" if not only_c and not only_f else "DIFFERS_FROM_CONTRACT_32"
            t["missing_from_literal"], t["extra_in_literal"] = only_c, only_f
            tag_sets.append(t)
    def is_authority(f):
        return (f["kind"] in ("LIVE_FACTOR_MAP", "PDELTA_INIT_FACTORS", "INLINE_ARITHMETIC_FACTOR",
                              "INLINE_CONDITIONAL_LAMBDA", "COMBINATION_COEFFICIENT")
                and f["status"] != "NOT_A_LIVE_LOAD_MAP")

    defining = {f["file"] for f in findings if f["scope"] == "ACTIVE" and is_authority(f)
                and f["role"].startswith("INDEPENDENT_LITERAL")} | {file for file, _ in CANONICAL_DEFINITIONS}
    active_findings = [f for f in findings if f["scope"] == "ACTIVE"]
    families = duplicate_families(findings)
    summary = {
        "files_scanned": len(files),
        "factor_findings": len(findings),
        "factor_findings_by_scope": {s: sum(1 for f in findings if f["scope"] == s) for s in
                                     ("ACTIVE", "TEST", "MIRROR_OR_ARCHIVE", "OTHER_EVIDENCE")},
        "mismatches": sum(1 for f in findings if f["status"].startswith(("MISMATCH", "REVIEW"))),
        "mismatches_active": sum(1 for f in active_findings if f["status"].startswith(("MISMATCH", "REVIEW"))),
        "active_independent_literals": sum(1 for f in active_findings if f["role"].startswith("INDEPENDENT_LITERAL")
                                           and is_authority(f)),
        "active_independent_literal_files": len({f["file"] for f in active_findings
                                                  if f["role"].startswith("INDEPENDENT_LITERAL") and is_authority(f)}),
        "duplicate_families": len(families),
        "support_tag_literals": len(tag_sets),
        "support_tag_literals_differing": sum(1 for t in tag_sets if t["status"] != "EQUAL_TO_CONTRACT_32"),
        "contract_support_count": len(contract),
        "mapped_ids_1_to_76_minus_supports": 76 - len(contract),
    }
    return {
        "scope": "STATIC_AUDIT_ONLY_NOT_ENGINEERING_ACCEPTANCE",
        "locator_registry": LOCATORS, "locator_rows": len(truth_rows),
        "source_sha256": {r["code"]: r["source_sha256"] for r in truth_rows.values()},
        "contract_support_tags": contract,
        "findings": findings, "duplicate_families": families,
        "clone_pairs": clone_pairs(root, sorted({f["file"] for f in active_findings})),
        "support_tag_literals": tag_sets,
        "launcher_reach": launcher_reach(root, defining),
        "summary": summary,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=str(_REPO))
    ap.add_argument("--json", help="write the full audit JSON to this path")
    ap.add_argument("--report-dir", help="also write XLSX, DOCX and PNG charts here (needs openpyxl, python-docx, matplotlib)")
    ap.add_argument("--nbc-pdf", help="local NBC 105:2025 PDF, only to render private excerpt crops")
    ap.add_argument("--is-pdf", help="local IS 16700:2023 PDF, only to render private excerpt crops")
    ap.add_argument("--fail-on-mismatch", action="store_true", help="exit 1 if any value differs from the printed code")
    args = ap.parse_args(argv)
    audit = run_audit(Path(args.root))
    if args.json:
        Path(args.json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json).write_text(json.dumps(audit, indent=1, sort_keys=True), encoding="utf-8")
    if args.report_dir:
        from tools.load_purpose_firewall_report import write_reports
        write_reports(audit, Path(args.root), Path(args.report_dir), args.nbc_pdf, args.is_pdf)
    print(json.dumps(audit["summary"], indent=1))
    return 1 if (args.fail_on_mismatch and audit["summary"]["mismatches"]) else 0


if __name__ == "__main__":
    raise SystemExit(main())
