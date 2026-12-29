"""GDRV: drift of the 80 km variants on the 5 development storms; error north / east (km) and motion error (m/s) by lead time, SC-3 centres"""
import sys,math,numpy as np
sys.argv=['x'];sys.path[:0]=['/tmp/claude-0/disp/scripts/regional'];import os;os.chdir('/tmp/claude-0/disp');import sc3_score as Q
S='/tmp/claude-0/s5/';C=[];o=Q.one
def one(T,trk,hs,U,V,la,lo,z,SS):
    C.append((SS,T,list(hs),[t[:2] for t in trk]));return o(T,trk,hs,U,V,la,lo,z,SS)
Q.one=one;LR=np.load(S+'land_ref_era5.npz')

land=LR['land'].astype(float);ST=[('cgh','cghlb',x) for x in('nivar','michaung','mandous','fengal','gaja')]+[('b9b','x1lb',x) for x in('burevi','ditwah','thane','khai-muk','phethai','montha','nilam','madi','ward','helen','hamoon','titli')]
import datetime as D,json;R={}
VAR={'ctl':'cghlb','cm0':'cm0','dvf':'dvf'};R={}
for vn,vd in VAR.items():
  for p,lb,s in ST[:5]:
      d=S+('cgh' if p=='cgh' else 'x1');m=f'{d}/{p}_{s}_rain.npz';l=f'{S}{vd}/lb_{s}.npz'
      if not(os.path.exists(m) and os.path.exists(l) and os.path.exists(f'{d}/{p}_{s}.json')): continue
      C.clear();Q.score(s.capitalize() if s!='khai-muk' else 'Khai-Muk',f'{d}/{p}_{s}.json',m,l,land,'data/cases')
      for tg,(SS,T,hs,tr) in zip(('g80','r9'),[c for c in C if c[0]]):
          e=[]
          for h,c in zip(hs,tr):
              b=T.bt.get(T.t0+D.timedelta(hours=h))
              e.append((h,(c[0]-b[1])*111.2,(c[1]-b[2])*111.2*math.cos(math.radians(b[1])),b[1],b[2]) if b and np.isfinite(c[0]) else (h,)+(np.nan,)*4)
          R.setdefault((vn,s),{})[tg]=np.array(e,float)

H=(24,48,72,96)
for vn in VAR:
    v=np.array([[R[vn,s]['g80'][R[vn,s]['g80'][:,0]==h][0,1:3] if (R[vn,s]['g80'][:,0]==h).any() else (np.nan,)*2 for h in H] for _,_,s in ST[:5]]);print(vn,'N,E km at',H)
    for (_,_,s),x in zip(ST[:5],v): print('  %-9s'%s,' '.join('%5.0f,%5.0f'%tuple(q) for q in x))
    print('  mean     ',' '.join('%5.0f,%5.0f'%tuple(q) for q in np.nanmean(v,0)),'| mean |E| at 72 h %.0f km'%np.nanmean(np.abs(v[:,2,1])))

def seg(a,h0,h1,obs):
    x=a[a[:,0]==h0];y=a[a[:,0]==h1]
    if not len(x) or not len(y) or not np.isfinite(x[0]).all() or not np.isfinite(y[0]).all(): return None
    x,y=x[0],y[0];c=math.cos(math.radians(.5*(x[3]+y[3])));n=(y[3]-x[3])*111.2;e=(y[4]-x[4])*111.2*c
    if not obs: n+=y[1]-x[1];e+=y[2]-x[2]
    return n,e
hd=lambda v:(math.degrees(math.atan2(v[1],v[0])))%360
CP=lambda d:['N','NNE','NE','ENE','E','ESE','SE','SSE','S','SSW','SW','WSW','W','WNW','NW','NNW'][int((d+11.25)//22.5)%16]

D_={}
for vn in VAR:
    for _,_,st in ST[:5]:
        for w in((6,30),(30,54),(54,78),(78,102)):
            try: o=seg(R['ctl',st]['g80'],*w,True);v=seg(R[vn,st]['g80'],*w,False)
            except Exception as e: continue
            if o is None or not v: continue
            D_.setdefault((vn,w),[]).append(((hd(v)-hd(o)+180)%360-180,math.hypot(*v)/24-math.hypot(*o)/24))
for k,v in D_.items(): v=np.array(v);print(k,'heading abs %.0f bias %+.0f | speed abs %.1f bias %+.1f km/h n %d'%(abs(v[:,0]).mean(),v[:,0].mean(),abs(v[:,1]).mean(),v[:,1].mean(),len(v)))
