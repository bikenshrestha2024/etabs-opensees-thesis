# Fixed openings • plate and rib decision

**Two studies are active.** GitHub main at d3c9252f includes [Claude’s 28 mm plated model](../../REVIEW_MAIN/09_ENGINEERING_QA/08_WALL_STEEL_PLATES/README.md). Its 600 mm walls leave 286 mm on each side. The reported M1 nonlinear estimate of peak pier use changes from 1.06 at 25 mm to 0.95 at 28 mm. That estimate used extrapolated records. A completed Kobe result on that study’s 25 mm variant had a worst pier use of 1.14. The [earlier M1 brace comparison](20261225_SHS350x16_R90x14_SIZES/README.md) gives a Gorkha shortening ratio of 1.01 with the initial coupling bars. Those are separate trials. They preclude selecting either final thickness or the rib detail from the linear table alone. The explicit boundary study below retains the requested 25 mm. The P28 model uses its original plate with no added P25 steel.

The seven P28 payloads each contain 3,200 plated wall panels. The 200 original coupling patches per layout and 7,000 slab panels have no added steel. Their [Revit layers](R90_REVIT.md) share the R90 leg positions. These checks compare placement only. Claude’s history runs are independent.

**Research basis for M0–M6.** Retain one 25 mm steel web on the 600 mm wall mid-plane and four 90 × 14 mm external longitudinal ribs on each inverted-V SHS 350 × 350 × 16 steel leg. Keep every opening, 600 × 1,500 RC coupling beam and FVD axis fixed. This is a controlled comparison. Neither the primary member force envelope nor the elastic buckling result gives permission to fabricate or to declare a composite system qualified.

[Dashboard and numerical results](../../REPORTS/STUDIES/R90/Standalone/Plate25/Boundary/README.md) · [Clause calculations](P25_BOUNDARY_CLAUSES.md) · [Base P25](P25.md) · [Earlier sensitivity](P25_H6.md) · [Revit exchange](../source/components/ui/p25_boundary_ifc.py.md)

## What to put where

The coordinate system is the saved R90 model in metres. All CSV dimensions with an _mm suffix are millimetres. Z increases up. The same steel geometry applies wherever a given member type occurs.

| Part | Position and extent |
|---|---|
| Two X walls | Y = 6, 12. Physical RC legs X = 6–8, 10–14, 16–18. Each opening stays 2.0 m wide with 2.3 m clear height. Embedded vertical axes X = 6, 7.7, 10.3, 12, 13.7, 16.3, 18. |
| Three Y walls | X = 6, 12, 18. Vertical axes at Y = 6, 8, 10, 12. Each return shares one intersection box with the X wall. |
| Boundaries | Six 450 × 450 × 40 filled boxes and fourteen 450 deep × 340 wide I-sections with 25 webs and 40 flanges. Horizontal built-up sections 420 deep × 240 wide with 100 webs and 22 flanges stop at the vertical faces. See the linked clause review for rejected and heavier trials. |
| Net steel webs | Centre the 25 mm web on each wall axis, ±12.5 mm. Away from boundaries this leaves 287.5 mm of RC per face. The clear X width is 1,250 and Y width is 1,550. The horizontal member axes start at Z = 0.30, 1.90, 3.50 then every 1.90 to 94.70. Clear plate heights are 1,180 on the lowest two tiers and 1,480 elsewhere. The 850 panels exclude openings. The reference continuous plate must be removed before placing this alternative. |
| Connectors | Trial headed studs on **both** faces, 19 × 180 with 32 × 10 head. Grid centred in clear panels, 10 or 13 columns and 10 or 12 rows per face. 234,824 studs per building. This is a geometric trial, with no approved weld, cyclic or breakout detail. |
| Brace ribs | Local section U and V follow each leg. One 90 mm radial projection × 14 mm thick plate centred on each outside face. Centroids (±220,0) and (0,±220). Steel reaches ±265. Rib tips must develop into a designed end connection. No ribs on damper lines. |
| Damper axes | Cd = 5,200 kN(s/m)^0.4, α = 0.4, K = 362,478.461 kN/m in the retained sizing study. Both ends, operating range and force/stroke rating still need dynamic verification after any wall change. |

## Why retain those two dimensions

The [existing thickness sweep](../../REPORTS/STUDIES/R90/Standalone/Plate25/Details/Sensitivity.csv) changes both distributed plate stiffness and mass. Across seven layouts the peak MRSM ULS drift was 0.758% at 20 mm, 0.752% at 25 mm, 0.747% at 30 mm and 0.771% at half the 25 mm plate stiffness. The improvement from 25 to 30 mm is about 0.005 percentage points. Increasing thickness also raises the expected yielded plate action transferred to boundaries. These four drift comparisons cannot optimize a connector, and the other thicknesses have no equivalent signed member review here.

A 90 mm outstand has b/t = 6.43. At 100 mm this rises to 7.14. Using A572 Grade 50 plate, assumed Ry = 1.1 and Fy = 345 MPa, the illustrative highly ductile outstanding element limit is 6.89. The first passes that **analogy** and the second exceeds it. A radial stiffener is a custom element. The seismic brace table has no automatic provision to halve the HSS wall width. AISC 341-22 Table D1.1a Cases 1–2 (pp. 9.1-16–17) and Commentary F2.5a (p. 9.1-310) identify the distinction. [AISC Commentary](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=364)

| Material hypothesis | Design t | Uncredited flat b/t | Highly ductile limit | Moderately ductile limit |
|---|---:|---:|---:|---:|
| A500 Grade C | 14.88 | 20.52 | 13.73 | 16.05 |
| A1085 Grade A | 16 | 18.88 | 14.00 | 16.37 |
| Built-up A572 Grade 50 box | 16 | 19.88 | 14.92 | 17.45 |

All three uncredited wall screens exceed the tabulated limits. A centred rib could partition the flat only with demonstrated restraint. Mill specification, local plate stability, load introduction, weld development, applicable protected zones and cyclic deformation must be checked. The gross sharp-corner R90 section has A = 26,416 mm² and I = 522,059,045 mm⁴ on each principal axis. The OpenSees stiffness uses 210 GPa. The separate AISC flexural-buckling comparison uses 200 GPa per the Specification and the full pin distance with K = 1. The IS comparison also uses full pin distance and imperfection 0.34 for welded ribs, 0.49 for the unreinforced trial. The saved model also reports a shorter assumed clear brace length. Do not treat the 0 or 100 mm alternatives as rerun structures. They reuse R90 forces. Torsional buckling, effective area, built-up behaviour, gussets and connection fracture remain separate.

## Extent of verification

1. The quantity ledger counts each intersection once, assigns half its weight to each crossing wall, counts actual trimmed web steel, trial frame and two-sided studs, then subtracts displaced concrete. Total 201.76949 m³ steel per tower before welds and attachments. At 77.0085 and 24.992618 kN/m³ for steel and concrete, net addition over the RC reference is 10,495.218 kN. The corresponding seismic increment is 10,355.340 kN after fixed-base allocation. The continuous P25 reference already added 4,200.282 kN dead. Never add both increments. Retain original centreline volumes. Exclude optional corner closures, gussets, end cuts and revised reinforcement weight. These require a new takeoff if adopted.
2. Each pier/storey distributes net weight through the previous wall mesh to its four-node shell corners. There are 32 physical supports. Full D + L, NBC seismic weight, IS 16700:2023 §7.2(d) initial P–Δ and the signed NBC load combinations remain distinct. OpenSeesPy solves gravity, initial sensitivity, ESM and MRSM in both limit states with explicit coupling beams. Force matching compares an independent first-order member domain against the same ESM reference. Retain ULS ESM as comparison. See [P25 procedures](P25.md). Native Tcl checks gravity only in this batch.
3. This isolates the **weight** of the additional steel. The building uses continuous 25 mm shells with P25 reference stiffness, perfect compatibility and no discrete frame, anchor slip or end cut. The original saved P25 sibling has different nodal weights by construction. Source equality is not claimed. The section screen divides the reference steel cut by 0.90 × 0.6 Fy × t × net clear width. Across one horizontal cut use X 1,250 or 2,500 and Y 4,650 mm. Vertically stacked tiers are in series. No RC shear is added to steel resistance. RC shear tables use the earlier 575 mm net web assumption. Re-evaluate all cuts for a model with realistic frame joints, setbacks, stiffness, composite transfer and active RC before design acceptance.
4. [Buckling and restraint study](../source/components/nbc105/p25_restraint.py.md) and [joint study](../source/components/nbc105/p25_joints.py.md) address different failure mechanisms. Elastic stability presumes effective boundary restraint. AISC 341-22 §§H6.3–6 require the expected web yield action plus active RC at design displacement, qualifying boundary and splice details, all-edge transfer, local inelastic tension and collective anchor shear. The closure at each outer corner, embedded core clearance, hoop paths, roof bars, diaphragms and foundation development still require design. An IFC without intersections cannot resolve those checks.
5. The [OpenSees plane-stress quad](https://openseespydoc.readthedocs.io/en/latest/src/quad.html) coupon models a 25 mm steel plate and the two symmetric leaves as a combined 575 mm layer at half concrete modulus. Two in-plane [zeroLength](https://openseespydoc.readthedocs.io/en/latest/src/ZeroLength.html) spring directions at paired stud locations carry the full expected steel shear target between a horizontal rigid RC top platen and a fixed steel base. This forces all transfer through studs. Each face carries half by symmetry. The target bounds the lesser of the steel and RC expected shear from above. Per-stud stiffness 25, 100 and 400 kN/mm is an assumption. Refining each interval from two to four subdivisions changes peak shank force by up to 2.45%. At 100 kN/mm peak individual shear use ranges from 1.28 to 1.55. This is a linear concentration warning. The imposed test does not measure a building slip, nonlinear cyclic resistance, out-of-plane tension or simultaneous failure.
6. The untrimmed IFCs overlap at 10, 10 and 20 steel legs in M1, M3 and M5. Maximum required distances along the analytical axes are 584.78 mm for the tube and 698.78 mm for a rib. The separate 850 mm lower-end trial clears the modelled hosts. That gap requires a load-bearing connection. A shortened or discontinuous section cannot retain full rib stiffness without verification. Keep original and alternate hosts mutually exclusive. Damper axes remain proxies. Previous roof reinforcement is included to show where a new detail is needed.

## Source selection

Primary standards reviewed for this decision are the supplied [AISC 341-22](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=179) and [AISC 360-22](https://www.aisc.org/aisc/publications/current-standards/aisc-360/), American Institute of Steel Construction, *Seismic Provisions for Structural Steel Buildings* and *Specification for Structural Steel Buildings*. See 341 Tables A3.1–2, D1.1a, §§F2.5, H6, Commentary Fig. C-H6.2 and 360 §§B4.1–2, D2, E2–7, G2, I2–I8, J2–J4 and J10. The E3 flexural comparison uses pp. 16.1-40–41. Full section material, seismic system and connector qualification is pending. No assumed DOI for standards.

The supplied AISC 303 covers standard practice. AISC 207 and 420 concern certification and protective coating. P901/P902 are companion examples and tables. RCSC 348 (2020 and 2025) concerns bolted joints, 358 covers prequalified moment connections and 342 addresses existing buildings. None qualifies this welded composite joint by analogy. AISC 313/370 (2021 and 2025) cover stainless steel and N690 covers nuclear facilities. Those scopes were screened and excluded from this carbon-steel building decision. No PDF is redistributed. NBC 105:2025 is the project basis with IS initial P–Δ. US provisions supplement the research comparison.


## How to reproduce

Open a retained R90 model in the direct workflow. Both Studios offer **Run beam model…** and **Plate & ribs · C-H6.2 · Revit** in the study dock. In the Tk standalone linear panel, **Run boundary trial…** starts a fresh M0–M6 queue. The separate results button opens the latest complete matching dashboard. Controls operate on verified files. The native model tree remains a view of the saved reference. Regenerate the verified explicit-beam exports if the model has changed.

From the repository root, run the following with the project Conda interpreter to reproduce the GUI queue. It writes a new timestamped folder beside the retained Boundary25 report. Use the native executable under the project's native-opensees/04ed155c/bin and Tcl 8.6. Work in a fresh process because the coupon resets its own OpenSees domain.

```python
from pathlib import Path
import os
import subprocess
import sys

from components.nbc105.p25_boundary_run import queue_plan

study = Path("../outputs/Common480_SHS350x16_R90x14").resolve()
folder, jobs = queue_plan(study)
env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
           MKL_NUM_THREADS="1", PYTHONUTF8="1")
for label, args in jobs:
    print(label, flush=True)
    subprocess.run([sys.executable, "-X", "utf8", "-u", *args], env=env, check=True)
print(folder / "index.html")
```

The seven Python runs, seven Tcl gravity comparisons and fourteen first-order member extractions precede the gravity parity and combined review jobs. Compression follows completed solves. A failed job leaves its output for diagnosis. No NLTHA runs or substitutions in the shared schedule occur. Do not mix scripts from different batches.

- [Steel geometry](../../components/model/p25_boundary.py) builds disjoint rectangular strips, names and centres in mm. [Mass and queue](../../components/nbc105/p25_boundary_run.py) uses tonnes, kN and m for the whole building. [Rib calculations](../../components/nbc105/p25_ribs.py) use extracted axial forces with fixed-length alternatives.
- [Coupon](../../components/nbc105/p25_slip.py) runs separately. [Release report](../../components/nbc105/p25_boundary_review.py) validates the sealed member tables, allocation, fingerprints, layout counts, parity and verification files. [Regression coverage](../../tests/test_p25_boundary.py) includes inventory, mass, coupon equilibrium, wrong-profile rejection, stale pages and the 30-job queue.
- The private full case, time histories, model exports and IFC files remain on the workstation. The public package contains calculation tables, leg positions, geometric checks and reproducible procedures. Link one host and the common steel and stud layers once in Revit. A trial-cut host replaces the corresponding full host for inspection only. Verify units, origins and levels in the receiving project.


## Revised diagonal bar centres

The first updated-mass replay brought four ULS ESM coupling entries above unity. M5 had two 13.7 m soffit cases at 1.002930. M6 had two roof cases at 1.003372. Keep the original checks in review/Proposed_checks.csv. The [separate replay](../../components/nbc105/p25_boundary_diagonals.py) uses the same 49 signed cases per layout, 25 paired demands including gravity once, and the same number and diameter of bars. It replaces the coupling **force** entries only. Nominal rise is the vertical difference between diagonal group centres at the two clear opening faces, measured across 2,000 mm.

| Zone | Bars per diagonal | Rise mm | Angle to horizontal | Peak revised use | Peak at −2 mm |
|---|---|---:|---:|---:|---:|
| Ordinary | 14 D36, 2 × 7 | 694 | 19.1368° | 0.996736 | 0.999042 |
| Roof | 24 D25, 3 × 8 | 294 | 8.3626° | 0.990088 | 0.996661 |

Read the 2,100 rows of Rise.csv by layout, member and offset. The §5.5 diagonal area check includes equivalent shear from bending and the adopted axial term. The latter is an equilibrium interpretation documented in [the coupling guide](../source/components/nbc105/p25_coupling.py.md). The ±2 mm variation is a numerical sensitivity. It does not establish construction tolerance or prove an anchorage through steel. Ordinary face reserve falls to 1.29 mm at the upper perturbation. The nominal roof side reserve is just 0.5 mm. No informal reduction in cover, moved openings, weakening of the VBE or yielding of connectors has been credited.

The original 700 short-arm proportions and 56 roof ends remain detailed design matters. The proposed nominal changes have no stiffness or weight effect in this elastic replay. Changed diagonal geometry or steel detailing in a nonlinear material needs a separate update by the nonlinear analyst. The GUI, both Studio adapters and published tables retain the first schedule with a separate revised result.

## Anchorage decision after the 3D check

**Reject the straight extension through the proposed jamb steel.** The [bar-by-bar test](../source/components/ui/p25_rise_ifc.py.md) found vertical boundary steel in the path of all 2,688 ordinary bars and 192 roof bars. Each also triggers a stud envelope alert. These 2,880 paths describe the common 100 openings in one building. Repeated rows in Layouts.csv describe the same detail. Do not add the earlier 192 of 360 roof segment contacts to these counts. The two studies have different geometry and counting units.

In Revit link one host, the common steel, studs and **Rise.ifc** using the same origin. Hide the previous cage before comparison. Look up the IFC GlobalId in [the contact register](../../REPORTS/STUDIES/R90/Standalone/Plate25/Boundary/IFC/Rise_contacts.csv) for bar coordinates, intersected steel and stud tags. The 3D checks use bounding envelopes, so individual stud alerts need confirmation. The continuous jamb flange already blocks the proposed development path. A reviewed alternative must transfer the diagonal force into or around the jamb, develop the bars, preserve joint resistance and maintain the original clear opening. Do not cut the flanges or studs using a clash distance. The provisional 3D detail has no design release.
