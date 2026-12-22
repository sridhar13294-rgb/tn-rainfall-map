"""axisymmetric TC boundary layer over a FIXED pressure field (Kepert-type), reviewer's own. cap vs uncapped mixing depth"""
exec(open('/tmp/claude-0/wt/rain/_tmp/col.py').read().split("if __name__")[0])
def trv(a,b,c,d):
    n=d.shape[1];c_=np.zeros_like(d);d_=np.zeros_like(d);c_[:,0]=c[:,0]/b[:,0];d_[:,0]=d[:,0]/b[:,0]
    for i in range(1,n):
        m=b[:,i]-a[:,i]*c_[:,i-1];c_[:,i]=c[:,i]/m;d_[:,i]=(d[:,i]-a[:,i]*d_[:,i-1])/m
    for i in range(n-2,-1,-1):d_[:,i]-=c_[:,i]*d_[:,i+1]
    return d_
def axi(Vm,rm,rhc,rho_,cap,free='ours',dr=3e3,hrs=18,dt=8.,f=3e-5,lh=1000.,Bh=1.3):
    r=(np.arange(int(500e3/dr))+.5)*dr;zi=np.r_[0,np.cumsum(np.minimum(60*1.1**np.arange(40),300))];zi=zi[zi<=3600];z=.5*(zi[1:]+zi[:-1]);dz=np.diff(zi);nr,nz=len(r),len(z)
    x=(rm/r)**Bh;Vg=(Vm*np.sqrt(x*np.exp(1-x)))[:,None]*(1-z/18000.);R=r[:,None];rh=np.where(r<1.5*rm,rhc,np.interp(r,[1.5*rm,4*rm],[rhc,rho_]))
    PP=[prof(z,q) for q in rh];thv=np.stack([p['thv'] for p in PP]);N2m=np.stack([p['N2m'] for p in PP]);zl=np.array([p['zl'] for p in PP]);q1=np.array([p['q1'] for p in PP]);T1=PP[0]['T1'];qs=.98*qsat(301.65,98000.)
    rho=1.12*np.exp(-z/9000.);u=np.zeros((nr,nz));v=Vg.copy();zh=zi[1:-1];l2=1/(1/75.**2+1/(KA*zh)**2);N2=G*np.diff(thv,axis=1)/(thv[:,:-1]*np.diff(z))
    pgf=Vg**2/R+f*Vg
    def ddr(a,c):          # 3rd-order upwind in the interior, 1st at the ends; symmetry handled by ghost (odd fields)
        A=np.concatenate([-a[1::-1],a,a[-1:],a[-1:]],0);d=dr;i=np.arange(nr)+2
        m=(2*A[i+1]+3*A[i]-6*A[i-1]+A[i-2])/(6*d);p=(-A[np.minimum(i+2,nr+3)]+6*A[i+1]-3*A[i]-2*A[i-1])/(6*d);return np.where(c>0,m,p)
    def ddz(a,w):
        lo=np.concatenate([np.zeros((nr,1)),np.diff(a,axis=1)/np.diff(z)],1);hi=np.concatenate([np.diff(a,axis=1)/np.diff(z),np.zeros((nr,1))],1);return np.where(w>0,lo,hi)
    for it in range(int(hrs*3600/dt)):
        U1=np.hypot(u[:,0],v[:,0])+.1;cd=cdz(U1,z[0]);ust=np.sqrt(cd)*U1;E=1.2e-3*U1*(qs-q1);H=1.2e-3*U1*(301.65-T1-G/CP*z[0]);B=np.maximum(G/300*(H+183*E),0)
        ex=6.5*B*300/G*.6/np.maximum(np.cbrt(ust**3+.28*B*1000),.1);rb=G*z*(thv-(thv[:,:1]+ex[:,None]))/(thv[:,:1]*(u**2+v**2+.01));ab=rb>.25;h=np.where(ab.any(1),z[ab.argmax(1)],3000.);h=np.clip(h,100,3000)
        if cap:h=np.where(zl<h,np.maximum(zl,100. if cap is True else cap),h)
        ws=np.cbrt(ust**3+.06*KA*B*1000);Kb=KA*ws[:,None]*zh*(1-np.clip(zh/h[:,None],0,1))**2;S=np.hypot(np.diff(u,axis=1),np.diff(v,axis=1))/np.diff(z)
        if free=='ours':ri=np.maximum(N2/np.maximum(S**2,1e-6),0);Kf=900*S/(1+10*ri)**2
        elif free=='ltg':ri=np.maximum(N2/np.maximum(S**2,1e-6),0);lf=1/(1/(KA*zh)+1/30.);Kf=lf**2*S/(1+10*ri/np.sqrt(1+ri))
        elif free=='ltg75':ri=np.maximum(N2/np.maximum(S**2,1e-6),0);lf=1/(1/(KA*zh)+1/75.);Kf=lf**2*S/(1+10*ri/np.sqrt(1+ri))
        elif free=='bryandry':Kf=l2*np.sqrt(np.maximum(S**2-N2,0))
        else:Kf=l2*np.sqrt(np.maximum(S**2-.5*(N2m[:,1:]+N2m[:,:-1]),0))
        K=np.clip(np.maximum(Kb,Kf),0,500)
        flx=np.cumsum(rho*u*dz,1);w=np.zeros((nr,nz+1));rf=np.concatenate([[0],r+dr/2]);F=np.zeros((nr+1,nz));F[1:-1]=.5*(flx[1:]+flx[:-1]);F[-1]=flx[-1];w[:,1:]=-(rf[1:,None]*F[1:]-rf[:-1,None]*F[:-1])/(R*dr)/rho;wc=.5*(w[:,1:]+w[:,:-1])
        Sh=np.hypot(ddr(u,u)-u/R,ddr(v,u)-v/R);Kx=np.minimum(lh**2*np.abs(Sh),.1*dr*dr/dt)
        lap=lambda a:(np.concatenate([a[1:],a[-1:]])-2*a+np.concatenate([-a[:1],a[:-1]]))/dr**2+(np.concatenate([a[1:],a[-1:]])-np.concatenate([-a[:1],a[:-1]]))/(2*dr*R)-a/R**2
        du=-u*ddr(u,u)-wc*ddz(u,wc)+v**2/R+f*v-pgf+Kx*lap(u);v2=v+dt*(-u*(ddr(v,u)+v/R+f)-wc*ddz(v,wc)+Kx*lap(v));u2=u+dt*(du+0*u)
        # semi-implicit inertial coupling: use the updated v in the centrifugal/Coriolis term
        u2+=dt*((v2**2-v**2)/R+f*(v2-v));c=np.concatenate([np.zeros((nr,1)),dt*K/np.diff(z)],1);d=np.concatenate([dt*K/np.diff(z),np.zeros((nr,1))],1);bb=1+c/dz+d/dz;bb[:,0]+=dt*cd*U1/dz[0]
        u=trv(-c/dz,bb,-d/dz,u2);v=trv(-c/dz,bb,-d/dz,v2);sp=np.clip((z-2600)/900,0,1)*dt/600;v=(v+sp*Vg)/(1+sp);u=u/(1+sp);u[-5:]*=.9
        if not np.isfinite(u).all():return None
    k=np.abs(zi-1000).argmin();wt=w[:,k];i=wt.argmax();o=(r>=rm)&(r<=3*rm);Mi=-(2*np.pi*R*rho*np.minimum(u,0)*dz).sum(1);j=np.unravel_index(v.argmax(),v.shape)
    A=np.pi*(np.arange(1,nr+1)*dr)**2;up=lambda R_:float((np.maximum(wt,0)*2*np.pi*r*dr)[r<R_].sum()/1e9)
    return dict(angle=float(np.degrees(np.arctan2(-u[:,0],v[:,0]))[o].mean()),u_min=float(u.min()),r_w=r[i]/1e3,w_max=float(wt[i]),r_v=r[j[0]]/1e3,z_v=float(z[j[1]]),vmax_ratio=float(v.max()/Vm),v30max=float(v[:,0].max()),M_rm=float(np.interp(rm,r,Mi)/1e9),M_2rm=float(np.interp(2*rm,r,Mi)/1e9),upflux100=up(100e3),upflux40=up(40e3),h_core=float(np.median(h[r<1.5*rm])))
if __name__=='__main__':
    import sys
    for Vm,rm in((40,40e3),(25,60e3)):
        for n,kw in(('uncapped',dict(cap=False)),('CAPPED',dict(cap=True)),('capped+Bryan free K',dict(cap=True,free='bryan'))):
            for dr in(3e3,9e3):
                q=axi(Vm,rm,.95,.82,dr=dr,**kw);print(f'V{Vm} rm{rm/1e3:.0f} dr{dr/1e3:.0f} {n:20s}',{k:round(x,2) for k,x in q.items()} if q else 'BLEW UP',flush=True)
