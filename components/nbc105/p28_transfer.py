"""End transfer and face slip on P28 panels. [REF docs/source/components/nbc105/p28_transfer.py.md]"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from scipy import sparse
from scipy.sparse.linalg import spsolve
from threadpoolctl import threadpool_limits

from components.nbc105 import p28_connectors as c
from components.nbc105.p28_linear import require, rows, save
from components.shared.file_hashing import sha256_file
from components.ui.r90_plated_ifc import PINS
from components.validation.report_folder import TOGETHER, reports_root


def decode(encoded, nx, nz):
    """Restore the placement from P28 connector masks. Reject out-of-range bits. [REF docs/source/components/nbc105/p28_transfer.py.md]"""
    data = [[int(r, 16) for r in face.split(",")] for face in encoded.split("|")]
    require(
        len(data) == 2
        and all(len(r) == nz for r in data)
        and all(0 <= v < 1 << nx for r in data for v in r),
        "invalid grid",
    )
    return np.array(
        [[[bool(v & (1 << i)) for i in range(nx)] for v in face] for face in data]
    )


def reduced(mask):
    """Every second retained head in each row, reversing offset at the next occupied row. [REF docs/source/components/nbc105/p28_transfer.py.md]"""
    keep = np.zeros_like(mask)
    for face, m in enumerate(mask):
        for j, row in enumerate(np.flatnonzero(m.any(axis=1))):
            stations = np.flatnonzero(m[row])
            keep[face, row, stations[(j + face) % 2 :: 2]] = True
    return keep


def _solve(mat, base, top):
    """Returns displacement and reactions for unit horizontal translation, N/mm."""
    free = np.ones(mat.shape[0], dtype=bool)
    free[np.r_[base, top]] = False
    u = np.zeros(len(free))
    u[top[::2]] = 1.0
    u[free] = spsolve(mat[free, :][:, free], -(mat @ u)[free])
    r = mat @ u
    applied = r[top[::2]].sum()
    error = max(
        abs(1.0 + r[base[::2]].sum() / applied), np.linalg.norm(r[free]) / applied
    )
    require(applied > 0 and error < 1.0e-6, "coupon balance")
    return applied, u, error


class Panel:
    """Unit top translation on RC plates. The steel ends transfer through finite springs. [REF docs/source/components/nbc105/p28_transfer.py.md]"""

    def __init__(self, width, x, z, refine=1):
        require(refine in (1, 2), "refinement")

        def axis(values, length):
            a = np.r_[0.0, values, length]
            require(np.all(np.diff(a) > 0), "station order")
            return np.interp(
                np.arange(refine * (len(a) - 1) + 1) / refine, np.arange(len(a)), a
            )

        self.width = width
        self.shape = (2, len(z), len(x))
        self.refine = refine
        self.x = axis(x, width)
        self.z = axis(z, c.H)
        self.base = np.arange(2 * len(self.x))
        self.steel = c._sheet(self.x, self.z, c.h.ES, 0.3, c.T)
        self.n = self.steel.shape[0]
        self.top = self.base + self.n - len(self.base)
        rc = c._sheet(self.x, self.z, 33541.02 * 0.5, 0.2, (600 - c.T) / 2)
        self.block = sparse.block_diag((self.steel, rc, rc), format="csc")
        self.krc = _solve(2 * rc, self.base, self.top)[0]
        self.tied = _solve(2 * rc + self.steel, self.base, self.top)[0]
        self.dx = np.diff(np.r_[0.0, (self.x[:-1] + self.x[1:]) * 0.5, width])
        require(
            np.isclose(self.dx.sum(), width) and self.krc < self.tied, "end weights"
        )

    def solve(self, mask, stud, edge):
        """Stud kN/mm per head and end line kN/mm per metre, both in-plane directions."""
        require(
            mask.shape == self.shape
            and mask.dtype == bool
            and mask.any()
            and np.isfinite([stud, edge]).all()
            and stud > 0
            and edge >= 0,
            "invalid connector model",
        )
        n = self.n
        nx = len(self.x)
        face, j, i = np.nonzero(mask)
        a = (2 * self.refine * ((j + 1) * nx + (i + 1))[:, None] + [0, 1]).ravel()
        b = a + np.repeat((face + 1) * n, 2)
        # Both RC leaves share a rigid end displacement. Connect the steel to that
        # common displacement only once, using one leaf's prescribed DOFs.
        ends = np.r_[self.base, self.top]
        weights = np.r_[
            np.full(len(a), 1000.0 * stud), np.tile(np.repeat(self.dx * edge, 2), 2)
        ]
        a, b = np.r_[a, ends], np.r_[b, ends + n]
        m = len(a)
        grad = sparse.coo_matrix(
            (np.repeat([1.0, -1.0], m), (np.tile(np.arange(m), 2), np.r_[a, b])),
            shape=(m, 3 * n),
        ).tocsc()
        mat = self.block + grad.T @ sparse.diags(weights) @ grad
        k, u, error = _solve(
            mat,
            np.r_[n + self.base, 2 * n + self.base],
            np.r_[n + self.top, 2 * n + self.top],
        )
        eta = (k - self.krc) / (self.tied - self.krc)
        require(0 < eta < 1 + 1.0e-7, "energy bound")
        target = c.expected(self.width)
        scale = 1000.0 * target / k
        force = (weights * (grad @ u) * scale / 1000.0).reshape(-1, 2)
        err = max(error, np.linalg.norm(force.sum(axis=0)) / target)
        require(err < 1.0e-6, "plate force balance")
        stud_peak = np.linalg.norm(force[: len(i)], axis=1).max()
        ties = force[len(i) :].reshape(2, nx, 2)
        line = np.linalg.norm(ties, axis=2) / self.dx
        # Same steel-only H6 upper target for the collective screen, independent
        # of the fraction sent straight to the edge by the displacement fixture.
        return {
            "stud_kN_mm": stud,
            "edge_kN_mm_m": edge,
            "heads": len(i),
            "K_RC_kN_mm": self.krc / 1000,
            "K_tied_kN_mm": self.tied / 1000,
            "K_test_kN_mm": k / 1000,
            "eta": eta,
            "upper_kN": target,
            "top_movement_mm": scale,
            "upper_peak_stud_kN": stud_peak,
            "upper_stud_use": stud_peak / c.V,
            "upper_peak_slip_mm": stud_peak / stud,
            "upper_edge_kN": -ties[1, :, 0].sum(),
            "lower_edge_kN": ties[0, :, 0].sum(),
            "peak_edge_resultant_kN_mm": line.max(),
            "mean_collective_use": target / (len(i) * c.V),
            "max_equilibrium_error": err,
            "release": "OPEN",
        }


# Analyst-chosen line stiffness sensitivities. A 1 m wide steel strip 28 mm thick
# has axial EA/L = 12,000 or 40,000 kN/mm at L = 467 or 140 mm respectively.
# Equal axial and shear springs are a bound, not derived joint properties.
EDGES = {"StudOnly": 0, "Edge12": 12000, "Edge40": 40000, "Sparse40": 40000}


def _saved(root):
    parent = reports_root(root / "M0") / TOGETHER
    folder = max(
        parent.glob("P28_linear*/Evidence.json"),
        key=lambda path: path.stat().st_mtime_ns,
    ).parent
    receipt = json.loads((folder / "Evidence.json").read_bytes())
    require(
        receipt["pins"] == {k: list(v) for k, v in PINS.items()}, "P28 model mismatch"
    )
    for name in (
        "Net_wall.csv",
        "Connectors/Panels.csv",
        "Connectors/Patterns.csv",
        "Connectors/Tension.csv",
        "Connectors/Elastic.csv",
    ):
        require(
            sha256_file(folder / name) == receipt["files"][name], "modified P28 source"
        )
    return folder


def _inventory(patterns, panels):
    source = {}
    for r in patterns:
        p = r["pattern"]
        require(p not in source, "duplicate mask")
        widths = {int(v["width_mm"]) for v in panels if v["pattern"] == p}
        require(len(widths) == 1, "width mismatch")
        w = widths.pop()
        x, z = c.proposed(w)
        for axis, coords in zip(("u_mm", "z_mm"), (x, z), strict=True):
            require(
                np.allclose(
                    np.fromstring(r[axis], sep=" "), coords, rtol=0, atol=1.0e-6
                ),
                "axis mismatch",
            )
        m = decode(r["minus_and_plus_hex"], len(x), len(z))
        source[p] = (w, x, z, m)
    require(
        len(source) == 60
        and all(source[r["pattern"]][-1].sum() == int(r["retained"]) for r in panels),
        "unmatched station pattern",
    )
    return source


def _collate(records, panels):
    for name, edge in EDGES.items():
        for w in c.h.WIDTHS:
            block = {
                r["pattern"]: r
                for r in records
                if r["scenario"] == name and r["width_mm"] == w
            }
            actual = [p for p in panels if int(p["width_mm"]) == w]
            heads = sum(block[p["pattern"]]["heads"] for p in actual)
            net = sum(
                float(p["net_kN"]) * block[p["pattern"]]["heads"] / int(p["retained"])
                for p in actual
            )
            yield {
                "scenario": name,
                "width_mm": w,
                "panels": len(actual),
                "heads": heads,
                "extra_kN": net,
                "edge_kN_mm_m": edge,
                "eta_min": min(v["eta"] for v in block.values()),
                **{
                    k + "_max": max(v[k] for v in block.values())
                    for k in (
                        "eta",
                        "upper_stud_use",
                        "peak_edge_resultant_kN_mm",
                        "mean_collective_use",
                        "interaction_1mm",
                        "interaction_2mm",
                        "upper_peak_slip_mm",
                        "max_equilibrium_error",
                    )
                },
                "worst": max(block.values(), key=lambda v: v["upper_stud_use"])[
                    "pattern"
                ],
                "upper_stud_flags": sum(
                    block[p["pattern"]]["upper_stud_use"] > 1 for p in actual
                ),
                "release": "OPEN",
            }


def _mesh(source, data):
    for w in c.h.WIDTHS:
        for name, edge in EDGES.items():
            ref = max(
                (r for r in data if r["scenario"] == name and r["width_mm"] == w),
                key=lambda r: r["upper_stud_use"],
            )
            tag = ref["pattern"]
            _, x, z, m = source[tag]
            trial = reduced(m) if name == "Sparse40" else m
            for stud, refine in ((25, 1), (400, 1), (100, 2)):
                panel = Panel(w, x, z, refine)
                r = panel.solve(trial, stud, edge)
                yield {
                    "pattern": tag,
                    "width_mm": w,
                    "scenario": name,
                    "mesh": refine,
                    "peak_change_pct": 100
                    * (r["upper_stud_use"] / ref["upper_stud_use"] - 1),
                    "eta_change_pct": 100 * (r["eta"] / ref["eta"] - 1),
                    **r,
                }


def build(root, out):
    """Verify seven pinned layouts and assess the common plate and head geometry. [REF docs/source/components/nbc105/p28_transfer.py.md]"""
    root = Path(root).resolve()
    out = Path(out)
    folder = _saved(root)
    panels = rows(folder / "Connectors/Panels.csv")
    model = {n: (w, z) for n, _, w, _, _, z in c._geometry(root)}
    require(
        len(panels) == len(model) == len({p["panel"] for p in panels}) == 225
        and all(
            model[p["panel"]] == (int(p["width_mm"]), int(p["z_start_mm"]))
            for p in panels
        ),
        "panel map",
    )
    source = _inventory(rows(folder / "Connectors/Patterns.csv"), panels)
    tension = rows(folder / "Connectors/Tension.csv")
    pull = [
        max(float(r["pull_kN"]) for r in tension if float(r["assumed_bow_mm"]) == bow)
        for bow in (1, 2)
    ]
    stress = {
        r["pattern"]: float(r["use"]) for r in rows(folder / "Connectors/Elastic.csv")
    }
    data = []
    grids = []
    with threadpool_limits(limits=1):
        for key, (width, x, z, mask) in source.items():
            coupon = Panel(width, x, z)
            for name, edge in EDGES.items():
                heads = reduced(mask) if name == "Sparse40" else mask
                if name == "Sparse40":
                    grids.append(
                        {
                            "pattern": key,
                            "width_mm": width,
                            "retained": heads.sum(),
                            "largest_gap_mm": c.gap_matrix(x, z, heads),
                            "minus_and_plus_hex": c._pattern(heads),
                        }
                    )
                item = coupon.solve(heads, 100, edge)
                # Test full collective force with the retained grid separately.
                upper = (
                    stress[key]
                    if name != "Sparse40"
                    else c.coupon(width, x, z, heads)["use"]
                )
                use = item["upper_stud_use"]
                data.append(
                    {
                        "pattern": key,
                        "width_mm": width,
                        "scenario": name,
                        **item,
                        "full_transfer_fixture_use": upper,
                        "interaction_1mm": c._index(use, pull[0]),
                        "interaction_2mm": c._index(use, pull[1]),
                    }
                )
        save(out / "Transfer.csv", data)
        save(out / "Grids.csv", grids)
        save(out / "Summary.csv", list(_collate(data, panels)))
        save(out / "Verification.csv", list(_mesh(source, data)))
    save(
        out / "Panel_map.csv",
        [{"member": p["panel"][4:], "pattern": p["pattern"]} for p in panels],
    )
    sparse_ifc(root, out)
    project_demands(out, folder / "Net_wall.csv", baseline=True)
    return data


def sparse_ifc(root, out):
    """Emit the staggered overlay as an alternative to the original dense proxy layer. [REF docs/source/components/nbc105/p28_transfer.py.md]"""
    from tempfile import TemporaryDirectory

    out = Path(out)
    folder = _saved(Path(root).resolve())
    panels = rows(folder / "Connectors/Panels.csv")
    source = _inventory(rows(folder / "Connectors/Patterns.csv"), panels)
    grid = {}
    detail = []
    for row in rows(out / "Grids.csv"):
        key = row["pattern"]
        width, x, z, original = source[key]
        new = decode(row["minus_and_plus_hex"], len(x), len(z))
        require(np.array_equal(new, reduced(original)), "altered sparse pattern")
        grid[key] = (width, x, z, new)
        detail.append(
            {
                "pattern": key,
                "paired": int(new.all(axis=0).sum()),
                "prior_paired_test_count": 128 * (width // 2000),
                "prior_restraint_credit": "NONE",
                "release": "OPEN",
            }
        )
    require(grid.keys() == source.keys(), "sparse grid coverage")
    overlay = [
        {
            **r,
            "panel": "Sparse-" + r["panel"],
            "retained": int(grid[r["pattern"]][-1].sum()),
        }
        for r in panels
    ]
    with TemporaryDirectory(dir=out) as temp:
        staging = Path(temp)
        c._ifc(staging, grid, overlay)
        faces = rows(staging / "Stud_faces.csv")
        require(len({r["global_id"] for r in faces}) == 450, "missing sparse face")
        save(out / "Sparse_faces.csv", faces)
        save(out / "Sparse_restraint.csv", detail)
        (staging / "Studs.ifc").replace(out / "Sparse_studs.ifc")


def project_demands(out, source, *, baseline=False):
    """Scale coupon response to the largest in-plane shear of each pier and load family. [REF docs/source/components/nbc105/p28_transfer.py.md]"""
    out = Path(out)
    mapping = {r["member"]: r["pattern"] for r in rows(out / "Panel_map.csv")}
    transfer = {(r["pattern"], r["scenario"]): r for r in rows(out / "Transfer.csv")}
    require(len(mapping) == 225 and len(transfer) == 240, "incomplete transfer set")
    groups = {}
    combos = {
        "P28": tuple(EDGES),
        "B90P90": ("Edge40", "Sparse40"),
        "B75P90": ("Edge40", "Sparse40"),
        "B75P75": ("Edge12",),
        "B90P75": ("Edge12",),
    }
    for r in rows(Path(source)):
        trial = r["trial"]
        if baseline and trial != "P28":
            continue
        require(
            trial in combos and r["member"] in mapping, "unrecognised trial or pier"
        )
        key = (r["layout"], trial, r["state"], r["method"])
        block = groups.setdefault(key, {})
        require(
            r["member"] not in block and np.isfinite(float(r["V_kN"])),
            "duplicate pier or invalid demand",
        )
        block[r["member"]] = r
    require(groups, "no compatible pier rows")
    result = []
    for (layout, trial, state, method), block in sorted(groups.items()):
        require(block.keys() == mapping.keys(), "incomplete pier list")
        for scenario in combos[trial]:

            def project(
                r,
                scenario=scenario,
                layout=layout,
                trial=trial,
                state=state,
                method=method,
            ):
                info = transfer[mapping[r["member"]], scenario]
                scale = abs(float(r["V_kN"])) / float(info["upper_kN"])
                return {
                    "layout": layout,
                    "trial": trial,
                    "state": state,
                    "method": method,
                    "scenario": scenario,
                    "member": r["member"],
                    "pattern": info["pattern"],
                    "case": r["case"],
                    "cut": r["cut"],
                    "pier_kN": r["V_kN"],
                    "stud_use": scale * float(info["upper_stud_use"]),
                    "slip_mm": scale * float(info["upper_peak_slip_mm"]),
                    "edge_kN_mm": scale * float(info["peak_edge_resultant_kN_mm"]),
                    "release": "OPEN",
                }

            cases = list(map(project, block.values()))
            result.append(
                {
                    **max(cases, key=lambda r: r["stud_use"]),
                    "checked": len(cases),
                    "over": sum(r["stud_use"] > 1 for r in cases),
                }
            )
    save(out / ("Demand.csv" if baseline else "Joint_demand.csv"), result)
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    args = cli.parse_args()
    output = (
        reports_root(args.root.resolve() / "M0") / TOGETHER / "P28_joint" / "Transfer"
    )
    build(args.root, output)
    print(output)
