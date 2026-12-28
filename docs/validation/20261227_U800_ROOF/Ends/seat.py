"""Three-dimensional equilibrium of a diaphragm and two side boxes. kN, m. [REF Ends/README.md]"""
from study import *
from itertools import combinations
from scipy.linalg import null_space
# Geometric tolerances are sensitivities.
D=1500
W=300
TW=65
TF=90
L=4400
Y=575
E=200.
MU=E/2.6
B=1300.
HEIGHT=590.
WEB=150.
FLANGE=100.
ZC=1050+HEIGHT/2
ECC=ZC-890
FS=.3105
AB,IB,IW,JB,AV,AH=head.section(W,D,TW,TF)
AHDR,IM,IZ,J,AZ,AX=head.section(B,HEIGHT,WEB,FLANGE)
BOX=AB*L*77.e-9
CROSS=AHDR*(2*Y-W)*77.e-9
SPAN=2*BOX+CROSS
@lru_cache(None)
def supports(offset,ratio):
    """One fixed and one sliding seat, re-derived spring stiffness. [REF Ends/README.md]"""
    k=np.zeros((15,15))
    for i,l in enumerate((Y+offset,Y-offset)):
        for r,ei,ga in ((0,E*IZ,MU*AX),(2,E*IM,MU*AZ)):
            ix=np.array([0,1,5,6])+r+5*i
            k[np.ix_(ix,ix)]+=head.shear_matrix(l,ei,ga)
        ix=np.array([4,9])+5*i
        k[np.ix_(ix,ix)]+=MU*J/l*np.array([[1,-1],[-1,1]])
    def rot(I,area):
        return 12*E*I/(L*(1+12*E*I/(L**2*MU*area)))
    ky=rot(IB,AV)
    kz=rot(IW,AH)
    ks=np.diag([2*E*AB/L,kz,4*ky/L**2,4*MU*JB/L,ky])
    trans=np.eye(5)
    trans[0,4]=ECC
    ends=[(1/sqrt(ratio),0),(sqrt(ratio),10)]
    for f,n in ends:
        k[n:n+5,n:n+5]+=f*trans.T@ks@trans
    rhs=np.zeros((15,2))
    rhs[5,0]=1
    rhs[7,1]=1
    rhs[9,0]=ZC
    disp=np.linalg.solve(k,rhs)
    reactions=np.array([f*ks@trans@disp[n:n+5,:] for f,n in ends])
    return reactions,disp[5:10,:]
def port(a,b,fixed,offset=0,ratio=1,friction=0):
    """Return delivered Hx,Hy,V,Mx,My,Mz at foot. Units kN and kNm. [REF Ends/README.md]"""
    p=np.array([(b-a)*G,-(a+b)*S])
    r=supports(offset,ratio)[0]@p
    ans=np.array([G*a,0,S*a,0.,0.,0.])
    for (h,mz,v,mx,my),y in zip(r,(-Y,Y)):
        v0=v/2+my/L
        h0=h-friction*abs(v-v0) if fixed else friction*abs(v0)
        w=mz/L
        ans+=np.array([h0,w,v0,(mx/2+y*v0-2910*w)/1000,2.91*h0-.8*v0,.8*w-.001*y*h0])
    return ans
def rotate(a,axis):
    """Map the wrench to global coordinates, accepting a single row or a matrix. [REF Ends/README.md]"""
    x,y=axis
    r=np.array([[x,-y,0],[y,x,0],[0,0,1]])
    return (np.array(a).reshape(-1,3)@r.T).reshape(np.shape(a))
@lru_cache(None)
def pad(t):
    """Exact minimax pressure for eight signed, opposed cheek pad pairs. [REF Ends/README.md]"""
    h=(2750-t)/2
    area=650*h
    M=[]
    for axis,z,y in product((0,1),(.025+h/2000,2.775-h/2000),(-.325,.325)):
        M.append([1.,0.,0.,0.,z,-y] if axis==0 else [0.,1.,0.,-z,0.,y])
    mat=np.array(M).T*area*.001
    A=mat[[0,1,3,4,5],:]
    assert np.linalg.matrix_rank(A)==5
    # Normals of the 5D feasible reaction zonotope are orthogonal to four independent columns.
    planes=[]
    for ix in combinations(range(8),4):
        u=null_space(A[:,ix].T)
        if u.shape[1]!=1:continue
        w=u[:,0]/np.abs(u[:,0]@A).sum()
        planes.extend([w,-w])
    faces=np.unique(np.round(planes,14),axis=0)
    return mat,np.insert(faces,2,0.,axis=1)
def steel(a,b,offset,ratio,mu):
    """Recheck strength with one fixed end and factored weight allowance. [REF Ends/README.md]"""
    p=np.array([(b-a)*G,-(a+b)*S])
    R,U=supports(offset,ratio)
    results=[]
    for (h,mz,v,mx,my),y in zip(R@p,(-Y,Y)):
        twist=my+ECC*h
        sigma=max(abs(mz-h*dy)*B/2/IZ+abs(mx-v*dy)*HEIGHT/2/IM for dy in [0,offset-y])
        tau=max(abs(h)/AX+abs(twist)/(2*(B-WEB)*(HEIGHT-FLANGE)*FLANGE),
                abs(v)/AZ+abs(twist)/(2*(B-WEB)*(HEIGHT-FLANGE)*WEB))
        ch=hypot(sigma,sqrt(3)*tau)/FS
        # Include 1.5 times the span steel plus a separate estimated 80 kN for apex fittings.
        extra=CROSS+80
        dead=1.5*(BOX*L/8+extra*L/8)
        m=abs(v)*L/4+abs(my)/2+dead
        vmax=abs(v)/2+abs(my)/L+1.5*(BOX/2+extra/4)
        wmax=abs(mz)/L
        hmax=abs(h)+abs(mu)*vmax
        fib=hmax/AB+m*D/(2*IB)+abs(mz)*W/(4*IW)
        flow=abs(mx)/2/(2*(W-TW)*(D-TF))
        tb=max(vmax/AV+flow/TW,wmax/AH+flow/TF)
        box=hypot(fib,sqrt(3)*tb)/FS
        sn=hmax*(1+6*440/560)/(390*560)+wmax*440/(560*390**2/6)
        st=1.5*hypot(vmax,wmax)/(390*560)+abs(mx)/2/(.20*560*390**2)
        seat=hypot(sn,sqrt(3)*st)/FS
        # Paired shear keys each fixed side, seated between cheek plates. Two 180 mm pins in double shear.
        key=hypot(hmax,wmax)/(.6*.9*.345*4*pi*180**2/4)
        bearing=hypot(hmax,wmax)/(.75*1.8*.345*2*180*100)
        slide=vmax/(300*300*.3105)
        dz=abs((U@p)[2])
        results.append([ch,box,seat,key,bearing,slide,dz,hmax,vmax])
    return np.max(results,axis=0)
