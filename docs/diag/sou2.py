"""SOU-2 (registered 26 Dec): level and growth of the southerly error at the north Bay coast."""
import sys,numpy as np,datetime as D
sys.path.insert(0,'/tmp/claude-0/disp/scripts/regional');import r5_era as R
S='/tmp/claude-0/s5/';A={};T={};G={}
for nm in('gaja_2018','nivar_2020','mandous_2022','michaung_2023','fengal_2024'):
    s=nm.split('_')[0];Z=np.load(f'{S}cghlb/lb_{s}.npz',allow_pickle=True);L={k:Z[k] for k in('ps','Ak','Bk','u','v','lon','lat','t0','dt','zs')};E=np.load(S+nm+'.npz',allow_pickle=True);et=list(E['times']);dec=lambda k,n:E[k][n]*float(E[k+'__scale'])+float(E[k+'__off']);LO,LA=np.meshgrid(L['lon'].astype(float),L['lat'].astype(float),indexing='ij');t0=D.datetime.strptime(str(L['t0']),'%Y-%m-%dT%H')
    for h in(0,6,12,18,24,48):
        n=round(h*3600/float(L['dt']));e=et.index((t0+D.timedelta(hours=h)).strftime('%Y%m%d%H'));ps=L['ps'][n].astype(float);lp=np.log(np.maximum(.5*((L['Ak'][1:]+L['Ak'][:-1])[:,None,None]+(L['Bk'][1:]+L['Bk'][:-1])[:,None,None]*ps[None]),1));b=(LA>=20)&(LA<25)&(LO>=85)&(LO<90)
        for c in'uv':
            m=R.levels(L[c][n].astype(float),lp);x=np.stack([R.bil(E['lat'].astype(float),E['lon'].astype(float),dec(f'{c}{int(p/100)}',e),LA,LO) for p in R.P]);A.setdefault((c,h),[]).append([(m[k]-x[k])[b].mean() for k in range(6)]);A.setdefault((c+'E',h),[]).append([x[k][b].mean() for k in range(6)])
            if c=='v' and h in(6,24): T.setdefault(('v2',h),[]).append(m[0]-x[0]);T.setdefault(('v3',h),[]).append(m[1]-x[1])
            if c=='v' and h==24: T.setdefault('v',[]).append(m[4]-x[4]);T['z']=L['zs'];T['LA'],T['LO']=LA,LO
print('levels',(R.P/100).astype(int))
for c in'vu':
    for h in(0,6,12,18,24,48): print(c,'%2d h error'%h,' '.join('%5.1f'%q for q in np.mean(A[c,h],0)),'| ERA5',' '.join('%5.1f'%q for q in np.mean(A[c+'E',h],0)),'| 850 by storm',' '.join('%5.1f'%q[4] for q in A[c,h]))
v=np.mean(T['v'],0);print('v850 error at 24 h (terrain m) by 2.5 deg tiles');cs=np.arange(75,100,2.5);print('        ',' '.join('%11.1f'%c for c in cs))
for a in np.arange(25,7,-2.5): print('%5.1fN '%a,' '.join(('%5.1f(%4.0f)'%(v[m].mean(),T['z'][m].mean())) if (m:=(T['LA']>=a)&(T['LA']<a+2.5)&(T['LO']>=c)&(T['LO']<c+2.5)).any() else '      -    ' for c in cs))
for q,nm_ in(('v2','200'),('v3','300')):
    for h in(6,24):
        v=np.mean(T[q,h],0);print('v error at',nm_,'hPa,',h,'h; columns 72.5E every 2.5')
        for a in np.arange(22.5,5,-2.5): print('%5.1fN '%a,' '.join('%5.1f'%v[m].mean() if (m:=(T['LA']>=a)&(T['LA']<a+2.5)&(T['LO']>=c)&(T['LO']<c+2.5)).any() else '    -' for c in np.arange(72.5,97.5,2.5)))
