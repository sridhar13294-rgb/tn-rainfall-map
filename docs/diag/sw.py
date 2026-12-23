import sys,numpy as np
sys.path[:0]=['/tmp/claude-0/disp/scripts/regional'];import vi1,vi2
for f in('/tmp/claude-0/s5/r5b2/lb_gaja.npz','/tmp/claude-0/s5/glr/glr_gaja_lb.npz'):
    Z=np.load(f);L={k:Z[k][:145:18].astype(float) for k in('u','v','ps')};x,y=Z['lon'].astype(float),Z['lat'].astype(float);A,B=Z['Ak'],Z['Bk'];LA,LO=np.meshgrid(y,x);c=(12.7,90.2);o=[]
    for i in range(9):
        pb=A[:,None,None]+B[:,None,None]*L['ps'][i][None];C=dict(u=L['u'][i],v=L['v'][i],lon=x,lat=y,pb=pb);t,a,b=vi2.centre(C,*c,rmax=300. if i==0 else 250.);c=(a,b)
        lp=np.log(.5*(pb[1:]+pb[:-1]));X=np.log(5e4);j=np.clip((lp<X).sum(0)-1,0,len(lp)-2);T=lambda F,k:np.take_along_axis(F,k[None],0)[0];w=(X-T(lp,j))/(T(lp,j+1)-T(lp,j));D={k:(T(C[k],j)*(1-w)+T(C[k],j+1)*w)[None] for k in 'uv'}
        o.append((i*6,round(a,1),round(b,1),round(vi2.vt_mean(D,LA,LO,a,b,0),1),round(vi2.vt_mean(D,LA,LO,a,b,0,0,300),1)))
    print(f.split('/')[-1],'h,lat,lon,swirl500 75-300,0-300',o)
