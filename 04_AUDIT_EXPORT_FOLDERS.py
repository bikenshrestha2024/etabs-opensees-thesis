"""Audit ETABS-export folders, optionally mirror flat source artifacts safely.

Examples (Windows / Spyder-compatible Python):
    python 04_AUDIT_EXPORT_FOLDERS.py "D:\\Thesis Opensees\\ETABS 11-14-2026\\3"
    python 04_AUDIT_EXPORT_FOLDERS.py "D:\\Thesis Opensees\\ETABS 11-14-2026\\3" --mirror

--mirror copies eligible flat export files into 01_ETABS_EXPORT with hashes
but NEVER moves or removes originals. Existing different copies fail closed.
All reports remain LOCAL to the selected case; do not commit confidential data.

Workflow ID: audit_export_folders
[REF docs/source/components/inputs/folder_audit.py.md] Launcher usage and engineering scope.
"""
from __future__ import annotations

import argparse
from pathlib import Path
from components.inputs.folder_audit import write_folder_audit
from components.inputs.export_mirror import export_mirror
from components.inputs.output_layout import existing_export_root, write_stage_index


def main(argv=None):
    """Audit one existing export owner and return the two local report paths.

    [REF docs/source/components/inputs/folder_audit.py.md]
    """
    parser = argparse.ArgumentParser(description="Audit categorized ETABS/OpenSees case folders safely.")
    parser.add_argument("export_dir", type=Path)
    parser.add_argument("--mirror", action="store_true",
                        help="Create categorized, checksum-verified COPY of flat ETABS exports first.")
    parser.add_argument("--skip-hash", action="store_true",
                        help="Skip potentially expensive original-vs-mirror hash comparison.")
    args = parser.parse_args(argv)
    # Validate before export_root_for resolves the original path.
    # [REF docs/source/components/inputs/folder_audit.py.md]
    root = existing_export_root(args.export_dir)
    if args.mirror:
        copied = export_mirror(root)
        print("SOURCE_MIRROR_MANIFEST=" + str(copied))
    json_file, md_file = write_folder_audit(root,
                                            verify_copies=not args.skip_hash)
    index = write_stage_index(root)
    print("FOLDER_AUDIT_JSON=" + str(json_file))
    print("FOLDER_AUDIT_MARKDOWN=" + str(md_file))
    print("STAGE_INDEX=" + str(index))
    print("STATUS=LOCAL_FOLDER_AUDIT_ONLY_NOT_ENGINEERING_ACCEPTANCE")
    return json_file, md_file


if __name__ == "__main__":
    main()
