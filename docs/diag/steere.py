"""STEER-E (registered 25 Dec): is the slow spell in ERA5's own vortex, and which flow carries it."""
s=open('/tmp/claude-0/disp/docs/diag/slow1.py').read();exec(s[:s.index("FT=[]")])
def envr(U,V,la,lo,a,o,r0,r1):
    X=(lo-o)*math.cos(math.radians(a))*111.2;Y=(la-a)*111.2;r=np.maximum(np.hypot(X,Y),1);m=(r>r0)&(r<=r1);x,y,q,u,v=X[m]/r[m],Y[m]/r[m],r[m],U[m],V[m];n=m.sum();K=int((r1-r0)//100);B=np.zeros((2*n,2+2*K));B[:n,0]=1;B[n:,1]=1
    for k in range(K):
        w=((q>r0+100*k)&(q<=r0+100*(k+1)))*1.;B[:n,2+2*k]=-y*w;B[n:,2+2*k]=x*w;B[:n,3+2*k]=x*w;B[n:,3+2*k]=y*w
    return np.linalg.lstsq(B,np.r_[u,v],rcond=None)[0][:2]
RG=((0,300),(200,600),(300,800));LY=((850,700),(850,500),(850,300),(700,500));lv=(850,700,500,300);use=lambda l:[p for p in lv if l[1]<=p<=l[0]]
P={'slow':[],'other':[]};X=[];T0={'nivar':'2020-11-22T06','mandous':'2022-12-06T00','gaja':'2018-11-10T12','fengal':'2024-11-26T00'}
def run(names,P,X,show=True):
    for nm in names:
        s=nm.split('_')[0];vd='x1lb' if s in('burevi','ditwah') else 'cghlb';t0=D.datetime.strptime(str(np.load(f'{S}{vd}/lb_{s}.npz',allow_pickle=True)['t0']),'%Y-%m-%dT%H');E=np.load(S+nm+'.npz',allow_pickle=True);et=list(E['times']);dec=lambda k,n:E[k][n]*float(E[k+'__scale'])+float(E[k+'__off']);ELA,ELO=np.meshgrid(E['lat'].astype(float),E['lon'].astype(float),indexing='ij')
        key=lambda h:(t0+D.timedelta(hours=h)).strftime('%Y-%m-%dT%H');b={x_[0]:(x_[1],x_[2]) for x in bt if x['name'].lower()==s and x['season']==int(nm[-4:]) for x_ in x['pts']};ob={h:b[key(h)] for h in range(0,109,6) if key(h) in b}
        ix=lambda h:et.index((t0+D.timedelta(hours=h)).strftime('%Y%m%d%H'));f=lambda h,p=850:[dec(f'{c}{p}',ix(h)) for c in'uv'];tr=track(f,ELA,ELO,ob[0],sorted(ob));sp=[]
        for h in range(12,97,6):
            a,e=mot(ob,h),mot(tr,h)
            if a is None or e is None: continue
            k='slow' if np.hypot(*a)<1.7 else 'other';d=np.hypot((tr[h][0]-ob[h][0])*111.2,(tr[h][1]-ob[h][1])*108);sp.append((k,a,e,d));F={}
            for r in RG:
                w={p:envr(*f(h,p),ELA,ELO,*tr[h],*r) for p in lv}
                for l in LY: F[r,l]=sum(WT[p]*w[p] for p in use(l))/sum(WT[p] for p in use(l))
            P[k].append((s,e,F))
        for k in('slow','other'):
            q=[x for x in sp if x[0]==k]
            if q and show: print('%-9s%-6s n %2d best-track mean motion %4.1f,%4.1f (mean speed %.1f) | ERA5 vortex %4.1f,%4.1f (mean speed %.1f) m/s | centre distance %3.0f km'%(s,k,len(q),*np.mean([x[1] for x in q],0),np.mean([np.hypot(*x[1]) for x in q]),*np.mean([x[2] for x in q],0),np.mean([np.hypot(*x[2]) for x in q]),np.mean([x[3] for x in q])))
def table(P):
    rm=lambda k,c:np.sqrt(np.mean([np.sum((e-F[c])**2) for _,e,F in P[k]])) if P[k] else np.nan
    for r in RG:
        for l in LY: print('ring %d-%d layer %d-%d: slow rms %.2f, other %.2f'%(*r,*l,rm('slow',(r,l)),rm('other',(r,l))),' by storm (slow):',{s:round(float(np.sqrt(np.mean([np.sum((e-F[r,l])**2) for q,e,F in P['slow'] if q==s]))),2) for s in sorted({x[0] for x in P['slow']})})
run(('nivar_2020','fengal_2024','gaja_2018','michaung_2023','mandous_2022'),P,X);table(P)
Q={'slow':[],'other':[]};print('-- check storms');run(('burevi_2020','ditwah_2025'),Q,X);table(Q)
