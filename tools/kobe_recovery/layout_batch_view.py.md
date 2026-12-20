# Kobe batch dashboard

Open `One_Metre/Fitted_Kobe/Batch.html` beside its recorder folders. The [queue](layout_queue.py) publishes the snapshot. The [view](layout_batch_view.py) works offline. It requires no server or network access. The timestamp shows the publisher’s last update. The optional 30-second refresh reloads the page while visible. A stopped publisher leaves the last snapshot in place.

## Reading the table

The page covers all 14 M0–M6 cases in XY and YX. Active cases appear first. Each row identifies one layout and orientation. Within a row, X and Y denote the two structural response directions. Compare like orientations over the same accepted interval. Use both complete 40.94 s orientations before drawing conclusions from one earthquake.

| Column | Meaning |
|---|---|
| Accepted | Last committed motion time in seconds from the batch snapshot. A failed attempt does not advance this clock. |
| Retries | Failed attempts reported by the solver. Several may belong to one original interval. |
| Run | Hours spent in the dynamic stage from the worker timer. |
| s / 10 ms | Dynamic elapsed seconds × 0.01 divided by accepted motion seconds. This is an observed average including retries. The remaining record can run at a different rate. |
| Roof | Signed X and Y roof displacements at the first maximum absolute value of each component, converted from m to mm. |
| Base shear | Signed maximum by magnitude of each component of the summed support reactions in kN, using the native sign convention. |
| Centre drift | Largest absolute interstorey drift at the diaphragm centres, separately in X and Y, multiplied by 100 to express percent. |

Hover over a response to see its time. The six peaks may occur at different times. To plot a shear–displacement loop, use the signed columns from the **same row** of `Building_History.csv`. For deformation at one level, use adjacent signed displacements at the same time from `Storey_Centre_History.csv`. Check the [member and opening records](layout_native_record.py.md) when interpreting a change in loop shape. These outputs alone cannot establish material yielding or connection capacity.

## Source and checks

`render(data, root)` returns an HTML string. Pass the decoded batch snapshot and the path to `Fitted_Kobe`. The renderer writes no files. It resolves M6 under `Cube/{orientation}` and other cases under `Layouts/{layout}/{orientation}`. It omits unavailable links. Each case name with available files links to its recorder list. The navigation includes the M6 plots, mesh, material workbook and report when present.

The queue supplies the case state and verifies the solver and physical inputs. The view checks the matching progress receipt, case identity and clock. The [building history reader](m6_fitted_review.py) requires finite, strictly increasing samples from zero through the snapshot clock. It ignores uncommitted tail rows. When the worker and publisher clocks match, their accepted sample counts must agree. For an advancing worker the earlier snapshot still bounds the displayed response. The cache stores only peak values, times and count for each path, clock and file stamp.

A complete row requires the full solver receipt and endpoint. A missing, changed or inconsistent history suppresses its peaks and prompts a check. A row marked partial may still grow. Only a held case with a verified stop notice may show its partial peaks. Failed worker receipts suppress peaks even in a stale batch snapshot. The page does not qualify a mesh, assign a design rating, predict a finish date or change an analysis.

[Tests](../../tests/test_layout_batch_view.py) cover all rows, partial and complete states, subdivisions, writer tails, stale or missing clocks, inconsistent inputs, escaped messages and file availability.

**Stress checks** opens the [same study](m6_direct_view.py.md#stress-checks) as both Studio editions. Each case with scan data also links its individual wall and coupling histories, node inventory and any event details. A missing recorder means the page has no evidence for that channel. The dashboard never infers a pass from an absent events file.
