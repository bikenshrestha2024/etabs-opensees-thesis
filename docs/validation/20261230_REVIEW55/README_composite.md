# Review 55 · Coupling beams with the central plate retained

**The available 1,920 mm does not develop the required bearing in M45.** A pair of steel links meeting new steel boundary posts can clear the saved beam-section comparisons. That route requires a different wall boundary, interrupts the existing RC cage and increases the forces the wall must receive. Keep both alternatives out of the active models. The 1,200 mm depth limit applies to main beams. The coupling study retains the original 1,500 mm header as the opening datum.

## Why two embedded sections still run out of bearing length

The two 2 m openings on each X wall each have a 2 m outer pier and half a shared 4 m middle pier. Cover and end reserve of 40 mm each leave 1,920 mm. For 2,000 mm clear span, g = 2,080 mm. The screening basis is 36 MPa specified cylinder strength from the project's 0.8 × M45 convention, β₁ = 0.79286, Fy = 345 MPa and Ry = 1.1 for Grade 50 plate. See [AISC 341-22, §§H4–H5 and commentary C-H4.4](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=445).

The H5-1M bearing expression is proportional to bw⁰·⁶⁶ bf⁰·³⁴. For each flange no wider than its own wall strip, the product is at most bw. Hence the total for any number of nonoverlapping strips is bounded by the entire wall width. The script also checks the equivalent full-width calculation and the independent US customary equation. Rounding the two coefficients changes strength by less than 0.1%. It would be incorrect to assign the same 600 mm of concrete twice.

Even a hypothetical 600 mm flange bearing on the entire 600 mm gross wall, without plate, reinforcement or gaps, gives only **6,316.11 kN** at 1,920 mm. A bare steel link sized exactly for 5,100.783 kN factored shear needs at least 1.1 × 1.1 × 5,100.783 / 0.9 = **6,857.72 kN** expected transfer. The ideal minimum embedment is 2,038 mm. Changing steel depth cannot overcome this bound at the same saved shear and specified concrete strength. H5-1M is compared directly with expected strength. No additional resistance factor was applied to H5 bearing.

| Central plate mm | Net strip each side mm | Maximum flange per strip mm | Pair capacity at 1,500 mm kN | At 1,700 mm kN | At 1,920 mm kN | Minimum length at peak mm |
|---|---:|---:|---:|---:|---:|---:|
| 36 | 282 | 128 | 3204 | 3830 | 4539 | 2609 |
| 55 | 272.5 | 118.5 | 3051 | 3647 | 4322 | 2708 |
| 80 | 260 | 106 | 2848 | 3405 | 4035 | 2856 |

The projected flange width deducts the largest 92 mm wall face zone in the T1 schedules, a separate Ø12 inner return and two 25 mm clear gaps from each net half. The 92 mm zone already accommodates the outside cover and reinforcement. These are optimistic geometric allowances. They do not provide bending space, tolerance or a load path through the actual horizontal bars. No reduction in Le was taken for optional transfer bars. Straight development above the upper flange remains an issue at the roof. [AISC 341-22, commentary H5.5c](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=451).

## Concrete encasement

One 600 × 1,200 mm encasement around two welded I sections 900 × 118 × 16 × 80 mm, or 900 × 105 × 16 × 80 mm for the 80 mm plate, was checked separately. Dimensions are depth × flange width × web × flange thickness. The assumed Fe550 reinforcement comprises two-leg Ø12 hoops at 125 mm, 40 mm clear cover and 18 Ø16 longitudinal perimeter bars, four per top and bottom row and five intermediate per side. The 1,140 mm effective depth leaves 150 mm gross encasement above and below the steel. Two Ø12 legs give 226 mm² per tie, or 0.302% of width times pitch. The 180 mm side spacing and 160 mm horizontal spacing are below 300 mm. Longitudinal bars terminate in the beam and receive no strength credit. The clear-span cage does not demonstrate that jamb reinforcement can continue past the embedded ends.

H4-6M gives 6,045.85 kN design shear for the **entire** encased member. Counting concrete and ties once, H5-5 gives 8,423–8,800 kN expected shear. The calculation converts the US customary expression to MPa and mm. The concrete term uses 0.08√6.894757293 × √(1.3 f′c) × bwc × dc in N. The transverse-bar expected-strength multipliers of 1.0 and 1.25 test sensitivity. Neither is asserted as a prescribed Fe550 value. G2.6d plastic equilibrium uses ±Ry Fy in the steel shapes and 0.85 × 1.3 f′c in the compression block, removing displaced concrete. The two composite flexural limits exceed the respective shear limits. The lowest transfer ratios are **1.951** at 55 mm and **2.094** at 80 mm. The alternative fails this necessary test before cyclic or combined-action acceptance. [AISC 341-22, §§G2.6d, H4.5b.2 and H5.5d](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf).

## Direct route to separate steel boundary posts

The alternate force path is one steel link on each side of the central plate framing directly into a vertical steel boundary post per side. A moment connection must transfer both flange actions, shear and axial force. The continuous plate receives **no** credit for this. No bearing resistance is added. This concept is discussed for ordinary composite walls in [AISC commentary Figure C-H4.3(a)](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=441). It does not waive special-wall requirements. The present wall contains no such posts. The options below use a 120 mm recess on each end giving a 2,240 mm link. Width across the paired sections is at most 366 mm. Every section and its overall arrangement are narrower than deep.

| Option | Each steel I, mm | Pair mass kg/m | Signed sample | Independent bound | Expected pair shear kN | Clear opening at 3.8 m storey mm |
|---|---|---:|---:|---:|---:|---:|
| T12a | 1200 × 118 × 22 × 100 | 716 | 1.00070 | 1.10956 | 11021 | 2600 |
| T13 | 1300 × 118 × 24 × 100 | 785 | 0.90728 | 1.00873 | 13225 | 2500 |
| T135 | 1350 × 118 × 25 × 100 | 822 | 0.86572 | 0.96385 | 14402 | 2450 |
| T15 | 1500 × 118 × 28 × 100 | 942 | 0.75700 | 0.83406 | 18234 | 2300 |
| N15a | 1500 × 105 × 30 × 100 | 942 | 0.88687 | 1.00686 | 19537 | 2300 |
| N15b | 1500 × 105 × 32 × 100 | 983 | 0.86482 | 0.98143 | 20839 | 2300 |
| N17 | 1700 × 105 × 32 × 100 | 1083 | 0.82060 | 0.92900 | 24045 | 2100 |

These results apply a 55% share to the more heavily loaded side. The 50% case is also recorded. The two splits are sensitivity cases, with no assertion that actual shares stay within that range. T135 at ±124 mm gives 25 mm outside and 25.5 mm inside for the 55 mm plate. At 80 mm only 13 mm remains inside, so the T series is excluded there. N15b at ±130.5 mm gives 25 mm outside and 26 mm inside for the 80 mm plate. A 1,700 mm section loses 200 mm of opening at every storey, reducing clear height to 2,300 mm on ordinary floors and 2,100 mm on storeys 13 and 25 before finishes or services. No dimensional approval is implied.

**T135 is the lighter section comparison to retain for the 55 mm case.** It is the first tested T depth to clear both section bounds at 55% share. N15b gives a nominal section comparison for the 80 mm case, with much higher expected transfer. P36 M2 Loma Prieta XY beam 719 governs signed samples at 8.535 and 8.555 s respectively. P36 M0 beam 719 governs both independent bounds. The old RC backbone clips the recorded shear. A steel replacement could change the demands substantially.

## What the posts would have to do

These are intentionally generous **gross-yield comparisons**. A post's vertical force is the expected shear of one link. A one-sided roof joint has no post continuing above. The moment taken at the post centre includes the link half-length and half the post depth. The panel comparison uses that link face moment divided by the flange lever arm plus half the larger side's archived maximum axial action. The post section uses gross yielding and plastic moment, omitting existing gravity, wall force, buckling, local flange bending, connection deformation and weak-axis effects. A favorable ratio does not verify the post.

* For T135, two posts 1,400 × 118 × 60 × 100 mm give roof comparison 1.258. Increasing post plan depth to 1,760 mm occupies 1,880 mm including the recess and reduces this to 0.926. The pair weighs 1,840 kg/m. Carrying 25 identical expected shears down each post without transfer to the wall would use 4.95 times gross design yield.
* For N15b, 1,760 × 105 × 60 × 100 mm posts give 1.399. A 95 mm web only brings this to 0.991 with 5 mm flange projection per side. That near-solid pair weighs 2,656 kg/m. Do not adopt it. The 25-level stack would require 4.96 times gross design yield.
* The stack is an illustrative capacity load, never a sum of measured peaks. A wall-coupled post must shed load into the pier at successive levels. The H5.4 comparison term alone for 25 identical levels is 396 MN for T135 or 573 MN for N15b on a single opening line. No cumulative wall balance, splitting resistance or compatible cyclic load transfer has been demonstrated.
* The proposed posts run through the space occupied by the existing confined end zones. Through-bars and hoop returns cannot continue through steel flanges or webs and cannot simply terminate at the plate. The clearance calculation covers only one transverse slice. It cannot establish an uninterrupted boundary cage. The full-height posts would displace concrete and alter wall stiffness and mass. No holes or cuts in the continuous wall plate were assumed.

## Evidence and replay

The offline comparison used 59 closed archived intervals, 100 beams each, 17,909 sampled times and 46,200 T1 elastic ULS faces. Original, common, L5R40, B21, P36 and EA1 retain their identities. No incomplete critical runs were used. Each history and full-state envelope was checked against its prior SHA-256. Signed sample fields give simultaneous raw RC midpoint actions. The larger side is bounded using magnitudes at each sampled instant and then independently using the same beam's recorded component maxima. The maximum measured axial force times the centroid shift is included at that instant or in its own envelope. Offset shear adds torsion. The larger absolute link shear includes the torsional couple divided by the spacing between the two links. Both weak and strong end moment magnitudes are bounded. No complementary force cancellation or stiffness benefit from adjacent steel is credited. CQC actions are component envelopes.

The link comparison uses E = 200 GPa, G = 77.2 GPa, 0.9 resistance factors, and a braced-end, unbraced-length 2,240 mm comparison with K = 1, Cb = 1. The J estimate uses 0.14 times the sum of rectangular long sides times short sides cubed. Warping uses the separated flange inertia. Thick plate makes these preliminary section approximations. F2 interpolation applies between Lp and Lr. E7 considers the compression buckling stress when checking effective web width. No web reaches that reduced-area threshold. H1 interaction and two shear components are screened separately. Absolute axial force is checked as compression. The envelope covers both sides of H1's branch at 0.2. Local web and flange limits, torsional stability and expected-strength screens use [AISC 360](https://www.aisc.org/aisc/publications/current-standards/aisc-360), Chapters E–H and [AISC 341-22](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf), Tables A3.2 and D1.1b and §F3.

For T135 and N15b the F3 rotation comparators are 0.0753 and 0.0571 rad. Use 0.08 rad for the stiffener spacing comparison. Both require full-depth stiffener pairs, including positions 177 and 157.5 mm from the ends respectively, with maximum intermediate spacing 480 and 660 mm. Neither the old RC slip records nor this exercise proves cyclic steel rotation capacity, restraint, fatigue or end transfer. A high-strength new link can force the pier to yield first.

From the repository run `python -B -X utf8 docs/validation/20261230_REVIEW55/composite55.py` for a byte comparison. The optional `--write` creates absent tables exclusively under `../outputs/Study55/Review`. The procedure performs no new solver work.
