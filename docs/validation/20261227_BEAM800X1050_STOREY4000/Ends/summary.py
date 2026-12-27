from mass import *
def run():
    out=[]
    for layout in LAYOUTS[1:]:
        for typ,metrics in [('Column','side_equal30 diaphragm_local30 P_host_MPa PM_host_MPa added_axial30 added_PM30 added_PM35 added_PM_expected30'),
                            ('Wall','host_only local_vm combined_vm full_steel_vm')]:
            data=read(ROOT/f'Host{typ}_{layout}.csv')
            for fam in ('Gravity','ESM_ULS','MRSM_ULS','ESM_SLS','MRSM_SLS','ALL'):
                values=[r for r in data if fam=='ALL'or r['family']==fam]
                factor={'Gravity':1,'ESM_ULS':16,'MRSM_ULS':8,'ESM_SLS':8,'MRSM_SLS':4,'ALL':37}[fam]
                assert len(values)==factor*len(set(r.get('column',r.get('brace'))for r in values))
                for metric in metrics.split():
                    peak=max(values,key=lambda r:float(r[metric]))
                    keys={r.get('column',r.get('brace'))for r in values if float(r[metric])>1}
                    result=dict(layout=layout,host=typ,family=fam,metric=metric,rows=len(values),peak=peak[metric],
                        foot=peak['foot'],member=peak.get('column',peak.get('brace')),floor=peak['floor'],case=peak['case'],
                        above_one_members=len(keys)if not metric.endswith('_MPa')else '')
                    out.append(result)
                    if fam=='ALL'and metric in ('side_equal30','added_PM30','added_PM_expected30','combined_vm','full_steel_vm'):
                        print(layout,metric,round(float(peak[metric]),4),peak['case'],len(keys))
    save('HostSummary',out)
if __name__=='__main__':run()
