exec(open('/tmp/claude-0/wt/rain/_tmp/a.py').read());import pickle
sys.path.insert(0,R+'scripts/regional');import rain_product as rp
rows=pickle.load(open(R+'_tmp/rows.pkl','rb'))
def km(la,lo,c):return np.hypot(la-c[0],(lo-c[1])*np.cos(np.radians(c[0])))*111.2
print('land-only, IMD cells: mean rain mm/day by ring about own centre, 24 h days; centre at mid-day. (ratio model/obs over rings where both have >=20 cells)')
RG=((0,100),(100,200),(200,300),(300,500))
for s in ST:
    L,I=load(s);t0=P(str(L['t0']));gx,gy=L['lon'].astype(float),L['lat'].astype(float);LX,LY=np.meshgrid(I['lon'].astype(float),I['lat'].astype(float),indexing='ij')
    for tag in('base','vi1'):
        z=np.load(runf(tag,s));x,y=z['lon'][:,0].astype(float),z['lat'][0].astype(float);LM=np.load(S+'land_ref_era5.npz')['land']>.5;X,Y=np.meshgrid(x,y,indexing='ij')
        in_=(X>75.9)&(X<80.6)&(Y>8)&(Y<20)&LM
        for q in rows:
            if q['tag']!=tag or q['s']!=s or q['obsmean']<4: continue
            he=(P(q['d']+'T03')-t0).total_seconds()/3600;A=rp.day_reg(z,he);n=lambda h:min(int(round(h*3)),len(L['rain'])-1);g=(L['rain'][n(he)]-L['rain'][n(he-24)]).astype(float)
            o=I['rain'][list(I['days']).index(q['d'])].T.astype(float);ok=np.isfinite(o);gc=(q['ibp'][0]-q['offg'][0],q['ibp'][1]-q['offg'][1])
            def rg(la,lo,F,m,c):
                d=km(la,lo,c);v=[]
                for a,b in RG:
                    w=m&(d>=a)&(d<b)&np.isfinite(F);v.append(round(float(F[w].mean()),0) if w.sum()>=8 else np.nan)
                return v
            gi=RGI((gx,gy),g)((X,Y))
            print(tag,s[:5],q['d'][5:],'OBS @%.1fN%.1fE'%q['ibp'],rg(LY,LX,o,ok,q['ibp']),'9km @%.1f %.1f'%q['modp'],rg(Y,X,A,in_,q['modp']),*(('GLOB @%.1f %.1f'%gc,rg(Y,X,gi,in_,gc)) if tag=='base' else ()))
