"""LF-3 (registered 24 Dec): why does the 9 km storm turn late? EDGE / FLOW / DEPTH readings."""
s=open('/tmp/claude-0/disp/docs/diag/lf1_drift.py').read();i=s.index("H=(12,24")
exec(s[:i])
LV=(850,700,500,200)
def env(U,V,la,lo,a,o):
    """uniform flow (u0,v0) from the 200-600 km ring; azimuthal mean swirl and inflow per 100 km bin fitted together, so a ring cut by the edge is safe"""
    X=(lo-o)*math.cos(math.radians(a))*111.2;Y=(la-a)*111.2;r=np.hypot(X,Y);m=(r>200)&(r<=600)&np.isfinite(U)
    if m.sum()<40: return None
    x,y,r,u,v=X[m]/r[m],Y[m]/r[m],r[m],U[m],V[m];n=m.sum();B=np.zeros((2*n,2+8));B[:n,0]=1;B[n:,1]=1
    for k in range(4):
        w=((r>200+100*k)&(r<=300+100*k))*1.;B[:n,2+2*k]=-y*w;B[n:,2+2*k]=x*w;B[:n,3+2*k]=x*w;B[n:,3+2*k]=y*w
    return np.linalg.lstsq(B,np.r_[u,v],rcond=None)[0][:2]
W=[(6,30),(30,54),(54,78),(78,102)];rows=[]
for p,lb,s in ST:
    if s not in R: continue
    Z=np.load(S+('cgh' if p=='cgh' else 'x1')+f'/{p}_{s}_rain.npz');L=np.load(f'{S}{lb}/lb_{s}.npz');dt=float(L['dt']);la,lo=Z['lat'].astype(float),Z['lon'].astype(float)
    gx,gy=L['lon'].astype(float),L['lat'].astype(float);GO,GA=np.meshgrid(gx,gy,indexing='ij');zz=lambda k,h:Z[f'{k}_{h:03d}'].astype(float) if f'{k}_{h:03d}' in Z.files else None
    G={k:L[k] for k in('u','v','ps')}
    def g80(h):
        n=round(h*3600/dt);ps=G['ps'][n].astype(float);pb=L['Ak'][:,None,None]+L['Bk'][:,None,None]*ps[None];lp=np.log(np.maximum(.5*(pb[1:]+pb[:-1]),1));o={}
        for q in LV:
            x=np.log(q*100.);k=np.clip((lp<x).sum(0)-1,0,lp.shape[0]-2)[None];t=lambda a,j:np.take_along_axis(a,j,0)[0];w=(x-t(lp,k))/(t(lp,k+1)-t(lp,k))
            o[q]=[(1-w)*t(G[c][n].astype(float),k)+w*t(G[c][n].astype(float),k+1) for c in'uv']
        return o
    g=slice(10,-10);st=3
    for wi,(h0,h1) in enumerate(W):
        pos={}
        for tg in('r9','g80'):
            a=R[s][tg];d={int(x[0]):(x[3]+x[1]/111.2,x[4]+x[2]/111.2/math.cos(math.radians(x[3]))) for x in a if np.isfinite(x).all()};pos[tg]=d
        ob={int(x[0]):(x[3],x[4]) for x in R[s]['r9'] if np.isfinite(x).all()}
        mv=lambda d:(None if h0 not in d or h1 not in d else np.array([(d[h1][1]-d[h0][1])*math.cos(math.radians(d[h0][0])),d[h1][0]-d[h0][0]])*111.2e3/86400)
        r=dict(s=s,w=wi,obs=mv(ob),r9=mv(pos['r9']),g80=mv(pos['g80']))
        for tg in('r9','g80'):
            E={q:[] for q in LV};F={q:[] for q in LV}
            for h in range(h0,h1+1,6):
                if h not in pos[tg]: continue
                a,o=pos[tg][h];Q=g80(h)
                for q in LV:
                    if tg=='r9':
                        U,V=zz(f'u{q}',h),zz(f'v{q}',h)
                        if U is None: continue
                        e=env(U[g,g][::st,::st],V[g,g][::st,::st],la[g,g][::st,::st],lo[g,g][::st,::st],a,o)
                        if h in pos['g80']:                                         # same area, both storms (400 km) cut out
                            b=pos['g80'][h];dd=lambda A,O:np.minimum(Q_d(A,O,a,o),Q_d(A,O,*b));Q_d=lambda A,O,c,d:np.hypot(A-c,(O-d)*math.cos(math.radians(c)))*111.2
                            A9,O9=la[g,g][::st,::st],lo[g,g][::st,::st];m=(dd(A9,O9)>400)&(Q_d(A9,O9,a,o)<1000)
                            from scipy.interpolate import RegularGridInterpolator as I
                            f=[float(np.nanmean((x[g,g][::st,::st]-I((gx,gy),y,bounds_error=False,fill_value=np.nan)(np.stack([O9,A9],-1)))[m])) for x,y in((U,Q[q][0]),(V,Q[q][1]))];F[q].append(f)
                    else: e=env(Q[q][0],Q[q][1],GA,GO,a,o)
                    if e is not None: E[q].append(e)
            r['E_'+tg]={q:np.mean(E[q],0) if E[q] else None for q in LV}
            if tg=='r9': r['F']={q:np.nanmean(F[q],0) if F[q] else None for q in LV}
        if h1 in pos['r9'] or h0 in pos['r9']:
            e=[min((x[1]-75.9)*math.cos(math.radians(x[0])),(91.1-x[1])*math.cos(math.radians(x[0])),x[0]-5.8,19.3-x[0])*111.2 for h,x in pos['r9'].items() if h0<=h<=h1];r['edge']=min(e) if e else np.nan
        rows.append(r)
hd=lambda v:math.degrees(math.atan2(v[0],v[1]));df=lambda a,b:(hd(a)-hd(b)+180)%360-180
d4=[(r['s'],r['edge'],abs(df(r['r9'],r['obs'])),df(r['r9'],r['obs'])) for r in rows if r['w']==3 and r['r9'] is not None and r['obs'] is not None and np.hypot(*r['obs'])>1.4]
print('EDGE day 4 (storm, min distance to the 9 km edge km, |heading err|, signed)');[print('   %-9s %5.0f %4.0f %+5.0f'%x) for x in sorted(d4,key=lambda x:x[1])]
n=[x[2] for x in d4 if x[1]<300];f=[x[2] for x in d4 if x[1]>=300];print('   near',len(n),np.mean(n) if n else None,'far',len(f),np.mean(f) if f else None)
print('FLOW 9 km minus 80 km environment, storms cut out (u,v m/s): mean, 2SE')
for w in range(4):
    for q in LV:
        a=np.array([r['F'][q] for r in rows if r['w']==w and r['F'][q] is not None]);print('   day',w+1,q,len(a),a.mean(0).round(2),(2*a.std(0,ddof=1)/len(a)**.5).round(2),end='' if q!=200 else '\n')
print('DEPTH: motion minus environment wind, rms m/s, per layer; and best 850/700/500 weights')
for tg in('r9','g80'):
    for w in(None,0,1,2,3):
        x=[r for r in rows if (w is None or r['w']==w) and r[tg] is not None and all(r['E_'+tg][q] is not None for q in LV)];M=np.array([r[tg] for r in x]);E={q:np.array([r['E_'+tg][q] for r in x]) for q in LV}
        best=min(((np.sqrt(((M-a*E[850]-b*E[700]-(1-a-b)*E[500])**2).sum(1).mean()),a,b) for a in np.arange(0,1.01,.05) for b in np.arange(0,1.01-a,.05)))
        print('   ',tg,'all' if w is None else 'day %d'%(w+1),'n',len(x),{q:round(float(np.sqrt(((M-E[q])**2).sum(1).mean())),2) for q in LV},'best rms %.2f weights 850 %.2f 700 %.2f 500 %.2f'%(best[0],best[1],best[2],1-best[1]-best[2]),'motion-mean(850..500)',(M-(E[850]+E[700]+E[500])/3).mean(0).round(2))
