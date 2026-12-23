"""full column inflow (ivt) and swirl: how do run and ERA5 EVOLVE relative to hour 0; and ERA5 daily rain near the storms"""
exec(open('/tmp/claude-0/wt/rain/_tmp/a.py').read());import pickle
def km(la,lo,c):return np.hypot(la-c[0],(lo-c[1])*np.cos(np.radians(c[0])))*111.2
for s,f in(('Nivar','nivar_2020'),('Michaung','michaung_2023'),('Fengal','fengal_2024')):
    z=np.load(R+f'_tmp/{f}.npz');print(s,'rain days',z['rain_days'],'times',z['times'][:2],z['times'][-1]);rr=z['rain'].astype(float)*float(z['rain__scale'])+float(z['rain__off']);la,lo=z['lat'].astype(float),z['lon'].astype(float);LO,LA=np.meshgrid(lo,la)
    l=s.lower();b=S+f'r5b2/lb_{l}.npz';b=b if os.path.exists(b) else S+f'r5b/lb_{l}.npz';L=np.load(b);t0=P(str(L['t0']));R0=score_f('base')[s]['rows'];g=L['rain'];gx,gy=L['lon'],L['lat'];GX,GY=np.meshgrid(gx,gy,indexing='ij')
    for i,d in enumerate(z['rain_days']):
        D=str(d);D=dt.datetime.strptime(D.replace('-','')[:8],'%Y%m%d');h0=(D-t0).total_seconds()/3600-21
        if h0<-3 or h0+24>99: continue
        m=lambda k:[r for r in R0 if h0<=r['h']<=h0+24 and r[k] is not None and (k!='glob' or r['glob'][0] is not None)];a=np.mean([r['ib'][:2] for r in m('ib')],0);c=np.mean([r['glob'][:2] for r in m('glob')],0)
        G=(g[int((h0+24)*3)]-g[max(int(h0*3),0)])*24/(h0+24-max(h0,0));print(f'   {D:%d %b} h{h0:.0f}-{h0+24:.0f}: mean rain mm/day within 300 / 600 km of the storm: ERA5 {rr[i][km(LA,LO,a)<300].mean():.0f} / {rr[i][km(LA,LO,a)<600].mean():.0f} | T170 {G[km(GY,GX,c)<300].mean():.0f} / {G[km(GY,GX,c)<600].mean():.0f}')
