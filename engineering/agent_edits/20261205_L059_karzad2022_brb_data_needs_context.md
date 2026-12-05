# L059 Karzad, Al-Sadoon, Sagheer and AlHamaydeh 2022, Data 7(12) 171 (BRB experimental and FE data): NEEDS_CONTEXT

Model: UNKNOWN (not observed). Date: 2026-12-05.

Search performed (same for L005, L030, L059): every file name in /mnt/user-data/uploads (190 files) and its subfolder 2/ (10 model-export files) listed and matched case-insensitively against the expected name patterns; the whole filesystem searched by name; pages 1-2 of every uploaded PDF searched for the DOI string; sha256 computed for every upload and compared with every sha256 the index row or LITERATURE/UPLOAD_INVENTORY.md records for the paper.

Registered nothing for this paper. No test refers to it. Index row: NEEDS_CONTEXT note appended; read status unchanged (pending).

- Missing: the data paper PDF data-07-00171-v3.pdf and the workbook BRB Data.xlsx (dataset doi:10.5281/zenodo.6795612). tools/audit_karzad_brb_workbook.py expects the workbook sha256 b7941fcf881fa9b851a9bfe29eddd1a8ed5a13aabfe62a0bd8b7bc96998adbd7; no upload has that hash, and the uploads contain no .xlsx file at all.
- Patterns tried: 'data-07', '00171', 'BRB Data', 'Karzad', 'zenodo', '.xlsx'.
- Consequence: the measured-BRB audit and the FE peak comparison were not run in this task; nothing is registered. The existing audit tool is unchanged.
