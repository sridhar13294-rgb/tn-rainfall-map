"""ERB-1 side scores: u200-u850 and column vapour over 8-18N, 82-91E, and vapour flux through 18N (mm/day, + in), candidate / BASE-9b / ERA5. usage: erb_env.py <tag> <storm,...>"""
import sys
TG,SL=sys.argv[1],sys.argv[2].split(',')
s=open('/tmp/claude-0/disp/docs/diag/dry1.py').read();exec(s[:s.index("for nm in(")])
YR=dict(gaja=2018,nivar=2020,mandous=2022,michaung=2023,fengal=2024)
for s in SL:
    t0=D.datetime.strptime(str(np.load(f'{S}cghlb/lb_{s}.npz',allow_pickle=True)['t0']),'%Y-%m-%dT%H');E=np.load(f'{S}{s}_{YR[s]}.npz',allow_pickle=True);et=list(E['times']);dec=lambda k,n:E[k][n]*float(E[k+'__scale'])+float(E[k+'__off']);el,eo=E['lat'].astype(float),E['lon'].astype(float);ix=lambda h:et.index((t0+D.timedelta(hours=h)).strftime('%Y%m%d%H'));Q={}
    for t in(TG,'cgh'):
        Z=np.load(f'{S}{t}/{t}_{s}_rain.npz');la9,lo9=Z['lat'].astype(float),Z['lon'].astype(float);la9,lo9=(la9[0],lo9[:,0]) if la9.ndim==2 else (la9,lo9);g=lambda k,h:Z[f'{k}_{h:03d}'].astype(float).T
        Q[t]=[(mean(la9,lo9,g('u200',h)-g('u850',h)),mean(la9,lo9,g('cwv',h))) for h in(24,48,72,96)],np.mean([flux(la9,lo9,g('ivtu',h),g('ivtv',h)) for h in range(6,97,6)],0)
    Q['E']=[(mean(el,eo,dec('u200',ix(h))-dec('u850',ix(h))),mean(el,eo,dec('tcwv',ix(h)))) for h in(24,48,72,96)],np.mean([flux(el,eo,dec('ivtu',ix(h)),dec('ivtv',ix(h))) for h in range(6,97,6)],0)
    print('%-9s'%s,' '.join('%dh shear %.0f/%.0f/%.0f vapour %.0f/%.0f/%.0f |'%(h,*[Q[k][0][i][0] for k in(TG,'cgh','E')],*[Q[k][0][i][1] for k in(TG,'cgh','E')]) for i,h in enumerate((24,48,72,96))),'north side %.1f/%.1f/%.1f east %.1f/%.1f/%.1f'%(*[Q[k][1][3] for k in(TG,'cgh','E')],*[Q[k][1][1] for k in(TG,'cgh','E')]))
