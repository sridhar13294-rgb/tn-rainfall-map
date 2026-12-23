exec(open('/tmp/claude-0/wt/rain/_tmp/a.py').read());import pickle
LAND=np.load(S+'land_ref_era5.npz')['land']>.5
def km(la,lo,c):return np.hypot(la-c[0],(lo-c[1])*np.cos(np.radians(c[0])))*111.2
def files():
    for s in ST:
        l=s.lower()
        for t,p in(('CMB-A*',runf('base',s)),('VI-1',runf('vi1',s)),('HR-IC',S+f'hric/hric_{l}_rain.npz'),('HR+VI',S+f'hrvi/hrvi_{l}_rain.npz'),('SA-4b',S+f'sa4b/sa4b_{l}_rain.npz')):
            if p and os.path.exists(p): yield s,t,p
out=[]
for s,t,p in files():
    z=np.load(p);X,Y=z['lon'].astype(float),z['lat'].astype(float);hs=sorted(int(k[5:]) for k in z.files if k.startswith('mslp_') and int(k[5:])>0)
    b=S+f'r5b2/lb_{s.lower()}.npz';b=b if (os.path.exists(b) and t!='SA-4b') else S+f'r5b/lb_{s.lower()}.npz';t0=P(str(np.load(b)['t0']));I={(P(q[0])-t0).total_seconds()/3600:q for q in IB[s.upper()]['pts']}
    ed=np.zeros(X.shape,bool);ed[10:-10,10:-10]=1;c=None;C={}
    for h in hs:
        if c is None:
            if h not in I or not(X[10,0]<I[h][2]<X[-11,0] and Y[0,10]<I[h][1]<Y[0,-11]): continue
            c=(I[h][1],I[h][2])
        m=np.where((km(Y,X,c)<250)&ed,z[f'mslp_{h:03d}'],1e9);i=np.unravel_index(m.argmin(),m.shape);c=(Y[i],X[i]);C[h]=c
    H=sorted(C)
    for h in H:
        c=C[h];a,b_=max(h-6,H[0]),min(h+6,H[-1]);
        if a==b_: continue
        cu=(C[b_][1]-C[a][1])*np.cos(np.radians(c[0]))*111200/((b_-a)*3600);cv=(C[b_][0]-C[a][0])*111200/((b_-a)*3600)
        d=km(Y,X,c);x=(X-c[1])*np.cos(np.radians(c[0]));y=Y-c[0];r=np.maximum(np.hypot(x,y),1e-6);u=z[f'u1_{h:03d}']-cu;v=z[f'v1_{h:03d}']-cv;vt=(v*x-u*y)/r;vr=(u*x+v*y)/r
        e=np.arange(0,401,12.);rc=.5*(e[1:]+e[:-1]);w=[(d>=q)&(d<e[j+1])&ed for j,q in enumerate(e[:-1])];f=lambda F:np.array([F[m].mean() if m.sum()>3 else np.nan for m in w]);VT,VR=f(vt),f(vr);sea=1-LAND[(d<200)].mean()
        j=int(np.nanargmax(VT[:17]));rm=rc[j];sel=(rc>=rm)&(rc<=3*rm)
        out.append(dict(s=s,t=t,h=h,V=VT[j],rm=rm,ang=np.degrees(np.arctan2(-VR[sel].mean(),VT[sel].mean())),vr=np.nanmin(VR),sea=sea,p=float(z[f'mslp_{h:03d}'][d<30].min()),env=float(z[f'mslp_{h:03d}'][(d>350)&(d<450)].mean()),n=int(sel.sum())))
pickle.dump(out,open(R+'_tmp/c5.pkl','wb'))
g=lambda t,lo,hi:[q for q in out if q['t']==t and lo<=q['V']<hi and q['sea']>.8 and np.isfinite(q['ang'])]
print('storm-relative inflow angle at lowest level (30 m), mean over 1-3 x radius of max wind; sea >80 %')
for t in('CMB-A*','SA-4b','HR-IC','VI-1','HR+VI'):
    print(t,[(f'{lo}-{hi} m/s n{len(G_)}',f"ang {np.mean([q['ang'] for q in G_]):.1f}+-{np.std([q['ang'] for q in G_]):.1f} rm {np.median([q['rm'] for q in G_]):.0f} depth {np.mean([q['env']-q['p'] for q in G_]):.0f}") for lo,hi in((8,12),(12,17),(17,22),(22,30),(30,60)) if (G_:=g(t,lo,hi))])
print('per storm V>=17');
for t in('CMB-A*','HR-IC','VI-1','HR+VI'):
    for s in ST:
        G_=[q for q in g(t,17,99) if q['s']==s]
        if G_: print('  ',t,s,len(G_),'ang %.1f rm %.0f V %.0f'%tuple(np.mean([q[k] for q in G_]) for k in('ang','rm','V')))
print('time order (CMB-A*): angle now vs deepening in the next / previous 6 h');A=[]
for s in ST:
    q=sorted([q for q in out if q['t']=='CMB-A*' and q['s']==s],key=lambda q:q['h'])
    for a,b_,c_ in zip(q,q[1:],q[2:]):
        if b_['sea']>.8 and b_['V']>12: D=lambda k:k['env']-k['p'];A.append((b_['ang'],D(c_)-D(b_),D(b_)-D(a),b_['V'],b_['rm']))
A=np.array(A);print(len(A),'corr angle-next %.2f angle-prev %.2f V-angle %.2f rm-angle %.2f'%(np.corrcoef(A[:,0],A[:,1])[0,1],np.corrcoef(A[:,0],A[:,2])[0,1],np.corrcoef(A[:,0],A[:,3])[0,1],np.corrcoef(A[:,0],A[:,4])[0,1]))
