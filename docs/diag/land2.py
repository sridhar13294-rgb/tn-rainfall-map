"""LAND-2: where and at what local time the 850/700 hPa wind error over land arises, T42 Nivar (and height gradient)"""
import sys;a_=sys.argv[1:] or ['mom'];exec(open('/tmp/claude-0/disp/docs/diag/land1.py').read().split("if __name__=='__main__':")[0].replace("a_=sys.argv[1:];",""))
SEC={'S America':(280,325),'W Africa':(343,15),'E Africa':(15,50),'India':(72,82),'Indochina+Mal':(96,110),'Philip/Indon':(110,127)}
ld=lsm>=.5
for r in a_:
    D=model(r)-E
    for l,p in((1,850),(2,700)):
        for n,(a,b) in SEC.items():
            I=((LO>=a)&(LO<b)) if a<b else ((LO>=a)|(LO<b));k=I&B_&ld
            print('%-6s %d %-14s pts %3d u err 0-48 h'%(r,p,n,k.sum()),' '.join('%+.1f'%np.nanmean(D[h][0,l][k]) for h in range(9)),'| v err',' '.join('%+.1f'%np.nanmean(D[h][1,l][k]) for h in range(9)),'| ERA5 u 0,24,48',[round(float(np.nanmean(E[h][0,l][k])),1) for h in(0,4,8)])
    for h in(0,1,2,4): print('hour',h*6,'land u err by latitude (5-15N, 850)',[round(float(np.nanmean(D[h][0,1][(LA==y)&ld])),1) for y in range(-20,26,5)],'below-ground points excluded? ERA5 gives all')
