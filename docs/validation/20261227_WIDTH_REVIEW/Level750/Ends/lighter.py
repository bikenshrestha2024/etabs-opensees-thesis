"""Independent box rigidity, strength and bearing sensitivity. No changes to the solver mass."""
from calculate import OUT,ROOF,SPECS,REF,GE,read,save,mech,details,np
import importlib.util
from itertools import product
from functools import lru_cache

class Section:
    def __init__(self,tw,tf,web,flange):
        """Each variant gets fresh stiffness functions and a separate geometry cache."""
        src=importlib.util.spec_from_file_location('box_assessment',ROOF/'seat.py')
        q=importlib.util.module_from_spec(src)
        src.loader.exec_module(q)
        q.TW,q.TF,q.WEB,q.FLANGE=tw,tf,web,flange
        q.AB,q.IB,q.IW,q.JB,q.AV,q.AH=q.head.section(q.W,q.D,q.TW,q.TF)
        q.AHDR,q.IM,q.IZ,q.J,q.AZ,q.AX=q.head.section(q.B,q.HEIGHT,q.WEB,q.FLANGE)
        q.BOX=q.AB*q.L*GE*1e-9
        q.CROSS=q.AHDR*(2*q.Y-q.W)*GE*1e-9
        self.span=2*q.BOX+q.CROSS
        self.q=q
    def stress(self):
        q=self.q
        vals=(q.T,-q.C,-.54*q.C,-.30*q.C,0)
        rows=[q.steel(a,b,o,r,.05) for a,b,o,r in product(vals,vals,(-50,0,50),(.25,.5,1.,2.,4.))]
        keys='head box seat key bearing slide dz_mm H_kN V_kN'.split()
        return dict(zip(keys,np.max(rows,axis=0)))
    @lru_cache(None)
    def leg(self,mode,dx,dy,fixed,label):
        _,mu,ratios,tol,_=next(s for s in SPECS if s[0]==label)
        q=self.q
        f=[q.T,-q.C,-.54*q.C,-.30*q.C,0] if mode=='CHS' else [5200.,-5200.,0.]
        w=np.array([q.port(a,b,fixed,o,r,t) for a,b,o,r,t in product(f,f,(-tol,0,tol),ratios,(-mu,mu))])
        return q.rotate(w,(dx,dy))
    def press(self,sample):
        out={}
        for label in ('guided','controlled'):
            A=self.q.pad(400)[0]
            E=np.linalg.pinv(A)
            faces=[self.q.pad(400)[1],np.vstack([E,-E]),details.elastic(230 if label=='controlled' else 360)]
            train=np.vstack(faces)
            cuts=np.cumsum([len(p) for p in faces])[:-1]
            parts={key:np.max(train@self.leg(*key,label).T,axis=1) for key in {p for st in sample for p in st}}
            peaks=np.max([sum(parts[k] for k in st) for st in sample],axis=0)
            for k,output in zip(['optimum','even','graded'],np.split(peaks,cuts)):out[label+'_'+k]=max(output)/REF
        return out
def run():
    ports=read(ROOF/'Ports.csv')
    sample={tuple(sorted((p['mode'],float(p['dx']),float(p['dy']),int(p['fixed'])) for p in g))
        for g in mech.group(ports).values() if g[0]['role']=='Column'}
    checks=[]
    for tw,tf,web,flange in [(65,90,150,100),(55,75,140,95),(50,70,130,90),(45,65,125,85),
        (45,60,120,80),(40,55,115,75),(35,50,110,70)]:
        q=Section(tw,tf,web,flange)
        c=q.stress()
        p=q.press(sample)
        checks.append(dict(web_mm=tw,flange_mm=tf,head_web_mm=web,head_flange_mm=flange,
            kN_per_bay=q.span,saved_kN=(checks[0]['kN_per_bay']-q.span) if checks else 0,
            **c,**p,gross_max=max(c[k] for k in ['head','box','seat','key','bearing','slide']),decision='HOLD'))
        print(tw,round(q.span,2),round(checks[-1]['gross_max'],4),round(p['controlled_graded'],4),flush=True)
        q.leg.cache_clear()
    assert abs(checks[0]['box']-.69244)<.0001
    save('Lighter',checks)
if __name__=='__main__':run()
