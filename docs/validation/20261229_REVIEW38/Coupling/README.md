# Coupling beams | Review 38

**Hold the 600 × 1,500 mm M45 header as a test section only.** Across M0–M6 the P36, Preview50 and Trial F geometries each have 100 unplated headers, four per storey. Each spans a 2,000 mm opening at grid ordinate 6 or 12 m between x = 8–10 or 14–16 m. Steel plates embedded in the adjacent wall piers do not automatically reinforce these beams. New wall stiffness, boundary forces and anchorage conflicts remain unverified.

## What the saved analysis shows

* All 343 Preview50 linear combinations supplied 68,600 face action records. The 35,000 rows in ActionEnvelope pair the ± signs for each end and keep gravity once. ByMethod separates gravity, ESM and MRSM by limit state. End calculations use archived P36 diagonal groups at Preview50 forces. These are fixed-action comparisons. They cannot certify the U55 response.
* Four M5 storey 4 faces exceed unity under independent maxima in ESM ULS. Both 8–10 openings govern at their right end and both 14–16 openings at their left. The largest bound is 1.002294, but its actual signed static maximum is 0.966296. Across all signed ESM ULS cases the maximum is 0.986193. MRSM ULS peaks at 0.980459 using component bounds, with no simultaneous CQC signs. See peak_signed for the signed maximum across a layout and method. The signed_ratio column is conditional on the row controlling the independent bound.
* The 42 completed P36 short intervals include both orientations of three events across all layouts. The final two Chi-Chi YX completions were checked using the run files independently of the dispatcher. The first 40 intervals reproduce the frozen Review 37 data. Of 4,200 beam-window pairs, 2,916 reached the model yield criterion. The peak slip divided by clear span gives 0.01473145 rad, 0.420899 of the assumed 0.035 rad plateau (M5 Chi-Chi XY, 469). The corresponding peak shear is 5,100.783 kN or 1.000042 times nominal. A yield surface caps modeled demand. This is a yielding indicator, with no proof of seismic acceptance.
* Axial demand reaches 3,169.337 kN at beam 592, M3 Loma Prieta XY. The independent axial and shear peak sum reaches 1.317985 of a nominal diagonal force projection. The two components may peak at different times. This is neither a recorded interaction failure nor evidence of adequate strength. Midspan moment reaches 241.010 kN·m. The histories save shear and slip, while the other resultants come from separate force envelopes. End actions and axial force at each shear peak cannot be recovered from those envelopes. Obtain both signed end records and wall cuts at identical accepted steps, including gravity, before deciding.
* Use the 42-suffixed files as the cumulative set. The unsuffixed interval files are a local 40-window subset excluded from this distribution. Never sum them.

## Mechanics and limits

[NBC 105:2025 Annex A §§5.5–5.6](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=101) gives a diagonal reinforcement trigger of 0.1√45 × 2/1.5 = 0.8944 MPa. The gross-area diagnostic uses |V+ − V−|/2 divided by 0.9 m². It does not waive diagonal detailing. Check the code stress area and components in the final model. For the triggered case the diagonal groups must carry the seismic shear, moment and compression. Each group has area A. Use Vd = 1.74 fy A sin θ and the analogous horizontal projection Nd = 1.74 fy A cos θ, with forces converted to kN.

For screening, use max(|V|, 2|M|/span)/Vd + |P|/Nd. This engineering approximation assumes symmetric reverse curvature and equal axial distribution. It extends the shear equation and is not a code interaction formula. Unequal end moments, local struts and nodes, torsion, out-of-plane demand, cyclic instability and joint forces require independent checks. SLS rows compare forces only. For P36 nonlinear intervals use nominal 2 fy A in place of 1.74 fy A, and form bounds from |V| and |N| separately at the midspan hinge. The model output is a zero-length spring with global X axial and Z vertical, verified against the saved shear checks. See [OpenSees local axes](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/zeroLength.html). Published [axial restraint tests](https://www.concrete.org/publications/internationalconcreteabstractsportal.aspx?id=51744395&m=details) use aspect ratio 2.0. This project's ratio is 1.33, so those tests provide no direct rotation limit.

## Alternative for further detailing

Bands.csv records the Fe550 baseline and a **coupling-only Fe500 sensitivity**. From bottom to roof the alternative uses 12Ø36, 10Ø36, 8Ø36 and 12Ø32 per diagonal for floors 1–10, 11–17, 18–24 and 25 respectively. The ESM and MRSM ULS bounds fall to 0.972953 and 0.951861. The independent P36 nonlinear N–V upper remains 1.267529. Changing reinforcement would also change hinge strengths, wall forces and deformation demands. No assignment changed.

* [Table 4.3](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=97) gives straight tension development of 36 bar diameters for Fe500 at M40 or higher. The §5.5 multiplier gives 54 diameters, 1,944 mm for Ø36 and 1,728 mm for Ø32, measured along each bar. The table has no Fe550 row. Obtain an accepted development basis for that grade. Both grades need [§§2.1–2.2 material verification](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=81).
* Assume two columns per diagonal, clear bar gap one diameter, and Ø12 links. The gross wall of 600 mm and centered 55 mm plate leave 272.5 mm each side. Assuming an outer zone of 40 mm cover, 12 mm hoop and 32 mm bar, the 132 mm cage leaves just 28.25 mm either side if centered in the remaining depth. The simple pier and roof projection screens omit actual bar intersections, plate studs, welds, opening trim, adjacent floors and slabs. Opposite skins would introduce eccentricity. Check force transfer and torsion explicitly.
* Links.csv checks one possible set of overlapping 2×2 rectangular hoops per [§4.3](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=91), taking core area as the overall diagonal cage and gross area as the cage plus 40 mm each side. This interpretation requires design review. Individual link area and pitch look adequate, yet staggering neighbouring overlapping links by half a 30 mm pitch leaves only 3 mm locally. Do not issue this layout. Resolve access and overlap with actual bend and hook geometry, boundary confinement and concrete placement. Verify adjacent pier shear through openings, nodal bearing, bond, trim steel and plate load transfer.
* No force set here represents a rebuilt 55 mm plate model. No new solver analyses, queue actions or design releases occurred.

## Reproduce from the local archives

Run from the source repository using Python 3.12 and a fresh destination. Windows uses psutil for idle priority. The extraction reads original local model and recorder files, not just the Git summaries. HistorySources and LinearSources retain their hashes. The commands write files in exclusive mode.

```
python ../outputs/Study38/Coupling/coupling.py ../outputs DEST
python ../outputs/Study38/Coupling/alternatives.py DEST
python ../outputs/Study38/Coupling/links.py DEST
python ../outputs/Study38/Coupling/coupling.py ../outputs DEST --42
python ../outputs/Study38/Coupling/alternatives.py DEST --42
```
