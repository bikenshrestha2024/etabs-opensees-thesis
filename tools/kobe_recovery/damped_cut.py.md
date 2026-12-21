# Inherent damping and opening shear

[Source](damped_cut.py) · [Numerical evidence](nodal_review.py.md) · [Independent damper replay](force_replay.py.md) · [Equilibrium derivation and literature](nodal_sources.md)

## Selected inverted V at storey 13

Use `--common` for the shared M2, M4 and M6 coefficient. The two archived options are `--inverted` for the earlier M6-only 6,200 coefficient and `--selected` for the same-slope comparison. The switches are mutually exclusive. Use the [pinned research runtime](wall_runtime.py.md) from One_Metre. Supply the Direct and worker paths and the XY damping receipt. Always pick a fresh output path.

```powershell
python @runtime damped_cut --common --direct $direct --worker-repo $env:KOBE_WORKER_REPO --receipt $xyReceipt --out Joint_Review/Consistency/KobeReversal/Corrected/XY_4 --through 7 XY 4
```

For YX, change the component order, receipt and destination together. Four divisions give 2.5 ms nominal steps with the existing adaptive procedure. An accepted prefix remains a local diagnostic. The cut receives imposed storey deformation and inherited fitted tower damping. It cannot establish full-building response, device qualification or beam capacity.

The [inverted selection](inverted_design.py.md) checks M2, M4 and M6 together before loading the M6 40-leg schedule. The [Kobe motion reader](kobe_joint_motion.py) verifies each component pair and the response checksum in `Layouts_Study/Common/M6/M6_Kobe_XY` or its YX counterpart. The driver also checks the schedule's basis and the original `Apex/M6/Inverted_5200` response. The cut contains the two legs in 3-BC, with tags 105009 and 105010. Each uses the shared Cd = 5,200 kN/(m/s)^0.4, α = 0.4 and the original comparison stiffness. See the [beam endpoints](apex_projection.py.md), [modal screen](chevron_screen.py.md) and [time-step comparison](refined_inverted.py.md). The archived configuration uses separate inputs and solver outputs.

Earlier local runs in Common, Inverted and Beyond used a [duplicate live-load factor](m6_joint_trial.py.md). Keep them out of the corrected comparison. Damping.json now identifies the model, preload helper, load basis, signed vertical preload and apex load. A fresh run in Corrected starts at gravity. Compare the applied load at 4860 with the [preloaded joint results](attachment_path.py.md).

### Vertical balance in History.csv

For each accepted step, sum the signed element resisting forces in global Z, add the recorded Rayleigh and inertia terms, subtract applied gravity and subtract any restrained reaction. `n4860_error_kN`, `n1204_error_kN` and `n1208_error_kN` must each have magnitude below 0.0001 kN. Apex 4860 is free vertically. The two lower ends are restrained, with no assigned gravity load on those cut nodes. Their reaction columns retain the solver sign. Only the apex receives both legs. The program checks the vertical link contributions at all three nodes against the signed axial forces projected through 3.8 / √(3² + 3.8²), to 10⁻⁸ kN.

`apex_Fz_kN` is the signed load the pair applies to the beam, equal to the negative of `n4860_link_kN`. `apex_H_kN` is the concurrent horizontal magnitude. Read both in the same row for a simultaneous check. Independent absolute peaks can occur at different times. Compare the beam, slab and link entries alongside gravity, inertia and damping. Preserve the schedule digest, active tags, endpoints and code hashes in Damping.json with the accepted history, rejected attempts and experiment receipts.

## Retained controls

The uncontrolled reversal of [opening 462](opening_reversal.py.md) and this prescribed Kobe subassembly have different inputs. The damping test transfers the recorded tower coefficients to the cut. The fitted tower gives T1 = 2.166960839 s, αM = 0.08284394 /s and βKinit = 0.00369517 s at 2.5% and anchor periods 1.5 T1 and 0.25 T1. The example in [NIST GCR 17-917-46v3, §B.4.7, p. B-18](https://nvlpubs.nist.gov/nistpubs/gcr/2017/NIST.GCR.17-917-46v3.pdf#page=100) is a precedent for the anchors. It does not calibrate this building. Review [Hall 2006, pp. 525–545](https://doi.org/10.1002/eqe.541) on excessive damping. In particular, the short-period local spring motion may be strongly suppressed.

Use recorded structural regions on the shell and designated beam elements. Omit stiffness damping from CorotTruss, ElasticBeam3d, TwoNodeLink and ZeroLength. Apply mass damping at two otherwise uncovered massive nodes. Query Rayleigh terms separately. Reconcile midpoint inertia, both sides of the split connection and gravity. Confirm projected link deformation independently and reject negative damping power outside the numerical tolerance.

Use the [separate Windows interpreter](wall_runtime.py.md) with module damped_cut from One_Metre. Supply --direct and --worker-repo as for [the motion driver](kobe_joint_motion.py.md), a new --out directory, --receipt pointing to the fitted Adaptive_3/Cube axis Native_Assembly_And_Gravity.json, then XY or YX and the subdivision count. Use --selected for TowerSelected and omit it for TowerRegions. Both use average acceleration and subdivisions 2, 4, 8, 16 of 10 ms. TowerSeries uses 4 and 8 with the controlled series split 0.9 and Newmark 0.55 / 0.275625. See the methods in [opening_reversal.py](opening_reversal.py). The default horizon is 3.60 s. Preserve the output Damping.json and Experiment.json. Full-tower launch settings stay unchanged.
