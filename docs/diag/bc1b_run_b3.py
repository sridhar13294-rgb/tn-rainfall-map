from bc1b import *
res={}; B=[(0,5),(5,10),(10,20),(20,40)]
for r in P:
  for s in P[r]:
    z=np.load(P[r][s]); g=glob(s); la,lo=z['lat'],z['lon']; nd=ndist(la.shape); sea=~z['land'].astype(bool); R=storm_rows(r,s)
    sm=uniform_filter(sea.astype(float),5)>.999; hp=lambda A:A-uniform_filter(A.astype(float),5)
    I,J=np.indices(la.shape); side=np.argmin(np.stack([I,la.shape[0]-1-I,J,la.shape[1]-1-J]),0)
    rr=np.zeros((4,2));cnt=np.zeros(4);ns=np.zeros((4,2));nc=np.zeros(4);sd=np.zeros((4,4,3)); wd=np.zeros((4,3)); wc=np.zeros(4)
    for h in range(30,73,6):
        A=z[f'rain_{h:03d}']-z[f'rain_{h-6:03d}'];G=g[f'rain_{h:03d}']-g[f'rain_{h-6:03d}']
        m=sea.copy()
        for q in('reg','glob'):
            c=R.get(h,{}).get(q)
            if c and np.isfinite(c[0]): m&=dist(la,lo,c)>300
        for i,(a,b) in enumerate(B):
            k=m&(nd>=a)&(nd<b); rr[i]+=[A[k].sum(),G[k].sum()];cnt[i]+=k.sum()
            for d in range(4): kk=k&(side==d); sd[d,i]+=[A[kk].sum(),G[kk].sum(),kk.sum()]
            k=k&sm
            if f'u850_{h:03d}' in z.files:
                ns[i,0]+=(hp(z[f'u850_{h:03d}'])[k]**2+hp(z[f'v850_{h:03d}'])[k]**2).sum()
                for jj,p in enumerate(('850','200')): wd[i,jj]+=((z[f'u{p}_{h:03d}']-g[f'u{p}_{h:03d}'])[k]**2+(z[f'v{p}_{h:03d}']-g[f'v{p}_{h:03d}'])[k]**2).sum()
            ns[i,1]+=(hp(z[f'mslp_{h:03d}'])[k]**2).sum();nc[i]+=k.sum()
    x=rr[:,0]/cnt;y=rr[:,1]/cnt; ratio=(x/x[3])/(y/y[3]); nn=np.sqrt(ns/nc[:,None]); w=np.sqrt(wd/nc[:,None])[:,:2]
    res[f'{r}_{s}']=dict(rain9=x.tolist(),raing=y.tolist(),ratio=ratio.tolist(),noise=(nn/nn[3]).tolist(),rmsdiff=w.tolist(),side=(sd[...,0]/sd[...,2]).tolist(),side_g=(sd[...,1]/sd[...,2]).tolist())
    print(r,s,'rain 9km mm/6h',x.round(2),'glob',y.round(2),'normalised ratio',ratio.round(2),'| noise u850',(nn[:,0]/nn[3,0]).round(2),'mslp',(nn[:,1]/nn[3,1]).round(2),'| wind rms diff 850',w[:,0].round(2),'200',w[:,1].round(2))
    if r=='vi1':
        for d,n in enumerate('WESN'): print('    side',n,(sd[d,:,0]/sd[d,:,2]).round(2),'glob',(sd[d,:,1]/sd[d,:,2]).round(2))
json.dump(res,open(T+'b3.json','w'))
