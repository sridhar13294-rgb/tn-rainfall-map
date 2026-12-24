"""pool BASE-9b vs the 80 km run of the same job (SC-3): new X1 storms alone and with the 5 development storms"""
import json,numpy as np
S='/tmp/claude-0/s5/';L=[json.load(open(S+p))['summary'] for p in('cgh/sc3_newglob.json','x1/sc3.json')];f=lambda v:[np.nan if x is None else x for x in v]
for n,D0 in(('NEW ONLY',L[1:]),('ALL',L)):
  print(n)
  for k in('track','early','p48','p72','w48','w72','landfall','rain.corr','rain.hit'):
    c=np.array(sum([f(D['S.'+k]['cand']) for D in D0],[]),float);g=np.array(sum([f(D['S.'+k]['glob']) for D in D0],[]),float);ok=np.isfinite(c)&np.isfinite(g);d=(c-g)[ok];print('  ',k,'n',len(d),'9km %.2f 80km %.2f diff %.2f +-%.2f'%(c[ok].mean(),g[ok].mean(),d.mean(),2*d.std(ddof=1)/len(d)**.5))
