"""BLM-L (registered 30 Dec): all-longitude mean wind errors of coarse runs with/without bl_mom, Nivar start"""
import os,sys,numpy as np
from scipy.interpolate import RegularGridInterpolator as RI
S='/tmp/claude-0/s5/';e=np.load(S+'trop/belt_nivar.npz');P=[925,850,700,500,300,200];la=np.arange(-28.,45);cs=np.cos(np.radians(la))
dec=lambda k,n:np.array([e[f'{k}{p}'][n]*float(e[f'{k}{p}__scale'])+float(e[f'{k}{p}__off']) for p in P])
def load(f):
    z=dict(np.load(f))
    if z['u'].shape[1]==6: return z
    A,B=z['Ak'],z['Bk'];A=A*(100 if (A+B*1e3).max()<2e3 else 1);o={k:[] for k in 'uv'}
    for i in range(z['ps'].shape[0]):
        ps=z['ps'][i].astype(float);ps=ps*(100 if ps.max()<2e3 else 1);pf=A[:,None,None]+B[:,None,None]*ps;pm=.5*(pf[1:]+pf[:-1])
        for k in 'uv':
            F=z[k][i].astype(float);r=[]
            for p in P:
                j=np.clip((pm<p*100).sum(0),1,pm.shape[0]-1)[None];g=lambda a,j:np.take_along_axis(a,j,0)[0];l1,l2=g(np.log(pm),j-1),g(np.log(pm),j);a1,a2=g(F,j-1),g(F,j);r.append(np.where(ps>p*100,a1+(a2-a1)*(np.log(p*100.)-l1)/(l2-l1),np.nan))
            o[k].append(r)
    z['ulow'],z['vlow']=z['u'][:,-1],z['v'][:,-1];z.update({k:np.array(v) for k,v in o.items()});return z
def bar(z,k,n):  # zonal mean on la
    a=np.nanmean(z[k][n],1);return np.array([np.interp(la,z['lat'],x) for x in a])
bd=lambda a,x,y:(a[...,(la>=x)&(la<=y)]*cs[(la>=x)&(la<=y)]).sum(-1)/cs[(la>=x)&(la<=y)].sum()
elat=e['lat'];era=lambda k,n:np.nanmean(dec(k,n),-1)[:,(elat>=-28)&(elat<=44)]
def tab(runs):
    R={}
    for nm,f in runs:
        z=load(f);J=abs(z['lat'])<=20;r=z['rain'].astype(float)
        for h in(24,48):
            n=h//6;du=bar(z,'u',n)-era('u',n);dv=bar(z,'v',n)-era('v',n);R[nm,h]=(bd(du[0],-20,20),bd(du[1:4],5,15).mean());print('%-9s %2d h 925 20S-20N %+.2f | 850-500 5-15N %+.2f | [v] 925 5-15N %+.2f | u by level 5-15N'%((nm,h)+R[nm,h]+(bd(dv[0],5,15),)),bd(du,5,15).round(2),'rain %.1f'%(r[n]-r[0])[:,J].mean() if h==48 else '')
    return R
if __name__=='__main__':
    if len(sys.argv)>1: tab([(x,S+f'jet/blm/{x}.npz') for x in sys.argv[1:]])
    else: tab([('T170 old',S+'trop/trop1_nivar_lb.npz'),('T42 old',S+'jet/blm/base.npz'),('T42 mom',S+'jet/blm/mom.npz')])
