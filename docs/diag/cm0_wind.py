"""CM0 (registered 29 Dec, left4.py with the run without convective momentum added): 80 km zonal wind error by lead time, latitude and version"""
s=open('/tmp/claude-0/disp/docs/diag/left3.py').read();exec(s[:s.index("YR=dict")])
YR=dict(gaja=2018,nivar=2020,mandous=2022,michaung=2023,fengal=2024);LV=(850,700,500,200);HH=(6,12,24,48,72,96);BD=((5,8),(8,12),(12,16),(16,20))
GA,GO=np.meshgrid(np.arange(5.5,20),np.arange(80,91.1),indexing='ij');O={}
def IX(B,h):  # save index of hour h; files hold one save per dt seconds (or minutes)
    dt=float(B['dt']);dt=dt if dt>90 else dt*60;i=h*3600/dt;assert abs(i-round(i))<1e-6 and i<B['ps'].shape[0],(h,dt,B['ps'].shape);return int(round(i))
for tg in('cghlb','cm0','dvf'):
    for st in YR:
        B=L(f'{S}{tg}/lb_{st}.npz');E=np.load(f'{S}{st}_{YR[st]}.npz',allow_pickle=True);et=[str(x) for x in E['times']];t0=DT.datetime.strptime(str(B['t0']),'%Y-%m-%dT%H');dec=lambda k,n:E[k][n]*float(E[k+'__scale'])+float(E[k+'__off']);c8=cen(R[st]['g80']);bt={int(r[0]):(r[3],r[4]) for r in R[st]['r9'] if np.isfinite(r[3])}
        for h in HH:
            m=np.ones(GA.shape,bool)
            for c in(c8,bt):
                if h in c: m&=np.hypot((GO-c[h][1])*np.cos(np.radians(GA)),GA-c[h][0])*111.2>500
            n=et.index((t0+DT.timedelta(hours=h)).strftime('%Y%m%d%H'));la,lo,F=f80(B,IX(B,h));W2=np.full((4,2)+GA.shape,np.nan)
            for k,p in enumerate(LV):
                for x in(0,1): W2[k,x]=griddata((np.ravel(la),np.ravel(lo)),np.ravel(F[k][x]).astype(float),(GA,GO))-RI((E['lat'].astype(float),E['lon'].astype(float)),dec('uv'[x]+str(p),n))(np.stack([GA,GO],-1))
            W2[:,:,~m]=np.nan;O[tg,st,h]=W2
for tg in('cghlb','cm0','dvf'):
    A=np.array([[O[tg,st,h] for h in HH] for st in YR]);J=(GA[:,0]>8)&(GA[:,0]<16)
    print(tg,'u err 850-500, 8-16N by hour',HH,np.nanmean(A[:,:,:3,0][...,J,:],(0,2,3,4)).round(2),'v',np.nanmean(A[:,:,:3,1][...,J,:],(0,2,3,4)).round(2))
    print('   per storm 24-96h u',dict(zip(YR,np.nanmean(A[:,2:,:3,0][...,J,:],(1,2,3,4)).round(2))))
    for k,p in enumerate(LV):
        print('  ',p,'hPa bands',BD,*['%dh %s'%(h,[round(float(np.nanmean(A[:,i,k,0][:,(GA[:,0]>a)&(GA[:,0]<b)])),1) for a,b in BD]) for i,h in enumerate(HH)])

B_=lambda tg:np.array([[O[tg,st,h] for h in HH] for st in YR])
E_=lambda tg:np.nanmean(B_(tg)[:,2:,:3,0][...,J,:],(1,2,3,4));a,b=E_('cghlb'),E_('cm0');print('CM0 rule: mean |u err| old %.2f cm0 %.2f (%+.0f %%), smaller on %d of 5'%(abs(a).mean(),abs(b).mean(),100*(abs(b).mean()/abs(a).mean()-1),(abs(b)<abs(a)).sum()))
