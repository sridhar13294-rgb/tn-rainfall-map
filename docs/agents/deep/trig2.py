import sys;sys.path.insert(0,'/tmp/claude-0/wt/deep/_tmp')
from trig import one,S
import os
for v,j in(('trg3c','trg3c'),('sa1b','sa1b'),('sa4b','sa4b'),('sa7','sa7'),('sd1','sd1'),('sa2c','sa2c'),('sa5b','sa5b'),('cmba','cmba')):
    for s in('nivar','michaung'):
        f=S+f'{v}/{v}_{s}_rain.npz'
        if not os.path.exists(f): f=S+f'{v}/{v}c_{s}_rain.npz'
        o=[q for q in one(f,S+f'{j}/final_sc2.json',s) if q[5]<.05]
        print('%-6s %-8s'%(v,s),'burst',next((q[0] for q in o if q[2]>=100),None),'core',next((q[0] for q in o if q[1]>=12),None),'max 6h rain, h 6-30:',[round(q[2]) for q in o[:5]],'mean150:',[round(q[4]) for q in o[:5]])
