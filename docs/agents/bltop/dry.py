import sys;sys.argv=['x'];sys.path[:0]=['scripts/regional/tests'];import t_pbl as P,numpy as np
for n in(75,32):
    r,d=P.run('dry',{},n);z=d['z'][::-1];pi=None;ps,pw,pc,*_=P.build('dry',n)
    for h in(3,6):
        k=int(h*3600/(252 if n==75 else 1200))-1;th=(d['o']['T'][k]/(pc/1e5)**(P.RD/P.CP))[::-1];m=(z>100)&(z<400);ml=th[m].mean();zi=np.interp(ml+.25,th[z>300],z[z>300]);g=np.gradient(th,z);j=np.argmax(np.where(z<2500,g,0))
        print(n,h,'h  mixed-layer theta %.2f, depth (theta_ml+0.25 K) %.0f, max gradient at %.0f, analytic %.0f, theta analytic %.2f; surface layer excess %.2f'%(ml,zi,z[j],(2*1.4*.06*h*3600/4e-3)**.5,297+4e-3*(2*1.4*.06*h*3600/4e-3)**.5/1.0*(1-.2/1.4*1.0),th[0]-ml),'hbl %.0f'%d['o']['hbl'][k])
r,d=P.run('bomex',{'sh_cmt':1},75);print('shallow on/off by call',d['o']['sh'].astype(int).tolist());print('Mb',np.round(d['o']['Mb'][4::5],3).tolist())
