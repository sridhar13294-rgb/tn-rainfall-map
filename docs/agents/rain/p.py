exec(open('/tmp/claude-0/wt/rain/_tmp/a.py').read());import pickle
sys.path.insert(0,R+'scripts/regional');import rain_product as rp
rows=pickle.load(open(R+'_tmp/rows.pkl','rb'));RR=(0,50,100,150);WW=(0,.25,.5,.75,1);RP=(50,100,150,200);F=[]
for s in ST:
    L,I=load(s);t0=P(str(L['t0']));gx,gy=L['lon'].astype(float),L['lat'].astype(float)
    for tag in('base','vi1'):
        z=np.load(runf(tag,s));x,y=z['lon'][:,0].astype(float),z['lat'][0].astype(float);d9=rp.grids(x,y);X,Y=np.meshgrid(x,y,indexing='ij')
        for q in rows:
            if q['tag']!=tag or q['s']!=s: continue
            he=(P(q['d']+'T03')-t0).total_seconds()/3600;A=rp.day_reg(z,he);n=lambda h:min(int(round(h*3)),len(L['rain'])-1);g=(L['rain'][n(he)]-L['rain'][n(he-24)]).astype(float)
            e=dict(tag=tag,s=s,d=q['d'],lf=q['lfday'],obs=q['obs'],g=rp.by_district(rp.to_cells(gx,gy,g)));g9=RGI((gx,gy),g,bounds_error=False,fill_value=None)((X,Y))
            for r_ in RR: e['a',r_]=rp.by_district(rp.to_cells(x,y,rp.nbh(A,d9,r_)))
            for t in(15.6,64.5):
                for r_ in RP:
                    for nm,f in(('r',A),('g',g9)): e['p',nm,t,r_]=np.clip(rp.by_district(rp.to_cells(x,y,rp.nbh((f>=t).astype(float),d9,r_))),0,1)
            F.append(e)
pickle.dump(F,open(R+'_tmp/F.pkl','wb'))
