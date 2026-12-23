from bc1b import *
X=[]
for r in P:
  for s in P[r]:
    z=np.load(P[r][s])
    if 'u850_006' not in z.files: continue
    g=glob(s);la,lo=z['lat'],z['lon'];nd=ndist(la.shape);R=storm_rows(r,s)
    for h in range(12,73,6):
        a,b=R.get(h-6),R.get(h)
        if not a or not b or not a.get('ib') or not b.get('ib'): continue
        if not all(np.isfinite(q[k][0]) for q in(a,b) for k in('reg','glob')): continue
        mv=lambda k:np.array([(b[k][1]-a[k][1])*np.cos(np.radians(b['ib'][0])),b[k][0]-a[k][0]])*111.2e3/21600
        c=b['ib'];d=dist(la,lo,c);m=(d>300)&(d<=600)&(nd>=5)
        rd=[]
        for p in('850','200'):
            rd+=[np.mean([(z[f'{q}{p}_{hh:03d}']-g[f'{q}{p}_{hh:03d}'])[m].mean() for hh in(h-6,h)]) for q in'uv']
        gd=[np.mean([g[f'{q}{p}_{hh:03d}'][m].mean() for hh in(h-6,h)]) for p in('850','700','500','300','200') for q in'uv']
        X.append([r,s,h,*(mv('reg')-mv('glob')),*rd,*mv('reg'),*mv('glob'),*mv('ib'),*gd])
A=np.array([x[3:] for x in X],float);tag=[(x[0],x[1]) for x in X]
def fit(x,y):
    c=np.corrcoef(x,y)[0,1];return round(float(np.polyfit(x,y,1)[0]),2),round(float(c*c),3)
print('n',len(A),'motion diff rms u,v',np.sqrt((A[:,:2]**2).mean(0)).round(2),'ring diff rms',np.sqrt((A[:,2:6]**2).mean(0)).round(2),'mean',A[:,2:6].mean(0).round(2))
for i,n in((2,'u850'),(3,'v850'),(4,'u200'),(5,'v200')): print(n,'slope,r2',fit(A[:,i],A[:,(i%2)]))
print('mean 850/200 comb u',fit((A[:,2]+A[:,4])/2,A[:,0]),'v',fit((A[:,3]+A[:,5])/2,A[:,1]))
# global model steering vs best track motion
gd=A[:,12:22]; deep=gd[:,[0,2,4,6]].mean(1),gd[:,[1,3,5,7]].mean(1)
print('mean motion ib',A[:,10:12].mean(0).round(2),'glob',A[:,8:10].mean(0).round(2),'reg',A[:,6:8].mean(0).round(2),'global 850-300 ring at IB',deep[0].mean().round(2),deep[1].mean().round(2))
# accumulated: 12-72h displacement difference vs integrated ring difference
for r in P:
  for s in P[r]:
    k=[i for i,t in enumerate(tag) if t==(r,s)]
    if len(k)>3: print(r,s,'sum motion diff km',(A[k,:2].sum(0)*21.6).round(),'sum 850 ring diff',(A[k,2:4].sum(0)*21.6).round(),'200',(A[k,4:6].sum(0)*21.6).round())
