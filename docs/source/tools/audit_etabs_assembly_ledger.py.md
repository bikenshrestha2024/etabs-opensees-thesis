# Audit ETABS assembly ledger

**Source:** `tools/audit_etabs_assembly_ledger.py`. Uses [`components/validation/etabs_assembly_ledger_reconciliation.py`](../../../components/validation/etabs_assembly_ledger_reconciliation.py).

```powershell
python tools/audit_etabs_assembly_ledger.py `
  --audit-workbook OpenSees_Property_Element_Load_Audit_V125.xlsx `
  --etabs-workbook Analysis_Export_ULS_3_storey_latest_compressed_THIRD_LOT.xlsx `
  --output V125_ASSEMBLY_LEDGER_RECONCILIATION.json
```

Both workbooks are opened read-only and streamed. From sheet `Joint Reactions` the tool sums `FZ` (kN, upward positive) for the cases `Dead`, `Live` and `1. DL + LL` over rows with a blank Step Type; the real lot has about 1.4 million rows and takes minutes. The report holds file names, SHA-256 and aggregates only, never rows or local paths, and refuses to overwrite. Exit status is 0 when the report is written.

The tool counts the matched `Joint Reactions` rows per case. It exits non-zero with a message and writes no file if the `Dead` or `Live` case matched zero rows, or if the `Live` total is 0 (the live ratio would be undefined). The report's finding `DEAD_GAP_EXPLAINED_BY_BEAM_END_OFFSETS` says only that the dead gap numerically equals the beam end-offset weight; the native ETABS Self Weight Option is not verified.
