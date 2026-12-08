"""Cross-module source consistency, duplicate-code and reference audit.

[REF docs/architecture/ACTIVE_MODULE_INTEGRATION_AUDIT_20261122.md]
Static-only: parses active Python once; does not import app modules, execute
ETABS/OpenSees, relocate old files, or assert engineering compliance.
AST clone groups are *review candidates*, not automatic delete instructions.
"""
from __future__ import annotations

import argparse
import ast
import copy
import csv
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

_REPO=Path(__file__).resolve().parents[1]
if str(_REPO) not in sys.path:
    sys.path.insert(0,str(_REPO))

from tools.audit_report_publication import stage_audit_refresh
from tools.audit_live_output_writers import source_files,scan_source
from tools.audit_module_boundaries import domain_for
from tools.module_import_edges import import_targets

MODULE_FAMILIES={
    "components/inputs/":"SOURCE_INPUTS",
    "components/model/":"MODEL",
    "components/gravity/":"GRAVITY",
    "components/equivalent_static/":"ESM",
    "components/modal/":"MODAL",
    "components/response_spectrum/":"MRSM",
    "components/linear_time_history/":"LTHA",
    "components/nonlinear_time_history/":"NLTHA",
    "components/nbc105/":"NBC105",
    "components/sections/":"SECTIONS",
    "components/validation/":"VALIDATION",
    "components/ui/":"GUI",
    "components/shared/":"SHARED",
    "tools/":"TOOLING",
    "src/":"CORE_OR_ADAPTER",
}
_SOURCE_VERSION=re.compile(
    r"(?i)NBC105_2025_95m_12m_MODEL_ALIGNED_V10[_\-]([0-9]+)")

def owner(relative):
    """[REF docs/architecture/ACTIVE_MODULE_INTEGRATION_AUDIT_20261122.md]"""
    return next((name for prefix,name in MODULE_FAMILIES.items()
                 if relative.startswith(prefix)),"ROOT_ENTRYPOINT")


def _symbol_scope(tree, relative, walked=None):
    """Record real Python shadowing, including methods inside each class.

    Args:
        walked: optional precomputed ``ast.walk(tree)`` node list so the
            caller can traverse each tree once (see ``_walk_with_sizes``).
    """
    conflicts=[]
    nodes=[(relative,tree.body)]
    for node in (ast.walk(tree) if walked is None else walked):
        if isinstance(node,(ast.ClassDef,ast.FunctionDef,ast.AsyncFunctionDef)):
            nodes.append((relative+":"+str(getattr(node,"lineno",0))+
                          ":"+node.name,node.body))
    for scope,statements in nodes:
        defs=defaultdict(list)
        for node in statements:
            if isinstance(node,(ast.ClassDef,ast.FunctionDef,
                                ast.AsyncFunctionDef)):
                defs[node.name].append(node.lineno)
        for name,lines in sorted(defs.items()):
            if len(lines)>1:
                conflicts.append({
                    "source":relative,"scope":scope,"symbol":name,
                    "lines":lines,"finding":"SHADOWED_DEFINITION_REVIEW"})
    return conflicts


def _walk_with_sizes(tree):
    """Return ``(nodes, sizes)``: ``ast.walk`` order plus subtree node counts.

    [REF docs/source/tools/audit_cross_module_consistency.py.md]

    Purpose:
        Traverse each parsed file once. ``nodes`` is exactly
        ``list(ast.walk(tree))`` (breadth-first, same order); ``sizes[id(n)]``
        is the number of nodes ``ast.walk(n)`` would yield, so the 25-node
        threshold needs no per-function re-walk.
    Validation:
        tests/test_cross_module_fingerprint_equivalence.py.
    """
    nodes=[tree]
    parents=[-1]
    index=0
    while index<len(nodes):
        for child in ast.iter_child_nodes(nodes[index]):
            nodes.append(child)
            parents.append(index)
        index+=1
    counts=[1]*len(nodes)
    for position in range(len(nodes)-1,0,-1):
        counts[parents[position]]+=counts[position]
    return nodes,{id(node):count for node,count in zip(nodes,counts)}


def _function_fingerprint(node, size):
    """Return the body fingerprint of ``node`` without deep-copying it.

    [REF docs/source/tools/audit_cross_module_consistency.py.md]

    Purpose:
        Same result as ``_normalized_function`` (the retained reference):
        name replaced, leading docstring statement dropped, SHA-256 of
        ``ast.dump``. A shallow copy suffices because ``ast.dump`` only
        reads; the original tree is never mutated.
    Args:
        node: FunctionDef or AsyncFunctionDef.
        size: ``ast.walk`` node count of ``node`` from ``_walk_with_sizes``.
    Returns:
        Hex digest, or None for functions under 25 nodes or with an empty
        body after docstring removal.
    """
    body=node.body
    stripped=(body and isinstance(body[0],ast.Expr)
              and isinstance(body[0].value,ast.Constant)
              and isinstance(body[0].value.value,str))
    if stripped:
        # The docstring statement is an Expr plus its Constant: 2 nodes.
        body=body[1:]
        size-=2
    if size<25 or not body:
        return None
    fresh=copy.copy(node)
    fresh.name="_function_candidate"
    fresh.body=body
    return hashlib.sha256(
        ast.dump(fresh,include_attributes=False).encode()).hexdigest()


def _normalized_function(node):
    """Stable identical function BODY fingerprint, ignoring name and docstring.

    Argument and code statements stay unchanged to avoid claiming merely
    similar expressions are identical. Large functions only (>=25 AST nodes).
    Retained as the straightforward reference for ``_function_fingerprint``; it has
    no production caller and is kept only as the reference for
    ``tests/test_cross_module_fingerprint_equivalence.py``.
    """
    fresh=copy.deepcopy(node)
    fresh.name="_function_candidate"
    if (fresh.body and isinstance(fresh.body[0],ast.Expr)
            and isinstance(fresh.body[0].value,ast.Constant)
            and isinstance(fresh.body[0].value.value,str)):
        fresh.body=fresh.body[1:]
    count=sum(1 for line in ast.walk(fresh))
    if count<25 or not fresh.body:
        return None
    return hashlib.sha256(ast.dump(fresh,include_attributes=False).encode()).hexdigest()


def _interlinks(tree, relative, root):
    """Map imports between stage owners, including relative package imports.

    A file-level import is a STATIC edge, never a claim that a runtime
    dependency or native solver path was exercised.
    """
    from_owner=owner(relative)
    links=set()
    for name in import_targets(tree, relative, root=root):
        if not name.startswith("components."):
            continue
        parts=name.split(".")
        if len(parts)<2:
            continue
        to_owner=owner("components/"+parts[1]+"/")
        links.add((from_owner,to_owner))
    return links


def scan_consistency(root):
    """[REF docs/architecture/ACTIVE_MODULE_INTEGRATION_AUDIT_20261122.md]"""
    root=Path(root).expanduser().resolve(strict=True)
    if not root.is_dir():
        raise NotADirectoryError(root)
    shadowed=[]
    clones=defaultdict(list)
    versions=[]
    edges=Counter()
    owners=Counter()
    domains=Counter()
    errors=[]
    n=0
    for path in source_files(root):
        rel=path.relative_to(root).as_posix()
        n+=1
        owners[owner(rel)]+=1
        domains[domain_for(rel)]+=1
        try:
            code=path.read_text(encoding="utf-8-sig")
            tree=ast.parse(code,filename=rel)
        except (UnicodeError,OSError,SyntaxError) as exc:
            errors.append({"source":rel,"type":type(exc).__name__,
                           "line":getattr(exc,"lineno",None)})
            continue
        walked,sizes=_walk_with_sizes(tree)
        shadowed.extend(_symbol_scope(tree,rel,walked))
        for frm,to in _interlinks(tree,rel,root):
            edges[(frm,to)]+=1
        for node in walked:
            if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)):
                fingerprint=_function_fingerprint(node,sizes[id(node)])
                if fingerprint:
                    clones[fingerprint].append({
                        "source":rel,"function":node.name,"line":node.lineno})
            elif isinstance(node,ast.Constant) and isinstance(node.value,str):
                for match in _SOURCE_VERSION.finditer(node.value):
                    versions.append({
                        "source":rel,"line":node.lineno,
                        "version":"V10_"+match.group(1),
                        "status":("HISTORICAL_VERSION_REFERENCE_REVIEW"
                                  if int(match.group(1))<7
                                  else "VERSION_LITERAL_REQUIRES_SOURCE_HASH")})
    # Reuse the canonical writer/reader detector rather than maintaining a
    # competing list of path markers or file I/O methods.
    writers=scan_source(root)
    clone_groups=[{"fingerprint":digest,"occurrences":sorted(rows,
                  key=lambda x:(x["source"],x["line"]))}
                  for digest,rows in clones.items()
                  if len({x["source"] for x in rows})>1]
    clone_groups.sort(key=lambda x:(-len(x["occurrences"]),x["fingerprint"]))
    links=[{"from_owner":src,"to_owner":dst,"source_files_with_import":count}
           for (src,dst),count in sorted(edges.items())]
    return {
        "schema":"THESIS_ACTIVE_MODULE_INTEGRATION_AUDIT_V1",
        "scope":"STATIC_AST_NO_NATIVE_SOLVER_NO_MODEL_APPROVAL",
        "active_sources_scanned":n,"owner_counts":dict(sorted(owners.items())),
        "domain_counts":dict(sorted(domains.items())),
        "shadowed_definitions":shadowed,
        "cross_file_exact_body_clone_candidates":clone_groups,
        "versioned_workbook_literal_review":versions,
        "module_owner_import_links":links,
        "writer_reader_totals":writers["totals"],
        "parse_errors":errors+writers["parse_errors"],
        "acceptance":"OPEN_UNTIL_SEMANTIC_AND_NATIVE_ENGINEERING_REVIEW",
        "historical_files_mutated":False,
    }


def _write_csv(path,fields,rows):
    with path.open("w",newline="",encoding="utf-8-sig") as stream:
        writer=csv.DictWriter(stream,fieldnames=fields)
        writer.writeheader()
        for item in rows:
            writer.writerow({k:(json.dumps(item[k],ensure_ascii=False)
                               if isinstance(item.get(k),(list,dict))
                               else item.get(k,"")) for k in fields})


def _render_reports(report, stage_path):
    """[REF docs/architecture/ACTIVE_MODULE_INTEGRATION_AUDIT_20261122.md]"""
    stage_path("01_ALL_MODULE_CONSISTENCY.json").write_text(
        json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    _write_csv(stage_path("02_SHADOWED_DEFINITIONS.csv"),
               ("source","scope","symbol","lines","finding"),
               report["shadowed_definitions"])
    clone_rows=[dict(fingerprint=group["fingerprint"],**item)
                for group in report["cross_file_exact_body_clone_candidates"]
                for item in group["occurrences"]]
    _write_csv(stage_path("03_DUPLICATE_FUNCTION_CANDIDATES.csv"),
               ("fingerprint","source","function","line"),clone_rows)
    _write_csv(stage_path("04_INTERMODULE_IMPORTS.csv"),
               ("from_owner","to_owner","source_files_with_import"),
               report["module_owner_import_links"])
    _write_csv(stage_path("05_WORKBOOK_VERSION_REFERENCES.csv"),
               ("source","line","version","status"),
               report["versioned_workbook_literal_review"])


def save(report, directory):
    """[REF docs/architecture/ACTIVE_MODULE_INTEGRATION_AUDIT_20261122.md]"""
    target = Path(directory).expanduser()
    with stage_audit_refresh(target, overview="01_ALL_MODULE_CONSISTENCY.json") as stage_path:
        _render_reports(report, stage_path)
    return target


def main(argv=None):
    """[REF docs/architecture/ACTIVE_MODULE_INTEGRATION_AUDIT_20261122.md]"""
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo",type=Path,default=_REPO)
    parser.add_argument("--report-dir",type=Path)
    parser.add_argument("--fail-on-parse",action="store_true")
    parser.add_argument("--fail-on-shadowed",action="store_true")
    args=parser.parse_args(argv)
    result=scan_consistency(args.repo)
    if args.report_dir:
        save(result,args.report_dir)
    print(json.dumps({
        "active_sources_scanned":result["active_sources_scanned"],
        "owner_counts":result["owner_counts"],
        "shadowed_definition_count":len(result["shadowed_definitions"]),
        "cross_file_clone_group_count":len(
            result["cross_file_exact_body_clone_candidates"]),
        "versioned_workbook_literals":len(result["versioned_workbook_literal_review"]),
        "owner_links":len(result["module_owner_import_links"]),
        "parse_error_count":len(result["parse_errors"]),
        "shadowed_definitions":result["shadowed_definitions"],
        "cross_file_clone_review_top10":result[
            "cross_file_exact_body_clone_candidates"][:10],
        "acceptance":result["acceptance"],
    },indent=2))
    return 2 if ((args.fail_on_parse and result["parse_errors"])
                 or (args.fail_on_shadowed and result["shadowed_definitions"])) else 0


if __name__=="__main__":
    raise SystemExit(main())
