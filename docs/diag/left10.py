"""LEFT-9 (registered 29 Dec): hourly zonal wind budget, 80 km driver minus hourly ERA5, hours 6-30, away from the storm"""
s=open('/tmp/claude-0/disp/docs/diag/left4.py').read();exec(s[:s.index("for tg in('dvf'")])
P6=(925,850,700,500,300,200);ga=np.arange(6,19.1);go=np.arange(78,93.1);GA,GO=np.meshgrid(ga,go,indexing='ij');RAD=np.pi/180;AE=6.371e6;HS=tuple(range(6,31));YR=dict(YR,ditwah=2025);f=2*7.292e-5*np.sin(GA*RAD);DAY=86400
ddx=lambda a:np.gradient(a,1.0,axis=-1)/(AE*RAD*np.cos(GA*RAD));ddy=lambda a:np.gradient(a,1.0,axis=-2)/(AE*RAD)
def budget(u,v,w,z,k):
    hp=np.array(P6)*100.;up=(u[k+1]-u[k-1])/(hp[k+1]-hp[k-1]) if k<5 else 0
    if 0<k<5:   # unequal spacing, second order
        a,b=hp[k-1]-hp[k],hp[k]-hp[k+1];up=((u[k-1]-u[k])/a*b+(u[k]-u[k+1])/b*a)/(a+b)
    return np.array([-u[k]*ddx(u[k])-v[k]*(ddy(u[k])-u[k]*np.tan(GA*RAD)/AE),-w[k]*up,f*v[k],-9.81*ddx(z[k])])
TOT={}
for st in YR:
    B=L(f'{S}'+('b9clb' if st=='ditwah' else 'dvf')+f'/lb_{st}.npz');E=np.load(f'{S}hr/hourly_{st}.npz',allow_pickle=True);et=[str(x) for x in E['times']];t0=DT.datetime.strptime(str(B['t0']),'%Y-%m-%dT%H');dec=lambda k,n:E[k][n]*float(E[k+'__scale'])+float(E[k+'__off']);c8=cen(R[st]['g80']);bt={int(r[0]):(r[3],r[4]) for r in R[st]['r9'] if np.isfinite(r[3])};m=(GA>=8)&(GA<=16)&(GO>=80)&(GO<=91)
    for h in HS:
        for c in(c8,bt):
            if h in c: m&=np.hypot((GO-c[h][1])*np.cos(GA*RAD),GA-c[h][0])*111.2>500
    lon,lat=B['lon'].astype(float),B['lat'].astype(float);o=np.argsort(lat);la1=lat[o];pt=(lon,la1);cs=np.cos(la1*RAD);out=[]
    A,Bk=B['Ak'],B['Bk'];A=A*(100 if (A+Bk*1000).max()<2e3 else 1)
    for h in HS:
        i=IX(B,h);g=lambda a:np.asarray(a,float)[...,o];ps=g(B['ps'][i]);ps=ps*(100 if ps.max()<2e3 else 1);U,V_,TT,qq=[g(B[x][i]) for x in('u','v','T','q')];qq=qq/1000 if qq.max()>.5 else qq
        pf=A[:,None,None]+Bk[:,None,None]*ps;dp=np.diff(pf,axis=0);pm=.5*(pf[1:]+pf[:-1]);dl=lambda a:np.gradient(a,lon*RAD,axis=-2)/(AE*cs);dt_=lambda a:np.gradient(a,la1*RAD,axis=-1)/AE
        D=dl(U*dp)+dt_(V_*dp*cs)/cs;cum=np.cumsum(D,0);om=U*dl(pm)+V_*dt_(pm)-(cum-.5*D)
        Tv=TT*(1+.608*qq);dz=287*Tv/9.81*np.log(pf[1:]/np.maximum(pf[:-1],1.));zs=g(B['zs']);zs=zs/9.81 if zs.max()>9000 else zs;zh=np.concatenate([zs+np.cumsum(dz[::-1],0)[::-1],zs[None]],0);zm=zh[1:]+287*Tv/9.81*np.log(pf[1:]/pm)
        def ip(F):
            r=[]
            for p in P6:
                k=np.clip((pm<p*100).sum(0),1,pm.shape[0]-1)[None];q1,q2=[np.take_along_axis(np.log(pm),x,0)[0] for x in(k-1,k)];a1,a2=[np.take_along_axis(F,x,0)[0] for x in(k-1,k)];r.append(RI(pt,a1+(a2-a1)*(np.log(p*100.)-q1)/(q2-q1))(np.stack([GO,GA],-1)))
            return np.array(r)
        mod=[ip(x) for x in(U,V_,om,zm)]
        n=et.index((t0+DT.timedelta(hours=h)).strftime('%Y%m%d%H'));era=[]
        for x in 'uvwz':
            a=np.array([dec(f'{x}{p}',n) for p in P6],float)
            if x=='z': a=a/9.80665
            era.append(np.array([RI((E['lat'].astype(float),E['lon'].astype(float)),q)(np.stack([GA,GO],-1)) for q in a]))
        w=np.cos(GA*RAD)*m;av=lambda a:(a*w).sum((-1,-2))/w.sum()
        out.append([[np.r_[av(x[0][k]),av(budget(*x,k))*DAY] for k in(1,2,3)] for x in(mod,era)])
    O_=np.array(out);tr=np.array(np.ones(25).tolist())/24;tr[[0,-1]]*=.5;du=O_[-1,:,:,0]-O_[0,:,:,0];tm=np.tensordot(tr,O_[...,1:],(0,0));TOT[st]=np.concatenate([du[...,None],tm,(du-tm.sum(-1))[...,None]],-1);print(st,'points',int(m.sum()))
N=['change','horiz adv','vert adv','Coriolis','height grad','remainder']
A_=np.array(list(TOT.values()));d=A_[:,0]-A_[:,1]
def comb(a): return np.concatenate([a[...,:3],(a[...,3]+a[...,4])[...,None],a[...,5:]],-1)
N2=['change','horiz adv','vert adv','Cor+height','remainder']
for k,p in enumerate((850,700,500)):
    print(p,'model',dict(zip(N2,comb(A_[:,0,k]).mean(0).round(2))),'ERA5',dict(zip(N2,comb(A_[:,1,k]).mean(0).round(2))))
dd=comb(d.mean(1));print('model-ERA5, 850-500 mean, m/s/day:',dict(zip(N2,dd.mean(0).round(2))),'| Coriolis %.2f height %.2f'%tuple(d.mean((0,1))[3:5]))
for st,x in zip(TOT,dd): print('  ',st,dict(zip(N2,x.round(2))))
