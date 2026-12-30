# Trial 3 M4 member audit

The audit covers the Loma Prieta XY ULS window from 4.355 to 9.855 s. The recorded 2,262 states include gravity equilibrium at elapsed time zero. Times in the member tables are measured from the start of the original earthquake record. The run has 276 matched frame samples, including the last accepted state. The remaining 1,986 states have no simultaneous frame moment and torsion history.

Run `python -B -X utf8 path/to/members58.py destination` from the repository root with the archived M4 folder under `../outputs/OutriggerBeams/T3/Critical/Runs` and the original Study42 and Study45 helper files available. The script reuses the Review 49 digest checks, section routines and T1 sampled interaction method. It verifies the supplied M4 completion receipt and history hashes, then writes six tables. A matching destination is checked byte for byte. An existing different table is never replaced.

## Columns

The axial and biaxial moment comparison uses the installed 1,300 mm square section, mapped fibre positions, M45 and Fe550 design curve from the project. The curve is a capacity reference independent of the confined strain screen. Compression is positive. The script matches each axial value to the corresponding accepted clock, checks both final end-force signs and evaluates 450 columns at both ends on 276 common samples. Six J ends on storey 25 exceed the interaction reference at 61 of 248,400 end-time points. The highest is 1.22619 on column 193 at 9.795 s. The detailed flag table includes every exceedance. The last two columns in the end summary report separate member envelopes. Only column 193 crosses the native yield-strain reference. No dynamic joint history was available.

## Beams and receiving beams

The 750 beam rows cover all 3,300 segments. Segment, section, force, limit and time identify the highest sampled equivalent shear ratio for each beam. The project adds concurrent resultant shear to 1.6 times the absolute torque divided by width, limiting the torque to the project cracking value. The maximum is 0.76357 on beam 471 at storey 22. The other columns show separate peak shear, core and yield-strain references across all segments. The yield count is a segment count. These recorder references cannot establish bar fracture or the exact first yield time.

The receiving beam table maps actual installed leg endpoints, including the relocated damper ends. At the 28 storey 13 apexes, 18 pairs are braces and 10 pairs are dampers. The largest sampled shear with torque reaches 0.68451 on beam 321. Each row also gives the two signed axial forces at the largest absolute vertical projection of that pair along its initial chords. This proxy does not include joint equilibrium or a hypothetical zero-residual brace condition. Damper signs remain unverified. The shear and projection peaks have separate times.

## Braces and dampers

The 36 CHS 406.4 × 20 mm braces use the model's pin-centre lengths and force references. Shortening after buckling and extension after yield use the project's deformation screens. Six compression and two tension envelopes exceed their nominal force references. Thirteen compression and seven tension envelopes exceed the project design comparisons. These counts overlap. No post-buckling shortening or post-yield extension screen exceeds one.

Each of the 20 dampers uses Cd 5,200 and exponent 0.4. Force and terminal travel are separate peaks. The assumed rating comparisons use the project's 15% property allowance and 1.3 speed multiplier for force, and 1.3 times terminal travel plus 10 mm for travel. The comparison limits are 3,000 kN and 125 mm. Piston travel was unavailable.

Trapezoidal integration of measured force against terminal displacement gives 1,599.48281 kJ, matching the building device-work term. Integrating measured signed force times relative velocity gives 1,599.53351 kJ. The gap-free Maxwell estimate separates 1,589.07582 kJ viscous work and 10.44083 kJ spring energy change, leaving 0.01686 kJ relative to the force–velocity integral. No sign was flipped. Agreement is an internal check. The recorded sign convention remains unverified and the values do not qualify a device.
