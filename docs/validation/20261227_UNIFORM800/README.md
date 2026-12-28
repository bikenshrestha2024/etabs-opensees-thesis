# Uniform frame trial across M0–M6

**Earthquake tests remain on hold.** [Study dashboard](index.html) · [Calculation workbook](../../../REPORTS/STUDIES/P36_U800/ALL_LAYOUTS/UNIFORM/20261227_U800/Trial800.xlsx) · [Report](../../../REPORTS/STUDIES/P36_U800/ALL_LAYOUTS/UNIFORM/20261227_U800/Trial800.pdf)

This research trial uses M45, 800 × 1,000 mm ordinary beams, 1,300 mm square columns, CHS 406.4 × 20 mm without ribs, a 600 mm wall with one central 36 mm plate, 600 × 1,500 mm line coupling beams, fixed openings and 140 mm ShellDKGQ floors with rigid diaphragms. The [geometry register](Views/U800/Manifest.csv) separates the 296 CHS members from 80 reserved device legs across seven layouts. M0 has neither. M2 has 20 damper legs and no steel braces. The direct linear models omit the reserved hosts. No new FVD performance, connection strength, confinement or nonlinear acceptance is claimed.

## Which results to use

* The [91 completed stages](Build/Jobs.csv) cover full gravity, five load paths, initial stability and both limit states for force combinations, Rayleigh, ESM drift with P–Δ, modal response and MRSM. The [343 first-order cases](Ends/FreshSources.csv) cover one ULS gravity and 24 ESM plus 24 MRSM files per layout. Preserve static signs. MRSM sign bounds do not represent observed simultaneous forces. No earthquake record was analysed for U800.
* [Weights](Build/Weights.csv) keep D + L separate from capacity gravity D + 0.5L, and from D + 0.3L less 2,112.164 kN at base restraints. Level 25 carries 1,920 kN assigned as ordinary live load. Confirm occupancy before changing the 576 kN contribution. All 1,250 beam ends at columns use 650 mm. The 250 wall offsets remain unchanged. The clear beam total is 3,687.5 m. Compared with U700 the gravity load rises by (0.80 × 3687.5 − 0.70 × 3750 + 450 × 3.8 × (1.30² − 1.20²)) × 24.992618 = 18,806.945 kN. The excluded base share increases by 213.687 kN. The trial receivers, connector hardware and extra local steel are outside this weight and stiffness.
* [Directional periods](Build/Periods.csv) use the shorter of Rayleigh and 1.25 times the empirical estimate. Both 12 m walls with fixed openings contribute to the X workbook area. Y caps at 1.922 s for all seven ULS layouts. The ULS ESM is a comparison for this tower. The [84 spectrum cases](Build/Spectrum.csv) cover 3,360 [modal contributions](Build/Modal.csv) with 5% CQC. The peak support error after gravity tangent recovery is 0.000001116%. See [NBC 105:2025 §§3.2, 5.1–5.2 and 7.3–7.5](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=51). The original ETABS comparison is a separate unresolved validation.
* The general shell policy is labelled LEGACY_GROSS_SHELL. The concrete field on the first-order actions is BESIDE_PLATE. In the elastic wall path, net_concrete matches E times 0.564 m and E times (0.600³ − 0.036³) for the two concrete leaves before modifiers. See [assembly](../../../components/model/assembly.py) and [section conversion](../../../components/nonlinear_time_history/wall_steel_plates.py). Separate RC and steel stiffness at common nodes assumes composite action. Neither the visual geometry nor that stiffness proves shear transfer or connector slip.

## Frame and layout checks

Follow [Frame methods](Frame/Public/README.md) and [ten controls](Frame/U800All/Trials.csv). The Fe500 revised common schedule under Build still flags 24 beam zones and ten columns in the 0.30 residual case. The capped 0.517 comparison cannot justify capping a receiver whose development is open. The uncapped 2.75 sensitivity is a project test.

1. [Fe500 beams and Fe550 columns at shell axes](Frame/Balance/Result.csv) clear strength. Only shortening the capacity shear span from 5.35 m to 5.05 m at the orthogonal wall returns reopens [24 zones](Frame/Balance/CornerFace.csv) on 12 of 16 spans. Do not mix their bar tables.
2. [Revised bars at 5.05 m](Frame/Face/Result.csv) resolve those flags at fixed forces. [Beam 387](Frame/Face/NearEnds.csv), start, level 13 reaches 3.997854 MPa. Peak flexure or shear utilization across all beams reaches 0.999966. The [column trial](Frame/Face/NearColumns.csv) peaks at 0.98705. These are alternative resistance calculations. Bar anchorage, the actual force-transfer plane and stiffness with this cage remain open. See [NBC Annex A §§2.1–2.2](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=81) for the actual elongation and tensile properties required of the high-strength rebar.
3. In this trial 804 of 1,800 [projected lanes](Frame/Face/Lanes_Near.csv) conflict at zero gap and 1,282 at a 25 mm target. All 900 [orthogonal crossing bands](Frame/Face/Crossings_Near.csv) conflict if both directions continue. These counts overlap. An earlier [staggering test](Frame/U800All/Routes.csv) removes through crossings at a strength cost. A three-dimensional joint detail is still required.
4. [Slab strips](Build/Panels.csv) cover 2,450 panels at 1.2D + 1.5L. The project supplementary bending, shear, deflection and vibration routines are in [slab_design.py](../../../components/nbc105/slab_design.py). Peak 0.99457. No checks of punching around new receiver cutouts are implied. [Pier schedules](Build/PierSizing.csv) use bars sized separately by layout. They peak at 0.99903 with net concrete and a bonded plate. Keep the 80 IS 16700 §8.5.8 shear exceedances, 700 local 2 m pier exceptions and Annex B sensitivity separate. [Braces](Build/Braces.csv) peak at 0.85824 for workpoint length. Final restraint depends on the connection.
5. [Receiver studies](Ends/README.md) show clearance for the 540 mm end envelope. The two-level proposal crosses 240 floor locations. Verify anchorage, shared FVD seats, local RC capacity, column load transfer and plates before adding masses, offsets and stiffness to each new model. [Web, studs and jambs](Plate/README.md) cover 700 diagonal areas. Both groups fit the nominal steel area. The [closure trial](Plate/Closures.csv) cannot pass two rows at 76 confinement triggers.

## Slip sensitivity

A centred 36 mm plate between 282 mm leaves is one geometric choice within the encased concept. [AISC 341-22 §§H6.3–H6.6](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=179) requires additional checks including the boundaries and buckling. The collective anchor shear check uses the lesser expected strength. The full steel probe here is a separate upper sensitivity. Connector tension, edge welds, local concrete resistance and cyclic slip still need verification.

The [5,400 relative-displacement solves](Build/Slip.csv) retain the proposed station masks. Each row has a force limit of 62.199 kN per shank, with ideal plastic response after the cap. The plate and concrete shear rigidities combine in series for relative motion. Two end paths, three through-path RC stresses, two concrete stiffness factors and three shank stiffnesses cover each pier. The maximum required shank slip is 2.8253 mm. The largest increment beyond first yield is 1.3979 mm at a different stiffness. The stiffest case at the critical station saturates 576 of 1,632 shanks. These are required displacements under assumed strength, not measured movement.

The [48 separate OpenSeesPy 3.8.0 tests](Build/SlipOpenSees.csv) use 20 and 80 monotonic steps on local condensed chains with [zeroLength](https://openseespydoc.readthedocs.io/en/latest/src/ZeroLength.html) and [ElasticPP](https://openseespydoc.readthedocs.io/en/latest/src/ElasticPP.html). They match the independent strip solution to within 2 × 10⁻¹⁴ mm. This verifies the implementation only.

## Reproduction

Use the project Conda interpreter from the repository root with assertions enabled. Preserve the local parent and source audit data. Copy the scripts and register to a fresh working folder. Never mix earlier model hashes. Run the [frame commands](Frame/Public/README.md), [ends](Ends/README.md) and [plate commands](Plate/README.md) after the combinations are complete.

~~~powershell
$r = '../outputs/Trial800Replay'
$p = '../outputs/Common550_CHS406x20_P36'
$layouts = 'M0','M1','M2','M3','M4','M5','M6'
python -B "$r/Build/build.py" $p "$r/Dry" "$r/U800" @layouts
foreach ($m in $layouts) {
  python -B -m components.model.run_all_checks "$r/U800/$m" --stages GRAVITY IS_INITIAL COMBINATIONS RAYLEIGH DRIFT MODAL MRSM --states ULS SLS --workers 2 --no-compression
  if ($LASTEXITCODE -ne 0) { throw "Review $m before postprocessing" }
}
python -B "$r/Frame/Public/gravity.py" "$r/U800" "$r/Frame/Public"
python -B "$r/Build/ledger.py" "$r/U800" "$r/Frame/Public/U800Gravity.csv" "$r/Build"
python -B "$r/Build/spectrum.py" "$r/Build" "$r/U800"
python -B "$r/Build/member_check.py" "$r/U800" "$r/Build"
# Complete the frame, receiver, plate transfer and replay procedures before these checks.
python -B "$r/Plate/closures.py"
python -B "$r/Build/slip.py"
python -B "$r/Build/local_spring.py"
python -B "$r/verify.py"
~~~

The [view exporter](Views/U800/README.md) produces 7 IFC and 14 Studio review files. The portable package adds selectable floor plans, near-face trial schedules and a search across 15,076 members. No physical test, final design approval, foundation design or device qualification is implied. Rebuild with developed hardware and resolved routing before any of the 56 paired peak trials. Full Northridge histories require all earlier checks to pass.
