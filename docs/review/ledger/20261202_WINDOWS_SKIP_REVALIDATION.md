# Revalidation of skipped Windows tests, 2026-12-02

The Python 3.12 Windows baseline at `574d8fb6` reported 2,796 passes and 53 skips. The skip reasons break down into 49 symlink cases, one hard-link case, two NBC 105 PDF checks, and one Tk panel check. The tests exercise platform capabilities as well as repository behavior.

## Windows desktop and PDF checks

Run the three tests with the official DUDBC PDF and Poppler on PATH. The verified PDF has SHA-256 `9136fd6ca119f3536a4843c02516e791b1098e0275fa4c853c495c684c21ea1e`. [DUDBC source PDF](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf)

```powershell
$env:NBC105_PDF = (Resolve-Path '<path to official PDF>').Path
python -m pytest -q -rs tests/test_nbc105_followup_crossref_audit.py tests/test_nbc105_followup_annex_c.py tests/verify_exploratory_options.py
python tools/verify_nbc105_source_pdf.py $env:NBC105_PDF
```

The Tk test builds its panel using the native Windows windowing system. Annex C and the cross-reference test use `NBC105_PDF`. The source verifier decodes Poppler's UTF-8 output explicitly. On PDF page 68, Poppler 26.09 rendered a single final “t” in “displacement” for reference XR-0045. The ledger's historical extraction has an extra “t”. The audit recognizes the alternate digest for that page and target. The official PDF matched all 59 reference classifications and all 48 numeric source checks. [Cross-reference source guide](../../source/tools/nbc105_crossref_audit.py.md)

## Link checks

The Windows hard-link case passed outside the sandbox using a temporary directory. A separate temporary symlink probe outside the sandbox returned Windows error 1314 because the account lacked the required privilege. Ubuntu GitHub Actions supplies native file and directory symlinks for those cases. The previous Ubuntu run of the same test suite completed with seven skips, all related to the GUI, PDF, or optional imports. [Ubuntu baseline job](https://github.com/bikenshrestha2024/etabs-opensees-thesis/actions/runs/46922795260/job/143608847557)
