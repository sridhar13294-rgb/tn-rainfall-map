from bc1b import *
def div(u,v):
    d=9000.; return np.gradient(u,axis=0)/d+np.gradient(v,axis=1)/d
print('rms diff by distance from edge (cells), 48 h mean of 30-72 h, vi1; and hour series of interior diff')
B=[0,2,4,5,6,8,10,13,16,20,30,45,94]
for s in P['vi1']:
    z=np.load(P['vi1'][s]);g=glob(s);nd=ndist(z['lat'].shape)
    for p in('850','200'):
        o=np.zeros(len(B)-1)
        for h in range(30,73,6):
            e=(z[f'u{p}_{h:03d}']-g[f'u{p}_{h:03d}'])**2+(z[f'v{p}_{h:03d}']-g[f'v{p}_{h:03d}'])**2
            o+=[e[(nd>=a)&(nd<b)].mean() for a,b in zip(B[:-1],B[1:])]
        print(s,p,'nd',B[:-1],np.sqrt(o/8).round(1))
    hs=range(6,121,6);m=nd>20
    print('   v200',[round(float((z[f'v200_{h:03d}']-g[f'v200_{h:03d}'])[m].mean()),1) for h in hs])
    print('   u200',[round(float((z[f'u200_{h:03d}']-g[f'u200_{h:03d}'])[m].mean()),1) for h in hs])
    print('   div200 1e-5 9km',[round(float(div(z[f'u200_{h:03d}'],z[f'v200_{h:03d}'])[m].mean()*1e5),2) for h in hs],'glob',[round(float(div(g[f'u200_{h:03d}'],g[f'v200_{h:03d}'])[m].mean()*1e5),2) for h in hs])
    print('   div850 9km',[round(float(div(z[f'u850_{h:03d}'],z[f'v850_{h:03d}'])[m].mean()*1e5),2) for h in hs][::3],'glob',[round(float(div(g[f'u850_{h:03d}'],g[f'v850_{h:03d}'])[m].mean()*1e5),2) for h in hs][::3])
    print('   rain interior mm/6h 9km',[round(float((z[f'rain_{h:03d}']-(z[f'rain_{h-6:03d}'] if h>6 else 0))[m].mean()),1) for h in hs],'glob',[round(float((g[f'rain_{h:03d}']-g[f'rain_{h-6:03d}'])[m].mean()),1) for h in hs])
