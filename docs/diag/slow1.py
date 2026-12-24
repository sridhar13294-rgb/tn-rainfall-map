"""SLOW-1 (registered 24 Dec): surroundings flow or own drift behind the missed slow spells."""
s=open('/tmp/claude-0/disp/docs/diag/fen2.py').read();exec(s[:s.index("for vn,vd,names in")])
t=open('/tmp/claude-0/disp/docs/diag/lf3_steer.py').read();exec(t[t.index('def env('):t.index("W=[(6,30)")])
WT={850:112.5,700:175,500:200,300:150}
def flow(f,la,lo,c,q):
    a=[env(*f(p),la,lo,*c) for p in q]
    return None if any(x is None for x in a) else sum(WT[p]*x for p,x in zip(q,a))/sum(WT[p] for p in q)
def mot(p,h):
    if h-6 not in p or h+6 not in p: return None
    a,b,c=p[h-6],p[h+6],p[h];return np.array([(b[1]-a[1])*math.cos(math.radians(c[0])),b[0]-a[0]])*111.2/43.2
FT=[]
for vn,vd in(('80km','cghlb'),('80km-v2','gd_gifs2'),('9km','cgh')):
    q=(850,700,500) if vn=='9km' else (850,700,500,300)
    for nm in('nivar_2020','michaung_2023','fengal_2024','gaja_2018','mandous_2022'):
        s=nm.split('_')[0];Z0=np.load(f'{S}cghlb/lb_{s}.npz',allow_pickle=True);t0=D.datetime.strptime(str(Z0['t0']),'%Y-%m-%dT%H');E=np.load(S+nm+'.npz',allow_pickle=True);et=list(E['times'])
        dec=lambda k,n:E[k][n]*float(E[k+'__scale'])+float(E[k+'__off']);ELA,ELO=np.meshgrid(E['lat'].astype(float),E['lon'].astype(float),indexing='ij')
        key=lambda h:(t0+D.timedelta(hours=h)).strftime('%Y-%m-%dT%H');b={x_[0]:(x_[1],x_[2]) for x in bt if x['name'].lower()==s and x['season']==int(nm[-4:]) for x_ in x['pts']};ob={h:b[key(h)] for h in range(0,109,6) if key(h) in b}
        if vn=='9km':
            Z=np.load(f'{S}cgh/cgh_{s}_rain.npz');LA,LO=Z['lat'].astype(float),Z['lon'].astype(float);g=lambda h,p=850:[Z[f'{c}{p}_{h:03d}'].astype(float) for c in'uv'];hs=[h for h in range(6,103,6) if f'u850_{h:03d}' in Z.files]
        else:
            Z=np.load(f'{S}{vd}/lb_{s}.npz',allow_pickle=True);L={k:Z[k] for k in('ps','Ak','Bk')};L['u_'],L['v_']=Z['u'],Z['v'];dt=float(Z['dt']);LO,LA=np.meshgrid(Z['lon'].astype(float),Z['lat'].astype(float),indexing='ij');g=lambda h,p=850:lev(L,round(h*3600/dt),p);hs=range(0,103,6)
        tr=track(g,LA,LO,ob[0],hs);rows=[]
        for h in range(12,97,6):
            mo,mm=mot(ob,h),mot(tr,h)
            if mo is None or mm is None: continue
            tm=(t0+D.timedelta(hours=h)).strftime('%Y%m%d%H')
            if tm not in et: continue
            n=et.index(tm);fo=flow(lambda p:[dec(f'{c}{p}',n) for c in'uv'],ELA,ELO,ob[h],q);fm=flow(lambda p:g(h,p),LA,LO,tr[h],q)
            if fo is None or fm is None: continue
            rows.append((h,mo,mm,fo,fm))
        slow=[r for r in rows if np.hypot(*r[1])<1.7];fast=[r for r in rows if np.hypot(*r[1])>=1.7]
        if fast: FT+=[(vn,np.sum((r[1]-r[3])**2)) for r in fast]
        print(f'{vn:8s}{s:9s} slow hours {[r[0] for r in slow]} fast-hour rms real motion - ERA5 flow %.2f'%(np.sqrt(np.mean([np.sum((r[1]-r[3])**2) for r in fast])) if fast else np.nan))
        if slow:
            mo,mm,fo,fm=(np.mean([r[i] for r in slow],0) for i in(1,2,3,4));e=mm-mo;F=fm-fo;G=(mm-fm)-(mo-fo);w=e@e
            print('    slow mean (E,N m/s): real motion %.1f,%.1f  model %.1f,%.1f | ERA5 flow %.1f,%.1f model flow %.1f,%.1f | real own drift %.1f,%.1f model %.1f,%.1f | share flow %.0f %% drift %.0f %%'%(*mo,*mm,*fo,*fm,*(mo-fo),*(mm-fm),100*F@e/w,100*G@e/w))
for v in('80km','9km'): print('method check, layer of',v,'rms %.2f m/s'%np.sqrt(np.mean([x for k,x in FT if k==v])))
