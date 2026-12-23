import json,numpy as np,math,sys
S='/tmp/claude-0/s5/'
IB={x['name'].upper():x for x in json.load(open('/tmp/claude-0/disp/data/cyclone/ibtracs_bob.json'))}
def run(d,p,s):
    import os;f=S+f'{d}/{p}_{s}_rain.npz';f=f if os.path.exists(f) else S+f'cmba/cmba_{s}_rain.npz';z=np.load(f);la,lo=z['lat'],z['lon'];sc=json.load(open(S+f'{d}/final_sc2.json'))['storms'][s.capitalize()]
    pr=None;print('==',d,s)
    rows={r['h']:r for r in sc['rows']}
    for h in range(6,97,6):
        k='%03d'%h
        if 'mslp_'+k not in z: break
        r=rows.get(h)
        if r is None or r['reg'][0] is None: continue
        c=r['reg'];d0=np.hypot(la-c[0],(lo-c[1])*np.cos(np.radians(la)))*111.2
        P=z['mslp_'+k].astype(float);P=P if P.max()<2000 else P/100
        P2=np.where(d0<150,P,9e9);i=np.unravel_index(P2.argmin(),P.shape);a,o=la[i],lo[i]
        x=(lo-o)*math.cos(math.radians(a));y=la-a;rr=np.maximum(np.hypot(x,y),1e-6);R=rr*111.2
        def tr(u,v):
            u=z[u+k].astype(float);v=z[v+k].astype(float);return (v*x-u*y)/rr,(u*x+v*y)/rr
        vt,vr=tr('u1_','v1_');spd=np.hypot(z['u1_'+k].astype(float),z['v1_'+k].astype(float))
        b=np.arange(0,310,15);pm=lambda F:np.array([F[(R>=p)&(R<q)].mean() for p,q in zip(b[:-1],b[1:])])
        t=pm(vt);rad=pm(vr);j=t.argmax();
        t8=tr('u850_','v850_') if 'u850_'+k in z else None;t2=tr('u200_','v200_') if 'u200_'+k in z else None
        rn=z['rain_'+k].astype(float);R6=rn-pr if pr is not None else rn;pr=rn
        land=z['land'][R<100].mean()
        env=P[(R>280)&(R<320)].mean()
        print(h,'ib p%.0f'%r['ib'][3] if r['ib'] else '','kt',r['ib'][2] if r['ib'] else '','P %.0f env %.0f dP %.0f'%(P[i],env,env-P[i]),'vmax %.0f'%spd[R<200].max(),'Vt %.0f@%d vr %.0f@%d'%(t[j],b[j]+7,rad.min(),b[rad.argmin()]+7),'v850 %.0f'%pm(t8[0]).max() if t8 else '','vr200(200-300) %.1f'%t2[1][(R>200)&(R<300)].mean() if t2 else '','rain6h<100 %.0f <200 %.0f max %.0f'%(R6[R<100].mean(),R6[R<200].mean(),R6[R<200].max()),'land %.1f'%land)
for a in sys.argv[1:]: run(*a.split(':'))
