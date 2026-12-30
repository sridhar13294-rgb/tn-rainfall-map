"""LAND-5a (registered 30 Dec): surface energy balance over land against hourly ERA5, T42 Nivar 0-36 h. python land5.py CONFIG 1"""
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
        from dinosaur import primitive_equations as pe
        aux=pe.compute_diagnostic_state_sigma(st.replace(tracers={}),M.coords);cl=np.asarray(hor.cos_lat)
        T=np.asarray((aux.temperature_variation+M.ref_t[:,None,None])/M.K,float);u=np.asarray(aux.cos_lat_u[0]/cl/M.MPS,float);v=np.asarray(aux.cos_lat_u[1]/cl/M.MPS,float)
        q=np.asarray(hor.to_nodal(st.tracers['specific_humidity']) if np.shape(st.tracers['specific_humidity'])[-2:]!=T.shape[-2:] else st.tracers['specific_humidity'],float);ps=np.asarray(jnp.exp(hor.to_nodal(st.log_surface_pressure))[0]/M.PA,float)
        J=lambda x:jnp.asarray(x,jnp.float32);t,d=M.column(J(T),J(q),J(u),J(v),J(ps),crx,want_diag=True,div=hor.to_nodal(st.divergence)*M.SEC)
        g_=lambda n:np.asarray(d[n],float);Ts=g_('Ts');lwn=.97*(g_('lw_dn')-5.67e-8*Ts**4)
        mod=dict(sh=g_('H'),lh=2.5e6*g_('E'),swn=g_('sw_sfc'),lwn=lwn,skt=Ts,t2=T[-1],blh=g_('hbl10i'),tp=(g_('rain_csrc')+g_('rain_lsrc'))*86400);REC.append([[mod[n],{'sh':-era(n,hh)/3600,'lh':-era(n,hh)/3600,'swn':era(n,hh)/3600,'lwn':era(n,hh)/3600,'tp':era(n,hh)*24000}.get(n,era(n,hh))] for n in('sh','lh','swn','lwn','skt','t2','blh','tp')])
    X=np.array(REC);LT=(int(str(e['times'][0])[-2:])+np.arange(1,37)[:,None]-.5+lon[None]/15)%24;N=('sensible heat up','evaporation heat up','net sunlight','net longwave','skin T','lowest-level T / 2 m T','layer depth m','rain mm/day')
    for a,b in((5,15),(-15,5),(15,30)):
        for nm,l0,l1 in(('day 9-15',9,15),('night 21-03',21,27)):
            w=((LT>=l0)&(LT<l1))|((LT+24>=l0)&(LT+24<l1));W=w[:,:,None]&ld[None]&((lat>a)&(lat<b))[None,None,:]
            print('land',(a,b),nm,'n',W.sum())
            for q,n in enumerate(N): print('    %-26s model %8.1f  ERA5 %8.1f  diff %+7.1f'%(n,X[:,q,0][W].mean(),np.nanmean(X[:,q,1][W]),np.nanmean((X[:,q,0]-X[:,q,1])[W])))
    os._exit(0)
L.global_lbc=g
S='/tmp/claude-0/s5/';sys.argv=['r5_ls.py','global',S+'jet/lib_nivar.npz',CF,'Nivar','40','/tmp/x.npz'];src=open(R+'r5_ls.py').read();exec(compile(src,'r5_ls','exec'),{'__name__':'__main__','__file__':R+'r5_ls.py'})
