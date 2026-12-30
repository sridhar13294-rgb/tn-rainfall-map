"""LAND-1: 5-15N wind error over sea / low land / high land and day/night for coarse Nivar runs. python land1.py RUN..."""
import sys,numpy as np;sys.path[:0]=['/tmp/claude-0/disp/docs/diag'];a_=sys.argv[1:];sys.argv=['x'];exec(open('/tmp/claude-0/disp/docs/diag/zon2.py').read().split("E_,wE,vE=bud")[0])
L_=np.load(S+'jet/lib_nivar.npz',allow_pickle=True);v2=[str(x) for x in L_['v2']];i=[k for k,x in enumerate(v2) if 'land' in x][0];j=[k for k,x in enumerate(v2) if 'geopotential' in x][0]
o=np.argsort(L_['lats']);sn=lambda F:RI((L_['lats'][o],np.r_[L_['lons'],360.]),np.c_[F[o],F[o][:,:1]])(np.stack([LA,LO],-1));lsm,hh=sn(L_['f2'][0,i].astype(float)),sn(L_['f2'][0,j].astype(float));hh=hh/9.81 if hh.max()>9e3 else hh
B_=(LA>=5)&(LA<=15);K={'sea':lsm<.2,'low land':(lsm>=.5)&(hh<500),'high land':(lsm>=.5)&(hh>=500)};E=era()
if __name__=='__main__':
    for r in a_:
        D=model(r)-E
        for n,k in K.items(): print('%-8s %-9s'%(r,n),' | '.join('%d hPa u '%p+' '.join('%+.1f'%np.nanmean(D[h][0,l][k&B_]) for h in range(1,9)) for l,p in((0,925),(1,850),(2,700))))
    for r in a_:
        D=model(r)-E;print(r,'850 hPa land mean 6-48 h',np.round([np.mean([np.nanmean(D[h][0,1][K[n]&B_]) for h in range(1,9)]) for n in('low land','high land')],2),'700',np.round([np.mean([np.nanmean(D[h][0,2][K[n]&B_]) for h in range(1,9)]) for n in('low land','high land')],2))
