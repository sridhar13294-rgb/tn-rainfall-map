"""CONS-2 (registered 1 Jan): water balance of the column physics alone, one step. python cons2.py CONFIG"""
import sys,os,json,numpy as np
R='/tmp/claude-0/disp/scripts/regional/';sys.path[:0]=[R];CF=sys.argv[1];import r5_link as L,jax,jax.numpy as jnp
c=json.load(open(CF));c['variants'][0]['set']['evap_out']=1;CF2='/tmp/claude-0/cons_cfg_%d.json'%os.getpid();json.dump(c,open(CF2,'w'))
def g(M,st,cr,h,**k):
    import mm2
    hor=M.coords.horizontal;lat=np.asarray(M.lat);w=np.cos(np.radians(lat));print('evap total kept','evap' in cr,'tracers',list(st.tracers))
    def tot(st,cr):
        n=lambda x:hor.to_nodal(x) if np.shape(x)[-2:]!=np.shape(np.asarray(cr['rain'])) else x
        ps=np.asarray(jnp.exp(hor.to_nodal(st.log_surface_pressure))[0]/M.PA,float);dp=np.asarray(M.pres(jnp.asarray(ps,jnp.float32))[1],float) if not hasattr(M,'_dpn') else None
        if dp.ndim==1: dp=dp[:,None,None]*ps[None]
        gm=lambda a:(np.asarray(a,float).mean(0)*w).sum()/w.sum();q=np.asarray(n(st.tracers['specific_humidity']),float);cw=np.asarray(n(st.tracers['cloud_water']),float) if 'cloud_water' in st.tracers else np.asarray(cr.get('cql',q*0),float)
        return [gm(cr['evap']),gm(cr['rain']),gm((q*dp).sum(0)/9.80665),gm((cw*dp).sum(0)/9.80665),gm(ps),gm((np.minimum(q,0)*dp).sum(0)/9.80665)]
    for hh in(12,18):
        st,cr=mm2.integrate(M,st,cr,12 if hh==12 else 6)
        c2=dict(cr,cfa=st.tracers['cloud_fraction'],cql=st.tracers['cloud_water']) if 'cloud_water' in st.tracers else cr
        if M.S.get('t_adv',0) and 't_adv' not in c2: c2=dict(c2,**{k:jnp.zeros(np.shape(c2['cql']),jnp.float32) for k in('q_adv','t_adv')})
        from dinosaur import primitive_equations as pe
        aux=pe.compute_diagnostic_state_sigma(st.replace(tracers={}),M.coords);cl=hor.cos_lat;T=(aux.temperature_variation+M.ref_t[:,None,None])/M.K;u=aux.cos_lat_u[0]/cl/M.MPS;v=aux.cos_lat_u[1]/cl/M.MPS;ps=jnp.exp(hor.to_nodal(st.log_surface_pressure))[0]/M.PA;q=st.tracers['specific_humidity']
        t,d=M.column(T,q,u,v,ps,dict(c2,doy0=jnp.float32(M.doy0),utc0=jnp.float32(M.utc0)) if 'doy0' not in c2 else c2,rad_fresh=True,want_diag=True,div=hor.to_nodal(st.divergence)*M.SEC)
        gm=lambda a:float((np.asarray(a,float).mean(0)*w).sum()/w.sum())*86400;dp=np.asarray(M.pres(ps)[1],float);dp=dp if dp.ndim==3 else dp[:,None,None]*np.asarray(ps)[None]
        dv=gm((np.asarray(t['q'],float)*dp).sum(0)/9.80665);dc=gm((np.asarray(d['cql_n']-c2['cql'],float)/M.dt_s*dp).sum(0)/9.80665);E=gm(d['E']);Rn=gm(d['rain']);au=gm(d['caut']) if 'caut' in d else 0.
        print(hh,'h adv given',float(np.abs(np.asarray(c2.get('q_adv',0))).max()),'physics mm/day: E %.2f rain %.2f + cloud-scheme rain %.2f | vapour %+.2f cloud water %+.2f | MISSING %.2f'%(E,Rn,au,dv,dc,E-Rn-au-dv-dc))
        print('   diag water keys',{k:round(gm(np.asarray(d[k],float).sum(0) if np.ndim(d[k])==3 else d[k]),2) for k in d if k in('rain_csrc','rain_lsrc','caut')},'cnet by dp %.2f'%(gm((np.asarray(d['cnet'],float)*dp).sum(0)/9.80665) if 'cnet' in d else 0))
        jax.clear_caches()
    os._exit(0)
L.global_lbc=g
S='/tmp/claude-0/s5/';sys.argv=['r5_ls.py','global',S+'jet/lib_nivar_root.npz',CF2,'Nivar','24','/tmp/x.npz'];src=open(R+'r5_ls.py').read();exec(compile(src,'r5_ls','exec'),{'__name__':'__main__','__file__':R+'r5_ls.py'})
