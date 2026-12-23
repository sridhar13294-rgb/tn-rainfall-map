import sys,os,json;sys.argv=['x'];sys.path[:0]=['scripts/regional/tests','_tmp'];import t_pbl as P,numpy as np,io,contextlib
with contextlib.redirect_stdout(io.StringIO()): import trg as X
b=dict(phys_ifs=2,ke_noload=1,q_adv=1,a_qcv=.8)
for n in(75,32):
  for o in(b,dict(b,bl_lcl=0)):
    r,d=P.run('bomex',o,n,hours=3);O=d['o'];print(n,o.get('bl_lcl','cap'),'shallow by call',O['sh'][:12].astype(int).tolist(),'deep',O['dp'][:12].astype(int).tolist())
    for h in(0,1,3):
        k=min(int(h*3600/(252 if n==75 else 1200)),len(O['T'])-1);T,q=O['T'][k],O['q'][k];ps,pw,pc,*_=P.build('bomex',n);th=T/(pc/1e5)**(287.04/1004.6)
        thf=np.interp(X.z,d['z'][::-1],th[::-1]);qf=np.interp(X.z,d['z'][::-1],q[::-1]);tv=thf*(1+.61*qf);at=lambda a,x:float(np.interp(x,X.z,a))
        print('   h',h,'parcel (fine steps, 30 m start):',X.go(30,th=thf,q=qf),'thv-thv(100m) mK at 300/400/500/600:',[round(1e3*(at(tv,x)-at(tv,100))) for x in(300,400,500,600)],'q 30/300/500/600:',[round(1e3*at(qf,x),2) for x in(30,300,500,600)],'hbl %.0f'%O['hbl'][k])
