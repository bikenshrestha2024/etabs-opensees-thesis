# Shared-node M6 coupling demand

[m6_shared_modal.py](m6_shared_modal.py) derives elastic midspan shear for the alternative with the two halves of each beam joined by a single central spring and six original arms. It omits all four additional interpolation stations. The 25 floors keep their rigid diaphragms.

## Run in the project environment

Use the project's 64-bit Python 3.12 environment and an isolated process with sufficient memory for a 96-mode solve. Place a copy of the script in the private `One_Metre` folder containing `paths.py`, `edge_modal.py` and `M6_Edge_Kobe/Load_Path/SharedGravity/M6`. The project implementation is `edge-gravity-main` under the same workspace. Run `python -B -u m6_shared_modal.py` in that folder with optimizations disabled. The process sets the thread counts to one and owns its own OpenSees domain. It creates `M6_Edge_Kobe/Load_Path/SharedModal` and refuses to reuse an existing output folder.

The five saved gravity states must have matching artifact hashes, state records and support reaction sums. The steel model comes from this shared-node gravity folder. The submitted geometry, original source spectrum identity, upper-storey outriggers, 32 physical supports, 23 generated base transfer stations and 25 diaphragms are checked against the staged case. The recorded ETABS EDB hash can be unavailable. The attachment mode is carried separately because the two connection variants share the same input geometry files.

## Method and outputs

This is the first-order elastic ULS steel reference before substitution of the 40 dampers. The [project builder](../../components/model/assembly.py) uses the existing TBI coupling stiffness and an elastic central spring. It retains the steel members, distributed seismic masses and the elastic ShellMITC4 floor reference. The script passes `lintel_top_edge_fractions=None`, checks for zero embedded elements and checks every replacement against the area map. The output contains `header_attachment=SHARED_NODES` and omits `top_edge_transfer`.

The [project CQC solver](../../components/model/lintel_demand_opensees.py) uses the project source spectrum at 5% damping with gravity patterns removed. It computes 96 modes and 192 signed modal static solutions, combines modal shears separately by direction and takes the larger of X and Y for each opening. The review requires at least 90% effective mass in both axes, a unique match for every registered storey and bay and positive finite demands. The 100 candidate backbones are checked against their respective demand-based nominal strengths.

| File in SharedModal | Contents |
| --- | --- |
| `Base_Transfer.json` | Generated transfer stations and physical anchors |
| `Modal_Check.json`, `Demand.json` | Model identity, spectrum inputs, periods, effective mass, controls and demand |
| `CQC_Shear.csv` | X and Y shear magnitudes, governing direction and demand in kN per opening |
| `Hinge_474_Cyclic_History.csv`, `Hinge_474_Cyclic_Summary.json` | Isolated native prescribed-slip check, 250 steps over five branches, with element end-force equilibrium |
| `Shared_Review.json`, `Verified.json` | Review statistics, calculation identity and demand digest |

For the optional 100-hinge check, run `python -B Review_Cycles.py` from the private `SharedModal` folder after the demand receipt is present. This companion checks the demand and gravity digests first. It loads each candidate spring in a fresh one-dimensional zero-length model at one half the positive and negative yield slip, then at both ends of the peak-strength plateau, and back to zero. Each branch has 50 steps. It checks prescribed motion, reaction equilibrium, both peak magnitudes and agreement of all samples for object 474 with the dedicated trial. See `All_Cyclic_Checks.csv`, `All_Cyclic_History.csv` and `All_Cyclic_Checks.json`. The protocol stops before the descending backbone.

The response spectrum results exclude gravity shear, accidental eccentricity, second-order effects and base-shear scaling. The isolated cyclic trial checks a candidate force law. It does not establish reinforcement capacity, ETABS force equivalence, damper sizing or nonlinear whole-building performance. Regenerate any dependent sizing and check all input identities before starting another model.


## Independent signed force recheck

Run this script with `--recheck` from the prepared One_Metre folder for a new OpenSeesModalRecheck_Symmetric calculation. Keep SharedModal intact. The recheck uses MMD_AT_PLUS_A ordering, symmetric mode and a 0.001 pivot threshold in the eigen factorization only. Retain the original assemblies, residual checks, spectrum and number of modes.

Both paths now write Signed_Modal_Shears.csv with one signed shear per mode, direction and opening. Reconstruct both directional CQC envelopes at 5% damping from all 19,200 entries. Reject missing, duplicate, nonfinite, mistagged or inconsistent rows. In the independent run the maximum reconstruction discrepancy was 6.83 × 10⁻¹² kN or less. The largest directional difference from the active demand input was under 0.000008 kN. All 100 governing axes agreed. The first period was 2.214695 s, with 94.40% X and 93.34% Y mass participation. The reconstruction was run as a postcheck on this batch. Future runs perform it during publication.

Openings 823 and 573 both have an X envelope of 1,655.334 kN to the displayed precision. The claim of a 2.66-fold modal demand difference between those two roof openings is inconsistent with these inputs. The 5% spectrum for the reference model is distinct from transient damping and from the placement screen. These demands alone cannot establish reinforcement strength.
