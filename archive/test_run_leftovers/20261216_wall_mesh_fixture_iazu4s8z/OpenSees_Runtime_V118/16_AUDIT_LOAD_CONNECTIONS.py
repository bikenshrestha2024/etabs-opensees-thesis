"""Read-only connectivity evidence. Run with model export folder as argument.

Shared node tags are a necessary connectivity check, not proof of correct
load distribution, stiffness, or agreement with ETABS. No input is modified.

Workflow ID: audit_load_connections
[REF docs/programs/19_AUDIT_LOAD_CONNECTIONS.md] Launcher usage and engineering scope.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path
from collections import Counter, defaultdict


MODEL_NAME = 'OpenSees_Complete_Model_Data_V118.json'
REPORT_NAME = 'Load_Connection_Audit.json'

def _node_tag(value):
    """Accept integer tags and integer strings, never truncate numeric values."""
    if type(value) is int:
        return value
    if isinstance(value,str):
        return int(value)
    raise ValueError(f'Expected integer node tag, got {value!r}')


def _catalog_tags(catalog, name):
    """Return unambiguous tags from one source catalog."""
    tags = set()
    for key in catalog:
        tag = _node_tag(key)
        if tag in tags:
            raise ValueError(f"Duplicate {name} node tag {tag} after normalizing {key!r}")
        tags.add(tag)
    return tags


def _unique_json_object(pairs):
    """Keep the serialized catalog from silently discarding duplicate keys."""
    value = dict(pairs)
    if len(value) != len(pairs):
        counts = Counter(key for key, _ in pairs)
        duplicate = next(key for key, count in counts.items() if count > 1)
        raise ValueError(f"Duplicate JSON object key {duplicate!r}")
    return value


def audit(folder):
    """Report direct sharing of existing integer node tags; do not infer force transfer.

    Support counts reflect the supplied export, not independently verified foundations.
    """
    folder = Path(folder)
    return _audit_snapshot(folder, (folder / MODEL_NAME).read_bytes())


def _audit_snapshot(folder, raw):
    """Audit the supplied model bytes. [REF docs/programs/19_AUDIT_LOAD_CONNECTIONS.md]"""
    data = json.loads(raw.decode('utf-8-sig'), object_pairs_hook=_unique_json_object)
    known_nodes = _catalog_tags(data["nodes"], "nodes")
    supports = _catalog_tags(data["supports"], "supports") & known_nodes
    groups=defaultdict(set); counts=defaultdict(int)
    frame_nodes=defaultdict(set)
    missing_node_references=[]
    # Normalize once, preserve missing-reference occurrence order, and count only
    # existing node IDs as evidence of direct sharing.
    for kind, elements in (('FRAME',data['frames']),('SHELL',data['shells'])):
        for e in elements:
            nodes=[_node_tag(node) for node in e['nodes']]
            missing=[node for node in nodes if node not in known_nodes]
            if missing:
                missing_node_references.append({'kind':kind,'object':str(e['object']),
                    'category':e['category'],'nodes':missing})
            valid=set(nodes) & known_nodes
            if kind=='FRAME':
                frame_nodes[e['category']].update(valid)
            else:
                key=(e['category'],str(e['object']))
                groups[key].update(valid); counts[key]+=1
    # Count distinct wall objects, not shell cells. A node shared by two or
    # more wall objects belongs to every corresponding other-wall intersection.
    wall_membership=Counter(node for (cat,_),ns in groups.items()
                            if cat=='SHEAR WALL' for node in ns)
    walls=set(wall_membership)
    shared_wall_nodes={node for node,count in wall_membership.items() if count>1}
    all_frame_nodes=set().union(*frame_nodes.values())
    result={'folder':str(folder),
            'scope':'Direct node-ID evidence only. Missing direct sharing does not prove a disconnected load path where constraints, links or generated connectivity are present. Geometry, element stiffness, end forces, mesh convergence and ETABS comparison require independent verification.',
            'slabs':[], 'walls':[], 'wall_object_connectivity':[],
            'missing_node_references':missing_node_references}
    for (cat,obj), ns in groups.items():
        if cat=='FLOOR':
            row={'object':obj,'cells':counts[(cat,obj)],'shared_beam_nodes':len(ns & frame_nodes['BEAM']),'shared_wall_nodes':len(ns & walls),'shared_column_nodes':len(ns & frame_nodes['COLUMN']),'shared_brace_nodes':len(ns & frame_nodes['BRACE'])}
            result['slabs'].append(row)
        elif cat=='SHEAR WALL':
            row={'object':obj,'cells':counts[(cat,obj)],'shared_frame_nodes':len(ns & all_frame_nodes),'shared_brace_nodes':len(ns & frame_nodes['BRACE']),'supported_nodes':len(ns & supports),'shared_other_wall_object_nodes':len(ns & shared_wall_nodes)}
            result['walls'].append(row)
            result['wall_object_connectivity'].append({'object':obj,'cells':counts[(cat,obj)],'shared_other_wall_object_nodes':row['shared_other_wall_object_nodes'],'status':'shared node IDs found' if row['shared_other_wall_object_nodes'] else 'no direct shared node IDs; inspect constraints and load path'})
    result['summary']={'slab_objects':len(result['slabs']),'slabs_without_direct_beam_or_wall_node':sum(not (x['shared_beam_nodes'] or x['shared_wall_nodes']) for x in result['slabs']),'wall_objects':len(result['walls']),'wall_objects_without_direct_shared_wall_nodes':sum(not x['shared_other_wall_object_nodes'] for x in result['walls']),'missing_node_reference_count':sum(len(x['nodes']) for x in missing_node_references),'gravity_total_kN':data.get('total_downward_load_kN'),'gravity_by_pattern_kN':data.get('gravity_by_pattern_kN')}
    return result


def save_audit(folder):
    """Publish a fresh, source-bound static audit. [REF docs/programs/19_AUDIT_LOAD_CONNECTIONS.md]"""
    from components.inputs.export_mirror import require_unlinked_export_path
    from components.inputs.output_contract import atomic_json, create_case_run, record_case_status
    from components.shared.file_hashing import sha256_file

    # Check the selected model path before resolving ownership of the report.
    folder = Path(folder)
    model = require_unlinked_export_path(folder / MODEL_NAME)
    if not model.is_file():
        raise FileNotFoundError(model)
    raw = model.read_bytes()
    report = _audit_snapshot(folder, raw)
    run = create_case_run(
        model.parent, "SOFTWARE_DIAGNOSTICS", "LOAD_CONNECTION_AUDIT",
        state="SOURCE_ONLY", model_sha256=hashlib.sha256(raw).hexdigest(),
        source_script_sha256=sha256_file(Path(__file__)), units="kN-m-s",
    )
    path = run / '02_RESULTS' / REPORT_NAME
    try:
        atomic_json(path, report, ensure_ascii=True)
    except (OSError, TypeError, ValueError):
        record_case_status(run, "FAILED", message="Connectivity report publication failed")
        raise
    record_case_status(run, "PREFLIGHT_ONLY_NO_SOLVER_RUN",
                       message="Static connectivity evidence only")
    return report, path


def main():
    launcher = Path(sys.argv[0]).name
    parser = argparse.ArgumentParser(
        usage=f"python {launcher} <export folder> [--save]",
        description="Audit direct node sharing without a solver run.",
    )
    parser.add_argument("folder", help=f"Assembled export folder containing {MODEL_NAME}")
    parser.add_argument("--save", action="store_true", help="Save a new source-only diagnostic run")
    args = parser.parse_args()
    if args.save:
        report, path = save_audit(args.folder)
        print(f"Saved connectivity audit: {path}", file=sys.stderr)
    else:
        report = audit(args.folder)
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
