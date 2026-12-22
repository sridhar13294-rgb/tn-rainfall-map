exec(open('/tmp/claude-0/wt/rain/_tmp/a.py').read())
W=lambda z,h:(0.5*(z['rain_%03d'%(h-3)].astype(float)+z['rain_%03d'%(h+3)]))
rows=[];kd=np.array([[np.mean(CE[CE[:,2]==k,1]),np.mean(CE[CE[:,2]==k,0])] for k in range(ND)])
dkm=lambda la,lo,a,o:np.hypot(la-a,(lo-o)*np.cos(np.radians(a)))*111.2
def move(x,y,F,dla,dlo):
    # content moved by (+dla,+dlo): new(p)=F(p-d); outside -> nan
    X,Y=np.meshgrid(x-dlo,y-dla,indexing='ij');return RGI((x,y),F,bounds_error=False,fill_value=np.nan)((X,Y))
def coarse(z,x,y,F,L):
    # area mean of 9 km points in each 0.70 deg global cell
    gx,gy=L['lon'].astype(float),L['lat'].astype(float);h=.3515625
    X,Y=np.meshgrid(x,y,indexing='ij');i=np.round((X-gx[0])/(2*h)).astype(int);j=np.argmin(np.abs(Y[...,None]-gy),-1)
    n=np.zeros((gx.size,gy.size));a=n.copy();np.add.at(n,(i,j),np.isfinite(F));np.add.at(a,(i,j),np.nan_to_num(F));o=np.where(n>=20,a/np.maximum(n,1),np.nan);return gx,gy,o
def scr(o,m):
    k=np.isfinite(o)&np.isfinite(m);h=(o>=64.5)&k
    return dict(c=cor(o,m),mean=np.nanmean(m[k]),n=int(k.sum()),hit=((m>=64.5)&h).sum()/max(h.sum(),1),nh=int(h.sum()),fa=int(((m>=64.5)&~h&k).sum()))
for tag in('base','vi1'):
    SC=score_f(tag)
    for s in ST:
        L,I=load(s);t0=P(str(L['t0']));z=np.load(runf(tag,s));x,y=z['lon'][:,0].astype(float),z['lat'][0].astype(float);gx,gy=L['lon'].astype(float),L['lat'].astype(float)
        hm=max(int(k[5:]) for k in z.files if k.startswith('rain_'))
        z={k:z[k] for k in z.files if k.startswith('rain_')};z['rain_000']=np.zeros((x.size,y.size))
        R0=SC[s]['rows'];ib={(P(p[0])-t0).total_seconds()/3600:(p[1],p[2]) for p in IB[s.upper()]['pts']}
        rt=0
        def off(kind,h):
            # best track minus model at the nearest valid time <= h
            c=[(r['h'],ib[r['h']][0]-r[kind][0],ib[r['h']][1]-r[kind][1]) for r in R0 if r['h'] in ib and r[kind][0] is not None]
            if not c: return 0.,0.
            q=min(c,key=lambda t:abs(t[0]-h));return q[1:]
        g=lambda h:L['rain'][min(int(round(h*3600/1200)),len(L['rain'])-1)].astype(float)
        lf=SC[s]['landfall_ib'];rd=SC[s].get('rain_day')
        for d in I['days']:
            he=int((P(str(d)+'T03')-t0).total_seconds()/3600);hs=he-24
            if hs<21 or he+3>hm and he-3>hm: continue
            o=dist(I['lon'].astype(float),I['lat'].astype(float),I['rain'][list(I['days']).index(d)].T.astype(float))
            if np.nanmean(o)<1: continue
            q=dict(tag=tag,s=s,d=str(d),lfday=str(d)==rd,obs=o,obsmean=float(np.nanmean(o)))
            r6=lambda h:min(max(int(round(h/6))*6,6),hm);A=z['rain_%03d'%r6(he)].astype(float)-z['rain_%03d'%r6(hs)]
            q['rS']=dist(x,y,A);q['gS']=dist(gx,gy,g(he)-g(hs))
            if he+3<=hm:
                Aw=W(z,he)-W(z,hs)
            else: Aw=z['rain_%03d'%hm].astype(float)-W(z,hs)
            q['rW']=dist(x,y,Aw)
            # position: slices h->h+6 between hs-3 and he+3 with weights
            def pos(kind,xx,yy,acc,h0s):
                T=np.zeros((xx.size,yy.size))
                for h0,w in h0s:
                    T=T+w*move(xx,yy,acc(h0+6)-acc(h0),*off(kind,h0+3))
                return T
            sl=[(h,1.0 if h not in(hs-3,he-3) else .5) for h in range(hs-3,he,6)]
            acc=lambda h:z['rain_%03d'%min(max(h,0),hm)].astype(float)
            Ap=pos('reg',x,y,acc,sl);q['rP']=dist(x,y,Ap)
            q['gP']=dist(gx,gy,pos('glob',gx,gy,g,sl))
            gx_,gy_,C=coarse(z,x,y,Aw,L);q['rC']=dist(gx,gy,C);_,_,C=coarse(z,x,y,Ap,L);q['rPC']=dist(gx,gy,C)
            # timing best
            bt=[]
            for dt_ in range(-24,25,6):
                a,b=hs+dt_,he+dt_
                bt.append((cor(o,dist(x,y,W(z,b)-W(z,a))) if a>=3 and b+3<=hm else np.nan, cor(o,dist(gx,gy,g(b)-g(a))) if a>=0 and b*3<len(L['rain']) else np.nan))
            q['T']=np.array(bt)
            # best rigid shift
            bs=[-9,0,0],[-9,0,0]
            for a in np.arange(-3,3.01,.5):
                for b in np.arange(-3,3.01,.5):
                    for n,(xx,yy,F) in enumerate(((x,y,Aw),(gx,gy,g(he)-g(hs)))):
                        c=cor(o,dist(xx-0,yy,F) if a==b==0 else dist(xx+b,yy+a,F))
                        if c>bs[n][0]: bs[n][:]=[c,a,b]
            q['BS']=bs
            q['offr']=off('reg',he-12);q['offg']=off('glob',he-12)
            ibp=ib.get(min(ib,key=lambda h:abs(h-(he-12))));q['ibp']=ibp;q['modp']=(ibp[0]-q['offr'][0],ibp[1]-q['offr'][1])
            rows.append(q)
import pickle;pickle.dump(rows,open(R+'_tmp/rows.pkl','wb'))
f=lambda v:'  nan' if not np.isfinite(v) else '%5.2f'%v
print('tag storm day LF obs | global, 9km as scored, W, P, C(0.7), P+C, global P | mean obs g r | bestshift r(c,dlat,dlon) g | off r | besttime r g')
for q in rows:
    o=q['obs'];c=lambda k:f(cor(o,q[k]))
    print(q['tag'],q['s'][:5],q['d'][5:],'*' if q['lfday'] else ' ',c('gS'),c('rS'),c('rW'),c('rP'),c('rC'),c('rPC'),c('gP'),'| %5.1f %5.1f %5.1f |'%(q['obsmean'],np.nanmean(q['gS']),np.nanmean(q['rW'])),['%.2f %.1f %.1f'%tuple(b) for b in q['BS']],'off %.1f %.1f g %.1f %.1f'%(*q['offr'],*q['offg']),'T %.2f@%d %.2f@%d'%(np.nanmax(q['T'][:,0]),np.nanargmax(q['T'][:,0])*6-24,np.nanmax(q['T'][:,1]),np.nanargmax(q['T'][:,1])*6-24))
