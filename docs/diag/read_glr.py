import sys,re
files=sys.argv[1:]
src=open('/tmp/claude-0/wt/rain/_tmp/g5.py').read()
i=src.index("  pickle.dump(OUT");src=src[:i]
src=re.sub(r"b=S\+f'r5b2/lb_\{l\}\.npz';b=b if os\.path\.exists\(b\) else S\+f'r5b/lb_\{l\}\.npz'","b=FILE",src);assert 'b=FILE' in src
src=src.replace("[:148]","[:145]").replace(",147)",",144)")
for f in files:
    print('#####',f);g={'__name__':'__main__','FILE':f}
    st='Nivar' if 'nivar' in f else 'Gaja'
    exec(src.replace("for s in ST:",f"for s in ['{st}']:"),g)
    np=g['np'];K=g['OUT'][st]['K'];L=g['L'];gx,gy,Ak,Bk=g['gx'],g['gy'],g['Ak'],g['Bk'];LA,LO=np.meshgrid(gy,gx)
    for h in(0,6,12,24,36,48):
        n=3*h;pc=Ak[:,None,None]+Bk[:,None,None]*L['ps'][n][None];pc=.5*(pc[1:]+pc[:-1]);C=dict(u=L['u'][n],v=L['v'][n])
        k5=int(np.abs(pc.mean((1,2))-5e4).argmin());k8=int(np.abs(pc.mean((1,2))-8.5e4).argmin())
        print('   h',h,'centre %.1fN %.1fE'%tuple(K[h]),'swirl 850 %.1f  500 %.1f m/s'%(g['vi2'].vt_mean(C,LA,LO,K[h][0],K[h][1],k8),g['vi2'].vt_mean(C,LA,LO,K[h][0],K[h][1],k5)),'W %.1f'%g['OUT'][st]['W'][h])
