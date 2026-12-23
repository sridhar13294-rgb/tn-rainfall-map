import sys,os;sys.argv=['x','/tmp/claude-0/wt/verify','../ifs2/_tmp','none'];exec(open('scripts/regional/tests/t_ifs2_review.py').read())
import ifs_phys as v1
G=9.80616
def fv(which,dt,ke=False):
    if which=='v1': f=jax.jit(lambda *a:v1.convection(*a[:11],dt,9000.,*a[11:14],ke_load=ke));return lambda e:f(*[jnp.asarray(e[n]) for n in NM[:11]+['dTbl','dqbl','ubl']])
    f=jax.jit(lambda *a:v2.convection(*a[:11],dt,9000.,*a[11:16],q_adv=a[16]*0,T_adv=a[17]*0,ke_load=ke,adv_in_state=False));return lambda e:f(*[jnp.asarray(e[n]) for n in NM[:11]+['dTbl','dqbl','ubl','u','v','qa','Ta']])
H=lambda r,m:1004.6*(S(r['dT'])*m).sum(0)
for n in('ifs_in','ifs_syn'):
    e=load(n,slice(0,None,8));m=S(e['mass'])*np.ones_like(S(e['T']));F=fv('v2',1260.);r=F(e);dp=S(r['deep'])>0;g=r['dbg'];Mb=S(r['Mb']);free=dp&(Mb>0)&(Mb<S(g['lim'])*.99);tau=S(g['tau'])
    e2={k:v for k,v in e.items()};e2['T']=(e['T']+1260*np.asarray(r['dT'])).astype(np.float32);e2['q']=(e['q']+1260*np.asarray(r['dq'])).astype(np.float32);e2['zc']=z_of(e2)
    r2=F(e2);still=S(r2['deep'])>0;P0,P1=S(g['pcape']),np.where(still,S(r2['dbg']['pcape']),0)
    # PCAPE after the call with the updraught of the first call held (what 6.23 assumes): environment change only
    inc=S(g['incl'])>0;Tv=S(e['T'])*(1+.608*S(e['q']));Tn=S(e2['T'])*(1+.608*S(e2['q']));dP=(np.where(inc,(Tn-Tv)/Tv,0)*m*G).sum(0)
    want=(S(g['pc_eff'])+S(g['qcv'])-S(g['pcape_bl']))*1260/tau
    q=lambda x:np.percentile(x,[10,50,90]).round(2);print(n,'deep',dp.mean().round(2),'heating all W/m2',H(r,m).mean().round(0),'rain mm/d',(S(r['P_sfc']).mean()*86400).round(0),'| tau s',q(tau[dp]),'dt/tau',q(1260/tau[dp]),'at limiter',(Mb>=S(g['lim'])*.99)[dp].mean().round(2),'| PCAPE',q(P0[dp]),'PCAPE_bl',q(S(g['pcape_bl'])[dp]),'| C-5 removed/demanded (same updraught)',q((dP/np.maximum(want,1))[free&(want>20)]),'| PCAPE left (new plume)/before',q((P1/np.maximum(P0,1))[free&(P0>50)]),'still deep',still[dp].mean().round(2))
    for lab,w,dt,ke in(('v2 ke_load True (weight in 6.10)','v2',1260.,True),('v2 dt 450','v2',450.,False)):
        rr=fv(w,dt,ke)(e);print('    ',lab,'heating',H(rr,m).mean().round(0),'deep',(S(rr['deep'])>0).mean().round(2))
    # C-6
    p=S(e['p'])*np.ones_like(m);ps=S(e['ps']);low=p>ps-6e3;trop=(~low)&(p>1.5e4);sea=~np.asarray(e['land'],bool);cool=np.where(trop,-4/86400.,0.);ml=m*low;LE=120.;SH=15.
    for lab,w,dt in(('v2 1260','v2',1260.),('v2 450','v2',450.),('v1 1260','v1',1260.)):
        x={k:(v.copy() if isinstance(v,np.ndarray) else v) for k,v in e.items()};FF=fv(w,dt);N=int(50400/dt);h=[];rn=[];ac=[];x['dTbl']=(np.where(low,SH/1004.6/ml.sum(0),0)+cool).astype(np.float32);x['dqbl']=np.where(low,LE/2.5e6/ml.sum(0),0).astype(np.float32);x['H']=x['H']*0+SH;x['E']=x['E']*0+LE/2.5e6;x['H']=x['H'].astype(np.float32);x['E']=x['E'].astype(np.float32);x['ubl']=(x['ubl']*0+6).astype(np.float32)
        for it in range(N):
            rr=FF(x);h.append(H(rr,m).mean());rn.append(S(rr['P_sfc']).mean()*86400);ac.append((S(rr['deep'])>0).mean())
            tm=S(x['T'])+dt*(S(rr['dT'])+S(x['dTbl']));qm=np.maximum(S(x['q'])+dt*(S(rr['dq'])+S(x['dqbl'])),0)
            tb=(tm*ml).sum(0)/ml.sum(0);  # mixed layer: potential temperature and humidity well mixed below 60 hPa
            ex=(p/1e5)**.2857;th=((tm/ex)*ml).sum(0)/ml.sum(0);qq=(qm*ml).sum(0)/ml.sum(0);x['T']=np.where(low,th*ex,tm).astype(np.float32);x['q']=np.where(low,qq,qm).astype(np.float32);x['zc']=z_of(x)
        f=lambda a,i,j:np.mean(a[int(i*N):int(j*N)]).round(0);print('     C-6',lab,'forcing cooling %.0f + SH %.0f + LE %.0f W/m2'%(-1004.6*(cool*m).sum(0).mean(),SH,LE),'| heating 0-5%%, 5-25%%, 25-50%%, 50-75%%, 75-100%% of 14 h: %s'%[f(h,a,b) for a,b in((0,.05),(.05,.25),(.25,.5),(.5,.75),(.75,1))],'| rain mm/d late',f(rn,.5,1),'deep share late',np.mean(ac[N//2:]).round(2),flush=True)
