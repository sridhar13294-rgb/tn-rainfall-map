exec(open('/tmp/claude-0/wt/rain/_tmp/a.py').read());import pickle
GR=9.80616;REa=6371.
def es(T):return 611.2*np.exp(17.67*(T-273.15)/(T-29.65))
LAND=np.load(S+'land_ref_era5.npz')['land']>.5
def km(la,lo,c):return np.hypot(la-c[0],(lo-c[1])*np.cos(np.radians(c[0])))*111.2
RG=((0,100),(100,300),(300,600));out={}
AZ=np.radians(np.arange(0,360,10))
for tag in('base','vi1'):
  SC=score_f(tag)
  for s in ST:
    l=s.lower();b=S+f'r5b2/lb_{l}.npz';b=b if os.path.exists(b) else S+f'r5b/lb_{l}.npz'
    LB=np.load(b);z=np.load(runf(tag,s));zf=z.files;x,y=z['lon'][:,0].astype(float),z['lat'][0].astype(float);X,Y=np.meshgrid(x,y,indexing='ij')
    gx,gy=LB['lon'].astype(float),LB['lat'].astype(float);GX,GY=np.meshgrid(gx,gy,indexing='ij')
    Ak,Bk=LB['Ak'],LB['Bk'];q=LB['q'][::18];u=LB['u'][::18];v=LB['v'][::18];ps=LB['ps'][::18];Tt=LB['T'][::18,-1];rn=LB['rain'][::18];sst=LB['sst'][::18];gl=LB['land'].astype(bool)
    rows=SC[s]['rows'];rec=[]
    ic=lambda a,la,lo:RGI((gx,gy),np.moveaxis(a,(-2,-1),(0,1)),bounds_error=False,fill_value=np.nan)(np.stack([lo,la],-1))
    for r in rows:
        h=r['h'];n=h//6
        if n>=len(q) or f'rain_{h:03d}' not in zf: continue
        o=dict(h=h);pr=z[f'rain_{h-6:03d}'].astype(float) if h>6 else 0;A=(z[f'rain_{h:03d}']-pr)/6
        g=(rn[n]-rn[n-1])/6;o['dom_r']=A[10:-10,10:-10].mean();w=(GX>=x[10])&(GX<=x[-11])&(GY>=y[10])&(GY<=y[-11]);o['dom_g']=g[w].mean()
        pb=Ak[:,None,None]+Bk[:,None,None]*ps[n][None];dp=np.diff(pb,axis=0);pc=.5*(pb[1:]+pb[:-1])
        for k in('reg','glob'):
            c=r[k]
            if c[0] is None: continue
            la=c[0]+300/111.2*np.sin(AZ);lo=c[1]+300/111.2*np.cos(AZ)/np.cos(np.radians(c[0]))
            F,XX,YY=(A,X,Y) if k=='reg' else (g,GX,GY);d=km(YY,XX,c)
            o[k+'_ring']=[F[(d>=a)&(d<b_)].mean() if ((d>=a)&(d<b_)).any() else np.nan for a,b_ in RG];o[k+'_300']=F[d<300].mean();o[k+'_cov']=float((d<300).sum()*(81 if k=='reg' else 78.2**2*np.cos(np.radians(c[0])))/(np.pi*9e4))
            o[k+'_c']=c;area=np.pi*3e5**2;ds=2*np.pi*3e5/len(AZ)
            fl=lambda Q:-(Q*ds).sum()/area*3600        # kg m-2 h-1 = mm/h
            qg=ic(q[n],la,lo);dpg=ic(dp,la,lo);pcg=ic(pc,la,lo)
            # low-level: ground -> 850 (layers with p>=85000)
            m=pcg>=85000
            if k=='glob':
                vr=ic(u[n],la,lo)*np.cos(AZ)[:,None]+ic(v[n],la,lo)*np.sin(AZ)[:,None];ql=qg
                o['glob_C']=fl((vr*qg*dpg).sum(1)/GR)
                o['glob_Clow']=fl((vr*qg*dpg*m).sum(1)/GR);u1=np.hypot(u[n][-1],v[n][-1]);sp=u1[d<300]
                W=lambda i:((q[i]*np.diff(Ak[:,None,None]+Bk[:,None,None]*ps[i][None],axis=0)).sum(0)/GR)
                o['glob_dW']=float((W(n)-W(n-1))[d<300].mean()/6)
            else:
                f=lambda k_:RGI((x,y),z[f'{k_}_{h:03d}'].astype(float),bounds_error=False,fill_value=np.nan)(np.stack([lo,la],-1))
                if f'u850_{h:03d}' in zf:
                    a1=f('u1')*np.cos(AZ)+f('v1')*np.sin(AZ);a8=f('u850')*np.cos(AZ)+f('v850')*np.sin(AZ);p1=pcg[:,-1:]
                    w_=np.clip((np.log(p1)-np.log(pcg))/(np.log(p1)-np.log(85000.)),0,1);vr=a1[:,None]*(1-w_)+a8[:,None]*w_
                    o['reg_cover']=float(np.isfinite(a1).mean());Q=(vr*qg*dpg*m).sum(1)/GR;o['reg_Clow']=-(np.nanmean(Q)*2*np.pi*3e5)/area*3600
            # evaporation over sea
            dg=km(GY,GX,c)<300;S_=(dg)&(~gl)&(sst[n]>280)
            rho=ps[n]/287/Tt[n]
            if k=='glob': V=np.hypot(u[n][-1],v[n][-1])
            else: V=RGI((x,y),np.hypot(z[f'u1_{h:03d}'],z[f'v1_{h:03d}']).astype(float),bounds_error=False,fill_value=np.nan)((GX,GY))
            qs=.98*.622*es(sst[n])/(ps[n]-.378*es(sst[n]));E=rho*1.2e-3*np.maximum(V,1)*(qs-q[n][-1])*3600
            o[k+'_E']=float(np.nansum(E[S_])/dg.sum())
            o[k+'_land300']=float(gl[dg].mean())
            o[k+'_TPW']=float(((q[n]*dp).sum(0)/GR)[dg].mean())
        o['w_reg'],o['w_glob'],o['ib']=r.get('w_reg'),r.get('w_glob'),r['ib'];rec.append(o)
    out[tag,s]=rec
pickle.dump(out,open(R+'_tmp/w1.pkl','wb'))
f=lambda o,k:np.nanmean([np.nan if a.get(k) is None else a[k] for a in o]) 
print('mm/h; P300 C C_low E dW')
for (t,s),rec in out.items():
    for nm,lo_,hi in(('0-12',0,12),('12-24',12,24),('24-72',24,72),('72-end',72,999)):
        o=[a for a in rec if lo_<a['h']<=hi]
        if not o: continue
        rg=lambda k:np.nanmean([a[k] for a in o if k in a],0).round(2) if any(k in a for a in o) else None
        print(t,s[:5],nm,'9km rings',rg('reg_ring'),'P300 %.2f Clow %.2f E %.2f w %.0f cov %.2f'%tuple(f(o,k) for k in('reg_300','reg_Clow','reg_E','w_reg','reg_cov')),'| glob',rg('glob_ring'),'P %.2f C %.2f Clow %.2f E %.2f dW %.2f resid %.2f w %.0f'%(*(f(o,k) for k in('glob_300','glob_C','glob_Clow','glob_E','glob_dW')),f(o,'glob_300')-f(o,'glob_C')-f(o,'glob_E')+f(o,'glob_dW'),f(o,'w_glob')),'| dom %.2f %.2f'%(f(o,'dom_r'),f(o,'dom_g')))
