"""PKGB2 score (rules of PKGB, 31 Dec). python pkgb2.py NEWDIR  -> new 80 km set against DVF and the old driver, SC-3 global part, plus heading and speed"""
import json,sys,subprocess,os,numpy as np
R='/tmp/claude-0/disp/';S='/tmp/claude-0/s5/';N=('Nivar','Michaung','Mandous','Fengal','Gaja');V={};new=sys.argv[1]
for v,lb in(('new',new),('dvf','dvf'),('old','cghlb')):
    o=f'/tmp/claude-0/sc_{v}.json';r=subprocess.run([sys.executable,'-W','ignore',R+'scripts/regional/sc3_score.py',o,S+'cgv:cgv',S+'cgh:cgh',S+lb,'--storms',','.join(N)],capture_output=True,text=True,cwd=R)
    if not os.path.exists(o): print(r.stderr[-800:]); sys.exit(1)
    d=json.load(open(o))['storms'];V[v]=[d[n]['cand']['S']['glob'] for n in N]
f=lambda x:np.array([np.nan if q is None else q for q in x],float)
for k in('early','track','p48','p72','w48','w72','landfall'):
    for v,x in V.items():
        a=f([q.get(k) for q in x]);a=abs(a) if k[0] in 'pw' else a;print('%-9s %-4s %7.1f'%(k,v,np.nanmean(a)),a.round(1))
for v,x in V.items():
    e=np.array([f([q['e'][h//6-1] if len(q['e'])>=h//6 else None for h in(24,48,72,96,120)]) for q in x]);print(v,[q['lf_state'] for q in x],'| position error 24..120 h',np.nanmean(e,0).round(0),'| 96 h',e[:,3].round(0))
for k in('track','landfall'):
    for b in('dvf','old'):
        x=f([q.get(k) for q in V['new']])-f([q.get(k) for q in V[b]]);x=x[np.isfinite(x)]
        if len(x)>1: print('new -',b,k,'%+.0f SE %.0f n %d'%(x.mean(),x.std(ddof=1)/len(x)**.5,len(x)))
s=open(R+'docs/diag/lf2_motion.py').read();i=s.index("ST=[('cgh'");j=s.index("\n",i)
for v,lb in(('new',new),('dvf','dvf'),('old','cghlb')):
    t=s[:i]+f"ST=[('cgh','{lb}',x) for x in{tuple(n.lower() for n in N)}]"+s[j:];r=subprocess.run([sys.executable,'-W','ignore','-c',t],capture_output=True,text=True)
    print('motion',v,'(the line of the 80 km counts)');print('\n'.join(x for x in r.stdout.splitlines() if 'mean |heading' in x) or r.stderr[-400:])
