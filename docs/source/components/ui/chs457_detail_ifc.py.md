# Export a separate shared coordination overlay for stud grids and beam ends

[Source](../../../../components/ui/chs457_detail_ifc.py) · [Tests](../../tests/test_chs457_detail_ifc.py.md) · [Design checks and reproduction](../../../validation/CHS457_DETAIL.md)

Call build(study) after the CHS457 exports and the frame and plate reviews. It builds one shared overlay at the original origin. The output has 550 stub envelopes, nine plate extensions and 18 groups of stud stems and heads. Link it once per selected layout. The trial omits bends, raft geometry and welds.
