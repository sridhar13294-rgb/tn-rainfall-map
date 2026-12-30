"""CMT-S (registered 30 Dec): the convective momentum tendency itself, T42 Nivar, after HR hours. python cmts.py CONFIG HR"""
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
    np.savez('/tmp/claude-0/cmts.npz',du=du,dv=dv,M=Mc,u=u,v=v,ps=ps,sig=sig,lat=lat)
    for a,b in((5,15),(-15,-5),(-5,5)):
        J_=(lat>a)&(lat<b);print('lat',(a,b),'deep share %.2f'%deep[:,J_].mean())
        for k in range(len(sig)):
            if sig[k]>.12: print('   sig %.3f [u] %+5.1f  [u] deep %+5.1f  cmt %+.2f m/s/day  in deep %+.2f  M %.4f'%(sig[k],u[k][:,J_].mean(),u[k][:,J_][deep[:,J_]].mean(),du[k][:,J_].mean(),du[k][:,J_][deep[:,J_]].mean(),Mc[k][:,J_][deep[:,J_]].mean()))
        ke=((u*du+v*dv)*dp/9.8).sum(0)/86400;x=ke[:,J_][deep[:,J_]];print('  column u.du+v.dv W/m2: mean %.2f, positive on %.0f %% | momentum sum %.1e'%(x.mean(),100*(x>0).mean(),(du*dp).sum(0)[:,J_].mean()/ps.mean()))
    os._exit(0)
L.global_lbc=g
S='/tmp/claude-0/s5/';sys.argv=['r5_ls.py','global',S+'jet/lib_nivar.npz',CF,'Nivar','12','/tmp/x.npz'];src=open(R+'r5_ls.py').read();exec(compile(src,'r5_ls','exec'),{'__name__':'__main__','__file__':R+'r5_ls.py'})
