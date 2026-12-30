"""LAND-7 (registered 31 Dec): which cloud blocks the sunlight over land, T42 Nivar 0-36 h. python land7.py CONFIG 1"""
import sys,os,numpy as np
R='/tmp/claude-0/disp/scripts/regional/';sys.path[:0]=[R];CF,HR=sys.argv[1],int(sys.argv[2]);import r5_link as L,jax,jax.numpy as jnp
def g(M,st,cr,h,**k):
    import mm2
    hor=M.coords.horizontal
    from scipy.interpolate import RegularGridInterpolator as RI
    e=np.load('/tmp/claude-0/s5/land/land_nivar.npz');D=lambda x,h:e[x][h]*float(e[x+'__scale'])+float(e[x+'__off']);lat=np.asarray(M.lat);lon=np.asarray(M.lon) if hasattr(M,'lon') else np.arange(M.land.shape[0])*360/M.land.shape[0]
    P2=np.stack(np.meshgrid(lon,lat,indexing='ij'),-1)[...,::-1];era=lambda x,h:RI((e['lat'],np.r_[e['lon'],360.]),np.c_[D(x,h),D(x,h)[:,:1]],bounds_error=False)(P2);ld=np.asarray(M.land)>.5;REC=[]
    for hh in range(1,34):
        st,cr=mm2.integrate(M,st,cr,1);crx=dict(cr,doy0=jnp.float32(M.doy0),utc0=jnp.float32(M.utc0))
        if hh not in(3,6,9,27,30,33): continue
        jax.clear_caches();import gc;gc.collect()
        from dinosaur import primitive_equations as pe
        aux=pe.compute_diagnostic_state_sigma(st.replace(tracers={}),M.coords);cl=np.asarray(hor.cos_lat)
        T=np.asarray((aux.temperature_variation+M.ref_t[:,None,None])/M.K,float);u=np.asarray(aux.cos_lat_u[0]/cl/M.MPS,float);v=np.asarray(aux.cos_lat_u[1]/cl/M.MPS,float)
        q=np.asarray(hor.to_nodal(st.tracers['specific_humidity']) if np.shape(st.tracers['specific_humidity'])[-2:]!=T.shape[-2:] else st.tracers['specific_humidity'],float);ps=np.asarray(jnp.exp(hor.to_nodal(st.log_surface_pressure))[0]/M.PA,float)
        J=lambda x:jnp.asarray(x,jnp.float32);M.S['rad_dbg']=1;t,d=M.column(J(T),J(q),J(u),J(v),J(ps),crx,want_diag=True,div=hor.to_nodal(st.divergence)*M.SEC)
        I=M._rad_in;LTm=(int(str(e['times'][0])[-2:])+hh+lon/15)%24;import radcloud as RC;import types
        if not ((LTm>=9)&(LTm<15)).any(): continue
        C0=RC.clouds;kw=dict(conv_mask=I['cm'],conv_rain=I['Psrc'].sum(0),conv_src=I['Psrc'],ls_cond=I['cond'],xp=jnp,s0=I['s0']);r={}
        def run(name,f,**ov):
            def cw(*a,**k): return f(C0(*a,**k))
            RC.clouds=cw
            try: o=RC.radiation(I['T'],I['q'],I['p'],I['dp'],I['ps'],I['Ts'],I['sea'],I['mu0'],**dict(kw,**{k:v for k,v in ov.items() if k!='prm'}),prm=dict(I['prm'],**ov.get('prm',{})));r[name]=np.asarray(o['sw_net_sfc'],float);return o
            finally: RC.clouds=C0
        o=run('all',lambda c:c)
        cl=C0(I['T'],I['q'],I['p'],I['dp'],I['ps'],I['sea'],conv_mask=I['cm'],conv_rain=I['Psrc'].sum(0),conv_src=I['Psrc'],ls_cond=I['cond'],xp=jnp,prm=I['prm'])
        run('no cloud',lambda c:dict(c,c=c['c']*0,lwp=c['lwp']*0,iwp=c['iwp']*0))
        run('no anvil',lambda c:c,prm=dict(anv_a=0.0,eps_det=0.0));run('no tower',lambda c:c,prm=dict(f_tow=1e-6))
        run('no grid cloud',lambda c:c,prm=dict(cls_prog=I['prm']['cls_prog']*0,qls_prog=I['prm']['qls_prog']*0));run('no convective cloud',lambda c:c,prm=dict(anv_a=0.0,eps_det=0.0,f_tow=1e-6))
        w=((LTm>=9)&(LTm<15))[:,None]&ld;KEEP_=1;REC.append((hh,w,{k:v for k,v in r.items()},era('swn',hh)/3600,np.asarray(d['sw_sfc'],float),*[np.asarray(cl[k],float) for k in('c_ls','c_tow','c_anv','lwp','iwp','cover')],np.asarray(I['cm']).any(0)))
    for a,b in((-15,5),(5,15),(15,30)):
        bd=((lat>a)&(lat<b))[None,:]
        for nm,h0,h1 in(('hours 1-18',1,18),('hours 19-36',19,36)):
            Q=[x for x in REC if h0<=x[0]<=h1 and (x[1]&bd).any()];
            if not Q: continue
            av=lambda f:np.nanmean(np.concatenate([f(x)[x[1]&bd] for x in Q]))
            print('land',(a,b),nm,'ERA5 %.0f | run %.0f |'%(av(lambda x:x[3]),av(lambda x:x[4])),' '.join('%s %.0f'%(k,av(lambda x:x[2][k])) for k in Q[0][2]),'| cover %.2f lwp %.0f iwp %.0f g/m2 conv share %.2f'%(av(lambda x:x[10]),1e3*av(lambda x:x[8].sum(0)),1e3*av(lambda x:x[9].sum(0)),av(lambda x:x[11].astype(float))))
            print('    profile sig:grid/tower/anvil/lwp',' '.join('%.2f:%.2f/%.2f/%.2f/%.0f'%(sig[k],av(lambda x:x[5][k]),av(lambda x:x[6][k]),av(lambda x:x[7][k]),1e3*av(lambda x:x[8][k])) for k in range(0,len(sig),2) if sig[k]>.1))
    os._exit(0)
L.global_lbc=g
S='/tmp/claude-0/s5/';sys.argv=['r5_ls.py','global',S+'jet/lib_nivar.npz',CF,'Nivar','40','/tmp/x.npz'];src=open(R+'r5_ls.py').read();exec(compile(src,'r5_ls','exec'),{'__name__':'__main__','__file__':R+'r5_ls.py'})
