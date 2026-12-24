"""LF-1: where do BASE-9b and the 80 km run drift? error north / east (km) and motion error (m/s) by lead time, SC-3 centres"""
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
H=(12,24,36,48,60,72,96)
for tg in('r9','g80'):
    print(tg,'error N,E km at',H)
    M=[]
    for s in R:
        a=R[s][tg];v=[a[a[:,0]==h][0,1:3] if (a[:,0]==h).any() else (np.nan,)*2 for h in H];M.append(v);print('  %-9s'%s,' '.join('%5.0f,%5.0f'%tuple(x) for x in v))
    M=np.array(M,float);n=np.isfinite(M[...,0]).sum(0);print('  mean      ',' '.join('%5.0f,%5.0f'%tuple(x) for x in np.nanmean(M,0)));print('  2SE       ',' '.join('%5.0f,%5.0f'%tuple(x) for x in 2*np.nanstd(M,0,ddof=1)/np.sqrt(n)[:,None]))
r=[];
for s in R:
    a,b=R[s]['r9'],R[s]['g80'];k=(a[:,0]>=24)&(a[:,0]<=72)&np.isfinite(a[:,1])&np.isfinite(b[:,1]);
    if k.any(): r.append((a[k,1].mean(),b[k,1].mean(),a[k,2].mean(),b[k,2].mean()))
r=np.array(r);print('24-72 h mean error, 9 km vs 80 km correlation over storms: north %.2f east %.2f'%(np.corrcoef(r[:,0],r[:,1])[0,1],np.corrcoef(r[:,2],r[:,3])[0,1]))
