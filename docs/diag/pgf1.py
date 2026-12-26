"""PGF-1 (registered 26 Dec): height of pressure levels and its north-south slope, 80 km state against ERA5."""
import sys,numpy as np,datetime as D
sys.path.insert(0,'/tmp/claude-0/disp/scripts/regional');import r5_era as R
S='/tmp/claude-0/s5/';RD,g0=287.05,9.80665;A={};LV=(200,300,500,850)
for nm in('nivar_2020','michaung_2023','fengal_2024','gaja_2018','mandous_2022'):
    s=nm.split('_')[0];L=np.load(f'{S}cghlb/lb_{s}.npz',allow_pickle=True);E=np.load(S+nm+'.npz',allow_pickle=True);et=list(E['times']);dec=lambda k,n:E[k][n]*float(E[k+'__scale'])+float(E[k+'__off']);la,lo=L['lat'].astype(float),L['lon'].astype(float);LO,LA=np.meshgrid(lo,la,indexing='ij');t0=D.datetime.strptime(str(L['t0']),'%Y-%m-%dT%H');T_,q_,p_=(L[k] for k in('T','q','ps'))
    b=(LO>=82)&(LO<=93)&(LA>=15)
    for h in(0,6,24):
        n=round(h*3600/float(L['dt']));ps=p_[n].astype(float);pb=np.maximum(L['Ak'][:,None,None]+L['Bk'][:,None,None]*ps[None],1.);Tv=T_[n].astype(float)*(1+.608*q_[n].astype(float));zb=np.zeros_like(pb);zb[-1]=L['zs']
        for k in range(len(Tv)-1,-1,-1): zb[k]=zb[k+1]+RD/g0*Tv[k]*np.log(pb[k+1]/pb[k])
        e=et.index((t0+D.timedelta(hours=h)).strftime('%Y%m%d%H'))
        for v in LV:
            x=np.log(v*100.);lb=np.log(pb);k=np.clip((lb<x).sum(0)-1,0,len(pb)-2)[None];t=lambda a,j:np.take_along_axis(a,k+j,0)[0];z=t(zb,0)+(t(zb,1)-t(zb,0))*(x-t(lb,0))/(t(lb,1)-t(lb,0))
            ze=dec(f'z{v}',e);ze=ze/g0 if ze.mean()>(3000 if v==850 else 20000 if v==200 else 14000 if v==300 else 9000) else ze;d=z-R.bil(E['lat'].astype(float),E['lon'].astype(float),ze,LA,LO);y,xx=(LA[b]-LA[b].mean())*111200,(LO[b]-LO[b].mean())*111200*.94;c=np.linalg.lstsq(np.stack([y,xx,np.ones_like(y)],1),d[b],rcond=None)[0];ce=np.linalg.lstsq(np.stack([y,xx,np.ones_like(y)],1),(R.bil(E['lat'].astype(float),E['lon'].astype(float),ze,LA,LO))[b],rcond=None)[0]
            A.setdefault((h,v),[]).append((d[b].mean(),-g0*c[0]*1e4,-g0*c[1]*1e4,-g0*ce[0]*1e4))
for (h,v),x in sorted(A.items()): m=np.mean(x,0);print('%2d h %3d hPa height error %6.1f m | push north %6.2f, east %6.2f e-4 m/s2 (ERA5 slope itself %6.2f) | by storm north'%(h,v,*m),' '.join('%5.2f'%q[1] for q in x))
