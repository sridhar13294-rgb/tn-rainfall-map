import os,sys,json,datetime as dt,numpy as np,glob,warnings
warnings.filterwarnings('ignore')
from scipy.interpolate import RegularGridInterpolator as RGI
from scipy import ndimage as ndi
R='/tmp/claude-0/wt/rain/';S='/tmp/claude-0/s5/'
G=json.load(open(R+'data/geo.json'));CE=np.array([[c[0],c[1],c[2]] for c in G['cells']],float);ND=len(G['d'])
IB={x['name'].upper():x for x in json.load(open(R+'data/cyclone/ibtracs_bob.json'))}
P=lambda s:dt.datetime.strptime(s,'%Y-%m-%dT%H')
ST=['Nivar','Michaung','Mandous','Fengal','Gaja']
def dist(x,y,F):
    f=RGI((x,y),F,bounds_error=False,fill_value=np.nan)(CE[:,:2]);return np.array([np.nanmean(f[CE[:,2]==k]) for k in range(ND)])
def load(s):
    l=s.lower();b=S+f'r5b2/lb_{l}.npz';b=b if os.path.exists(b) else S+f'r5b/lb_{l}.npz'
    z=np.load(b);I=np.load(glob.glob(R+f'data/cases/{l}_*/imd_rain.npz')[0])
    L={k:z[k] for k in('rain','lat','lon','t0','dt','land','zs')};return L,{k:I[k] for k in I.files}
def runf(tag,s):
    l=s.lower();c=[S+'cmba2/cmba2_%s_rain.npz'%l]+[p for p in glob.glob(S+'cmba/*%s*rain.npz'%l)] if tag=='base' else [S+f'vi1g/vi1_{l}_rain.npz']
    return next((p for p in c if os.path.exists(p)),None)
def score_f(tag):
    return json.load(open(S+('cmba2' if tag=='base' else 'vi1g')+'/final_sc2.json'))['storms']
def cor(a,b):
    m=np.isfinite(a)&np.isfinite(b);return np.corrcoef(a[m],b[m])[0,1] if m.sum()>=20 and a[m].std()>0 and b[m].std()>0 else np.nan
