# NBC 105:2025 Section 10 desktop review

[Source](../../../../components/ui/nbc105_section10.py)

Open **NBC 105:2025 → Section 10** from the converter or select **NBC
105:2025 §10 · Parts and Components** in either linked Studio Analysis
case list. The Studio workbench and NBC settings open the same review.

- **Component force** screens the 25% cutoff and structural influence before
  calculating Eq. 10.3(1). For a container, the entered contents are included
  in Wp. Select a Table 10-2 ductility class and a Table 10-3 importance
  class. The high-deformability option requires an evidence reference and
  a numerical value above 2.5 through 3.5. At a 0.5 s period difference,
  the review reports the continuous amplification endpoint of 1.0.
- **Connections and restraints** calculates the §10.1 reduced gravity-friction
  resistance and the §10.4(d) lateral safety-cable demand. A capacity
  comparison uses the entered verified value and flags attachment evidence.
- **Service cut-offs** checks an automatic trigger of at most 0.2g when
  continued operation presents excessive risk. Compare the weakest
  safe-shutdown equipment capacity with the entered trigger.
- **Code reference** covers the remaining component and installation
  obligations, with linked printed pages 49–52.

The canonical Clause 10 module owns each numerical formula. The desktop
review provides a demand and evidence check. Approved connections,
installation, serviceability, and equipment or test records require
project-specific verification. Building-response FVDs belong to the
structural analysis model. The review adds no loads to an open model.

[NBC 105:2025 official source, printed p. 49](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=72)
