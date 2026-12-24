"""FEN-1 (registered 24 Dec): environment flow of the model storm against the real one, Fengal."""
s=open('/tmp/claude-0/disp/docs/diag/lf3_steer.py').read();i=s.index("W=[(6,30)");exec(s[:i])
E5=np.load(S+'fengal_2024.npz',allow_pickle=True);et=list(E5['times']);dec=lambda k,n:E5[k][n]*float(E5[k+'__scale'])+float(E5[k+'__off'])
ela,elo=E5['lat'].astype(float),E5['lon'].astype(float);print('ERA5 grid order',ela[:2],elo[:2]);ELA,ELO=np.meshgrid(ela,elo,indexing='ij')
L=np.load(S+'cghlb/lb_fengal.npz');gx,gy=L['lon'].astype(float),L['lat'].astype(float);GO,GA=np.meshgrid(gx,gy,indexing='ij');dt=float(L['dt']);G={k:L[k] for k in('u','v','ps')}
Z=np.load(S+'cgh/cgh_fengal_rain.npz');LA9,LO9=Z['lat'].astype(float),Z['lon'].astype(float)
P=(925,850,700,500,300,200)
def g80(h):
    n=round(h*3600/dt);ps=G['ps'][n].astype(float);pb=L['Ak'][:,None,None]+L['Bk'][:,None,None]*ps[None];lp=np.log(np.maximum(.5*(pb[1:]+pb[:-1]),1));o={}
    for q in P:
        x=np.log(q*100.);k=np.clip((lp<x).sum(0)-1,0,lp.shape[0]-2)[None];t=lambda a:(np.take_along_axis(a,k,0)[0],np.take_along_axis(a,k+1,0)[0]);l0,l1=t(lp);w=(x-l0)/(l1-l0)
        o[q]=[(1-w)*a+w*b for a,b in(t(G[c][n].astype(float)) for c in'uv')]
    return o
def era(h):
    tm=(D.datetime(2024,11,26)+D.timedelta(hours=h)).strftime('%Y%m%d%H');n=et.index(tm);return {q:[dec(f'u{q}',n),dec(f'v{q}',n)] for q in P}
pos={}
for tg in('r9','g80'): pos[tg]={int(x[0]):(x[3]+x[1]/111.2,x[4]+x[2]/111.2/math.cos(math.radians(x[3]))) for x in R['fengal'][tg] if np.isfinite(x).all()}
ob={int(x[0]):(x[3],x[4]) for x in R['fengal']['r9'] if np.isfinite(x).all()}
mot=lambda d,h,s=6:np.array([(d[h+s][0]-d[h-s][0])*111200,(d[h+s][1]-d[h-s][1])*111200*math.cos(math.radians(d[h][0]))])/(2*s*3600) if h-s in d and h+s in d else np.full(2,np.nan)
wt=dict(zip(P,(75,112.5,175,200,150,100)));lay=lambda E,q:np.sum([np.array(E[p])*wt[p] for p in q],0)/sum(wt[p] for p in q)
DP,SH=(850,700,500,300),(850,700);out={}
def tab(name,F,la,lo,ps_):
    r={}
    for h in range(24,139,6):
        if h not in ps_: continue
        f=F(h);e={q:env(f[q][0],f[q][1],la,lo,*ps_[h]) for q in P if q in f}
        if any(v is None for v in e.values()): continue
        r[h]=e
    out[name]=r
tab('era_obs',era,ELA,ELO,ob);tab('g80',g80,GA,GO,pos['g80']);tab('era_at_g80',era,ELA,ELO,pos['g80']);tab('era_at_r9',era,ELA,ELO,pos['r9'])
tab('g80_at_obs',g80,GA,GO,ob)
def r9(h): return {q:[Z[f'{c}{q}_{h:03d}'].astype(float) for c in'uv'] for q in(850,700,500,200) if f'u{q}_{h:03d}' in Z.files}
P9=(850,700,500,200);P_=P;P=P9;tab('r9',r9,LA9,LO9,pos['r9']);P=P_
print('north-south flow (m/s) of the surroundings');print(' h  | real motion N,E | ERA5 at real storm: 850 700 500 300 200 | 80 km at its storm: same | 9 km at its storm 850 700 500 200')
for h in range(48,133,6):
    m=mot(ob,h);f=lambda n,q:' '.join('%5.1f'%out[n][h][p][1] if h in out[n] else '    -' for p in q);A=(850,700,500,300,200)
    print('%3d | %5.1f %5.1f | %s | %s | %s | motion 80 km %5.1f %5.1f, 9 km %5.1f %5.1f'%(h,m[0],m[1],f('era_obs',A),f('g80',A),f('r9',P9),*mot(pos['g80'],h),*mot(pos['r9'],h)))
H=range(72,121,6)
def tot(n,q):
    w=[lay(out[n][h],q)-lay(out['era_obs'][h],q) for h in H if h in out[n] and h in out['era_obs']];return np.mean(w,0),len(w)
err={tg:{int(x[0]):x[1:3] for x in R['fengal'][tg]} for tg in('r9','g80')}
for tg,q in(('g80',DP),('g80',SH),('g80',(850,700,500)),('r9',(850,700,500)),('r9',SH)):
    d,n=tot(tg,q);g=(err[tg][120]-err[tg][72])/ (48*3.6);print('%-4s layer %s: flow difference E %.2f N %.2f m/s (n %d); error growth 72-120 h N %.2f E %.2f m/s; share N %.0f %%'%(tg,q,d[0],d[1],n,g[0],g[1],100*d[1]/g[0]))
    for w in(('era_at_'+tg),) + (('g80_at_obs',) if tg=='g80' else ()): d2,n2=tot(w,q);print('       %s minus ERA5 at the real storm: N %.2f m/s, share %.0f %% (n %d)'%(w,d2[1],100*d2[1]/g[0],n2))
for nm,ps_,qs in(('era_obs',ob,(SH,(850,700,500),DP,(500,300))),('g80',pos['g80'],(SH,(850,700,500),DP,(500,300))),('r9',pos['r9'],(SH,(850,700,500)))):
    print('motion minus flow, rms m/s',nm,{str(q):round(float(np.sqrt(np.mean([np.sum((lay(out[nm][h],q)[::-1]-mot(ps_,h))**2) for h in H if h in out[nm] and np.isfinite(mot(ps_,h)).all()]))),2) for q in qs})
for q in(850,500,200):
    r=[]
    for h in range(48,133,12):
        a=(GA>10)&(GA<22)&(GO>75)&(GO<90);b=(ELA>10)&(ELA<22)&(ELO>75)&(ELO<90);x,y=g80(h)[q],era(h)[q];r.append('%d: u %.1f/%.1f v %.1f/%.1f'%(h,x[0][a].mean(),y[0][b].mean(),x[1][a].mean(),y[1][b].mean()))
    print('box 10-22N 75-90E',q,'hPa 80 km/ERA5:',' | '.join(r))
