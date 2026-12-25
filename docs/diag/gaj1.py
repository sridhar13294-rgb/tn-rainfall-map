"""GAJ-1 (registered 25 Dec): surroundings of the 9 km storm against the real one's."""
s=open('/tmp/claude-0/disp/docs/diag/slow1.py').read();exec(s[:s.index("FT=[]")])
def ringmean(F,la,lo,c,a,b):
    X=(lo-c[1])*math.cos(math.radians(c[0]))*111.2;Y=(la-c[0])*111.2;r=np.hypot(X,Y);return float(np.nanmean(F[(r>=a)&(r<b)]))
def rh(q,T,p):
    es=611.2*np.exp(17.67*(T-273.15)/(T-29.65));return 100*q*p/(.622+.378*q)/es
for nm in('gaja_2018','nivar_2020','mandous_2022'):
    s=nm.split('_')[0];L=np.load(f'{S}cghlb/lb_{s}.npz',allow_pickle=True);t0=D.datetime.strptime(str(L['t0']),'%Y-%m-%dT%H');E=np.load(S+nm+'.npz',allow_pickle=True);et=list(E['times']);dec=lambda k,n:E[k][n]*float(E[k+'__scale'])+float(E[k+'__off']);ELA,ELO=np.meshgrid(E['lat'].astype(float),E['lon'].astype(float),indexing='ij')
    key=lambda h:(t0+D.timedelta(hours=h)).strftime('%Y-%m-%dT%H');P_=[x_ for x in bt if x['name'].lower()==s and x['season']==int(nm[-4:]) for x_ in x['pts']];ob={h:next(q for q in P_ if q[0]==key(h)) for h in range(0,133,6) if any(q[0]==key(h) for q in P_)}
    Z=np.load(f'{S}cgh/cgh_{s}_rain.npz');LA,LO=Z['lat'].astype(float),Z['lon'].astype(float);g=lambda k,h:Z[f'{k}_{h:03d}'].astype(float);hs=[h for h in range(6,133,6) if f'u850_{h:03d}' in Z.files];tr=track(lambda h:[g('u850',h),g('v850',h)],LA,LO,ob[0][1:3],hs)
    LOg,LAg=np.meshgrid(L['lon'].astype(float),L['lat'].astype(float),indexing='ij');sst=L['sst'];sst=np.where(L['land']>.5,np.nan,sst[0]);lsm_e=None
    print('==',s,'9 km / ERA5 (best track wind kt, pressure hPa)')
    for h in hs:
        if h%12 or h not in ob: continue
        n=et.index((t0+D.timedelta(hours=h)).strftime('%Y%m%d%H'));c=ob[h][1:3];m=tr[h];a=[env(g('u'+p,h),g('v'+p,h),LA,LO,*m) for p in('850','200')];b=[env(dec('u'+p,n),dec('v'+p,n),ELA,ELO,*c) for p in('850','200')]
        ms=dec('msl',n);ms=ms/100 if ms.mean()>2000 else ms;pm=g('mslp',h);tq=lambda p:rh(dec('q'+p,n)*1e-3,dec('t'+p,n),float(p)*100);o=['shear %.0f/%.0f'%(np.hypot(*(a[1]-a[0])) if a[0] is not None and a[1] is not None else np.nan,np.hypot(*(b[1]-b[0])))]
        o.append('cwv in %.0f/%.0f out %.0f/%.0f'%(ringmean(g('cwv',h),LA,LO,m,0,300),ringmean(dec('tcwv',n),ELA,ELO,c,0,300),ringmean(g('cwv',h),LA,LO,m,300,600),ringmean(dec('tcwv',n),ELA,ELO,c,300,600)))
        em=.5*(tq('700')+tq('500'));o.append('RH in %.0f/%.0f out %.0f/%.0f'%(ringmean(g('rhm',h),LA,LO,m,0,300),ringmean(em,ELA,ELO,c,0,300),ringmean(g('rhm',h),LA,LO,m,300,600),ringmean(em,ELA,ELO,c,300,600)))
        se=dec('sst',n);o.append('sst %.1f/%.1f'%(ringmean(sst,LAg,LOg,m,0,200)-273.15,ringmean(se,ELA,ELO,c,0,200)-(273.15 if np.nanmean(se)>200 else 0)))
        o.append('swirl %.0f/%.0f'%(sw(g('u850',h),g('v850',h),LA,LO,*m,100,300),sw(dec('u850',n),dec('v850',n),ELA,ELO,*c,100,300)));o.append('depth %.0f/%.0f'%(ringmean(pm,LA,LO,m,350,450)-np.nanmin(pm[np.hypot(LA-m[0],LO-m[1])<1]),ringmean(ms,ELA,ELO,c,350,450)-np.nanmin(ms[np.hypot(ELA-c[0],ELO-c[1])<1])));o.append('land %.0f%%'%(100*ringmean(Z['land'].astype(float),LA,LO,m,0,300)))
        print('%3d'%h,' | '.join(o),'| real',*ob[h][3:5],'| at %.1fN %.1fE real %.1fN %.1fE'%(*m,*c))
