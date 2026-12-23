import sys,math,os,datetime as D,numpy as np
sys.path.insert(0,'scripts/regional');import sc3_score as S
R='/tmp/claude-0/s5/';acc={}
for s in('nivar','michaung','fengal'):
    f=f'{R}r5b2/lb_{s}.npz';f=f if os.path.exists(f) else f'{R}r5b/lb_{s}.npz';z=np.load(f);t0=D.datetime.strptime(str(z['t0']),'%Y-%m-%dT%H');dt=float(z['dt']);U,V,PS,T=(z[k] for k in('u','v','ps','T'));A,B=z['Ak'],z['Bk'];lon,lat=z['lon'],z['lat'];E=np.load(f'_tmp/era/{s}.npz');la,lo=E['lat'].astype(float),E['lon'].astype(float);te=[str(x) for x in E['times']];LO,LA=np.meshgrid(lon,lat,indexing='ij')
    ev=lambda k,i:S.bil(lo,la,(E[k][i]*float(E[k+'__scale'])+float(E[k+'__off'])).T.astype(float),LO,LA);BT={p[0]:p for p in S.best_track(s,str(z['t0']))};sea=~z['land'];Uc=(LA>=4)&(LA<=20)
    for h in(0,6,12,24,48):
        t=t0+D.timedelta(hours=h);key=t.strftime('%Y%m%d%H')
        if key not in te:continue
        i=te.index(key);n=round(h*3600/dt);b=BT.get(t);mk=Uc.copy()
        if b: mk&=np.hypot(LA-b[1],(LO-b[2])*np.cos(np.radians(b[1])))>7
        pb=A[:,None,None]+B[:,None,None]*PS[n];lp=np.log(.5*(pb[1:]+pb[:-1]))
        def at(a,p): x=math.log(p*100.);k=np.clip((lp<x).sum(0)-1,0,lp.shape[0]-2)[None];l0,l1=np.take_along_axis(lp,k,0)[0],np.take_along_axis(lp,k+1,0)[0];g=np.clip((x-l0)/(l1-l0),0,1);return (1-g)*np.take_along_axis(a,k,0)[0]+g*np.take_along_axis(a,k+1,0)[0]
        for nm,q in(('sea',sea),('land',~sea)):
            m=mk&q&(PS[n]>97000)
            w10=S.u10(np.hypot(U[n,-1],V[n,-1]).astype(float),84.5);e10=np.hypot(ev('u10',i),ev('v10',i));r=[] if nm=='land' else [np.nanmean((w10-e10)[m])]
            if nm=='land': r=[np.nan]
            for p in(925,850,700,500):
                ue,ve=ev(f'u{p}',i),ev(f'v{p}',i);um,vm=at(U[n],p),at(V[n],p);r+=[np.nanmean((np.hypot(um,vm)-np.hypot(ue,ve))[m]),np.nanmean((um-ue)[m])]
            # cross-isobar turn: angle model minus ERA5 at 925 vs lowest
            acc.setdefault((nm,h),[]).append(r)
print('surface hour | 10 m speed bias | 925 speed, u | 850 speed, u | 700 speed, u | 500 speed, u   (mean of 3 storms; each storm for 925 speed)')
for k,v in acc.items(): a=np.array(v);print(k,a.mean(0).round(2),a[:,1].round(1))
print('model layer heights near ground (m):',(29.3*298*np.log(1e5/(.5*((A+B*1e5)[1:]+(A+B*1e5)[:-1]))))[::-1][:9].round())
