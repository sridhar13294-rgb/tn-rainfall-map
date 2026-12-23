"""adversarial review of ifs_phys2 (package flow80). usage: t_ifs2_review.py IFS2_DIR INPUT_DIR [set]"""
import sys,json,numpy as np
sys.path.insert(0,sys.argv[1]+'/scripts/cyclone/mm');import jax,jax.numpy as jnp,ifs_phys2 as v2
D=sys.argv[2];S=lambda x:np.asarray(x,np.float64);NM='T q p mass zc ps H E ust rho land dt dx dTbl dqbl ubl'.split()
def load(f,sl=slice(None)):
    z=np.load(f'{D}/{f}.npz');d={n:(z[f'i{k}'] if z[f'i{k}'].ndim else float(z[f'i{k}'])) for k,n in enumerate(NM)};d.update(u=z['u'],v=z['v'],qa=z['q_adv'],Ta=z['t_adv']);return {k:(v[...,sl] if isinstance(v,np.ndarray) else v) for k,v in d.items()}
def call(d,**k):
    f=jax.jit(lambda *a:v2.convection(*a[:11],d['dt'],d['dx'],*a[11:16],q_adv=a[16],T_adv=a[17],ke_load=False,adv_in_state=False,**k));return f(*[jnp.asarray(d[n],bool if n=='land' else jnp.float32) for n in NM[:11]+['dTbl','dqbl','ubl','u','v','qa','Ta']])
def z_of(d): # heights rebuilt after T changes (same surface height)
    T,q,m,p=(S(d[k]) for k in('T','q','mass','p'));dz=287.04*T*(1+.608*q)*m*9.80616/(p*9.80616);dz=287.04*T*(1+.608*q)*m/p
    zt=np.cumsum(dz[::-1],0)[::-1];zc=zt-.5*dz;return (zc+ (S(d['zc'])[-1]-zc[-1])).astype(np.float32)
R=load('ifs_in');Y=load('ifs_syn');rng=np.random.default_rng(1);sets={'real':R,'synthetic':Y}
def mk(b,f): d={k:(v.copy() if isinstance(v,np.ndarray) else v) for k,v in b.items()};f(d);d['zc']=z_of(d);return d
qs=lambda d:S(v2.qsat_env(jnp.asarray(d['T']),jnp.asarray(d['p']*np.ones_like(d['T']))))
def warm(d): l=d['p']>85000;d['T'][l]+=4;d['q']=np.where(l,.98*qs(d),d['q']).astype(np.float32)
def core(d): d['q']=np.where(d['p']>12000,.97*qs(d),d['q']).astype(np.float32)
def dry(d): d['q']*=.15
def noise(d): d['T']+=rng.normal(0,1,d['T'].shape).astype(np.float32);d['q']=np.maximum(d['q']+rng.normal(0,1e-3,d['T'].shape),0).astype(np.float32)*(d['p']>20000)+d['q']*(d['p']<=20000)
def high(d): d['p']=d['p']*.75;d['ps']=d['ps']*.75;d['mass']=d['mass']*.75;d['T']-=10;d['q']*=.5
def adv(d): d['qa']*=10;d['Ta']*=10
def calm(d): d['u']*=0;d['v']*=0;d['ubl']*=0
def k3(d): d['dx']=3000.
for n,f in dict(warm=warm,core=core,dry=dry,noise=noise,high=high,adv10=adv,calm=calm,dx3km=k3).items(): sets[n]=mk(R,f)
ok_all={}
for n,d in sets.items():
    if len(sys.argv)>3 and n not in sys.argv[3].split(','):continue
    r=call(d);m=S(d['mass'])*np.ones_like(S(d['T']));c=lambda x:(S(x)*m).sum(0);dt=d['dt'];fin=all(np.isfinite(S(r[k])).all() for k in('dT','dq','du','dv','P_sfc'))
    W=np.abs(c(r['dq'])+S(r['P_sfc']));En=np.abs(1004.6*c(r['dT'])+2.5e6*c(r['dq'])-S(r['lf_col']));Fu=np.abs(S(r['lf_fus'])-3.34e5*S(r['P_snow']))
    mom=max((np.abs(c(r[k]))/np.maximum((np.abs(S(r[k]))*m).sum(0),1e-9))[(np.abs(S(r[k]))*m).sum(0)>1e-6].max(initial=0) for k in('du','dv'));q1=S(d['q'])+dt*S(r['dq']);T_=np.abs(dt*S(r['dT']));uu=np.hypot(S(r['du']),S(r['dv']))*dt;dp=S(r['deep'])>0;sh=S(r['shallow'])>0
    p9=lambda x:np.percentile(x,99.9);KE=-(((S(d['u'])+.5*dt*S(r['du']))*S(r['du'])+(S(d['v'])+.5*dt*S(r['dv']))*S(r['dv']))*m).sum(0)
    neg=(q1<-1e-6);print(f"{n:9s} deep {dp.mean():.2f} sh {sh.mean():.2f} Mb {S(r['Mb'])[dp].mean() if dp.any() else 0:.3f} max {S(r['Mb']).max():.2f} rain {S(r['P_sfc']).mean()*86400:.0f} mm/d max {S(r['P_sfc']).max()*3600:.0f} mm/h | finite {fin} water p99.9 {p9(W):.1e} max {W.max():.1e} | energy {p9(En):.2f} max {En.max():.2f} | fusion {p9(Fu):.3f} | mom {mom:.1e} | KE gained not booked max {max(-KE.min(),0):.2f} W/m2 in {(KE<-.01).mean():.3f} | q min {q1.min()*1e3:.3f} g/kg cells {int(neg.sum())} cols {neg.any(0).mean():.4f} | dT max {T_.max():.1f} K (p99.9 {p9(T_.max(0)):.1f}) | dU max {uu.max():.1f}",flush=True)
    if n in('real','synthetic','core'):
        g={k:S(v) for k,v in r['dbg'].items()};T,q,p=S(d['T']),S(d['q']),S(d['p'])*np.ones_like(m);inc=g['incl']>0
        ok_all[n]=(T_.max(),q1.min())
        k=np.unravel_index(T_.argmax(),T_.shape);print('      largest dT at p %.0f hPa, column rain %.0f mm/h, Mb %.2f'%(p[k]/100,S(r['P_sfc'])[k[1:]]*3600,S(r['Mb'])[k[1:]]))
