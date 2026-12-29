"""TROP-1 (registered 30 Dec): 80 km old driver against ERA5 over the whole tropical belt"""
import re,math,numpy as np,warnings;warnings.simplefilter('ignore')
from scipy.interpolate import RegularGridInterpolator as RI
S='/tmp/claude-0/s5/';D0='/tmp/claude-0/disp/docs/diag/';s=open(D0+'lf1_drift.py').read().split("H=(12,24")[0]
i=s.index("ST=[");j=s.index("\n",i);s=s[:i]+"ST=[('cgh','cghlb',x) for x in('nivar','michaung','mandous','fengal','gaja')]"+s[j:];g={};exec(s,g);R=g['R']
cen=lambda a:{int(r[0]):(r[3]+r[1]/111.2,r[4]+r[2]/111.2/math.cos(math.radians(r[3]))) for r in a if np.isfinite(r).all()}
P=[925,850,700,500,300,200];la=np.arange(-28,45.);lo=np.arange(0,360.);LA,LO=np.meshgrid(la,lo,indexing='ij');ST=('nivar','michaung','mandous','fengal','gaja');HH=(0,24,48,72,96);DIF={};MOD={};ERA={}
for st in ST:
    m=np.load(f'{S}trop/trop1_{st}_lb.npz');e=np.load(f'{S}trop/belt_{st}.npz');lon=np.r_[m['lon'],360.];c8=cen(R[st]['g80']);bt={int(r[0]):(r[3],r[4]) for r in R[st]['r9'] if np.isfinite(r[3])}
    for h in HH:
        far=np.ones(LA.shape,bool)
        for c in(c8,bt):
            if h in c: far&=np.hypot((LO-c[h][1])*np.cos(np.radians(LA)),LA-c[h][0])*111.2>800
        A=np.full((3,6)+LA.shape,np.nan);B=A.copy()
        for x,k in enumerate('uvz'):
            for l,p in enumerate(P):
                a=m[k][h//6,l].astype(float);A[x,l]=RI((lon,m['lat']),np.r_[a,a[:1]])(np.stack([LO,LA],-1))
                b=e[f'{k}{p}'][h//6]*float(e[f'{k}{p}__scale'])+float(e[f'{k}{p}__off']);b=b[(e['lat']>=-28)&(e['lat']<=44)];B[x,l]=b/(9.80665 if k=='z' else 1)
        MOD[st,h],ERA[st,h]=A,B;d=A-B;d[:,:,~far]=np.nan;DIF[st,h]=d
def box(f,l,a,b,c,d,x=0):  # f = dict, levels l, lat a-b, lon c-d (area mean)
    J=(la>=a)&(la<=b);I=(lo>=c)&(lo<=d);w=np.cos(np.radians(la[J]))[:,None];q=np.nanmean(f[x][l],0)[J][:,I];k=np.isfinite(q);return np.nansum(q*w)/(w*k).sum()
M=[1,2,3]
if __name__=='__main__':
    for nm,c,d in(('40-160E',40,160),('all longitudes',0,360),('80-91E',80,91)):
        for h in HH[1:]:
            v=np.array([box(DIF[st,h],M,5,15,c,d) for st in ST]);print('u err 850-500 5-15N',nm,h,'h mean %.2f'%v.mean(),v.round(2),'<=-0.3 on',(v<=-.3).sum())
    X=((0,40),(40,60),(60,80),(80,100),(100,120),(120,140),(140,160),(160,220),(220,300),(300,360))
    for l,n in((M,'850-500'),([5],'200')):
        for h in(48,96):
            print('u err',n,h,'h; sectors',X)
            for a,b in((20,30),(10,20),(0,10),(-10,0),(-20,-10)): print('   lat',(a,b),[round(float(np.mean([box(DIF[st,h],l,a,b,c,d-1) for st in ST])),1) for c,d in X])
    J=(la>=8)&(la<=32);I=(lo>=80)&(lo<=95)
    def ridge(F):  # lowest latitude where 500 hPa zonal-mean u over 80-95E turns from east to west
        u=np.nanmean(F[0][3][J][:,I],1);y=la[J];k=[i for i in range(len(u)-1) if u[i]<0<=u[i+1]];return np.nan if not k else y[k[0]]-u[k[0]]/(u[k[0]+1]-u[k[0]])
    for h in HH: print('500 hPa ridge line',h,'h model',np.round([ridge(MOD[st,h]) for st in ST],1),'ERA5',np.round([ridge(ERA[st,h]) for st in ST],1))
    for h in HH[1:]: print('850 hPa v err 5S-5N 40-60E',h,round(float(np.mean([box(DIF[st,h],[1],-5,5,40,60,1) for st in ST])),2),'| 850 v err 5-15N 80-100E',round(float(np.mean([box(DIF[st,h],[1],5,15,80,100,1) for st in ST])),2),'| 200 v err 5-15N 80-100E',round(float(np.mean([box(DIF[st,h],[5],5,15,80,100,1) for st in ST])),2),'| 500 z err 20-30N, 10-20N, 0-10N at 70-110E',[round(float(np.mean([box(DIF[st,h],[3],a,a+10,70,110,2) for st in ST])),1) for a in(20,10,0)])
