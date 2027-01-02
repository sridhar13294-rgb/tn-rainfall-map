"""FRAIN-1 (registered 2 Jan): where the false heavy rain of BASE-9c comes from"""
import json,math,numpy as np,datetime as D
s=open('/tmp/claude-0/disp/docs/diag/lf2_motion.py').read();s=s[:s.index("def seg(")];s=s.replace("p=='cgh' else 'x1')","p=='cgh' else {'b9b':'x1','b9c':'b9c'}[p])")
i=s.index("ST=[('cgh'");j=s.index("\n",i);N=('thane','ward','nilam','ditwah','madi','hamoon','burevi','helen','khai-muk','phethai','montha','titli');G={}
for p,lb in(('b9b','x1lb'),('b9c','b9clb')): g={};exec(s[:i]+f"ST=[('{p}','{lb}',x) for x in{N}]"+s[j:],g);G[p]=g['R']
d=json.load(open('/tmp/claude-0/disp/docs/diag/sc3/x1c_12.json'))['storms'];S='/tmp/claude-0/s5/'
km=lambda a,b:111.2*math.hypot(a-11,(b-78.5)*math.cos(math.radians(11)))
for n in N:
    nm='Khai-Muk' if n=='khai-muk' else n.capitalize();c=d[nm]['cand']['S'];b=d[nm]['base']['S'];w=c['reg']['wet']
    t0=D.datetime.strptime(d[nm]['cand']['t0'],'%Y-%m-%dT%H');end=(D.datetime.fromisoformat(w['day'])+D.timedelta(hours=3)-t0).total_seconds()/3600
    print(f"{nm} rain day to {w['day']} 03 UTC (h {end:.0f}) TN mean mm: IMD {w['obs']:.0f} | 9c {w['mean']:.0f} (80 km {c['glob']['wet']['mean']:.0f}) | 9b {b['reg']['wet']['mean']:.0f} (80 km {b['glob']['wet']['mean']:.0f}) | false 9c {w['false']} 9b {b['reg']['wet']['false']}")
    o='   distance to TN centre km at h:'
    for h in range(0,121,6):
        if end-27<=h<=end+3 and h%6==0:
            q=[]
            for p in('b9c','b9b'):
                a=G[p][n]['r9'];r=a[a[:,0]==h]
                if len(r) and np.isfinite(r[0]).all():
                    r=r[0];q.append((km(r[3]+r[1]/111.2,r[4]+r[2]/111.2/math.cos(math.radians(r[3]))),km(r[3],r[4])))
                else: q.append((np.nan,np.nan))
            o+=f' {h}: 9c {q[0][0]:.0f} 9b {q[1][0]:.0f} real {np.nanmax([q[0][1],q[1][1]]) if np.isfinite([q[0][1],q[1][1]]).any() else np.nan:.0f};'
    print(o)
    T=[]
    for p,dd in(('b9c','b9c'),('b9b','x1')):
        z=np.load(f'{S}{dd}/{p}_{n}_rain.npz');la,lo,ld=z['lat'],z['lon'],z['land'];K=[f'rain_{h:03d}' for h in range(6,121,6) if f'rain_{h:03d}' in z.files];R=sum(z[k] for k in K) if z[K[0]].max()<z[K[-1]].max()*.5 and False else z[K[-1]]
        bx=(la>6)&(la<19)&(lo>77)&(lo<91);T.append((R[bx].mean(),float(z['cwv_024'][bx].mean()),float(z['cwv_072'][bx].mean())))
    print('   box 6-19N 77-91E, last saved rain field, column vapour h24, h72: 9c %.1f %.1f %.1f | 9b %.1f %.1f %.1f'%(*T[0],*T[1]),flush=True)
