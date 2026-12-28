"""Local U800 apex transfer study, kN, mm, rad. Preliminary elastic sensitivity."""
from itertools import product
from math import hypot, sqrt
import numpy as np
from trial import D,W,TW,TF,BOX_AREA,Z,CENTRE,T,C,G,S,RADIUS,SEAT,geometry,check,write
E=200.
MU=E/2.6
B=1300.
H=590.
WEB=150.
FLANGE=100.
ZC=1050+H/2
ecc=ZC-890
FS=.3105 # kN/mm², 0.9 x 345 MPa trial reference
states=(T,-C,-.54*C,-.30*C,0)
def section(b,h,t,f):
    a=b*h-(b-2*t)*(h-2*f)
    im=(b*h**3-(b-2*t)*(h-2*f)**3)/12
    iw=(h*b**3-(h-2*f)*(b-2*t)**3)/12
    j=4*((b-t)*(h-f))**2/(2*(b-t)/f+2*(h-f)/t)
    return a,im,iw,j,2*t*(h-2*f),2*f*(b-2*t)

def shear_matrix(l,ei,ga):
    v=12*ei/(ga*l*l)
    return ei/l**3/(1+v)*np.array([
        [12,6*l,-12,6*l],[6*l,(4+v)*l*l,-6*l,(2-v)*l*l],
        [-12,-6*l,12,-6*l],[6*l,(2-v)*l*l,-6*l,(4+v)*l*l]])

def head(offset,ratio,length):
    # Transverse y beam with slopes x'=-theta_z and z'=theta_x plus twist theta_y.
    a,im,iw,j,az,ax=section(B,H,WEB,FLANGE)
    k=np.zeros((15,15))
    for i,l in enumerate((CENTRE+offset,CENTRE-offset)):
        for r,ei,ga in ((0,E*iw,MU*ax),(2,E*im,MU*az)):
            ix=np.array([0,1,5,6])+r+5*i
            k[np.ix_(ix,ix)]+=shear_matrix(l,ei,ga)
        ix=np.array([4,9])+5*i
        k[np.ix_(ix,ix)]+=MU*j/l*np.array([[1,-1],[-1,1]])
    # Beam-centre equivalent springs of paired pin-ended longitudinal side boxes.
    # Positive y rotation translates a point above the junction in +x.
    _,ix,iz,jg,sv,sh=section(W,D,TW,TF)
    def equivalent(I,area):
        return 12*E*I/(length*(1+12*E*I/(length**2*MU*area)))
    ky=equivalent(ix,sv)
    kz=equivalent(iz,sh)
    # Axial midpoint support is tested with both ends active and torsion held at both ends.
    ks=np.diag([4*E*BOX_AREA/length,kz,4*ky/length**2,4*MU*jg/length,ky])
    R=np.eye(5)
    R[0,4]=ecc
    for f,n in [(1,0),(ratio,10)]:
        k[n:n+5,n:n+5]+=f*R.T@ks@R
    rhs=np.zeros((15,2))
    rhs[5,0]=1;rhs[7,1]=1;rhs[9,0]=ZC
    U=np.linalg.solve(k,rhs)
    supports=[f*ks@R@U[n:n+5,:] for f,n in [(1,0),(ratio,10)]]
    return supports,U[5:10,:]

def solve(offset,ratio,length):
    supports,flex=head(offset,ratio,length)
    a,im,iw,j,az,ax=section(B,H,WEB,FLANGE)
    Wt=a*(2*CENTRE-W)*77e-9
    eye=(geometry(650,70,150)['upper_setback_mm']+280)
    gap=eye*S+((eye*G-B/2)*G-130)/S-1050-H
    top_gap=eye*G-RADIUS*S-280*G-B/2
    check(gap>0 and top_gap>0,'insertion clearance')
    # A 480 x 590 gross steel block at each arm cut. A pin is further outboard.
    res=[]
    for left,right in product(states,repeat=2):
        x=(right-left)*G
        z=-(left+right)*S
        P=np.array([x,z])
        T1,T2=[k@P for k in supports]
        dx,rz,dz,rx,ty=flex@P
        err=T1+T2-np.array([x,offset*x,z,offset*z,890*x])
        err[[1,3]]+=CENTRE*(T2-T1)[[0,2]]
        err[[1,3,4]]/=CENTRE
        check(max(abs(err))<1e-6,'apex imbalance')
        # Gross block section at x=+/- B/2, stress contribution from signed line of action.
        lever=abs(G*ZC-S*B/2)
        arm=max(abs(left),abs(right))*hypot(G/(480*H)+lever/(480*H**2/6),
                 sqrt(3)*1.5*S/(480*H))/FS
        for side,values,y in [('A',T1,-CENTRE),('B',T2,CENTRE)]:
            h,mz,v,mx,my=values
            twist=my+ecc*h
            # Bending at the near side of the concentrated transfer, and the support itself.
            sigma=max(abs(mz-h*dy)*B/2/iw+abs(mx-v*dy)*H/2/im for dy in [0,offset-y])
            flow=abs(twist)/(2*(B-WEB)*(H-FLANGE))
            tau=max(abs(h)/ax+flow/FLANGE,abs(v)/az+flow/WEB)
            ch=hypot(sigma,sqrt(3)*tau)/FS
            # Track the corresponding signed reactions in a longitudinal box.
            box_weight=BOX_AREA*77e-9*length
            _,ib,iwb,jb,av,ah=section(W,D,TW,TF)
            box_dead=1.5*(box_weight*length/8+Wt*length/8)
            mpeak=abs(v)*length/4+abs(my)/2+box_dead
            Vmax=abs(v)/2+abs(my)/length+1.5*(box_weight/2+Wt/4)
            Wmax=abs(mz)/length
            fib=abs(h)/BOX_AREA+mpeak/Z+abs(mz)/2*W/2/iwb
            boxflow=abs(mx)/2/(2*(W-TW)*(D-TF))
            tb=max(Vmax/av+boxflow/TW,Wmax/ah+boxflow/TF)
            box=hypot(fib,sqrt(3)*tb)/FS
            # Solid seat. Entire side-box axial reaction to one end is retained as a bound.
            # Upper estimate for rectangular torsional shear at the smaller side.
            sn=abs(h)*(1+6*440/560)/(SEAT*560)+Wmax*440/(560*SEAT**2/6)
            st=1.5*hypot(Vmax,Wmax)/(SEAT*560)+abs(mx)/2/(.20*560*SEAT**2)
            seat=hypot(sn,sqrt(3)*st)/FS
            res.append(dict(span_mm=length,shift_mm=offset,stiffness_ratio_B_A=ratio,
                left_kN=left,right_kN=right,side=side,axial_x_kN=h,shear_z_kN=v,
                x_twist_kNm=mx/1000,z_bending_kNm=-mz/1000,y_bending_kNm=my/1000,
                y_crosshead_torque_kNm=twist/1000,H_share=h/x if x else None,
                V_share=v/z if z else None,displ_x_mm=dx,displ_z_mm=dz,twist_mrad=ty*1e3,
                arm_index=arm,head_index=ch,box_index=box,seat_index=seat,
                gap_mm=gap,return_mm=top_gap,shell_weight_kN=Wt,residual_kN=max(abs(err))))
    return res

def examine():
    global WEB, FLANGE, TW, TF, Z, BOX_AREA
    rows=[]; critical=[]
    for option,tw,tf,web,flange in [('Heavy',80,100,180,120),('Thin',60,80,150,100),('Revised',65,90,150,100)]:
        TW,TF,WEB,FLANGE=tw,tf,web,flange
        BOX_AREA,im,*_=section(W,D,TW,TF)
        Z=im/(D/2)
        for l,r,d in product([4400,6000],[.25,.5,1,2,4],[-50,0,50]):
            subset=solve(d,r,l)
            wt=2*BOX_AREA*4400*77e-9+subset[0]['shell_weight_kN']
            rows.append(dict(option=option,span_mm=l,shift_mm=d,stiffness_ratio_B_A=r,tw=tw,tf=tf,web=web,flange=flange,
                weight_4400_kN=wt,
                **{k:max(abs(i[k]) for i in subset if i[k] is not None) for k in
                ('H_share','V_share','x_twist_kNm','z_bending_kNm','y_bending_kNm','y_crosshead_torque_kNm',
                 'arm_index','head_index','box_index','seat_index','displ_x_mm','displ_z_mm','twist_mrad',
                 'gap_mm','return_mm','shell_weight_kN','residual_kN')}))
            if option=='Revised':critical.extend(subset)
        print(option,wt,max(i['box_index'] for i in rows if i['option']==option))
    write('Crosshead',rows)
    write('CriticalHeads',[max(critical,key=lambda i: i[k]) for k in ('head_index','box_index','seat_index')])
    return rows

if __name__=='__main__':examine()
