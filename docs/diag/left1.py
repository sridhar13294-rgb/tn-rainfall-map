"""LEFT-1 (registered 29 Dec): is the extra leftward storm motion carried by the surrounding flow? paired runs"""
import re,math,sys,numpy as np
S='/tmp/claude-0/s5/';D0='/tmp/claude-0/disp/docs/diag/'
s=open(D0+'lf1_drift.py').read().split("H=(12,24")[0];s=re.sub(r"\[\('cgh','cghlb',x\) for x in\(.*?\)\]\+","",s)
n=s.replace("('b9b','x1lb',x)","('b9c','b9clb',x)").replace("else 'x1')","else 'b9c')")
def run(src): g={};exec(src,g);return g['R']
A,B=run(n),run(s);t=open(D0+'steere.py').read();exec(t[t.index('def envr'):t.index('RG=((0')])
LV=(850,700,500);W=((6,30),(30,54),(54,78),(78,102))
def cen(a): return {int(r[0]):(r[3]+r[1]/111.2,r[4]+r[2]/111.2/math.cos(math.radians(r[3]))) for r in a if np.isfinite(r).all()}
def f9(d,h):
    return d['lat'],d['lon'],[(d[f'u{p}_{h:03d}'],d[f'v{p}_{h:03d}']) for p in LV]
def f80(d,h):
    la,lo=np.meshgrid(d['lat'],d['lon']);pf=(d['Ak'][:,None,None]+d['Bk'][:,None,None]*d['ps'][h]);pf=pf/100 if pf.max()>2e3 else pf;pm=.5*(pf[1:]+pf[:-1]);o=[]
    u,v=d['u'][h],d['v'][h]
    for p in LV:
        k=abs(pm-p).argmin(0)[None];o.append((np.take_along_axis(u,k,0)[0],np.take_along_axis(v,k,0)[0]))
    return la,lo,o
def rows(d,c,get):
    o={}
    for w in W:
        hs=[h for h in range(w[0],w[1]+1,6) if h in c]
        if w[0] not in c or w[1] not in c or len(hs)<4: continue
        a,b=c[w[0]],c[w[1]];mv=np.array([(b[1]-a[1])*math.cos(math.radians((a[0]+b[0])/2)),b[0]-a[0]])*111.2e3/86400;e=[]
        for h in hs:
            la,lo,F=get(d,h);e.append(np.mean([envr(np.asarray(u,float),np.asarray(v,float),la,lo,*c[h],200,600) for u,v in F],0))
        o[w]=(mv,np.mean(e,0))
    return o
class L(dict):
    def __init__(s,f): s.z=np.load(f,allow_pickle=True)
    def __getitem__(s,k):
        if k not in s: s[k]=s.z[k]
        return dict.__getitem__(s,k)
P={'A':[],'B':[]}
for st in A:
    if st not in B: continue
    r9=rows(L(f'{S}b9c/b9c_{st}_rain.npz'),cen(A[st]['r9']),f9);r0=rows(L(f'{S}x1/b9b_{st}_rain.npz'),cen(B[st]['r9']),f9);rg=rows(L(f'{S}b9clb/lb_{st}.npz'),cen(A[st]['g80']),f80)
    for nm,q in(('A',r0),('B',rg)):
        for w in W:
            if w in r9 and w in q: P[nm].append((st,w,r9[w][0]-q[w][0],r9[w][1]-q[w][1]))
for nm in P:
    m=np.array([x[2] for x in P[nm]]);f=np.array([x[3] for x in P[nm]]);k=np.isfinite(m).all(1)&np.isfinite(f).all(1);m,f=m[k],f[k];w=np.array([x[1][0] for x in P[nm]])[k]
    c=np.corrcoef(m.ravel(),f.ravel())[0,1];sl=np.polyfit(f.ravel(),m.ravel(),1)[0]
    print(nm,'n',len(m),'corr %.2f slope %.2f | east %.2f north %.2f'%(c,sl,*[np.corrcoef(m[:,i],f[:,i])[0,1] for i in(0,1)]))
    for h in(6,30,54,78):
        j=w==h;print('  from',h,'h: motion diff E,N',m[j].mean(0).round(2),'flow diff',f[j].mean(0).round(2),'m/s n',j.sum())
