"""Check the saved full elastic-tower records and write the tables and figure.

Usage: python make_tables.py <folder that holds M0 to M6>
"""
import csv,json,sys
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
S=Path(sys.argv[1]); out=Path(__file__).resolve().parent; rows=[]; st=[]; dev=[]
for p in sorted(S.glob('M*/07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER/*/Completed.json')):
    d=json.loads(p.read_text(encoding='utf-8'))
    if d.get('level')!='ELASTIC_TOWER' or d.get('accepted_s',0)<40.9: continue
    f=p.parent; b=pd.read_csv(f/'Story_and_Base_History.csv'); s=pd.read_csv(f/'Storey_Forces_History.csv'); r=pd.read_csv(f/'Support_Reaction_History.csv')
    r.columns=[c.strip() for c in r.columns]
    s,r=(x[x.time_s>1e-6].reset_index(drop=True) for x in (s,r))
    row=dict(layout=p.parts[-5],direction=d['orientation'],record_s=d['accepted_s'],steps=d['accepted_steps'],dampers=d['devices'],energy_error_percent=round(100*d['energy_balance']['max_relative_error'],3))
    assert len(b)==len(s)==len(r) and np.allclose(b.time_s,s.time_s) and np.allclose(b.time_s,r.time_s)
    for a in 'XY':
        base=b[f'base_shear_{a}_kN'].to_numpy(); tot=s[f'S1_total_V{a}_kN'].to_numpy(); sup=r[[c for c in r if c.endswith(f'_F{a}_kN')]].sum(axis=1).to_numpy()
        peak=abs(base).max(); q=min(abs(tot-base).max(),abs(tot+base).max())/peak; z=min(abs(sup-base).max(),abs(sup+base).max())/peak
        row|={f'drift_{a}_percent':round(100*d['drift_screen'][a]['ratio'],3),f'drift_{a}_storey':d['drift_screen'][a]['storey'],f'end_drift_{a}_percent':round(100*d['end_drift'][a],3),f'base_shear_{a}_MN':round(peak/1e3,1),f'storey1_shear_gap_{a}_percent':round(100*q,2),f'support_sum_gap_{a}_percent':round(100*z,4),f'roof_disp_{a}_m':round(d['storey_peaks'][-1][f'{a}_disp'],3),f'roof_accel_{a}_g':round(d['storey_peaks'][-1][f'{a}_accel']/9.80665,2)}
    D=d['device_peaks']
    row|=dict(damper_peak_force_kN=round(max((abs(x['force_kN']) for x in D),default=0)) if D else '',damper_peak_stroke_mm=round(max((x['stroke_mm'] for x in D),default=0),1) if D else '',damper_energy_MJ=round(sum(x['energy_kJ'] for x in D)/1e3,1) if D else '')
    rows.append(row)
    st+=[dict(layout=row['layout'],direction=row['direction'],storey=x['storey'],drift_X_percent=round(100*x['X_drift'],4),drift_Y_percent=round(100*x['Y_drift'],4)) for x in d['storey_peaks']]
t=pd.DataFrame(rows); t.to_csv(out/'Kobe_Elastic_Tower.csv',index=False,lineterminator='\n'); pd.DataFrame(st).to_csv(out/'Storey_Drift.csv',index=False,lineterminator='\n')
print(t.T.to_string())
fig,ax=plt.subplots(1,2,figsize=(11.2,3.9),sharey=True,layout='constrained')
for k,a in enumerate('XY'):
    for j,(o,c) in enumerate((('XY','#2a78d6'),('YX','#eb6834'))):
        g=t[t.direction==o]; x=np.arange(len(g))+(j-.5)*.36; bars=ax[k].bar(x,g[f'drift_{a}_percent'],.33,color=c,label=f'Record pair {o}')
        ax[k].bar_label(bars,fmt='%.2f',fontsize=7,padding=2,color='#52514e')
    ax[k].set_xticks(range(len(g)),g.layout); ax[k].set_title(f'{a} direction',fontsize=10,loc='left'); ax[k].spines[['top','right']].set_visible(False); ax[k].grid(axis='y',color='#e4e3df',lw=.6); ax[k].set_axisbelow(True); ax[k].tick_params(length=0)
ax[0].set_ylabel('Peak storey drift (%)'); ax[0].set_ylim(0,1.5)
fig.legend(*ax[0].get_legend_handles_labels(),loc='outside upper right',ncols=2,frameon=False,fontsize=9)
fig.savefig(out/'Kobe_Peak_Drift.png',dpi=160)
