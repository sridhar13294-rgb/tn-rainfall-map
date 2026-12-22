exec(open('/tmp/claude-0/wt/rain/_tmp/a.py').read())
G_=9.80616;RD=287.04;KA=.4;KAP=RD/1004.6
def km(la,lo,c):return np.hypot(la-c[0],(lo-c[1])*np.cos(np.radians(c[0])))*111.2
def qs(T,p):e=611.2*np.exp(17.67*(T-273.15)/(T-29.65));return .622*e/(p-.378*e)
def depth(T,q,u,v,ps,Ak,Bk,Ts,land):
    pb=Ak[:,None,None]+Bk[:,None,None]*ps;pl=.5*(pb[1:]+pb[:-1]);Tv=T*(1+.608*q);dz=RD*Tv/G_*np.log(np.maximum(pb[1:],1)/np.maximum(pb[:-1],1));zb=np.concatenate([np.cumsum(dz[::-1],0)[::-1],0*ps[None]]);zc=.5*(zb[1:]+zb[:-1])
    th=T*(ps/pl)**KAP;thv=th*(1+.61*q);V1=np.hypot(u[-1],v[-1])+1.;cd=np.where(land,3e-3,np.interp(V1,[0,5,25],[1e-3,1e-3,2.4e-3]));ust=np.sqrt(cd)*V1
    E=1.2e-3*V1*np.where(land,.3,1)*np.maximum(.98*qs(Ts,ps)-q[-1],0);H=np.where(land,3e-3,1.2e-3)*V1*(Ts-th[-1]);B=np.maximum(G_/thv[-1]*(H+.61*th[-1]*E),0);ws=np.cbrt(ust**3+.28*B*1000);ex=np.where(H>0,6.5*H/np.maximum(ws,.1),0)
    rb=G_*zc*(thv-(thv[-1]+ex))/(thv[-1]*(u**2+v**2+.01));h0=np.clip(np.where(rb>.25,zc,3000.).min(0),100,3000);e=np.maximum(q[-1]*pl[-1]/(.622+.378*q[-1]),1);L_=np.log(e/611.2);Td=243.5*L_/(17.67-L_)+273.15;zl=np.maximum(125*(T[-1]-Td),0);h=np.where(zl<h0,np.maximum(zl,100),h0)
    return h,h0,zl,q[-1]/qs(T[-1],pl[-1])*100,zc[-1]
from collections import defaultdict
D=defaultdict(list)
for s in ST:
    l=s.lower();b=S+f'r5b2/lb_{l}.npz';b=b if os.path.exists(b) else S+f'r5b/lb_{l}.npz';LB=np.load(b);gx,gy=LB['lon'].astype(float),LB['lat'].astype(float);X,Y=np.meshgrid(gx,gy,indexing='ij');land=LB['land'].astype(bool);t0=P(str(LB['t0']));R0=score_f('base')[s]['rows']
    F={k:LB[k][::18].astype(float) for k in('T','q','u','v','ps','sst','tl')}
    for r in R0:
        if not(24<=r['h']<=48) or r['glob'][0] is None: continue
        n=r['h']//6;h,h0,zl,rh,z1=depth(F['T'][n],F['q'][n],F['u'][n],F['v'][n],F['ps'][n],LB['Ak'],LB['Bk'],np.where(land,F['tl'][n],np.where(F['sst'][n]>200,F['sst'][n],301.)),land)
        d=km(Y,X,r['glob']);hr=(t0+dt.timedelta(hours=r['h'])).hour;sea=~land
        for nm,m in(('core <100 km',sea&(d<100)),('100-200 km',sea&(d>=100)&(d<200)),('200-400 km',sea&(d>=200)&(d<400)),('trade sea >800 km',sea&(d>800)&(X>75)&(X<92)&(Y>5)&(Y<20)),(f'TN land {(hr+5.5)%24:.1f} IST',land&(X>76.5)&(X<80.3)&(Y>8.2)&(Y<13.4)&(d>400))):
            if m.any(): D[nm]+=list(zip(h[m],h0[m],zl[m],rh[m],z1[m],np.hypot(F['u'][n][-1],F['v'][n][-1])[m]))
print('T170 columns 24-48 h, 5 storms: median [10-90 %] of depth used | depth without cap | cloud base | RH lowest layer | lowest level m | wind')
for k in sorted(D):
    a=np.array(D[k]);q=lambda i:'%5.0f [%.0f-%.0f]'%(np.median(a[:,i]),*np.percentile(a[:,i],[10,90]));print(f'{k:20s} n{len(a):4d}',*(q(i) for i in(0,1,2,3)),'%.0f'%np.median(a[:,4]),q(5),'capped %.0f %%'%(100*(a[:,0]<a[:,1]-1).mean()),'<=200 m %.0f %%'%(100*(a[:,0]<=200).mean()))
# ERA5 0.25 at start (lowest valid pressure level)
Z=np.load(S+'hric_fields.npz');v3=list(Z['v3']);v2=list(Z['v2'])
for i,t in enumerate(Z['times']):
    s=next(s for s in ST if str(np.load((lambda l:S+f'r5b2/lb_{l}.npz' if os.path.exists(S+f'r5b2/lb_{l}.npz') else S+f'r5b/lb_{l}.npz')(s.lower()))['t0'])==t);p=[q for q in IB[s.upper()]['pts'] if q[0]==t][0]
    LO,LA=np.meshgrid(Z['lons'],Z['lats']);sp=Z['f2'][i][v2.index('surface_pressure')];ls=Z['f2'][i][v2.index('land_sea_mask')];lv=np.asarray(Z['levs'],float)*100;k=np.clip((lv[:,None,None]<sp-500).sum(0)-1,0,len(lv)-1);T=np.take_along_axis(Z['f3'][i][v3.index('temperature')],k[None],0)[0];q=np.take_along_axis(Z['f3'][i][v3.index('specific_humidity')],k[None],0)[0]
    d=km(LA,LO,(p[1],p[2]));m=(d<100)&(ls<.5);m2=(d>300)&(d<600)&(ls<.5);rh=q/qs(T,lv[k])*100;print('ERA5 start',s,'RH lowest level (~50-250 m up) core %.0f, 300-600 km %.0f'%(np.median(rh[m]),np.median(rh[m2])))
