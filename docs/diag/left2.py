"""LEFT-2 (registered 29 Dec): which storm property goes with the 9 km own drift? BASE-9c minus its driver"""
import re,math,sys,numpy as np
S='/tmp/claude-0/s5/';D0='/tmp/claude-0/disp/docs/diag/'
s=open(D0+'lf1_drift.py').read().split("H=(12,24")[0];s=re.sub(r"\[\('cgh','cghlb',x\) for x in\(.*?\)\]\+","",s)
n=s.replace("('b9b','x1lb',x)","('b9c','b9clb',x)").replace("else 'x1')","else 'b9c')")
def run(src): g={};exec(src,g);return g['R']
A,B=run(n),run(s);t=open(D0+'steere.py').read();exec(t[t.index('def envr'):t.index('RG=((0')])
LV=(850,700,500);W=((6,30),(30,54),(54,78),(78,102))
def cen(a): return {int(r[0]):(r[3]+r[1]/111.2,r[4]+r[2]/111.2/math.cos(math.radians(r[3]))) for r in a if np.isfinite(r).all()}
def f9(d,h):
    return d['lat'],d['lon'],d[f'mslp_{h:03d}'],[(d[f'u{p}_{h:03d}'],d[f'v{p}_{h:03d}']) for p in LV]
def f80(d,h):
    la,lo=np.meshgrid(d['lat'],d['lon']);pf=(d['Ak'][:,None,None]+d['Bk'][:,None,None]*d['ps'][h]);pf=pf/100 if pf.max()>2e3 else pf;pm=.5*(pf[1:]+pf[:-1]);o=[]
    u,v=d['u'][h],d['v'][h]
    for p in LV:
        k=abs(pm-p).argmin(0)[None];o.append((np.take_along_axis(u,k,0)[0],np.take_along_axis(v,k,0)[0]))
    T=d['T'][h][-1];ph=d['zs']*(9.81 if d['zs'].max()<9000 else 1);return la,lo,d['ps'][h]*np.exp(ph/287/(T+.00325*ph/9.81)),o
def rows(d,c,get):
    o={}
    for w in W:
        hs=[h for h in range(w[0],w[1]+1,6) if h in c]
        if w[0] not in c or w[1] not in c or len(hs)<4: continue
        a,b=c[w[0]],c[w[1]];mv=np.array([(b[1]-a[1])*math.cos(math.radians((a[0]+b[0])/2)),b[0]-a[0]])*111.2e3/86400;e=[];x=[]
        for h in hs:
            la,lo,p,F=get(d,h);e.append(np.mean([envr(np.asarray(u,float),np.asarray(v,float),la,lo,*c[h],200,600) for u,v in F],0))
            X=(lo-c[h][1])*math.cos(math.radians(c[h][0]))*111.2;Y=(la-c[h][0])*111.2;r=np.maximum(np.hypot(X,Y),1);vt=lambda i:(X*F[i][1]-Y*F[i][0])/r
            m1=(r>100)&(r<300);m2=(r>=300)&(r<600);p=np.asarray(p,float);p=p/100 if np.nanmax(p)>2e3 else p
            x.append([vt(0)[m2].mean(),vt(0)[m1].mean(),vt(2)[m1].mean(),p[(r>500)&(r<600)].mean()-p[r<200].min()])
        o[w]=(mv,np.mean(e,0),np.mean(x,0))
    return o
class L(dict):
    def __init__(s,f): s.z=np.load(f,allow_pickle=True)
    def __getitem__(s,k):
        if k not in s: s[k]=s.z[k]
        return dict.__getitem__(s,k)
Q=[];N=['outer swirl','inner swirl','height','depth']
def pr(x): return np.array([x[0],x[1],x[2]/max(x[1],1),x[3]])
for st in sorted(A):
    r9=rows(L(f'{S}b9c/b9c_{st}_rain.npz'),cen(A[st]['r9']),f9);rg=rows(L(f'{S}b9clb/lb_{st}.npz'),cen(A[st]['g80']),f80)
    for w in W:
        if w in r9 and w in rg: Q.append((st,w[0],r9[w][0]-r9[w][1],rg[w][0]-rg[w][1],pr(r9[w][2]),pr(rg[w][2])))
o9,og,x9,xg=[np.array([q[i] for q in Q]) for i in(2,3,4,5)];ss=np.array([q[0] for q in Q]);u=sorted(set(ss));h1=np.isin(ss,u[:len(u)//2]);w=np.array([q[1] for q in Q])
print('n',len(Q),'own drift E,N 9km',o9.mean(0).round(2),'80km',og.mean(0).round(2));print('means 9km/80km',dict(zip(N,zip(x9.mean(0).round(2),xg.mean(0).round(2)))))
for h in(6,30,54,78): j=w==h;print('from',h,'drift 9km',o9[j].mean(0).round(2),'80km',og[j].mean(0).round(2),'x9',x9[j].mean(0).round(2),'x80',xg[j].mean(0).round(2))
d,x=o9-og,x9-xg;cc=lambda a,b:np.corrcoef(a,b)[0,1]
for i,n in enumerate(N):
    for k,c in enumerate('EN'): print(n,c,'all %.2f  half1 %.2f half2 %.2f'%(cc(x[:,i],d[:,k]),cc(x[h1,i],d[h1,k]),cc(x[~h1,i],d[~h1,k])))
