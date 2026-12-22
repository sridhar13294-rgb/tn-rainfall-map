src=open('/tmp/claude-0/wt/rain/_tmp/c6.py').read().split("from collections")[0];exec(src)
def vh(T,q,u,v,ps,Ak,Bk,Ts,land):
    h,h0,zl,rh,z1=depth(T,q,u,v,ps,Ak,Bk,Ts,land);pb=Ak[:,None,None]+Bk[:,None,None]*ps;pl=.5*(pb[1:]+pb[:-1]);Tv=T*(1+.608*q);dz=RD*Tv/G_*np.log(np.maximum(pb[1:],1)/np.maximum(pb[:-1],1));zb=np.concatenate([np.cumsum(dz[::-1],0)[::-1],0*ps[None]]);zc=.5*(zb[1:]+zb[:-1])
    th=T*(ps/pl)**KAP;thv=th*(1+.61*q);V1=np.hypot(u[-1],v[-1])+1.;cd=np.interp(V1,[0,5,25],[1e-3,1e-3,2.4e-3]);us=np.sqrt(cd)*V1;E=1.2e-3*V1*np.maximum(.98*qs(Ts,ps)-q[-1],0);H=1.2e-3*V1*(Ts-th[-1]);B=np.maximum(G_/thv[-1]*(H+.61*th[-1]*E),0)
    ri=G_/thv[-1]*(thv-thv[-1])*(zc-zc[-1:])/((u-u[-1])**2+(v-v[-1])**2+100*us**2+1e-3);hv=np.clip(np.where(ri>.25,zc,3000.).min(0),0,3000);m=us**3/np.maximum(us**3+.28*B*hv,1e-9);return h,h+np.maximum(hv-h,0),h+m*np.maximum(hv-h,0),m
D={}
for s in ST:
    l=s.lower();b=S+f'r5b2/lb_{l}.npz';b=b if os.path.exists(b) else S+f'r5b/lb_{l}.npz';LB=np.load(b);gx,gy=LB['lon'].astype(float),LB['lat'].astype(float);X,Y=np.meshgrid(gx,gy,indexing='ij');land=LB['land'].astype(bool);R0=score_f('base')[s]['rows'];F={k:LB[k][::18].astype(float) for k in('T','q','u','v','ps','sst')}
    for r in R0:
        if not(24<=r['h']<=48) or r['glob'][0] is None: continue
        n=r['h']//6;h,h1,h2,m=vh(F['T'][n],F['q'][n],F['u'][n],F['v'][n],F['ps'][n],LB['Ak'],LB['Bk'],np.where(F['sst'][n]>200,F['sst'][n],301.),land);d=km(Y,X,r['glob'])
        for nm,mm in(('core <200 km',~land&(d<200)),('sea >800 km',~land&(d>800))): D.setdefault(nm,[]).extend(zip(h[mm],h1[mm],h2[mm],m[mm]))
for k,a in D.items(): a=np.array(a);print('T170',k,'n',len(a),'depth now / bl_vh1 / bl_vh2 median',np.round(np.median(a[:,:3],0)),'mean',np.round(a[:,:3].mean(0)),'mech share %.2f'%np.median(a[:,3]),'changed by >20 %%: vh1 %.0f %% vh2 %.0f %%'%tuple(100*(a[:,j]>1.2*a[:,0]).mean() for j in(1,2)))
# deep's idealised 9 km state at 15 h (model's own humidity)
sys.path[:0]=[R+'scripts/regional',R+'scripts/cyclone/mm'];import r3d,r4phys,r4_cases as RC,pickle
for f in('base','vh1'):
    s,cr,rec,k=pickle.load(open(f'/tmp/claude-0/wt/deep/_tmp/rj9_{f}.pkl','rb'));n=s['mu'].shape[0];gr,_,aux,_f=RC.setup(n,9000.);import jax,jax.numpy as jnp;s=jax.tree_util.tree_map(jnp.asarray,s);c={k_:np.asarray(v_,float) for k_,v_ in r4phys.columns(s,gr).items() if k_ in('T','q','u','v','pc','ps','pw')}
    ps=c['ps'];i,j=np.unravel_index(ps.argmin(),ps.shape);g_=np.arange(n);per=lambda d:(d+n/2)%n-n/2;x,y=np.meshgrid(per(g_-i),per(g_-j),indexing='ij');rr=np.hypot(x,y)*9
    T1,q1,p1=c['T'][...,0],c['q'][...,0],c['pc'][...,0];rh=q1/qs(T1,p1)*100;e=q1*p1/(.622+.378*q1);L_=np.log(e/611.2);Td=243.5*L_/(17.67-L_)+273.15;zl=np.maximum(125*(T1-Td),0)
    z=np.concatenate([np.zeros((n,n,1)),np.cumsum(RD*c['T']*(1+.608*c['q'])/G_*np.log(c['pw'][...,:-1]/c['pw'][...,1:]),-1)],-1);zc=.5*(z[...,1:]+z[...,:-1]);k9=int(np.abs(zc[0,0]-900).argmin());rh9=(c['q']/qs(c['T'],c['pc'])*100)[...,k9];sp=np.hypot(c['u'],c['v'])[...,0]
    print('RJ9',f,'n',n,'h',rec[-1]['h'],{k_:round(rec[-1][k_],1) for k_ in('ps_min','vt','rmw','angle')})
    for a,b_ in((0,40),(40,100),(100,200),(250,378)): m=(rr>=a)&(rr<b_);print(f'   {a}-{b_} km: RH30m {np.median(rh[m]):.0f} [{np.percentile(rh[m],10):.0f}-{np.percentile(rh[m],90):.0f}] cloud base/cap {np.median(np.maximum(zl[m],100)):.0f} [{np.percentile(np.maximum(zl[m],100),10):.0f}-{np.percentile(np.maximum(zl[m],100),90):.0f}] m, <=200 m {100*(zl[m]<=200).mean():.0f} %, wind {sp[m].mean():.0f}, RH 900 m {np.median(rh9[m]):.0f}, grid saturated(>99) {100*(rh9[m]>99).mean():.0f} %')
