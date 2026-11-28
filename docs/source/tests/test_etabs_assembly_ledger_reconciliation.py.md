# ETABS assembly-ledger reconciliation tests

**Source:** `tests/test_etabs_assembly_ledger_reconciliation.py`.

Logic tests use a hand-computable fixture (two 1.0 m square columns, a 6 m beam of A = 0.48, gamma = 25: 12 kN of offset weight), a diagonal beam (15 kN), a beam end at no column, ledger live ratios of 0.3 and not 0.3, a partial gap explanation, and a missing Live case. Small real `.xlsx` files go through `read_audit_tables`, the joint-reaction streamer and the CLI, including overwrite refusal and absence of local paths in the report. `PinnedV125EvidenceTests` skips when the evidence JSON is absent and otherwise asserts the measured V125 values (750 beam objects, 1,500 ends, 1,250 at column joints, 721.25 m, 8,652.444 kN, ETABS Dead 263,367.314 kN, Live 48,000 kN, live ratio 0.3). Passing is not native ETABS/OpenSees acceptance.
