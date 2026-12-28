# Defend each member along the load path

[Contents](README.md) · [Devices](06_DEVICES_AND_BRB.md) · [References](08_REFERENCES.md)

The reference schedule uses M45 concrete, 480 × 1,000 mm frame beams, 1,100 and 1,250 mm square columns, 140 mm slabs, 600 mm walls and 600 × 1,500 mm coupling beams. The two column sizes must retain the same object assignments across layouts. Confirm the actual [section schedule](../components/model/common_sections.py) before giving any claim about uniformity.

## From floor to foundation

| Member | What carries the force | What can govern | What to show |
|---|---|---|---|
| Slab and diaphragm | Membrane shear and drag through collectors, flexure under gravity | Opening corners, collector discontinuities, punching, deflection and vibration | In-plane and out-of-plane demands, support reactions, punching perimeters |
| RC frame beam | Compression block, tension bars and transverse reinforcement | Flexural hinges, capacity shear, torsion, anchorage, apex loading | End forces and coincident moments, clear span, development and hoop design |
| Column | Axial force and biaxial bending | Compression strain, weak-axis flexure, shear, stability, splice zones | P–M–M interaction, confinement and drift compatibility under each governing sign |
| Joint | Beam bar forces transferred through the joint core and ties | Joint shear, insufficient development, column hierarchy | Both axes, joint dimensions, steel demand and provided area |
| Pier and boundary element | In-plane shear, longitudinal forces, compression toes and tension ties | Diagonal compression, toe crushing, bar buckling, uplift | Pier face cuts, extreme stress, strain, hoops and continuity into the foundation |
| Coupling beam | Coupled wall action through transverse shear and end moments | Diagonal bar force, cyclic deterioration, short seats and opening trim | Both wall faces, diagonal angle, rotational demand, actual cage geometry |
| Brace and belt | Axial legs transfer forces to chords and perimeter columns | Buckling, rib/weld failure, gusset eccentricity, unbalanced apex load | Gross and net section, instability, connection forces and adjacent members |
| Foundation | Base shear, overturning couple and gravity | Bearing, uplift, rotation, sliding, punching and bar development | Signed simultaneous reactions and soil/foundation evidence |

### Why can more beam steel make shear worse?

Adding longitudinal bars raises the moment resistance available at yielding. Capacity shear includes a term related to the two probable end strengths divided by the clear length. Increasing those strengths can exceed the concrete limit even after adding stirrups. Check the preceding demand and the new capacity demand at the same span. The [reference decision table](../REPORTS/STUDIES/R90/Standalone/Explicit/Beam_decision.csv) rejects a particular alternative at 20 positions repeated seven times. This does not establish that the original bars resist all supplementary brace demands.

At a joint, NBC Annex A Eq. 4.4.1.2 estimates the horizontal demand using developed beam steel forces less compatible column shear. For an interior joint the steel term uses $1.25 f_y(A_{st1}+A_{st2})$. Compare with joint resistance, provide transverse steel for the deficit under Eq. 4.4.1.3, and check the confinement minimum even when there is no deficit. In the [earlier four-joint review](../REPORTS/STUDIES/R90/Standalone/Explicit/Joint_option.csv) omitting beneficial column shear and counting side bars gave 4,925 mm² required versus 6,283 mm² available for the retained bars. Recheck after the plate changes demands.

### Wall shear and the short pier

Under NBC Annex A §5.2, for an illustrative 2,000 mm rectangular pier with thickness 600 mm and $V_u=3,000$ kN,

$$d_w=0.8(2000)=1600\ {\rm mm},\qquad \tau_v=\frac{3{,}000{,}000}{600(1600)}=3.125\ {\rm MPa}.$$

For M45 the §5.2.3 equation gives $\tau_{c,max}=0.62\sqrt{45}=4.159$ MPa. Calculate the concrete contribution with the vertical reinforcement percentage and check horizontal steel in both curtains. A crushing-limit exceedance requires a different section or demand path. Horizontal steel cannot waive it.

The strict local length-to-thickness check in §5.1(3) gives $2000/600=3.33$. Meeting four would require length ≥2,400 mm or thickness ≤500 mm at the same other dimension. A 12 m whole wall line has a very different ratio. Explain which resisting segment is under review and why. Neither adding steel nor using a finer mesh changes the geometry. Check the [current disposition](PLATED_RESULTS.md) before announcing that a short pier has been resolved.

At a boundary, §5.3 uses 0.2$f_{ck}$ for the compression trigger and a lower 0.15$f_{ck}$ cessation criterion under the prescribed gross elastic check. For M45 these are 9 and 6.75 MPa. Use 0.2L end zones, axial capacity, longitudinal steel and confinement checks. In a 400 × 600 mm zone, ten D32 and two D28 give 9,274 mm² approximately, or 3.864%. The practical 4% guidance and the 6% upper limit answer different questions. The cage still needs transverse support and physical coordination.

### Why model a deep coupling beam as a beam?

For 2 m clear span and 1.5 m depth, $L_s/D=1.333$. A short, deep beam can have appreciable shear deformation. The explicit model provides identifiable wall-face actions and a location for cyclic shear deformation. It requires credible end kinematics. A refined continuum model can instead show a stress field. Compare the two on the same geometry, connectivity, loads and stiffness assumptions.

The PEER TBI Table 4-3 research choice gives an effective flexural fraction $\min(0.07 L_s/D,0.30)=0.0933$ and shear rigidity $0.4 E_c A_g$. The latter uses E. Substituting G without conversion changes the model. Do not place a second shell or an ordinary frame beam over the active clear-span element.

For the diagonal trigger in Annex A Eq. 5.5.2(a), the stress threshold here is approximately $0.1\sqrt{45}(2/1.5)=0.894$ MPa. Once triggered, justify the shear, bending and axial load paths. The code shear-area expression and the project's additional equilibrium check are distinct. The [implementation](../components/nbc105/rc_section_design.py) uses

$$V_*=\max(|V|,2|M|/L_s),\qquad A_{diag}=\frac{1000}{1.74 f_y}\left(\frac{V_*}{\sin\alpha}+\frac{|N|}{\cos\alpha}\right).$$

Use kN, kN·m, m and MPa to obtain mm² per diagonal. The axial term and equivalent shear from moment are project assumptions. Pair forces from the same end and combination. A shallow angle may ease roof fit but increases shear-related steel demand. Verify the 1.5 development-length anchorage, confinement, opening trim and interference with the plate. Side-by-side hooks still need spacing and bend checks.

### Steel tube and ribs

The ideal sharp-corner SHS area is $350^2-318^2=21{,}376$ mm². Four fully effective flat ribs contribute $4(90)(14)=5{,}040$ mm². Gross total is 26,416 mm². With the model inertia $I=0.000522059$ m⁴, $r=\sqrt{I/A}=0.14058$ m. At 3 m run and 3.8 m rise with illustrative K = 1, $KL/r=34.44$. Actual effective length depends on restraint.

NBC Annex B §6.1.1 gives both lower and upper slenderness bounds for X and only the upper bound for V and inverted V. With the sensitivity's 200,000 MPa and 345 MPa the bounds are about 96.3 and 144.5. The lower X limit cannot be remedied by increasing r. Verify the E used for stiffness separately. The §6.2 adjacent-member screen uses $1.1(1.25)(2)=2.75$ on the specified seismic action terms. Keep this result visible pending classification of the hybrid system. Verify rib continuity, weld shear flow, local plate slenderness, residual stresses, gusset rotation and cyclic performance. A ribbed tube can still buckle.

### Embedded wall plate

A plate in the wall plane provides a parallel in-plane load path. With strain compatibility it can relieve the RC share and raise the total force attracted to the wall. Separate signed steel and RC forces at one cut and one time. Validate transfer at anchors, joints, boundaries, penetrations, terminations and base. A shared node imposes compatibility mathematically. A stud, connector or weld must provide it physically.

For the earlier illustrative 80.75 m³ steel volume, replacing concrete at 78.5 and 25 kN/m³ gives a net increment of 4,320.125 kN. Adding steel weight without subtracting displaced concrete gives a different result. Follow the **actual** density, volume, displaced stiffness and storey-mass ledger of the final analysis. The 25 mm plate also competes with anchors for space. Check the revised detail in section and elevation before accepting constructability.
