# Actual assembled OpenSees 3D mesh viewer

**Code:** components/ui/assembled_mesh_view.py. The viewer is explicitly separate from ETABS model extraction and numerical assembly.

## Input provenance and semantics
- Reads *completed* OpenSees_Complete_Model_Data_V118.json and OpenSees_Complete_Model_Config_V118.json from the same selected export.
- Rejects the model when its recorded config_sha256 differs from actual config bytes (stale mesh). Does not invoke ETABS/COM, a solver, material changes, wall support or remeshing.
- 'floor_subdivisions = 4' means four divisions in each direction **per original floor source panel**, not a Plotly resolution control. It can produce 16 or more refined cells per panel once conforming joins are included. It can affect element count and gravity load path.
- Builds one aggregated Scatter3d line trace per family (floor shell, wall shell, other shell, frame), deduplicating shared edges. This avoids a separate Plotly trace per shell. All actual mesh edges remain present; no viewer-only coarsening occurs.
- Saves 02_MODEL/03_3D_VIEWS/OpenSees_Assembled_Mesh_3D.html with directory-local plotly.min.js. The saved generated HTML is for review only and has no structural verification status.

## GUI and CLI
- Main Import stage: **3D actual assembled 4×4 mesh (on demand; no ETABS rerun)**. The actual subdivision number appears in the HTML title; the button remains usable if it is 8 or 16 instead.
- Runs the HTML render in a background Python thread and opens the browser only after the file exists. The GUI rejects clicks during conversion and concurrent render attempts.
- Command line: python -m components.ui.assembled_mesh_view 'D:/Thesis Opensees/ETABS 11-16-2026/3'

## Performance
Original detailed source visualization runs during ETABS conversion; this actual assembled mesh viewer is **not added to that conversion critical path**. Generating and opening the HTML are independent manual actions. Large meshes still incur JSON parsing and browser rendering, and native performance must be measured in the existing ETABS_Conversion_Worker.log.

## Test and validation
Run python -m unittest tests.test_assembled_mesh_view. Synthetic tests verify unique shared edges, source configuration hash gate, output structure and no source mutation. Native ETABS/OpenSees gravitational response validation remains separate.

## 2026-12-01 — reuse validated mesh endpoint coordinates

The display-only edge builder previously converted and validated the same node coordinates for every unique edge endpoint. It now stores each immutable coordinate tuple after its first successful validation within one build. No persistent cache, no geometry rounding, no new edge deduplication, no mesh coarsening, and no change to category, edge direction, original source ordering, source configuration SHA gate or HTML output. First-use validation order remains unchanged; unused coordinates remain unused. The JSON-loaded model is not mutated during a build. Each subsequent call starts fresh.

Actual local Linux CPython 3.13.5 benchmark, manually copied original executable function bodies from source blob `d79e3a2a96d0f10dd9627403a93299beb08b805d` and applied the same coordinate dictionary change. Synthetic fixture: 25 independent horizontal layers; each has 25 by 23 nodes and 24 by 22 floor quads. For layer k=0..24, tag(i,j)=1+k*25*23+j*25+i, coordinates [i*.25,j*.25,(k+1)*3.8]. Each quad follows [tag(i,j),tag(i+1,j),tag(i+1,j+1),tag(i,j+1)] in row-major order. In each layer, frame segments follow i=0..23 at j=0,1. Total 14,375 nodes, 13,200 floor cells, 1,200 frame segments; 27,550 unique floor edges and 1,200 frame edges. Fixture outside timing; warm-up by full exact comparison; seven alternating repetitions. Median original 92.682137 ms, new 68.855883 ms, 1.346x. Every timed result matched the complete ordered category mapping. Compact JSON SHA-256 4cb9258bf2053f3c8466ff9826cd03f670960f3f30c79b1898e273ee8ea4144f. Separate tracemalloc trials (not part of timing) reported peak Python allocation 11,776,315 to 9,431,363 bytes. This is edge construction only; excludes JSON parsing, Plotly HTML creation, browser rendering and native analysis. No Windows timing. Synthetic fixture has only floor and frame categories; separate deterministic regression exercises all categories, duplicate edges, source order, exact coordinates, one validation per referenced tag, changed-source isolation and invalid coordinates. Existing render and stale-config tests retained. Public functions now use uniform structured source-reference docstrings. No reference-tag exceptions removed because this module was already tagged. Native equivalence and total GUI latency remain NOT_VERIFIED.
