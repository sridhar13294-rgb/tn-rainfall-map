exec(open('/tmp/claude-0/wt/rain/_tmp/a.py').read());import pickle
sys.path.insert(0,R+'scripts/regional');import vi1,vi2
G_=9.80616;AZ=np.radians(np.arange(0,360,7.5));RR=np.arange(10,300,20.)
def es(T):return 611.2*np.exp(17.67*(T-273.15)/(T-29.65))
def polar(c,r):return np.stack([np.atleast_1d(c[1]+r*np.cos(AZ)/111.2/np.cos(np.radians(c[0]))),c[0]+r*np.sin(AZ)/111.2],-1)
LAY=(('sfc-850',85000,2e5),('850-600',60000,85000),('600-300',30000,60000),('<300',0,30000))
OUT={}
def track(L,gx,gy,Ak,Bk,c0,hmax):
    C=[];c=c0
    for h in range(0,hmax+1):
        n=3*h;ps=L['ps'][n];Cc=dict(u=L['u'][n],v=L['v'][n],lon=gx,lat=gy,pb=Ak[:,None,None]+Bk[:,None,None]*ps[None]);v,a,o=vi2.centre(Cc,c[0],c[1],rmax=300. if h==0 else 90.);c=(a,o);C.append(c)
    C=np.array(C);K=np.array([np.mean(C[max(0,i-3):i+4],0) for i in range(len(C))]);return C,K
if __name__=='__main__':
  for s in ST:
    l=s.lower();b=S+f'r5b2/lb_{l}.npz';b=b if os.path.exists(b) else S+f'r5b/lb_{l}.npz';Z=np.load(b);L={k:Z[k][:148].astype(np.float64) for k in('u','v','q','T','ps','rain','sst')};gx,gy=Z['lon'].astype(float),Z['lat'].astype(float);Ak,Bk=Z['Ak'],Z['Bk'];land=Z['land'].astype(bool);v=json.load(open(S+f'vi1g/vi1_{l}.json'))['vi1']
    C,K=track(L,gx,gy,Ak,Bk,(v['lat0'],v['lon0']),48);cu=np.gradient(K[:,1])*111200*np.cos(np.radians(K[:,0]))/3600;cv=np.gradient(K[:,0])*111200/3600
    I=lambda a,P_:RGI((gx,gy),np.moveaxis(a,(-2,-1),(0,1)),bounds_error=False,fill_value=None)(P_)
    W=[];rn=[];E=[];rec=[];area=(np.pi*3e5**2)
    disc=np.concatenate([polar((0,0),r)*0 for r in RR]);wt=np.repeat(RR,len(AZ));wt=wt/wt.sum()
    def dm(a,c):return (I(a,np.concatenate([polar(c,r) for r in RR])).T*wt).sum(-1)
    for h in range(49):
        n=3*h;c=K[h];pb=Ak[:,None,None]+Bk[:,None,None]*L['ps'][n][None];dp=np.diff(pb,axis=0);W.append(dm((L['q'][n]*dp).sum(0)/G_,c))
        n1=min(n+1,147);n0=max(n-1,0);rn.append(dm((L['rain'][n1]-L['rain'][n0])/((n1-n0)/3),c))
        V=np.hypot(L['u'][n][-1],L['v'][n][-1]);sst=np.where(L['sst'][n]>200,L['sst'][n],np.nan);p1=.5*(pb[-1]+pb[-2]);qs_=.98*.622*es(sst)/(L['ps'][n]-.378*es(sst));e=p1/287/L['T'][n][-1]*1.2e-3*np.maximum(V,1)*(qs_-L['q'][n][-1])*3600;E.append(dm(np.nan_to_num(np.where(land,0.05,e)),c))
        P_=polar(c,300.);u,v_,q,d,pe=(I(x,P_) for x in(L['u'][n],L['v'][n],L['q'][n],dp,.5*(pb[1:]+pb[:-1])));vn=(u-cu[h])*np.cos(AZ)[:,None]+(v_-cv[h])*np.sin(AZ)[:,None]
        ds=2*np.pi*3e5/len(AZ);f=lambda x:-(x*d/G_).sum(1).sum()*ds/area*3600;tot=f(vn*q);vb=(vn*d).mean(0)/d.mean(0);qb=(q*d).mean(0)/d.mean(0)
        r=dict(h=h,tot=tot,mean=f(np.ones_like(vn)*vb*qb));r['eddy']=tot-r['mean']
        for nm,a,bb in LAY:
            m=((pe>=a)&(pe<bb));r['t_'+nm]=f(vn*q*m);r['m_'+nm]=f(vb*qb*m);r['e_'+nm]=r['t_'+nm]-r['m_'+nm]
        rec.append(r)
    W=np.array(W);rn=np.array(rn);E=np.array(E);dW=np.gradient(W);T=np.array([r['tot'] for r in rec]);res=dW-(T+E-rn);OUT[s]=dict(rec=rec,W=W,rn=rn,E=E,C=C,K=K,cu=cu,cv=cv)
    print(s,'W0 %.1f'%W[0],'motion m/s 0-24 h (%.1f,%.1f)'%(cu[:25].mean(),cv[:25].mean()))
    for a,b_ in((0,6),(6,12),(12,18),(18,24),(24,48)):
        i=slice(a,b_+1);M=lambda k:np.trapezoid([r[k] for r in rec[i]]);print(f'  {a:2d}-{b_:2d}h dW {W[b_]-W[a]:6.1f} = edge {M("tot"):6.1f} [mean {M("mean"):6.1f} eddy {M("eddy"):6.1f}] + E {np.trapezoid(E[i]):5.1f} - rain {np.trapezoid(rn[i]):5.1f} | resid {W[b_]-W[a]-M("tot")-np.trapezoid(E[i])+np.trapezoid(rn[i]):5.1f} | mean/eddy by layer',' '.join(f'{nm}: {M("m_"+nm):5.1f}/{M("e_"+nm):5.1f}' for nm,_,_ in LAY[:3]))
  pickle.dump(OUT,open(R+'_tmp/g5.pkl','wb'))
