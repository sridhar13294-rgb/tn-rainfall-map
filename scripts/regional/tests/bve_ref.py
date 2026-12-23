"""independent reference: nondivergent barotropic vorticity equation on a beta plane, pseudo-spectral, RK4, 2/3 dealiasing"""
import numpy as np,sys
def vt(r,vm,rm,b): x=r/rm;return vm*x*np.exp((1-x**b)/b)
def drift(prof,L=4000e3,n=400,beta=2.15e-11,hours=48,U=(0,0),dt=300.,nu4=0.):
    d=L/n;x=(np.arange(n)+.5)*d-L/2;X,Y=np.meshgrid(x,x,indexing='ij');r=np.hypot(X,Y)+1e-9;v=prof(r);u,w=-v*Y/r,v*X/r
    k=2*np.pi*np.fft.fftfreq(n,d);K,M=np.meshgrid(k,k,indexing='ij');K2=K**2+M**2;K2i=np.where(K2>0,1/np.where(K2>0,K2,1),0);D=(abs(K)<k.max()*2/3)&(abs(M)<k.max()*2/3)
    F=np.fft.fft2;G=lambda a:np.fft.ifft2(a).real;z=(1j*K*F(w)-1j*M*F(u))*D
    def rhs(z):
        p=-z*K2i;u=G(-1j*M*p)+U[0];v=G(1j*K*p)+U[1];return -(1j*K*F(u*G(z))+1j*M*F(v*G(z)))*D-beta*F(v-U[1])*D-nu4*K2**2*z
    tr=[]
    N=int(hours*3600/dt)
    for i in range(N+1):
        if i%int(3600/dt)==0:
            p=-z*K2i;s=G(p)
            q=np.fft.irfft2 if 0 else None
            i0,j0=np.unravel_index(s.argmin(),s.shape);c=lambda a,b_,e:.5*(a-e)/(a-2*b_+e)
            tr.append((x[i0]+d*c(s[i0-1,j0],s[i0,j0],s[(i0+1)%n,j0]),x[j0]+d*c(s[i0,j0-1],s[i0,j0],s[i0,(j0+1)%n]),abs(np.hypot(G(-1j*M*p),G(1j*K*p))).max()))
        k1=rhs(z);k2=rhs(z+dt/2*k1);k3=rhs(z+dt/2*k2);k4=rhs(z+dt*k3);z=z+dt/6*(k1+2*k2+2*k3+k4)
    return np.array(tr)
def sd(tr,a,b):
    dx=(tr[b]-tr[a])[:2]/((b-a)*3600);return dx,np.hypot(*dx),np.degrees(np.arctan2(dx[0],dx[1]))%360
if __name__=='__main__':
    for nm,p,be in(('CW vm40 rm100 b1 20N',lambda r:vt(r,40,100e3,1.),2*7.292e-5*np.cos(np.radians(20))/6.371e6),('FE-like vm35 rm100 b0.96 15N',lambda r:vt(r,35,100e3,.96),2*7.292e-5*np.cos(np.radians(15))/6.371e6)):
        for n in(200,300):
            t=drift(p,n=n,beta=be);print(nm,n,'12-48h (%.2f,%.2f) speed %.2f dir %.0f'%(*sd(t,12,48)[0],*sd(t,12,48)[1:]),'24-48 speed %.2f dir %.0f'%sd(t,24,48)[1:],'vmax 0/48',t[0,2].round(1),t[-1,2].round(1),flush=True)
