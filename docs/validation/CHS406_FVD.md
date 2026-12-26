# CHS406 with net M45 walls and P28 plates — fluid viscous dampers

[Study dashboard](../../REPORTS/STUDIES/CHS406/index.html#fvd) · [Sizing by layout](../../REPORTS/STUDIES/CHS406/FVD/Demands.csv) · [Eighty individual legs](../../REPORTS/STUDIES/CHS406/FVD/Devices.csv) · [Implementation](../source/components/nbc105/chs406_fvd.py.md)

**Keep the common research card per leg.** Cd = 5,200 kN·(s/m)^0.4, α = 0.4, series stiffness K = 362,478.461 kN/m. The project assumes 3,000 kN axial force and 125 mm one-sided piston travel. All 80 locations meet those assumed ratings in the reduced elastic screen. The proposed force rating leaves 184 kN above the largest factored estimate. The study tests this retained card with property variation. It does not identify an optimal coefficient, specify a product or approve hardware.

## What the comparison measures

| Layout | Steel legs | FVD legs | Storeys with FVD | Peak nominal edge drift (%) | Reference | Change in peak (%) |
|---|---:|---:|---|---:|---|---:|
| M0 | 0 | 0 | — | 1.196 | Baseline | — |
| M1 | 20 | 0 | — | 0.976 | M0 | −18.37 |
| M3 | 56 | 0 | — | 1.018 | M0 | −14.84 |
| M5 | 112 | 0 | — | 1.018 | M0 | −14.88 |
| M2 | 0 | 20 | 13 | 0.960 | M1 | −1.67 |
| M4 | 36 | 20 | 13 | 0.950 | M3 | −6.76 |
| M6 | 72 | 40 | 13, 25 | 0.856 | M5 | −15.92 |

The [comparison table](../../REPORTS/STUDIES/CHS406/FVD/Comparisons.csv) uses the maximum across both axes, storeys, edges, motions and orientations at the nominal coefficient. Different records can govern each layout. The paired comparisons include the effect of replacing selected steel braces. They cannot isolate a pure damping effect. M0, M1, M3 and M5 establish reference response. Only M2, M4 and M6 provide actual device estimates. Each damped storey has eight X and twelve Y legs. No steel host overlaps an active device.

| Layout | Largest modeled force (kN) | Piston speed (m/s) | Travel (mm) | Design force (kN) | Design travel (mm) |
|---|---:|---:|---:|---:|---:|
| M2 | 2,513.2 | 0.1171 | 27.71 | 2,816.0 | 46.03 |
| M4 | 2,289.3 | 0.0930 | 25.21 | 2,568.8 | 42.78 |
| M6 | 2,274.2 | 0.0934 | 23.92 | 2,572.8 | 41.09 |

Maxima are independent. M2 storey 13 X tag 710007 at 4-BC governs force and speed under Kobe YX. Its peak force occurs at 1.15 Cd and its peak speed at 0.85 Cd. M2 storey 13 Y tag 710009 at F-23 governs travel under Chi-Chi YX at 0.85 Cd. Use signed coincident joint actions to design attachments. Do not combine these envelope entries into a joint free body.

## Verification and limits

1. The checked runner uses M45, net concrete stiffness, 28 mm wall plates, explicit coupling beams and CHS 406.4 × 19.05 mm in active steel positions. It preserves the 32 foundations. The 96-mode extraction starts at the same ULS cracked seismic preload with P-Delta as the native spectrum solve. Full D + L gravity, the IS 16700 initial stability check and the seismic preload remain distinct. The [mode audit](../../REPORTS/STUDIES/CHS406/FVD/Modes.csv) links each model hash, basis hash, weight and ULS/SLS X and Y E0 base-shear scale. The first 40 periods agree with the standalone ULS report within 4.0 × 10⁻¹⁵ s. The lowest participating mass fractions over 96 modes are 95.56% X and 93.57% Y. These checks establish consistency of the input domains. Local device forces may remain sensitive to mode truncation.
2. The ESM/MRSM calculations omit supplemental viscous credit. Force scaling stays in the spectrum outputs. A separate reduced calculation projects both endpoint motions onto each leg axis and integrates elastic structural modes with a finite-stiffness nonlinear Maxwell link. The project kernel uses 2.5% modal damping and a 0.0025 s inner step. It follows the [OpenSeesPy ViscousDamper series model](https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html). Piston travel equals the projected end displacement minus spring extension F/K. A different steel leg arrangement or a different support stiffness requires a fresh check.
3. The [motion register](../../REPORTS/STUDIES/CHS406/FVD/Motions.csv) records the linked M0 A/B matched acceleration files, their hashes and sample counts. XY places A on X, YX swaps the two. Convert g to m/s² once. Gorkha spans 322.94 s and needs provenance review. Loma Prieta uses the common 7,996 samples and excludes one trailing B sample. Confirm timing, matching and suitability for the revised building before a record-suite compliance claim under [NBC 105:2025 §9.3.2.3](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=70).
4. The [208 response rows](../../REPORTS/STUDIES/CHS406/FVD/Records.csv) comprise 16 runs per control layout and 48 per damped layout at 0.85, 1.00 and 1.15 times Cd. The maximum relative energy imbalance is 4.65 × 10⁻⁹. [Nine repeat checks](../../REPORTS/STUDIES/CHS406/FVD/Step_check.csv) at half step changed the governing force, speed or travel by at most 0.00302%. This addresses integration error in these cases only.
5. The project sizing margins give design force = max(peak absolute force, 1.15 Cd × (1.30 × peak absolute piston speed)^α) and design travel = 1.30 × peak absolute piston travel + 10 mm. See [sizing rules](../../components/sections/damper_sizing.py) and [rating assumptions](../../tools/kobe_recovery/diagonal_rating.py). Confirm force, usable stroke in both directions, velocity, temperature, heat dissipation, range of properties, support flexibility, pins, collectors and anchorage against a qualified supplier and the matching complete nonlinear building histories. This calculation gives no nonlinear member acceptance or hardware certification.

## Reproduce locally

Use the project environment and the pinned local sources. The example assumes the working directory is the repository root. Generate the seven linear records first. Each basis is solved in its own single-thread process. At least 3 GiB available memory is required for a solve.

```powershell
$py = 'D:/condaenvs/etabs_env312/python.exe'
$root = '../outputs/Common480_SHS350x16_R84x15_P28'
$study = '../outputs/CHS406_NET45'
foreach ($name in 'M0','M1','M3','M5','M2','M4','M6') {
    & $py -m components.nbc105.chs406_fvd $root $study $name
    if ($LASTEXITCODE -ne 0) { throw "Basis failed for $name" }
}
& $py -m components.nbc105.chs406_fvd $root $study
```

Scratch arrays and response caches stay in `FVD_Work`. Reports go to `FVD`. The builder rejects a changed model, spectrum table, motion hash, duplicated damper, incomplete device envelope or failed step sensitivity.
