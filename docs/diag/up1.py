"""UP-1: layer temperature error by height, latitude and time, coarse runs, five starts. python up1.py VERSION..."""
import sys,os,numpy as np;V=sys.argv[1:];sys.argv=['x'];D0='/tmp/claude-0/disp/docs/diag/';ST=('nivar','michaung','mandous','fengal','gaja')
exec(open(D0+'zon2.py').read().split("E_,wE,vE=bud")[0].replace("jet/blm/{name}.npz","jet/l10/{name}.npz"))
b=open(D0+'land1.py').read();exec(b[b.index("L_=np.load"):b.index(";E=era()")])
c=open(D0+'land5t.py').read();c=c[c.index("e=B.e"):c.index("ld=lsm")].replace("jet/blm/{name}.npz","jet/l10/{name}.npz").replace("e=B.e;","");LY=((925,850),(850,700),(700,500),(500,300),(300,200));BL=((-28,-15),(-15,-5),(-5,5),(5,15),(15,25),(25,40))
if __name__=='__main__':
    X={}
    for st in ST:
        B.e=e=np.load(S+f'trop/belt_{st}.npz');exec(c);ET={x:tera(*x) for x in LY}
        for v in V:
            if os.path.exists(S+f'jet/l10/{v}_{st}.npz'): X[v,st]=np.array([tlay(f'{v}_{st}',*x)-ET[x] for x in LY])
    w=np.cos(LA*RAD)
    for v in V:
        s_=[st for st in ST if(v,st) in X]
        print(v,'n',len(s_),'latitude bands',BL)
        for i,x in enumerate(LY):
            m=lambda k,h:np.mean([np.nansum((X[v,st][i,h]*w)[k])/w[k&np.isfinite(X[v,st][i,h])].sum() for st in s_])
            print('  ',x,'tropics 20S-20N by 6 h',' '.join('%+.2f'%m(abs(LA)<=20,h) for h in range(9)),'| 48 h by band',' '.join('%+.2f'%m((LA>=a)&(LA<b),8) for a,b in BL),'| sea %+.2f land %+.2f'%(m((abs(LA)<=20)&(lsm<.2),8),m((abs(LA)<=20)&(lsm>=.5),8)))
