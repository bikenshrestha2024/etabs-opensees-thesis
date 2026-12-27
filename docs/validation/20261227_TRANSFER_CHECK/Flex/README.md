# Diaphragm flexibility at all floor nodes

**Reference screen satisfied for the 235303 models.** Seven layouts, two independent load directions and three in-plane force positions give 42 pairs of linear responses. All 395,850 comparisons of corresponding nodal displacements stayed below the 1.10 upper ratio. This screen concerns the present geometry only. Run it again after changing beams, collectors, plate transfer, mass, brace or joint stiffness.

| Load axis | Largest ratio | Layout and position | Node on level 1 | Rigid mm | Actual model flexibility mm |
|---|---:|---|---:|---:|---:|
| X | 1.062139 | M6, +0.05b | 4499 | 2.482097 | 2.636333 |
| Y | 1.077408 | M5, −0.05b | 121 | 2.118318 | 2.282294 |

## Interpretation

For [NBC 105:2025 §2.2.4(D), printed p. 14](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=35), compare |u with modeled floor flexibility| / |u rigid| at the same node, in the direction of force. These are total floor displacements relative to the fixed base, without subtracting the lower floor. No averaged denominator or floor maximum replaces the paired value. No node was excluded. The smallest absolute denominator was 1.354336 mm at M5 node 140 on level 1 under the negative Y eccentricity. The companion ratio of horizontal vector magnitudes reached 1.077961. We never divided by a near-zero cross-axis component.

The clause limits increases. Separately, 70 eccentric Y node-cases decreased more than 10%, with the greatest decrease 12.0813%. These differences warrant collector and local force checks. They are retained in [case results](Checks.csv) and [floor results](Floors.csv). This comparison does not check the 1.2-times-inertial-force connection requirement of §2.2.4(E).

## Paired solves

1. Verify [the seven assembly identities](https://github.com/bikenshrestha2024/etabs-opensees-thesis/blob/47bb0457/docs/validation/20261227_JOINTS_AND_PILOT/source.json), run the current-section check and verify the seismic-weight file against each matching ULS receipt. Use its adopted X and Y periods and site inputs separately to reconstruct the reference static distribution under §§5.1, 5.2, 6.3. Verify the base shear. ESM is **ineligible as the governing ULS analysis for this 95 m building** under §3.2.1. The loading is a reproducible test shape. It does not replace modal, spectrum, P-Delta or nonlinear checks.
2. Project every source-active nodal mass to the §5.2 tributary floor at the same plan coordinates. Check each floor’s mass, centroid and resulting force. The 1,571 intermediate masses per layout are included once. The greatest centroid offset was less than 0.000001 mm. For each story force F use nodal forces proportional to mass, multiplied by 1 + e q / var(q). Here q is the perpendicular plan ordinate relative to its mass centroid, var is mass-weighted, and e is zero or ±0.05b per the §5.6 study. The transverse dimensions b are 18 m under X and 36 m under Y. Check the resulting first moment F e and total F. Each load is nonnegative. Both models receive the very same nodal vectors. See [loads and source receipt hashes](Loads.csv).
3. Build the ULS first-order elastic system with 100 explicit TBI coupling beams, CHS members, replacement device host steel removed and no static stiffness assigned to viscous devices. Retain the wall mesh, elastic edge links, net wall concrete and P36 plate. The assembly label LEGACY_GROSS_SHELL does not describe a second full concrete section inside the plate. The current source’s plated-wall branch applies the displacement correction. The 140 mm ShellDKGQ slab uses the project’s 0.25 flexural factor with gross membrane stiffness. The equivalent section uses t′ = 70 mm and E′ = 2E. Thus E′t′ = Et and E′t′³ = 0.25Et³. The physical slab mass stays unchanged. The implied membrane stiffness requires independent verification for the actual cracked floor and openings.
4. Select the 32 project foundation supports from the 76 original entries. The other 44 mapped mesh points in this source are not extra fixities. Solve with the 25 rigid groups, checking each [constraint membership](https://openseespydoc.readthedocs.io/en/latest/src/getConstrainedNodes.html) and rigid displacement. Then [remove the 9,425 multipoint constraints](https://openseespydoc.readthedocs.io/en/stable/src/remove.html) and suppress free modes only at the unloaded dummy masters after proving no structural element touches them. All elements remain. Every static load case starts on a reset domain with the gravity load patterns removed, with no preload or gravity geometric stiffness. Each pair uses direct static solves. The centered response is independently checked against the mean of the eccentric pair.
5. OpenSeesPy 3.8.0 completed all 84 solves. Reaction balance about the same origin gave peak absolute components of 4.845 × 10⁻⁶ kN and 3.233 × 10⁻⁴ kN m. The eccentric mean differed from the centered solution by at most 2.383 × 10⁻¹¹ m. See [equilibrium and model hashes](Equilibrium.csv), [linearity](Linearity.csv) and [source modules](Inputs.csv). No native ETABS equivalence or global structural acceptance follows.

## Replay

Run from the repository root with the thesis Conda Python, assertions enabled, MKL sequential and BLAS single-threaded. Use fresh working and summary folders outside Git. Repeat the second command for M0 through M6. Run each layout in its own Python process with at most two concurrent processes.

```text
python -B -m components.model.common_sections <study>
python -B <scripts>/paired.py <study>/M0 <work>
python -B <scripts>/assemble.py <work> <summary>
```

The summary includes a local Nodes.csv.gz with 395,850 rows of paired signed X/Y displacements in metres, ratios, levels and coordinates. Restricted model-level results stay with the thesis work files. Only aggregate tables are published.
