"""Non-destructive categorized mirror of current ETABS export.

Workflow ID: organize_etabs_export
[REF docs/source/components/inputs/export_mirror.py.md] Launcher usage and engineering scope.
"""
import argparse
from pathlib import Path

from components.inputs.export_mirror import export_mirror
from components.inputs.output_layout import existing_export_root, write_stage_index
from components.inputs.folder_audit import write_folder_audit


def main(argv=None):
    """Organize the single owning export; retain every original file.

    [REF docs/source/components/inputs/export_mirror.py.md]
    """
    parser = argparse.ArgumentParser(
        description="Copy generated ETABS artifacts into 01_ETABS_EXPORT, preserve legacy files")
    parser.add_argument("export_dir", type=Path)
    args = parser.parse_args(argv)
    root = existing_export_root(args.export_dir)
    # Every producer must receive the same validated owner.
    path = export_mirror(root)
    audit_json, audit_markdown = write_folder_audit(root)
    index = write_stage_index(root)
    print("ORGANIZED_MANIFEST=" + str(path))
    print("STAGE_INDEX=" + str(index))
    print("FOLDER_AUDIT_JSON=" + str(audit_json))
    print("FOLDER_AUDIT_MARKDOWN=" + str(audit_markdown))
    print("STATUS=MIRRORED_LEGACY_PATHS_PRESERVED")
    return path


if __name__ == "__main__":
    main()
