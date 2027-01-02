"""BLM-1 score (registered 30 Dec): belt wind error, old 80 km driver vs the same + bl_mom 1, five storms"""
import numpy as np
s=open('/tmp/claude-0/disp/docs/diag/trop1.py').read();s=s[:s.index("if __name__")];D={}
for n,t in(('old',s),('blm',s.replace("trop/trop1_{st}_lb.npz","blm1/blm1_{st}_lb.npz"))):
    g={};exec(t,g);D[n]=g
def r(nm,l,a,b,x=0):
    for h in(24,48,72,96):
        v={n:np.array([g['box'](g['DIF'][st,h],l,a,b,0,360,x) for st in g['ST']]) for n,g in D.items()};o,w=v['old'],v['blm']
        print('%-22s %2d h old %+.2f new %+.2f size %+.0f %% smaller on %d of 5 %s'%(nm,h,o.mean(),w.mean(),100*(abs(w.mean())/abs(o.mean())-1),(abs(w)<abs(o)).sum(),w.round(2)))
r('u 925 20S-20N',[0],-20,20);r('u 850-500 5-15N',[1,2,3],5,15);r('u 850-500 20S-20N',[1,2,3],-20,20);r('v 925 5-15N',[0],5,15,1)
print('rule 10: paired excess over the limit = |new| - f*|old|, mean and SE over five storms (pass if mean <= 2 SE)')
for nm,l,a,b,f,H in(('u925 24h f0.6',[0],-20,20,.6,(24,)),('u850-500 f0.7',[1,2,3],5,15,.7,(48,72,96))):
    for h in H:
        o,w=[np.array([abs(g['box'](g['DIF'][st,h],l,a,b,0,360,0)) for st in g['ST']]) for g in(D['old'],D['blm'])];e=w-f*o
        print(nm,h,'excess %.3f SE %.3f ratio %.1f'%(e.mean(),e.std(ddof=1)/5**.5,e.mean()/(e.std(ddof=1)/5**.5)))
