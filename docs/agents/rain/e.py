exec(open('/tmp/claude-0/wt/rain/_tmp/a.py').read());import pickle
rows=pickle.load(open(R+'_tmp/rows.pkl','rb'))
# FSS on the IMD 0.25 grid, TN+neighbour land, thresholds, window scales; global & 9 km (area mean to 0.25)
res={}
for tag in('base','vi1'):
  for s in ST:
    L,I=load(s);t0=P(str(L['t0']));z=np.load(runf(tag,s));x,y=z['lon'][:,0].astype(float),z['lat'][0].astype(float);gx,gy=L['lon'].astype(float),L['lat'].astype(float);hm=max(int(k[5:]) for k in z.files if k.startswith('rain_'))
    a=lambda h:z['rain_%03d'%min(h,hm)].astype(float);X,Y=np.meshgrid(I['lon'].astype(float),I['lat'].astype(float),indexing='ij')
    for q in rows:
        if q['tag']!=tag or q['s']!=s: continue
        he=int((P(q['d']+'T03')-t0).total_seconds()/3600);W=lambda h:.5*(a(h-3)+a(h+3));A=ndi.uniform_filter(W(he)-W(he-24),3)
        r=RGI((x,y),A,bounds_error=False,fill_value=np.nan)((X,Y));g=lambda h:L['rain'][min(h*3,len(L['rain'])-1)].astype(float)
        G_=RGI((gx,gy),g(he)-g(he-24))((X,Y));o=I['rain'][list(I['days']).index(q['d'])].T.astype(float);ok=np.isfinite(o)&np.isfinite(r)
        for nm,F in(('g',G_),('r',r)):
            for thr in('15.6','64.5','p90'):
                to,tf=(float(thr),)*2 if thr!='p90' else (np.percentile(o[ok],90),np.percentile(F[ok],90))
                if ((o>=to)&ok).sum()<3: continue
                for n in(1,3,5,9,13):
                    u=lambda B:ndi.uniform_filter((B&ok).astype(float),n,mode='constant')/np.maximum(ndi.uniform_filter(ok.astype(float),n,mode='constant'),1e-9)
                    p,f=u(o>=to)[ok],u(F>=tf)[ok];res.setdefault((tag,nm,thr,n),[]).append((((p-f)**2).mean(),(p**2+f**2).mean()))
print('FSS pooled; window 28,83,139,250,361 km')
for tag in('base','vi1'):
    for thr in('15.6','64.5','p90'):
        for nm in 'gr':
            print(tag,thr,nm,len(res[(tag,nm,thr,1)]),[round(1-np.sum([v[0] for v in res[(tag,nm,thr,n)]])/np.sum([v[1] for v in res[(tag,nm,thr,n)]]),2) for n in(1,3,5,9,13)])
