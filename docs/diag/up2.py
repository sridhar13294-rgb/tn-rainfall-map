"""UP-2b (registered 31 Dec): heating by process against the model change, 20S-20N, T42 Nivar. python up2.py CONFIG 1"""
import sys,os,numpy as np
R='/tmp/claude-0/disp/scripts/regional/';sys.path[:0]=[R];CF,HR=sys.argv[1],int(sys.argv[2]);import r5_link as L,jax,jax.numpy as jnp
def g(M,st,cr,h,**k):
    import mm2
    hor=M.coords.horizontal
    REC=[];Told=None;TT=[]
    for hh in range(0,43):
        if hh: st,cr=mm2.integrate(M,st,cr,1)
        if hh%6 and hh!=42: continue
        crx=dict(cr,doy0=jnp.float32(M.doy0),utc0=jnp.float32(M.utc0))
        from dinosaur import primitive_equations as pe
        aux=pe.compute_diagnostic_state_sigma(st.replace(tracers={}),M.coords);cl=np.asarray(hor.cos_lat)
        T=np.asarray((aux.temperature_variation+M.ref_t[:,None,None])/M.K,float);u=np.asarray(aux.cos_lat_u[0]/cl/M.MPS,float);v=np.asarray(aux.cos_lat_u[1]/cl/M.MPS,float)
        q=np.asarray(hor.to_nodal(st.tracers['specific_humidity']) if np.shape(st.tracers['specific_humidity'])[-2:]!=T.shape[-2:] else st.tracers['specific_humidity'],float);ps=np.asarray(jnp.exp(hor.to_nodal(st.log_surface_pressure))[0]/M.PA,float)
        J=lambda x:jnp.asarray(x,jnp.float32);t,d=M.column(J(T),J(q),J(u),J(v),J(ps),crx,want_diag=True,div=hor.to_nodal(st.divergence)*M.SEC)
        lat=np.asarray(M.lat);w=np.cos(np.radians(lat))*(abs(lat)<=20);zm=lambda a:(np.asarray(a,float).mean(1)*w).sum(-1)/w.sum()
        g_=lambda n:zm(np.asarray(d[n],float)*86400);swlw=[n for n in d if 'sw' in n.lower() or 'lw' in n.lower()]
        TT.append(zm(T));REC.append([g_(n) for n in('rad_app','h_deep','h_shal','h_lsc','h_evap','h_bl')]+[zm(t['T'])*86400])
        if hh==0: print('keys',sorted(d)[:80],'rad',sorted(d['rad']) if 'rad' in d else '',{n:np.shape(d['rad'][n]) for n in d['rad']} if 'rad' in d else '')
        jax.clear_caches()
    A=np.array(REC);R_=A[1:-1].mean(0);sig=np.asarray(M.sig);ch=(TT[-1]-TT[0])/42*24;N=('radiation','deep cl','shallow','grid rain','evap','bound.l','all phys')
    print('sigma  change/day | '+' '.join('%9s'%n for n in N)+' | flow (change - physics)')
    for q in range(len(sig)):
        if sig[q]>.05: print('%.3f  %+6.2f | '%(sig[q],ch[q])+' '.join('%+9.2f'%x for x in R_[:,q])+' | %+.2f'%(ch[q]-R_[6,q]))
    os._exit(0)
L.global_lbc=g
S='/tmp/claude-0/s5/';sys.argv=['r5_ls.py','global',S+'jet/lib_nivar.npz',CF,'Nivar','48','/tmp/x.npz'];src=open(R+'r5_ls.py').read();exec(compile(src,'r5_ls','exec'),{'__name__':'__main__','__file__':R+'r5_ls.py'})
