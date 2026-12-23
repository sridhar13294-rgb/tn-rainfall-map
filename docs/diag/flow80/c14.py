import sys;sys.argv=['x','../ifs2','../ifs2/_tmp','none'];exec(open('scripts/regional/tests/t_ifs2_review.py').read())
G=9.80616
for n in('real','synthetic'):
    d=sets[n];cap={};P0=v2.plume
    def spy(*a,**k):
        o=P0(*a,**k)
        if a[5]==2: cap['o']=[np.asarray(x,np.float64) for x in o];cap['k0']=np.asarray(a[1])
        return o
    v2.plume=spy;J=jnp.asarray
    r=v2.convection(*[J(d[k]) if isinstance(d[k],np.ndarray) else d[k] for k in NM],J(d['u']),J(d['v']),q_adv=J(d['qa']),T_adv=J(d['Ta']),ke_load=False,adv_in_state=False);v2.plume=P0
    act,hu,qtu,Tu,lu,b,K,eta0,prc,li,ent,_=cap['o'];g={k:S(v) for k,v in r['dbg'].items()};inc=g['incl']>0;dp=S(r['deep'])>0;T,q,p,m,zc=(S(d[k]) for k in('T','q','p','mass','zc'));p=p*np.ones_like(T);dt=d['dt'];Tv=T*(1+.608*q)
    ta,qa=S(d['Ta']),S(d['qa']);qsv=S(v2.qsat_env(J(d['T']),J(d['p']*np.ones_like(d['T']))));N=dict();rat=[];parts=[];low=p>S(d['ps'])-6000
    kcb=cap['k0']
    for i,j in np.argwhere(dp)[::7]:
        c=np.where(inc[:,i,j])[0];Tup=Tu[c,i,j]*(1+.608*(qtu-lu)[c,i,j]);B=lambda tv:(((Tup-tv[c])/tv[c]-lu[c,i,j])*m[c,i,j]*G).sum()   # (6.22)
        p1=B(Tv[:,i,j]);T2=T[:,i,j]+dt*ta[:,i,j];q2=q[:,i,j]+dt*qa[:,i,j];p2=B(T2*(1+.608*q2))                          # state WITH / without the advection
        kt=c.min();cb=kcb[i,j];sat=(q*m)[kt:,i,j].sum()/(qsv*m)[kt:,i,j].sum();w=np.sqrt(2*np.maximum(K[c,i,j],0));H=max(zc[kt,i,j]-zc[cb,i,j],100);tc=H/max(w.mean(),.5);tau=np.clip(tc*(1+1.6*9/125),720,10800)
        al=0 if sat>.94 else .8;pe=(1-al)*p2+al*p1;Q=al*2.5e6*tc/(G*H)*(q/qsv*qa*m*G)[low[:,i,j],i,j].sum()
        sub=np.arange(len(T))>cb;dTe=S(d['dTbl'])[:,i,j]+ta[:,i,j];dqe=S(d['dqbl'])[:,i,j]+qa[:,i,j];U=np.hypot(S(d['u']),S(d['v']))[:,i,j];ub=(U*m[:,i,j])[sub].sum()/max(m[sub,i,j].sum(),1e-9) if sub.any() else 2
        tb=tc if d['land'][i,j] else zc[cb,i,j]/max(ub,2);bl=tb*(((dTe*(1+.608*q[:,i,j])+.608*T[:,i,j]*dqe)*m[:,i,j]*G)[sub]).sum()
        # tau with a height-weighted mean w (6.26 'averaged over the cloud depth')
        zz=zc[c,i,j];ws=abs(np.trapezoid(w,zz))/max(abs(zz[0]-zz[-1]),1);
        rat.append([p1/g['pcape'][i,j],pe/g['pc_eff'][i,j],Q-g['qcv'][i,j],tau/g['tau'][i,j],bl-g['pcape_bl'][i,j],g['pcape'][i,j],np.clip(H/max(ws,.5)*(1+1.6*9/125),720,10800)/tau,(g['pc_eff']+g['qcv']-g['pcape_bl'])[i,j]/(g['tau']*g['den'])[i,j],S(r['Mb'])[i,j],g['lim'][i,j]])
    a=np.array(rat);f=lambda x:np.percentile(x,[1,50,99]).round(3);print(n,'cols',len(a),'PCAPE own/v2',f(a[:,0]),'PCAPE eff',f(a[:,1]),'QCV diff Pa',f(a[:,2]),'tau',f(a[:,3]),'PCAPE_bl diff Pa',f(a[:,4]),'| PCAPE Pa',f(a[:,5]),'| tau with height-mean w / tau',f(a[:,6]))
    M=np.clip(a[:,7],0,a[:,9]);ok=a[:,8]>0;print('   Mb own/v2 (where > 0)',f(M[ok]/a[ok,8]))
    # C-4 repeated application
    sl=slice(0,None,4);e=load('ifs_in' if n=='real' else 'ifs_syn',sl);e['qa']=e['qa']*0;e['Ta']=e['Ta']*0;hh=lambda e:1004.6*S(e['T'])+G*S(e['zc'])+2.5e6*S(e['q']);lo=S(e['p'])*np.ones_like(S(e['T']))>S(e['ps'])-1e4
    def rough(e): x=hh(e)/1004.6;d2=x[2:]-2*x[1:-1]+x[:-2];q_=lo[1:-1];return np.sqrt((d2**2*q_).sum(0)/q_.sum(0))
    r0=rough(e);out=[];act0=None
    for it in range(20):
        rr=call(e);dpp=(S(rr['deep'])+S(rr['shallow']))>0;act0=dpp if act0 is None else act0
        for k,t in(('T','dT'),('q','dq'),('u','du'),('v','dv')): e[k]=(e[k]+e['dt']*np.asarray(rr[t])).astype(np.float32)
        e['T']=(e['T']+e['dt']*e['dTbl']).astype(np.float32);e['q']=np.maximum(e['q']+e['dt']*e['dqbl'],0).astype(np.float32);e['zc']=z_of(e)
        if it in(0,4,9,19): out.append((it+1,round(float(np.median(rough(e)[act0])),2),round(float(np.percentile(rough(e)[act0],99)),2),round(float(dpp.mean()),2),round(float(S(rr['P_sfc']).mean()*86400)),round(float(np.abs(S(rr['dT'])*e['dt']).max()),1)))
    r1=rough(call and e);print('   C-4 start noise K median/p99',np.median(r0[act0]).round(2),np.percentile(r0[act0],99).round(2),'| call, noise median, p99, active share, rain mm/d, max |dT| per call:',out,'| growth median',np.median((r1/r0)[act0]).round(2),'share >2x',((r1/r0)[act0]>2).mean().round(3))
    tp=S(e['p'])*np.ones_like(S(e['T']));q1=(tp>7000)&(tp<13000)
    print('   temperature change at 70-130 hPa after 20 calls (7 h): mean %.1f K, min %.1f, max %.1f'%((S(e['T'])-S(load('ifs_in' if n=='real' else 'ifs_syn',sl)['T']))[q1].mean(),(S(e['T'])-S(load('ifs_in' if n=='real' else 'ifs_syn',sl)['T']))[q1].min(),(S(e['T'])-S(load('ifs_in' if n=='real' else 'ifs_syn',sl)['T']))[q1].max()))
