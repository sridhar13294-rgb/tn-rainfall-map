"""CGG-W (registered 24 Dec): why the 9 km storm fades with the IFS-v2 driver."""
s=open('/tmp/claude-0/disp/docs/diag/lf3_steer.py').read();i=s.index("W=[(6,30)");exec(s[s.index('LV='):i] if False else "import math,numpy as np,sys,json\nsys.path.insert(0,'/tmp/claude-0/disp/scripts/regional')\nimport r5_nudge\nS='/tmp/claude-0/s5/'\n"+s[s.index('def env('):i])
bt=json.load(open('/tmp/claude-0/disp/data/cyclone/ibtracs_bob.json'));ST={'nivar':(2020,'2020-11-22T06'),'mandous':(2022,'2022-12-06T00'),'gaja':(2018,'2018-11-10T12'),'fengal':(2024,'2024-11-26T00')}
def one(d,s):
    Z=np.load(f'{S}{d}/{d}_{s}_rain.npz');la,lo=Z['lat'].astype(float),Z['lon'].astype(float);yr,t0=ST[s];c=next(q[1:3] for x in bt if x['name'].lower()==s and x['season']==yr for q in x['pts'] if q[0]==t0);o={}
    g=lambda k,h:Z[f'{k}_{h:03d}'].astype(float)
    for h in range(6,103,6):
        if f'u850_{h:03d}' not in Z.files: continue
        u,v=g('u850',h),g('v850',h);c=r5_nudge.ring_centre(u[::2,::2],v[::2,::2],la[::2,::2],lo[::2,::2],c,250.) or c
        X=(lo-c[1])*math.cos(math.radians(c[0]))*111.2;Y=(la-c[0])*111.2;r=np.maximum(np.hypot(X,Y),1);m=lambda a,b:(r>a)&(r<=b);a,b=env(u,v,la,lo,*c),env(g('u200',h),g('v200',h),la,lo,*c)
        sh=(b-a) if a is not None and b is not None else np.full(2,np.nan);vt=(-u*Y+v*X)/r;p=g('mslp',h)
        o[h]=dict(lat=c[0],lon=c[1],shear=float(np.hypot(*sh)),su=sh[0],sv=sh[1],swirl=vt[m(100,300)].mean(),cwv_in=g('cwv',h)[m(0,300)].mean(),cwv_out=g('cwv',h)[m(300,600)].mean(),rh_in=g('rhm',h)[m(0,300)].mean(),rh_out=g('rhm',h)[m(300,600)].mean(),dep=p[m(350,450)].mean()-p[m(0,100)].min(),rain=(g('rain',h)-(g('rain',h-6) if h>6 else 0))[m(0,300)].mean(),land=100*Z['land'][m(0,300)].mean())
    return o
for s in ST:
    a,b=one('cgg',s),one('cgh',s);print('==',s,'new/old');par={}
    for h in a:
        x,y=a[h],b[h];print('%3d %5.1fN %5.1fE/%5.1f %5.1f | '%(h,x['lat'],x['lon'],y['lat'],y['lon'])+' '.join('%s %.1f/%.1f'%(k,x[k],y[k]) for k in('swirl','dep','shear','cwv_in','cwv_out','rh_in','rh_out','rain','land')))
        for k,f in(('swirl',lambda:x['swirl']<.9*y['swirl']),('shear',lambda:x['shear']-y['shear']>=2),('rh_in',lambda:y['rh_in']-x['rh_in']>=5),('rh_out',lambda:y['rh_out']-x['rh_out']>=5),('cwv_in',lambda:y['cwv_in']-x['cwv_in']>=2),('cwv_out',lambda:y['cwv_out']-x['cwv_out']>=2)):
            if f(): par.setdefault(k,h)
    print('   first hour the runs part:',par)
