import sys;sys.argv=['x']
exec(open('/tmp/claude-0/wt/rain/_tmp/g5.py').read().split("if __name__=='__main__'")[0])
CPD=1004.6;KAPP=RDG=287.04/1004.6
rng=np.random.default_rng(1)
def series(L,gx,gy,Ak,Bk,cs,mv,n1):
    out=[]
    I=lambda a,P_:RGI((gx,gy),np.moveaxis(a,(-2,-1),(0,1)),bounds_error=False,fill_value=None)(P_)
    wt=np.repeat(RR,len(AZ));wt=wt/wt.sum();ds=2*np.pi*3e5/len(AZ);area=np.pi*9e10
    for n in range(n1+1):
        c=cs(n);pb=Ak[:,None,None]+Bk[:,None,None]*L['ps'][n][None];pc=.5*(pb[1:]+pb[:-1]);dp=np.diff(pb,axis=0);P_=polar(c,300.);D=np.concatenate([polar(c,r) for r in RR])
        u,v,d,pe,Te,be=(I(x,P_) for x in(L['u'][n],L['v'][n],dp,pc,L['T'][n],pb));vn=(u-mv[0])*np.cos(AZ)[:,None]+(v-mv[1])*np.sin(AZ)[:,None];dv=d.mean(0);vb=(vn*d).mean(0);bb=be.mean(0)
        om=np.concatenate([[0],np.cumsum(-vb*ds*len(AZ)/area)])            # omega at interfaces from the top: -int div dp ; Pa/s (positive down)
        div=vb*2*np.pi*3e5/area/1.0;om=-np.concatenate([[0],np.cumsum(div)])
        Td=(I(L['T'][n],D).T*wt).sum(-1);qd=(I(L['q'][n],D).T*wt).sum(-1);pm=.5*(bb[1:]+bb[:-1]);z=0
        s=CPD*Td+0; th=Td*(1e5/pm)**KAPP;dthdp=np.gradient(th,pm);S=-(Td/th)*dthdp                    # static stability K/Pa
        omc=.5*(om[1:]+om[:-1]);hadv=-((vn*d*(Te-Te.mean(0))).mean(0)/dv)*2*np.pi*3e5/area     # eddy heat flux through the edge
        w=(pm>=3e4)&(pm<=6e4);dm=np.diff(bb)
        out.append(dict(om5=float(np.interp(5e4,bb,om))*864,T=Td,cool=omc*S,had=hadv,pm=pm,dm=dm,ma=float((np.maximum(-vb,0)*(pm>5e4)).sum()/9.81*2*np.pi*3e5/1e9)))
    return out
if __name__=='__main__':
  SA={}
  for s in ST:
    l=s.lower();b=S+f'r5b2/lb_{l}.npz';b=b if os.path.exists(b) else S+f'r5b/lb_{l}.npz';Z=np.load(b);L={k:Z[k][:75].astype(np.float64) for k in('u','v','q','T','ps','rain')};gx,gy=Z['lon'].astype(float),Z['lat'].astype(float);Ak,Bk=Z['Ak'],Z['Bk'];O=pickle.load(open(R+'_tmp/g5.pkl','rb'))[s];K=O['K']
    f=lambda n:tuple(K[min(n//3,47)]+(K[min(n//3+1,48)]-K[min(n//3,47)])*(n%3)/3);q=series(L,gx,gy,Ak,Bk,f,(O['cu'][:12].mean(),O['cv'][:12].mean()),72)
    land=Z['land'].astype(bool);cc=[]
    fl=RGI((gx,gy),land.astype(float))
    while len(cc)<12:
        c=(rng.uniform(4,20),rng.uniform(75,93))
        if vi1.dist_km(np.array(c[0]),np.array(c[1]),*K[0])>900 and fl(polar(c,300.)[...,::1]).max()<.05: cc.append(c)
    ctl=[series(L,gx,gy,Ak,Bk,lambda n,c=c:c,(0,0),36) for c in cc];SA[s]=(q,ctl)
    up=lambda r,x:float((r[x]*r['dm']*((r['pm']>=3e4)&(r['pm']<=6e4))).sum()/(r['dm']*((r['pm']>=3e4)&(r['pm']<=6e4))).sum())
    print(s,'omega500 hPa/day at h',[(h,round(q[3*h]['om5'])) for h in(0,1,2,3,4,6,8,10,12,18,24)])
    print('   T 600-300 minus hour 0 (K)',[(h,round(up(q[3*h],'T')-up(q[0],'T'),2)) for h in(1,2,3,6,9,12,18,24)])
    dt=1200.
    for a,b_ in((0,3),(3,6),(6,12),(12,24)):
        r=q[3*a:3*b_+1];dT=(up(r[-1],'T')-up(r[0],'T'))/((b_-a)/24);co=np.mean([up(x,'cool') for x in r])*86400;ha=np.mean([up(x,'had') for x in r])*86400;need=up(q[0],'cool')*86400
        print(f'   {a}-{b_}h K/day in 600-300: temp change {dT:5.1f}, ascent cooling {co:5.1f}, edge heat {ha:5.1f} -> heating Q {dT-co-ha:5.1f}; hour-0 ascent needs {-need:5.1f} (hour-0 edge heat {up(q[0],"had")*86400:.1f}); ratio {(dT-co-ha)/max(-need-up(q[0],"had")*86400,.1):.2f}')
    m0=np.mean([c[0]['om5'] for c in ctl]);print('   12 sea circles: mean |omega500| hour 0 %.0f, 6 h %.0f, 12 h %.0f; circles rising at 0 h: %s -> 6 h %s'%(np.mean([abs(c[0]['om5']) for c in ctl]),np.mean([abs(c[18]['om5']) for c in ctl]),np.mean([abs(c[36]['om5']) for c in ctl]),[round(c[0]['om5']) for c in ctl if c[0]['om5']<-40],[round(c[18]['om5']) for c in ctl if c[0]['om5']<-40]))
  pickle.dump(SA,open(R+'_tmp/ia.pkl','wb'))
