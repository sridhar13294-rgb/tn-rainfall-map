"""80 km run against ERA5 winds around the best track (package flow80). usage: flow80.py OUT.json"""
import sys,json,math,os,datetime as D,numpy as np
from scipy import stats
R='/tmp/claude-0/s5/';P=lambda s:D.datetime.strptime(s,'%Y-%m-%dT%H');LEV=[925,850,700,500,400,300,250,200]
ER=json.load(open('data/cyclone/steering_era5.json'));BT={x['name']:x for x in json.load(open('data/cyclone/ibtracs_bob.json'))}
out={};rows=[]
for s in('nivar','michaung','mandous','fengal','gaja'):
    f=f'{R}r5b2/lb_{s}.npz';f=f if os.path.exists(f) else f'{R}r5b/lb_{s}.npz';z=np.load(f);t0=P(str(z['t0']));dt=float(z['dt']);u,v,ps=z['u'],z['v'],z['ps'];A,B=z['Ak'],z['Bk'];LA,LO=np.meshgrid(z['lat'],z['lon']);sid=BT[s.upper()]['sid']
    for e in ER:
        if e['sid']!=sid: continue
        h=(P(e['t'])-t0).total_seconds()/3600
        if h<0 or h>120: continue
        n=round(h*3600/dt);pb=A[:,None,None]+B[:,None,None]*ps[n];lp=np.log(.5*(pb[1:]+pb[:-1]));d=np.hypot(LA-e['lat'],(LO-e['lon'])*np.cos(np.radians(e['lat'])));w=np.cos(np.radians(LA));r=dict(s=s,h=h,lat=e['lat'],lon=e['lon'])
        for i,p in enumerate(LEV):
            x=math.log(p*100.);k=np.clip((lp<x).sum(0)-1,0,lp.shape[0]-2);l0=np.take_along_axis(lp,k[None],0)[0];l1=np.take_along_axis(lp,k[None]+1,0)[0];g=np.clip((x-l0)/(l1-l0),0,1)
            F=[(1-g)*np.take_along_axis(c[n],k[None],0)[0]+g*np.take_along_axis(c[n],k[None]+1,0)[0] for c in(u,v)]
            for nm,(a,b) in(('ann',(2,6)),('disk',(0,5))):
                m=(d>=a)&(d<=b);r[f'{nm}{p}']=[float((q[m]*w[m]).sum()/w[m].sum())-e[nm][str(p)][j] for j,q in enumerate(F)]
        rows.append(r)
W=[(0,12),(24,48),(60,96),(108,120)];ST=['nivar','michaung','mandous','fengal','gaja']
wt=np.array([75,112.5,175,150,100,75,50,50.]);DL=[850,700,500,400,300]
def tab(nm,j):
    print(nm,'east' if j==0 else 'north','bias m/s, model - ERA5 (mean over storms [95 % t])')
    for p in LEV+['deep']:
        q=[]
        for a,b in W:
            x=[]
            for s in ST:
                y=[(np.average([r[f'{nm}{l}'][j] for l in DL],weights=[wt[LEV.index(l)] for l in DL]) if p=='deep' else r[f'{nm}{p}'][j]) for r in rows if r['s']==s and a<=r['h']<=b]
                if y:x.append(np.mean(y))
            x=np.array(x);c=stats.t.ppf(.975,len(x)-1)*x.std(ddof=1)/len(x)**.5;q.append('%+5.1f [%+5.1f,%+5.1f]'%(x.mean(),x.mean()-c,x.mean()+c))
        print('  %5s '%p,' | '.join(q))
print('windows h',W)
for nm in('ann','disk'):
    for j in(0,1):tab(nm,j)
print('per storm deep-layer ring bias (east,north) at each 12 h')
for s in ST: print(s,[(int(r['h']),*[round(float(np.average([r[f'ann{l}'][j] for l in DL],weights=[wt[LEV.index(l)] for l in DL])),1) for j in(0,1)]) for r in rows if r['s']==s])
json.dump(rows,open(sys.argv[1],'w'))
