import sys;sys.argv=['x']
exec(open('/tmp/claude-0/wt/rain/_tmp/g5.py').read().split("if __name__=='__main__'")[0])
LV=np.array([925,850,700,500,300.])*100;OUT=pickle.load(open(R+'_tmp/g5.pkl','rb'))
def lev(a,pc):
    lp=np.log(pc);o=[]
    for p in LV:
        x=np.log(p);j=np.clip((lp<x).sum(0)-1,0,len(lp)-2);t=lambda X,k:np.take_along_axis(X,k[None],0)[0];l0,l1=t(lp,j),t(lp,j+1);f=np.clip((x-l0)/(l1-l0),0,1);o.append(t(a,j)+f*(t(a,j+1)-t(a,j)))
    return np.array(o)
wl=np.array([.5*(1000-850)+0,.5*(925-700),.5*(850-500),.5*(700-300),.5*(500-300)])*100   # layer weights Pa (trapezoid; 925 stands for 1000-887)
wl[0]=112.5*100;tab=[]
for s in ST:
    l=s.lower();b=S+f'r5b2/lb_{l}.npz';b=b if os.path.exists(b) else S+f'r5b/lb_{l}.npz';Z=np.load(b);L={k:Z[k][:148].astype(np.float64) for k in('u','v','q','ps')};gx,gy=Z['lon'].astype(float),Z['lat'].astype(float);Ak,Bk=Z['Ak'],Z['Bk'];t0=P(str(Z['t0']));D=np.load(R+f'_tmp/days_{t0.year}.npz');T=[str(t) for t in D['times']];la,lo=D['lat'].astype(float),D['lon'].astype(float);ib={(P(p[0])-t0).total_seconds()/3600:(p[1],p[2]) for p in IB[s.upper()]['pts']}
    ef=lambda k,i:D[k][i].astype(float)*float(D[k+'__scale'])+float(D[k+'__off'])
    for h in range(0,49,6):
        t=(t0+dt.timedelta(hours=h)).strftime('%Y%m%d%H')
        if t not in T or h not in ib: continue
        i=T.index(t);n=3*h;pb=Ak[:,None,None]+Bk[:,None,None]*L['ps'][n][None];pc=.5*(pb[1:]+pb[:-1]);c=OUT[s]['K'][h];cm=(OUT[s]['cu'][h],OUT[s]['cv'][h])
        # ERA5 own wind centre near best track, best-track motion
        Eu,Ev,Eq=(np.stack([ef(f'{k}{int(p/100)}',i) for p in LV]) for k in 'uvq');Eq=Eq/1000 if Eq.max()>.1 else Eq
        w_=(la>=0)&(la<=26);x_=(lo>=68)&(lo<=98);Cc=dict(u=np.swapaxes(Eu[:3][:,w_][:,:,x_],1,2),v=np.swapaxes(Ev[:3][:,w_][:,:,x_],1,2),lon=lo[x_],lat=la[w_],pb=np.array([95000.,90000,77000,63000])[:,None,None]*np.ones((1,x_.sum(),w_.sum())));_,a,o=vi2.centre(Cc,*ib[h],rmax=200.);ce=(a,o)
        h1,h0=min(h+6,max(ib)),max(h-6,min(ib));me=((ib[h1][1]-ib[h0][1])*np.cos(np.radians(a))*111200/((h1-h0)*3600),(ib[h1][0]-ib[h0][0])*111200/((h1-h0)*3600))
        G_run=lambda A:RGI((gx,gy),np.moveaxis(lev(A,pc),(1,2),(0,1)),bounds_error=False,fill_value=None)(polar(c,300.));G_era=lambda A:RGI((la,lo),np.moveaxis(A,(1,2),(0,1)))(polar(ce,300.)[...,::-1])
        ca,sa=np.cos(AZ)[:,None],np.sin(AZ)[:,None];vr=(G_run(L['u'][n])-cm[0])*ca+(G_run(L['v'][n])-cm[1])*sa;ve=(G_era(Eu)-me[0])*ca+(G_era(Ev)-me[1])*sa;qr=G_run(L['q'][n]);qe=G_era(Eq)
        def fl(vn,q):
            k=-(2*np.pi*3e5)/(np.pi*9e10)*6*3600/9.81;tot=((vn*q).mean(0)*wl).sum()*k;m=(vn.mean(0)*q.mean(0)*wl).sum()*k;return tot,m,tot-m
        r=dict(s=s,h=h,rr=fl(vr,qr),er=fl(ve,qr),re=fl(vr,qe),ee=fl(ve,qe),sd_vr=vr.std(0),sd_ve=ve.std(0),sd_qr=qr.std(0)*1e3,sd_qe=qe.std(0)*1e3,me=me,cm=cm);tab.append(r)
        print(s[:6],h,'mm per 6 h, 925-300 hPa: tot(mean,eddy)',' | '.join(f'{n_} {r[k][0]:5.1f} ({r[k][1]:5.1f},{r[k][2]:5.1f})' for n_,k in(('run',"rr"),('ERAwind+runq','er'),('runwind+ERAq','re'),('ERA5','ee'))),'| 500hPa sd vn run/ERA %.1f/%.1f sd q %.2f/%.2f | 700 sd vn %.1f/%.1f q %.2f/%.2f'%(r['sd_vr'][3],r['sd_ve'][3],r['sd_qr'][3],r['sd_qe'][3],r['sd_vr'][2],r['sd_ve'][2],r['sd_qr'][2],r['sd_qe'][2]))
pickle.dump(tab,open(R+'_tmp/g6.pkl','wb'))
