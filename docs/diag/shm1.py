"""SHM-1 (registered 30 Dec): share and strength of shallow and deep clouds and their force on the wind, T42 Nivar. python shm1.py CONFIG HR"""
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
    J=lambda x:jnp.asarray(x,jnp.float32);t,d=M.column(J(T),J(q),J(u),J(v),J(ps),crx,want_diag=True,div=hor.to_nodal(st.divergence)*M.SEC)
    du,dv=np.asarray(d['u_cmt'],float)*86400,np.asarray(d['v_cmt'],float)*86400;Mc=np.asarray(M._cmt_M,float);sig=np.asarray(M.sig);dp=np.asarray(M.dsig)[:,None,None]*ps[None];lat=np.asarray(M.lat);deep=Mc.max(0)>1e-6
    F=M._sh_flx;Ms=np.asarray(F['M'],float);Mb=np.asarray(F['Mb'],float);sh=(np.abs(np.asarray(M._sh_du[0])).max(0)>0);bl=np.asarray(d['u_bl'],float)*86400;su=np.asarray(M._sh_du[0],float)*86400;sea=np.asarray(M.land)<.5;kcb=np.asarray(F['kcb'])
    print('hour',HR,'u_cmt holds deep + shallow')
    for a,b in((5,15),(-15,-5),(15,25)):
        J_=((lat>a)&(lat<b))[None,:]&sea;n=J_.sum();S_=sh&J_;Dp=deep&J_
        print('lat',(a,b),'sea: shallow %.2f deep %.2f both %.2f none %.2f | shallow Mb %.4f, 90 pct %.4f | base sigma %.3f, top (lowest sigma with M) %.3f'%(S_.sum()/n,Dp.sum()/n,(S_&Dp).sum()/n,(J_&~sh&~deep).sum()/n,Mb[S_].mean() if S_.any() else 0,np.percentile(Mb[S_],90) if S_.any() else 0,sig[kcb][S_].mean() if S_.any() else 0,np.mean([sig[Ms[:,x,y]>1e-4].min() for x,y in zip(*np.where(S_)) if (Ms[:,x,y]>1e-4).any()] or [0])))
        for k in range(len(sig)):
            if .68<sig[k]<1: print('   sig %.3f [u] %+5.1f | bl %+.2f shallow %+.2f deep %+.2f sum %+.2f m/s/day | in shallow columns %+.2f'%(sig[k],u[k][J_].mean(),bl[k][J_].mean(),su[k][J_].mean(),(du-su)[k][J_].mean(),(bl+du)[k][J_].mean(),su[k][S_].mean() if S_.any() else 0))
    os._exit(0)
L.global_lbc=g
S='/tmp/claude-0/s5/';sys.argv=['r5_ls.py','global',S+'jet/lib_nivar.npz',CF,'Nivar','30','/tmp/x.npz'];src=open(R+'r5_ls.py').read();exec(compile(src,'r5_ls','exec'),{'__name__':'__main__','__file__':R+'r5_ls.py'})
