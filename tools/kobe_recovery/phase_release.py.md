# Upper middle arm bending at M6 gravity

[Analysis](phase_release.py) · [Tests](../../tests/test_phase_release.py) · [Upper arms](phase_incidence.py.md) · [Stiffness and energy](phase_tangent.py.md) · [4860 reference](condition_trace.py.md)

**Retain the existing arms for this comparison.** Removing their in-plane bending increases roof flexibility by 10.43% while changing the local 4860 flexibility by 0.032%. That is a material change to the load path. This study compares perturbations on one frozen M6 seismic preload. It cannot predict a new gravity equilibrium, a high-drift tangent, device demand or physical connection performance.

## Rebuilt release sensitivity

The isolated [M6 Kobe worker](layout_native.py.md) offers a fresh gravity and
bounded transient comparison of the same 100 upper arms. The documented
vertical transform maps local y bending to global bending about Y. Release
code 3 acts at both ends of each arm. The command verifies each native tag,
both ordered endpoints and the vertical member axis before changing the
element call. The run checks axial force and equilibrium at the arms and the
absence of their released in-plane end actions. Axial transfer, transverse
bending, torsion and the coupling beam shear hinge remain active in the
candidate. See [OpenSees 3D elasticBeamColumn, release flags](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/elasticBeamColumn.html).

The corresponding control uses the same registered inputs and settings.
Both use an independent seismic gravity solve. The test examines a potential
restraint artifact. Physical release selection requires the slab-to-header
load path in the actual detailing and the comparison of higher-drift
responses. Use [Naish, Fry, Klemencic and Wallace (2013), Part II, pp. 1067–1076](https://doi.org/10.14359/51686161)
for the coupling-beam calibration and [NIST GCR 17-917-46v1, §5.2.2](https://nvlpubs.nist.gov/nistpubs/gcr/2017/NIST.GCR.17-917-46v1.pdf#page=89)
for separating numerical convergence from modeling and deformation limits.

### Literature and the project-specific result

* David Naish, Andy Fry, Ron Klemencic and John Wallace (2013), [*Reinforced Concrete Coupling Beams—Part I: Testing*](https://doi.org/10.14359/51686160), *ACI Structural Journal* 110(6), pp. 1057–1066, report modest changes from including slab specimens in their half-scale test program. Part II calibrates beam response to the associated force–deformation tests.
* PEER TBI Working Group (2017), [*Guidelines for Performance-Based Seismic Design of Tall Buildings*](https://peer.berkeley.edu/sites/default/files/final_tbi_report_10.9.2017_0.pdf#page=79), PEER Report 2017/06, §4.6.5.7, printed p. 4-30, calls for including the slab cast monolithically with a coupling beam in its moment strength.
* Negin Aryaee Tauberg (2019), [*Collapse Assessment of Reinforced Concrete Coupled Walls*](https://escholarship.org/content/qt83p027sr/qt83p027sr.pdf#page=77), UCLA dissertation, §3.2.1.1, printed p. 51, discusses excessive axial restraint from perfectly rigid diaphragms and the effects of slab continuity and beam aspect ratio.

The sources justify sensitivity analysis and a detail-specific load path. The approximately 9% lower scaled condition estimate, 93–94 kN·m original arm moments and roughly 37 kN retained vertical arm forces came from the matched short Kobe histories. A local-y end release imposes zero in-plane bending resistance at the arm ends. The vertical force results from axial compatibility, applied load and the surrounding assembly. A lower condition estimate supplies numerical evidence. Physical selection requires the actual slab connectivity, reinforcement and force transfer around the opening, including the load redistribution to the supports.

### Mesh and design demand

The current 1 m M6 staged model already plans all 100 lintels as coupling
beams with three header stations each. The registered finer M6 export has
five header stations and also passes the launcher 44 geometry check for all
100 lintels. The finite element compatibility tests cover 2-by-2 and
4-by-2 regular header panels. A mesh accuracy claim requires comparable
signed forces, rotations, local slip and drift with the same load case.

The active M6 demand receipt uses a TBI elastic coupling-beam model,
96 modes and the steel-braced reference before FVD substitution. For
openings 462 and 710, that receipt gives about 620.76 kN. The research
hinge was parameterized from that demand, which gives an envelope near
713.52 kN under the adopted demand-to-strength ratio. The plateau reflects
the hinge input. Reinforcement and connection checks require independently
verified project detailing and a governing demand with its load combination,
device assignment and model provenance.

## Reproduce the calculation

### Intermediate bending stiffness

On the same frozen 1 m M6 gravity tangent, scale only the upper arms'
in-plane bending terms. This test retains the axial and other arm terms.
Neither the stiffness factors nor the numerical condition estimates supply
connection properties. Fresh equilibrium and signed joint forces are needed
for any proposed setting. For example, applying half stiffness while keeping
the original gravity displacements would introduce up to 72.90 kN and
54.65 kN·m of unbalanced equation components.

| Upper-arm in-plane bending factor | Scaled condition estimate | Roof X flexibility, mm/kN |
|---:|---:|---:|
| 1.00 | 2.842e9 | 0.00702645 |
| 0.50 | 2.813e9 | 0.00702708 |
| 0.25 | 2.768e9 | 0.00702833 |
| 0.10 | 2.710e9 | 0.00703205 |
| 0.00 | 2.591e9 | 0.00775931 |

All five sampled tangents passed the numerical strain-energy check. The
complete release changed roof flexibility by appreciably more than the
intermediate factors. An exact MP rigid link represents a different limit on
kinematics. These slab nodes already participate in rigid diaphragms.
The [OpenSees Transformation handler](https://openseespydoc.readthedocs.io/en/latest/src/TransformationMethod.html)
requires particular care with constrained retained nodes and overlapping
constraints. Review the complete constraint graph and force recovery before
testing an MP alternative.

Run `python -B -m tools.kobe_recovery.phase_release` from the private One_Metre directory with the matching checkout on PYTHONPATH and single-thread BLAS. It creates `Joint_Review/Consistency/NodePhases/UpperArmSensitivity.json` once. To repeat without publishing, call `audit(root)` with the NodePhases path. Set M6_INTERFACE_HOME to One_Metre for the private regression test. Preserve the original builder file including its line endings because this test checks its digest.

1. Verify the source model, schedule, gravity snapshot, sparse tangent K and independent equations against the capture, phase and 4860 receipts. Use the [builder](../../components/model/lintel_beam_hinge.py) and all four source cells per header to recover modulus and geometry. The 100 upper middle arms rise 0.75 m from a shear spring endpoint to a slab node. The numerical link properties A = 10 m² and J = Iᵧ = I𝓏 = 10 m⁴ are modeling choices. These values do not describe the concrete section.
2. Replay both bending planes, axial force and torsion with measured gravity displacements. The [linear transformation](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/geomTransf/Linear.html) has no end offsets. Local x points along +Z, local y along −Y and local z along +X. For in-plane bending use the constant EI matrix at the end of [TU Delft, Computational Modelling, §4.1, Euler–Bernoulli beam elements](https://teachbooks.tudelft.nl/computational-modelling/structural_linear/euler_bernouilli.html) with global [UXᵢ, RYᵢ, UXⱼ, RYⱼ]. The opposite plane uses UY and −RX. Maximum discrepancies over 1,200 end components were 4.35e−10 kN and 1.40e−11 kN·m.
3. Apply the [OpenSees rigid diaphragm transformation](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/mp_constraint/rigidDiaphragm.html). The upper UX is master UX minus Δy times master RZ. For openings 462 and 710, Δy equals −3 and +3 m respectively. The two RY components remain independent. Verify displacements, virtual-work projections and the six isolated i-to-upper matrix entries for every arm. Maximum relative error of the latter was 2.67e−16.
4. Subtract the assembled Tᵀ Kᵦ T terms from a copy of K, leaving axial, torsional and out-of-plane contributions intact. This represents the limiting case of releasing the local y moment at **both** ends of each unloaded [elastic beam column](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/elasticBeamColumn.html). No OpenSees elements were edited. Recheck numerical energy and conditioning, then solve for +1 kN roof X and the balanced vertical load, +1 kN at 4860 and −0.5 kN at each of 1204 and 1208. The vertical displacement represents apex motion relative to the mean of the feet.

| Measure | Original | Frozen release |
|---|---:|---:|
| Roof X flexibility, mm/kN | 0.007026448 | 0.007759306 |
| 4860 relative flexibility, mm/kN | 0.002157432 | 0.002158129 |
| Scaled κ₁ lower estimate | 2.8424e9 | 2.5906e9 |
| Maximum unit-load force residual, kN | 7.75e−10 | 6.04e−10 |
| Maximum unit-load moment residual, kN·m | 5.77e−10 | 6.64e−10 |

Both 74,100-equation systems cleared the numerical energy and reciprocal-work checks. The condition estimate remains high. Removing the recorded bending actions at unchanged gravity displacements would leave maximum unbalanced components of 145.81 kN and 109.31 kN·m. An actual release would require physical evidence for the detail, fresh gravity equilibrium and separate dynamic verification. The tolerances in the script concern numerical reproduction only.
