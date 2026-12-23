"""GP-1 land noise with standard errors: naive (points) and clustered (one mean per storm-time map, the honest one)."""
import sys,numpy as np
G=[];A=[]
for f in sys.argv[1:]:
    Z=np.load(f);land=Z['land'].astype(bool)
    for k in Z.files:
        if not k.startswith('u1_'):continue
        w=np.hypot(Z[k].astype(float),Z['v1_'+k[3:]].astype(float));m=sum(w[1+i:w.shape[0]-1+i,1+j:w.shape[1]-1+j] for i in(-1,0,1) for j in(-1,0,1))/9
        s=(w[1:-1,1:-1]>20)&land[1:-1,1:-1]
        if s.any():
            v=np.abs(w[1:-1,1:-1]-m)[s];A+=v.tolist();G.append((f.split('/')[-1],k,len(v),v.sum()))
A=np.array(A);n=np.array([g[2] for g in G]);t=np.array([g[3] for g in G]);R=t.sum()/n.sum();K=len(G);se=np.sqrt(K/(K-1)*((t-R*n)**2).sum())/n.sum() if K>1 else np.nan
print('land noise %.3f, points %d, maps %d, naive SE %.3f, clustered SE %.3f, limit 0.81, +2SE limit %.3f'%(R,len(A),K,A.std(ddof=1)/len(A)**.5,se,.81+2*se));print([(g[0][:14],g[1],g[2],round(g[3]/g[2],2)) for g in G])
