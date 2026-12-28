"""Independent guided face-transfer demands on wall posts and P36.
Use only the actual active X and Y panel bands and their unplated gap,
without assuming upper crossing into the coupling beam has weld support.
"""
from bearing import *
def check(settings,tr=None):
    if tr is None:tr=states(False,*settings)
    a=tr[:,6]
    h,v,m=tr[:,0],tr[:,2],tr[:,4]
    toe=.50*H/3.
    results={}
    for direction,top in [('X',H-1.5),('Y',TOP)]:
        length=top-BOTTOM
        mid=(top+BOTTOM)/2
        # Interface at x=300 mm. Fit a linear stress block to H and M.
        slope=12*(m+.3*v-mid*h)/length**3
        start=h/length-slope*length/2.
        q=v/length
        vm=[]
        for z,engaged in list((z,False)for z in np.linspace(BOTTOM,toe,121))+list((z,True)for z in np.linspace(toe,TOP,251)):
            s=min(z,top)-BOTTOM
            f=start*s+slope*s*s/2
            moment=BOTTOM*f+start*s*s/2+slope*s*s*s/3-.3*q*s
            hx=engaged*a*G-f
            nv=engaged*a*S-q*s
            my=-moment-z*hx+.5*nv
            sn=1.e3*abs(nv)/(560*400)+6.e6*abs(my)/(560*400**2)
            tau=1.5e3*abs(hx)/(560*400)
            vm.append((np.hypot(sn,sqrt(3)*tau).max()/310.5,z))
        assert np.allclose(f,h)and np.allclose(moment,m)
        seam_h=abs(h)/length+6*np.maximum(abs(m-mid*h),abs(m+.3*v-mid*h))/length**2
        bar=np.hypot(seam_h,sqrt(3)*q)/36/310.5
        results[direction]=dict(effective_seam_m=length,uncredited_m=TOP-top,post_vm=max(vm)[0],
            post_z_m=max(vm)[1],P36_seam_vm=max(bar),min_seam_thickness_mm=36*max(bar),transverse_kN=max(abs(tr[:,1])),
            roll_kNm=max(abs(tr[:,3])),yaw_kNm=max(abs(tr[:,5])))
    return results

def run():
    rows=[]
    for label,settings in [('guided',(50,.25,4,.05)),('aligned',(5,.8,1.25,.02))]:
        result=check(settings)
        for r in read(ROOT/'Ports.csv'):
            if r['role']!='Wall':continue
            axis='X'if float(r['dx']) else 'Y'
            rows.append(dict(layout=r['layout'],foot=r['foot'],floor=r['floor'],brace=r['brace'],axis=axis,
                    case=label,**result[axis],status='Isolated in-plane, needs host interaction and transverse connection.'))
        print(label,result)
    save('WallPost',rows)
if __name__=='__main__':run()
