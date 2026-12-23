"""forward global run on this machine: fw.py GRID STORM VARIANT HOURS"""
import sys,os,json,time,datetime as DT,numpy as np
R='/tmp/claude-0/wt/rain/';sys.path[:0]=[R+'scripts/cyclone/mm',R+'scripts/cyclone/analysis',R+'scripts/regional'];os.environ['R3D_X64']='0'
import mm2,landinit,r5_link as RL
grid,s,v,H=sys.argv[1],sys.argv[2],sys.argv[3],float(sys.argv[4]);t=time.time()
C=json.load(open(R+'data/cyclone/kaggle_cfg/lib84_cand2_sshr.json'))['variants'][0]['set'];opt=dict(base={},ifs=dict(phys_ifs=1.0,ke_noload=1.0),ifsq=dict(phys_ifs=1.0,ke_noload=1.0,q_adv=1.0,a_qcv=.8),vh1=dict(bl_vh=1),dt10={},diffx10=dict(diff_x=10.),noreloc={},ana=dict(ana_hr='/tmp/claude-0/s5/hric_fields.npz'))[v]
T0=dict(Nivar='2020-11-22T06',Michaung='2023-12-01T00',Mandous='2022-12-06T00',Fengal='2024-11-26T00',Gaja='2018-11-10T12')[s];g=DT.datetime.strptime(T0,'%Y-%m-%dT%H')
Z=np.load(R+'_tmp/lib5.npz');V3=[str(x) for x in Z['v3']];V2=[str(x) for x in Z['v2']];k=[str(x) for x in Z['times']].index(T0);ib={x['name'].upper():x for x in json.load(open(R+'data/cyclone/ibtracs_bob.json'))}[s.upper()]['pts'];p=[q for q in ib if q[0]==T0][0]
M=mm2.Model(grid,32,10.0 if v=='dt10' else 20.0,dict(C,**opt));F2=Z['f2'][k]
st,cr=M.init({a:Z['f3'][k,V3.index(a)] for a in V3},Z['levs'],Z['lats'],Z['lons'],F2[V2.index('surface_pressure')],F2[V2.index('geopotential_at_surface')]/9.80616,F2[V2.index('sea_surface_temperature')],F2[V2.index('land_sea_mask')],storm=None if v=='noreloc' else dict(lat=p[1],lon=p[2],vmax_kt=p[3] or 25.),when=g,**landinit.land_kwargs(F2,V2))
M.build(g);st=M.dfi(st);LB=RL.global_lbc(M,st,cr,H,every=int(round(3600/M.dt_s)));np.savez(R+f'_tmp/fw_{grid}_{s}_{v}.npz',**LB);print(grid,s,v,'finite',np.isfinite(LB['T']).all(),'dt',M.dt_s,'sec',round(time.time()-t),flush=True)
