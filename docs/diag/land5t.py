"""LAND-5b: 925-850 hPa layer temperature error and 2-3 surface numbers over land for coarse Nivar runs. python land5t.py RUN..."""
import sys;a_=sys.argv[1:];src=open('/tmp/claude-0/disp/docs/diag/land1.py').read().split("if __name__=='__main__':")[0].replace("a_=sys.argv[1:];","");exec(src)
e=B.e;kk=(e['lat']>=-28)&(e['lat']<=44)
def tlay(name,p1,p2):  # model T at levels -> mean of the two, against ERA5 thickness temperature
    z=np.load(S+f'jet/blm/{name}.npz');A,Bk=z['Ak'],z['Bk'];A=A*(100 if (A+Bk*1e3).max()<2e3 else 1);lon,lat=z['lon'].astype(float),z['lat'].astype(float);O=[]
    for i in range(9):
        ps=z['ps'][i].astype(float);ps=ps*(100 if ps.max()<2e3 else 1);q=z['q'][i].astype(float);q=q/1e3 if q.max()>.5 else q;Tv=z['T'][i].astype(float)*(1+.608*q);pf=A[:,None,None]+Bk[:,None,None]*ps;lo_=np.clip(np.minimum(pf[1:],p1*100)-np.maximum(pf[:-1],p2*100),0,None);w=np.where(lo_>0,np.log(np.minimum(pf[1:],p1*100.).clip(1)/np.maximum(pf[:-1],p2*100.).clip(1)),0);x=np.where(ps>p1*100,(w*Tv).sum(0)/np.maximum(w.sum(0),1e-9),np.nan)
        O.append(RI((np.r_[lon,360.+lon[0]],lat),np.r_[x,x[:1]],bounds_error=False)(np.stack([np.where(LO<lon[0],LO+360,LO),LA],-1)))
    return np.array(O)
def tera(p1,p2): g=lambda p:np.array([(e[f'z{p}'][i]*float(e[f'z{p}__scale'])+float(e[f'z{p}__off']))[kk] for i in range(9)]);return (g(p2)-g(p1))/287.05/np.log(p1/p2)
ld=lsm>=.5;ER={x:tera(*x) for x in((925,850),(850,700))}
for r in a_:
    for x in ER:
        D=tlay(r,*x)-ER[x];print('%-6s'%r,x,*['land %d..%d '%(a,b)+' '.join('%+.1f'%np.nanmean(D[h][ld&(LA>=a)&(LA<b)]) for h in range(9))+' |' for a,b in((-15,5),(5,15),(15,30))])
