exec(open('/tmp/claude-0/wt/rain/_tmp/axi.py').read().split("if __name__=='__main__'")[0])
for Vm,rm in((40,40e3),(25,60e3)):
    for n,kw in(('capped + fa_ltg (exists, l 30)',dict(cap=True,free='ltg')),('capped + LTG l 75',dict(cap=True,free='ltg75')),('uncapped, V&H-like depth 800 m floor',dict(cap=800.))):
        q=axi(Vm,rm,.92,.75,dr=9e3,**kw);print(f'V{Vm} rm{rm/1e3:.0f} {n:36s}',' '.join(f'{k}={q[k]:.2f}' for k in('angle','u_min','r_w','w_max','r_v','vmax_ratio','M_rm','h_core')) if q else 'BLEW UP',flush=True)
