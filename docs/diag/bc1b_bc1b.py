import json,os,sys,numpy as np
from scipy.interpolate import RegularGridInterpolator as RGI
from scipy.ndimage import uniform_filter
S='/tmp/claude-0/s5/';T='/tmp/claude-0/wt/bc/_tmp/'
sys.path.insert(0,T)
IB={x['name'].upper():x for x in json.load(open('/tmp/claude-0/disp/data/cyclone/ibtracs_bob.json'))}
P={'cmba':{**{s:S+f'cmba/cmba_{s}_rain.npz' for s in('nivar','michaung')},**{s:S+f'cmba2/cmba2_{s}_rain.npz' for s in('mandous','fengal','gaja')}},
 'vi1':{s:S+f'vi1g/vi1_{s}_rain.npz' for s in('nivar','michaung','mandous','fengal','gaja')},
 'hric':{'nivar':S+'hric/hric_nivar_rain.npz','michaung':T+'hric_michaung_rain.npz'},'hrvi':{'nivar':S+'hrvi/hrvi_nivar_rain.npz','michaung':T+'hrvi_michaung_rain.npz'}}
def lbf(s): f=S+f'r5b2/lb_{s}.npz'; return f if os.path.exists(f) else S+f'r5b/lb_{s}.npz'
F={'cmba':S+'cmba2/final_sc2.json','vi1':S+'vi1g/final_sc2.json','hric':S+'hric/final_sc2.json','hrvi':S+'hrvi/final_sc2.json'}
if os.path.exists(T+'hric2.json'):F['hric']=T+'hric2.json'
if os.path.exists(T+'hrvi2.json'):F['hrvi']=T+'hrvi2.json'
ROW={r:json.load(open(F[r]))['storms'] for r in P}
GL={}
def glob(s):
    """6-hourly global fields on 9 km points"""
    if s in GL: return GL[s]
    c=T+f'glob_{s}.npz'
    z=np.load(P['vi1'][s]); la,lo=z['lat'],z['lon']
    if not os.path.exists(c):
        L=np.load(lbf(s)); u,v,TT,ps,rn=(L[k] for k in('u','v','T','ps','rain')); Ak,Bk=L['Ak'],L['Bk']; o={}; dt=float(L['dt'])
        g=lambda A:RGI((L['lon'],L['lat']),A,bounds_error=False,fill_value=None)((lo,la)).astype(np.float32)
        h=0
        while int(round(h*3600/dt))<ps.shape[0]:
            k=int(round(h*3600/dt)); pb=Ak[:,None,None]+Bk[:,None,None]*ps[k]; pc=.5*(pb[1:]+pb[:-1]); lp=np.log(pc)
            o[f'mslp_{h:03d}']=g(ps[k]*np.exp(9.80616*L['zs']/(287.04*(TT[k,-1]+.0065*L['zs']/2))))/100
            o[f'rain_{h:03d}']=g(rn[k]); o[f'u1_{h:03d}']=g(u[k,-1]); o[f'v1_{h:03d}']=g(v[k,-1])
            for p in(85000.,70000.,50000.,30000.,20000.):
                x=np.log(p); i=np.clip((lp<x).sum(0)-1,0,lp.shape[0]-2); a=np.take_along_axis(lp,i[None],0)[0]; b=np.take_along_axis(lp,i[None]+1,0)[0]; w=np.clip((x-a)/(b-a),0,1)
                for n,A in(('u',u[k]),('v',v[k])): q=np.take_along_axis(A,i[None],0)[0]; r=np.take_along_axis(A,i[None]+1,0)[0]; o[f'{n}{int(p/100)}_{h:03d}']=g(q+w*(r-q))
            h+=6
        np.savez(c,**o)
    GL[s]=dict(np.load(c)); return GL[s]
def storm_rows(r,s):
    k={x.lower():x for x in ROW[r]}; return {q['h']:q for q in ROW[r][k[s]]['rows']} if s in k else {q['h']:q for q in ROW['cmba'][s.capitalize()]['rows']}
def dist(la,lo,c): return 111.2*np.hypot(la-c[0],(lo-c[1])*np.cos(np.radians(c[0])))
def ndist(sh):
    a,b=np.arange(sh[0]),np.arange(sh[1]); return np.minimum(np.minimum(a,sh[0]-1-a)[:,None],np.minimum(b,sh[1]-1-b)[None])
