"""LEFT-5 (registered 29 Dec): 24 h zonal wind error of the stored single-change runs"""
import glob
s=open('/tmp/claude-0/disp/docs/diag/left4.py').read();exec(s[:s.index("for tg in('dvf'")])
LV=(850,700,500,200);J=(GA[:,0]>5);V={}
tags=['cghlb','dvf']+sorted({f.split('/')[-1].split('_')[0] for f in glob.glob(S+'jetk/*_lb.npz')},key=lambda x:int(x[3:]))
for st in YR:
    E=np.load(f'{S}{st}_{YR[st]}.npz',allow_pickle=True);et=[str(x) for x in E['times']];dec=lambda k,n:E[k][n]*float(E[k+'__scale'])+float(E[k+'__off']);bt={int(r[0]):(r[3],r[4]) for r in R[st]['r9'] if np.isfinite(r[3])};m=np.ones(GA.shape,bool)
    if 24 in bt: m=np.hypot((GO-bt[24][1])*np.cos(np.radians(GA)),GA-bt[24][0])*111.2>600
    for tg in tags:
        try: B=L(f'{S}{tg}/lb_{st}.npz' if not tg.startswith('jet') else f'{S}jetk/{tg}_{st}_lb.npz');t0=DT.datetime.strptime(str(B['t0']),'%Y-%m-%dT%H');h=24;_=B['u'].shape
        except Exception as e: continue
        n_=B['u'].shape[0]
        if n_<25: h_=n_-1
        else: h_=IX(B,24)
        n=et.index((t0+DT.timedelta(hours=24)).strftime('%Y%m%d%H'));la,lo,F=f80(B,h_);w=[]
        for k,p in enumerate(LV): w.append(griddata((np.ravel(la),np.ravel(lo)),np.ravel(F[k][0]).astype(float),(GA[m],GO[m]))-RI((E['lat'].astype(float),E['lon'].astype(float)),dec(f'u{p}',n))(np.c_[GA[m],GO[m]]))
        a=(GA[m]>8)&(GA[m]<16);w=np.array(w);V[tg,st]=(np.nanmean(w[:3,a]),np.nanmean(w[1:3,GA[m]<12]),np.nanmean(w[3,a]),n_)
for tg in tags:
    a=np.array([V[tg,st] for st in YR if(tg,st) in V])
    if len(a): print('%-6s n%d saves %d | 850-500 8-16N %.2f %s | 700-500 5-12N %.2f | 200 %.2f'%(tg,len(a),a[0,3],a[:,0].mean(),a[:,0].round(1),a[:,1].mean(),a[:,2].mean()))
