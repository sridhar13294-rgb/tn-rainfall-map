"""RAIN-5 (registered 1 Jan): surface evaporation of the model itself against ERA5, sea and land, T42 Nivar. python rain5.py CONFIG 1"""
import sys,os,numpy as np
R='/tmp/claude-0/disp/scripts/regional/';sys.path[:0]=[R];CF,HR=sys.argv[1],int(sys.argv[2]);import r5_link as L,jax,jax.numpy as jnp
def g(M,st,cr,h,**k):
    import mm2
    hor=M.coords.horizontal
    from scipy.interpolate import RegularGridInterpolator as RI
    e=np.load('/tmp/claude-0/s5/land/land_nivar.npz');D=lambda x,h:e[x][h]*float(e[x+'__scale'])+float(e[x+'__off']);lat=np.asarray(M.lat);lon=np.asarray(M.lon) if hasattr(M,'lon') else np.arange(M.land.shape[0])*360/M.land.shape[0]
    P2=np.stack(np.meshgrid(lon,lat,indexing='ij'),-1)[...,::-1];era=lambda x,h:RI((e['lat'],np.r_[e['lon'],360.]),np.c_[D(x,h),D(x,h)[:,:1]],bounds_error=False)(P2);ld=np.asarray(M.land)>.5;REC=[]
    for hh in range(1,37):
        st,cr=mm2.integrate(M,st,cr,1);crx=dict(cr,doy0=jnp.float32(M.doy0),utc0=jnp.float32(M.utc0))
        if hh%6: continue
        from dinosaur import primitive_equations as pe
        aux=pe.compute_diagnostic_state_sigma(st.replace(tracers={}),M.coords);cl=np.asarray(hor.cos_lat)
        T=np.asarray((aux.temperature_variation+M.ref_t[:,None,None])/M.K,float);u=np.asarray(aux.cos_lat_u[0]/cl/M.MPS,float);v=np.asarray(aux.cos_lat_u[1]/cl/M.MPS,float)
        q=np.asarray(hor.to_nodal(st.tracers['specific_humidity']) if np.shape(st.tracers['specific_humidity'])[-2:]!=T.shape[-2:] else st.tracers['specific_humidity'],float);ps=np.asarray(jnp.exp(hor.to_nodal(st.log_surface_pressure))[0]/M.PA,float)
        J=lambda x:jnp.asarray(x,jnp.float32);t,d=M.column(J(T),J(q),J(u),J(v),J(ps),crx,want_diag=True,div=hor.to_nodal(st.divergence)*M.SEC)
        g_=lambda n:np.asarray(d[n],float);w=np.cos(np.radians(lat))[None]*(abs(lat)<=20)*np.ones(ld.shape);es=611.2*np.exp(17.67*(g_('Ts')-273.15)/(g_('Ts')-29.65));qs=.98*.622*es/(ps-.378*es);m=lambda a,k:float(np.nansum(a*w*k)/(w*k*np.isfinite(a)).sum())
        eE=-era('lh',hh)/3600/2.5e6*86400;rn=(g_('rain_csrc')+g_('rain_lsrc'))
        if rn.ndim==3: rn=rn.sum(0)
        REC.append([m(g_('E')*86400,1),m(eE,1),m(g_('E')*86400,~ld),m(eE,~ld),m(g_('E')*86400,ld),m(eE,ld),m(rn*86400,1),m(np.hypot(u[-1],v[-1]),~ld),m((qs-q[-1])*1e3,~ld),m(q[-1]*1e3,~ld),m(g_('Ts')-T[-1],~ld)]);jax.clear_caches()
        print(hh,'h E all %.2f ERA5 %.2f | sea %.2f ERA5 %.2f | land %.2f ERA5 %.2f | rain now %.2f | sea: lowest wind %.2f, qsea-qair %.2f g/kg, qair %.2f, Tsea-Tair %.2f'%tuple(REC[-1]),flush=True)
    os._exit(0)
L.global_lbc=g
S='/tmp/claude-0/s5/';sys.argv=['r5_ls.py','global',S+'jet/lib_nivar.npz',CF,'Nivar','40','/tmp/x.npz'];src=open(R+'r5_ls.py').read();exec(compile(src,'r5_ls','exec'),{'__name__':'__main__','__file__':R+'r5_ls.py'})
