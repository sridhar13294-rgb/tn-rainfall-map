"""ASYM-1 (registered 25 Dec): side of the storm with the rising air, ERA5 against the 9 km model, slow hours."""
s=open('/tmp/claude-0/disp/docs/diag/slow1.py').read();exec(s[:s.index("FT=[]")])
ang=lambda v:math.degrees(math.atan2(v[0],v[1]))%360
def cen(F,la,lo,c,R=400.):
    X=(lo-c[1])*math.cos(math.radians(c[0]))*111.2;Y=(la-c[0])*111.2;m=np.hypot(X,Y)<R;f=np.maximum(F,0)*m;f=np.nan_to_num(f);return np.array([(f*X).sum(),(f*Y).sum()])/max(f.sum(),1e-30)
q=(850,700,500)
for nm in('nivar_2020','fengal_2024','gaja_2018','michaung_2023','mandous_2022'):
    s=nm.split('_')[0];t0=D.datetime.strptime(str(np.load(f'{S}cghlb/lb_{s}.npz',allow_pickle=True)['t0']),'%Y-%m-%dT%H');E=np.load(S+nm+'.npz',allow_pickle=True);et=list(E['times']);dec=lambda k,n:E[k][n]*float(E[k+'__scale'])+float(E[k+'__off']);ELA,ELO=np.meshgrid(E['lat'].astype(float),E['lon'].astype(float),indexing='ij')
    key=lambda h:(t0+D.timedelta(hours=h)).strftime('%Y-%m-%dT%H');b={x_[0]:(x_[1],x_[2]) for x in bt if x['name'].lower()==s and x['season']==int(nm[-4:]) for x_ in x['pts']};ob={h:b[key(h)] for h in range(0,109,6) if key(h) in b}
    Z=np.load(f'{S}cgh/cgh_{s}_rain.npz');LA,LO=Z['lat'].astype(float),Z['lon'].astype(float);g=lambda h,p=850:[Z[f'{c}{p}_{h:03d}'].astype(float) for c in'uv'];hs=[h for h in range(6,103,6) if f'u850_{h:03d}' in Z.files];tr=track(g,LA,LO,ob[0],hs);R={'slow':[],'other':[]}
    for h in range(12,97,6):
        mo,mm=mot(ob,h),mot(tr,h)
        if mo is None or mm is None: continue
        n=et.index((t0+D.timedelta(hours=h)).strftime('%Y%m%d%H'));q4=(850,700,500,300);fo=flow(lambda p:[dec(f'{c}{p}',n) for c in'uv'],ELA,ELO,ob[h],q4);fm=flow(lambda p:g(h,p),LA,LO,tr[h],q)
        if fo is None or fm is None: continue
        ea=cen(-dec('w500',n),ELA,ELO,ob[h]);rr=Z[f'rain_{h:03d}'].astype(float)-Z[f'rain_{h-6:03d}'].astype(float);R['slow' if np.hypot(*mo)<1.7 else 'other'].append((mo-fo,ea,mm-fm,cen(rr,LA,LO,tr[h])))
    for k,r in R.items():
        if r:
            a=np.mean(r,0);dd=(ang(a[1])-ang(a[0])+180)%360-180;print('%-9s%-6s n %2d | real own drift %4.1f,%4.1f m/s, ERA5 ascent centroid %4.0f,%4.0f km (angle between %4.0f) | 9 km own drift %4.1f,%4.1f, rain centroid %4.0f,%4.0f km | distance %3.0f km'%(s,k,len(r),*a[0],*a[1],dd,*a[2],*a[3],np.hypot(*(a[1]-a[3]))))
