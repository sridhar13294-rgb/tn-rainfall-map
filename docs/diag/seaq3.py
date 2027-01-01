"""SEAQ-3 (registered 1 Jan): vapour budget of the sea layer by process. python seaq3.py CONFIG HR"""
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
    SEA=(np.asarray(M.land)<.5)&(abs(lat)<=20)[None,:] if False else (np.asarray(M.land)<.5)&(abs(np.asarray(M.lat))<=20)[None,:]
    lat=np.asarray(M.lat);w=np.cos(np.radians(lat))[None]*SEA;dpn=np.asarray(M.dsig)[:,None,None]*ps[None] if not M.hyb else np.asarray(M.pres(jnp.asarray(ps,jnp.float32))[1]);pm=np.asarray(M.pres(jnp.asarray(ps,jnp.float32))[0])/100
    m=lambda a,k=1:float((a*w*k).sum()/(w*k).sum()) if np.sum(w*k)>0 else np.nan
    lay={'below 950':pm>=950,'800-950':(pm>=800)&(pm<950),'500-800':(pm>=500)&(pm<800)};E=np.asarray(d['E'],float)*86400
    dpk=np.asarray(KEEP['deep']) if 'deep' in KEEP else np.abs(np.asarray(d['q_deep'])).max(0)>1e-12;shk=np.asarray(KEEP['shallow']) if 'shallow' in KEEP else (np.abs(np.asarray(d['q_shal'])).max(0)>1e-12)&~dpk
    print('hour',HR,'evaporation %.2f mm/day | deep share %.2f small %.2f none %.2f'%(m(E),m(dpk*1.),m(shk*1.),m((~dpk&~shk)*1.)))
    for nm,k in lay.items():
        f=lambda n:(np.asarray(d[n],float)*dpn*k).sum(0)/9.80665*86400
        print('   %-9s turbulence %+.2f deep %+.2f small %+.2f rain evap %+.2f grid cond %+.2f | clouds in deep columns %+.2f, in small %+.2f'%((nm,)+tuple(m(f(n)) for n in('q_bl','q_deep','q_shal','q_evap','q_lsc'))+(m(f('q_deep')+f('q_shal'),dpk),m(f('q_deep')+f('q_shal'),shk))))
    if 'Mb' in KEEP: Mb=np.asarray(KEEP['Mb'],float);print('   cloud-base flux deep %.4f (zero in %.2f of them) small %.4f kg/m2/s (zero in %.2f)'%(m(Mb,dpk),m((Mb<1e-5)*1.,dpk),m(Mb,shk),m((Mb<1e-5)*1.,shk)))
    os._exit(0)
L.global_lbc=g
S='/tmp/claude-0/s5/';sys.argv=['r5_ls.py','global',S+'jet/lib_nivar.npz',CF,'Nivar','30','/tmp/x.npz'];src=open(R+'r5_ls.py').read();exec(compile(src,'r5_ls','exec'),{'__name__':'__main__','__file__':R+'r5_ls.py'})
