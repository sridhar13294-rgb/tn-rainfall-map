import sys;sys.argv=['x','../ifs2','../ifs2/_tmp','none'];exec(open('scripts/regional/tests/t_ifs2_review.py').read())
for n in('real','synthetic'):
    d=sets[n];J=jnp.asarray;T,q,p,mass,zc=(J(d[k]) for k in('T','q','p','mass','zc'));p=p*jnp.ones_like(T);H,E,ust,rho=(J(d[k]) for k in('H','E','ust','rho'))
    qsv=v2.qsat_env(T,p);h=1004.6*T+9.80616*zc+2.5e6*q;Tv=T*(1+.608*q);env=(T,q,qsv,p,zc,h,jnp.clip(q/qsv,0,1),Tv);r=call(d);no=(S(r['deep'])+S(r['shallow'])==0)&~np.asarray(d['land'],bool)
    bf=9.80616/Tv[-1]*(H/(rho*1004.6)+.61*T[-1]*E/rho);wst=jnp.maximum(jnp.cbrt(1.2*jnp.maximum(ust,.1)**3+1.5*.4*zc[-1]*jnp.maximum(bf,0)),.1);dTx=jnp.clip(1.5*H/(rho*1004.6*wst),.2,1.);dqx=jnp.clip(1.5*E/(rho*wst),1e-4,5e-4)
    kL=jnp.full(d['ps'].shape,T.shape[0]-1)
    for lab,kl in(('v2 as is (ke_load False)',False),):
        o=v2.plume(env,kL,h[-1]+1004.6*dTx+2.5e6*dqx,q[-1]+dqx,.5*wst**2,0,qsv[-1],J(d['land']),ke_load=kl);a,K,b,l=S(o[0]),S(o[6]),S(o[5]),S(o[4])
        top=np.where(a>0,S(zc),0).max(0)
        print(n,lab,'none-sea cols',no.sum(),'z of lowest layers',S(zc)[::-1][:7,no].mean(1).round(0),'\n  w*',S(wst)[no].mean().round(2),'dT',S(dTx)[no].mean().round(2),'dq g/kg',(S(dqx)[no].mean()*1e3).round(2),'parcel stops at z pct',np.percentile(top[no],[5,50,95]).round(0),'\n  K by layer',np.where(a>0,K,0)[::-1][:6,no].mean(1).round(3),'buoyancy*300 K',(b[::-1][:6,no].mean(1)*300).round(2),'env thetav minus lowest',((S(Tv)*(1e5/S(p))**.2857)[::-1][:7]-(S(Tv)*(1e5/S(p))**.2857)[-1])[:,no].mean(1).round(2))
    # independent LCL (Bolton) of the same parcel
    e=S(q)[-1]*S(p)[-1]/(.622+.378*S(q)[-1])/100;Td=243.5/(17.67/np.log(e/6.112)-1)+273.15;print('  LCL height (125 m per K dewpoint gap):',np.percentile(125*(S(T)[-1]-Td)[no],[5,50,95]).round(0))
    # centred K (6.66) with sub-steps 20 m: same parcel law
    zz=S(zc)[::-1];ok=[]
    ij=np.argwhere(no)[::max(1,no.sum()//150)]
    import math
    for i,j in ij:
        Z=zz[:,i,j];Te=S(T)[::-1][:,i,j];qe=S(q)[::-1][:,i,j];P=S(p)[::-1][:,i,j];z=Z[0];hu=1004.6*(Te[0]+float(dTx[i,j]))+2.5e6*(qe[0]+float(dqx[i,j]))+9.80616*z;qt=qe[0]+float(dqx[i,j]);k=.5*float(wst[i,j])**2;dz=10.;st=0
        while z<3000 and k>0:
            f=lambda a:np.interp(z+dz,Z,a);T2,q2,P2=f(Te),f(qe),f(P);eps=.8/(z+dz)+3e-4;he=1004.6*T2+2.5e6*q2+9.80616*(z+dz);hu=(hu+eps*dz*he)/(1+eps*dz);qt=(qt+eps*dz*q2)/(1+eps*dz);Tp=(hu-2.5e6*qt-9.80616*(z+dz))/1004.6;es=611.21*math.exp(17.502*(Tp-273.16)/(Tp-32.19));z+=dz
            if qt>.622*es/(P2-.378*es): st=1;break
            B=(Tp*(1+.608*qt)-T2*(1+.608*q2))/(T2*(1+.608*q2));k=(k*(1-eps*dz*1.949)+dz*9.80616*B/3)/(1+eps*dz*1.949)
        ok.append((st,z))
    ok=np.array(ok);print('  my own fine-step parcel: reaches cloud base in',ok[:,0].mean().round(2),'of',len(ok),'; stops at',np.percentile(ok[ok[:,0]==0,1],[5,50,95]).round(0) if (ok[:,0]==0).any() else '')
