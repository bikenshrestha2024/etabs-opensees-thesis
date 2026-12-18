"""Capture a saved ETABS export's native Cartesian grid for the linked views.

[REF docs/source/tools/link_etabs_display_grid.py.md]
"""

import argparse
from hashlib import file_digest
import json
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from components.ui.etabs_grid_display import link_native_grid
from components.ui.opensees_studio_case import load_case


def capture(case, executable):
    """Read the ETABS grid from a private copy in the native kN-m unit system."""
    import comtypes.client
    from comtypes.gen import ETABSv1

    manifest = json.loads((case.root / "00_SOURCE_MANIFEST" / "PROJECT_CONTEXT.json").read_bytes())
    source = Path(manifest["source_edb"])
    with source.open("rb") as stream:
        digest = file_digest(stream, "sha256").hexdigest()
    if digest != case.source_edb_sha256:
        raise ValueError("The ETABS file differs from the selected export.")

    with TemporaryDirectory(prefix="etabs_display_grid_") as folder:
        temporary = Path(folder)
        inspection = temporary / "Display_Grid.edb"
        copyfile(source, inspection)
        with inspection.open("rb") as stream:
            if file_digest(stream, "sha256").hexdigest() != digest:
                raise ValueError("The ETABS file changed during the inspection copy.")
        helper = comtypes.client.CreateObject("ETABSv1.Helper").QueryInterface(ETABSv1.cHelper)
        app = helper.CreateObject(str(executable.resolve(strict=True)))
        if app.ApplicationStart() not in (None, 0):
            raise RuntimeError("Could not start the selected ETABS installation.")
        try:
            app.Hide()
            sap = app.SapModel
            if sap.File.OpenFile(str(inspection)) != 0 or sap.SetPresentUnits(6) != 0:
                raise RuntimeError("ETABS could not read the inspection copy in kN–m units.")
            count, names, code = sap.GridSys.GetNameList()
            if code or count != len(names) or count != len(set(names)):
                raise RuntimeError("ETABS returned an incomplete grid system inventory.")
            raw = dict(source_edb_sha256=digest, units="m", grids={
                name: dict(grid=sap.GridSys.GetGridSys_2(name), cartesian=sap.GridSys.GetGridSysCartesian(name))
                for name in names
            })
        finally:
            app.ApplicationExit(False)
        capture_file = temporary / "Native_ETABS_Grid.json"
        capture_file.write_text(json.dumps(raw, allow_nan=False), encoding="utf-8")
        return link_native_grid(case, capture_file)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export", type=Path)
    parser.add_argument("--etabs", type=Path, required=True, help="Path to the installed ETABS.exe.")
    args = parser.parse_args()
    print(capture(load_case(args.export), args.etabs))


if __name__ == "__main__":
    main()
