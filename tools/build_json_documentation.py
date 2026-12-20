"""Build exhaustive JSON content documentation from *actual* local repository files.

No network, no data mutation. Creates one Markdown document per tracked JSON plus index.
Use with --check to ensure generated schema docs match checked-out JSON contents.
Keys, types and field paths are inspected recursively; not guessed from filename.
[REF docs/source/tools/build_json_documentation.py.md]
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from components.inputs.export_mirror import require_unlinked_export_path
from tools.audit_module_boundaries import tracked_paths
from tools.audit_report_publication import stage_audit_refresh

OUTPUT = Path("docs/json")
DOCS = OUTPUT / "files"
INDEX = "00_ALL_JSON_FILES.md"
# Tracked JSON not documented here (Phase 3 de-duplication, 2026-12-20):
# - archive/test_run_leftovers/ holds byte-exact copies of a committed test-run
#   export (archive/test_run_leftovers/README.md); the live sources of those
#   files have their own guides, so guides for the copies would only repeat them.
# - engineering/agent_edits/ holds change records that share one small field set
#   and are already indexed by engineering/agent_edits/INDEX.md and INDEX.csv
#   (tools/build_agent_edit_index.py); a guide per record would repeat that index.
EXCLUDED_PREFIXES = ("archive/test_run_leftovers/", "engineering/agent_edits/")
CLASSIFICATION=[
("Material_Catalog/","MATERIAL_PROFILE"),
("Research_Components/cards/","COMPONENT_BENCHMARK_CARD"),
("Research_Components/paper_specimens/","EXPERIMENTAL_SOURCE_REGISTER"),
("Saved_Project_V156/","IMMUTABLE_HISTORICAL_PROJECT"),
("Worked_Example_","HISTORICAL_EXAMPLE_OUTPUT"),
("Verification_","VALIDATION_EVIDENCE"),
("Calibration_","CALIBRATION_EVIDENCE"),
("Input_Records_","GROUND_MOTION_METADATA")
]

def group(path):
    for prefix,category in CLASSIFICATION:
        if path.startswith(prefix):return category
    name=Path(path).name.lower()
    if "manifest" in name or "file_hash" in name:return "FILE_PROVENANCE_MANIFEST"
    if "runconfig" in name or "config" in name:return "RUN_CONFIGURATION"
    if "summary" in name or "result" in name:return "RUN_RESULT_OR_REPORT"
    if "model" in name or "source" in name:return "ETABS_MODEL_OR_SOURCE_METADATA"
    return "PROJECT_DATA_OR_REPORT"

def scalar_type(v):
    if v is None:return "null"
    if isinstance(v,bool):return "boolean"
    if isinstance(v,int):return "integer"
    if isinstance(v,float):return "number"
    return type(v).__name__

def describe_fields(node, prefix="$", depth=0, acc=None, limit=1000):
    if acc is None:acc={}
    if len(acc)>=limit:return acc
    if isinstance(node,dict):
        if not node:acc[prefix]="object(empty)"
        for key,value in node.items():
            name=prefix+"."+str(key).replace("|","/")
            typ="object" if isinstance(value,dict) else "array" if isinstance(value,list) else scalar_type(value)
            acc.setdefault(name,typ)
            if depth<6:
                describe_fields(value,name,depth+1,acc,limit)
    elif isinstance(node,list):
        if not node:acc[prefix+"[]"]="array(empty)"
        else:
            seen=set()
            for value in node[:10]:
                typ="object" if isinstance(value,dict) else "array" if isinstance(value,list) else scalar_type(value)
                if typ in seen:continue
                seen.add(typ)
                acc.setdefault(prefix+"[]",typ)
                if depth<6:describe_fields(value,prefix+"[]",depth+1,acc,limit)
    return acc

def content_doc(root, path, obj, raw):
    rel=path.relative_to(root).as_posix()
    hashval=hashlib.sha256(raw).hexdigest()
    role=group(rel)
    fields=describe_fields(obj)
    doc_dir=root/DOCS/(rel+".md")
    source_href=Path(os.path.relpath(path,doc_dir.parent)).as_posix()
    register_href=Path(os.path.relpath(root/"docs/00_RESEARCH_REFERENCES.md",doc_dir.parent)).as_posix()
    index_href=Path(os.path.relpath(root / OUTPUT / INDEX,doc_dir.parent)).as_posix()
    out=[
      "# "+rel,
      "",
      "**Source:** ["+rel+"]("+source_href+")",
      "**Classification:** "+role,
      "**SHA-256 (source bytes):** "+hashval,
      "**Size:** "+str(len(raw))+" bytes",
      "**Root JSON type:** "+("object" if isinstance(obj,dict) else "array" if isinstance(obj,list) else scalar_type(obj)),
      "**Content inspection:** Directly parsed from checkout; value units and validation status are NOT inferred.",
      "",
      "## Fields actually present",
      "",
      "| JSON path | Observed type |",
      "|---|---|",
    ]
    out += ["| "+k.replace("|","/")+" | "+v+" |" for k,v in fields.items()]
    out += ["",
      "## Interpretation and provenance",
      "",
      "- Source of truth: the original JSON file at the path above. This generated reference never changes original data.",
      "- This is an OBSERVED FIELD INVENTORY, not a formal JSON Schema or proof every nested record has identical keys.",
      "- Original units, code edition, specimen/ETABS source, record ID, solver version and experimental status must be checked within the source file or linked manifest.",
      "- A value without documented units/source must be classified UNVERIFIED, not automatically assumed kN-m-s.",
      "- For historical outputs do not use to populate current run configuration or calibrated material parameters.",
      "- Material/source specimens are not project-approved RC bar schedules or manufacturer-qualified dampers.",
      "- External data may be private. This script runs offline and does not upload file contents.",
      "",
      "## Validation requirements",
      "",
      "- Confirm valid UTF-8 JSON and expected field/type/units against the producing program.",
      "- Verify hashes, compare input and output manifests, and preserve experiment/case identity.",
      "- For nonlinear runs check G00–G10 acceptance gates and explicit failure/incomplete statuses.",
      "",
      "[All JSON files]("+index_href+") · [Research citations]("+register_href+")"
    ]
    return "\n".join(out)+"\n"

def _matches(path, text):
    path = require_unlinked_export_path(path)
    return path.is_file() and path.read_text(encoding="utf-8") == text


def generate(root, *, check=False):
    """Generate guides for the tracked checkout or check them without writing.

    [REF docs/source/tools/build_json_documentation.py.md]
    """
    root = Path(root).resolve()
    output = require_unlinked_export_path(root / OUTPUT)
    paths = sorted({name for name in tracked_paths(root) if name.endswith(".json")
                    and "docs" not in Path(name).parts
                    and not name.startswith(EXCLUDED_PREFIXES)})
    index=["# 00 — Comprehensive JSON documentation","",
        "Generated from directly parsed local JSON content. Each original JSON receives an observed key/type guide, source checksum and role, without rewriting its source.",
        "",
        "| JSON file | Guide | Category | Content parsing |",
        "|---|---|---|---|"]
    failures = []
    changed = {}
    expected = set()
    for rel in paths:
        source = root / rel
        dest = root / DOCS / (rel + ".md")
        expected.add(dest)
        try:
            raw = require_unlinked_export_path(source).read_bytes()
            obj = json.loads(raw.decode("utf-8-sig"))
            page = content_doc(root, source, obj, raw)
            state="PARSED"
        except (UnicodeError,ValueError,OSError) as exc:
            state="INVALID_JSON"
            failures.append(rel+": "+str(exc))
            page="# "+rel+"\n\nINVALID_JSON: "+str(exc)+"\n"
        if not _matches(dest, page):
            if check:
                failures.append("Missing/stale documentation: " + rel)
            else:
                changed[dest.relative_to(output)] = page
        index.append("| "+rel+" | [Schema](files/"+rel+".md) | "+group(rel)+" | "+state+" |")
    # Remove obsolete guide paths when a source JSON was moved to the archive.
    # The corresponding new guide is generated at the new source-relative path.
    guides = require_unlinked_export_path(root / DOCS)
    stale = sorted(set(guides.rglob("*.json.md")) - expected)
    summary = "\n".join(index) + "\n"
    ix = output / INDEX
    index_changed = not _matches(ix, summary)
    if check:
        failures.extend("Stale guide: "+str(p.relative_to(root)) for p in stale)
        if index_changed:
            failures.append("Stale JSON index")
    elif changed or index_changed or stale:
        # Leave unreferenced old guides in place until the replacement index succeeds.
        for path in stale:
            require_unlinked_export_path(path)
        with stage_audit_refresh(output, overview=INDEX) as stage_path:
            for relative, page in changed.items():
                stage_path(relative).write_text(page, encoding="utf-8")
            stage_path(INDEX).write_text(summary, encoding="utf-8")
        for p in stale:
            require_unlinked_export_path(p).unlink(missing_ok=True)
    return {"files":len(paths),"issues":failures,"index":str(ix)}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, default=ROOT)
    ap.add_argument("--check",action="store_true")
    args=ap.parse_args()
    report=generate(args.repo,check=args.check)
    print(json.dumps(report,indent=2))
    return 0 if not report["issues"] else 1

if __name__=="__main__":
    raise SystemExit(main())
