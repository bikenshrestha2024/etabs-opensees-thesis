# stiffness_sensitivity.py — stiffness modifier sensitivity

[`stiffness_sensitivity.py`](../../../../components/validation/stiffness_sensitivity.py) builds nothing itself. It
takes an assembled OpenSees domain and changes element stiffness in place, one variant at a time. For each variant
it reports the change in periods, storey drifts, storey stiffness and each element family's share of the base shear.
The writer is [`stiffness_sensitivity_report.py`](../../../../components/validation/stiffness_sensitivity_report.py),
and [`40_STIFFNESS_SENSITIVITY.py`](../../../../40_STIFFNESS_SENSITIVITY.py) is the numbered launcher
([guide](../../../programs/STIFFNESS_SENSITIVITY.md)). **Diagnostic only, not engineering acceptance.**

## Default variants (code values from their single sources)

Each target is an absolute code modifier. The factor applied is target / as-built modifier, and a target equal to
the as-built value is skipped.

| Variant | Elements (family) | Property | Target | Source |
|---|---|---|---|---|
| WALL_CRACKED_ULS / _SLS | shell `vertical_plate` | E (membrane and bending) | 0.50 / 0.70 Ig | NBC 105:2025 §3.4 Table 3-1, printed p. 19 |
| WALL_UNCRACKED_ULS / _SLS | shell `vertical_plate` | E | 0.80 / 0.90 Ig | same |
| COLUMN_ULS / _SLS | elastic beam `vertical` | Iz and Iy | 0.70 / 0.90 Ig | same |
| BEAM_ULS / _SLS | elastic beam `horizontal` | Iz and Iy | 0.35 / 0.70 Ig | same |
| SLAB_STRENGTH / _SERVICEABILITY | shell `horizontal_plate` | Ep_mod (plate bending only) | 0.25 / 0.35 Ig | IS 16700:2023 Table 5, project adoption |
| ALL_SLS (ULS models only) | all four groups | as above | serviceability set | both |

Values are read from `components.nbc105.constants.NBC105_TABLE_3_1_FLEXURAL` and
`components.model.analysis_basis.IS16700_SLAB_MODIFIERS`. No number is typed in this module. Area stays gross, as
Table 3-1 requires.

`as_built_from_config` reads what `build_complete_model` applied, without changing it:

* frames get 0.70/0.35 Ig at ULS and 0.90/0.70 Ig at SLS (the builder's elastic branch, equal to Table 3-1);
* FLOOR shells get `slab_bending_factor` or `slab_bending_factor_sls` from the model config, 0.25 and 0.35 when the builder writes them;
* SHEAR WALL shells are gross, except under the `LITERATURE_FRAME_NL_ELASTIC_WALL_V138` profile;
* with `TABULATED_REVIEWED_THIN_SHELL`, walls and slabs carry ETABS vectors, so no default shell variant is made;
* nonlinear mode has no defaults and needs a variants file.

Frames built from ETABS comparison overrides take those properties unfactored. The relative factor is then exact
in effect, but the reported target does not describe them.

## Own variants (coupling beams, FVD links, wall sets)

```json
[{"name": "COUPLING_BEAM_0.15", "basis": "user study",
  "changes": [{"families": ["coupling beam"], "property": "I", "factor": 0.5}]},
 {"name": "FVD_K_HALF", "changes": [{"tags": [120345, 120346], "property": "K", "factor": 0.5}]}]
```

`families` uses the launcher 39 names (`<OpenSees type>:<geometric class>` or a `--groups` name). `tags` lists
element tags. Properties are `I`, `A` and `J` (elastic beams), `E` (any element whose material or section takes E),
`Ep_mod` (shell plate bending), and `K` and `C` (twoNodeLink → ViscousDamper).

## Method

1. Existing load patterns are removed (listed in the output), so the reference load acts alone on the unloaded
   model.
2. For each (element, OpenSees name) a parameter is created and its as-built value read. A value of 0 means the
   element did not identify the parameter. It is reported in `Unsupported_Elements.csv` and never scaled.
3. For BASE and each variant:
   * set values to base × factor;
   * compute the periods with the repository `solve_eigen` (default `PythonSparse`), under Transformation
     constraints;
   * for X and Y, apply F_i = V · m_i h_i / Σ m_j h_j at the diaphragm masters, with V = 1% of the master-node
     seismic weight. This is the same 1% W perturbation the irregularity review uses, and it is not the NBC design
     load. Run a linear static step and record, per storey, the displacement, drift ratio Δu/h, storey shear and
     secant storey stiffness (shear / Δu), plus the base-shear share per element family from
     [`nodal_transfer`](nodal_transfer.py.md);
   * revert the domain to its start state and restore every value.
4. All parameters and the reference time series are removed at the end.

## Basis in the OpenSees source (commit 7c26b36, 2026-12-18, read 2026-12-21)

| Source | What it establishes |
|---|---|
| [`ElasticBeam3d::setParameter`](https://github.com/OpenSees/OpenSees/blob/7c26b36b711664930be16e585a7daa82d6a5a918/SRC/element/elasticBeamColumn/ElasticBeam3d.cpp#L1973-L2043) | E, A, Iz, Iy, G and J can be changed; the tangent uses the current values |
| `ElasticTimoshenkoBeam3d::updateParameter` (same folder, line 985) | Recomputes the element (`setUp()`) after a change |
| [`ShellMITC4::setParameter`](https://github.com/OpenSees/OpenSees/blob/7c26b36b711664930be16e585a7daa82d6a5a918/SRC/element/shell/ShellMITC4.cpp#L785-L811) | Forwards to its four section copies |
| [`ElasticMembranePlateSection::setParameter`](https://github.com/OpenSees/OpenSees/blob/7c26b36b711664930be16e585a7daa82d6a5a918/SRC/material/section/ElasticMembranePlateSection.cpp#L398-L449) | `E` changes membrane and bending together (Ep = E·Ep_mod); `Ep_mod` changes plate bending only |
| `TwoNodeLink::setParameter` (line 1771) and `ViscousDamper::setParameter` (line 557) | The link forwards to its materials; the damper takes K and C |
| [`ShellMITC4.cpp:401`](https://github.com/OpenSees/OpenSees/blob/7c26b36b711664930be16e585a7daa82d6a5a918/SRC/element/shell/ShellMITC4.cpp#L399-L402) | The drilling stiffness Ktt is fixed in `setDomain`; see Limits |

## Verified

`tests/test_stiffness_sensitivity.py` covers the variant set against the constants, the as-built reading, selection,
the percent-change table and the report. With OpenSeesPy 3.8.0 and SciPy, both installed outside the project
environment, a two-storey model with walls, slabs, columns and diaphragms showed:

* **Frames:** a column I variant gives the same periods and displacements as a rebuilt model (relative 1e-9).
* **Shells:** a wall E variant is within 0.3% (periods) and 1.2% (first-storey drift) of a rebuilt model. The stiffness
  matrices differ only in the in-plane translations and drilling rotation of the wall, which confirms the cause
  below.
* **Restoration:** BASE after the variants equals BASE before them.
* **Load and shares:** the reference shear equals 1% of the master weight, and the family shares sum to it.

Not yet run on the full building.

## Limits

* Shell variants keep the as-built ShellMITC4 drilling stiffness, so they are slightly stiffer in-plane than a
  rebuilt model when E is reduced. The reported changes are close but not exact. Frame variants are exact.
* Linear and first-order: no gravity preload, so the PDelta transformations carry no axial load.
* Viscous FVD links carry no static force, so K and C variants change the eigen and static results only through
  the link tangent. Their main effect is in time history; see the stiffness-in-NLTHA check (task 3 of this feature set).
* Nonlinear elements (forceBeamColumn, E_SFI_MVLEM_3D) do not take these properties and are listed as unsupported.
* No NBC 105:2025 or IS 16700:2023 clause sets a sensitivity limit. The code values are inputs, not pass criteria.

## Use on any domain (M6 cuts)

```python
from components.validation import stiffness_sensitivity as ss
from components.validation.stiffness_sensitivity_report import publish
variants = [dict(name="WALL_0.5", changes=[dict(families=["ShellMITC4:vertical_plate"], property="E", factor=0.5)])]
result = ss.run(ops, variants, modes=6, storeys=dict(nodes=[...master tags...], base_z=0.0))
publish(result, dict(label="M6 storey 13 cut", state="unloaded"), "out_folder")
```

M6 cuts without diaphragm masters need `storeys` given explicitly. Without nodal mass, the load is proportional to
height alone and `modes=0` skips the eigen step.
