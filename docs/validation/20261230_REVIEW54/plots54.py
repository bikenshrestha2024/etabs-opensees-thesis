"""Export synchronized traces and selected figures. [REF docs/source/docs/validation/20261230_REVIEW54/plots54.py.md]"""
from pathlib import Path
from zipfile import ZipFile
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

q = Path(__file__).resolve().parents[4]/'outputs/Study54/Review'
art = q/'art'
art.mkdir(exist_ok=True)
m2 = 'OutriggerBeamsT1_M2_Loma-Prieta_XY_ULS_1'
m5 = 'OutriggerBeamsB21_M5_Gorkha_XY_ULS_1'
tr = pd.read_csv(q/'Trace54.csv')
ink,sea,red,blue,slate = '#17344c','#00786e','#b34325','#255ca1','#4b6275'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'text.color':ink,
                     'axes.labelcolor':slate,'xtick.color':slate,'ytick.color':slate,
                     'axes.spines.right':False,'axes.spines.top':False,
                     'axes.edgecolor':'#c7d5dd','axes.titlepad':10})
curves = ZipFile(q/'Curves54.zip')


def fetch(job,kind):
    path = job+'/'+kind+'.csv'
    d = pd.read_csv(curves.open(path))
    loc = tr.loc[tr.path==path,'location'].iloc[0]
    return d,loc


def page():
    fig,axs = plt.subplots(2,2,figsize=(10.5,7.55),layout='constrained')
    fig.set_constrained_layout_pads(w_pad=.12,h_pad=.12,hspace=.075,wspace=.06)
    for a in axs.flat:
        a.grid(True,color='#e4ebef',lw=.7)
        a.set_axisbelow(True)
        a.tick_params(length=0,pad=4)
    return fig,axs.flat


def labels(a,title,x,y):
    a.set_title(title,loc='left',weight='bold',fontsize=12)
    a.set_xlabel(x)
    a.set_ylabel(y)


def loop(a,x,y,title,xl,yl,color=sea):
    a.plot(x,y,lw=1.1,c=color)
    a.scatter(x.iloc[0],y.iloc[0],s=43,c='white',edgecolors=ink,zorder=4)
    p = np.argmax(abs(y))
    a.scatter(x.iloc[p],y.iloc[p],s=32,c=red,zorder=5)
    labels(a,title,xl,yl)


def save(fig,name):
    fig.savefig(art/(name+'.png'),dpi=170,facecolor='white')
    plt.close(fig)


def merge(first,other):
    assert np.allclose(first.record_s,other.record_s,atol=1e-6,rtol=0)
    return pd.concat([first,other.drop(columns=['elapsed_s','record_s'])],axis=1)


def export(s,name):
    s.to_csv(art/(name+'.csv'),index=False,float_format='%.10g',lineterminator='\n')


fig,ax = page()
p,_ = fetch(m2,'plate_average')
w,loc = fetch(m2,'panel')
loop(ax[0],w.strain_milli,w.stress_MPa,'RC panel   /   '+loc,'Vertical strain (‰)','Panel stress (MPa)')
loop(ax[1],p.wall_axial_milli,p.plate_mean_MPa,'Plate   /   base cut average','Mean RC axial strain (‰)','Plate −N / A (MPa)',blue)
loop(ax[2],p.wall_axial_milli,p.pier_mean_MPa,'Gross pier   /   same cut','Mean RC axial strain (‰)','Pier −N / A (MPa)')
v,_ = fetch(m2,'transfer')
for k,title,color in [('total_kN','Total',ink),('plate_kN','Plate',blue),('rc_kN','RC',red)]:
    ax[3].plot(v.record_s,v[k]/1000,c=color,lw=1.15,label=title)
labels(ax[3],'Shear transfer   /   same cut','Earthquake time (s)','V (MN)')
ax[3].legend(frameon=False,ncol=3,loc='upper left',fontsize=9)
ax[3].margins(y=.22)
save(fig,'wall')
s = merge(w,p)
fig,ax = page()
for i,(kind,b,h,sign) in enumerate([('beam',1.10,1.15,1),('column',1.30,1.30,-1)]):
    d,desc = fetch(m2,kind)
    assert desc==['380 / 100830 / J / y','1035 / 103290 / I / z'][i]
    d['edge_milli'] = d.curvature_km*h/2
    d['bending_MPa'] = sign*6*d.M_kNm/(1000*b*h*h)
    loop(ax[i],d.rotation_mrad,d.M_kNm,kind.capitalize()+'   /   '+desc,
         'Chord rotation (mrad)','Local end moment (kN m)',[sea,blue][i])
    loop(ax[i+2],d.edge_milli,d.bending_MPa,kind.capitalize()+'   /   gross bending',
         'Bending strain κh / 2 (‰)','Nominal M / Z (MPa)',[sea,blue][i])
    s = merge(s,d.rename(columns={k:kind+'_'+k for k in d.columns[2:]}))
save(fig,'frame')
export(s,'Sample')
fig,ax = page()
d,loc = fetch(m2,'coupling')
loop(ax[0],d.slip_mm,d.V_kN,'RC hinge   /   M2 '+loc,'Midspan slip (mm)','Shear (kN)')
loop(ax[2],d.slip_span_milli,d.gross_tau_MPa,'RC hinge   /   nominal comparison','Slip / clear span (‰)','V / gross area (MPa)')
z,tag = fetch(m5,'brace')
loop(ax[1],z.extension_mm,z.N_kN,'CHS 406.4 × 21   /   M5 '+tag,'Extension (mm)','Axial force (kN)',blue)
loop(ax[3],z.chord_milli,z.gross_MPa,'Brace   /   chord average','Extension / length (‰)','N / gross area (MPa)',blue)
save(fig,'links')
export(z,'Brace')
export(merge(d,v),'Transfer')
fig,ax = page()
f,loc = fetch(m2,'damper')
u,_ = fetch(m2,'roof')
loop(ax[0],f.stroke_mm,f.F_kN,'Damper   /   M2 '+loc.split(' / ')[0],'Stroke (mm)','Basic force (kN)')
loop(ax[1],f.v_mm_s,f.F_kN,'Same device   /   velocity','Relative speed (mm/s)','Basic force (kN)')
for i,c in enumerate('XY'):
    loop(ax[2+i],u[c+'_mm'],u['V'+c.lower()+'_MN'],'Building   /   global '+c,
         'Roof movement (mm)','Base shear (MN)',blue)
save(fig,'building')
export(merge(f,u),'Building')
fig,ax = page()
for i,job in enumerate(('window_05_M2','window_05_M4','window_01_M6',m2)):
    fv,tag = fetch(job,'damper')
    title = ['M2   /   Kocaeli XY','M4   /   Kocaeli XY','M6   /   Loma Prieta XY','M2 T1   /   Loma Prieta XY'][i]
    loop(ax[i],fv.stroke_mm,fv.F_kN,title+'   ·   '+tag[:6],'Stroke (mm)','Basic force (kN)',[blue,blue,blue,sea][i])
    ax[i].set(xlim=(-32,32),ylim=(-2400,2400))
save(fig,'fvd')
fig,ax = page()
for i,(job,mm) in enumerate([('window_05_M5',36),('L5R40_M5_Kocaeli_XY_ULS_1',55)]):
    plate,_ = fetch(job,'plate_average')
    name = ['P36','L5R40'][i]
    loop(ax[i],plate.wall_axial_milli,plate.plate_mean_MPa,name+'   /   '+str(mm)+' mm base plate',
         'Mean RC axial strain (‰)','Plate −N / A (MPa)',blue)
    loop(ax[i+2],plate.wall_axial_milli,plate.pier_mean_MPa,name+'   /   same gross pier',
         'Mean RC axial strain (‰)','Pier −N / A (MPa)',sea)
    ax[i].set(xlim=(-2.05,2.75),ylim=(-450,450))
    ax[i+2].set(xlim=(-2.05,2.75),ylim=(-75,55))
    export(plate,name)
save(fig,'kocaeli')
curves.close()
