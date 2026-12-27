# Nominal inverted-V study

Use this common RC schedule for the M0–M6 thesis comparison with the earthquake action factor at 1.0 on adjacent RC members. The original 25-storey member sizes, floor heights and masses are unchanged. Nominal imbalance uses 30% residual brace compression, giving 4,601.92 kN downward at a paired CHS apex. The value is a project assumption. Devices receive no CHS imbalance. The comparison retains RC capacity shear, direct signed combinations, independent modal component bounds and isolated moment-frame checks.

## Selecting the bars

Read [Beams](Beams.csv) for longitudinal bars. Use [EnvelopeLinks](EnvelopeLinks.csv) by beam and zone for the final hoop diameter, legs and pitch. This replaces 16 support-only patterns, including 12 corner patterns. [BeamLinks](BeamLinks.csv) supplies extents and cover-related information. Use [ColumnConfinement](ColumnConfinement.csv), [Columns](Columns.csv) and [Joints](Joints.csv) for the same schedule.

At 28 unequal-depth intersections the longitudinal bars closest to the top belong to the 1,150 mm deep beam. Bars in the orthogonal 1,050 mm beam move inward 65 mm. With a 100 mm soffit difference, this places the deeper lower bars below the opposite bars. [Eight earlier lower-face deficits](CrossingChanges.csv) now have 125 mm clear. Across all 900 projected column crossings and 200 wall crossings the minimum is 25 mm. The [56 independent checks](DepthTransition.csv) use the same top datum. Anchorage and 3D development at 500 beam faces at walls remain open.

## Verification

The [audit](Audit.csv) covers 1,778 zones in 750 spans, 450 column storeys and 900 joint directions. All pass the specified strength screens. The strong-column check exempts 36 roof directions. The roof apex mechanism reaches 0.999904 at beams 522 and 523, leaving little reserve. The highest equivalent shear stress is 3.94149 MPa at the end of beam 403 on level 13.

The [layout replay](ByLayout.csv) and [family checks](LoadFamilies.csv) independently reproduce all seven envelopes from 41 signed or spectral groups each. Individual layouts have lower shear maxima because the common schedule independently envelopes gravity, nominal imbalance and torsion. At beam 403 the [combined reaction](ImbalanceEnvelope.csv) is 2,711.45 kN compared with 2,677.23 kN in any one layout. The previous Corner25/DirectPull and revised nominal Demand.json files have identical SHA-256 digests.

## Scope limits

Increasing tensile strength by 10% while retaining 30% residual compression gives 84 local stress flags, 100 with the larger reaction at both ends and 52 mechanism flags on the unchanged bars. These [sensitivity results](PullBounds.csv) concern held actions. Nonlinear performance, actual transfer, anchorage, confinement constructibility and the brace failure sequence require separate checks.

[NBC 105:2025 Annex B §1, p. 81](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=104) sets the steel-system scope. [§§6.1–6.2, pp. 93–94](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=116) cover inverted-V concentric bracing and adjacent members. [Table 5-2, rows 7 and 17](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=55) includes steel and RC composite braced systems. Whether this hybrid outrigger qualifies needs a system-specific decision. Excluding the additional amplification from the nominal thesis comparison confers no code exemption. The [separate comparison](../../Detail/AnnexB/ByLayout.csv) remains open.

Run `python -B "$F/nominal.py"` after the shared study scripts in the [reproduction instructions](../../README.md). No global analysis is launched by the nominal check.
