# OpenSees slab and beam load transfer

## What to check first

For the M0–M6 studies, isolate mesh density, formulation, cracked stiffness and beam connectivity. Compare paired station forces, signed reactions, local rotations and edge shears under identical loads. Check a stand-alone plate first, then a loaded beam line and the entire floor. Do not apply a uniform percentage to beam forces. None of the references below verifies the M1 load split or establishes a passing beam size.

The first four studies use OpenSees or OpenSeesPy. The rest cover related theory, design and modelling. The notes describe their relevance to this thesis using available article text, abstracts and publication metadata.

### 1. Di Domenico et al. (2023)

[Nonlinear modeling of the ten-story RC building at E-Defense (2015): assessment with different modeling assumptions](https://doi.org/10.1007/s10518-023-01627-9)

**DOI** `10.1007/s10518-023-01627-9`

Start here. A ten-storey RC test building in OpenSees. The multilayer ShellMITC4 model used cells up to 0.50 × 0.50 m and divided beams at slab nodes. Compare against the effective-width alternative. Their mesh is a benchmark, not a prescribed size for this tower.

### 2. Feng et al. (2021)

[Numerical Simulation and Parametric Analysis of Precast Concrete Beam-Slab Assembly Based on Layered Shell Elements](https://doi.org/10.3390/buildings11010007)

**DOI** `10.3390/buildings11010007`

OpenSees beam subdivision and intermediate displacement constraints for layered slab shells. The specimens were precast. Check compatibility for a monolithic floor independently.

### 3. Arroyo et al. (2026)

[Effect of Slab Modeling Assumptions in Bidirectional Seismic Analysis of Low-Rise RC Frames: Comparing ACI 318, Eurocode 8, and Other Design Codes](https://doi.org/10.1002/esp4.70056)

**DOI** `10.1002/esp4.70056`

OpenSeesPy study of different slab stiffness assumptions under two horizontal components. Use for sensitivity design. Low-rise response does not establish high-rise acceptance.

### 4. Lu et al. (2018)

[A High-Performance Quadrilateral Flat Shell Element for Seismic Collapse Simulation of Tall Buildings and Its Implementation in OpenSees](https://doi.org/10.1080/13632469.2017.1297269)

**DOI** `10.1080/13632469.2017.1297269`

Benchmarks the nonlinear NLDKGQ shell, including RC specimens. The linear ShellDKGQ floor trial needs separate verification.

### 5. Bathe et al. (1985)

[A four-node plate bending element based on Mindlin/Reissner plate theory and a mixed interpolation](https://doi.org/10.1002/nme.1620210213)

**DOI** `10.1002/nme.1620210213`

Element theory. Investigate the displacement and rotation interpolation contributing to transverse shear at beam edges.

### 6. Bathe et al. (1987)

[A Simplified Analysis of Two Plate Bending Elements — the MITC4 and MITC9 Elements](https://doi.org/10.1007/978-94-009-3653-9_46)

**DOI** `10.1007/978-94-009-3653-9_46`

Theory of convergence. Use for interpreting refinement, separate from concrete cracking and load projection.

### 7. Batoz et al. (1982)

[Evaluation of a new quadrilateral thin plate bending element](https://doi.org/10.1002/nme.1620181106)

**DOI** `10.1002/nme.1620181106`

Classical discrete Kirchhoff quadrilateral benchmarks. DKQ is related theory and does not validate the exact OpenSees DKGQ implementation.

### 8. Masoudi et al. (2020)

[Revisiting flexural overstrength in RC beam-and-slab floor systems for seismic design and evaluation](https://doi.org/10.1007/s10518-020-00907-y)

**DOI** `10.1007/s10518-020-00907-y`

Evaluate how real slab participation affects beam flexural overstrength and capacity design. Numerical shell stiffness and real flange contribution are different questions.

### 9. Jiang et al. (2014)

[Modelling of Steel-Concrete Composite Structures in Fire Using OpenSees](https://doi.org/10.1260/1369-4332.17.2.249)

**DOI** `10.1260/1369-4332.17.2.249`

OpenSees example of beam, rib and slab modelling. Use for coupling concepts only. Its fire loading is outside the seismic validation scope.

## Implementation references

Compare the [OpenSees ShellDKGQ definition](https://opensees.berkeley.edu/wiki/index.php/ShellDKGQ), [MITC4 implementation](https://github.com/OpenSees/OpenSees/blob/master/SRC/element/shell/ShellMITC4.cpp) and [DKGQ implementation](https://github.com/OpenSees/OpenSees/blob/master/SRC/element/shell/ShellDKGQ.cpp). Rely on assembled nodal forces for the transfer check. Zero transverse shear strain channels on a Kirchhoff element do not mean zero shear transfer.
