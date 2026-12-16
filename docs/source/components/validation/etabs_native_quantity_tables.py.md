# ETABS native quantity table parser

**Canonical source:** [`components/validation/etabs_native_quantity_tables.py`](../../../../components/validation/etabs_native_quantity_tables.py)

## Function and evidence boundary

Reads native CSI ETABS DatabaseTables/material quantity data with explicit case, table/header and return-code validation. ETABS v23 six-field GetTableForDisplayArray wrapper is supported by source-specific tests. Quantity proof does not on its own resolve material self-weight and 32-support reaction discrepancies.

## Engineering acceptance

Source-file syntax and synthetic Python unit tests are separate from project-level ETABS↔OpenSees equivalence. Verification of the original EDB/Excel SHA, native 32-node support reactions, EQX/EQY/PDelta results, OpenSees solver convergence, and NBC 105:2025 acceptance remains **NOT VERIFIED** until original project evidence is generated and reviewed. Keep current filename schema and source code intact unless a complete tested migration is approved.

## Developer discipline

Read [canonical engineering rules](../../../../engineering/rules/CORE_RULES.md), current entry points and related tests before editing. Do not duplicate existing implementation, silently change physical loads or modify the original EDB. Record detailed run logs, source table names, units and files in one evidence folder. This guide documents current intended responsibility; it does **not** certify every branch or native case has been inspected.

## 2026-11-27 — gravity physical-equivalence evidence discovery

The direct gravity caller supplies its exact validated combination to the native database-table exporter. The exporter snapshots the separate DatabaseTables selection, clears cases, selects the requested combination, verifies readback and restores the original selection even if extraction fails. Missing selection APIs block scoped table collection rather than falsely claiming a matching result case. Catalog discovery now includes candidate families for all eight physical issues, including analytical connectivity, auto mesh, joint/edge constraints, section cuts and element joint forces. The manifest distinguishes no candidate, empty/failed candidate and nonempty raw candidate; no status certifies engineering equivalence. The existing evidence ZIP includes these files. Native table fields, case/step, units, topology, section-cut geometry and forces still need independent review. No source loads, stiffness or supports changed. Tests use synthetic CSI APIs; current EDB/workbook fingerprints unavailable.

## 2026-11-27 — direct analytical-element API extraction

Unlike authored PointObj/AreaObj/FrameObj tables, the analyzed CSI model exposes PointElm, AreaElm and LineElm. In the existing case-scoped native quantity extraction, the new helper requires read-back kN-m-C units (6), reads the analytical point name list, global XYZ, six local restraint flags, raw transformation matrix, parent object, named constraints, analytical line/area point connectivity and parent object identity. No geometric point merging or inference of actual physical supports from restraint counts. Records with API failures retain null fields plus errors. The new `ETABS_NATIVE_ANALYTICAL_MESH.json` is SHA256-linked in the manifest and included in existing direct evidence packaging. If APIs or generated mesh are unavailable, capture explicit failure; raw tables are retained. No source changes, no fabricated mesh, no internal MPC equations inferred. Public documented signatures from CSI ETABS 2016 (the installed v23 COM ABI needs native execution): [PointElm interface](https://docs.csiamerica.com/help-files/etabs-api-2016/html/c84a7f73-e47d-5191-a0d2-145a485df396.htm), [GetConstraint](https://docs.csiamerica.com/help-files/etabs-api-2016/html/8f0229a4-569d-a6c9-6055-04a6eb9b077e.htm), [AreaElm.GetPoints](https://docs.csiamerica.com/help-files/etabs-api-2016/html/259fd727-f33d-7889-6ee6-20db022a41d7.htm), [LineElm.GetObj](https://docs.csiamerica.com/help-files/etabs-api-2016/html/2e2f1431-3c90-9c08-f470-b8d90c5f5ce4.htm). Named constraint membership is not the generated internal shell-edge coefficient matrix. Maintain 32 physical supports plus 44 connected wall mesh points; full 1D+1L distinct from NBC mass. Test fake CSI return contracts, failure paths and existing manifest integration. Original EDB and current results unavailable; no private data uploaded.

## Generated analytical connectivity comparison

The analytical point and element query also runs when DatabaseTables selection fails. An invalid line or area name list retains geometry from other readable element families and reports the missing family explicitly. The frame crosswalk can resolve mixed lists when native rows are explicitly typed as Frame, their count agrees with `LineElm.Count`, and every element has two distinct analytical points and a registered frame parent. Shell-line rows remain in the raw table. Exact cross-model connectivity requires a resolved enumeration for each structural family.

On a disposable working copy, the direct gravity caller can pin the two validated constituent cases and the exact combination. The exporter verifies all three by readback and records their scope in the manifest. A successful name readback may contain unused trailing nulls in the COM array. A nonzero CSI status or extra non-null names blocks scoped extraction. An attached ETABS session still requires a valid initial selection snapshot.

The direct gravity caller now compares current native analytical mesh bytes with the exact assembly-data SHA recorded by the solved OpenSees result, using the original matching source EDB context. Spatial hashing searches adjacent coordinate bins with a 1e-6 m Euclidean tolerance; only mutually unique point matches are used. Structural elements must match source parent, element family and cyclic boundary connectivity (reverse area cycles separately reported). Per-parent counts, unmatched elements/points and ambiguous locations are preserved. A point outside element connectivity is not automatically merged or called a foundation. Different mesh refinement is a diagnostic difference, not an automatic physical rejection. Outputs `ETABS_OpenSees_Analytical_Mesh_Comparison.json` in the existing native quantity folder, included in the review ZIP. No constraint coefficients, stiffness or numerical forces are altered; internal edge MPC equivalence remains unverified. Synthetic tests check cyclic reorder, reversal, crossing ordering, coincident points and source crosswalk conflicts. Original native EDB/current solver result unavailable in this session.

## Refinement-aware geometry screening

Exact topology matching and geometric coverage are independent. For each original parent object, collinear frame segments are projected onto a shared axis and interval intersections computed. Convex coplanar shell triangles/quadrilaterals are projected into a common orthonormal plane and intersected using convex polygon clipping (Sutherland-Hodgman, 1974, DOI 10.1145/360767.360802). Internal pair overlap is screened before summing cross-mesh intersections; equal total area alone is insufficient. Report uncovered/extra measure and internal overlap, unsupported/nonplanar or nonconvex geometry, and the explicit numerical screening tolerance (line coordinate tolerance; shell 8 times tolerance times span). These are diagnostic numerical screens, not engineering tolerances. No topology, loads or stiffness changed. Exact matched native and OpenSees element IDs are retained. The native mixed-component CI test retrieves actual nodeCoord and eleNodes after a converged solve and compares with an exact and differently refined synthetic reference; it does not claim native CSI mesh validation. The current building requires local ETABS v23 evidence.


## 2026-12-02 — stream native CSV fingerprints

Reuse `components.inputs.project_output_layout.sha256_file`, which delegates to the canonical `components.shared.file_hashing.sha256_file` with 1 MiB blocks, for the completed raw-table CSV digest. The hash still covers exact published bytes including BOM and line endings. No COM query, table selection, field/row order, values, status or manifest schema changes. This bounds only the hash buffer; the native COM result arrays and CSV parser/writer allocations are unchanged. Existing failure handling is preserved. As before, the caller must prevent concurrent writers; the digest does not lock the source file.

Executed local Python 3.13.5 Linux benchmark, synthetic 34,800,000-byte CSV, seven alternating timing repetitions, one 58-byte row repeated 600,000 times. Whole-file read/hash median 51.778192 ms versus 1 MiB streaming hash 35.450210 ms (1.4605x); peak Python-tracked allocation measured separately 34,804,538 versus 2,102,270 bytes (93.96% reduction). Both paths produced identical SHA-256 `fce085c5619557a5aabd14df9213712918022f97408e8301f18f7e4156fa35de`. Benchmark uses the transcribed canonical hashing loop, not ETABS COM or the complete exporter. Raw timings in the agent edit record. Regression authored in `tests/verify_etabs_native_quantity_tables.py`; fresh CI and native extraction validation pending.

## 2026-12-03 — analytical line transformation evidence (F07)

The native mesh exporter now captures `LineElm.GetTransformationMatrix` once per analytical line ID, including lines recovered from the separately verified frame table fallback. The raw nine numeric direction cosines are retained without transposition, inferred orientation, or substitution of a FrameObj angle. A proper orthogonal matrix screen (1e-8, diagnostic geometry tolerance, not a force tolerance) rejects malformed, left-handed or nonfinite arrays. Null and per-ID errors remain explicit. The separate `line_axis_capture` summary in the mesh and manifest reports captured/missing counts without changing legacy connectivity status; downstream force acceptance must examine that summary, not infer axes from connectivity success. Area/point APIs, loads, restraints, stiffness and solver settings are unchanged. The additional query is required evidence, not a measured performance optimization.

Primary reference: CSI ETABS 2016 OAPI, [cLineElm.GetTransformationMatrix](https://docs.csiamerica.com/help-files/etabs-api-2016/html/7c35691a-6c81-6a07-c157-eb9e613233ba.htm), retrieved 2026-12-03. It declares a nine-value transformation array interface by element name (the nine-value shape is enforced by this diagnostic); the cited method page does not establish array layout for the project v23 COM binding. Confirm row/column convention, actual section-face coordinates and installed solver outputs before the raw matrix feeds the frame-section comparator. No native project execution has occurred. Synthetic tests in `tests/verify_etabs_native_quantity_tables.py` check one API call, raw order, bad return codes/shapes/values, and missing fallback axes. Fresh CI is required.

## 2026-12-04 — exact line endpoint orientation crosswalk and coordinate preparation

The existing `compare_analytical_mesh` now emits an additive `line_end_pairs` register for mutual-unique exact line connectivity matches only. It retains native analytical element ID, source parent, OpenSees tag, SAME/REVERSED endpoint order, both endpoint IDs and global XYZ in metres. The nominal analytical node is explicitly labelled `ANALYTICAL_NODE_NOT_FORCE_SECTION`; section equivalence stays `NOT_VERIFIED`. No extra COM calls, inferred transverse axes, offset correction, or force transport. Existing point/element matches and geometry-coverage status remain unchanged. The existing direct gravity caller writes the complete comparison JSON, so no new exporter is needed. Review the stored source EDB, solver input/result SHA and force reference points before applying the section comparator. Primary method references remain the CSI analytical API and the repository's [section force guide](result_interpretation.py.md).

Coordinate preparation validates unique incident node IDs once in first-seen order for each mesh instead of once per element incidence. Exact coordinate conversion, ordering, finite checks and geometry tolerances remain unchanged. Local synthetic Python benchmark of the native coordinate comprehension only: 3,400 quadrilateral cells, 13,600 incidences, 604 unique referenced nodes out of 1,057 generated coordinate records, nine alternating batches of eight repetitions; old median 7.518293 ms, new 0.935135 ms (8.0398x for the isolated step). Exact ordered dictionary equality checked. No overall model or native solver speed claim. New fixture covers both I/J orders, shared nodes and ambiguity exclusion; fresh repository CI pending.
## 2026-12-01 — docstring and citation pass

Added docstrings to 41 previously undocumented definitions.
Documentation only; behaviour unchanged (AST identical with docstrings stripped).
Limitation: Private and nested helpers only; native ETABS table reads were not run here and every manifest entry stays NOT_VERIFIED for engineering acceptance.

## RC wall and coupling reinforcement evidence

The converter stores `rc_reinforcement_evidence` in `OpenSees_Load_Conversion_Audit.json`.
The reader uses native table keys and the verified source EDB digest. Geometry,
material definitions, design inputs, design demands and detailing are identified
by table role. The record distinguishes an empty table, an unavailable table
and a failed table read. A design export uses the currently available solver
sidecars. An ordinary EDB-only conversion may have fewer result tables than
a separately opened source-and-results copy.

Uniform-reinforcing pier overwrites describe the ETABS design setup. Spandrel
design output reports calculated reinforcement demands. The review still needs
member-linked provided web and boundary bars and confinement, coupling-bar
geometry, ties and anchorage, plus evidence for the cyclic properties. The
converter archive does not enable project-calibrated NLTHA.
[CSI Assign Pier Sections](https://docs.csiamerica.com/help-files/etabs/Menus/Design/Shear_Wall_Design/SW_Assign_Pier_Sections.htm)
[CSI Shear Wall Design Manual, Appendix C](https://docs.csiamerica.com/manuals/etabs/Shear%20Wall%20Design/SWD-ACI-318-14.pdf#page=78)
