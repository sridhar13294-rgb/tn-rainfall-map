exec(open('/tmp/claude-0/wt/rain/_tmp/a.py').read());import pickle
rows=pickle.load(open(R+'_tmp/rows.pkl','rb'));B=[q for q in rows if q['tag']=='base'];V=[q for q in rows if q['tag']=='vi1']
m=lambda v:'%.2f+-%.2f'%(np.nanmean(v),2*np.nanstd(v,ddof=1)/np.sqrt(np.isfinite(v).sum()))
# climatological pattern: mean of normalised observed maps of the OTHER storms
def clim(q):
    return np.nanmean([p['obs']/p['obsmean'] for p in B if p['s']!=q['s']],0)
c=np.array([cor(q['obs'],clim(q)) for q in B]);lf=np.array([q['lfday'] for q in B])
print('fixed pattern (other storms) vs obs: all',m(c),'landfall',m(c[lf]))
for n,Q,k in(('glob',B,'gS'),('base',B,'rW'),('vi1',V,'rW')): print(n,'resemblance to that fixed pattern',m(np.array([cor(q[k],clim(q)) for q in Q])))
print('base vs vi1 same day',m(np.array([cor(a['rW'],b['rW']) for a,b in zip(B,V)])),' base vs glob',m(np.array([cor(a['rW'],a['gS']) for a in B])))
# coast bands on 0.1 deg TN cells: distance to sea via IMD nan mask is poor -> 9 km land mask
z=np.load(runf('base','Gaja'));lon,lat=z['lon'][:,0].astype(float),z['lat'][0].astype(float);land=np.load(S+'land_ref_era5.npz')['land']>0.5
east=np.zeros_like(land);X,Y=np.meshgrid(lon,lat,indexing='ij')
sea=~land&(X>79.2-0*(Y));sea|=(~land)&(Y<10.4)&(X>77.6)
dc=ndi.distance_transform_edt(~sea)*9.0;fd=RGI((lon,lat),dc);d=fd(CE[:,:2]);
zt=None
bands=[(0,60),(60,120),(120,200),(200,400)]
def cells(x,y,F): return RGI((x,y),F,bounds_error=False,fill_value=np.nan)(CE[:,:2])
acc={}
# near/far storm + bands
kd=np.array([[np.mean(CE[CE[:,2]==k,1]),np.mean(CE[CE[:,2]==k,0])] for k in range(ND)]);dk=np.array([d[CE[:,2]==k].mean() if (CE[:,2]==k).any() else np.nan for k in range(ND)])
for n,Q,k in(('obs',B,'obs'),('glob',B,'gS'),('base',B,'rW'),('vi1',V,'rW')):
    A=np.array([q[k] for q in Q]);print('%5s'%n,'mean mm/day by distance from sea',{b:round(float(np.nanmean(A[:,(dk>=b[0])&(dk<b[1])])),1) for b in bands})
for n,Q,k,md in(('glob',B,'gS','offg'),('base',B,'rW','offr'),('vi1',V,'rW','offr')):
    tot=np.zeros(3);cnt=np.zeros(3);ob=np.zeros(3);fo=np.zeros(3)
    for q in Q:
        a,o=q['ibp'];mp=(a-q[md][0],o-q[md][1]);km=lambda c:np.hypot(kd[:,0]-c[0],(kd[:,1]-c[1])*np.cos(np.radians(11)))*111
        nr=(km((a,o))<400).astype(int)*1+(km(mp)<400)*2;e=(q[k]-q['obs'])**2
        for j,s_ in enumerate((nr==0,nr==3,(nr==1)|(nr==2))):
            w=s_&np.isfinite(e);tot[j]+=e[w].sum();cnt[j]+=w.sum();ob[j]+=q['obs'][w].sum();fo[j]+=q[k][w].sum()
    print(n,'sq-error share: far from both / near both / near only one',(tot/tot.sum()).round(2),'n share',(cnt/cnt.sum()).round(2),'obs mm',(ob/cnt).round(1),'fc mm',(fo/cnt).round(1))
# replicates
print('landfall-day corr over all 9 km variants on disk')
import re
for s in ST:
    L,I=load(s);SC=score_f('base')[s];out=[]
    for f in sorted(glob.glob(S+f'*/*{s.lower()}*rain.npz')):
        v=f.split('/')[-2];lb=S+f'r5b2/lb_{s.lower()}.npz';new=v in('cmba2','vi1g','hric','hrvi') or not os.path.exists(lb)
        t0=P(str(np.load(lb if new and os.path.exists(lb) else S+f'r5b/lb_{s.lower()}.npz')['t0']))
        try:
            z=np.load(f);he=(P(SC['rain_day']+'T03')-t0).total_seconds()/3600;W=lambda h:.5*(z['rain_%03d'%(h-3)].astype(float)+z['rain_%03d'%(h+3)]);h=int(he)
            A=W(h)-W(h-24);o=dist(I['lon'].astype(float),I['lat'].astype(float),I['rain'][list(I['days']).index(SC['rain_day'])].T.astype(float));out.append((v,round(cor(o,dist(z['lon'][:,0].astype(float),z['lat'][0].astype(float),A)),2)))
        except KeyError as e: pass
    c=np.array([x[1] for x in out]);print(s,'global %.2f'%SC['rain_corr_glob'],'9km sd %.2f range %.2f..%.2f'%(c.std(ddof=1),c.min(),c.max()),out)
