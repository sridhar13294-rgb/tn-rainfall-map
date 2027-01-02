"""X1P score (registered 2 Jan 19:0x): python x1p.py -> PKGB2 80 km against DVF 80 km on the 12 independent storms, fixed coast"""
import json,sys,subprocess,os,math,numpy as np
R='/tmp/claude-0/disp/';S='/tmp/claude-0/s5/';N=('Ditwah','Titli','Montha','Thane','Helen','Phethai','Hamoon','Khai-Muk','Madi','Nilam','Burevi','Ward');V={};DIRS=(('new',sys.argv[1] if len(sys.argv)>1 else 'x1p'),('dvf','b9clb'))
for v,lb in DIRS:
    o=f'/tmp/claude-0/x1_{v}.json';r=subprocess.run([sys.executable,'-W','ignore',R+'scripts/regional/sc3_score.py',o,S+'b9c:b9c',S+'x1:b9b',S+lb,'--storms',','.join(N)],capture_output=True,text=True,cwd=R)
    if r.returncode: print(r.stderr[-800:]); sys.exit(1)
    d=json.load(open(o))['storms'];V[v]={n:d[n]['cand']['S']['glob'] for n in N}
f=lambda q:np.nan if q is None else float(q)
def cmp(nm,g):
    a,b=(np.array([f(g(V[v][n])) for n in N]) for v in('new','dvf'));k=np.isfinite(a)&np.isfinite(b);d=(a-b)[k];print('%-16s n %2d new %.0f dvf %.0f diff %+.0f SE %.0f | new %s dvf %s'%(nm,k.sum(),a[k].mean(),b[k].mean(),d.mean(),d.std(ddof=1)/k.sum()**.5,a.round(0),b.round(0)))
E=lambda h:(lambda q:q['e'][h//6-1] if len(q['e'])>=h//6 else None)
cmp('track 24-72',lambda q:q['track'])
for h in(24,48,72,96,120): cmp(f'position {h} h',E(h))
cmp('landfall',lambda q:q['landfall'])
for v in V: s=[V[v][n]['lf_state'] for n in N];print(v,'missed',s.count('missed'),'false landfall',s.count('extra'),dict(zip(N,s)),[V[v][n]['lf_at'] for n in N],'false rain districts',sum(V[v][n]['wet']['false'] for n in N if V[v][n]['wet']))
s=open(R+'docs/diag/lf2_motion.py').read();s=s.replace("p=='cgh' else 'x1')","p=='cgh' else {'b9b':'x1','b9c':'b9c'}[p])");i=s.index("ST=[('cgh'");j=s.index("\n",i);H={}
def seg(a,h0,h1):
    d={int(r[0]):r for r in a}
    if h0 not in d or h1 not in d: return (np.nan,)*3
    p,q=d[h0],d[h1];c=math.cos(math.radians((p[3]+q[3])/2));ob=((q[4]-p[4])*111.2*c,(q[3]-p[3])*111.2);mo=(ob[0]+q[2]-p[2],ob[1]+q[1]-p[1])
    if not np.isfinite(ob+mo).all(): return (np.nan,)*3
    b=lambda x:math.degrees(math.atan2(x[0],x[1]));return (b(mo)-b(ob)+180)%360-180,(math.hypot(*mo)-math.hypot(*ob))/(h1-h0),math.hypot(*ob)/(h1-h0)
for v,lb in DIRS:
    g={};exec(s[:i]+f"ST=[('b9c','{lb}',x) for x in{tuple(n.lower() for n in N)}]"+s[j:s.index("def seg(")],g);H[v]=np.array([[seg(g['R'][n.lower()]['g80'],*w) for w in((6,30),(30,54),(54,78),(78,102))] for n in N],float)
    x=H[v];print(v,'heading |err| day1-4',np.nanmean(abs(x[:,:,0]),0).round(0),'signed',np.nanmean(x[:,:,0],0).round(0),'speed bias',np.nanmean(x[:,:,1],0).round(1),'speed |err|',np.nanmean(abs(x[:,:,1]),0).round(1))
for nm,g in(('signed',lambda x:x),('size',abs)):
    a,b=(np.nanmean(g(H[v][:,1:,0]),1) for v in('new','dvf'));d=a-b;d=d[np.isfinite(d)];print('heading days 2-4',nm,'new %.1f dvf %.1f diff %+.1f SE %.1f'%(np.nanmean(a),np.nanmean(b),d.mean(),d.std(ddof=1)/len(d)**.5),a.round(0),b.round(0))
