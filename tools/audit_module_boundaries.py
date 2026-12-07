"""Read-only repository-wide Python module/domain/duplicate audit.

Read Git-tracked Python source and publish a static inventory.
[REF docs/source/tools/audit_module_boundaries.py.md]
"""
from __future__ import annotations
import argparse
import ast
import csv
import hashlib
from importlib.util import resolve_name
import os
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from components.inputs.export_mirror import require_unlinked_export_path
from components.inputs.output_contract import atomic_json, create_case_run, record_case_status
from components.inputs.output_layout import existing_export_root

ACTIVE_PREFIXES=("components/","src/","tools/","tests/","04_PYTHON/")
ARCHIVE_PREFIXES=("Saved_Project_","archive/","Worked_Example_",
                  "Verification_","Research_Components/")
FORBIDDEN_ENGINE_IMPORTS=("comtypes","win32com","etabs",
                          "src.etabs_adapter","OpenSees_Project_Inputs_V123")
REPORT_FILENAMES = ("MODULE_OWNERS.csv", "READ_FIRST.md", "MODULE_BOUNDARY_AUDIT.json")

def tracked_paths(root=ROOT):
    result=subprocess.run(["git","ls-files","-z"],cwd=root,
                          stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    if result.returncode:
        raise RuntimeError("git ls-files failed: "+result.stderr.decode(errors="replace"))
    return [x.decode("utf-8") for x in result.stdout.split(b"\0") if x]

def domain_for(path):
    p=path.replace("\\","/")
    if p.startswith(("src/thesis_core/","src/opensees_engine/")):
        return "OPENSEES_INDEPENDENT_CORE"
    if p.startswith(("01_ETABS/","src/etabs_adapter/")):
        return "ETABS_ONLY"
    if p.startswith(("02_OPENSEES/","components/modal/","components/response_spectrum/",
                     "components/linear_time_history/","components/nonlinear_time_history/",
                     "components/sections/","components/shared/")):
        return "OPENSEES_ANALYSIS"
    if p.startswith(("03_INTEGRATION/","components/inputs/","components/gravity/",
                     "components/equivalent_static/","components/validation/")):
        return "ETABS_OPENSEES_INTEGRATION"
    if p.startswith("components/nbc105/"):
        return "NBC105_REFERENCE_RULES_NOT_NATIVE_ACCEPTANCE"
    if p=="components/model/assembly.py":
        return "MIXED_SOURCE_ASSEMBLY_MIGRATION_REQUIRED"
    if p.startswith("components/model/"):
        return "OPENSEES_MODEL_PREPARATION"
    if p.startswith(("components/ui/","04_PYTHON/","tools/","tests/")):
        return "PYTHON_TOOLING_OR_TESTS"
    if p.startswith(ARCHIVE_PREFIXES):
        return "HISTORICAL_OR_SOURCE_COPY"
    if p.endswith(".py") and "/" not in p:
        return "ROOT_COMPAT_LAUNCHER_OR_TOOL"
    return "OTHER"

def _forbidden_module(name):
    module = name.casefold()
    return any(module == prefix.casefold() or module.startswith(prefix.casefold() + ".")
               for prefix in FORBIDDEN_ENGINE_IMPORTS)


def inspect_python(file, relative):
    report = {"path": relative, "domain": domain_for(relative),
              "parse_status": "PARSED", "imports": [], "symbols": [],
              "forbidden_imports": [], "sha256": None}
    try:
        source = require_unlinked_export_path(file)
        if not source.is_file():
            report.update(parse_status="SOURCE_UNAVAILABLE", error="Tracked source is missing or not a regular file")
            return report
        content = source.read_bytes()
    except FileNotFoundError:
        report.update(parse_status="SOURCE_UNAVAILABLE", error="Tracked source file is missing")
        return report
    except (OSError, ValueError):
        report.update(parse_status="SOURCE_UNAVAILABLE", error="Tracked source file is unreadable or linked")
        return report
    report["sha256"]=hashlib.sha256(content).hexdigest()
    try:
        tree=ast.parse(content,filename=relative)
    except (SyntaxError,UnicodeError) as exc:
        report["parse_status"]="SYNTAX_OR_ENCODING_ERROR"
        report["error"]=str(exc)
        return report
    names = []
    forbidden = set()
    independent = report["domain"] == "OPENSEES_INDEPENDENT_CORE"
    package = ".".join(Path(relative.replace("\\", "/")).parent.parts)
    for node in ast.walk(tree):
        if isinstance(node,ast.Import):
            imports = [alias.name for alias in node.names]
            names.extend(imports)
            if independent:
                forbidden.update(name for name in imports if _forbidden_module(name))
        elif isinstance(node,ast.ImportFrom):
            origin = "." * node.level + (node.module or "")
            names.append(origin)
            if not independent:
                continue
            try:
                absolute = resolve_name(origin, package)
            except ImportError:
                continue
            if _forbidden_module(absolute):
                forbidden.add(absolute)
            else:
                imported = (f"{absolute}.{alias.name}" for alias in node.names)
                forbidden.update(name for name in imported if _forbidden_module(name))
    report["imports"]=sorted(set(names))
    report["symbols"]=sorted(set(node.name for node in tree.body
                                  if isinstance(node,(ast.FunctionDef,
                                                      ast.AsyncFunctionDef,
                                                      ast.ClassDef))))
    report["forbidden_imports"]=sorted(forbidden)
    return report

def audit(root=ROOT):
    root=Path(root).resolve()
    tracked=tracked_paths(root)
    active=[p for p in tracked if p.endswith(".py") and (
        p.startswith(ACTIVE_PREFIXES) or "/" not in p)]
    reports=[]
    content_groups=defaultdict(list)
    for path in active:
        file=root/path
        report=inspect_python(file,path)
        reports.append(report)
        if report["sha256"] is not None:
            content_groups[report["sha256"]].append(path)
    dup=[sorted(group) for group in content_groups.values() if len(group)>1]
    dup.sort(key=lambda x:(-len(x),x))
    blockers=[{"path":r["path"],"imports":r["forbidden_imports"]}
              for r in reports if r["forbidden_imports"]]
    failures=[{"path":r["path"],"error":r.get("error")}
              for r in reports if r["parse_status"]!="PARSED"]
    return {"schema":"source-boundary-audit-v1",
            "scope":"STATIC_ANALYSIS_ONLY_NO_SOLVER_EXECUTION",
            "active_python_files":len(reports),"modules":reports,
            "duplicate_content_groups_active":dup,
            "forbidden_independent_core_imports":blockers,
            "parse_failures":failures,
            "historical_copies_not_deleted":True,
            "note":"Exact hashes do not prove equivalent scientific roles; old snapshots intentionally retained"}

def save_audit(report, out):
    """Publish a new JSON/CSV/readme bundle with exclusive report names.

    [REF docs/source/tools/audit_module_boundaries.py.md]
    """
    out = require_unlinked_export_path(out).resolve()
    targets = [require_unlinked_export_path(out / name) for name in REPORT_FILENAMES]
    for target in targets:
        if target.exists():
            raise FileExistsError(f"Audit output already exists: {target}")
    out.mkdir(parents=True, exist_ok=True)
    csv_name, readme_name, json_name = REPORT_FILENAMES
    lines = ["# Static module boundary audit", "",
             f"Source files inspected: {report['active_python_files']}",
             f"Exact active duplicate groups: {len(report['duplicate_content_groups_active'])}",
             f"Prohibited core imports: {len(report['forbidden_independent_core_imports'])}",
             f"Parse or source-access failures: {len(report['parse_failures'])}", "",
             "This is a static source inventory. Native ETABS/OpenSees validation remains unverified."]
    with tempfile.TemporaryDirectory(prefix=".module_audit_", dir=out) as directory:
        staged = Path(directory)
        with (staged / csv_name).open("w", newline="", encoding="utf-8-sig") as stream:
            writer = csv.writer(stream)
            writer.writerow(["Path", "Domain", "SHA256", "Parse status",
                             "Imports", "Top-level symbols", "Forbidden import"])
            for row in report["modules"]:
                writer.writerow([row["path"], row["domain"], row["sha256"],
                                 row["parse_status"], ";".join(row["imports"]),
                                 ";".join(row["symbols"]), ";".join(row["forbidden_imports"])])
        (staged / readme_name).write_text("\n".join(lines) + "\n", encoding="utf-8")
        atomic_json(staged / json_name, report)
        # Publish the JSON index last. Each publication refuses replacement
        # even if another writer creates the destination after the preflight.
        for target in targets:
            require_unlinked_export_path(target)
            source = staged / target.name
            if os.name == "nt":
                source.rename(target)
            else:
                os.link(source, target)
    return out


def main(argv=None):
    """Run the static audit. [REF docs/source/tools/audit_module_boundaries.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__)
    destination = parser.add_mutually_exclusive_group(required=True)
    destination.add_argument("--project", type=Path, help="Existing export or folder inside an analysis stage")
    destination.add_argument("--out", type=Path, help="Private directory with unused audit report filenames")
    args = parser.parse_args(argv)
    try:
        project = existing_export_root(args.project) if args.project is not None else None
        report = audit()
        if project is None:
            output = save_audit(report, args.out)
        else:
            source_hash = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
            run = create_case_run(project, "SOFTWARE_DIAGNOSTICS", "PYTHON_MODULE_BOUNDARY_AUDIT",
                                  state="SOURCE_ONLY", source_script_sha256=source_hash)
            try:
                output = save_audit(report, run / "02_RESULTS")
            except (OSError, ValueError):
                record_case_status(run, "FAILED", message="Static module audit publication failed")
                raise
            record_case_status(run, "INCOMPLETE",
                               message="Static module inventory complete. Native analysis remains unverified.")
    except (OSError, RuntimeError, ValueError) as exc:
        parser.error(str(exc))
    print("STATIC AUDIT:", report["active_python_files"], "files",
          "forbidden imports:", len(report["forbidden_independent_core_imports"]),
          "parse failures:", len(report["parse_failures"]))
    print(f"AUDIT_REPORT_DIR={output}")
    return 2 if report["forbidden_independent_core_imports"] or report["parse_failures"] else 0


if __name__=="__main__":
    raise SystemExit(main())
