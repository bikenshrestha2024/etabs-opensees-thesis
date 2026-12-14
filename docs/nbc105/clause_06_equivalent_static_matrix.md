# Clause 6 compliance and integration matrix — NBC 105:2025

Source: user-uploaded official Second Revision, printed pp. 38–39. Scope: canonical Python reference functions, no building acceptance certificate.

| Requirement | Source | Implemented reference helper | Verification status |
|---|---|---|---|
| §6.1.1–6.1.2 ULS and SLS Cd | Printed p. 38, Eqs. 6.1(1)–(2) | `base_shear_coefficient` | Production and desktop review calculation tested |
| §6.2 total base shear | Printed p. 38, Eq. 6.2(1) | `base_shear` | Production and desktop review calculation tested |
| §6.3 simultaneous floor forces and exponent | Printed p. 39, Eq. 6.3(1) | `distribution_exponent`, `distribute_forces` | Production and desktop review calculation tested |
| §6.4 force application relative to the floor centre of mass | Printed p. 39 and §5.6 on p. 37 | `eccentric_floor_moment_kNm`, Clause 5 accidental offsets | Signed moment calculation tested. Model-specific force application and native ETABS comparison still require evidence. |
| §6.5 optional deflection scale | Printed p. 39, Table 6-1 | `esm_deflection_factor` | Table values tested |

The [desktop review](../source/components/ui/nbc105_section6.py.md) is shared by the converter and both linked Studio editions. Section 6 is on PDF pages 61–62 in the supplied file. The printed §6.1 overstrength reference points to §5.4, while the factors are defined under §5.3.3 and Table 5-2. The §6.4 reference points to §5.7, while accidental eccentricity is printed as §5.6.

Verification covers the source calculations and application routing in `tests/test_nbc105_clauses_02_03_06_10.py`, `tests/test_nbc105_clause6_production_parity.py`, and `tests/test_nbc105_gui_clause_routing.py`. Native load application and equivalence for specific projects remain engineering evidence gates.
