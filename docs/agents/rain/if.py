import sys,os;sys.argv=['x'];os.environ['R3D_X64']='0'
exec(open('/tmp/claude-0/wt/rain/_tmp/g7.py').read().split("if __name__=='__main__'")[0]);import datetime as DT;os.environ['R3D_X64']='0'
import jax,jax.numpy as jnp,r4phys
Z=np.load(R+'_tmp/lib5.npz');V3=[str(x) for x in Z['v3']];V2=[str(x) for x in Z['v2']];TT=[str(t) for t in Z['times']];Sx=dict(json.load(open(R+'data/cyclone/kaggle_cfg/lib84_cand2_sshr.json'))['variants'][0]['set']);M=mm2.Model('T170',32,20.0,Sx);P5=None;O=pickle.load(open(R+'_tmp/g5.pkl','rb'))
for s in ST:
    b=S+f'r5b2/lb_{s.lower()}.npz';b=b if os.path.exists(b) else S+f'r5b/lb_{s.lower()}.npz';L=np.load(b);t0=str(L['t0']);k=TT.index(t0);g=DT.datetime.strptime(t0,'%Y-%m-%dT%H');p=[q for q in IB[s.upper()]['pts'] if q[0]==t0][0];M.S['ana_hr']=S+'hric_fields.npz'
    x,cr=M.init({v:Z['f3'][k,V3.index(v)] for v in V3},Z['levs'],Z['lats'],Z['lons'],Z['f2'][k,V2.index('surface_pressure')],Z['f2'][k,V2.index('geopotential_at_surface')]/9.80616,Z['f2'][k,V2.index('sea_surface_temperature')],Z['f2'][k,V2.index('land_sea_mask')],storm=dict(lat=p[1],lon=p[2],vmax_kt=p[3] or 25.),when=g,**landinit.land_kwargs(Z['f2'][k],V2))
    c=RL.global_cols(M,x,(70.,97.,0.,25.));LO,LA=np.meshgrid(c['lon'],c['lat'],indexing='ij');land=L['land'].astype(bool)
    if P5 is None:
        P5=r4phys.make_physics(Sx,LA.shape[0],LA.shape[1],32,1200.,LA,LO,extra=dict(evap_out=1,rad_every=1,dx_m=78187.),land=land);fn=jax.jit(lambda T,q,u,v,ps,pp,cr,ld:r4phys._cols(P5,T,q,u,v,ps,pp,cr,ld,jnp.asarray(LA,jnp.float32),jnp.asarray(LO,jnp.float32)))
    r=[]
    for D in({a:L[a][0] for a in('T','q','u','v','ps')},c):
        ps=np.asarray(D['ps'],np.float32);pb=L['Ak'][:,None,None]+L['Bk'][:,None,None]*ps[None];pp=tuple(jnp.asarray(a,jnp.float32) for a in(.5*(pb[1:]+pb[:-1]),np.diff(pb,axis=0),pb));T,q,u,v=(jnp.asarray(D[a],jnp.float32) for a in('T','q','u','v'));cc=r4phys.make_carry(P5,L['tl'][0],L['sst'][0],float(L['doy0']),float(L['utc0']),np.asarray(D['T'],np.float32),land_init=dict(tl=L['tl'][0],w=np.asarray(L['w0'],np.float32),ts=np.asarray(L['ts0'],np.float32)))
        for n in range(4):_,cc,dd=fn(T,q,u,v,ps,pp,cc,jnp.asarray(land))
        w=(np.asarray(dd['rain'])+np.asarray(dd['caut']))*3600;ct=vi2.centre(dict(u=np.asarray(D['u'],float),v=np.asarray(D['v'],float),lon=c['lon'],lat=c['lat'],pb=pb),p[1],p[2])[1:];d=vi1.dist_km(LA,LO,*ct)<300;r.append((round(float(w[d].mean()),2),round(float(1004.6/2.5e6*3600*(np.asarray(dd['h_deep'],float)*np.asarray(pp[1])).sum(0)[d].mean()/9.81),2)))
    print(s,'hour-0 rain mm/h (convective part) within 300 km: today',r[0],'ana_hr',r[1],'ratio %.2f'%(r[1][0]/r[0][0]),flush=True)
