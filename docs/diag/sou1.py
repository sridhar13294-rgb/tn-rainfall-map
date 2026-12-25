"""SOU-1 (registered 25 Dec): five-storm mean error of the 80 km driver on 5-degree tiles."""
import sys,numpy as np,datetime as D
sys.path.insert(0,'/tmp/claude-0/disp/scripts/regional');import r5_era as R
S='/tmp/claude-0/s5/';H=(24,48,72);acc={}
for vd in('cghlb','gd_gifs2'):
    for nm in('gaja_2018','nivar_2020','mandous_2022','michaung_2023','fengal_2024'):
        s=nm.split('_')[0];Z=np.load(f'{S}{vd}/lb_{s}.npz',allow_pickle=True);L={k:Z[k] for k in('ps','Ak','Bk','v','T','lon','lat','t0','dt','zs')};E=np.load(S+nm+'.npz',allow_pickle=True);et=list(E['times']);dec=lambda k,n:E[k][n]*float(E[k+'__scale'])+float(E[k+'__off']);LO,LA=np.meshgrid(L['lon'].astype(float),L['lat'].astype(float),indexing='ij');t0=D.datetime.strptime(str(L['t0']),'%Y-%m-%dT%H');er=lambda k,e:R.bil(E['lat'].astype(float),E['lon'].astype(float),dec(k,e),LA,LO)
        for h in H:
            n=round(h*3600/float(L['dt']));e=et.index((t0+D.timedelta(hours=h)).strftime('%Y%m%d%H'));ps=L['ps'][n].astype(float);lp=np.log(np.maximum(.5*((L['Ak'][1:]+L['Ak'][:-1])[:,None,None]+(L['Bk'][1:]+L['Bk'][:-1])[:,None,None]*ps[None]),1));ms=er('msl',e);ms=ms*100 if ms.mean()<2000 else ms
            f={'p':(R.slp(ps,L['T'][n].astype(float),L['zs'].astype(float))-ms)/100,'v':R.levels(L['v'][n].astype(float),lp)[4]-er('v850',e),'T':R.levels(L['T'][n].astype(float),lp)[3]-er('t700',e)}
            for k,x in f.items():
                for a in range(5,25,5):
                    for o in range(70,100,5):
                        m=(LA>=a)&(LA<a+5)&(LO>=o)&(LO<o+5)&(L['zs']<4000)
                        if m.sum(): acc.setdefault((vd,k,h,a,o),[]).append(x[m].mean())
for vd in('cghlb','gd_gifs2'):
    for k,t in(('p','sea-level pressure hPa'),('v','v 850 hPa m/s'),('T','T 700 hPa K')):
        for h in H:
            print('80 km',{'cghlb':'present','gd_gifs2':'v2'}[vd],t,h,'h; columns',[f'{o}E' for o in range(70,100,5)])
            for a in(20,15,10,5): print('   %2d-%2dN '%(a,a+5),' '.join('%5.1f'%np.mean(acc[vd,k,h,a,o]) if (vd,k,h,a,o) in acc else '    -' for o in range(70,100,5)))
