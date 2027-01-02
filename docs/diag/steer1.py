"""STEER-1 (registered 2 Jan): day-4 motion error = flow error + wrong place + own drift"""
import math
s=open('/tmp/claude-0/disp/docs/diag/left4.py').read();exec(s[:s.index("for tg in('dvf'")])
q=open('/tmp/claude-0/disp/docs/diag/lf2_motion.py').read();i=q.index("ST=[('cgh'");j=q.index("\n",i);G={}
for v in('pkgb2','dvf'): g={};exec(q[:i]+f"ST=[('cgh','{v}',x) for x in{tuple(YR)}]"+q[j:q.index("def seg(")],g);G[v]=g['R']
LV=(850,700,500);W=np.array([150.,175.,100.]);W/=W.sum()
rr,th=np.meshgrid(np.arange(300,701,50),np.radians(np.arange(0,360,15)),indexing='ij')
def ring(c): return c[0]+rr*np.cos(th)/111.2,c[1]+rr*np.sin(th)/111.2/math.cos(math.radians(c[0]))
def av(f): f=np.where(np.isfinite(f),f,np.nan);return float(np.nanmean(f)) if np.isfinite(f).mean()>.75 else np.nan
for v in G:
    for st in('nivar','michaung','mandous','fengal','gaja'):
        a={int(r[0]):r for r in G[v][st]['g80']};B=L(f'{S}{v}/lb_{st}.npz');E=np.load(f'{S}{st}_{YR[st]}.npz',allow_pickle=True);et=[str(x) for x in E['times']];t0=DT.datetime.strptime(str(B['t0']),'%Y-%m-%dT%H');dec=lambda k,n:E[k][n]*float(E[k+'__scale'])+float(E[k+'__off']);ax=(E['lat'].astype(float),E['lon'].astype(float))
        mc=lambda r:(r[3]+r[1]/111.2,r[4]+r[2]/111.2/math.cos(math.radians(r[3])));HH=[h for h in(78,84,90,96,102) if h in a and np.isfinite(a[h][:5]).all()];X=[]
        for h in HH:
            M,Q=mc(a[h]),(a[h][3],a[h][4]);n=et.index((t0+DT.timedelta(hours=h)).strftime('%Y%m%d%H'));la,lo,F=f80(B,IX(B,h));o=np.zeros((3,2))
            for k,p in enumerate(LV):
                for x in(0,1):
                    f=RI(ax,dec('uv'[x]+str(p),n),bounds_error=False);P=ring(M);o[0,x]+=W[k]*av(griddata((np.ravel(la),np.ravel(lo)),np.ravel(F[k][x]).astype(float),P));o[1,x]+=W[k]*av(f(np.stack(P,-1)));o[2,x]+=W[k]*av(f(np.stack(ring(Q),-1)))
            X.append(o)
        X=np.nanmean(X,0);h0,h1=HH[0],HH[-1];A,D_=a[h0],a[h1];t=(h1-h0)*3.6;k=lambda p,q:np.array([(q[1]-p[1])*111.2*math.cos(math.radians((p[0]+q[0])/2)),(q[0]-p[0])*111.2])/t
        vm,vr=k(mc(A),mc(D_)),k((A[3],A[4]),(D_[3],D_[4]));e=vm-vr;fl,wp=X[0]-X[1],X[1]-X[2];own=e-fl-wp;pr=lambda z:float(z@e/(e@e))
        print(f'{v:5s} {st:8s} h{h0}-{h1} motion model',vm.round(1),'real',vr.round(1),'error',e.round(1),'| flow error',fl.round(1),'%.2f'%pr(fl),'| wrong place',wp.round(1),'%.2f'%pr(wp),'| own drift',own.round(1),'%.2f'%pr(own),'| ring flow model',X[0].round(1),'ERA5 there',X[1].round(1),'ERA5 real place',X[2].round(1),'| place error km %.0f'%math.hypot(A[1],A[2]),flush=True)
