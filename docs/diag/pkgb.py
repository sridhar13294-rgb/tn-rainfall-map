"""PKGB score (registered 31 Dec): 80 km package B against DVF and the old driver, SC-3 global part"""
import json,numpy as np
J=lambda f:json.load(open('/tmp/claude-0/disp/docs/diag/sc3/'+f))['storms'];N=('Nivar','Michaung','Mandous','Fengal','Gaja');A=J('pkgb_g5.json');B=J('dvf_g5.json')
g=lambda d,w:[d[n][w]['S']['glob'] for n in N];V={'pkgb':g(A,'cand'),'dvf':g(B,'cand'),'old':g(A,'base')}
for k in('early','track','p48','p72','w48','w72','landfall'):
    for v,x in V.items():
        a=np.array([np.nan if q[k] is None else q[k] for q in x],float);print('%-9s %-5s %7.1f'%(k,v,np.nanmean(abs(a) if k[0] in 'pw' else a)),a.round(1))
for v,x in V.items():
    print(v,[q['lf_state'] for q in x],[q['lf_at'] for q in x])
    e=np.array([[q['e'][h//6-1] if len(q['e'])>=h//6 and q['e'][h//6-1] is not None else np.nan for h in(24,48,72,96,120)] for q in x],float);print('   position error at 24..120 h',np.nanmean(e,0).round(0),'| 96 h',e[:,3].round(0))
    print('   wettest day TN mean/obs/corr',[(round(q['wet']['mean']),round(q['wet']['obs']),round(q['wet']['corr'],2)) if q['wet'] else None for q in x])
def d(a,b,k):
    x=np.array([np.nan if p[k] is None or q[k] is None else p[k]-q[k] for p,q in zip(V[a],V[b])],float);x=x[np.isfinite(x)];return x.mean(),x.std(ddof=1)/len(x)**.5
for k in('track','landfall'):
    for b in('dvf','old'): print('pkgb -',b,k,'%+.0f SE %.0f'%d('pkgb',b,k))
