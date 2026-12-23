import sys,numpy as np;sys.path.insert(0,'scripts/regional')
import r3d,r5_link as L,jax.numpy as jnp
gr,mp,LON,LAT,_=L.domain('/tmp/claude-0/s5/sa1/reg_oro_etopo.npz')
for st in('michaung','nivar'):
    z=np.load(f'/tmp/claude-0/s5/r5b/lb_{st}.npz');LB={k:(z[k][:1] if z[k].ndim>=3 else z[k]) for k in z.files};s,_=L.to_regional(L.lbc_columns(LB,0),gr,LAT,LON,latv=mp['latv']);s0=s;s=r3d.refresh_slope(s,gr);sf=r3d.refresh_slope(s0,dict(gr,sl_fix=True));a,b=np.asarray(s['sl'],float),np.asarray(sf['sl'],float);print(st,'layers changed by sl_fix:',[k for k in range(75) if not np.array_equal(a[...,k,:],b[...,k,:])]);s=sf if len(sys.argv)>1 else s;sl=np.asarray(s['sl'],float)
    pe=gr['Bw']*(np.asarray(s['mu'],float)+gr['mub'])[...,None]+(gr['eta_w']-gr['Bw'])*(1e5-gr['pt'])+gr['pt'];D=np.log(pe[...,:-1]/pe[...,1:]);um=np.log(pe[...,:-1]*D/(pe[...,:-1]-pe[...,1:]));h=um-.5*D
    s_,q=sl[...,0],sl[...,1];dp=287*(s_*um*(um-D)/2+q*(h**3+D**3/8)/6-q*um*D**2/24)
    ref=np.asarray(r3d.layer_slope_nb(r3d.t_eff(r3d.diag(s,gr)),jnp.asarray(pe[...,:-1]),jnp.asarray(D)),float)
    dr=287*(ref[...,0]*um*(um-D)/2+ref[...,1]*(h**3+D**3/8)/6-ref[...,1]*um*D**2/24)
    for k in(74,73):
        g=np.abs(np.diff(dp[...,k],axis=0))/9000.;print(st,'level',k,'p %.0f'%pe[0,0,k],'finite',np.isfinite(sl[...,k,:]).all(),'slope %.1f..%.1f'%(s_[...,k].min(),s_[...,k].max()),'curv %.0f..%.0f'%(q[...,k].min(),q[...,k].max()),'| 3-pt slope %.1f..%.1f'%(ref[...,k,0].min(),ref[...,k,0].max()),'| phi corr max %.2f (3-pt %.2f) m2/s2, |d/dx| rms %.1e max %.1e m/s2'%(abs(dp[...,k]).max(),abs(dr[...,k]).max(),(g**2).mean()**.5,g.max()))
