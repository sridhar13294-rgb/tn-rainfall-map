"""SEAQ-6 (registered 1 Jan): (a) which trigger test stops cloud over the tropical sea, (b) 300-200 hPa heating by process. python seaq6.py CONFIG HR"""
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
    P0=I2.plume;CAP={}
    def pl(env,k0,h0,qt0,K0,mode,*aa,**kk):
        r=P0(env,k0,h0,qt0,K0,mode,*aa,**kk)
        if mode==0: CAP.update(r=r,env=env,h0=h0,q0=qt0)
        return r
    I2.plume=pl
    J=lambda x:jnp.asarray(x,jnp.float32);t,d=M.column(J(T),J(q),J(u),J(v),J(ps),crx,want_diag=True,div=hor.to_nodal(st.divergence)*M.SEC)
    du,dv=np.asarray(d['u_cmt'],float)*86400,np.asarray(d['v_cmt'],float)*86400;Mc=np.asarray(M._cmt_M,float);sig=np.asarray(M.sig);dp=np.asarray(M.dsig)[:,None,None]*ps[None];lat=np.asarray(M.lat);deep=Mc.max(0)>1e-6
    SEA=(np.asarray(M.land)<.5)&(abs(lat)<=20)[None,:] if False else (np.asarray(M.land)<.5)&(abs(np.asarray(M.lat))<=20)[None,:]
    lat=np.asarray(M.lat);w=np.cos(np.radians(lat))[None]*SEA;dpn=np.asarray(M.dsig)[:,None,None]*ps[None] if not M.hyb else np.asarray(M.pres(jnp.asarray(ps,jnp.float32))[1]);pm=np.asarray(M.pres(jnp.asarray(ps,jnp.float32))[0])/100
    m=lambda a,k=1:float((a*w*k).sum()/(w*k).sum()) if np.sum(w*k)>0 else np.nan
    dpk=np.asarray(KEEP['deep'])>0;shk=np.asarray(KEEP['shallow'])>0;no=~dpk&~shk
    a_,_,_,Tu,lu,b,K,*_=[np.asarray(x) for x in CAP['r'][:7]];sat=np.asarray(CAP['r'][11]);p=np.asarray(CAP['env'][3]);ii=np.arange(len(p))[:,None,None]
    kcb=np.where(sat,ii,-1).max(0);pcb=np.take_along_axis(p,np.maximum(kcb,0)[None],0)[0];pt=np.where(a_>0,p,1e7).min(0);th=pcb-pt
    c={'never saturates':kcb<0,'one layer only':(kcb>=0)&(th<=0),'over 200 hPa yet deep test failed':(kcb>=0)&(th>=2e4),'other':(kcb>=0)&(th>0)&(th<2e4)}
    print('hour',HR,'sea 20S-20N: deep %.2f small %.2f none %.2f'%(m(dpk*1.),m(shk*1.),m(no*1.)))
    print('   of the none:',' | '.join('%s %.2f'%(k,m(v*1.,no)) for k,v in c.items()))
    pst=pt/100;ns=no&(kcb<0);print('   never saturates: parcel stops at %.0f hPa (ps %.0f); by stop level >980 %.2f 950-980 %.2f 900-950 %.2f <900 %.2f'%(m(pst,ns),m(ps/100,ns),m((pst>980)*1.,ns),m(((pst>950)&(pst<=980))*1.,ns),m(((pst>900)&(pst<=950))*1.,ns),m((pst<=900)*1.,ns)))
    rh=np.asarray(CAP['env'][6]);om=np.asarray(d['E'],float)*86400
    for nm,k in (('none',no),('small',shk),('deep',dpk)):
        l=lambda a,lo,hi:float((np.asarray(a)*dpn*((pm>=lo)&(pm<hi))*(w*k)).sum()/(dpn*((pm>=lo)&(pm<hi))*(w*k)).sum())
        print('   %-5s evap %.1f RH >980 %.2f 950-980 %.2f 900-950 %.2f 800-900 %.2f 500-700 %.2f | v %.1f sens %.1f'%(nm,m(om,k),l(rh,980,1100),l(rh,950,980),l(rh,900,950),l(rh,800,900),l(rh,500,700),m(np.asarray(d['V1'],float),k),m(np.asarray(d['H'],float),k)))
    Mb=np.asarray(KEEP['Mb'],float);DB=KEEP['dbg'];print('   deep: flux %.4f, zero in %.2f; small: flux %.4f, zero in %.2f'%(m(Mb,dpk),m((Mb<1e-5)*1.,dpk),m(Mb,shk),m((Mb<1e-5)*1.,shk)),'| radiation below 950 hPa %.2f K/day'%(86400*m((np.asarray(d['rad']['heating'])*dpn*(pm>950)).sum(0)/(dpn*(pm>950)).sum(0))),'| closure W terms: pcape %.0f pc_eff %.0f qcv %.0f pcape_bl %.0f'%tuple(m(np.asarray(DB[x]),dpk) for x in('pcape','pc_eff','qcv','pcape_bl')))
    wt=np.cos(np.radians(lat))[None]*(abs(lat)<=20)[None]*np.ones_like(ps);rad=np.asarray(d['rad']['heating'],float)*np.ones_like(pm)
    for lo,hi in ((200,300),(300,500)):
        k=(pm>=lo)&(pm<hi);f=lambda a:float((np.asarray(a,float)*dpn*k*wt).sum()/(dpn*k*wt).sum())
        W={'rad':rad,**{n:d[n] for n in('h_bl','h_deep','h_shal','h_lsc','h_evap')}};v={n:86400*f(a) for n,a in W.items()}
        print('   heat %d-%d K/day, all 20S-20N:'%(lo,hi),' '.join('%s %+.2f'%x for x in v.items()),'| sum %+.2f | T %.2f'%(sum(v.values()),f(T)),flush=True)
    os._exit(0)
L.global_lbc=g
S='/tmp/claude-0/s5/';sys.argv=['r5_ls.py','global',S+'jet/lib_nivar_root.npz',CF,'Nivar','30','/tmp/x.npz'];src=open(R+'r5_ls.py').read();exec(compile(src,'r5_ls','exec'),{'__name__':'__main__','__file__':R+'r5_ls.py'})
