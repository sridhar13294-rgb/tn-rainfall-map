"""DRY-3 (registered 27 Dec): RH and vapour of short global runs over 5-20N, 72-96E. usage: dry3.py base.npz run.npz ..."""
import sys,numpy as np
sys.path.insert(0,'/tmp/claude-0/disp/scripts/regional');import r5_era as R
def rh(f,h):
    Z=np.load(f,allow_pickle=True);n=round(h*3600/float(Z['dt']));ps=Z['ps'][n].astype(float);lp=np.log(np.maximum(.5*((Z['Ak'][1:]+Z['Ak'][:-1])[:,None,None]+(Z['Bk'][1:]+Z['Bk'][:-1])[:,None,None]*ps[None]),1));T,q=(R.levels(Z[k][n].astype(float),lp) for k in'Tq');LO,LA=np.meshgrid(Z['lon'],Z['lat'],indexing='ij');b=(LA>5)&(LA<20)&(LO>72)&(LO<96);es=611.2*np.exp(17.67*(T-273.15)/(T-29.65));P=R.P[:,None,None];return [(100*q*P/(.622+.378*q)/es)[k][b].mean() for k in range(6)]+[float((Z['rain'][n]-Z['rain'][0])[b].mean())]
B=sys.argv[1]
for h in(24,48):
    b=rh(B,h);print(h,'h RH at 200 300 500 700 850 925, rain mm | base',' '.join('%5.1f'%x for x in b))
    for f in sys.argv[2:]: print('   %-26s minus base'%f.split('/')[-1],' '.join('%+5.1f'%(x-y) for x,y in zip(rh(f,h),b)))
