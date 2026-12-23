from bc1b import *
import datetime as D
E=np.load(S+'era/michaung_2023.npz'); print(E['times'][:3],E['times'][-1],E['lat'][[0,-1]],E['lon'][[0,-1]],[k for k in E.files if '__' not in k])
def ef(k,i): return E[k][i]*float(E[k+'__scale'])+float(E[k+'__off'])
t0=D.datetime(2023,12,1)
tt=[str(x) for x in E['times']]
z0=np.load(P['vi1']['michaung']);la,lo=z0['lat'],z0['lon'];nd=ndist(la.shape);g=glob('michaung')
el=E['lat'];s_=1 if el[1]>el[0] else -1
itp=lambda A:RGI((el[::s_],E['lon']),A[::s_],bounds_error=False,fill_value=None)((la,lo))
for r in('glob','vi1','hric','hrvi'):
  z=g if r=='glob' else np.load(P[r]['michaung']); R=storm_rows('vi1' if r=='glob' else r,'michaung'); print(r)
  for p in('850','200'):
    o=[]
    for h in range(12,121,12):
        t=(t0+D.timedelta(hours=h)).strftime('%Y%m%d%H'); 
        if t not in tt:
            t=(t0+D.timedelta(hours=h)).strftime('%Y-%m-%d')+'T'
            continue
        i=tt.index(t); m=nd>20
        for c in(R.get(h,{}).get(q) for q in('reg','glob','ib')):
            if c and np.isfinite(c[0]): m&=dist(la,lo,c)>500
        o.append([h]+[float((z[f'{c}{p}_{h:03d}']-itp(ef(f'{c}{p}',i)))[m].mean()) for c in'uv']+[float(np.sqrt(((z[f'u{p}_{h:03d}']-itp(ef(f'u{p}',i)))[m]**2+(z[f'v{p}_{h:03d}']-itp(ef(f'v{p}',i)))[m]**2).mean()))])
    o=np.array(o); 
    if len(o): print('  ',p,'bias u',o[:,1].round(1),'v',o[:,2].round(1),'rmse',o[:,3].round(1),'mean abs bias',np.abs(o[:,1:3]).mean(0).round(2),'rmse',o[:,3].mean().round(2))
