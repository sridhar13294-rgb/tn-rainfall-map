"""LAND-10 (registered 31 Dec): five starts, coarse global runs: belt wind errors, land wind and low-layer temperature. python land10.py VERSION..."""
import sys,os,numpy as np;V=sys.argv[1:];sys.argv=['x'];D0='/tmp/claude-0/disp/docs/diag/';ST=('nivar','michaung','mandous','fengal','gaja')
a=open(D0+'zon2.py').read().split("E_,wE,vE=bud")[0].replace("jet/blm/{name}.npz","jet/l10/{name}.npz");exec(a)
b=open(D0+'land1.py').read();b=b[b.index("L_=np.load"):b.index(";E=era()")];exec(b)
c=open(D0+'land5t.py').read();c=c[c.index("e=B.e"):c.index("ld=lsm")].replace("jet/blm/{name}.npz","jet/l10/{name}.npz").replace("e=B.e;","")
R={}
for st in ST:
    B.e=e=np.load(S+f'trop/belt_{st}.npz');exec(c);E=era();ET={x:tera(*x) for x in((925,850),(850,700),(500,300))}
    for v in V:
        if not os.path.exists(S+f'jet/l10/{v}_{st}.npz'): continue
        M=model(f'{v}_{st}');D=M-E;z=lambda h:np.nanmean(M[h][0],-1)-np.nanmean(E[h][0],-1);ld=lsm>=.5
        T_={x:tlay(f'{v}_{st}',*x)-ET[x] for x in ET};m=lambda x,k,hh:np.mean([np.nanmean(T_[x][h][k]) for h in hh]);BB=ld&(LA>=5)&(LA<15)
        r=np.load(S+f'jet/l10/{v}_{st}.npz');J=abs(r['lat'])<=20;lw=lambda l,k:np.mean([np.nanmean(D[h][0,l][k&B_]) for h in range(1,9)]);bay=(LA>=8)&(LA<=16)&(LO>=80)&(LO<=95)
        R[v,st]=[B.bd(z(4)[1:4],5,15).mean(),B.bd(z(8)[1:4],5,15).mean(),B.bd(z(4)[0],-20,20),B.bd(z(8)[0],-20,20),lw(1,lsm>=.5),lw(2,lsm>=.5),lw(1,K['sea']),m((925,850),BB,range(1,9)),m((500,300),lsm<.2,(4,8)),(r['rain'][-1]-r['rain'][0])[:,J].mean()/2]
N=['u 850-500 5-15N 24h','u 850-500 5-15N 48h','u 925 20S-20N 24h','u 925 20S-20N 48h','land u850 6-48h','land u700 6-48h','sea u850 6-48h','land T 925-850 5-15N','sea T 500-300','rain mm/day 20S-20N']
for i,n in enumerate(N):
    for v in V:
        x=np.array([R[v,st][i] for st in ST if(v,st) in R]);print('%-22s %-6s mean %+.2f |'%(n,v,x.mean()),x.round(2), '' if v==V[0] or len(x)<5 else 'size %+.0f %%, smaller on %d of 5'%(100*(abs(x).mean()/np.mean([abs(R[V[0],s][i]) for s in ST])-1),sum(abs(R[v,s][i])<abs(R[V[0],s][i]) for s in ST)))
