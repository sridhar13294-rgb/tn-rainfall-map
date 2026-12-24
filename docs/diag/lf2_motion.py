"""LF-2: storm MOTION (heading, speed) per 24 h, best track vs BASE-9b vs 80 km, SC-3 centres"""
import sys,math,numpy as np
sys.argv=['x'];sys.path[:0]=['/tmp/claude-0/disp/scripts/regional'];import os;os.chdir('/tmp/claude-0/disp');import sc3_score as Q
S='/tmp/claude-0/s5/';C=[];o=Q.one
def one(T,trk,hs,U,V,la,lo,z,SS):
    C.append((SS,T,list(hs),[t[:2] for t in trk]));return o(T,trk,hs,U,V,la,lo,z,SS)
Q.one=one;LR=np.load(S+'land_ref_era5.npz')

land=LR['land'].astype(float);ST=[('cgh','cghlb',x) for x in('nivar','michaung','mandous','fengal','gaja')]+[('b9b','x1lb',x) for x in('burevi','ditwah','thane','khai-muk','phethai','montha','nilam','madi','ward','helen','hamoon','titli')]
import datetime as D,json;R={}
for p,lb,s in ST:
    d=S+('cgh' if p=='cgh' else 'x1');m=f'{d}/{p}_{s}_rain.npz';l=f'{S}{lb}/lb_{s}.npz'
    if not(os.path.exists(m) and os.path.exists(l) and os.path.exists(f'{d}/{p}_{s}.json')): continue
    C.clear();Q.score(s.capitalize() if s!='khai-muk' else 'Khai-Muk',f'{d}/{p}_{s}.json',m,l,land,'data/cases')
    for tg,(SS,T,hs,tr) in zip(('g80','r9'),[c for c in C if c[0]]):
        e=[]
        for h,c in zip(hs,tr):
            b=T.bt.get(T.t0+D.timedelta(hours=h))
            e.append((h,(c[0]-b[1])*111.2,(c[1]-b[2])*111.2*math.cos(math.radians(b[1])),b[1],b[2]) if b and np.isfinite(c[0]) else (h,)+(np.nan,)*4)
        R.setdefault(s,{})[tg]=np.array(e,float)

def seg(a,h0,h1,obs):
    x=a[a[:,0]==h0];y=a[a[:,0]==h1]
    if not len(x) or not len(y) or not np.isfinite(x[0]).all() or not np.isfinite(y[0]).all(): return None
    x,y=x[0],y[0];c=math.cos(math.radians(.5*(x[3]+y[3])));n=(y[3]-x[3])*111.2;e=(y[4]-x[4])*111.2*c
    if not obs: n+=y[1]-x[1];e+=y[2]-x[2]
    return n,e
hd=lambda v:(math.degrees(math.atan2(v[1],v[0])))%360
CP=lambda d:['N','NNE','NE','ENE','E','ESE','SE','SSE','S','SSW','SW','WSW','W','WNW','NW','NNW'][int((d+11.25)//22.5)%16]
W=[(0+6,30),(30,54),(54,78),(78,102)];ACC={t:{w:[] for w in W} for t in('r9','g80')}
for s in R:
    print(s)
    for w in W:
        o=seg(R[s]['r9'],*w,True) or seg(R[s]['g80'],*w,True)
        if o is None: continue
        t='   %3d-%3d h  real %-3s %4.1f km/h'%(*w,CP(hd(o)),math.hypot(*o)/24)
        for tg in('r9','g80'):
            v=seg(R[s][tg],*w,False);
            if v is None: t+=' | %s -'%tg;continue
            d=(hd(v)-hd(o)+180)%360-180;k=math.hypot(*o)/24;t+=' | %s %-3s %4.1f (%+4.0f deg)'%(tg,CP(hd(v)),math.hypot(*v)/24,d)
            ACC[tg][w].append((abs(d) if k>=5 else np.nan,(math.hypot(*v)-math.hypot(*o))/24,d if k>=5 else np.nan,k))
        print(t)
for tg in ACC:
    for w in W:
        a=np.array(ACC[tg][w]);print(tg,w,'n',len(a),'mean |heading error| %.0f deg, signed (+ = right of track) %+.0f, speed error %+.1f km/h (real %.1f)'%(np.nanmean(a[:,0]),np.nanmean(a[:,2]),a[:,1].mean(),a[:,3].mean()))
