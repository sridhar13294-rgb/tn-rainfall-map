"""ZON-2 (registered 30 Dec): all-longitude mean zonal wind budget with vertical terms. python zon2.py RUN..."""
import sys,numpy as np;sys.path[:0]=['/tmp/claude-0/disp/docs/diag'];import blml as B
from scipy.interpolate import RegularGridInterpolator as RI
S=B.S;P=np.array(B.P)*100.;la=B.la;lo=np.arange(0,360.);cs=B.cs;AE=6.371e6;RAD=np.pi/180;f=2*7.292e-5*np.sin(la*RAD);DAY=86400;LA,LO=np.meshgrid(la,lo,indexing='ij');H=range(9)
def model(name):
    z=np.load(S+f'jet/blm/{name}.npz');A,Bk=z['Ak'],z['Bk'];A=A*(100 if (A+Bk*1e3).max()<2e3 else 1);lon=z['lon'].astype(float);lat=z['lat'].astype(float);c=np.cos(lat*RAD);O=[]
    dl=lambda a:(np.roll(a,-1,-2)-np.roll(a,1,-2))/(2*(lon[1]-lon[0])*RAD)/(AE*c);dt=lambda a:np.gradient(a,lat*RAD,axis=-1)/AE
    for i in H:
        ps=z['ps'][i].astype(float);ps=ps*(100 if ps.max()<2e3 else 1);u,v=z['u'][i].astype(float),z['v'][i].astype(float);pf=A[:,None,None]+Bk[:,None,None]*ps;dp=np.diff(pf,axis=0);pm=.5*(pf[1:]+pf[:-1])
        D=dl(u*dp)+dt(v*dp*c)/c;om=u*dl(pm)+v*dt(pm)-(np.cumsum(D,0)-.5*D);r=[]
        for F in(u,v,om):
            q=[]
            for p in P:
                j=np.clip((pm<p).sum(0),1,pm.shape[0]-1)[None];g=lambda a,j:np.take_along_axis(a,j,0)[0];l1,l2=g(np.log(pm),j-1),g(np.log(pm),j);a1,a2=g(F,j-1),g(F,j);x=np.where(ps>p,a1+(a2-a1)*(np.log(p)-l1)/(l2-l1),np.nan)
                q.append(RI((np.r_[lon,360.+lon[0]],lat),np.r_[x,x[:1]],bounds_error=False)(np.stack([np.where(LO<lon[0],LO+360,LO),LA],-1)))
            r.append(q)
        O.append(r)
    return np.array(O)
def era():
    e=B.e;k=(e['lat']>=-28)&(e['lat']<=44);return np.array([[[ (e[f'{x}{int(p/100)}'][i]*float(e[f'{x}{int(p/100)}__scale'])+float(e[f'{x}{int(p/100)}__off']))[k] for p in P] for x in 'uvw'] for i in H])
def ddp(a): return np.gradient(a,P,axis=0)
def terms(F):
    u,v,w=F;zm=lambda a:np.nanmean(a,-1);e=lambda a:a-zm(a)[...,None];U,V,W=map(zm,F);dy=RAD*AE;uv,uw=zm(e(u)*e(v)),zm(e(u)*e(w))
    return np.array([U,f*V*DAY,-V*np.gradient(U*cs,dy,axis=-1)/cs*DAY,-np.gradient(uv*cs**2,dy,axis=-1)/cs**2*DAY,-W*ddp(U)*DAY,-ddp(uw)*DAY,W*DAY/100,V])
N=['change','f[v]','merid adv','eddy uv','mean w','eddy w'];tr=np.r_[.5,np.ones(7),.5]/8
def bud(F,a=5,b=15):
    t=np.array([[B.bd(x,a,b) for x in terms(q)] for q in F]);c=(t[-1,0]-t[0,0])/2;m=np.tensordot(tr,t[:,1:],(0,0));return np.concatenate([c[None],m[:5],(c-m[:5].sum(0))[None]]),m[5],m[6]
E_,wE,vE=bud(era());NN=N+['rest']
def show(t,X): print(t);[print('   %-9s'%n,x.round(2)) for n,x in zip(NN,X)]
print('levels',B.P);show('ERA5',E_);print('   w hPa/d ',wE.round(1),' v',vE.round(2))
if __name__=='__main__':
    for r in sys.argv[1:]:
        M,wM,vM=bud(model(r));show(r+' minus ERA5',M-E_);print('   w hPa/d ',(wM-wE).round(1),' v',(vM-vE).round(2));d=(M-E_)[:,1:4].mean(1);print('  850-500:',dict(zip(NN,d.round(2).tolist())))
