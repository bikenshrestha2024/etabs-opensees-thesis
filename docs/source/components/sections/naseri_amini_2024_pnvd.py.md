# naseri_amini_2024_pnvd.py

[REF L029] Naseri, Amini, Haji Kazemi (2024), Innov. Infrastruct. Solut. Data module, comparison-only.

## Contents
Table 7 damper data (alpha 0.5, K, Cd, damping 5 to 20 percent), Table 8 site spectrum, Table 9 record criteria, body-text maximum reductions (Tables 13 to 18) and the abstract values.

## Notes
- DOCUMENTED DISCREPANCY: the abstract's six percentages match the body text only at 27.40 ~ 27.39 and 64.98 ~ 64.99 (`abstract_vs_text`). Which set is right is not known; both are stored as printed.
- K is printed with the header "N/mm" and an 8-digit value; its unit was not checked. The damper law is the standard F = Cd|v|^alpha; the paper's Eq. 1 was not viewed.
- Tests: `TestNaseri2024`.
