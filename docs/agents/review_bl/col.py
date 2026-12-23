"""independent TC boundary-layer column (review of package deep). Equations: Bryan et al. 2017 BLM 162, eqs 1, 4, 10, 15, 16."""
import numpy as np
KA=.4;G=9.81;RD=287.;CP=1005.;LV=2.5e6;KAP=RD/CP
def qsat(T,p):e=611.2*np.exp(17.67*(T-273.15)/(T-29.65));return .622*e/(p-.378*e)
def zgrid(dz0=25.,top=4000.,st=1.0):
    z=[0.]
    while z[-1]<top:z.append(z[-1]+dz0);dz0=min(dz0*st,200.)
    return np.array(z)                      # interfaces
def tri(a,b,c,d):
    n=len(d);c_=np.zeros(n);d_=np.zeros(n);c_[0]=c[0]/b[0];d_[0]=d[0]/b[0]
    for i in range(1,n):
        m=b[i]-a[i]*c_[i-1];c_[i]=c[i]/m;d_[i]=(d[i]-a[i]*d_[i-1])/m
    for i in range(n-2,-1,-1):d_[i]-=c_[i]*d_[i+1]
    return d_
def cd10(U):return np.interp(U,[0,5,25,99],[1e-3,1e-3,2.4e-3,2.4e-3])       # Donelan et al. 2004 form as used in Bryan's models
def cdz(U1,z1):
    c=cd10(U1)
    for _ in range(6):
        z0=10*np.exp(-KA/np.sqrt(c));U10=U1*np.log(10/z0)/np.log(max(z1,10.1)/z0);c=cd10(U10)
    return c*(U10/U1)**2
def prof(z,rh,T0=300.,p0=98000.,dry=False):
    """sounding on layer centres z: well-mixed theta, q up to cloud base, then moist adiabat, RH 95% (saturated flag above base)"""
    if dry:
        th=300+5e-3*z;p=p0*np.exp(-G*z/(RD*295.));return dict(thv=th,N2m=np.full(len(z),G/300*5e-3),sat=np.zeros(len(z),bool),q1=0.,T1=300.,p1=p0,zl=9e9)
    q1=rh*qsat(T0-.3,p0);T=np.empty(len(z));p=np.empty(len(z));q=np.empty(len(z));Tk,pk,zk=T0,p0,0.;sat=np.zeros(len(z),bool)
    for k,zz in enumerate(z):
        dz=(zz-zk)/20
        for _ in range(20):
            qs=qsat(Tk,pk);gm=G/CP if q1<qs else G*(1+LV*qs/(RD*Tk))/(CP+LV**2*qs*.622/(RD*Tk**2));pk*=np.exp(-G*dz/(RD*Tk));Tk-=gm*dz
        zk=zz;T[k],p[k]=Tk,pk;sat[k]=q1>=qsat(Tk,pk);q[k]=min(q1,qsat(Tk,pk))
    th=T*(p0/p)**KAP;thv=th*(1+.61*q);N2=np.gradient(np.log(thv),z)*G
    qs=qsat(T,p);gm=G*(1+LV*qs/(RD*T))/(CP+LV**2*qs*.622/(RD*T**2))
    N2m=np.where(sat,G/T*(np.gradient(T,z)+gm)*(1+LV*qs/(RD*T)),N2)           # Durran & Klemp 1982 leading term; ~0 on a moist adiabat
    e=q1*p0/.622;Td=243.5*np.log(e/611.2)/(17.67-np.log(e/611.2))+273.15
    return dict(thv=thv,N2m=np.maximum(N2m,0.),sat=sat,q1=q1,T1=T[0],p1=p[0],zl=125*(T[0]-Td),Tsea=T0+1.65)
def Kmodel(P,z,zi,u,v,ust,B,cap=True,free='ours',h_vh=False):
    """the model's scheme re-coded: h at Rib 0.25 (from the ground, reference = lowest level + excess), cut to cloud base (>=100 m); K = kappa ws z (1-z/h)^2; free-air K"""
    thv=P['thv'];V2=u**2+v**2+1e-2;ex=0. if B<=0 else 6.5*B*300/G/max(np.cbrt(ust**3+.28*B*1000),.1)*.6   # heat part ~60 % of the buoyancy flux
    rb=G*z*(thv-(thv[0]+ex))/(thv[0]*V2);i=np.where(rb>.25)[0];h=np.clip(z[i[0]] if len(i) else 3000.,100,3000);h0=h
    if cap and P['zl']<h:h=max(P['zl'],100.)
    ws=np.cbrt(ust**3+.06*KA*B*1000);zh=zi[1:-1];Kb=KA*ws*zh*(1-np.clip(zh/h,0,1))**2
    S=np.hypot(np.diff(u),np.diff(v))/np.diff(z)
    if free=='ours':
        N2=G*np.diff(thv)/(thv[:-1]*np.diff(z));ri=N2/np.maximum(S**2,1e-6);Kf=900*S*np.where(ri>0,1/(1+10*np.maximum(ri,0))**2,np.sqrt(1-18*np.minimum(ri,0)))
    elif free in('l75','moist'):
        L0=30. if free=='moist' else 1/np.sqrt(1/75.**2+1/(KA*zh)**2);N2=.5*(P['N2m'][1:]+P['N2m'][:-1]) if free=='moist' else G*np.diff(thv)/(thv[:-1]*np.diff(z))
        ri=np.maximum(N2/np.maximum(S**2,1e-6),0);Kf=L0**2*S/(1+10*ri)**2
    else:
        l2=1/(1/75.**2+1/(KA*zh)**2);N2=.5*(P['N2m'][1:]+P['N2m'][:-1]);Kf=l2*np.sqrt(np.maximum(S**2-N2,0))
    return np.clip(np.maximum(Kb,Kf),0,500),h,h0
def run(V=40.,R=40e3,rh=.95,scheme='ours',cap=True,free='ours',dry=False,f=5e-5,n=.8,hrs=12,dt=5.,zi=None,flat=False,wt=1.65):
    zi=zgrid() if zi is None else zi;z=.5*(zi[1:]+zi[:-1]);dz=np.diff(zi);P=prof(z,rh,dry=dry);Vz=V*(np.ones_like(z) if flat else 1-z/18000.);dV=0*z if flat else -n*Vz/R;iR=0. if flat else 1/R
    u,v=0*z,Vz.copy();rho=1.12*np.exp(-z/9000.)
    B=0.;th=P['thv'].copy()
    for it in range(int(hrs*3600/dt)):
        U1=np.hypot(u[0],v[0]);cd=cdz(U1,z[0]);ust=np.sqrt(cd)*U1
        if not dry:
            qs=.98*qsat(P['Tsea'],98000.);E=1.2e-3*U1*(qs-P['q1']);H=1.2e-3*U1*(P['Tsea']-P['T1']-G/CP*z[0]);B=max(G/300*(H+.61*300*E),0)
        if scheme=='bryan':
            zh=zi[1:-1];l2=1/(1/75.**2+1/(KA*zh)**2);S2=(np.diff(u)**2+np.diff(v)**2)/np.diff(z)**2;K=l2*np.sqrt(np.maximum(S2-.5*(P['N2m'][1:]+P['N2m'][:-1]),0));h=h0=np.nan
        else:K,h,h0=Kmodel(P,z,zi,u,v,ust,B,cap,free)
        if dry:                                            # Bryan et al.: theta evolves by the same mixing (start 300 K + 5 K/km, no surface flux)
            c_=np.r_[0,dt*K/np.diff(z)];d_=np.r_[dt*K/np.diff(z),0];th=tri(-c_/dz,1+c_/dz+d_/dz,-d_/dz,th);P=dict(P,thv=th,N2m=np.maximum(np.gradient(th,z)*G/300,0))
        def F(a,b):return a*a*iR+b*Vz*iR-(f*Vz+Vz**2*iR)+f*b, -a*dV-a*Vz*iR-f*a
        a1,b1=F(u,v);a2,b2=F(u+dt*a1,v+dt*b1);u=u+dt/2*(a1+a2);v=v+dt/2*(b1+b2)
        c=np.r_[0,dt*K/np.diff(z)];d=np.r_[dt*K/np.diff(z),0];lo=-c/dz;up=-d/dz;bb=1-lo-up;bb[0]+=dt*cd*U1/dz[0]
        w=np.clip((z-3000)/1000,0,1)*dt/300;u=tri(lo,bb,up,u);v=tri(lo,bb,up,v);u=u/(1+w);v=(v+w*Vz)/(1+w)
    k=u[z<3000].argmin();a=[j for j in range(k,len(z)) if u[j]>.1*u[k]]
    return dict(angle=np.degrees(np.arctan2(-u[0],v[0])),a10=np.degrees(np.arctan2(-u[0],v[0])),dep=z[a[0]] if a else np.nan,umin=u[k],zu=z[k],vmax=v.max()/V,ust=ust,Kq=np.interp(500,zi[1:-1],K),h=h,h0=h0,zl=P['zl'],Mtr=-(rho*u*dz)[z<3000].sum(),U1=np.hypot(u[0],v[0])),(z,u,v,K)
if __name__=='__main__':
    f=lambda n,o:print('%-34s'%n,' '.join(f'{k}={v:.2f}' if abs(v)<10 else f'{k}={v:.0f}' for k,v in o.items() if k!='a10'),flush=True)
    f('VALIDATION Bryan K, dry 5K/km',run(dry=True,scheme='bryan')[0])
    zi=np.r_[0,np.cumsum(np.minimum(60*1.08**np.arange(40),400))];zi=zi[zi<=4300]                # coarse like the 9 km model: lowest level 30 m
    for V in(40.,20.):
        for rh in(.8,.85,.9,.95,.98):
            f(f'V{V:.0f} RH{rh:.2f} capped',run(V=V,rh=rh,zi=zi)[0]);f(f'V{V:.0f} RH{rh:.2f} UNcapped',run(V=V,rh=rh,cap=False,zi=zi)[0])
        for rh in(.9,.95):
            f(f'V{V:.0f} RH{rh:.2f} capped, Bryan free K',run(V=V,rh=rh,free='bryan',zi=zi)[0]);f(f'V{V:.0f} RH{rh:.2f} Bryan K only',run(V=V,rh=rh,scheme='bryan',zi=zi)[0])
