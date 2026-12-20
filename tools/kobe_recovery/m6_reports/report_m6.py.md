# Word study note

Run in the publication directory with the path to the installed documents helper as its argument. Use the paired Results.json, equations, load convention and references to generate the Word study note with native footnotes. Project-specific values in the narrative are tied to the documented M6 variant. Recheck those statements whenever the basis or catalog changes.

When the three beam 829 controls, the matching rejection data and the shared XY inputs are available, [the recovery checks](../m6_recovery_report.py) populate `joints.controls.beam829`. Both builders omit this section for older snapshots. Incomplete staging leaves it out. A mismatched history, input or rejection digest stops collection.

Excel **Beam 829** and the Word page **Beam 829 at a reversal** distinguish the rejected Newton correction at 2.51 s from the local prescribed movement. The two triangular trials have identical history digests and count as one set. For each path, each solver faces three static and four transient resolutions, both with and without the slab. The transient work table uses complete slab runs with [Newton initialThenCurrent](https://openseespydoc.readthedocs.io/en/latest/src/newton.html). Work integrates signed spring shear against slip by trapezoids. It is specific to the imposed path. The tests cannot establish the physical slip or cause of the full-building rejection.

See [M6 workflow](../M6.md) for reproduction instructions and limitations.
