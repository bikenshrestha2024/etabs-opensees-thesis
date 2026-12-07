# Root launcher numbering audit

The existing `tools/audit_active_repository.py` remains the canonical static inventory. Its `root_numbering` result counts all digit-prefixed root Python paths, including `01.py`, and reports duplicate numeric prefixes, gaps, invalid names, unregistered root files, missing registered files, case-insensitive collisions and registry-prefix mismatches. Historical nested archives are outside this check. An unregistered path is not proof of a redundant implementation. The legacy `numbered_alias_conflicts` field remains unchanged for compatibility.

Run from the repository root:

```powershell
python tools/audit_active_repository.py --output audit/active_inventory.json --fail-on-missing-canonical
python tools/audit_active_repository.py --output audit/numbering_inventory.json --strict-numbering
python -m unittest discover -s tests -p 'test_root_numbering.py' -v
```

Strict mode writes its report and exits 2 if numbering violations remain. Mandatory strict numbering CI is now enabled following the physical migration. The focused fixture tests run in repository-integrity CI. The active filename policy is two digits (01–99), and the check deliberately distinguishes root navigation from engineering IDs. It does not validate imports, GUI routes, mathematical equivalence or solver convergence.

Verification: the exact baseline audit blob `83a1fe43660d20cda16f666761600326d83e6eda` was reconstructed locally and checked with `git hash-object`. Three focused fixture tests initially errored because `root_numbering` was absent. After the patch, all three passed and the local audit and test files compiled. Full repository and native model tests were unavailable locally (GitHub DNS resolution blocked). No engineering parameters or filenames were changed. This paragraph records the earlier preparation stage; the current CI policy is stated above.

## Registry and reverse-reference report

The audit now derives the live canonical list from the shared [workflow registry](../components/shared/workflow_registry.py.md), reports all independent operations, and indexes literal launcher filename/stem references by source path and line. Matches include comments, documentation strings and tests; they are candidate dependencies, not verified runtime dispatch. Non-Python documents, binary workbooks, constructed paths and external commands require separate review. Existing strict root numbering behavior is unchanged.

## Source identity and publication

`source_scope` is `WORKING_TREE`. `git_revision` records the audit root's HEAD at the start of collection when Git can identify that checkout. Each Python entry derives symbols and SHA-256 from the same bytes, including a UTF-8 byte order mark when present. Edits in the working tree can differ from the recorded commit. For a review of exact Git objects, use the pinned discovery audit. [Pinned discovery guide](repository_semantic_discovery.py.md)

The `--output` file is published through the shared atomic JSON writer. Failed writes leave the previous report readable. A strict numbering, navigation or syntax gate still publishes the completed diagnostic report before returning exit code 2. [Output contract](../components/inputs/output_contract.py.md) · [Repository audit findings](../../../REVIEW_MAIN/09_REPOSITORY_AUDIT/REVIEW.md)

### Tracked-file migration candidates

`python tools/audit_active_repository.py --tracked-launcher-references --output audit/numbering_inventory.json` adds a tracked-file scan of supported UTF-8/UTF-16 text and workbook OOXML XML/relationship parts. The report contains paths, line/part locations, launcher names and unscanned paths/reasons, never cell contents. It does not resolve dynamically constructed references, unsupported binaries or distinguish all immutable history from active consumers. Text and workbook XML are capped at 8 MiB per file. Integrated CI publishes this report. No source file is rewritten.

## Post-migration navigation gate

Use `python tools/audit_active_repository.py --strict-numbering --strict-navigation --fail-on-missing-canonical` in the complete checkout. Strict navigation checks the program index against the registry and checks that each row links to the correct launcher and to the Markdown guide cited in that launcher's module docstring. The audit parses the docstrings without importing the launchers. Linked root launchers are a numbering violation. The reference matcher excludes guide filename suffixes such as `.md` and retains exact launcher filenames and bare module stems. Exit code 2 indicates a selected gate failed.

The gate checks visible links from the [launcher README](../../../launchers/README.md) to the program index and flags launcher rows copied into the README. It excludes comments and fenced examples from that README check. It also checks inline local paths in `docs/programs/*.md`. The report shows findings under `launcher_readme` and `program_index`. Link checks cover paths inside the checkout. External URLs and Markdown anchors are outside their scope.
