exec(open('/tmp/claude-0/wt/rain/_tmp/a.py').read())
sys.path.insert(0,R+'scripts/regional');import vi1
H=np.load(S+'hric_fields.npz');v3=list(H['v3']);v2=list(H['v2']);lv=np.asarray(H['levs'],float)*100;la,lo=np.asarray(H['lats'],float),np.asarray(H['lons'],float);LO,LA=np.meshgrid(lo,la)
def W(q,ps):
    h=np.r_[lv[0]*.5,.5*(lv[1:]+lv[:-1]),1.05e5][:,None,None]*np.ones((1,)+ps.shape);h=np.minimum(h,ps);return (q*np.diff(h,axis=0)).sum(0)/9.81
print('ERA5 0.25 deg at the start: column water (kg/m2) in the ring 250-400 km and its driest quarter, about (a) the true storm place and (b) where the 80 km start puts the circulation')
cen=dict(Nivar=(8.5,85.5),Michaung=(8.5,85.6),Mandous=(7.8,90.3),Fengal=(5.6,82.6),Gaja=(14.3,90.9));pre=dict(Nivar=(7.9,85.7),Michaung=(8.5,85.6),Mandous=(7.9,89.6),Fengal=(5.6,82.6),Gaja=(12.2,90.6))
for i,t in enumerate(H['times']):
    s=next(s for s in ST if str(np.load((lambda l:S+f'r5b2/lb_{l}.npz' if os.path.exists(S+f'r5b2/lb_{l}.npz') else S+f'r5b/lb_{l}.npz')(s.lower()))['t0'])==t);p=[q for q in IB[s.upper()]['pts'] if q[0]==t][0]
    q=H['f3'][i][v3.index('specific_humidity')].astype(float);w=W(q,H['f2'][i][v2.index('surface_pressure')].astype(float));q7=q[list(H['levs']).index(600)]
    def ring(c):
        d=vi1.dist_km(LA,LO,*c);m=(d>250)&(d<400);x=w[m];return '%.1f / %.1f'%(x.mean(),np.sort(x)[:len(x)//4].mean())
    dk=lambda c:float(vi1.dist_km(np.array(c[0]),np.array(c[1]),p[1],p[2]))
    print(f'{s:9s} best track {p[1]}N {p[2]}E | true place {ring((p[1],p[2]))} | run start {ring(cen[s])} | circulation to best track: before relocation {dk(pre[s]):.0f} km, after {dk(cen[s]):.0f} km')
# mslp in the library around Gaja: which low did the relocation pick?
Z=np.load(R+'_tmp/lib5.npz');k=[str(x) for x in Z['times']].index('2018-11-10T12');V2=[str(x) for x in Z['v2']];ps=Z['f2'][k][V2.index('surface_pressure')];zla,zlo=Z['lats'],Z['lons'];m=np.ix_((zla>=6)&(zla<=18),(zlo>=85)&(zlo<=97));print('library surface pressure hPa (rows N->S or S->N as stored)',zla[(zla>=6)&(zla<=18)],zlo[(zlo>=85)&(zlo<=97)]);print(np.round(ps[m]/100,1))
