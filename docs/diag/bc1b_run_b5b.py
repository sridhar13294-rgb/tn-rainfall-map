from bc1b import *
D=[]
for r in P:
  for s in P[r]:
    z=np.load(P[r][s])
    if 'u850_006' not in z.files: continue
    g=glob(s);la,lo=z['lat'],z['lon'];nd=ndist(la.shape);R=storm_rows(r,s)
    for h0 in(6,30,54):
        h1=h0+24
        if not all(h in R and R[h].get('ib') and all(np.isfinite(R[h][k][0]) for k in('reg','glob')) for h in(h0,h1)): continue
        c0=np.cos(np.radians(R[h0]['ib'][0])); mv=lambda k:np.array([(R[h1][k][1]-R[h0][k][1])*c0,R[h1][k][0]-R[h0][k][0]])*111.2e3/86400
        q=[];e=[]
        for h in range(h0,h1+1,6):
            if not R.get(h) or not R[h].get('ib'): continue
            d=dist(la,lo,R[h]['ib']);m=(d>300)&(d<=600)&(nd>=5); q.append([(z[f'{a}{p}_{h:03d}']-g[f'{a}{p}_{h:03d}'])[m].mean() for p in('850','200') for a in'uv'])
        D.append([*(mv('reg')-mv('glob')),*np.mean(q,0)])
D=np.array(D);print('24h windows n',len(D),'motion diff rms',np.sqrt((D[:,:2]**2).mean(0)).round(2),'ring rms',np.sqrt((D[:,2:]**2).mean(0)).round(2))
for i,n in((2,'u850'),(3,'v850'),(4,'u200'),(5,'v200')): print(n,'slope',np.polyfit(D[:,i],D[:,i%2],1)[0].round(2),'r2',(np.corrcoef(D[:,i],D[:,i%2])[0,1]**2).round(3))
