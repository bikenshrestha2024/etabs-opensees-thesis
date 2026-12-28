# Sizes and strengths on the run form

[Source](../../../../components/ui/size_strengths.py) · [Test](../../tests/test_size_strengths.py.md) · [Run form](studio_damped_nltha.py.md)

Shows the size of every member type and its unconfined and confined values. All numbers come from the saved design of the open model. Nothing is typed into the form.

| Function | Result |
| --- | --- |
| `size_cells` | One cell per member type for the line of sizes: beams, columns, shear walls, steel plate, coupling beams, steel braces, dampers |
| `strength_rows` | Table rows per member type and size: property, unconfined value, confined value, remark |
| `hoop_text` | Hoop diameters and spacings in one short phrase |
| `Panel` | The table with its two drop-down lists, member type and size |

**Unconfined and confined.** Unconfined is the concrete outside the hoops. Confined is the concrete inside them, by the model of Mander et al. 1988, doi:10.1061/(ASCE)0733-9445(1988)114:8(1804). The values come from [member strengths](../nbc105/member_strengths.py.md). Gravity, ESM and MRSM use the factored design stress and count no confinement. The web of a wall has no hoops, so the table says so.

**Steel members.** Hoops act on concrete only. Plates, braces and dampers therefore show the same value in both columns.

**Ribs.** The round brace needs none. Its diameter over wall is compared with the limit for a highly ductile round tube in [brace ends](../nbc105/brace_end.py.md).

**Coupling beams.** The small cages around the diagonal bars lie outside the hoop ratios of the tests behind the model. Their confined value only informs.

The form reads the designs of all linked layouts in a thread, so the window stays free while it loads.

These are research values for sizing. They are no design approval.
