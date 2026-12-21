# Testing the shear deformation assigned to the coupling spring

The [source review](opening_462_sources.md) distinguishes the TBI effective section from the alternative PEER/ATC short-beam model. This test retains the existing TBI basis. Keep the actual section and reinforcement separate from numerical controls.

## Series compliance

Let Cb = L³/(12 EI), Cs = L/(G Av) and Ch = 1/Kh for a guided-end elastic beam with a single shear spring. The existing coupling-beam law uses G Av = 0.4 Ec Ag and EI = min(0.07 L/h, 0.30) Ec Ig per PEER TBI 2017 Table 4-3. For the two cut openings the positive force breakpoints are mirrored through zero. At each original positive breakpoint (uᵢ, Vᵢ) set

- Av′ = Av/(1 − η) for the local z shear of each half.
- uᵢ′ = uᵢ + η Cs Vᵢ, with the same Vᵢ, including the descending branch.

Thus Cb + (1 − η) Cs + (Ch + η Cs) equals the prior series compliance. The transverse displacement summed across all parts at each knot is unchanged in this static benchmark. The original small flexibility of the 200× spring remains. The increased shear area is an equivalent stiffness input. It does not enlarge the physical cross section or alter its mass. For 462, η = 0.90 adds about 0.1064 mm to the original 0.00509 mm spring displacement at the first force plateau. At reversal the steeper original branch is especially sensitive to small differences in slip history.

## Where the experiment applies

[Opening reversal driver](opening_reversal.py.md) scopes the adapter to two three-station openings in one research process. Only the four vertical shear-area arguments of [ElasticTimoshenkoBeam](https://openseespydoc.readthedocs.io/en/latest/src/ElasticTimoshenkoBeam.html) and the corresponding [Hysteretic](https://openseespydoc.readthedocs.io/en/latest/src/Hysteretic.html) displacements change. The original frame, reinforcement assumptions, viscous devices, constitutive strength points, wall parameters, gravity, masses and convergence criteria remain fixed. A zero fraction skips the adapter. There is no production switch.

[The independent unit-force tests](../../tests/test_shear_partition.py) exercise the assembled halves, spring, rigid arms and guided end under opposite signs of unit loading. They check η = 0, 0.50 and 0.90. The invariant is the series backbone, including the original small reduction in initial stiffness. Beam rotations at intermediate stations, unloading, cumulative work and dynamic transfer can still differ. Neither η nor the original tangent multiplier has project test calibration.
