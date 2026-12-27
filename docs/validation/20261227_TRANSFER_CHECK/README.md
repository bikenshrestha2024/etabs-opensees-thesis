# M0–M6 • What the utilization numbers mean

**Hold earthquake screening and full records.** Schedule 235303, M45, 550 × 1,000 mm main beams, 1,100 and 1,250 mm square columns, 600 mm plated walls with 564 mm total concrete, unribbed CHS 406.4 × 20 where present and fixed openings. This review preserves the analyzed buildings.

[PDF](../../../REPORTS/STUDIES/P36_Transfer_235303/ALL_LAYOUTS/TRANSFER/20261227_235303/Transfer.pdf) · [Word](../../../REPORTS/STUDIES/P36_Transfer_235303/ALL_LAYOUTS/TRANSFER/20261227_235303/Transfer.docx) · [Excel](../../../REPORTS/STUDIES/P36_Transfer_235303/ALL_LAYOUTS/TRANSFER/20261227_235303/Transfer.xlsx) · [Model identities](Test/Identity.csv) · [Case and member trace](Test/trace_ratios.py)

## Where the numbers come from

The schedule selects discrete reinforcement against an envelope shared across layouts. Of 1,786 beam zones, 576 exceed 99% on the saved bending check. Repeated common ratios are one set of design checks. They cannot give the order in which members yield during an earthquake.

| Governing example | Reported ratio | Quantity |
|---|---:|---|
| M1 brace 1232 | 88.67% | 6,396.63 / 7,214.37 kN, compression using the 3.567 m face length. The 4.841 m work-point sensitivity gives 93.53%. Confirm restraint. |
| Beam 802 at level 6 | 99.987% | Start-zone bending, away from the brace joint |
| Column 192 at level 24 | 99.027% | Axial and bending interaction beside a brace |
| Coupling beam X12, level 5, gap 14–16 | 99.965% | Required / provided diagonal steel area |
| Slab 345, level 1 | 99.307% | Long-direction top strip, 199.669 / 201.062 mm²/m, Ø8 at 250 mm |

See the [governing schedule](Test/Controls.csv) and [brace length comparison](Test/Length.csv). A dash for M0 and M2 indicates no steel braces. Damper legs have their own acceptance checks.

[NBC 105:2025 Annex B §§6.1–6.2](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=116) specifies a ductile mechanism for concentrically braced frames. Check tensile yielding or post-buckling resistance in compression while preserving the connections and adjacent framing. The factor on the seismic part of the axial and moment combinations is 1.1 × 1.25 × 2.0 = 2.75. The project cap is a separate assumption. Establish the applicable system classification for the mixed RC and steel outriggers and check each direction. Design damper supports for device actions and movement. Do not deliberately weaken a damper support to force early buckling.

## Decision by check

- [Twenty spans](Shear/README.md) at levels 13 and 25 clear the 28 additional shear flags with a 600 mm trial width at fixed actions under the capped assumption. The uncapped comparison still has 122 beam zones and 36 columns over. The lower residual-strength sensitivity also fails.
- [Brace and receiver](Receiver/README.md) geometry clears the axial envelopes. Contact and the steel load path into the RC members remain unresolved.
- [Coupling-beam anchorage](Rebar/README.md) and [tie alternatives](TieOption/README.md) still conflict at the jambs. No confinement credit has been added.
- [Plate, receiver and pin models](Test/README.md) ran in both engines. The wall transfer bound is sensitive to connector force concentration. The full model still uses shared wall and plate nodes. Independent interface slip, opening and cyclic concrete damage have not been qualified.
- [Floor comparisons](Flex/README.md) use 42 pairs of static models. The largest increase is 7.741% with the modeled membrane stiffness. Check effective cracked stiffness, collectors and connections separately.

## Slab modeling for the thesis

The [ETABS diaphragm](https://docs.csiamerica.com/manuals/etabs/Analysis%20Reference.pdf#page=75) and [OpenSees rigidDiaphragm](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/mp_constraint/rigidDiaphragm.html) idealizations concern in-plane compatibility. This model uses [ShellDKGQ](https://openseespydoc.readthedocs.io/en/latest/src/ShellDKGQ.html) for slab response and ties Ux, Uy and Rz at each floor to a retained node. Vertical displacement and rotations about horizontal axes permit slab bending. Check load sharing, mesh, openings and floor forces separately before claiming equivalence to a specific ETABS model.

- [Lu et al.](https://doi.org/10.1080/13632469.2017.1297269) use rigid floor constraints in the 141.9 m building example. The shell comparison concerns vertical components and coupling beams. [Xie et al.](https://doi.org/10.1061/9780784413616.148) address layered walls.
- [Batoz and Ben Tahar](https://doi.org/10.1002/nme.1620181106) give the plate bending background. [Masoudi and Khajevand](https://doi.org/10.1007/s10518-020-00907-y) address the slab contribution to beam overstrength.
- [Hybrid outrigger slab study](https://doi.org/10.1002/tal.2080) and [2026 diaphragm stiffness study for regular buildings](https://doi.org/10.1007/s10518-026-02623-5) motivate the stiffness sensitivity. Use [NBC §2.2.4(D) and (E)](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=35) for the project displacement and transfer checks.

## Before any new records

Develop one buildable joint and wall detail with a verified load path. Rebuild all seven models with the same rules for offsets, mass and stiffness. Recalculate gravity, second-order response, modal, static, spectrum and member envelopes. Verify the intended mechanism with concurrent action histories, including connection forces, brace shortening and buckling, beam and column rotations, wall strains and damper force, velocity, stroke and work. Only after the design checks pass should the earthquake windows precede full bidirectional Northridge. Physical device qualification remains open.
