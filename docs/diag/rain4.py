"""RAIN-4 (registered 1 Jan): water balance of the belt, five starts, mm/day"""
import sys,numpy as np
S='/tmp/claude-0/s5/';V=sys.argv[1:];ST=('nivar','michaung','mandous','fengal','gaja');O={}
for st in ST:
    e=np.load(S+f'land/land_{st}.npz');dec=lambda k:e[k].astype(float)*float(e[k+'__scale'])+float(e[k+'__off']);w=np.cos(np.radians(e['lat']))*(abs(e['lat'])<=20);m=lambda a:(np.nanmean(a,-1)*w).sum(-1)/w.sum()
    ev=[m(-dec('lh')[a+1:a+13]).mean()*24/2.5e6 for a in(0,12,24,36)];O.setdefault(('ERA5','evap'),[]).append(ev);O.setdefault(('ERA5','rain'),[]).append([m(dec('tp')[a+1:a+13]).mean()*24000 for a in(0,12,24,36)])
    for v in V:
        z=np.load(S+f'jet/l10/{v}_{st}.npz');A,B=z['Ak'],z['Bk'];A=A*(100 if (A+B*1e3).max()<2e3 else 1);lat=z['lat'];w2=np.cos(np.radians(lat))*(abs(lat)<=20);mm=lambda a:(a.mean(0)*w2).sum()/w2.sum()
        def cw(i,p0=0,p1=2e5):
            ps=z['ps'][i].astype(float);ps=ps*(100 if ps.max()<2e3 else 1);q=z['q'][i].astype(float);q=q/1e3 if q.max()>.5 else q;pf=A[:,None,None]+B[:,None,None]*ps;pm=.5*(pf[1:]+pf[:-1]);return mm((q*np.diff(pf,axis=0)*((pm>=p0)&(pm<p1))).sum(0)/9.80665)
        r=z['rain'].astype(float);n=(r.shape[0]-1)//4;R=[mm(r[(i+1)*n]-r[i*n])*2 for i in range(4)];D=[(cw((i+1)*n)-cw(i*n))*2 for i in range(4)]
        O.setdefault((v,'rain'),[]).append(R);O.setdefault((v,'d water'),[]).append(D);O.setdefault((v,'supply'),[]).append(np.add(R,D));O.setdefault((v,'d water >850hPa layer'),[]).append([(cw((i+1)*n,85000)-cw(i*n,85000))*2 for i in range(4)]);O.setdefault((v,'d water 850-500'),[]).append([(cw((i+1)*n,50000,85000)-cw(i*n,50000,85000))*2 for i in range(4)]);O.setdefault((v,'column water at 0 h'),[]).append([cw(0)]*4)
for k,x in O.items(): print(k,'%.2f'%np.mean(x),np.mean(x,0).round(2),'by start',np.mean(x,1).round(2))
