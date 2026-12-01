"""Resolve static Python module edges; never import or execute project code.

The containing package determines relative-import resolution. Imported names
are treated as submodules only if their .py file or directory exists; normal
symbols such as 'from .solver import run' must not become fake edges.
This is an audit utility, not evidence of runtime execution.
"""
from __future__ import annotations

import ast
from pathlib import Path


def _package_parts(source: str) -> tuple[str, ...]:
    path = Path(source)
    if path.suffix != ".py":
        raise ValueError("Expected a Python source path")
    return tuple(path.parent.parts)


# Imports are statements, and a statement can only sit inside another
# statement, an except handler or a match case; expressions never contain one.
_STATEMENT_HOLDERS = (ast.stmt, ast.excepthandler, ast.match_case)


def _import_nodes(tree: ast.AST):
    """Yield every Import/ImportFrom node below ``tree`` without visiting expressions.

    Purpose:
        Replace ``ast.walk`` (which visits every expression node) in the hot
        import-edge path. Result order is irrelevant because the caller
        collects the targets into a set and sorts them.
    Assumptions:
        A well-formed AST never nests a statement inside an expression.
    Validation:
        tests/test_import_edge_single_parse.py pins this against ``ast.walk``.

    [REF docs/source/tools/module_import_edges.py.md]
    """
    stack = [tree]
    while stack:
        node = stack.pop()
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            yield node
            continue
        for name in node._fields:
            value = getattr(node, name, None)
            if isinstance(value, list):
                stack.extend(item for item in value
                             if isinstance(item, _STATEMENT_HOLDERS))
            elif isinstance(value, _STATEMENT_HOLDERS):
                stack.append(value)


def _has_module(root: Path, name: str) -> bool:
    if not name:
        return False
    base = root.joinpath(*name.split("."))
    return base.with_suffix(".py").is_file() or base.is_dir()


def import_targets(tree: ast.AST, source: str, *, root: Path | None = None) -> list[str]:
    """Return static import targets including resolvable package submodules.

    These edges may be conditional or deferred. Computed dynamic imports are
    intentionally not guessed; invalid upward imports are omitted.

    Validation:
        Only statement nodes are visited (see ``_import_nodes``); the result
        is byte-identical to the former full ``ast.walk`` traversal.
    """
    package = _package_parts(source)
    targets: set[str] = set()
    for node in _import_nodes(tree):
        if isinstance(node, ast.Import):
            targets.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                if node.level > len(package):
                    continue
                parts = package[:len(package) - node.level + 1]
                if node.module:
                    parts += tuple(node.module.split("."))
                base = ".".join(parts)
            else:
                base = node.module or ""
            if base:
                targets.add(base)
            if root is not None:
                for alias in node.names:
                    if alias.name == "*":
                        continue
                    candidate = ".".join(filter(None, (base, alias.name)))
                    if _has_module(Path(root), candidate):
                        targets.add(candidate)
    return sorted(targets)
