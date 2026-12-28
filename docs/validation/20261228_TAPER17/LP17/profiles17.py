import csv
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
rows=list(csv.DictReader(Path('v17/Loma_floor_profiles.csv').open(encoding='utf8')))
fig,ax=plt.subplots(2,2,figsize=(7,5.1),sharey=True,layout='constrained')
for i,di in enumerate(['XY','YX']):
 for j,field in enumerate(['peak_U_mm','edge_drift_pct']):
  p=ax[i,j]; p.spines[['top','right','left']].set_visible(False)
  p.set_ylim(.4,25.7);p.set_yticks([1,5,10,13,17,21,25]);p.set_axisbelow(True)
  p.grid(color='#e5e9ed',lw=.65)
  for y in [13,25]:p.axhline(y,color='#96a1a9',ls=':',lw=1)
  for name,colour,style in [('M5','#994622','--'),('M6','#006477','-')]:
   for axis,alpha in [('X',.62),('Y',1.)]:
    q=[r for r in rows if r['direction']==di and r['layout']==name and r['axis']==axis]
    assert len(q)==25
    p.plot([float(r[field])for r in q],[int(r['storey']) for r in q],color=colour if axis=='Y' else ('#7D65A0'if name=='M5'else '#276FB2'),ls=style,lw=1.6,label=name+' '+axis)
  if not j:p.set_ylabel(di+'   /   Storey')
  if not i:p.set_title(['Centre displacement (mm)','Edge drift (%)'][j],size=11,weight='bold',color='#203e4e',pad=8)
  p.set_xlim(0,720 if j==0 else 1);p.tick_params(labelsize=9,length=0,pad=4)
  if i==1 and not j:p.legend(loc='upper left',fontsize=8,frameon=False,handlelength=2)
fig.savefig('profiles17.png',dpi=240)
