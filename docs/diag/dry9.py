"""25 Dec, exploratory: humidity of the 9 km model (BASE-9b) against ERA5 over the SAME sea box (8-18N, 82-91E)."""
s=open('/tmp/claude-0/disp/docs/diag/gaj1.py').read();exec(s[:s.index("for nm in(")])
for nm in('gaja_2018','nivar_2020','mandous_2022','michaung_2023','fengal_2024'):
    s=nm.split('_')[0];L=np.load(f'{S}cghlb/lb_{s}.npz',allow_pickle=True);t0=D.datetime.strptime(str(L['t0']),'%Y-%m-%dT%H');E=np.load(S+nm+'.npz',allow_pickle=True);et=list(E['times']);dec=lambda k,n:E[k][n]*float(E[k+'__scale'])+float(E[k+'__off']);ELA,ELO=np.meshgrid(E['lat'].astype(float),E['lon'].astype(float),indexing='ij');Z=np.load(f'{S}cgh/cgh_{s}_rain.npz');LA,LO=Z['lat'].astype(float),Z['lon'].astype(float);bx=lambda a,o:(a>8)&(a<18)&(o>82)&(o<91);w,e_=bx(LA,LO),bx(ELA,ELO);o=[]
    for h in(6,12,24,36,48,72,96):
        n=et.index((t0+D.timedelta(hours=h)).strftime('%Y%m%d%H'));g=lambda k:Z[f'{k}_{h:03d}'].astype(float);tq=lambda p:rh(dec('q'+p,n)*1e-3,dec('t'+p,n),float(p)*100);x=.5*(tq('700')+tq('500'))
        o.append('%dh RH %.0f/%.0f vapour %.1f/%.1f u200-850 %.0f/%.0f'%(h,g('rhm')[w].mean(),x[e_].mean(),g('cwv')[w].mean(),dec('tcwv',n)[e_].mean(),(g('u200')-g('u850'))[w].mean(),(dec('u200',n)-dec('u850',n))[e_].mean()))
    print(s,'|',' | '.join(o))
