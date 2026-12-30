# Test of the nonlinear run form

The **Live trials & sizes** entry opens the shared monitor in both outrigger studies, including when no trial is selected.

[Source](../../../tests/test_nltha_form_layout.py) · [Module guide](../components/ui/studio_damped_nltha.py.md)

Opens the form for an empty case. It checks that the ten sections are there in order, that no two fields of a section share a place in its grid, that the **Hinge pinching** choice starts at `TESTED`, that section 7 holds Start all, Pause all, Resume all and Stop all, and that section 8 begins with Start selected. One test presses Start selected on a stopped run. The same run starts again once and a run that already works stays alone.

It also checks that no button is cut off on a small screen and that the sections move to the next row where the window ends.

The order buttons are pressed on a table with three waiting runs. A block that already stands at the top stays there, several rows keep their order, Remove names the runs in its question, and a queue of an older version is handed over first.

The filters are tested on finished, running, waiting, paused and stopped rows. The table must scroll sideways on a small window, show the remark of a run that saved only the plate shear, and hold no column for the seconds of the record. Section 1 shows them.

The display tests check that completed records move below the queue, remain selected by folder and keep their remarks. They also cover highlighting, scrolling, the XY and YX order, repeated windows and M0 through M6 within each interval.
