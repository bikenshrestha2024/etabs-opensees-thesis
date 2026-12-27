"""X pier continuity bounds when the adjacent 1500 mm band is not restrained.
An adverse comparison. No extra stud weight, strength, or contact is added.
"""
from plate_check import pier_inputs,strip_rows,buckling,transfer
from mass import here,H,X,read,save

def main():
    baseline={r["pier"]:r for r in read(here/"Transfer.csv") if r["mode"]=="exchange"}
    data=[]
    for g,w,h,x,z,m in pier_inputs():
        if w==6000:continue
        assert h==X
        rows,n=strip_rows(w,h,g)
        checks=[transfer.strip(w,H,rows,n,e,K,"exchange",0)for e in (.5,.7)for K in (25,100,400)]
        peak=max(checks,key=lambda r:r["elastic_index"])
        # Same connector centres with no new support in the 1500 mm band.
        row=dict(pier=g["pier"],floor=g["floor"],height_mm=H,clear_panel_mm=X,
                 top_to_last_row_mm=H-max(rows),shanks=sum(n),**peak,
                 lower_panel_index=float(baseline[g["pier"]]["elastic_index"]))
        for k in (0,1,10,100):
            screen=buckling.solve_grid(w,H,tuple(m.sum(axis=0).ravel().tolist()),
                                       tuple(x.tolist()),tuple(z.tolist()),14,k)
            row[f"nominal_index_at_K{k}"]=screen["nominal_index"]
        row["status"]="UNCONFIRMED_BOUNDARY"
        data.append(row)
    assert len(data)==150
    save("UpperBand",data)
    for key in ("nominal_index_at_K0","nominal_index_at_K1","nominal_index_at_K10","nominal_index_at_K100","elastic_index"):
        print(key,max(r[key]for r in data),sum(r[key]>1 for r in data))

if __name__=="__main__":
    if not __debug__:raise ValueError("Assertions required")
    main()
