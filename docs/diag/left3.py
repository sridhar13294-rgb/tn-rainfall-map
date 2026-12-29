"""LEFT-3 (registered 29 Dec): wind away from the storms at fixed places, BASE-9c / its 80 km driver / ERA5"""
import re,math,datetime as DT,numpy as np
from scipy.interpolate import RegularGridInterpolator as RI,griddata
S='/tmp/claude-0/s5/';D0='/tmp/claude-0/disp/docs/diag/'
s=open(D0+'lf1_drift.py').read().split("H=(12,24")[0]
i=s.index("ST=[");j=s.index("\n",i);s=s[:i]+"ST=[('cgv','dvf',x) for x in('nivar','michaung','mandous','fengal','gaja')]+[('b9c','b9clb','ditwah')]"+s[j:]
s=s.replace("S+('cgh' if p=='cgh' else 'x1')","S+p");g={};exec(s,g);R=g['R']
t=open(D0+'left1.py').read();exec(t[t.index('LV=('):t.index("P={'A'")])
YR=dict(gaja=2018,nivar=2020,mandous=2022,michaung=2023,fengal=2024,ditwah=2025);GA,GO=np.meshgrid(np.arange(8,18.1),np.arange(80,91.1),indexing='ij');T_=[]
for st in R:
    d9=S+('b9c/b9c' if st=='ditwah' else 'cgv/cgv')+f'_{st}_rain.npz';lb=S+('b9clb' if st=='ditwah' else 'dvf')+f'/lb_{st}.npz'
    Z=L(d9);B=L(lb);E=np.load(f'{S}{st}_{YR[st]}.npz',allow_pickle=True);et=[str(x) for x in E['times']];t0=DT.datetime.strptime(str(B['t0']),'%Y-%m-%dT%H');dec=lambda k,n:E[k][n]*float(E[k+'__scale'])+float(E[k+'__off']);c9,c8=cen(R[st]['r9']),cen(R[st]['g80']);bt={int(r[0]):(r[3],r[4]) for r in R[st]['r9'] if np.isfinite(r[3])}
    for h in(24,48,72,96):
        m=np.ones(GA.shape,bool)
        for c in(c9,c8,bt):
            if h in c: m&=np.hypot((GO-c[h][1])*np.cos(np.radians(GA)),GA-c[h][0])*111.2>500
        if m.sum()<20: print('few points',st,h,m.sum());continue
        n=et.index((t0+DT.timedelta(hours=h)).strftime('%Y%m%d%H'));la,lo,F9=f9(Z,h);a8,o8,F8=f80(B,h);q=(GA[m],GO[m]);r=[]
        for k,p in enumerate(LV):
            for x in(0,1):
                e=RI((E['lat'].astype(float),E['lon'].astype(float)),dec('uv'[x]+str(p),n))(np.c_[q]).mean();r.append([griddata((np.ravel(la),np.ravel(lo)),np.ravel(F9[k][x]).astype(float),q).mean(),griddata((np.ravel(a8),np.ravel(o8)),np.ravel(F8[k][x]).astype(float),q).mean(),e])
        T_.append((st,h,np.array(r).reshape(3,2,3)))
fm=lambda a:'u %+.1f v %+.1f'%tuple(a)
for st in R:
    a=np.array([x[2] for x in T_ if x[0]==st])
    if len(a): a=a.mean(0);print('%-9s'%st,'9km-driver',fm((a[...,0]-a[...,1]).mean(0)),'| driver-ERA5',fm((a[...,1]-a[...,2]).mean(0)),'| 9km-ERA5',fm((a[...,0]-a[...,2]).mean(0)))
for h in(24,48,72,96):
    a=np.array([x[2] for x in T_ if x[1]==h]).mean(0)
    print(h,'h n',sum(x[1]==h for x in T_),' '.join('%d: 9-d %s, d-E %s |'%(p,fm(a[k,:,0]-a[k,:,1]),fm(a[k,:,1]-a[k,:,2])) for k,p in enumerate(LV)))
