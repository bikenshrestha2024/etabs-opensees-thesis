# Tests of the citations and the results tab

[Test](../../../tests/test_report_sources.py) · [Sources](../components/validation/report_sources.py.md) · [Results tab](../components/ui/studio_results.py.md)

- Printed page, title, table and figure of every clause agree with the normative register.
- Title, authors, year and DOI of every paper agree with the literature index.
- Every `[REF NBC105-2025 §…]` tag in the root programs, `components` and `tools` names its printed page.
- Tags that name a paper by author and year carry its index number.
- The code check table names the page or the DOI of each limit.
- The reports tab lists the newest report of each run and stage, prefers the file in `REPORTS`, and all three applications open it.
- It lists the newest plain OpenSeesPy script of each layout and shows it as text.

```powershell
python -m pytest -q tests/test_report_sources.py
```
