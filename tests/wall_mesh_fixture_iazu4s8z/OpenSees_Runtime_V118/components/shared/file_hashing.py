"""Single SHA-256 file digest used by the provenance code in ``components/``.

[REF none: standard library SHA-256 over file bytes; no literature basis]

About two dozen modules each carried their own copy of this loop. They now delegate here and
keep their original function names, so no caller changed. The digest is the lowercase hex
SHA-256 of the exact file bytes, read through a reusable buffer.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

__all__ = ["sha256_file", "DELEGATING_HELPERS"]

_SMALL_FILE_BYTES = 8 * 1024


def sha256_file(path) -> str:
    """Return the lowercase hexadecimal SHA-256 of the file bytes.

    Raises:
        OSError: The file could not be opened or read.

    References:
        [REF docs/source/components/shared/file_hashing.py.md]
    """
    with Path(path).open("rb") as stream:
        # Avoid allocating the streaming buffer for small provenance files.
        prefix = stream.read(_SMALL_FILE_BYTES)
        digest = hashlib.sha256(prefix)
        if len(prefix) == _SMALL_FILE_BYTES:
            return hashlib.file_digest(stream, lambda: digest).hexdigest()
        # Preserve the original read-until-EOF contract on short reads.
        if prefix:
            for block in iter(lambda: stream.read(_SMALL_FILE_BYTES), b""):
                digest.update(block)
        return digest.hexdigest()


# (module, function) pairs that delegate to ``sha256_file``; the test suite checks each one
# against ``hashlib`` so a copy cannot drift. Helpers with a different contract (bytes digest,
# text hashing, custom error type) are deliberately not listed.
DELEGATING_HELPERS = (
    ("components.equivalent_static.evidence_bundle", "sha"),
    ("components.equivalent_static.organized_exports", "_sha256"),
    ("components.gravity.comparison_bundle", "digest"),
    ("components.gravity.mesh_cases", "digest"),
    ("components.gravity.reaction_case_registry", "_sha256"),
    ("components.inputs.aw_sources", "_sha256"),
    ("components.inputs.etabs_excel_selection", "_catalog_sha256"),
    ("components.inputs.etabs_table_bundle", "_sha"),
    ("components.inputs.evidence_archive", "_sha256"),
    ("components.inputs.lfs_workbook_recovery", "digest"),
    ("components.inputs.model_aligned_reference", "_sha"),
    ("components.inputs.project_output_layout", "sha256_file"),
    ("components.model.readiness_available_values", "_sha256"),
    ("components.model.readiness_dashboard", "_sha256"),
    ("components.ui.organized_results", "sha256"),
    ("components.validation.etabs_eq_pdelta_native_extract", "_sha"),
    ("components.validation.floor_end_extraction", "sha256"),
    ("components.validation.gravity_etabs_direct", "_file_hash"),
    ("components.validation.gravity_native_equivalence_preflight", "_sha"),
    ("components.validation.seismic_review_bundle", "_sha"),
    ("components.validation.thesis_evidence_dashboard", "sha256_file"),
)
