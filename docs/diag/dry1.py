"""DRY-1 (registered 25 Dec): water budget of the sea box 8-18N, 82-91E (mm/day over the box)."""
import numpy as np,math,datetime as D
from scipy.interpolate import RegularGridInterpolator as RGI
S='/tmp/claude-0/s5/';a0,a1,o0,o1=8.,18.,82.,91.;M=111200.;ya=np.linspace(a0,a1,41);xo=np.linspace(o0,o1,37);YA,XO=np.meshgrid(ya,xo,indexing='ij');cw=np.cos(np.radians(YA));AREA=(o1-o0)*M*(a1-a0)*M*np.cos(np.radians(ya)).mean()
def smp(la,lo,F,A,O):
    if la[0]>la[-1]: la,F=la[::-1],F[::-1]
    return RGI((la,lo),F)(np.stack([np.ravel(A),np.ravel(O)],-1)).reshape(np.shape(A))
def flux(la,lo,U,V):
    dy=(a1-a0)*M;W=smp(la,lo,U,ya,np.full(41,o0)).mean()*dy;E=-smp(la,lo,U,ya,np.full(41,o1)).mean()*dy;So=smp(la,lo,V,np.full(37,a0),xo).mean()*(o1-o0)*M*math.cos(math.radians(a0));N=-smp(la,lo,V,np.full(37,a1),xo).mean()*(o1-o0)*M*math.cos(math.radians(a1));return np.array([W,E,So,N])/AREA*86400
mean=lambda la,lo,F:(smp(la,lo,F,YA,XO)*cw).sum()/cw.sum()
for nm in('gaja_2018','nivar_2020','mandous_2022','michaung_2023','fengal_2024'):
    s=nm.split('_')[0];t0=D.datetime.strptime(str(np.load(f'{S}cghlb/lb_{s}.npz',allow_pickle=True)['t0']),'%Y-%m-%dT%H');E=np.load(S+nm+'.npz',allow_pickle=True);et=list(E['times']);dec=lambda k,n:E[k][n]*float(E[k+'__scale'])+float(E[k+'__off']);Z=np.load(f'{S}cgh/cgh_{s}_rain.npz');la9,lo9=Z['lat'].astype(float),Z['lon'].astype(float);la9,lo9=(la9[0],lo9[:,0]) if la9.ndim==2 else (la9,lo9);g=lambda k,h:Z[f'{k}_{h:03d}'].astype(float).T
    ix=lambda h:et.index((t0+D.timedelta(hours=h)).strftime('%Y%m%d%H'));el,eo=E['lat'].astype(float),E['lon'].astype(float);RD=[str(x) for x in E['rain_days']]
    if s=='gaja': print('rain days',RD[:3],'mean rain field',dec('rain',4).mean() if 'rain__scale' in E.files else E['rain'][4].mean(),'ivtu mean',dec('ivtu',9).mean(),'9 km',g('ivtu',24).mean())
    print('==',s,'mm/day: west east south north | evap | rain | vapour change || remainder')
    for h0,h1 in((6,48),(48,96),(6,96)):
        H=list(range(h0,h1+1,6));w=np.ones(len(H));w[[0,-1]]=.5;w/=w.sum();d=(h1-h0)/24
        F9=sum(a*flux(la9,lo9,g('ivtu',h),g('ivtv',h)) for a,h in zip(w,H));ev=(mean(la9,lo9,g('evap',h1))-mean(la9,lo9,g('evap',h0)))/d;r9=(mean(la9,lo9,g('rain',h1))-mean(la9,lo9,g('rain',h0)))/d;s9=(mean(la9,lo9,g('cwv',h1))-mean(la9,lo9,g('cwv',h0)))/d
        FE=sum(a*flux(el,eo,dec('ivtu',ix(h)),dec('ivtv',ix(h))) for a,h in zip(w,H));sE=(mean(el,eo,dec('tcwv',ix(h1)))-mean(el,eo,dec('tcwv',ix(h0))))/d
        rr=0;tot=0
        for h in range(h0,h1,6):
            k=(t0+D.timedelta(hours=h+3)).strftime('%Y%m%d');k=k if k in RD else (t0+D.timedelta(hours=h+3)).strftime('%Y-%m-%d')
            if k in RD: rr+=mean(el,eo,dec('rain',RD.index(k)) if 'rain__scale' in E.files else E['rain'][RD.index(k)].astype(float));tot+=1
        rE=rr/max(tot,1);f=lambda x:' '.join('%6.1f'%q for q in x)
        print('%2d-%2d h  9 km %s | %4.1f | %5.1f | %5.1f || %4.1f'%(h0,h1,f(F9),ev,r9,s9,F9.sum()+ev-r9-s9));print('        ERA5 %s | %4.1f*| %5.1f | %5.1f   (sum in: 9 km %.1f, ERA5 %.1f)'%(f(FE),sE+rE-FE.sum(),rE,sE,F9.sum(),FE.sum()))
