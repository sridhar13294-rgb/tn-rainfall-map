"""RAIN-1: rain of coarse runs against ERA5 (hourly, five starts), mm/day by band, sea/land and 12 h window"""
import sys,numpy as np
from scipy.interpolate import RegularGridInterpolator as RI
S='/tmp/claude-0/s5/';V=sys.argv[1:];ST=('nivar','michaung','mandous','fengal','gaja');BD=((-20,20),(-20,-5),(-5,5),(5,15),(15,25));O={}
for st in ST:
    e=np.load(S+f'land/land_{st}.npz');tp=e['tp'].astype(float)*float(e['tp__scale'])+float(e['tp__off']);tp[0]=0;C=np.cumsum(tp,0)*1000
    for v in V:
        z=np.load(S+f'jet/l10/{v}_{st}.npz');r=z['rain'].astype(float);lat,lon=z['lat'].astype(float),z['lon'].astype(float);n=(r.shape[0]-1)//4;P=np.stack(np.meshgrid(lon%360,lat,indexing='ij'),-1)[...,::-1];w=np.cos(np.radians(lat))[None]*np.ones(r.shape[1:]);ld=z['land']>.5 if 'land' in z.files else np.zeros(r.shape[1:],bool)
        E=[RI((e['lat'],np.r_[e['lon'],360.]),np.c_[C[h],C[h][:,:1]],bounds_error=False)(P) for h in(0,12,24,36,48)]
        for nm,k0 in(('all',np.ones_like(ld)),('sea',~ld),('land',ld)):
            for a,b in BD:
                k=k0&(lat>=a)[None]&(lat<=b)[None]
                for nm2,F in((v,[r[i*n]-r[0] for i in range(5)]),('ERA5',E)):
                    O.setdefault((nm2,nm,(a,b)),[]).append([((F[i+1]-F[i])*w)[k].sum()/w[k].sum()*2 for i in range(4)])
for nm in('all','sea','land'):
    for b in BD:
        print(nm,b,' | '.join('%s %.1f (%s)'%(v,np.mean(O[v,nm,b]),' '.join('%.1f'%x for x in np.mean(O[v,nm,b],0))) for v in ['ERA5']+V))
