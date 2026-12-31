"""CONS-1 (registered 1 Jan): does the global model lose water? python cons1.py CONFIG"""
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
    p=tot(st,cr);print('start',np.round(p,4))
    for hh in range(6,25,6):
        st,cr=mm2.integrate(M,st,cr,6);t=tot(st,cr);d=np.subtract(t,p)*4;p=t;print('%2d h mm/day: evaporation %.2f rain %.2f vapour change %+.2f cloud water change %+.2f | MISSING %.2f | ps %.1f Pa, negative q %.1e'%(hh,d[0],d[1],d[2],d[3],d[0]-d[1]-d[2]-d[3],t[4],t[5]),flush=True)
    os._exit(0)
L.global_lbc=g
S='/tmp/claude-0/s5/';sys.argv=['r5_ls.py','global',S+'jet/lib_nivar_root.npz',CF2,'Nivar','24','/tmp/x.npz'];src=open(R+'r5_ls.py').read();exec(compile(src,'r5_ls','exec'),{'__name__':'__main__','__file__':R+'r5_ls.py'})
