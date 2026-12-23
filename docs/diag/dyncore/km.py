import numpy as np,sys,math
sys.path.insert(0,'scripts/regional');import sc3_score as S
R='/tmp/claude-0/s5/'
for nm,f,h in(('CMB-A* Nivar',R+'cmba/cmba_nivar_rain.npz',48),('CMB-A* Fengal',R+'cmba2/cmba2_fengal_rain.npz',66),('CMB-A* Mandous',R+'cmba2/cmba2_mandous_rain.npz',42),('VI-1 Fengal',R+'vi1g/vi1_fengal_rain.npz',66)):
    z=np.load(f);p=z[f'mslp_{h:03d}'];pp=p.copy();pp[:12]=pp[-12:]=2e3;pp[:,:12]=pp[:,-12:]=2e3;i,j=np.unravel_index(pp.argmin(),p.shape);la,lo=z['lat'],z['lon']
    k='850' if f'u850_{h:03d}' in z.files else '1';u,v=z[f'u{k}_{h:03d}'].astype(float),z[f'v{k}_{h:03d}'].astype(float);dx=9000.
    gx=lambda a:np.gradient(a,dx,axis=0);gy=lambda a:np.gradient(a,dx,axis=1);D=np.hypot(gx(u)-gy(v),gy(u)+gx(v));K=np.minimum((.25*dx)**2*D,.1*dx*dx/36)
    L=lambda a:(np.roll(a,1,0)+np.roll(a,-1,0)+np.roll(a,1,1)+np.roll(a,-1,1)-4*a)/dx**2
    X=(lo-lo[i,j])*np.cos(np.radians(la[i,j]));Y=la-la[i,j];r=np.hypot(X,Y)*111.2+1e-6;vt=(v*X-u*Y)/(r/111.2)
    a=(K*L(v)*X-K*L(u)*Y)/(r/111.2)                                        # code's form, tangential part
    fx=lambda a_:(.5*(K+np.roll(K,-1,0))*(np.roll(a_,-1,0)-a_));fy=lambda a_:(.5*(K+np.roll(K,-1,1))*(np.roll(a_,-1,1)-a_));C=lambda a_:((fx(a_)-np.roll(fx(a_),1,0))+(fy(a_)-np.roll(fy(a_),1,1)))/dx**2
    b=(C(v)*X-C(u)*Y)/(r/111.2)
    e=np.arange(0,310,15);m=[(r>=q)&(r<q+15) for q in e[:-1]];V=np.array([vt[q].mean() for q in m]);n=int(V.argmax());ang=lambda t:sum((t[q]*r[q]).sum() for q in m[:14])
    print(nm,h,'h, min p %.0f, level %s: RMW ~%d km Vt %.0f m/s; K at RMW %.0f m2/s; drag time at RMW: code %.0f h, flux form %.0f h; tendency at RMW code %.1f / flux %.1f m/s per day; torque inside 210 km code %.2e flux %.2e'%(p[i,j],k,e[n]+7,V[n],K[m[n]].mean(),-V[n]/a[m[n]].mean()/3600,-V[n]/b[m[n]].mean()/3600,a[m[n]].mean()*86400,b[m[n]].mean()*86400,ang(a),ang(b)))
