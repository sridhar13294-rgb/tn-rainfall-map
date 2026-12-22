import sys,json,math,numpy as np
sys.path[:0]=['/tmp/claude-0/disp/scripts/regional','/tmp/claude-0/disp/scripts/cyclone']
import r5_link as L, vi1
S='/tmp/claude-0/s5/';A=json.load(open(S+'vi1g/final_sc2.json'))['storms']
def st(C,la0,lo0,fl,R=300,p0=300e2,p1=850e2):
    LAT,LON=np.meshgrid(C['lat'],C['lon']);d=vi1.dist_km(LAT,LON,la0,lo0)
    pb=C['pb'];o=[]
    for k in('u','v'):
        F=np.array(C[k],float)
        if fl:F=vi1.fill(F,d,400.)
        w=np.clip(np.minimum(pb[1:],p1)-np.maximum(pb[:-1],p0),0,None)*(d<=R)
        o.append((F*w).sum()/w.sum())
    return np.array(o)
class LZ(dict):pass
for s in A:
    l=s.lower();import os
    b=S+f'r5b2/lb_{l}.npz';b=b if os.path.exists(b) else S+f'r5b/lb_{l}.npz'
    z=np.load(b,allow_pickle=True);D={k:(z[k][:1] if z[k].ndim>=3 else z[k]) for k in z.files}
    v=json.load(open(S+f'vi1g/vi1_{l}.json'))['vi1'];la,lo=v['lat0'],v['lon0'];c=math.cos(math.radians(la))
    mv=lambda q,h:np.array([(q[1]-lo)*c,q[0]-la])*111.2e3/(h*3600)
    r=A[s]['rows'][1]; f=lambda a:'(%5.1f,%5.1f)'%tuple(a)
    C=L.lbc_columns(D,0);H=L.hric_columns(S+'hric_fields.npz',str(z['t0']))
    a,bb,cc=st(C,la,lo,0),st(C,la,lo,1),st(H,la,lo,1)
    ob=mv(r['ib'],12);vi=mv(r['reg'],12)
    print(s,'obs',f(ob),'VI-1 run',f(vi),'glob run',f(mv(r['glob'],12)),'| A',f(a),'B',f(bb),'C',f(cc),'| |B-obs| %.1f |C-obs| %.1f |B-C| %.1f |VIrun-B| %.1f'%tuple(np.hypot(*x) for x in(bb-ob,cc-ob,bb-cc,vi-bb)))
    for n,(p0,p1) in {'850-700':(7e4,8.5e4),'700-500':(5e4,7e4),'500-300':(3e4,5e4)}.items(): print('    ',n,'B',f(st(C,la,lo,1,300,p0,p1)),'C',f(st(H,la,lo,1,300,p0,p1)))
