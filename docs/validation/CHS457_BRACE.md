# CHS457 brace buckling and end transfer

[Linear results](CHS457.md) · [Original forks and fixture](CHS457_CONNECTIONS.md) · [Code and replay](../source/components/nbc105/chs457_brace.py.md) · [Brace evidence](../../VIVA/14C_BRACE_EVIDENCE.md)

**Keep the CHS457 trial open.** A 457.2 × 19.05 mm tube can meet the supplementary highly ductile wall limit under the ASTM A1085 Grade A assumptions. The same nominal dimensions with the A500 Grade C assumptions exceed that limit. Verify the supplied product, measured thickness, certified properties and manufacturing route. No matching nonlinear building history or full-scale connection test is asserted here.

## What the saved forces establish

The [296 active legs](../../REPORTS/STUDIES/CHS457/Forces/Braces.csv) were checked at the full 4,841.49 mm pin length with K = 1. M0 and M2 have no active steel braces. The results below use the saved IS 800:2007 §§6.2 and 7.1.2.1 axial convention, curve b with imperfection factor 0.34, Fy = 345 MPa, E = 200 GPa and material factor 1.10. Each index takes the larger of the compression and tension checks. A500 C is a fixed-demand sensitivity. Rebuild the tower if the actual section properties change.

| Layout | Steel legs | ULS MRSM | ULS ESM | IS initial | A500 C ULS ESM |
| --- | ---: | ---: | ---: | ---: | ---: |
| M0 | 0 | — | — | — | — |
| M1 | 20 | 0.7473 | 0.9332 | 1.3945 | 0.99993 |
| M2 | 0 | — | — | — | — |
| M3 | 56 | 0.6498 | 0.7957 | 1.1885 | 0.85251 |
| M4 | 36 | 0.6667 | 0.8325 | 1.2308 | 0.89195 |
| M5 | 112 | 0.6280 | 0.7631 | 1.1396 | 0.81763 |
| M6 | 72 | 0.6389 | 0.7966 | 1.1789 | 0.85347 |

ULS MRSM is the linear design comparison. ULS ESM is supplementary at this height. The separate IS 16700:2023 §7.2(d) initial stability combination produces 60 nominal-wall leg indices above one. Its 1.2D + 0.5L ± 1.5E forces are reported to expose sensitivity. M1 brace 1232 has ULS ESM compression 7,068.62 kN against 7,574.20 kN nominal-wall resistance. Under the reduced-wall assumption the resistance drops to 7,069.14 kN. This leaves just 0.52 kN by this method. Peak nominal-wall gravity, factored gravity, SLS ESM and SLS MRSM indices are 0.09495, 0.12120, 0.53674 and 0.48471.

## Section and material controls

[NBC 105:2025 Annex B](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf), §§2.1–2.3, 3.1 and 6.1–6.2, printed pp. 86–87 and 93–94, is a conditional steel-system check in this mixed RC building. At 345 MPa the equivalent-grade route needs evidence of elongation ≥22%, 27 J Charpy energy at 0 °C, Fu/Fy ≥1.15 and the yield limit, as well as a plastic or compact section. Grade designation alone cannot supply this evidence. For the inverted V, Eq. 6.1.2 sets KL/r ≤ 6√(E/Fy) = 144.46. The nominal-wall leg gives 31.22. The X-brace lower bound does not apply to these legs. Confirm both directions, adjoining members under G + 2.75E and connection hierarchy separately.

| Quantity | [A1085 Grade A](https://steeltubeinstitute.org/resources/astm-a1085/) | [A500 Grade C](https://steeltubeinstitute.org/resources/astm-a500/) |
| --- | ---: | ---: |
| Design thickness (mm) | 19.0500 | 17.7165 |
| Expected yield multiplier Ry | 1.25 | 1.30 |
| D/t and highly ductile limit | 24.000 / 24.580 | 25.806 / 23.634 |
| Highly ductile index | 0.9764 | 1.0919 |
| Nominal thickness needed for that limit alone (mm) | 18.601 | 20.801 |
| Gross yield / full-length compression, IS screen (kN) | 8,224 / 7,574 | 7,672 / 7,069 |
| Gross yield / full-length compression, LRFD (kN) | 8,142 / 7,581 | 7,595 / 7,075 |

[ANSI/AISC 360-22](https://www.aisc.org/globalassets/aisc/publications/standards/a360-22w.pdf), §B4.2, printed p. 16.1-24, assigns nominal thickness to A1085 and a 0.93 multiplier to the A500 alternative. The LRFD comparison uses gross yielding under §D2 and nonslender flexural buckling under §E3. The thin-wall cut-off for this compression comparison is 0.11E/Fy. [ANSI/AISC 341-22](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=71), Tables A3.2 and D1.1a case 3, printed pp. 9.1-6 and 9.1-17, give the separate highly ductile brace limit 0.053E/(RyFy). A product-specific strength check and a local cyclic wall check answer different questions.

## Cyclic deformation and evidence

Use [ANSI/AISC 342-22](https://www.aisc.org/globalassets/aisc/publications/standards/a342-22w.pdf), §§C3.3a.1 and C3.4a, Eqs. C3-1 and C3-2, Table C3.4 row 4 and §C7.4a, printed pp. 32, 34, 38–39 and 98, as an existing-building sensitivity. With Fye = RyFy and the Chapter E stress at Fye, the A1085 trial gives elastic reference shortening 9.549 mm and extension 10.439 mm. The corresponding life-safety plastic amounts before connection adjustment are 36.777 and 23.953 mm. The reduced-wall scenario gives 31.491 and 20.572 mm. These are **plastic deformation amounts**. A total end shortening cannot be compared directly with them. The 1.1 expected-yield assumption in the [history helper](../../components/nonlinear_time_history/buckling_braces.py) must be reconciled against the actual product before comparing results. No existing history was reclassified.

The calculation uses 0.7n times the elastic reference, where n is 4.7 in compression or 2.8 in tension multiplied by (wall index)^−1.7 and [(KL/r)√(Fy/E)]^0.45. Review Table C3.4 note (e) and §C7 for the actual connection. For a concentrated spring the connection rotation can reduce the deformation allowed. Beam-column modelling requires a separate rotational evaluation. No gusset or pin rotation qualification is available. AISC 341 §F2.6c.3's alternative flexural target 1.1RyMp is 1,736 kN m for the nominal-wall trial. A single pin axis cannot guarantee rotation in both planes.

- Mohamed Elchalakani, Xiao-Ling Zhao and Raphael Grzebieta (2003), [Tests of Cold-Formed Circular Tubular Braces under Cyclic Axial Loading](<https://doi.org/10.1061/(ASCE)0733-9445(2003)129:4(507)>), *Journal of Structural Engineering* 129(4), 507–514, `elchalakani2003.pdf`. Eqs. (1)–(4), Tables 1–2 and Figs. 3–8 cover 20 fixed-ended C350L0 specimens, nominal length 2,820 mm, D/t about 19–56 and KL/r about 25–41. With nominal project dimensions and Fy the proxy λs = 33.12, λc = 0.413 and yield displacement = 8.352 mm. The paper uses measured properties. Its proposed λs limit of 50 in this λc band cannot qualify this larger pin-ended tube. Repeating amplitudes three times reduced S7 ductility from 3.54 to 2.56. Global buckling, end folds, central hinging and cyclic tearing require distinct observations.
- Gilberto Martinez-Saucedo, Jeffrey A. Packer and Constantin Christopoulos (2008), [Gusset Plate Connections to Circular Hollow Section Braces under Inelastic Cyclic Loading](<https://doi.org/10.1061/(ASCE)0733-9445(2008)134:7(1252)>), *Journal of Structural Engineering* 134(7), 1252–1258, `martinez-saucedo2008_2.pdf`. Tables 2–4 and Fig. 7 show the importance of slot geometry, shear lag and protocol. The 1.20 AgFy result used a modified protocol. The present unslotted transition takes no such strength increase.
- Dawn E. Lehman, Charles W. Roeder, David Herman, Shawn Johnson and Brandon Kotulka (2008), [Improved Seismic Performance of Gusset Plate Connections](<https://doi.org/10.1061/(ASCE)0733-9445(2008)134:6(890)>), *Journal of Structural Engineering* 134(6), 890–901, `lehman2008_2.pdf`. The 13 HSS tests in Tables 1–2, Figs. 4 and 14 and Eqs. (3)–(5b) link the connection hierarchy and gusset yield region to rotation. Their elliptical clearance cannot specify a fork gap or an RC anchorage length.

## Replacement end and seat trial

Under AISC 341 §F2.3 expected tension and compression are each 11,308 kN for A1085. The residual compression upper scenario is 3,392 kN. Use the [original fixture](CHS457_CONNECTIONS.md) for those equilibrium cases. For a more severe detail comparison the following checks use the larger of all recorded leg actions and the existing 1.1 × 1.25 × FyAg target, 12,439 kN. This nominal-yield substitution exceeds the result using the design yield resistance in NBC Annex B Eq. 3.1. The adjacent-member factor 2.75 applies to earthquake effects separately.

1. **Replace the peripheral fillet concept.** Its optimistic 2,687 kN gives index 4.63. Test an unslotted, matching-wall full-penetration butt weld into a machined transition thickening inward to a 50 mm annular shoulder. NBC §3.1(b) addresses butt-weld overstrength. AISC 360 Table J2.5, pp. 16.1-131–132, leaves the normal-force strength governed by base metal. A cap T-joint cannot inherit this result. Specify matching consumables, transition geometry, toughness, procedures and inspection for separate verification.
2. **Resolve eccentric transfer.** The two 250 mm pin assemblies have 222 mm centre spacing. For a 60/40 split, offset is 22.2 mm and secondary moment is 276 kN m. The shoulder elastic edge index is 0.777, the lug diagnostic 0.953 and the pin diagnostic 0.821. The thin tube edge exceeds the elastic comparison at 1.850. Expected yielding at a deliberately amplified target requires locating and qualifying the inelastic region. Thickening the receiving shoulder alone cannot protect the weld vicinity. Loss of one path raises the lug index to 1.589.
3. **Spread the vertical action.** The trial closed jacket has 3,000 × 480 mm opposed bearing faces with 100 mm spreader plates and two 80 mm webs of 950 mm effective depth. Assume uniform pressure along the length with linear transverse variation from eccentricity. The transverse strip uses peak pressure over a 560 mm simple span. Each longitudinal web carries its assigned share of horizontal force and vertical spreading moment Vℓ/8. The web index combines peak normal and shear stresses conservatively. Concrete bearing uses 0.65 × 0.85 × 0.75 × assumed cylinder strength per the [earlier sensitivity](CHS457_CONNECTIONS.md). Reversal requires the opposite bearing face to engage.
4. **Retain the failed cases.** At 60/40 a single leg produces 9,763 kN vertical, 8.66 MPa maximum pressure, 0.836 bearing use at 25 MPa, 0.656 strip and 0.848 web indices. For two same-sign legs, pressure reaches 17.32 MPa, bearing use reaches 1.194 even at 35 MPa and the web reaches 1.341. This adverse pair is hypothetical. Balanced opposite actions require 15,416 kN horizontal transfer. No friction credit, anchorage resistance or proof of the assumed pressure distribution is supplied.

### Sensitivity to the assumed bearing length

The [second seat in the collector table](../../REPORTS/STUDIES/CHS457/Brace/Collector.csv) increases the bearing length to 3,750 mm, the transverse plates to 120 mm and the two webs to 140 mm. It keeps the assumed effective web depth of 950 mm. The strip span increases to 620 mm and the moment on each web increases with the contact length. Over the eight load and sharing scenarios the peak web and strip indices are 0.917 and 0.894. The maximum concrete bearing index is 0.956 at assumed 35 MPa cylinder strength and 1.338 at 25 MPa. Neither assumed strength constitutes a project cylinder test.

**Do not adopt this seat from the indices alone.** With two full-width plates and two webs at 7,850 kg/m³, the rectangular steel envelope weighs 13.20 tonnes per seat before attachments. Its load and stiffness are absent from the saved cases. Resolve physical space, transfer into the column and wall, reversal and the thin tube edge before any reanalysis. The adverse pair is an envelope. Estimate actual simultaneous demand from paired signed leg records on the same CHS model.

**Disposition.** The jacket is a local feasibility test. Its steel mass, stiffness, depth and interfaces with the floor slab and joint were excluded from the tower. Leave the detail open pending a continuous horizontal collector into the column core, a reversal-capable anchorage, verification of local yielding and cyclic rotation, interference checks and matched signed time histories. Recompute global demands if any detail changes the model.
