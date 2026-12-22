exec(open('/tmp/claude-0/wt/rain/_tmp/a.py').read());import pickle
def km(la,lo,c):return np.hypot(la-c[0],(lo-c[1])*np.cos(np.radians(c[0])))*111.2
def es(T):return 611.2*np.exp(17.67*(T-273.15)/(T-29.65))
LV=(925,850,700,500,300,200);OUT={}
for s in ST:
    l=s.lower();b=S+f'r5b2/lb_{l}.npz';b=b if os.path.exists(b) else S+f'r5b/lb_{l}.npz'
    LB=np.load(b);t0=P(str(LB['t0']));Z=np.load(R+f'_tmp/days_{t0.year}.npz');T=[str(t) for t in Z['times']]
    def E(k,i):
        q=Z[k] if k in EC else EC.setdefault(k,None);return None
    EC={}
    def ef(k,i):
        if k not in EC: EC[k]=(Z[k],float(Z[k+'__off']),float(Z[k+'__scale']))
        a,o,sc=EC[k];x=a[i].astype(float);return np.where(a[i]==-32768,np.nan,x*sc+o)
    la,lo=Z['lat'].astype(float),Z['lon'].astype(float);LO,LA=np.meshgrid(lo,la)
    w=(la>=1)&(la<=24);v_=(lo>=71)&(lo<=96);LAs,LOs=LA[np.ix_(w,v_)],LO[np.ix_(w,v_)]
    gx,gy=LB['lon'].astype(float),LB['lat'].astype(float);st=18;F={k:LB[k][::st] for k in('T','q','u','v','ps','sst','rain')};Ak,Bk=LB['Ak'],LB['Bk'];land=LB['land']
    R0=score_f('base')[s]['rows'];R1=score_f('vi1')[s]['rows'];ib={(P(p[0])-t0).total_seconds()/3600:(p[1],p[2],p[3]) for p in IB[s.upper()]['pts']};rec=[]
    c0=ib[min(ib,key=abs)]
    on=lambda a:RGI((gx,gy),a)((LOs,LAs))
    for n in range(len(F['ps'])):
        h=6*n;t=(t0+dt.timedelta(hours=h)).strftime('%Y%m%d%H')
        if t not in T or h not in ib: continue
        i=T.index(t);o=ib[h];pb=Ak[:,None,None]+Bk[:,None,None]*F['ps'][n][None];dp=np.diff(pb,axis=0);pc=.5*(pb[1:]+pb[:-1]);lp=np.log(pc)
        M={}
        for k,a in(('u',F['u'][n]),('v',F['v'][n]),('q',F['q'][n]),('t',F['T'][n])):
            for L_ in LV:
                x=np.log(L_*100.);j=np.clip((lp<x).sum(0)-1,0,len(lp)-2);a0,a1=(np.take_along_axis(a,(j+d)[None],0)[0] for d in(0,1));l0,l1=(np.take_along_axis(lp,(j+d)[None],0)[0] for d in(0,1));f=np.clip((x-l0)/(l1-l0),0,1);M[k+str(L_)]=on(a0+f*(a1-a0))
        M['tcwv']=on((F['q'][n]*dp).sum(0)/9.81);M['ivtu']=on((F['q'][n]*F['u'][n]*dp).sum(0)/9.81);M['ivtv']=on((F['q'][n]*F['v'][n]*dp).sum(0)/9.81);M['sst']=on(F['sst'][n])
        G_={k:ef(k,i)[np.ix_(w,v_)] for k in M}
        for L_ in LV:
            if np.nanmax(G_[f'q{L_}'])>0.1: G_[f'q{L_}']/=1000
            if np.nanmean(G_[f't{L_}'])<100: G_[f't{L_}']+=273.15
        r=next((r for r in R0 if r['h']==h),None);cg=tuple(r['glob'][:2]) if r and r['glob'][0] is not None else (o[:2] if h==0 else None)
        rr=dict(h=h,ib=o)
        for nm,X,c in(('era',G_,o),('mod_ib',M,o),('mod_own',M,cg)):
            if c is None: continue
            d=km(LAs,LOs,c);a3=d<300;a8=(d>=300)&(d<800);rg=(d>=200)&(d<800);x=(LOs-c[1])*np.cos(np.radians(c[0]));y=LAs-c[0];q_=np.maximum(np.hypot(x,y),1e-6);vt=lambda L_:float(((X[f'v{L_}']*x-X[f'u{L_}']*y)/q_)[(d>=100)&(d<300)].mean())
            rh=lambda L_:X[f'q{L_}']*L_*100/(.622+.378*X[f'q{L_}'])/es(X[f't{L_}'])*100
            az=np.radians(np.arange(0,360,10));P_=np.stack([c[0]+300/111.2*np.sin(az),c[1]+300/111.2*np.cos(az)/np.cos(np.radians(c[0]))],-1)
            ii=RGI((la[w],lo[v_]),X['ivtu'],bounds_error=False,fill_value=np.nan)(P_)*np.cos(az)+RGI((la[w],lo[v_]),X['ivtv'],bounds_error=False,fill_value=np.nan)(P_)*np.sin(az)
            sh=[np.nanmean((X[f'{k}200']-X[f'{k}850'])[rg]) for k in 'uv']
            west=a8&(LOs<c[1])&(LAs>c[0])
            rr[nm]=dict(tw3=np.nanmean(X['tcwv'][a3]),tw8=np.nanmean(X['tcwv'][a8]),twNW=np.nanmean(X['tcwv'][west]),rh7=np.nanmean(rh(700)[a3]),rh5=np.nanmean(rh(500)[a3]),rh7o=np.nanmean(rh(700)[a8]),rh5w=np.nanmean(rh(500)[a3&(LOs<c[1])]),rh7w=np.nanmean(rh(700)[a3&(LOs<c[1])]),shear=float(np.hypot(*sh)),vt850=vt(850),vt500=vt(500),C=-np.nanmean(ii)*2*np.pi*3e5/(np.pi*9e10)*86400,sst=np.nanmean(X['sst'][a3]))
        rec.append(rr)
    OUT[s]=rec
    K=('tw3','tw8','twNW','rh7','rh5','rh7o','shear','vt850','vt500','C','rh7w','rh5w')
    if s=='Gaja':
        print('h  ibkt |',K)
        for r in rec:
            for nm in('era','mod_ib','mod_own'):
                if nm in r: print('%3d %3d %-7s'%(r['h'],r['ib'][2] or 0,nm),' '.join('%6.1f'%r[nm][k] for k in K))
    for a,b_ in((0,12),(24,120)):
        for nm in('era','mod_ib','mod_own'):
            q=[r[nm] for r in rec if a<=r['h']<=b_ and nm in r];print(s[:6],f'{a}-{b_}h',nm,len(q),{k:round(float(np.mean([x[k] for x in q])),1) for k in K})
pickle.dump(OUT,open(R+'_tmp/ga.pkl','wb'))
