"""RAIN-2 (registered 31 Dec): what limits the deep rain of v2 (package B). python rain2.py CONFIG HR"""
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
    g=KEEP['dbg'];N_=lambda x:np.asarray(x,float);dp_=np.asarray(KEEP['deep']);sea=np.asarray(M.land)<.5;w=dp_&(N_(KEEP['Mb'])>=0)
    m9=N_(M.dsig)[:,None,None]*ps[None]/9.8 if hasattr(M,'dsig') else None
    F={k:N_(g[k]) for k in('pcape','pc_eff','qcv','pcape_bl','den','tau','Hc','satf','lim')};F['Mb']=N_(KEEP['Mb']);F['rain made']=N_(KEEP['prc']).sum(0)*86400;F['rain at ground']=N_(KEEP['P_sfc'])*86400
    det=np.maximum(np.where(True,0,0),0);el=N_(g['eta']);lu=N_(g['lu']);inc=N_(g['incl']);up=np.concatenate([el[1:],el[-1:]],0);D=np.maximum(np.where(inc>0,np.where(up>0,up,1.)-el,0),0)*lu*F['Mb'][None];F['water left in cloud']=D.sum(0)*86400
    F['Mb if no BL term']=np.minimum(np.maximum(F['pc_eff']+F['qcv'],0)/(F['tau']*np.maximum(F['den'],1e-6)),F['lim']);F['Mb if no QCV']=np.minimum(np.maximum(F['pcape']-F['pcape_bl'],0)/(F['tau']*np.maximum(F['den'],1e-6)),F['lim']);F['Mb = 0 share']=(F['Mb']<1e-6)*1.;F['kcb p']=N_(ps)*0
    lsc=N_(d['rain_lsrc'])*86400;F['grid rain']=lsc
    for nm,k,a,b in(('sea 5-15N',sea,5,15),('sea 5S-5N',sea,-5,5),('land 15S-5N',~sea,-15,5),('land 5-15N',~sea,5,15)):
        J_=((lat>a)&(lat<b))[None]&k;D_=J_&dp_;print('hour',HR,nm,'deep share %.2f'%(D_.sum()/J_.sum()),' '.join('%s %.4g'%(q,F[q][D_].mean()) for q in F if q!='kcb p'),'| all columns: rain %.1f grid %.1f'%(F['rain at ground'][J_].mean(),lsc[J_].mean()))
    os._exit(0)
L.global_lbc=g
S='/tmp/claude-0/s5/';sys.argv=['r5_ls.py','global',S+'jet/lib_nivar.npz',CF,'Nivar','30','/tmp/x.npz'];src=open(R+'r5_ls.py').read();exec(compile(src,'r5_ls','exec'),{'__name__':'__main__','__file__':R+'r5_ls.py'})
