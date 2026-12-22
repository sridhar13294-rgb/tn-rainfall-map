"""Dry vortex-motion tests of r3d.py (package dyncore, registered 22 Dec). usage: R3D_X64=0 t_drift.py CASE [hours]"""
import sys,os,json,math,time,numpy as np
H=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..');sys.path[:0]=[H,os.path.dirname(os.path.abspath(__file__))]
import jax,jax.numpy as jnp,r3d,bve_ref as B
case=sys.argv[1];hours=float(sys.argv[2]) if len(sys.argv)>2 else 36;OM=7.292e-5;RE=6.371e6
C=dict(n=200,dx=20e3,nz=5,dt=80.,ns=4,lat=15.,beta=1,ug=0.,vg=0.,map=0,damp=0,prof='fe',baro=1,nct=0)
C.update({'d1e':dict(beta=0,ug=-5.),'d1sw':dict(beta=0,ug=3.5355,vg=3.5355),'d2':{},'d3':dict(map=1),'d4':dict(damp=1),'d2f':dict(beta=0),
 'd5vi1':dict(prof='vi1',baro=0,n=180,dx=12.5e3,nz=8,dt=50.,lat=9.),'d5broad':dict(prof='broad',baro=0,n=180,dx=12.5e3,nz=8,dt=50.,lat=9.),'d5vi1d':dict(prof='vi1',baro=1,n=180,dx=12.5e3,nz=8,dt=50.,lat=9.)}[case])
n,dx,nz,dt=C['n'],C['dx'],C['nz'],C['dt'];hs=np.zeros((n,n));L=n*dx
zf=np.arange(0.,30001.,10.);Tf=np.maximum(300-.0065*zf,200.);pf=r3d.profile_p(zf,T=Tf)
gr=r3d.make_grid(n,n,nz,dx,dx,hs,zf,pf,20000. if nz<20 else None);gr=r3d.set_damping(gr,5000.)
x=(np.arange(n)+.5)*dx-L/2;beta=2*OM*math.cos(math.radians(C['lat']))/RE;f0=2*OM*math.sin(math.radians(C['lat']))
if C['map']:
    lat0=C['lat'];  # south-west corner so that the domain centre row is at C['lat']
    s=lat0-math.degrees(L/2/RE)
    for _ in range(30): mp=r3d.mercator(80.,s,n,n,dx);c=.5*(mp['lat'][n//2-1]+mp['lat'][n//2]);s-=c-lat0
    gr=r3d.set_map(gr,mp);f=2*OM*np.sin(np.radians(np.broadcast_to(mp['lat'],(n,n))));m=mp['m'];mv=mp['m_v']
else: f=np.broadcast_to(f0+C['beta']*beta*x,(n,n));m=mv=np.ones((n,n))
gr['f']=np.array(f)
if C['damp']: gr.update(smag=.25,smag_dt=dt,wdamp=True,wdamp_dt=dt)
if C['nct']: gr['nct']=2*OM*math.cos(math.radians(C['lat']))
P={'fe':lambda r:B.vt(r,35.,100e3,.96),'vi1':lambda r:11.*np.sqrt((50e3/np.maximum(r,1.))**1.5*np.exp(1-(50e3/np.maximum(r,1.))**1.5))*np.clip((600e3-r)/200e3,0,1),
 'broad':lambda r:11.*(r/150e3)*np.exp((1-(r/150e3)**.9)/.9)}[C['prof']]
st=r3d.init_state(gr,zf,Tf,pf)
# vortex: wind at level = w(p) V(r); gradient-balanced heights and masses solved per column on a radial table
pb=gr['pt']+gr['eta_m']*(1e5-gr['pt']);w=np.ones(nz) if C['baro'] else np.clip((pb-3e4)/5.5e4,0,1)
rr=np.linspace(0,L*.75,3001);V=P(rr)
if C['map']: # physical distance for the vortex shape: local isotropic map factor at the centre row = 1
    pass
def prof_phi(wk): g=(wk*V)**2/np.maximum(rr,1.)+f0*wk*V;q=np.r_[0,np.cumsum(.5*(g[1:]+g[:-1])*np.diff(rr))];return q-q[-1]
X,Y=np.meshgrid(x,x,indexing='ij');r=np.hypot(X,Y)
pwf=gr['pt']+gr['eta_w']*(1e5-gr['pt']);wf=lambda p:np.ones_like(p) if C['baro'] else np.clip((p-3e4)/5.5e4,0,1)
# heights of pressure surfaces: phi(p) = phi_env(p) + phi'(r,p); find p_s where phi = 0, then level heights
lp=np.log(pf);prr={}
ph0=9.81*zf
wz=wf(pf);tab=np.stack([prof_phi(a) for a in np.linspace(0,1,21)])                         # [21, r]
def phip(p,ir): a=np.clip(wf(p)*20,0,19.999);i=a.astype(int);return (1-(a-i))*tab[i,ir]+(a-i)*tab[i+1,ir]
Rt=np.linspace(0,rr[-1],601);it=np.searchsorted(rr,Rt).clip(0,3000);mu=np.zeros(601);ze=np.zeros((601,nz+1))
for k,ir in enumerate(it):
    hh=ph0+phip(pf,ir);ps=np.exp(np.interp(0.,hh,lp)) if hh[0]<0 else pf[0]*np.exp((hh[0])/(287*300.))
    if hh[0]<0: pass
    mu[k]=ps-gr['pt'];pe=gr['eta_w']*mu[k]+gr['pt'] if False else gr['Bw']*mu[k]+(gr['eta_w']-gr['Bw'])*(1e5-gr['pt'])+gr['pt'];ze[k]=np.interp(np.log(pe),lp[::-1],hh[::-1]);ze[k,0]=0.
m2=np.interp(r.ravel(),Rt,mu).reshape(n,n);ph=np.stack([np.interp(r.ravel(),Rt,ze[:,k]).reshape(n,n) for k in range(nz+1)],-1)
M=gr['c1']*m2[...,None]+gr['c2'];al=(ph[...,1:]-ph[...,:-1])/(M*gr['dn']);phm=r3d.ph_m(m2,gr,np);th=(phm/1e5)**(1/r3d.GAM)*1e5*al/287.
pl=np.exp(.5*(np.log(gr['Bw'][1:]*m2.mean()+(gr['eta_w']-gr['Bw'])[1:]*(1e5-gr['pt'])+gr['pt'])+np.log(gr['Bw'][:-1]*m2.mean()+(gr['eta_w']-gr['Bw'])[:-1]*(1e5-gr['pt'])+gr['pt'])));wl=wf(pl)
def wind(xs,ys,c): XX,YY=np.meshgrid(xs,ys,indexing='ij');R=np.hypot(XX,YY)+1.;v=P(R);return ((-v*YY/R) if c=='u' else (v*XX/R))[...,None]*wl
Mu=gr['c1']*(.5*(m2+np.roll(m2,-1,0)))[...,None]+gr['c2'];Mv=gr['c1']*(.5*(m2+np.roll(m2,-1,1)))[...,None]+gr['c2']
U=Mu*(wind(x+dx/2,x,'u')+C['ug'])/m[...,None];Vv=Mv*(wind(x,x+dx/2,'v')+C['vg'])/mv[...,None]
T=jnp.float32 if not r3d.X64 else jnp.float64
s=dict(mu=jnp.asarray(m2-gr['mub'],T),U=jnp.asarray(U,T),V=jnp.asarray(Vv,T),W=jnp.zeros((n,n,nz+1),T),Th=jnp.asarray(M*th,T),phi=jnp.asarray(ph-gr['phib'],T))
if C['ug'] or C['vg']:                                          # geostrophic body force: du/dt = f v - f vg ; dv/dt = -f u + f ug
    s['phys']=dict(Th=jnp.zeros_like(s['Th']),U=jnp.asarray(-Mu*f[...,None]*C['vg'],T),V=jnp.asarray(Mv*f[...,None]*C['ug'],T))
# background lapse field: the core's default fit (width 0.08 in ln p) is singular for the thick layers used here -> 3-point form
_d=r3d.diag(s,gr);_pe=np.asarray(gr['Bw']*m2[...,None]+(gr['eta_w']-gr['Bw'])*(1e5-gr['pt'])+gr['pt']);s['sl']=jnp.asarray(r3d.layer_slope_nb(r3d.t_eff(_d),jnp.asarray(_pe[...,:-1]),jnp.log(jnp.asarray(_pe[...,:-1]/_pe[...,1:]))),T)
tr=[]
def cen(h,s):
    d=r3d.diag(s,gr);k=int(np.argmin(abs(pl-85000)));u=np.asarray(d['u'][...,k],float)-C['ug'];v=np.asarray(d['v'][...,k],float)-C['vg'];u=.5*(u+np.roll(u,1,0));v=.5*(v+np.roll(v,1,1))
    F=np.fft.fft2;q=2*np.pi*np.fft.fftfreq(n,dx);K,Q=np.meshgrid(q,q,indexing='ij');z=1j*K*F(v)-1j*Q*F(u);K2=K**2+Q**2;K2[0,0]=1;S=np.fft.ifft2(-z/K2).real   # stream function minimum = the centre used by the reference
    i,j=np.unravel_index(S.argmin(),S.shape);c=lambda a,b,e:.5*(a-e)/(a-2*b+e);mu_=np.asarray(s['mu'],float)
    tr.append((x[i]+dx*c(S[i-1,j],S[i,j],S[(i+1)%n,j]),x[j]+dx*c(S[i,j-1],S[i,j],S[i,(j+1)%n]),float(np.hypot(u,v).max()),float(mu_.min()/100)))
    if len(tr)%6==1: print('h %.0f x %.0f y %.0f km vmax %.1f mu min %.2f hPa'%(h/3600,tr[-1][0]/1e3,tr[-1][1]/1e3,*tr[-1][2:]),round(time.time()-t0),'s',flush=True)
t0=time.time();cen(0,s);every=int(round(3600/dt));s=r3d.run(gr,s,dt,C['ns'],hours*3600,every=every,cb=cen)
a=np.array(tr);a[:,0]=np.unwrap(a[:,0],period=L);a[:,1]=np.unwrap(a[:,1],period=L);e=len(a)-1
o={}
for h0 in(12,24):
    if e>h0: v=(a[e,:2]-a[h0,:2])/((e-h0)*3600);o[f'{h0}-{e}h']=dict(u=round(v[0],3),v=round(v[1],3),speed=round(float(np.hypot(*v)),3),dir=round(float(np.degrees(np.arctan2(v[0],v[1]))%360),1))
if C['ug'] or C['vg']:
    g=np.array([C['ug'],C['vg']]);G=np.hypot(*g);v=np.array([o['12-%dh'%e]['u'],o['12-%dh'%e]['v']]);o['along %']=round(100*float(v@g)/G**2,2);o['cross m/s']=round(float((v[0]*g[1]-v[1]*g[0])/G),3)
elif C['beta'] and e>12:
    be=beta;ref=B.drift(P,L=L,n=n,beta=be,hours=e);o['reference BVE 12-']=[round(float(q),2) for q in(*B.sd(ref,12,e)[0],*B.sd(ref,12,e)[1:])];o['ref 24-']=[round(float(q),2) for q in(*B.sd(ref,24,e)[0],*B.sd(ref,24,e)[1:])] if e>24 else None;o['ref vmax end']=round(float(ref[-1,2]),1)
o.update(case=case,vmax=[round(a[0,2],1),round(a[-1,2],1)],mu_min=[round(a[0,3],2),round(a[-1,3],2)],sec=round(time.time()-t0));print(json.dumps(o));json.dump(dict(o,track=a.tolist(),cfg=C),open(f'_tmp/drift_{case}.json','w'))
