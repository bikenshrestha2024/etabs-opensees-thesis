# Depth650 member review after 15 quick checks

[Excel workbook](Depth650_P36_Cages_CHS25_M0-M6_2026-12-28.xlsx) · [Word report](Depth650_P36_Cages_CHS25_M0-M6_2026-12-28.docx) · [Record and model hashes](Window_register.csv)

The review covers both Loma Prieta directions in M0–M6 and Gorkha YX in M0. The original 36 mm plate, column reinforcement and CHS 406.4 × 20 mm sections remain in the running models. All trial results reuse the forces or deformations of those models. They cannot establish performance after a stiffness or mass change.

| Question | Finding | Next decision |
| --- | --- | --- |
| Was the 1.902 ratio caused by missing recorder fields? | M6 XY has all six plate actions. Its lower cut at record 8.435 s reproduces 1.90237. Vertical strain exceeds the elastic bound in all seven XY cases at this base strip. | Retain P36 for comparison. Do not adopt 55 mm on the end-cut comparison alone. |
| Can the 1,300 mm square columns keep their dimensions? | Trial cages at 450 positions give a maximum of 0.64106 on saved elastic combinations and 0.97258 at saved nonlinear samples. | Verify the 170 revised cages in a rebuilt model with confinement and three-dimensional detailing. |
| Can the 25 mm tube be substituted alone? | Static utilization drops to 0.66532. Nominal imbalance rises to 5,678 kN. This exceeds the receiving-beam shear screen in 128 of 168 zones and the flexural mechanism screen in 52 of 56 spans. | Keep the 20 mm comparison. Recheck end restraints, expected steel strength and beam response together. |

## Trace the results

- **Input basis.** [Depth650 source data](https://github.com/bikenshrestha2024/etabs-opensees-thesis/tree/main/docs/validation/20261227_DEPTH650_4000), [original cage selection](https://github.com/bikenshrestha2024/etabs-opensees-thesis/tree/c1ae9eef/docs/validation/20261227_DEPTH650_4000/SectionVerification14), [model routines](https://github.com/bikenshrestha2024/etabs-opensees-thesis/tree/c4cad7a5/components). The latest M6 YX result was held out of the original selection. Time in a window starts at zero. Add the recorded start time for earthquake time. The 4,865 saved member rows cover 41,290 cut samples at a coarser cadence. Do not treat sampled P–M–M or N–M–V as full-step maxima.
- **Plate.** [Pier results](Plate_windows.csv) contain 3,375 observations across 225 piers. Empty fields mean unavailable. The 2,025 observations with V, N and M include 85 project strip ratios above one. At each instant use simultaneous N, M and V. The workbook recalculates M6 XY at 8.435 s, while the maximum for 55 mm occurs at 8.455 s. Do not treat the [AISC 341-22 §H6](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=180) shear expression as approval of a composite wall or as the strip interaction equation.
- **Force recovery.** [Interface series](Interface_history.csv), [Gauss envelopes](Plate_gauss.csv), [support comparison](Support_comparison.csv), [independent panel tests](Panel_benchmark.csv). Local X6, x = 6–8 m at y = 6 m. At z = 2.5 m subtract the transported lower force from the adjacent row and remove applied gravity. The unresolved transient remainder still includes inertia, damping and constraints. The conditional row-average bounds assume the same tensile axial resultant and use n22 times panel width divided by four per point. GP order in descending x is +, −, −, + around each panel centre. Values within one envelope need not be simultaneous. Support comparison groups nodes 8, 13, 23 and 24 about (6, 9) m and includes translated base loads. Differences have units of kN or kNm. Fraction divides absolute peak difference by peak absolute group reaction for each component.
- **Column recheck.** [Trial schedule and ties](Static_columns.csv), [static combinations by family](Static_families.csv), [joint checks](Static_joints.csv), [16 proposed bar moves](Static_lanes.csv), [window maxima](Column_windows.csv). All columns use M45, Fe550 and the same bars in each layout. Static ratios reproduce the project action conventions. In Column_windows a blank installed ratio denotes an out-of-domain axial force. Trial peak time, end and P, My, Mz are concurrent. The separate peak compression and installed material ratios can occur at other times. Check confinement, splices, anchors and bar continuity before any construction use.
- **Steel.** [Static braces](Brace_static.csv), [20 and 25 mm comparisons](Brace_windows.csv), [simultaneous leg pairs](Brace_pairs.csv), [apex scenarios](Apex_zones.csv). Static checks use K = 1 at the workpoints, E = 200 GPa and curve b with imperfection 0.34. Model markers use 210 GPa. The deformation comparator uses 200 GPa and assumed Ry = 1.10. The no-credit sensitivity limits the benefit of D/t. For each apex the local reaction changes in proportion to the tube area at fixed strength and a 30% residual share. The same span mechanism repeats across three zones. The separate Annex B factor of 2.75 remains a sensitivity outside this comparison.
- **Recorder repeats.** After the current queue, repeat Loma Prieta XY M0–M5 for missing axial force, moment and out-of-plane actions. Repeat Loma Prieta YX M0 and Gorkha YX M0 for missing out-of-plane actions. Also instrument M6 XY before resizing. At both adjacent rows save all nodal resisting forces and couples, section forces and strains at each of the four integration points, and interface inertia, damping and constraint contributions at the same accepted times. Check the mesh and plate-to-boundary transfer independently. Preserve all original intervals.

## Reproduce the separate plate test

Use an independent OpenSeesPy process in an empty folder. This example initializes a new domain for each case and writes panel.json. The [OpenSees source](https://github.com/OpenSees/OpenSees/blob/master/SRC/element/shell/ASDShellQ4.cpp#L1655-L1694) returns separate global and section responses. The benchmark demonstrates the difference between the quantities under prescribed kinematics. It does not reconstruct the building history.

```python
"""Six-panel P36 force recovery unit check. Run separately in OpenSeesPy. No building model or file input."""
import math, json
from pathlib import Path
import openseespy.opensees as ops
import numpy as np
x=[8.,7.6,7.5,7.2,6.8,6.4,6.]
H=2.5
def run(mode):
    ops.wipe()
    ops.model('basic','-ndm',3,'-ndf',6)
    ops.nDMaterial('J2Plasticity',1,2e8/1.2,2e8/2.6,345000.,345000.,0.,0.)
    ops.nDMaterial('PlateFiber',2,1)
    ops.section('LayeredShell',3,3,2,.036)
    for j,X in enumerate(x):
        ops.node(1+j,X,6.,0.)
        ops.node(11+j,X,6.,H)
        ops.fix(1+j,*[1]*6)
        ops.fix(11+j,0,1,0,1,1,1)
    for j in range(6):
        ops.element('ASDShellQ4',8006416+2*j,1+j,2+j,12+j,11+j,3,'-noeas','-drillingNL')
    # Auxiliary free spring keeps an equation for the Transformation handler.
    ops.node(100,0.,0.,0.)
    ops.node(101,0.,0.,0.)
    ops.fix(100,*[1]*6)
    ops.fix(101,0,1,1,1,1,1)
    ops.uniaxialMaterial('Elastic',4,1.)
    ops.element('zeroLength',200,100,101,'-mat',4,'-dir',1)
    ops.timeSeries('Linear',1)
    ops.pattern('Plain',1,1)
    ex,ez,k=mode
    for j,X in enumerate(x):
        ops.sp(11+j,1,ex*H)
        ops.sp(11+j,3,(ez+k*(7-X))*H)
    ops.constraints('Transformation')
    ops.numberer('Plain')
    ops.system('BandGeneral')
    ops.integrator('LoadControl',.05)
    ops.algorithm('Linear')
    ops.analysis('Static')
    assert ops.analyze(20)==0
    val=np.zeros(10)
    for j in range(6):
        tag=8006416+2*j
        f=np.asarray(ops.eleResponse(tag,'globalForce') or ops.eleResponse(tag,'globalForces')).reshape(4,6)
        n=np.asarray(ops.eleResponse(tag,'stresses')).reshape(4,8)
        a,b=x[j:j+2]
        w=a-b
        arm=np.array([a,b,b,a])-7
        xp=.5*(a+b)+.5*w/math.sqrt(3)*np.array([1,-1,-1,1])
        bot=f[:2]
        val+=np.array([bot[:,0].sum(),bot[:,2].sum(),np.dot(arm[:2],bot[:,2]),-bot[:,4].sum(),w*n[:,1].mean(),w*np.mean((7-xp)*n[:,1]),w*n[:,2].mean(),f[:,0].sum(),f[:,2].sum(),np.dot(arm,f[:,2])-f[:,4].sum()-H*f[2:,0].sum()])
    v,N,arm,couple,ng,mg,vg,rv,rn,rm=val
    assert max(abs(rv),abs(rn),abs(rm))<1e-5
    return [*mode,v,N,arm,couple,arm+couple,arm+couple+H*v/2,ng,mg,vg,rv,rn,rm]
if __name__=='__main__':
    rows=[run(m)for m in [(1.e-4,0.,0.),(0.,1.e-4,0.),(0.,0.,1.e-4),(.0004,.0016,.0005),(-.0004,.0016,.0005)]]
    print(ops.version())
    for row in rows:print(np.round(row,6))
    Path('panel.json').write_text(json.dumps(rows))
    ops.wipe()
```
