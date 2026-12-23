import sys;sys.path.insert(0,'/tmp/claude-0/wt/bc/_tmp')
import bc1b as B,numpy as np
from bc1b import *
S5='/tmp/claude-0/s5/';st5=('nivar','michaung','mandous','fengal','gaja')
P={'cmba':{s:S5+f'cmba2/cmba2_{s}_rain.npz' for s in st5[2:]},**{r:{s:S5+f'{d}/{r}_{s}_rain.npz' for s in st5} for r,d in(('vi1','vi1g'),('hric','hric'),('vi2','vi2'))}}
def cen(u,v,la,lo,a0,o0,R):
    u,v,la,lo=(x[::3,::3] for x in(u,v,la,lo));best=(-9e9,a0,o0)
    for step,rad in((.4,R),(.1,50.)):
        A0,O0=best[1:] if step==.1 else (a0,o0);n=int(rad/111/step)+1
        for i in range(-n,n+1):
            for j in range(-n,n+1):
                a,o=A0+i*step,O0+j*step
                if np.hypot(a-a0,o-o0)*111>R: continue
                x=(lo-o)*np.cos(np.radians(a));y=la-a;r=np.hypot(x,y)*111.2;m=(r>75)&(r<300);q=((v*x-u*y)/np.maximum(np.hypot(x,y),1e-6))[m].mean()
                if q>best[0]:best=(q,a,o)
    return best[1:]
IBT={}
import datetime as D
rows={6:[],24:[]};G={}
for r in P:
  for s in P[r]:
    z=np.load(P[r][s]);g=glob(s);la,lo=z['lat'],z['lon'];nd=ndist(la.shape);t0=D.datetime.strptime(str(np.load(lbf(s))['t0']),'%Y-%m-%dT%H');ib={(D.datetime.strptime(q[0],'%Y-%m-%dT%H')-t0).total_seconds()/3600:q for q in IB[s.upper()]['pts']}
    def trk(f):
        p=ib[6.][1:3];o={}
        for h in range(6,79,6): p=cen(f[f'u850_{h:03d}'],f[f'v850_{h:03d}'],la,lo,*p,250. if h==6 else 200.);o[h]=p
        return o
    if s not in G:G[s]=trk(g)
    c=trk(z)
    for d in(6,24):
        for h0 in range(6,79-d,d):
            h1=h0+d;q=[]
            if h0 not in ib or h1 not in ib: continue
            cs=np.cos(np.radians(ib[h0][1]));mv=lambda t:np.array([(t[h1][1]-t[h0][1])*cs,t[h1][0]-t[h0][0]])*111.2e3/(d*3600)
            for h in range(h0,h1+1,6):
                e=dist(la,lo,ib[h][1:3]);m=(e>300)&(e<=600)&(nd>=5);q.append([(z[f'{a}{p}_{h:03d}']-g[f'{a}{p}_{h:03d}'])[m].mean() for p in('850','200') for a in'uv'])
            rows[d].append([*(mv(c)-mv(G[s])),*np.mean(q,0)])
for d in rows:
    A=np.array(rows[d]);print(d,'h n',len(A),'motion diff rms',np.sqrt((A[:,:2]**2).mean(0)).round(2),{n:('slope %.2f r2 %.3f'%(np.polyfit(A[:,i],A[:,i%2],1)[0],np.corrcoef(A[:,i],A[:,i%2])[0,1]**2)) for i,n in((2,'u850'),(3,'v850'),(4,'u200'),(5,'v200'))})
