"""Read-only recommendations, crosswalk and references.
[REF docs/source/docs/validation/20261230_REVIEW56/decision56.py.md]
"""

from link56 import check, pd, q, rev


def export(stem, frame):
    p = q / (stem + "56.csv")
    raw = frame.to_csv(index=False, lineterminator="\n", float_format="%.11g").encode()
    if p.exists():
        check(p.read_bytes() == raw, p.name)
    else:
        p.write_bytes(raw)


def main():
    prev = rev / "REVIEW_55"
    a = pd.read_csv(q / "WallPortal56.csv").iloc[0]
    b = pd.read_csv(q / "ProjectedTransfer56.csv")
    b = b[b.basis == "Protected"].groupby("law").control.max()
    lines = [
        (
            "C1",
            "Column",
            "1–5",
            "1400 square · M50 · 56Ø40",
            "S1 gross ref 1.26386 · ties Ø16/75",
            "EXCEEDS",
        ),
        (
            "C2",
            "Column",
            "6–12",
            "1400 square · M50 · 56Ø40",
            "Axial ref over · Ø16/65 locally S12",
            "EXCEEDS",
        ),
        (
            "C3",
            "Column",
            "13 / 14",
            "1400 M50 56Ø40 / 1300 M45 52Ø40",
            "S13 eight legs Ø16/60 · V/T 0.92423",
            "SCREEN",
        ),
        (
            "C4",
            "Column",
            "15–25",
            "1300 square · M45 · 28Ø40",
            "Ø16/75 · 65 at S25 nos. 194, 199",
            "SCREEN",
        ),
        (
            "B1",
            "Brace",
            "13 / 25",
            "CHS 482.6 × 21 where fitted",
            "Prior compression 0.96532 · joint open",
            "OPEN",
        ),
        (
            "R1",
            "Main beam",
            "1–25",
            "M45 · typical 650 × 1050",
            "694 ordinary · 7 wider · max 0.99934",
            "SCREEN",
        ),
        (
            "R2",
            "Receiver",
            "13 / 25",
            "M45 · 950–1125 × 1150",
            "Zero residual over · steel box pending",
            "EXCEEDS",
        ),
        (
            "H1",
            "RC coupling",
            "1–25",
            "600 wide · depth up to 2400",
            "S1 crossing and anchorage blocked",
            "EXCEEDS",
        ),
        (
            "H2",
            "Steel link",
            "1–25",
            "500 link · 1800 ends · 1920 jamb",
            f"Elastic {b.Elastic:.5f} · plastic {b.Plastic:.5f}",
            "CONCEPT",
        ),
        (
            "W1",
            "Wall mesh",
            "1–25",
            "600 M50 · two faces · H Ø25/75",
            f"V Ø22/54.55 or Ø25/75 · RC {a.frozen_RC:.5f}",
            "EXCEEDS",
        ),
        (
            "W2",
            "Central plate",
            "X / Y",
            "X 160 to 85 · Y 160 to 36",
            f"End {a.load_end:.5f} · shift ≥{a.base_required_transfer:,.0f} kN",
            "OPEN",
        ),
        (
            "F1",
            "FVD",
            "13 / 25",
            "Cd 5200 · α 0.4 · K 362478 kN/m",
            "M2/4/6 · 20/20/40 · same Cd",
            "OPEN",
        ),
        (
            "D1",
            "Release",
            "M0–M6",
            "No new model or building run",
            "Core stress differs from grade",
            "HOLD",
        ),
    ]
    export(
        "Decision",
        pd.DataFrame(
            lines, columns=["id", "member", "level", "option", "check", "status"]
        ),
    )
    f = pd.read_csv(prev / "Exchange55.csv", dtype=str, keep_default_na=False).rename(
        columns={"review55": "review56"}
    )
    check(len(f) == 14488 and not f.duplicated(["model", "guid"]).any(), "IFC")
    export("Exchange", f)
    src = pd.read_csv(prev / "Sources55.csv").iloc[:-1].values.tolist()
    for s in src:
        if s[0].startswith("NBC"):
            s[1] = "Annex A §§2, 4, 5.1–5.9"
            s[2] = (
                "Two curtains, wall aspect, peak shear, confinement and diagonal ties."
            )
            s[3] = s[3].split("#")[0] + "#page=100"
        if "341-22" in s[0]:
            s[1] = "D1, F3, H5, H6"
            s[2] = (
                "Separate steel link and wall benchmarks. The integral panel is a research concept."
            )
    src.extend(
        [
            [
                "Mander, Priestley and Park (1988)",
                "Rectangular confinement",
                "Effective confinement and concrete stress–strain law. Extreme extrapolations require validation.",
                "https://doi.org/10.1061/(ASCE)0733-9445(1988)114:8(1804)",
            ],
            [
                "OpenSeesPy",
                "Concrete04",
                "Peak and ultimate strain of the frame core.",
                "https://openseespydoc.readthedocs.io/en/latest/src/Concrete04.html",
            ],
            [
                "OpenSeesPy",
                "ConcreteCM",
                "Wall panel parameters and critical strain.",
                "https://openseespydoc.readthedocs.io/en/latest/src/ConcreteCM.html",
            ],
            [
                "ASCE Journal of Structural Engineering",
                "Cyclic Behavior of Replaceable Steel Coupling Beams",
                "Concept precedent only. Connections and R factors do not transfer to this study.",
                "https://doi.org/10.1061/(ASCE)ST.1943-541X.0001661",
            ],
            [
                "Project Review 55",
                "Historical envelopes",
                "HeaderForces55 and HeaderULS55. The M65/M70 proposals are superseded.",
                "../REVIEW_55/",
            ],
            [
                "Project Review 56",
                "Calculations and limitations",
                "Archive identities, routines, material checks and assumptions.",
                "docs/validation/20261230_REVIEW56/README.md",
            ],
        ]
    )
    export(
        "Sources", pd.DataFrame(src, columns=["reference", "section", "role", "url"])
    )


if __name__ == "__main__":
    main()
