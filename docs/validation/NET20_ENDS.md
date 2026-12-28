# M45 beam anchorage for CHS 406.4 × 20 mm

**Hold the brace connection for review.** The steel-only stud calculation is reproducible. It leaves the concrete force path and the embedment geometry open. No connection trial in this review changes the mass, wall stiffness, common reinforcement or NLTHA inputs of the NET20 study.

[Run the checks](../source/components/nbc105/net20_ends.py.md) · [Python implementation](../../components/nbc105/net20_ends.py) · [Base slotted tube study](../../components/nbc105/brace_end.py) · [Beam and column ends](CHS406_ENDS.md)

## Force paths and recorder identity

The program matches each native steel leg to its recorded object, solver tag, end nodes and basis. It checks the model hash and the individual analysis receipt entries before extracting the axial channels. It compares both tension and compression envelopes with the brace force table. A bay has two legs rising 3.8 m over half a 6 m span. M0 and M2 have no such pair. The M2 damper hardware needs its own connection checks.

Take axial tension as positive. Let L and R denote the simultaneous left and right leg forces. Let c and s denote the 3 m horizontal and 3.8 m vertical runs divided by the leg length. A pair puts H = −c(L − R) and V = −s(L + R) on the upper beam. With the work point 0.5 m above its centreline, the local moment is −0.5H. A common plate receiving both **feet** would see the opposite forces and an extra −3s(L − R) kNm about midspan. The two connection moments and the storey force couple must balance. Omitting this extra moment would understate the foot-collector demand.

Static actions are paired within the same recorded case. MRSM keeps the recorded preload and all four corners of the two independent axial bounds per case. Those corners are conservative comparisons. They cannot identify a simultaneous time-history peak. The IS initial sensitivity, ESM comparison and capacity sensitivity occupy separate rows. No NLTHA action enters these checks.

The lower collector is an intentionally separate trial. Two 4 m embedments cannot both fit end-to-end in the same clear span. A single centred 4 m plate also does not reach both feet. Each lower row gives independent foot actions and the wall or column receiving each leg. A separate local steel node and a verified route into the support core are required. Do not add peaks from different cases. The check does not assign either force directly to the 28 mm wall plate.

## Comparison of upper embedments

Both plates are centred in a 480 × 1,000 mm beam, 40 mm thick, with 19 × 160 mm headed studs on each face. The projected head diameter is 32 mm. Steel grade, welds and offsets come from the existing brace-end trial.

| Quantity | Original | Trial |
|---|---:|---:|
| Length × depth, mm | 4,000 × 800 | 4,250 × 660 |
| Grid on each face | 31 × 5 | 28 × 6 |
| Horizontal spacing, mm | 125 | 150 |
| Heights about centre, mm | 0, ±125, ±250 | ±40, ±116, ±228 |
| Smallest grid spacing, mm | 125 | 76 |
| Best shaft clearance to a 12 mm leg on a 75 mm grid, mm | −3 | 22 |
| Best projected head clearance on the same grid, mm | −9.5 | 15.5 |
| Plate alone, kN before displacement | 9.85 | 8.64 |
| Peak stud force in the pair target, kN | 59.48 | 52.96 |
| Steel use at the pair target | 0.956 | 0.851 |
| Cracked reference pryout capacity, kN | 6,084 | 6,216 |
| Cracked reference edge capacity perpendicular to edge, kN | 763 | 793 |

The elastic stud solution distributes direct H and V equally and adds (−Mz/J, Mx/J) at each stud. Use N, mm or kN, mm consistently. J is the sum of squared radii on **both** faces. The vector norm reaches its maximum at a group corner. Plate deformation, out-of-plane prying, local bearing and combined stud tension are outside this comparison.

The existing tube screen uses a 40 mm gusset, four 750 mm full-penetration slot welds and two 130 × 16 mm side plates. Its largest reported ratio is 0.948 for the slot base-metal check. This does not qualify a welding procedure or demonstrate cyclic fracture resistance, the available Whitmore width, tube-to-plate restraint, or free gusset rotation.

[NBC 105:2025 Annex B §§3.1 and 6.1.4, pp. 87 and 94](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=117) informs a separate sensitivity. The existing 1.1 × 1.25 × 345 MPa × gross CHS area gives 11,517 kN. The factor 1.25 here is the trial expected-strength ratio for the assumed tube specification. Verify actual product certification. Equation 3.1 concerns fillet-welded or bolted transfers. Applying this target to the entire slotted assembly is a conservative study choice. It does not decide whether Annex B governs this mixed building. The opposing expected compression of 10,470 kN uses the existing 3.567 m face length. The residual case uses 30% of this compression and a third case removes the opposing leg. See [ANSI/AISC 341-22 Table A3.2, §§F2.3 and F2.5](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf).

## Concrete, anchors and direct reinforcement

[ANSI/AISC 360-22 §§I8.3a and I8.3e, pp. 16.1-116–119](https://www.aisc.org/2022spec) distinguishes stud steel strength from the available strength when concrete shear breakout applies. The study uses the 0.65 LRFD factor and the 25% sensitivity of [ANSI/AISC 341-22 §D2.8, p. 9.1-35](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=89), giving 62.20 kN per shank. Section D2.8 lists specific systems. Confirm applicability to this receiver. The nominal spacing and length pass the 4d to 32d spacing and normal-weight shear-only 5d length screens. The 76 mm vertical pitch is exactly 4d and has no downward tolerance. The AISC user note explains how the dimensional provisions address pryout within their scope. The independent concrete comparisons below are sensitivity checks.

[ACI CODE-318-25](https://www.concrete.org/topicsinconcrete/318buildingcodeportal.aspx) §§17.1.2 and 17.1.6, pp. 253–254, limit applicability. A two-sided central plate requires review of anchor qualification, geometry and attachment scope. The calculation idealizes two independent 220 mm concrete leaves. It uses a hypothetical cracked 5,000 psi cylinder specimen. M45 is a cube designation. No equivalence has been assumed.

- The ideal pryout comparison uses a 150 mm effective embedment, 10 mm assumed head depth, 24√f′c hₑf^1.5 in inch-pound units, full projected group area limited by beam depth, ψa = 0.95, kcp = 2 and ϕ = 0.75. See Table 17.5.4.1, §§17.6.2.1–2, 17.7.3.1 and Table 21.2.1(n), pp. 266–271, 291 and 430.
- For the edge comparison, the favourable welded redistribution case places the shear on the farthest row. Take ca as 500 mm plus the largest vertical offset, Aᵥc = (grid length + 3ca) × min(1.5ca, 220 mm), Aᵥco = 4.5ca², ψh = max(1, √(1.5ca/220 mm)). Apply the 9√f′c ca^1.5 ceiling in inches and psi, cracked normal-weight concrete, ψa = 0.95 and ϕ = 0.75. Compare vertical demand with this capacity and horizontal demand with twice that capacity. The corresponding independent far-row steel check assigns the full translational resultant to just that row on both faces. See §§17.7.2.1, 17.7.2.1.3–4, 17.7.2.2.1–2 and 17.7.2.4–6, pp. 283–291. No favourable credit is taken for a slab or anchor cage. The comparison omits other edge truncation, eccentricity reductions and local moment interaction. It cannot establish acceptance.
- For direct reinforcement, sum positive and negative stud force components separately at each station and retain the largest directional sum on one face. The two fully developed legs of a trial US No. 5 Grade 60 hairpin give 148.93 kN under ACI §§17.5.2.1.2–5 and Table 21.2.1(k), pp. 263–264 and 430. The AISC alternative limits the same nominal reinforcement to 80.67 kN using 0.65 and 0.75. Keep the smaller nominal steel or reinforcement strength **at each individual anchor** for I8.3a(a). The AISC alternative requires development on both sides of the breakout surface.
- The revised target envelope requires up to 243.3 kN horizontally and 248.0 kN vertically per station per face. The AISC quantity comparison gives at least four hairpins in each governing direction at a critical station. This is a lower bound on force capacity. It gives no credit to existing hoops. Resolve the two reversal directions, stud contact, edge reinforcement, bends, full development on the required sides and interference before considering any credit. ACI §17.10.6 also requires the applicable seismic shear provisions. Additional studs alone cannot establish this load path.

## Beam cage trial and outstanding decisions

A trial central run of 56 links at 75 mm has its outer planes 2,062.5 mm from the bay midpoint. Each transition reaches the first link 50 mm from the actual support face in equal intervals no greater than 75 mm. The revised stud columns lie halfway between the central links. For a 125 mm stud pitch the residues on the 75 mm hoop grid are separated by 25 mm. Even the best phase gives only 12.5 mm between centrelines at the worst projected crossing. Interference depends on the inner leg actually crossing the shaft.

For the apex bottom bars, the trial reserves 25 mm beside each face of the 40 mm neck and 29 mm cover plus 12 mm hoop on the outside. Each half has 154 mm available. The search uses even rows and bar gaps at least the larger of bar diameter and 25 mm. It keeps both original zero-axial bending capacities, the bottom steel area and the project steel-ratio limits. For example, 12 bars of 32 mm in two layers can be screened against eight of 40 mm in two layers. The latter leaves 34 mm beyond the lateral allowance and just 9 mm above the projected bottom bars to the body of the plate. This small vertical gap remains a detailing concern. The tabulated straight 36d value follows the source schedule. Verify development at the actual termination.

The proposed cages require fresh shear, torsion, axial interaction, capacity hierarchy, confinement, continuity and joint checks. Transverse returns still have to cross or close around the gusset. No holes, field cuts or welding to beam bars are authorized. Keep this option separate until the plate, anchor reinforcement, support nodes, concrete behaviour, welds and cyclic performance are resolved. Include the net mass of any adopted connection and rerun the affected analyses.
