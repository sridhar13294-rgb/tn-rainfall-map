"""SEA-1 (registered 30 Dec): belt wind error split into sea, low and high land"""
s=open('/tmp/claude-0/disp/docs/diag/trop1.py').read();exec(s[:s.index("if __name__")])
b=np.load(S+'jet/blm/mom.npz')
L_=np.load(S+'jet/lib_nivar.npz',allow_pickle=True);v2=[str(x) for x in L_['v2']];i=[k for k,x in enumerate(v2) if 'land' in x][0];j=[k for k,x in enumerate(v2) if 'geopotential' in x][0]
sn=lambda F:RI((np.sort(L_['lats']),np.r_[L_['lons'],360.]),np.c_[F[np.argsort(L_['lats'])],F[np.argsort(L_['lats']),:1]])(np.stack([LA,LO],-1))
lsm,hh=sn(L_['f2'][0,i].astype(float)),sn(L_['f2'][0,j].astype(float))/9.81;B_=(LA>=5)&(LA<=15);K={'sea':lsm<.2,'low land':(lsm>=.5)&(hh<500),'high land':(lsm>=.5)&(hh>=500)}
if hh.max()<100: hh=hh*9.81
for n,k in K.items(): print(n,'share %.2f'%((k&B_).sum()/B_.sum()))
for h in(24,48):
    for l,p in((0,925),(1,850),(2,700),(3,500)):
        for x,c in((0,'u'),(1,'v')):
            print(h,p,c,' | '.join('%s %+.2f %s'%(n,np.mean(q),np.round(q,1)) for n,k in K.items() for q in[[np.nanmean(DIF[st,h][x,l][k&B_]) for st in ST]]))
# sea sectors at 850 hPa
for a,z in((45,75),(75,100),(100,125),(125,180),(180,280),(305,345)): print('sea 850 u err lon',a,z,[round(float(np.mean([np.nanmean(DIF[st,h][0,1][K['sea']&B_&(LO>=a)&(LO<z)]) for st in ST])),2) for h in(24,48,72,96)],'700',[round(float(np.mean([np.nanmean(DIF[st,h][0,2][K['sea']&B_&(LO>=a)&(LO<z)]) for st in ST])),2) for h in(24,48,72,96)])
