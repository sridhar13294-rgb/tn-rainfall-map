from bc1b import *
res={}
for r in P:
  for s in P[r]:
    z=np.load(P[r][s]); g=glob(s); la,lo=z['lat'],z['lon']; nd=ndist(la.shape); R=storm_rows(r,s)
    hs=sorted(int(k[5:]) for k in z.files if k.startswith('mslp_')); keys=[k for k in('u850','v850','u200','v200','u1','v1','mslp') if f'{k}_{hs[0]:03d}' in z.files]; out=[]
    for h in hs:
        if f'mslp_{h:03d}' not in g: continue
        m0=nd>20; m=m0.copy()
        for c in(R.get(h,{}).get(q) for q in('reg','glob','ib')):
            if c and c[0] is not None and np.isfinite(c[0]): m&=dist(la,lo,c)>500
        d={k:z[f'{k}_{h:03d}']-g[f'{k}_{h:03d}'] for k in keys}
        out.append([h,int(m.sum())]+[float(d[k][m].mean()) if m.any() else np.nan for k in keys]+[float(d[k][m0].mean()) for k in keys])
    a=np.array(out); ok=a[:,1]>=3000; n=len(keys); t=a[:,0]/24
    o=dict(keys=keys,n_ok=int(ok.sum()),n=len(a),max={k:round(float(np.abs(a[ok,2+i]).max()),2) for i,k in enumerate(keys)} if ok.any() else {},mean={k:round(float(a[ok,2+i].mean()),2) for i,k in enumerate(keys)} if ok.any() else {},
      drift={k:round(float(np.polyfit(t[ok],a[ok,2+i],1)[0]),2) for i,k in enumerate(keys)} if ok.sum()>3 else {},nomask_max={k:round(float(np.abs(a[:,2+n+i]).max()),2) for i,k in enumerate(keys)},nomask_mean={k:round(float(a[:,2+n+i].mean()),2) for i,k in enumerate(keys)},rows=a.round(3).tolist())
    res[f'{r}_{s}']=o; print(r,s,f"{o['n_ok']}/{o['n']}",'max',o['max'],'| mean',o['mean'],'| drift',o['drift'],'| nomask mean',o['nomask_mean'],flush=True)
json.dump(res,open(T+'b1.json','w'))
