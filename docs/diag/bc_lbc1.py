import sys,os,json,numpy as np
sys.path[:0]=['/tmp/claude-0/wt/bc/scripts/regional','/tmp/claude-0/s5/vi1'];import r3d,r4phys,r5_link as L,vi2,vi1
S='/tmp/claude-0/s5/';IB={x['name'].upper():x for x in json.load(open('/tmp/claude-0/disp/data/cyclone/ibtracs_bob.json'))}
gr,mp,LON,LAT,_=L.domain(S+'sa1/reg_oro_etopo.npz');A=lambda x:np.asarray(x,np.float64);nd=np.minimum(np.minimum(np.arange(206),205-np.arange(206))[:,None],np.minimum(np.arange(188),187-np.arange(188))[None]);Zn=nd<5
R=lambda C,vx=None:L.to_regional(C,gr,LAT,LON,latv=mp['latv'],vortex=vx)
box=(float(LON.min()),float(LON.max()),float(LAT.min()),float(LAT.max()))
def cmp(s,b):
    c,d=r4phys.columns(s,gr),r4phys.columns(b,gr);w=np.hypot(A(c['u'])-A(d['u']),A(c['v'])-A(d['v']));p=np.abs(A(c['ps'])-A(d['ps']))/100;pm=A(d['pc']).mean((0,1))>3e4
    return [round(float(x),2) for x in(w[Zn][:,pm].max(),np.sqrt((w[Zn][:,pm]**2).mean()),p[Zn].max())]
for s in sys.argv[1:]:
    f=S+f'r5b2/lb_{s}.npz';f=f if os.path.exists(f) else S+f'r5b/lb_{s}.npz';z=np.load(f);K=('T','q','u','v','ps')
    D={k:z[k] for k in z.files if k not in K+('rain','sst','tl')};n96=int(97*3600/float(z['dt']))+2
    for k in K: D[k]=z[k][0:n96:3]   # hourly
    p=[q for q in IB[s.upper()]['pts'] if q[0]==str(D['t0'])][0];vx=dict(lat0=p[1],lon0=p[2],vmax_ms=p[3]*.5144,rmw_km=50.,kind=2)
    C=lambda n:L.lbc_columns(D,n);s2,aux=R(C(0),vx);o=aux['vi2']['off_deg'];b0,_=R(C(0));mv=vi2.LbcMove(C,3600.,len(D['ps']),p[1],p[2],o,box);b1,_=R(mv(C(0),0))
    r=dict(storm=s,d=[round(float(x),2) for x in mv.d],now=cmp(s2,b0),A=cmp(s2,b1))
    f=f'/tmp/claude-0/wt/bc/_tmp/glr_hr/{s}_'
    for m in(3,):
        if os.path.exists(f+f'{m}.npz'):
            g=dict(np.load(f+f'{m}.npz'));sg,ax=R(g,dict(vx,edge=1));bg,_=R(g);r[f'B{m}']=cmp(sg,bg);sg,_=R(g,vx);r[f'B{m}_noedge']=cmp(sg,bg);r[f'B{m}_shift']=round(ax['vi2']['shift_km'])
    print(json.dumps(r),flush=True)
    if 0:   # LBC-2 on the columns interpolated to the zone points, 850 hPa-level and lowest wind
        pts=np.where(Zn);la,lo=A(LAT)[pts][::7],A(LON)[pts][::7]
        def zone(c): return np.stack([L.bilinear(c['lat'],c['lon'],np.swapaxes(c[k],-1,-2),la,lo) for k in'uv'])
        a=[];b=[];used=0
        for n in range(73):
            c=C(n);m=mv(c,n);used+=m is not c;a.append(zone(c));b.append(zone(m))
        a,b=np.array(a),np.array(b);h=lambda x:float(np.sqrt((np.diff(x,axis=0)**2).mean()));mx=lambda x:float(np.abs(np.diff(x,axis=0)).max())
        print(s,'LBC-2 hourly change rms',round(h(a),3),round(h(b),3),'ratio',round(h(b)/h(a),2),'max',round(mx(a),2),round(mx(b),2),'finite',bool(np.isfinite(b).all()),'saves moved',used,'path',mv.p[::12].round(1).tolist(),flush=True)
