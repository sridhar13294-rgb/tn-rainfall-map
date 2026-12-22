import sys,os,json,math,numpy as np
sys.path.insert(0,'/tmp/claude-0/disp/scripts/regional');os.chdir('/tmp/claude-0/s5')
import r5_link as L,vi1,vi2
IB={x['name']:x for x in json.load(open('/tmp/claude-0/disp/data/cyclone/ibtracs_bob.json'))}
gr,mp,LON,LAT,_=L.domain('sa1/reg_oro_etopo.npz');LAT,LON=np.asarray(LAT),np.asarray(LON)
for s in sys.argv[1:]:
    b=f'r5b2/lb_{s}.npz';b=b if os.path.exists(b) else f'r5b/lb_{s}.npz';z=np.load(b);LB={k:z[k][:1] if z[k].ndim>=3 else z[k] for k in z.files if k!='q' or 1}
    p=[q for q in IB[s.upper()]['pts'] if q[0]==str(LB['t0'])][0];C0=L.lbc_columns(LB,0);C,inf=vi2.relocate(C0,p[1],p[2]);H=L._hinterp(C,LAT,LON)
    A,B=C['Ak'][:,None,None],C['Bk'][:,None,None];pb=A+B*H['ps'];pc=.5*(pb[1:]+pb[:-1]);cx=vi2.core(LAT,LON,H,pc,p[1],p[2],p[3]*.5144,50.)
    k=int(np.argmin(abs(cx['pk']-85000)));rr=cx['rr']*1e3;d=cx['d'];x=(LON-p[2])*math.cos(math.radians(p[1]));y=LAT-p[1];r=np.maximum(np.hypot(x,y),1e-6)
    out=[]
    for kk in range(len(cx['pk'])):
        if cx['dV'][kk].max()<=0: continue
        vt=(H['v'][kk]*x-H['u'][kk]*y)/r;e=np.arange(0,213,12.);rc=.5*(e[1:]+e[:-1]);o=np.maximum(np.interp(cx['rr'],np.r_[0,rc],np.r_[0,[vt[(d>=a)&(d<c)].mean() for a,c in zip(e[:-1],e[1:])]]),0)
        f=2*7.292e-5*math.sin(math.radians(p[1]));V=o+cx['dV'][kk];g=np.zeros_like(rr);g[1:]=(V[1:]**2-o[1:]**2)/rr[1:]+f*(V[1:]-o[1:])
        h=rr[1]-rr[0];ph=-(g[::-1].cumsum()[::-1]-.5*g-.5*g[-1])*h;out.append(abs(ph-cx['dphi'][kk]).max()/abs(ph).max())
    phi=cx['dphi'][:,0];lp=np.log(cx['pk']);dT=-np.gradient(phi)/np.gradient(lp)/287.04;re=np.zeros_like(phi)
    for q in range(len(phi)-2,-1,-1):pass
    re=phi[0]-np.r_[0,np.cumsum(.5*(dT[1:]+dT[:-1])*287.04*np.diff(lp))]
    T,ps=vi2.core_mass(cx,H['T'],H['q'],H['ps'],pc)
    print(s,'balance resid max',f'{max(out):.1e}','hydrostatic resid / peak %.3f'%(abs(re-phi).max()/abs(phi).max()),'| centre dphi850 %.1f low %.1f, dps centre %.2f hPa, dT max %.2f min %.2f K, dVmax low %.1f'%(phi[k],phi[-1],(ps-H['ps']).min()/100,dT.max(),dT.min(),cx['dV'][-1].max()))
    # f mismatch and boundary mismatch
    fa=math.sin(math.radians(inf['lat_a']))/math.sin(math.radians(p[1]))
    H0=L._hinterp(C0,LAT,LON);edge=np.ones(LAT.shape,bool);edge[8:-8,8:-8]=False
    print('   f(analysis)/f(target) %.2f; in the 8-cell boundary zone: max |du| %.1f m/s at lowest level, max |dps| %.1f hPa'%(fa,np.hypot(H['u'][-1]-H0['u'][-1],H['v'][-1]-H0['v'][-1])[edge].max(),abs(H['ps']-H0['ps'])[edge].max()/100))
    # storm balance as delivered: azimuthal-mean check at 850 hPa-ish after core
    zs=H['zs']
