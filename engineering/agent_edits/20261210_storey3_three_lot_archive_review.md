# Storey 3/25 three-lot archive review — 2026-12-10

Editor: ChatGPT (GPT-6.2). Baseline: 7c10b12ed839bf36ab5d489e2dac2f4df1d888b2. Scope: user-provided ETABS screenshots and existing tracked V138 geometry; documentation only.

- Physical contract retained: 32 foundations plus 44 mesh points, separate 1.0D+1.0L gravity and NBC Table 5-1 mass. No source or solver edits.
- Recovered the 112 unique brace IDs and coordinates from archived data (blob 4f9e7c89d9e738e3a1e5ea705e29cf5fa51be09c); all 20 CO braces connect a wall joint to a column joint. 36 BT have two column joints; 56 CT are the roof candidates. Ten CO X-braced bays. Confirm against current private source before activation.
- Proposed equal-location replacement comparison: 20 FVD or 20 BRB, retain 92 ordinary braces, maintain actual ordinary brace law. No geometry or stability approval. L029 diagonal placement and L001 distinct vertical arrangement; L011 single published FVD tuple, L012 lower-storey numerical BRB reference area and Steel02 terms. Neither device is project-calibrated.
- Existing helper remains unchanged. Strict source purity, physical-weight review, native source identity and gravity/tangent stability remain mandatory. Do not activate published reference-only cards or mix sources to obtain PASS. Full record conventional first.
- Verification: archive object extraction and unique-count/group checks performed; document update read back byte-for-byte. No native ETABS/OpenSees execution, fresh CI, physical approval or current private source fingerprint established. No confidential local files or active overrides committed.
