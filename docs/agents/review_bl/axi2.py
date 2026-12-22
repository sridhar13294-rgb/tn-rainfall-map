exec(open('/tmp/claude-0/wt/rain/_tmp/axi.py').read().split("if __name__=='__main__'")[0])
for Vm,rm in((40,40e3),(25,60e3),(15,100e3)):
    for n,kw in(('uncapped',dict(cap=False)),('CAPPED core RH92',dict(cap=True)),('cap floor 300 m',dict(cap=300.)),('cap floor 500 m',dict(cap=500.)),('capped, free K l75 MOIST',dict(cap=True,free='bryan')),('capped, free K l75 DRY',dict(cap=True,free='bryandry'))):
        q=axi(Vm,rm,.92,.75,dr=9e3,**kw);print(f'V{Vm} rm{rm/1e3:.0f} {n:26s}',' '.join(f'{k}={q[k]:.2f}' for k in('angle','u_min','r_w','w_max','r_v','vmax_ratio','v30max','M_rm','upflux100','h_core')) if q else 'BLEW UP',flush=True)
