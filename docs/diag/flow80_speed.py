"""FLOW80 measure: 925 hPa and 10 m wind-SPEED bias over sea vs ERA5, storms cut out, 24 h. usage: flow80_speed.py [variant ...]; control first"""
import sys
src=open('/tmp/claude-0/disp/scripts/regional/tests/flow80_maps.py').read()
i=src.index("        for p in LEV:");body=src[:i]
add='''        sea=mk&(z['land']<.5)
        def lev(a,x):
            k=np.clip((lp<x).sum(0)-1,0,lp.shape[0]-2)[None];l0,l1=np.take_along_axis(lp,k,0)[0],np.take_along_axis(lp,k+1,0)[0];g=(x-l0)/(l1-l0);return (1-g)*np.take_along_axis(a,k,0)[0]+g*np.take_along_axis(a,k+1,0)[0]
        w=np.cos(np.radians(LA))*sea;mm=lambda a:float(np.nansum(a*w)/np.sum(w*np.isfinite(a)));x=math.log(92500.)
        zl=(.5*dz[-1]);cf=np.log(10/2e-4)/np.log(zl/2e-4)
        oo=[h,mm(np.hypot(lev(U[n],x),lev(V[n],x))-np.hypot(ev('u925',i),ev('v925',i)))]
        oo.append(mm(np.hypot(U[n,-1],V[n,-1])*cf))
        OUT.setdefault(s,[]).append([round(q,2) for q in oo])
'''
for v in ['control']+sys.argv[1:]:
    b=body
    if v!='control': b=b.replace("f=f if os.path.exists(f) else f'{R}r5b/lb_{s}.npz'",f"f=f'{{R}}f80/f80_{v}_{{s}}_lb.npz'");assert 'f80_' in b
    b=b.replace("sys.path.insert(0,'scripts/regional')","sys.path.insert(0,'/tmp/claude-0/disp/scripts/regional')").replace('range(0,121,12)','(0,12,24,36,48)')
    g={'OUT':{}};exec(b+add,g);print(v)
    for s,o in g['OUT'].items(): print('  ',s,'[h, 925 speed bias, model 10 m speed]',o)
