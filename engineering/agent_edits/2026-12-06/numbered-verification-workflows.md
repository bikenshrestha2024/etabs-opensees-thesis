# Numbered verification workflows

Edited with OpenAI Codex against GitHub main `cdd1c46f3df16a1febac1652d021088388e99818`. The exact model identifier was unavailable. The prior repository-navigation cleanup was replayed on that commit.

Launcher 35 exposes the existing single-file B01–B12 Verification Studio. Launcher 36 exposes the original and matched Soil C record audit. Both use their existing implementations. The readiness dashboard uses the Studio's stable ID. The frozen 56-path migration and original 01–34 display IDs retain their meanings. Source guidance, benchmark limitations, citations and current command examples are in the [program index](../../../docs/programs/00_PROGRAM_INDEX.md).

The numbered-dispatch and existing-output regressions failed before the changes and passed afterward. The focused Windows run recorded 55 passes, 2 skips and 25 passing subtests. The Studio ran B01–B11 with OpenSeesPy and reported 11 passes, plus an analytical B12 pass. It recorded 58 metrics at the existing 0.01 relative tolerance. The ground-motion route was exercised with empty local test directories to verify status and report output, and with an existing destination to verify byte preservation. Source A/B records and SeismoMatch session logs were unavailable for this run.

The project uses 32 physical foundation supports, 44 wall mesh points, full 1.0D + 1.0L gravity and separate NBC 105:2025 Table 5-1 seismic weight. The new routes provide component and provenance checks. Native project-model acceptance remains open.

Independent standards and request reviews identified source and report path collisions, a missing-directory diagnostic and documentation gaps. The follow-up checks guard registered waveform names even when the waveform is missing, reserve a fresh Studio comparison directory and verify visible launcher index links. The final focused run recorded 59 passes, 2 skips and 29 passing subtests. Before the follow-up, the full Windows suite recorded 3,872 passes and 80 skips. The Studio rerun after the follow-up again recorded 11 native component passes and one analytical pass.
