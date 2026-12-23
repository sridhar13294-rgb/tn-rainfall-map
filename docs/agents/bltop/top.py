import sys,io,contextlib;sys.path[:0]=['_tmp']
with contextlib.redirect_stdout(io.StringIO()): import trg as X
import numpy as np
# where does the test parcel stop above cloud base on the BOMEX reference profile? eps 0.8/z + 3e-4, K eq. 6.10; undiluted-ish deep test for comparison
def top(c0,e0,K0=None,load=False,z1=30.):
    z,th,q,p,pi,T=X.z,X.th,X.q,X.p,X.pi,X.T;i0=5;h=1004.6*T[i0]+9.80616*z[i0]+2.5e6*q[i0]+1004.6*.2+2.5e6*2e-4;qt=q[i0]+2e-4;K=K0 or .054;cb=None
    for i in range(i0+1,len(z)):
        e=c0/z[i]+e0;a=1-np.exp(-e*5);h+=a*(1004.6*T[i]+9.80616*z[i]+2.5e6*q[i]-h);qt+=a*(q[i]-qt);Tu=T[i]
        for _ in range(8): s=min(X.qs(Tu,p[i]),qt);Tu-=(1004.6*Tu+9.80616*z[i]+2.5e6*s-h)/(1004.6+(2.5e6*s*17.67*243.5/(Tu-29.65)**2 if s<qt else 0))
        ql=max(qt-X.qs(Tu,p[i]),0);b=(Tu*(1+.61*(qt-ql)-(ql if load else 0))-T[i]*(1+.61*q[i]))/T[i];K=(K+5*9.8*b/3)/(1+5*e*2*1.949)
        if ql>0 and cb is None: cb=i
        if K<=0: break
    return dict(base=None if cb is None else float(z[cb]),top=float(z[i]),depth_hPa=None if cb is None else round(float(p[cb]-p[i])/100))
print('shallow test parcel, K0 1 m/s:',top(.8,3e-4,.5));print('  with condensate load:',top(.8,3e-4,.5,True));print('weak mixing 4e-4 const, no load:',top(0,4e-4,.5),'with load:',top(0,4e-4,.5,True))
