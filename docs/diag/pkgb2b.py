"""PKGB2, why: heading/speed per storm (80 km) and Mandous at the coast. Uses lf2_motion.py's tracks"""
import numpy as np,math,json,re
s=open('/tmp/claude-0/disp/docs/diag/lf2_motion.py').read();i=s.index("ST=[('cgh'");j=s.index("\n",i);N=('nivar','michaung','mandous','fengal','gaja');G={}
for v in('pkgb2','dvf','cghlb'):
    g={};exec(s[:i]+f"ST=[('cgh','{v}',x) for x in{N}]"+s[s.index("\n",i):s.index("def seg(")],g);G[v]=g['R']
k=[x for x in G['dvf']['nivar'] if x!='r9'];print('keys',list(G['dvf']['nivar']))
key='g80' if 'g80' in k else k[0]
def seg(a,h0,h1):
    d={int(r[0]):r for r in a};
    if h0 not in d or h1 not in d: return None
    p,q=d[h0],d[h1];c=math.cos(math.radians((p[3]+q[3])/2));ob=((q[4]-p[4])*111.2*c,(q[3]-p[3])*111.2);mo=(ob[0]+q[2]-p[2],ob[1]+q[1]-p[1])
    if not np.isfinite(ob+mo).all(): return None
    b=lambda x:math.degrees(math.atan2(x[0],x[1]));e=(b(mo)-b(ob)+180)%360-180;return e,(math.hypot(*mo)-math.hypot(*ob))/(h1-h0),math.hypot(*ob)/(h1-h0)
H={}
for v in G:
    for n in N:
        o=[seg(G[v][n][key],*w) for w in((6,30),(30,54),(54,78),(78,102))];H[v,n]=[np.nan if x is None else x[0] for x in o];print(v,n,'heading err',np.round(H[v,n]),'speed err',[None if x is None else round(x[1],1) for x in o])
m=lambda v:np.array([np.nanmean(H[v,n][1:]) for n in N]);a,b=m('pkgb2'),m('dvf');d=a-b
print('days 2-4 signed per storm new',a.round(1),'dvf',b.round(1),'| mean',a.mean().round(1),b.mean().round(1),'diff %.1f SE %.1f'%(d.mean(),d.std(ddof=1)/5**.5))
m=lambda v:np.array([np.nanmean(np.abs(H[v,n][1:])) for n in N]);a,b=m('pkgb2'),m('dvf');d=a-b;print('days 2-4 size new',a.round(1),'dvf',b.round(1),'mean',a.mean().round(1),b.mean().round(1),'diff %.1f SE %.1f'%(d.mean(),d.std(ddof=1)/5**.5))
for v in G:
    print('Mandous',v,[(int(r[0]),round(r[3]+r[1]/111.2,2),round(r[4]+r[2]/111.2/math.cos(math.radians(r[3])),2)) for r in G[v]['mandous'][key] if r[0]>=78])
print('Mandous real',[(int(r[0]),round(float(r[3]),2),round(float(r[4]),2)) for r in G['dvf']['mandous'][key] if r[0]>=78])
import datetime as D
d=json.load(open('/tmp/claude-0/sc_new.json'))['storms']['Mandous']['cand']['S']['glob'];print(d['lf_state'],d['lf_at'],d['e'][-8:]);d=json.load(open('/tmp/claude-0/sc_dvf.json'))['storms']['Mandous']['cand']['S']['glob'];print(d['lf_state'],d['lf_at'],d['e'][-8:])
