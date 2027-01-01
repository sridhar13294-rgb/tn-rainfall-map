"""SEAQ-8 (registered 2 Jan): why the surface parcel stops before it saturates. python seaq8.py CONFIG HR LIB"""
import sys,os,numpy as np
R='/tmp/claude-0/disp/scripts/regional/';sys.path[:0]=[R];CF,HR=sys.argv[1],int(sys.argv[2]);import r5_link as L,jax,jax.numpy as jnp
def g(M,st,cr,h,**k):
    import mm2
    hor=M.coords.horizontal
    st,cr=mm2.integrate(M,st,cr,HR) if HR>0 else (st,cr);M._carry=crx=dict(cr,doy0=jnp.float32(M.doy0),utc0=jnp.float32(M.utc0))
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
        if mode==0: CAP.update(r=r,env=env,h0=h0,q0=qt0,a=(env,k0,h0,qt0,K0,mode)+aa,kk=kk)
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
    import inspect;src_=inspect.getsource(P0);o='eps = 0.8 / jnp.maximum(ze, 10.0) + 3e-4';assert src_.count(o)==1
    ns_=dict(I2.__dict__);exec(src_.replace(o,'eps = 0.0 * ze'),ns_);Pn=ns_['plume'];A=CAP['a'];env=CAP['env'];hs,qq=env[5][-1],env[1][-1]
    def rd(nm,r,k):
        s_=np.asarray(r[11]);a=np.asarray(r[0]);kc=np.where(s_,ii,-1).max(0);print('   %-26s saturates on %.2f of these | stops at %.0f hPa'%(nm,m((kc>=0)*1.,k),m(np.where(a>0,p,1e7).min(0)/100,k)),flush=True)
    bad=no&(kcb<0);allbad=kcb<0;print('   share of ALL sea where it never saturates %.3f; of cloud-free columns %.2f'%(m(allbad*1.),m(bad*1.,no)))
    kw=CAP['kk'];rd('as is',CAP['r'],bad);rd('(a) no mixing',Pn(*A,**kw),bad);rd('(b) double start excess',P0(env,A[1],hs+2*(A[2]-hs),qq+2*(A[3]-qq),*A[4:],**kw),bad);rd('(a)+(b)',Pn(env,A[1],hs+2*(A[2]-hs),qq+2*(A[3]-qq),*A[4:],**kw),bad)
    rd('4 x start speed energy',P0(*A[:4],4*A[4],*A[5:],**kw),bad)
    oK='K1 = jnp.where(src, K0, (K + dz * G * bK / F1G) / (1.0 + dz * mu_ * 2.0 * BCD))';assert src_.count(oK)==1
    nK='m_ = dz * mu_ * BCD; K1 = jnp.where(src, K0, (K * (1.0 - jnp.minimum(m_, 1.0)) + dz * G * 0.5 * (bK + bp) / F1G) / (1.0 + m_))'
    oM='hu1 = jnp.where(src, h0, (hu + ent * he) / (1.0 + ent)); qt1 = jnp.where(src, qt0, (qtu + lu * 0.0 + ent * qe) / (1.0 + ent))';assert src_.count(oM)==1
    nM='f_ = (1.0 - jnp.minimum(0.5 * ent, 1.0)) / (1.0 + 0.5 * ent); hu1 = jnp.where(src, h0, hu * f_ + (1.0 - f_) * 0.5 * (he + hep)); qt1 = jnp.where(src, qt0, qtu * f_ + (1.0 - f_) * 0.5 * (qe + qep))'
    nX='f_ = jnp.where(src, 1.0, (jnp.maximum(zp, 1.0) / jnp.maximum(ze, 1.0)) ** 0.8 * jnp.exp(-3e-4 * dz)); hu1 = jnp.where(src, h0, hu * f_ + (1.0 - f_) * 0.5 * (he + hep)); qt1 = jnp.where(src, qt0, qtu * f_ + (1.0 - f_) * 0.5 * (qe + qep))'
    def mk(*rep):
        t_=src_
        for o_,n_ in rep: t_=t_.replace(o_,n_)
        if any('hep' in n_ for _,n_ in rep):
            t_=t_.replace('Te, qe, qse, pe, ze, he, rhe, Tve, k, lap = x','Te, qe, qse, pe, ze, he, rhe, Tve, k, lap, hep, qep = x')
            t_=t_.replace('xs = tuple(','lo_ = lambda X: jnp.concatenate([X[1:], X[-1:]], 0)[::-1]\n    xs = tuple(',1).replace('jnp.full_like(T[:1], -0.01)], 0)[::-1])','jnp.full_like(T[:1], -0.01)], 0)[::-1], lo_(h), lo_(q))');assert 'lo_(q)' in t_
        n2=dict(I2.__dict__);exec(t_,n2);return n2['plume']
    for nm,rp in (('SEAQ-8 (a) energy centred',[(oK,nK)]),('(b) energy+mixing centred',[(oK,nK),(oM,nM)]),('(c) energy c., mixing exact',[(oK,nK),(oM,nX)]),('   mixing exact alone',[(oM,nX)])):
        r=mk(*rp)(*A,**kw);rd(nm,r,bad);rd('      on ALL sea',r,np.ones_like(bad))
    rd('as is, ALL sea',CAP['r'],np.ones_like(bad))
    os._exit(0)
L.global_lbc=g
S='/tmp/claude-0/s5/';sys.argv=['r5_ls.py','global',S+'jet/'+sys.argv[3],CF,'Nivar','30','/tmp/x.npz'];src=open(R+'r5_ls.py').read();exec(compile(src,'r5_ls','exec'),{'__name__':'__main__','__file__':R+'r5_ls.py'})
