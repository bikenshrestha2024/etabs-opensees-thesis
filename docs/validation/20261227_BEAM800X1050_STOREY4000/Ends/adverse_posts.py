"""Investigate independent sign of both sliding reactions in a wall arm.
No claim of transverse connection, moment development or RC anchorage.
"""
from adverse import adverse
from wall_post import *
def run():
    out=[]
    for mode,tol,ratio,mu,jam in [('normal',50,4,.05,False),('limited',10,1.50,.05,False),('backup',10,1.50,.10,False),('fault',10,1.50,.10,True)]:
        u=adverse(0,tol,ratio,mu,jam,True)
        table=check(None,tr=u)
        for axis,data in table.items():
            out.append(dict(scenario=mode,axis=axis,offset_mm=tol,stiffness_max=ratio,mu=mu,hard_stop=jam,**data))
            print(mode,axis,round(data['post_vm'],4),round(data['P36_seam_vm'],4),round(data['yaw_kNm'],2))
    save('AdversePosts',out)
if __name__=='__main__':run()
