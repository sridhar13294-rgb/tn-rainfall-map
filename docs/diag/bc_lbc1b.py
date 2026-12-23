src=open('/tmp/claude-0/wt/bc/_tmp/lbc1.py').read();exec(src.split("for s in sys.argv[1:]:")[0])
import subprocess
subprocess.run('cd /tmp/claude-0/wt/bc; mkdir -p _tmp/old45; git show 45eb387cb:scripts/regional/r5_link.py > _tmp/old45/r5_link_o.py',shell=True)
for s in sys.argv[1:]:
    f=S+f'r5b2/lb_{s}.npz';f=f if os.path.exists(f) else S+f'r5b/lb_{s}.npz';z=np.load(f);K=('T','q','u','v','ps')
    D={k:z[k] for k in z.files if k not in K+('rain','sst','tl')}
    for k in K:D[k]=z[k][:1]
    p=[q for q in IB[s.upper()]['pts'] if q[0]==str(D['t0'])][0];v=dict(lat0=p[1],lon0=p[2],vmax_ms=p[3]*.5144,rmw_km=50.,kind=2);C=L.lbc_columns(D,0)
    s0,_=R(C,v);s2,aux=R(C,dict(v,edge=1));mv=vi2.LbcMove(lambda n:C,3600.,1,p[1],p[2],aux['vi2']['off_deg'],box);b0,_=R(C);b1,_=R(mv(C,0))
    c=r4phys.columns(s2,gr);d=vi1.dist_km(A(LAT),A(LON),p[1],p[2]);sp=np.hypot(A(c['u'][...,0]),A(c['v'][...,0]));mu=np.where(d<200,A(s2['mu']),9e9)
    print(json.dumps(dict(storm=s,now=cmp(s0,b0),A=cmp(s2,b1),vmax_ratio=round(float(sp[d<200].max()/v['vmax_ms']),2),low_km=round(float(d.ravel()[mu.argmin()]),1))),flush=True)
    if s=='fengal':
        import importlib.util as iu;sys.path.insert(0,'/tmp/claude-0/wt/bc/_tmp/old45');h=iu.spec_from_file_location('vi2','/tmp/claude-0/wt/bc/_tmp/old45/vi2.py')
        subprocess.run('cd /tmp/claude-0/wt/bc; git show 45eb387cb:scripts/regional/vi2.py > _tmp/old45/vi2.py',shell=True);o=iu.module_from_spec(h);h.loader.exec_module(o);new=sys.modules['vi2'];sys.modules['vi2']=o
        import r5_link_o as LO_;so,_=LO_.to_regional(C,gr,LAT,LON,latv=mp['latv'],vortex=v);sys.modules['vi2']=new;print('unset vs 45eb387cb VI-2 start max diff',max(float(np.abs(A(so[k])-A(s0[k])).max()) for k in so),flush=True)
