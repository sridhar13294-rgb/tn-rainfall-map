"""ZON-1 (registered 30 Dec): all-longitude mean zonal wind budget, 80 km old driver minus ERA5, 0-48 h"""
s=open('/tmp/claude-0/disp/docs/diag/trop1.py').read();s=s.replace("HH=(0,24,48,72,96)","HH=tuple(range(0,49,6))+(72,96)");exec(s[:s.index("if __name__")])
f=2*7.292e-5*np.sin(np.radians(la));cs=np.cos(np.radians(la));AE=6.371e6;DAY=86400;W=tuple(range(0,49,6))
zm=lambda a:np.nanmean(a,-1)
def terms(F):  # F[x,l,lat,lon] -> [u], f[v], -[v]d[u]/dy, eddy flux convergence
    u,v=F[0],F[1];U,V=zm(u),zm(v);uv=zm((u-U[...,None])*(v-V[...,None]));dy=np.radians(1.)*AE
    return np.array([U,f*V*DAY,-V*np.gradient(U*cs,dy,axis=-1)/cs*DAY,-np.gradient(uv*cs**2,dy,axis=-1)/cs**2*DAY])
bd=lambda a,x,y:np.nansum(a[...,(la>=x)&(la<=y)]*cs[(la>=x)&(la<=y)],-1)/cs[(la>=x)&(la<=y)].sum()
TM={(st,h):terms(MOD[st,h]) for st in ST for h in HH};TE={(st,h):terms(ERA[st,h]) for st in ST for h in HH};tr=np.r_[.5,np.ones(7),.5]/8;N=['change/day','f[v]','merid adv','eddy','rest']
res=[]
for st in ST:
    q=[]
    for D in(TM,TE):
        a=np.array([bd(D[st,h],5,15) for h in W]);c=(a[-1,0]-a[0,0])/2;t=np.tensordot(tr,a[:,1:],(0,0));q.append(np.concatenate([c[None],t,(c-t.sum(0))[None]]))
    res.append(q)
Q=np.array(res);d=Q[:,0]-Q[:,1]
for l,p in enumerate(P[:4]+[300,200]): print(p,'model',dict(zip(N,Q[:,0,:,l].mean(0).round(2).tolist())),'ERA5',dict(zip(N,Q[:,1,:,l].mean(0).round(2).tolist())))
e=d[:,:,1:4].mean(-1);print('diff 850-500',dict(zip(N,e.mean(0).round(2).tolist())))
for st,x in zip(ST,e): print('   ',st,dict(zip(N,x.round(2).tolist())))
BD=((-28,-20),(-20,-10),(-10,0),(0,5),(5,10),(10,15),(15,20),(20,30),(30,44))
for nm,k in(('[u] err',0),('[v] err',1)):
    for h in(24,48,96):
        print(nm,h,'h',BD)
        for l,p in enumerate(P): print('   %d'%p,[round(float(np.mean([bd(zm(MOD[st,h][k][l])-zm(ERA[st,h][k][l]),*b) for st in ST])),2) for b in BD])
