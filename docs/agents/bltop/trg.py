# the document's shallow test parcel (6.18-6.20, 6.10) on the BOMEX reference profile itself, 5-m steps; own code
import numpy as np
G,CP,LV,RD=9.80616,1004.6,2.5e6,287.04
z=np.arange(10.,3000,5.);th=np.interp(z,[0,520,1480,2000,3000],[298.7,298.7,302.4,308.2,311.85]);q=np.interp(z,[0,520,1480,2000,3000],[17,16.3,10.7,4.2,3])/1e3
def P(z): return 1015e2*(1-.0065*z/300.)**(G/(RD*.0065))
p=P(z);pi=(p/1e5)**(RD/CP);T=th*pi
qs=lambda T,p:(lambda e:.622*e/(p-.378*e))(611.2*np.exp(17.67*(T-273.15)/(T-29.65)))
def go(z1,th=th,q=q,H=8e-3,E=5.2e-5,us=.28,c=.8,f=3.,bc=1.949,wfix=None,mom=1.):
    i0=int(np.argmin(abs(z-z1)));B=G/300*(H+.61*th[0]*E);w=np.cbrt(1.2*us**3+1.5*.4*z[i0]*B)
    dT=np.clip(1.5*H/w,.2,1);dq=np.clip(1.5*E/w,1e-4,5e-4);h=CP*T[i0]+G*z[i0]+LV*q[i0]+CP*dT+LV*dq;qt=q[i0]+dq;K=.5*w*w;out=None
    for i in range(i0+1,len(z)):
        e=c/z[i]+3e-4;a=1-np.exp(-e*5);h+=a*(CP*T[i]+G*z[i]+LV*q[i]-h);qt+=a*(q[i]-qt);Td=(h-G*z[i]-LV*qt)/CP;Tu=Td;ql=0
        if qt>qs(Td,p[i]):
            Tu=T[i]
            for _ in range(8):
                s=qs(Tu,p[i]);Tu-=(CP*Tu+G*z[i]+LV*s-h)/(CP+LV*s*17.67*243.5/(Tu-29.65)**2)
            ql=qt-qs(Tu,p[i])
        b=(Tu*(1+.61*(qt-ql)-ql)-T[i]*(1+.61*q[i]))/T[i];K=(K+5*G*b/f)/(1+5*e*2*bc)
        if K<=0: return dict(w0=round(float(w),2),dT=round(float(dT),2),dq=round(float(dq)*1e3,2),stops=float(z[i]),b_mK=round(float(b*T[i]*1e3),1))
        if ql>0: return dict(w0=round(float(w),2),dT=round(float(dT),2),dq=round(float(dq)*1e3,2),CLOUD_BASE=float(z[i]),w=round(float(np.sqrt(2*K)),2),b_mK=round(float(b*T[i]*1e3),1))
for n,k in {'document, start 10 m':dict(z1=10),'start 30 m (9 km layers)':dict(z1=30),'start 85 m (80 km layers)':dict(z1=85),'0.4/z':dict(z1=30,c=.4),'0.2/z':dict(z1=30,c=.2),'f(1+g)=1, no extra drag':dict(z1=30,f=1.,bc=1.),'no surface-layer dilution (2e-3 const)':dict(z1=30,c=0)}.items(): print(n,go(**k))
