"""NST-1 (registered 26 Dec): overshoot of the large-scale correction at the places logged by a run. usage: nst1.py <tag> <storm>"""
import sys,json,numpy as np,jax.numpy as jnp
sys.path.insert(0,'/tmp/claude-0/disp/scripts/regional');import r5_nudge,r5_era as R
S='/tmp/claude-0/s5/';tg,s=sys.argv[1:3]
Z=np.load(f'{S}cgh/cgh_{s}_rain.npz');LA,LO=Z['lat'].astype(float),Z['lon'].astype(float);nx,ny=LA.shape;L=np.load(f'{S}{"erblb" if tg=="ern" else "cgglb" if tg=="cgm" else "cghlb"}/lb_{s}.npz',allow_pickle=True)
J=json.load(open(f'{S}{tg}/{tg}_{s}.json'));dtp=252.;N=r5_nudge.Nudge(nx,ny,9.,np.array([20000.,50000.,70000.]),6.,dtp);print('modes',N.Q.shape[1],'fields axis',LA[0,0],LA[0,-1],LO[0,0],LO[-1,0])
lat1,lon1=L['lat'].astype(float),L['lon'].astype(float)
def drv(h):
    n=min(round(h*3600/float(L['dt'])),len(L['ps'])-1);ps=L['ps'][n].astype(float);lp=np.log(np.maximum(.5*((L['Ak'][1:]+L['Ak'][:-1])[:,None,None]+(L['Bk'][1:]+L['Bk'][:-1])[:,None,None]*ps[None]),1));o=[]
    for c in'uv':
        m=R.levels(L[c][n].astype(float),lp);o.append(np.stack([R.bil(lat1,lon1,m[k].T,LA,LO) for k in(0,2,3)],-1))
    return o
for p in J['snudge']['path']:
    h=p[0];hh=int(round(h/6)*6)
    if abs(h-hh)>.6 and h<78 or f'u850_{hh:03d}' not in Z.files or hh<6: continue
    cen=[tuple(p[i:i+2]) for i in range(1,len(p),2)];N.set(LA,LO,cen);W=np.asarray(N.W).reshape(nx,ny);U,V=[np.stack([Z[f'{c}{q}_{hh:03d}'].astype(float) for q in(200,500,700)],-1) for c in'uv'];BU,BV=drv(h)
    M=np.isfinite(U)&np.isfinite(BU);BU,BV,U,V=[np.where(M,x,0) for x in(BU,BV,U,V)];a,b=N(*[jnp.asarray(x,jnp.float32) for x in(U,V,BU,BV)]);cor=np.hypot(np.asarray(a)-U,np.asarray(b)-V)/np.asarray(N.aw);D=np.hypot(BU-U,BV-V)
    k=[(cor[...,i].max(),D[...,i][W>.5].max(),cor[...,i][W<.05].max() if (W<.05).any() else 0) for i in range(3)] if (W>.5).any() else [(0,1,0)]*3
    print('%5.1f h fitted share %.2f'%(h,W.mean()),'| overshoot 200/500/700 hPa',' '.join('%.2f'%(x/y) for x,y,_ in k),'| biggest correction m/s',' '.join('%.0f'%x for x,_,_ in k),'inside left-out area',' '.join('%.0f'%z for _,_,z in k),cen)
