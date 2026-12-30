"""One page per closed window. [REF docs/source/docs/validation/20261230_REVIEW54/atlas54.py.md]"""
from pathlib import Path
from zipfile import ZipFile
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages

q = Path(__file__).resolve().parents[4]/'outputs/Study54/Review'
trace = pd.read_csv(q/'Trace54.csv').drop_duplicates('path').set_index('path')
inv = pd.read_csv(q/'Inventory54.csv')
grid = [
    ('beam','Beam','rotation_mrad','M_kNm','Chord rotation (mrad)','End moment (kN m)'),
    ('column','Column','rotation_mrad','M_kNm','Chord rotation (mrad)','End moment (kN m)'),
    ('panel','Wall panel','strain_milli','stress_MPa','Panel strain (‰)','Vertical stress (MPa)'),
    ('plate_average','Steel plate','wall_axial_milli','plate_mean_MPa','Mean RC strain (‰)','Mean plate −N/A (MPa)'),
    ('coupling','RC coupling','slip_mm','V_kN','Hinge slip (mm)','Shear (kN)'),
    ('brace','Steel brace','extension_mm','N_kN','Chord extension (mm)','Axial force (kN)'),
    ('damper','Damper','stroke_mm','F_kN','Terminal stroke (mm)','Basic force (kN)'),
    ('roof','Building','X_mm','Vx_MN','Roof X (mm)','Base shear X (MN)'),
    ('roof','Building','Y_mm','Vy_MN','Roof Y (mm)','Base shear Y (MN)')]
navy = '#14344B'
plt.rcParams.update({'text.color':navy,'font.size':8,'axes.labelcolor':navy,'axes.edgecolor':'#aec1c9',
                     'axes.spines.top':False,'axes.spines.right':False,'path.simplify':False,
                     'pdf.fonttype':42})
with ZipFile(q/'Curves54.zip') as src, PdfPages(q/'ResponseAtlas54.pdf') as pdf:
    for i,r in inv.iterrows():
        fig,axes = plt.subplots(3,3,figsize=(12,9.1))
        fig.subplots_adjust(left=.075,bottom=.12,right=.98,top=.849,wspace=.35,hspace=.55)
        fig.text(.045,.951,'REVIEW 54    /    SAVED EARTHQUAKE RESPONSE',weight='bold',color='#00766A')
        fig.text(.955,.951,f'{i+1:02d}   /   59',ha='right',weight='bold')
        fig.text(.045,.91,f'{r.layout}   ·   {r.series}   /   {r.motion}',fontsize=17,weight='bold')
        times = pd.read_csv(src.open(r.job+'/roof.csv')).record_s
        fig.text(.955,.913,f'{r.job}    |    record {times.iloc[0]:.3f} to {times.iloc[-1]:.3f} s',
                 ha='right',fontsize=9)
        for j,(ax,(k,label,x,y,xl,yl)) in enumerate(zip(axes.flat,grid)):
            path = r.job+'/'+k+'.csv'
            if path not in trace.index:
                assert k=='plate_average' or (k=='brace' and not r.brace) or (k=='damper' and not r.FVD)
                ax.axis('off')
                ax.text(.5,.65,label,ha='center',fontsize=11,weight='bold')
                msg = 'Only plate shear saved at the cut' if k=='plate_average' else 'Absent from this layout'
                ax.text(.5,.45,msg,ha='center',color='#725224',fontsize=9)
                continue
            d = pd.read_csv(src.open(path))
            loc = trace.at[path,'location'].split(' / UNVERIFIED')[0]
            ax.grid(color='#e5eef2',lw=.55)
            ax.set_axisbelow(True)
            ax.set_title(label+'   ·   '+loc,loc='left',fontsize=9.4,weight='bold',color=navy,pad=7)
            ax.set_xlabel(xl)
            ax.set_ylabel(yl)
            ax.plot(d[x],d[y],lw=.75,color='#255ca1' if j in (3,7,8) else '#00786e')
            ax.scatter(d[x].iloc[0],d[y].iloc[0],edgecolors=navy,c='white',s=19,zorder=4)
            p = abs(d[y]).idxmax()
            ax.scatter(d.at[p,x],d.at[p,y],c='#b34325',s=16,zorder=5)
        fig.text(.045,.042,'Open circle = start. Red dot = largest absolute ordinate. Selected channels differ by run. Plate is the X6 base cut over 6–8 m. The wall panel is a separate local measurement.',fontsize=8.6)
        fig.text(.045,.021,'The device sign is unverified. No local plate or frame fibre loops were recorded. No proposed replacement was simulated. Frame and wall samples are less frequent than accepted steps.',fontsize=8.6)
        pdf.savefig(fig)
        plt.close(fig)
