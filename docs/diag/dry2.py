"""DRV-2 (25 Dec, exploratory): vapour, temperature and shear of the 80 km driver and the 9 km model against ERA5, same box."""
import sys,math,numpy as np,datetime as D
sys.path.insert(0,'/tmp/claude-0/disp/scripts/regional');import r5_era as R
S='/tmp/claude-0/s5/'
for nm in('gaja_2018','nivar_2020','mandous_2022','michaung_2023','fengal_2024'):
    s=nm.split('_')[0]
    for vd,tag in(('cghlb','now'),('dl75','DL75'),('gd_gifs2','v2'),('dv75','DV75')):
        L=np.load(f'{S}{vd}/lb_{s}.npz',allow_pickle=True);L={k:L[k] for k in('ps','Ak','Bk','u','v','T','q','lon','lat','t0','dt')};E=np.load(S+nm+'.npz',allow_pickle=True);et=list(E['times']);dec=lambda k,n:E[k][n]*float(E[k+'__scale'])+float(E[k+'__off']);LO,LA=np.meshgrid(L['lon'].astype(float),L['lat'].astype(float),indexing='ij');t0=D.datetime.strptime(str(L['t0']),'%Y-%m-%dT%H');b=(LA>8)&(LA<20)&(LO>80)&(LO<92);o=[]
        for h in(24,48,72,96):
            n=round(h*3600/float(L['dt']));e=et.index((t0+D.timedelta(hours=h)).strftime('%Y%m%d%H'));ps=L['ps'][n].astype(float);lp=np.log(np.maximum(.5*((L['Ak'][1:]+L['Ak'][:-1])[:,None,None]+(L['Bk'][1:]+L['Bk'][:-1])[:,None,None]*ps[None]),1));m={v:R.levels(L[v][n].astype(float),lp) for v in'uvTq'};x={v:np.stack([R.bil(E['lat'].astype(float),E['lon'].astype(float),dec(f'{v.lower()}{int(p/100)}',e),LA,LO) for p in R.P])*(1e-3 if v=='q' else 1) for v in'uvTq'}
            es=lambda T:611.2*np.exp(17.67*(T-273.15)/(T-29.65));rh=lambda z,k:(100*z['q'][k]*R.P[k]/(.622+.378*z['q'][k])/es(z['T'][k]))[b].mean();us=lambda z:(z['u'][0]-z['u'][4])[b].mean()
            o.append('%dh RH700 %.0f/%.0f RH500 %.0f/%.0f shear-u %.0f/%.0f T300 %+.1f'%(h,rh(m,3),rh(x,3),rh(m,2),rh(x,2),us(m),us(x),(m['T'][1]-x['T'][1])[b].mean()))
        print(s,tag,'|',' | '.join(o))
