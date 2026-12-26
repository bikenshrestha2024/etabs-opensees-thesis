# CHS457 chevron joint and one-pin alternative

[Connection model](../source/components/nbc105/chs457_end.py.md) · [Case-by-case actions](../../REPORTS/STUDIES/CHS457/End/Actions.csv) · [Critical cases](../../REPORTS/STUDIES/CHS457/End/Checks.csv) · [Detail limits](../../REPORTS/STUDIES/CHS457/End/Detail.csv) · [Previous twin forks](CHS457_BRACE.md)

**Disposition.** Retain the concentric one-pin concept as a research alternative. No bracket or connection stiffness was added to the tower. The diagnostic indices below depend on assumed steel, a released work point and a concentric load path. They do not establish a constructed connection, cyclic capacity or force transfer into the RC members. M0 and M2 have no active CHS braces.

## Which forces reach the common support?

The original trial contains 296 active CHS legs meeting at 148 chevron apices. Each joint has 46 cases. The reader checks the recorded model identity, each element's two-node force array and each leg's axial envelope before writing 6,808 pair rows. It retains end shear in the applied support force. Taking the two worst leg values from different static cases would lose cancellation and exaggerate some support forces.

For each signed static case, the force on the joint is the negative sum of the two global J-end resisting forces. For MRSM the signed preloads add once and each scaled component magnitude contributes to the upper bound. Separate component peaks need not occur together. The available spectrum arrays have already undergone modal combination. The MRSM vertical bound therefore gives no evidence of a simultaneous large vertical pulse. Recombine signed paired modal actions before CQC for a sharper estimate when those arrays become available. Paired records in a future matched CHS history require a common time index and both leg signs.

| Original CHS457 check | Peak leg axial kN | Apex along frame kN | Apex vertical kN | Apex transverse kN | Pin index | Neck index |
|---|---:|---:|---:|---:|---:|---:|
| Full D + L | 719.2 | 697.8 | 293.3 | 0.0 | 0.052 | 0.088 |
| Factored gravity | 918.0 | 895.9 | 370.7 | 0.0 | 0.066 | 0.113 |
| ESM ULS | 7,068.6 | 8,495.1 | 375.3 | 10.5 | 0.507 | 0.868 |
| ESM SLS | 4,065.3 | 4,913.2 | 467.5 | 3.6 | 0.292 | 0.499 |
| MRSM ULS bound | 5,659.9 | 6,757.7 | 8,651.5 | 0.03 | 0.406 | 0.695 |
| MRSM SLS bound | 3,671.3 | 4,411.0 | 5,067.2 | 0.01 | 0.263 | 0.451 |
| IS §7.2(d) initial sensitivity | 10,562.2 | 12,749.0 | 504.7 | 23.7 | 0.758 | 1.297 |

The ULS ESM horizontal peak occurs at M1 apex 3938 in `ESM_ULS_E_Y_NEG_PARALLEL_YEminus`. The first two steel indices are simple pin and gross-neck diagnostics under the largest individual end force norm. They cannot qualify loads acting along the pin axis or transverse restraint. Apex force cancellation does not reduce individual pin demand. Preserve the preceding [collector sensitivities](../../REPORTS/STUDIES/CHS457/Brace/Collector.csv), including the 15.42 MN horizontal hierarchy case and the separate two-leg compression or tension envelope.

## Detail tested at fixed work points

The trial tube has 457.2 mm outside diameter and a 19.05 mm nominal wall. Use the product basis and expected-strength caveats in the [brace review](CHS457_BRACE.md). A trial integrally formed eye ends in an equal-wall tubular neck. The shop joint is a concentric circumferential complete-joint-penetration butt weld with matching filler at the neck. An internally thickened 40 mm annular shoulder feeds the eye. No slot, rib, parallel fillet or second force-sharing fork is credited. The shoulder and the eye need a real transition profile, toughness and thickness-specific material certificates.

The bearing concept uses a 330 mm pin, 331 mm bore, one 160 mm eye and two 80 mm cheeks with 5 mm side gaps. Plate width in the force plane is 590 mm. Minimum clear end length beyond the bore is 180 mm. The through-stack dimension is 330 mm before retainers. The existing rectangular pin-connected plate calculation uses assumed Fy 345 and Fu 450 MPa and checks gross yielding, net rupture, shear rupture, projected bearing and edge dimensions. The assumed 1 mm diametral clearance leaves little allowance for fabrication or wear.

A centred 12,439.1 kN trial force gives 777.4 kN m from a point load on a simply supported pin spanning 250 mm between cheek centrelines. The peak elastic bending stress is M/(πd³/32). The transverse shear proxy is 4/3 times the average over two shear planes. Combining these noncoincident maxima by the von Mises expression and dividing by 0.9Fy gives 0.892. The eye and paired cheeks each reach 0.889. The annular shoulder reaches 0.764 and the thin neck 1.528 on the gross elastic screen. The prior unbalanced twin-fork neck index was 1.850. Seating does not guarantee centring. Qualify pin contact, cheek flexibility, pin retention and cyclic uneven load distribution.

**Apex fit remains open.** Two hardware assemblies cannot occupy the same work point. As a bounding example, the nose projects about 446 mm horizontally and 454 mm vertically from its pin using the 3.0 by 3.8 m leg slope and a rectangular eye. Each pin would need roughly 720 mm setback along its own centreline just to separate the bounding boxes at the common apex. That leaves the surrounding concrete, clearance, lower joint and rotation envelope to resolve. Do not shorten the brace or claim a higher buckling capacity based on that setback. A real arrangement must keep the analytical line of action, account for rigid offsets, connection mass and deformability, and recalculate the tower and joint demands.

## Why the weld and steel checks differ

[NBC 105:2025 Annex B §§3.1(a)–(d), printed p. 87](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=109) distinguishes full penetration butt joints from the overstrength equation for fillets and bolts. Subclause (b) deems the former to meet the overstrength criterion. This does not provide extra base-metal capacity. Retain the previous 1.1 × 1.25 × Fy × Ag guard for comparison of the receiving hardware. Its gross nominal force convention is conservative relative to using a reduced design yield stress. It is neither measured demand nor a mandatory elastic check of the yielding tube at the butt weld. Keep Annex B as a separate sensitivity in this RC system.

- [ANSI/AISC 360-22](https://www.aisc.org/globalassets/aisc/publications/standards/a360-22w.pdf), §§D5 and J7, pp. 16.1-35–36 and 16.1-148, and Table J2.5, p. 16.1-131. The tension check applies to the pin-connected plates. Local compression buckling and the complete load transfer to the RC connection remain open. Matching weld metal with a CJP groove weld leaves normal strength dependent on base metal.
- [ANSI/AISC 341-22](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf), §§F2.3 and F2.6c, pp. 9.1-74–76 for the brace-connection clauses. Check tension and compression separately. Accommodate brace buckling by verified rotation or the specified flexural path. One pin supplies only one rotational axis. The trial does not qualify out-of-plane buckling, low-cycle fracture or weld demand-critical status.
- [Martinez-Saucedo, Packer and Christopoulos (2008), Tables 2–4 and Fig. 7](https://doi.org/10.1061/(ASCE)0733-9445(2008)134:7(1252)) study gusset connections to circular braces under reversed loading. Their slotted specimens do not establish the capacity of this unslotted eye. [Steel Tube Institute, Full-Capacity Welds](https://steeltubeinstitute.org/resources/full-capacity-welds-cjp-vs-fillet-vs-fillet-reinforced-pjp/) explains development relative to the attached HSS wall.
