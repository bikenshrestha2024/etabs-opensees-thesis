# Active model selection
Validates an explicitly chosen canonical clear-beam rebuild. Requires completed rebuild status, source root, required export files and clear-beam policy. Returns the selected model SHA; does not certify native equivalence. Main GUI uses the shared folder variable for subsequently opened stages. Close earlier windows after switching.

## 2026-12-03 — canonical file fingerprinting

Clear-beam selection uses the canonical bounded-memory SHA-256 helper only after the existing rebuild status, ownership, required-file, weight-policy and assembly-error checks. The model digest and NOT_VERIFIED engineering status retain their original meaning. Hashing never caches path contents; SHA-256 remains the digest of exact bytes. No new timing measurement is claimed. Fresh CI and native execution remain required. See `engineering/agent_edits/2026-12-03/modal-model-history-provenance.json`.
