# CHS 406.4 mm with 19.05 and 20 mm walls

[Summary](../../REPORTS/STUDIES/CHS406/Thickness/Summary.csv) · [All brace estimates](../../REPORTS/STUDIES/CHS406/Thickness/Braces.csv) · [Implementation and reproduction](../source/components/nbc105/chs406_thickness.py.md)

**M1 is sensitive to nominal tube thickness.** The 20 mm alternative brings all four M1 full-length ESM ULS axial exceedances below 1.00. Brace 1232 retains only 12.79 kN of calculated compression reserve (0.19%). Confirm the actual steel product, effective thickness, connection work points, restraint, net-section and local behavior before relying on that result. This comparison covers M1 and M3, with 20 and 56 active steel legs. The common M0–M6 study remains at 19.05 mm. It would take another analysis of every affected layout to adopt 20 mm consistently.

| Layout | Tube thickness (mm) | ESM ULS compression (kN) | Pin-to-pin compression resistance (kN) | ESM ULS ratio | MRSM ULS ratio | ESM SLS ratio | MRSM SLS ratio |
|---|---:|---:|---:|---:|---:|---:|---:|
| M1 | 19.05 | 6,648.44 | 6,533.65 | 1.017570 | 0.815057 | 0.568055 | 0.512103 |
| M1 | 20.00 | 6,826.34 | 6,839.12 | 0.998131 | 0.799671 | 0.560585 | 0.505417 |
| M3 | 19.05 | 5,719.94 | 6,533.65 | 0.875459 | 0.714617 | 0.493974 | 0.434358 |
| M3 | 20.00 | 5,852.35 | 6,839.12 | 0.855717 | 0.698929 | 0.484847 | 0.426885 |

Each row uses a separate gravity, stability, ESM and MRSM solution with the corresponding loads and mass. Increasing nominal thickness raises section EA by 4.73% and EI by 4.24%. The extra weight is 8.17 kN for M1 and 22.88 kN for M3. The stiffer braces attract more compression, so dividing the original force by the new capacity would overstate the reserve. No benefit from the shorter face-to-face length is needed to obtain these ratios. Both lengths appear in the CSV files.

## Assumptions and limits

- The pinned R84 inputs retain net M45 concrete, P28 plates, explicit coupling beams and unchanged supports, openings and releases. The brace transformation updates the steel sections and the weight at their ends. The paired 20 mm Studio model independently verifies those endpoints and mass changes to within 10⁻⁷ kN per node. Full gravity includes the entire live pattern. Seismic gravity includes the project participation fraction. Effective seismic weight excludes fixed base mass. Across the four runs the maximum reaction imbalance was below 0.000188 kN and horizontal participating mass was above 93.39%.
- The pinned analysis uses E = 210 GPa. The supplementary [IS 800:2007 §§6.2 and 7.1.2.1, Tables 7 and 10](https://law.resource.org/pub/in/bis/S03/is.800.2007.pdf#page=49) resistance calculation uses E = 200 GPa, fy = 345 MPa, curve b, imperfection factor 0.34 and K = 1.0 for the effective length. Confirm the section manufacturing route and governing material specification. The [existing strength routine](../../components/nbc105/reinforcement_design.py) evaluates gross tension yielding and axial compression buckling. The reported ratio is the larger of these utilizations. It does not include gusset yielding, fracture, bending interaction, welding, cyclic degradation or product tolerance.
- The IS 16700 §7.2(d) initial stability combination stays separate. At 20 mm, its full-pin axial ratios still reach 1.4901 for M1 and 1.2768 for M3, with 20 and 16 legs above unity. The largest corresponding initial displacement amplification factors are 1.01677 and 1.01650. These are different quantities. Do not infer member strength, connection acceptance or overall stability from either one alone.
- Check M3 wall shear independently. Changes to signed wall forces, anchors, Annex B, supplementary shear, RC detailing and nonlinear performance are outside this brace comparison. No nonlinear building analysis was launched.

## Reproduction

Use a clean alternate output directory. Do not overwrite the 19.05 mm analysis. Run one isolated worker per layout in the project environment.

```powershell
$py = 'D:/condaenvs/etabs_env312/python.exe'
$root = '../outputs/Common480_SHS350x16_R84x15_P28'
$alternate = '../outputs/CHS406_NET45_20'
& $py -m components.nbc105.chs406_thickness $root $alternate M1
& $py -m components.nbc105.chs406_thickness $root $alternate M3
```

After both runs and their verified receipts are complete, use the same Python environment.

```python
from pathlib import Path
from components.nbc105.chs406_thickness import build

outputs = Path("../outputs").resolve()
build(outputs / "Common480_SHS350x16_R84x15_P28",
      outputs / "CHS406_NET45", outputs / "CHS406_NET45_20")
```
