# Linked outrigger layout controls

[Source](../../../../components/ui/opensees_studio_outrigger.py)

Open **Outrigger layouts M0–M6** in the converter's Module 37 workbench or
the linked analysis list in either Studio edition. Choose a preset,
select the outrigger storeys and set the belt and cap choices. The belt
checkbox applies to the selected outrigger storeys. The cap checkbox
retains or restores the source roof cap. Reopening the controls on a
derived export uses its fingerprinted original template.

**Build variant…** creates a fresh export in the selected output
directory and displays progress from its build log. **Open variant**
loads the new export in the same converter workbench, from which it
can be opened in either Studio edition.

A damped preset stages the geometry and marks its device assignment
for review. The [layout guide](../model/outrigger_layout.py.md) gives
the exact member mapping and modeling limits.


## Main GUI entry

The main GUI button "Outrigger layouts M0–M6 — replicate, belt and cap
trusses" opens this dialog for the selected export through
`application._open_linked_studio_stage`. It verifies the saved model hash and
that linked analyses are allowed, then starts the same module entry used by
both Studios.
