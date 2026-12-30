"""Read-only highlights and reference crosswalk.
[REF docs/source/docs/validation/20261230_REVIEW55/decision55.py.md]
"""

import math

import pandas as pd
from coupling55 import cap, check, q, rev, rows, write


def main():
    old = rev / "REVIEW_54"
    decision = rows(old / "Decision54.csv")
    for item in decision[:5]:
        item["status"] = "SCREEN"
    decision = decision[:5] + [
        dict(
            zip(("id", "member", "level", "option", "check", "status"), s, strict=True)
        )
        for s in [
            (
                "R1",
                "Ordinary RC beams",
                "1–25",
                "650 × 1050 typical · 7 wider",
                "694 checked · max 0.99934 at S11",
                "SCREEN",
            ),
            (
                "R2",
                "Receivers",
                "13 / 25",
                "Steel box 950 × 1150 · fl 90 web 60",
                "Box 0.93323 · RC zero 1.73739",
                "OPEN",
            ),
            (
                "H1",
                "Diagonal RC",
                "1–25",
                "600 wide · 1500 to 2000 deep",
                "Base cage and transfer unresolved",
                "EXCEEDS",
            ),
            (
                "H2",
                "Composite header",
                "1–25",
                "600 × 1500 · steel 90/75/60/40",
                "Saved 0.94272 · yielding exceeds",
                "CONCEPT",
            ),
            (
                "W1",
                "Wall",
                "1–25",
                "600 gross · two Fe550 cages",
                "Ideal N–M–V 0.75245 · RC V 1.46863",
                "OPEN",
            ),
            (
                "W2",
                "Wall plate",
                "1–25",
                "145/110/75/55/55 · 45 to S14 · 36",
                "Steel 0.85786 · adverse 0.97564",
                "SCREEN",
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
                "Saved actions only · no trial",
                "Jamb and RC load sharing open",
                "HOLD",
            ),
        ]
    ]
    write("Decision", decision)
    exchange = pd.read_csv(old / "Exchange54.csv", dtype=str, keep_default_na=False)
    exchange = exchange.rename(columns={"review54": "review55"})
    check(
        len(exchange) == 14488 and not exchange.duplicated(["model", "guid"]).any(),
        "IFC ids",
    )
    write("Exchange", exchange)
    src = rows(old / "Sources54.csv")[:5]
    for row in src:
        if row["reference"].startswith("NBC"):
            row["section"] = "Annex A §§2–5, Table 4.3, A5.5"
            row["url"] = row["url"].split("#")[0] + "#page=102"
            row["role"] = (
                "Ductile steel, ties, coupling diagonal force, anchorage and opening trim."
            )
    for line in [
        (
            "BIS IS 456:2000",
            "§§26.2–26.5, Tables 16, 16A, §§40–41",
            "Cover, spacing, side steel, stirrups and equivalent shear.",
            "https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=60",
        ),
        (
            "Lam, Li, Su and Pam (2013)",
            "Equation 4 and conclusions",
            "PRC anchorage geometry only. Thicker direct plate relies on a different transfer path.",
            "https://doi.org/10.1155/2013/190430",
        ),
        (
            "Project Review 54",
            "Saved-history plots and crosswalk",
            "See ResponseAtlas54.pdf, Curves54.zip and surviving checks.",
            "../REVIEW_54/",
        ),
        (
            "Project Review 55",
            "Research mechanics",
            "Assumed membrane field, plastic blade, and wall capacity surfaces. No code acceptance implied.",
            "README.md",
        ),
    ]:
        src.append(
            dict(zip(("reference", "section", "role", "url"), line, strict=True))
        )
    write("Sources", src)
    # Actual corners of the prescribed field provide a lower bound, independent of control points.
    example = pd.read_csv(q / "HeaderLevels55.csv")
    example["corner_min_use"] = (
        math.sqrt(3) / 2 * 1.56 * 390.5 / cap * example.header_mm / example.jamb_mm
    )
    example["two_edge_actual"] = example.storey < 25
    check(example.corner_min_use.min() > 1, "mechanism")
    write(
        "Corner",
        example[
            [
                "storey",
                "header_mm",
                "jamb_mm",
                "mechanism_kN",
                "corner_min_use",
                "mech_jamb_use",
                "mech_edge_use",
            ]
        ],
    )


if __name__ == "__main__":
    main()
