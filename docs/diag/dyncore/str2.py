import sys,os,json,math,numpy as np,datetime as D
sys.path.insert(0,'scripts/regional');import sc3_score as S,r5_link as L,vi1
R='/tmp/claude-0/s5/';land=np.load(R+'land_ref_era5.npz')['land'].astype(float)
RUN={'CMB-A*':f'{R}cmba2:cmba2+{R}cmba:cmba','VI-1':f'{R}vi1g:vi1','HR-IC':'_tmp:hric','HR+VI':'_tmp:hrvi'};ST=['nivar','michaung','mandous','fengal','gaja'];W=[(6,18),(18,30),(30,42),(42,54)]
def steer(LB,n,la,lo,cache):
    k=(n,round(la,1),round(lo,1))
    if k in cache:return cache[k]
    z=LB;C={q:np.asarray(z[q][n],float) for q in('u','v','ps')};LA,LO=np.meshgrid(z['lat'],z['lon']);d=vi1.dist_km(LA,LO,la,lo);pb=z['Ak'][:,None,None]+z['Bk'][:,None,None]*C['ps'];o=[]
    w=np.clip(np.minimum(pb[1:],85e3)-np.maximum(pb[:-1],30e3),0,None)*(d<=300);K=np.where(w.reshape(w.shape[0],-1).max(1)>0)[0]
    for q in('u','v'): F=vi1.fill(C[q][K],d,400.);o.append((F*w[K]).sum()/w[K].sum())
    cache[k]=np.array(o);return cache[k]
def mot(a,b,h):c=math.cos(math.radians(.5*(a[0]+b[0])));return np.array([(b[1]-a[1])*c,b[0]-a[0]])*111.2e3/(h*3600)
res={}
for s in ST:
    for tag,sp in RUN.items():
        f=S.files(sp,s)
        if not f:continue
        t0=json.load(open(f[0]))['t0'];lb=[x for x in(f'{R}r5b/lb_{s}.npz',f'{R}r5b2/lb_{s}.npz') if os.path.exists(x) and str(np.load(x)['t0'])==t0][0]
        z=np.load(lb);LB={k:z[k] for k in('u','v','ps','lat','lon','Ak','Bk')};dt=float(z['dt']);Z=np.load(f[1]);T=S.Truth(s,t0,land,Z['lon'][:,0].astype(float),Z['lat'][0].astype(float),'data/cases')
        hs=list(range(6,60,6));q=slice(None,None,3);seed=T.pts[[p[0] for p in T.pts].index(T.t0)][1:3]
        tr=S.circ([Z[f'u1_{h:03d}'][q,q].astype(float) for h in hs],[Z[f'v1_{h:03d}'][q,q].astype(float) for h in hs],Z['lat'][q,q].astype(float),Z['lon'][q,q].astype(float),seed)
        P={tag:dict(zip(hs,tr))}
        if tag=='VI-1':
            GA,GO=np.meshgrid(LB['lat'],LB['lon']);n=[round(h*3600/dt) for h in hs];P['global']=dict(zip(hs,S.circ([LB['u'][i,-1].astype(float) for i in n],[LB['v'][i,-1].astype(float) for i in n],GA,GO,seed)))
            P['best track']={h:T.bt[T.t0+D.timedelta(hours=h)][1:3] for h in hs if T.t0+D.timedelta(hours=h) in T.bt}
        c={}
        for g,p in P.items():
            for a,b in W:
                if a not in p or b not in p or not np.isfinite(p[a][0]+p[b][0]):continue
                m=mot(p[a],p[b],b-a);st=.5*(steer(LB,round(a*3600/dt),*p[a][:2],c)+steer(LB,round(b*3600/dt),*p[b][:2],c));res.setdefault(g,{}).setdefault(s,[]).append((*m,*st))
        print(s,tag,flush=True)
out={}
for g in res:
    A=np.array([np.mean(res[g][s],0) for s in res[g]]);d=A[:,:2]-A[:,2:];n=len(d);se=2*d.std(0,ddof=1)/n**.5 if n>1 else [np.nan]*2
    print(f'{g:10s} n={n} motion ({A[:,0].mean():+.1f},{A[:,1].mean():+.1f}) steering ({A[:,2].mean():+.1f},{A[:,3].mean():+.1f}) motion-steering ({d[:,0].mean():+.2f} ± {se[0]:.2f}, {d[:,1].mean():+.2f} ± {se[1]:.2f}) |', ' '.join(f'{s[:3]}({x[0]:+.1f},{x[1]:+.1f})' for s,x in zip(res[g],d)))
    out[g]={s:np.array(v).tolist() for s,v in res[g].items()}
json.dump(out,open('_tmp/str2.json','w'))
b={s:np.mean(np.array(v)[:,:2]-np.array(v)[:,2:],0) for s,v in res['best track'].items()}
for g in res:
    if g=='best track':continue
    x=np.array([np.mean(np.array(v)[:,:2]-np.array(v)[:,2:],0)-b[s] for s,v in res[g].items() if s in b]);print(g,'minus best track: (%+.2f, %+.2f)'%tuple(x.mean(0)),'2SE',(2*x.std(0,ddof=1)/len(x)**.5).round(2) if len(x)>1 else '-','n',len(x))
