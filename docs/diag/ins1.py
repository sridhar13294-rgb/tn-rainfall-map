"""INS-1 (registered 26 Dec): the storm itself in the real-edges runs, 9 km / ERA5. usage: ins1.py <tag>"""
import sys;TG=sys.argv[1] if len(sys.argv)>1 else 'erb'
s=open('/tmp/claude-0/disp/docs/diag/slow1.py').read();exec(s[:s.index("FT=[]")])
def rm(F,la,lo,c,a,b):
    r=np.hypot((lo-c[1])*math.cos(math.radians(c[0])),la-c[0])*111.2;m=(r>=a)&(r<b);return float(np.nanmean(F[m])) if m.any() else np.nan
for nm in('michaung_2023','nivar_2020','gaja_2018','fengal_2024','mandous_2022'):
    s=nm.split('_')[0];t0=D.datetime.strptime(str(np.load(f'{S}cghlb/lb_{s}.npz',allow_pickle=True)['t0']),'%Y-%m-%dT%H');E=np.load(S+nm+'.npz',allow_pickle=True);et=list(E['times']);dec=lambda k,n:E[k][n]*float(E[k+'__scale'])+float(E[k+'__off']);ELA,ELO=np.meshgrid(E['lat'].astype(float),E['lon'].astype(float),indexing='ij')
    key=lambda h:(t0+D.timedelta(hours=h)).strftime('%Y-%m-%dT%H');P_=[x_ for x in bt if x['name'].lower()==s and x['season']==int(nm[-4:]) for x_ in x['pts']];ob={h:next(q for q in P_ if q[0]==key(h)) for h in range(0,121,6) if any(q[0]==key(h) for q in P_)};oc={h:q[1:3] for h,q in ob.items()}
    Z=np.load(f'{S}{TG}/{TG}_{s}_rain.npz');LA,LO=Z['lat'].astype(float),Z['lon'].astype(float);g=lambda k,h:Z[f'{k}_{h:03d}'].astype(float);tr=track(lambda h:[g('u850',h),g('v850',h)],LA,LO,oc[0],[h for h in range(6,121,6) if f'u850_{h:03d}' in Z.files]);land=Z['land'].astype(float)
    print('==',s,'| 9 km/ERA5')
    for h in range(24,109,12):
        if h not in ob or h not in tr: continue
        n=et.index((t0+D.timedelta(hours=h)).strftime('%Y%m%d%H'));m,c=tr[h],oc[h];f=lambda p:[g('u'+p,h),g('v'+p,h)];e=lambda p:[dec('u'+p,n),dec('v'+p,n)];c8=r5_nudge.ring_centre(*e('850'),ELA,ELO,c,160.) or c
        o=['err N %4.0f E %4.0f'%((m[0]-c[0])*111.2,(m[1]-c[1])*111.2*math.cos(math.radians(c[0])))]
        for p in('850','500'): o.append('swirl%s %4.1f/%4.1f'%(p,sw(*f(p),LA,LO,*m,100,300),sw(*e(p),ELA,ELO,*c8,100,300)))
        t=[r5_nudge.ring_centre(*f('500'),LA,LO,m,300.),r5_nudge.ring_centre(*e('500'),ELA,ELO,c8,300.)];o.append('tilt %s km'%'/'.join('%.0f'%(np.hypot(a[0]-b[0],a[1]-b[1])*110) if a else '-' for a,b in zip(t,(m,c8))))
        ps=g('mslp',h);o.append('depth %.0f'%(rm(ps,LA,LO,m,350,450)-np.nanmin(ps[np.hypot(LA-m[0],LO-m[1])<1])));o.append('real %s kt %s hPa'%tuple(ob[h][3:5]));o.append('land %.0f/%.0f %%'%(100*rm(land,LA,LO,m,0,200),100*rm(land,LA,LO,c,0,200)))
        a,b=[env(*f(p),LA,LO,*m) for p in('850','500')];x,y=mot(tr,h),mot(oc,h);v=lambda q:'%.0f,%.0f'%tuple(q) if q is not None else '-'
        ea,eb=[env(*e(p),ELA,ELO,*c8) for p in('850','500')];o.append('motion %s real %s | flow850 %s/%s flow500 %s/%s'%(v(x),v(y),v(a),v(ea),v(b),v(eb)));print('%3d'%h,' | '.join(o))
