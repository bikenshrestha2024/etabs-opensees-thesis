"""Index disjoint recorded node and end channels without replaying the tower.
[REF docs/validation/P28_DETAIL.md]
"""

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from components.nbc105 import p28_recorders as rec
from components.nbc105.p28_linear import NAMES, require, rows, save, sha256_file


def align(tags, widths, observed, sizes, data):
    """Reorder entire end vectors, never individual components inside an end. [REF docs/source/components/nbc105/p28_channels.py.md]"""
    same = np.array_equal(tags, observed)
    order = slice(None) if same else observed.argsort()
    require(
        tags.ndim == 1
        and len(tags) > 0
        and np.all(tags[1:] > tags[:-1])
        and (same or np.array_equal(observed[order], tags)),
        "wrong element identity",
    )
    require(
        widths.shape == tags.shape == sizes.shape
        and np.all(widths > 0)
        and np.array_equal(sizes[order], widths)
        and data.shape == (int(widths.sum()),)
        and np.isfinite(data).all(),
        "invalid element vector",
    )
    if same:
        return data
    starts = (sizes.cumsum() - sizes)[order]
    dest = widths.cumsum() - widths
    return data[np.arange(data.size) + np.repeat(starts - dest, widths)]


def cases(key):
    """Family of a load case name. [REF docs/source/components/nbc105/p28_channels.py.md]"""
    if key.startswith("IS_INITIAL"):
        return "IS_INITIAL"
    if key.startswith("ESM_"):
        return key[:7]
    if key.endswith("_elements"):
        return "MRSM_" + key[:3].upper()
    return key.removesuffix("_domain")


def bank(batch, out, trial, name):
    """Index the recorded channels of one trial and layout. [REF docs/source/components/nbc105/p28_channels.py.md]"""
    folder = (
        batch / "joint" / trial / name if trial != "P28" else batch / "recorders" / name
    )
    modal = folder if trial != "P28" else batch / name
    manifest = json.loads(
        (folder / ("Study.json" if trial != "P28" else "Capture.json")).read_bytes()
    )
    require(
        manifest["solver_source"] == rec.SCRIPTS[name]
        if trial != "P28"
        else manifest["script"] == rec.SCRIPTS[name],
        "unexpected source",
    )
    nodes, tags = rec._ids(batch, name)
    widths, _ = rec._family_widths(batch, name, nodes, tags)
    meta = {int(r["element"]): r for r in rows(batch.parent / f"{name}_Elements.csv")}
    labels = np.array([meta[t]["family"] for t in tags])
    ends = np.repeat(np.arange(len(tags)), widths // 6)
    offsets = (widths.cumsum() - widths) // 6
    partitions = {fam: np.where(labels[ends] == fam)[0] for fam in np.unique(labels)}
    groups = {}
    for path in sorted(folder.glob("*_domain.npz")) + sorted(
        modal.glob("*_elements.npz")
    ):
        groups.setdefault(cases(path.stem), []).append(path)
    require(
        {k: len(v) for k, v in groups.items()}
        == {
            "gravity": 1,
            "ULS_gravity": 1,
            "uls_preload": 1,
            "sls_preload": 1,
            "ESM_ULS": 16,
            "ESM_SLS": 8,
            "IS_INITIAL": 8,
            "MRSM_ULS": 6,
            "MRSM_SLS": 6,
        },
        "incomplete recorder sets",
    )
    result = []
    index = []
    for k, paths in groups.items():
        spectral = k.startswith("MRSM")
        maxima = {}
        for path in paths:
            digest = sha256_file(path)
            if trial != "P28" or not spectral:
                require(manifest["files"][path.name] == digest, "changed capture")
            index.append(
                {
                    "layout": name,
                    "trial": trial,
                    "stage": k,
                    "file": path.name,
                    "sha256": digest,
                    "elements": len(tags),
                    "ends": len(ends),
                    "nodes": 0 if spectral else len(nodes),
                }
            )
            with np.load(path, allow_pickle=False) as buf:
                v = align(
                    tags, widths, buf["tags"], buf["sizes"], buf["global_end_forces"]
                ).reshape(-1, 6)
                if spectral:
                    require(np.all(v >= 0), "signed CQC magnitude")
                vectors = {f: v[ix] for f, ix in partitions.items()}
                if not spectral:
                    disp = buf["displacements"]
                    require(
                        np.array_equal(buf["nodes"], nodes)
                        and disp.shape == (len(nodes), 6)
                        and np.isfinite(disp).all(),
                        "node order or width",
                    )
                    vectors["NODE"] = disp
                for family, values in vectors.items():
                    is_node = family == "NODE"
                    channel = (
                        ("UX_m", "UY_m", "UZ_m", "RX_rad", "RY_rad", "RZ_rad")
                        if is_node
                        else ("FX_kN", "FY_kN", "FZ_kN", "MX_kNm", "MY_kNm", "MZ_kNm")
                    )
                    for c, i in enumerate(np.abs(values).argmax(axis=0)):
                        value = values[i, c]
                        old = maxima.get((family, c))
                        if old and abs(old["value"]) >= abs(value):
                            continue
                        if is_node:
                            tag, end, node, source = "", "", nodes[i], ""
                        else:
                            ordinal = partitions[family][i]
                            idx = ends[ordinal]
                            tag = tags[idx]
                            end = ordinal - offsets[idx] + 1
                            node = meta[tag][f"node_{end}"]
                            source = meta[tag]["source"]
                        maxima[family, c] = {
                            "trial": trial,
                            "layout": name,
                            "stage": k,
                            "family": family,
                            "channel": channel[c],
                            "value": value,
                            "basis": "CQC magnitude"
                            if spectral
                            else "signed at largest absolute value",
                            "source": source,
                            "element": tag,
                            "end": end,
                            "node": node,
                            "file": path.name,
                        }
        result.extend(maxima.values())
    return result, index


def build(batch, out):
    """Write the channel index of all trials. [REF docs/source/components/nbc105/p28_channels.py.md]"""
    batch, out = Path(batch), Path(out)
    with ThreadPoolExecutor(max_workers=2) as pool:
        parts = list(
            pool.map(
                lambda args: bank(batch, out, *args),
                [(trial, n) for trial in ("P28", "B90P90", "B75P75") for n in NAMES],
            )
        )
    save(out / "Critical.csv", [r for data, _ in parts for r in data])
    save(out / "Index.csv", [r for _, index in parts for r in index])
