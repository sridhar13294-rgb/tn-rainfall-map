"""environment of the 80 km run against ERA5 maps (Nivar, Michaung, Fengal), storms cut out (6 deg around the best track and around the model storm)"""
import sys,json,math,os,datetime as D,numpy as np
sys.path.insert(0,'scripts/regional');import sc3_score as S
R='/tmp/claude-0/s5/';LEV=[925,850,700,500,300,200];G=9.80616;res={}
for s in('nivar','michaung','fengal'):
    f=f'{R}r5b2/lb_{s}.npz';f=f if os.path.exists(f) else f'{R}r5b/lb_{s}.npz';z=np.load(f);t0=D.datetime.strptime(str(z['t0']),'%Y-%m-%dT%H');dt=float(z['dt']);U,V,T,Q,PS=(z[k] for k in('u','v','T','q','ps'));A,B=z['Ak'],z['Bk'];lon,lat=z['lon'],z['lat'];E=np.load(f'_tmp/era/{s}.npz');la,lo=E['lat'].astype(float),E['lon'].astype(float);te=[str(x) for x in E['times']]
    if s=='nivar':print('ERA5 grid',la[[0,-1]],lo[[0,-1]],'times',te[0],te[-1])
    o=1 if la[0]<la[-1] else -1;ev=lambda k,i:S.bil(lo,la[::o],(E[k][i]*float(E[k+'__scale'])+float(E[k+'__off'])).T[:,::o].astype(float),*np.meshgrid(lon,lat,indexing='ij'))
    BT={p[0]:p for p in S.best_track(s,str(z['t0']))};LO,LA=np.meshgrid(lon,lat,indexing='ij');c=None
    for h in range(0,121,12):
        key=(t0+D.timedelta(hours=h)).strftime('%Y%m%d%H')
        if key not in te: continue
        i=te.index(key);n=round(h*3600/dt)
        if n>=len(PS):break
        b=BT.get(t0+D.timedelta(hours=h));c=S.circ([U[n,-1].astype(float)],[V[n,-1].astype(float)],LA,LO,(b[1:3] if (c is None and b) else c or (10,85)))[0][:2] if True else None
        mk=np.ones(LA.shape,bool)
        for q in([b[1:3]] if b else [])+([c] if np.isfinite(c[0]) else []): mk&=np.hypot(LA-q[0],(LO-q[1])*np.cos(np.radians(q[0])))>6
        pb=A[:,None,None]+B[:,None,None]*PS[n];Tv=T[n]*(1+.608*Q[n]);dz=287.04*Tv/G*np.log(pb[1:]/np.maximum(pb[:-1],1e-3));zb=np.concatenate([np.cumsum(dz[::-1],0)[::-1],0*dz[:1]])+z['zs'];lpb=np.log(np.maximum(pb,1e-3));lp=np.log(.5*(pb[1:]+pb[:-1]))
        for p in LEV:
            x=math.log(p*100.);k=np.clip((lp<x).sum(0)-1,0,lp.shape[0]-2)[None];l0,l1=np.take_along_axis(lp,k,0)[0],np.take_along_axis(lp,k+1,0)[0];g=np.clip((x-l0)/(l1-l0),0,1);I=lambda a:(1-g)*np.take_along_axis(a,k,0)[0]+g*np.take_along_axis(a,k+1,0)[0]
            kz=np.clip((lpb<x).sum(0)-1,0,lpb.shape[0]-2)[None];b0,b1=np.take_along_axis(lpb,kz,0)[0],np.take_along_axis(lpb,kz+1,0)[0];gz=(x-b0)/(b1-b0);zz=(1-gz)*np.take_along_axis(zb,kz,0)[0]+gz*np.take_along_axis(zb,kz+1,0)[0]
            ok=mk&(PS[n]>p*100+500);w=np.cos(np.radians(LA));m=lambda a,q:float((a*w)[q&ok&np.isfinite(a)].sum()/w[q&ok&np.isfinite(a)].sum()) if (q&ok&np.isfinite(a)).sum()>10 else np.nan
            ue,ve,ze,te_=ev(f'u{p}',i),ev(f'v{p}',i),ev(f'z{p}',i),ev(f't{p}',i);S_,N_=(LA>=3)&(LA<11),(LA>=11)&(LA<=21)
            # ridge: latitude where the zonal-mean u changes from east to west (70-96E)
            def ridge(a): q=np.nanmean(np.where(np.isfinite(a),a,np.nan),0);j=[k for k in range(len(lat)-1) if q[k]<0<=q[k+1] and lat[k]>8];return float(lat[j[0]]-q[j[0]]*(lat[j[0]+1]-lat[j[0]])/(q[j[0]+1]-q[j[0]])) if j else np.nan
            res.setdefault((s,p),[]).append(dict(h=h,uS=m(I(U[n])-ue,S_),uN=m(I(U[n])-ue,N_),vN=m(I(V[n])-ve,N_|S_),zN=m(zz-ze,N_),zS=m(zz-ze,S_),T=m(I(T[n])-te_,N_|S_),rm=ridge(I(U[n])),re=ridge(ue),eS=m(ue,S_),eN=m(ue,N_)))
W=[(0,0),(12,12),(24,48),(60,84),(96,120)]
for k in('uS','uN','vN','zN','zS','T'):
    print({'uS':'east wind bias 3-11N','uN':'east wind bias 11-21N','vN':'north wind bias 3-21N','zN':'height bias m 11-21N','zS':'height bias m 3-11N','T':'temperature bias K 3-21N'}[k],'windows',W)
    for p in LEV:print('  %4d'%p,' | '.join('%+6.1f (%s)'%(np.nanmean(q),' '.join('%+.1f'%x for x in q)) for q in [[np.nanmean([r[k] for r in res[s,p] if a<=r['h']<=b]) for s in('nivar','michaung','fengal')] for a,b in W]))
print('500 hPa ridge latitude model/ERA5');[print(s,[(r['h'],round(r['rm'],1),round(r['re'],1)) for r in res[s,500]]) for s in('nivar','michaung','fengal')]
print('200 hPa mean ERA5 u 11-21N',[(s,round(np.nanmean([r['eN'] for r in res[s,200]]),1)) for s in('nivar','michaung','fengal')])
json.dump({f'{a}_{b}':v for (a,b),v in res.items()},open('_tmp/flow80_maps.json','w'))
