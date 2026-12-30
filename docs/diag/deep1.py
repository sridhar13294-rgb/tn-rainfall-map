"""DEEP-1 (registered 30 Dec): share of deep and shallow columns, complete IFS scheme (v2). python deep1.py CONFIG HR"""
import sys,os,numpy as np
R='/tmp/claude-0/disp/scripts/regional/';sys.path[:0]=[R];CF,HR=sys.argv[1],int(sys.argv[2]);import r5_link as L,jax,jax.numpy as jnp
def g(M,st,cr,h,**k):
    import mm2
    hor=M.coords.horizontal
    st,cr=mm2.integrate(M,st,cr,HR);M._carry=crx=dict(cr,doy0=jnp.float32(M.doy0),utc0=jnp.float32(M.utc0))
    from dinosaur import primitive_equations as pe
    aux=pe.compute_diagnostic_state_sigma(st.replace(tracers={}),M.coords);cl=np.asarray(hor.cos_lat)
    T=np.asarray((aux.temperature_variation+M.ref_t[:,None,None])/M.K,float);u=np.asarray(aux.cos_lat_u[0]/cl/M.MPS,float);v=np.asarray(aux.cos_lat_u[1]/cl/M.MPS,float)
    q=np.asarray(hor.to_nodal(st.tracers['specific_humidity']) if np.shape(st.tracers['specific_humidity'])[-2:]!=T.shape[-2:] else st.tracers['specific_humidity'],float);ps=np.asarray(jnp.exp(hor.to_nodal(st.log_surface_pressure))[0]/M.PA,float)
    import ifs_phys2 as I2;KEEP={}
    for nm in dir(I2):
        fn=getattr(I2,nm)
        if callable(fn) and getattr(fn,'__module__','')=='ifs_phys2' and nm!='plume':
            def wrap(fn=fn,nm=nm):
                def w(*a,**k):
                    r=fn(*a,**k)
                    if isinstance(r,dict) and 'deep' in r and 'shallow' in r: KEEP.update(r)
                    return r
                return w
            setattr(I2,nm,wrap())
    J=lambda x:jnp.asarray(x,jnp.float32);t,d=M.column(J(T),J(q),J(u),J(v),J(ps),crx,want_diag=True,div=hor.to_nodal(st.divergence)*M.SEC)
    du,dv=np.asarray(d['u_cmt'],float)*86400,np.asarray(d['v_cmt'],float)*86400;Mc=np.asarray(M._cmt_M,float);sig=np.asarray(M.sig);dp=np.asarray(M.dsig)[:,None,None]*ps[None];lat=np.asarray(M.lat);deep=Mc.max(0)>1e-6
    dp_,sh_,Mb=[np.asarray(KEEP[x]) for x in('deep','shallow','Mb')];Pr=np.asarray(KEEP['P_sfc'])*86400;sea=np.asarray(M.land)<.5
    for a,b in((5,15),(-15,-5),(15,25)):
        J_=((lat>a)&(lat<b))[None,:]&sea;n=J_.sum();D_=dp_&J_;S_=sh_&J_
        print('hour',HR,'lat',(a,b),'sea: deep %.2f shallow %.2f | Mb deep %.4f shallow %.4f | rain of deep columns %.1f mm/day, all sea %.1f'%(D_.sum()/n,S_.sum()/n,Mb[D_].mean(),Mb[S_].mean(),Pr[D_].mean(),Pr[J_].mean()))
        for k in range(len(sig)):
            if .8<sig[k]<.94: print('   sig %.3f cloud force %+.2f, in shallow %+.2f, in deep %+.2f'%(sig[k],du[k][J_].mean(),du[k][S_].mean(),du[k][D_].mean()))
    os._exit(0)
L.global_lbc=g
S='/tmp/claude-0/s5/';sys.argv=['r5_ls.py','global',S+'jet/lib_nivar.npz',CF,'Nivar','30','/tmp/x.npz'];src=open(R+'r5_ls.py').read();exec(compile(src,'r5_ls','exec'),{'__name__':'__main__','__file__':R+'r5_ls.py'})
