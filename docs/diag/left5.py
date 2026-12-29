"""LEFT-4 part 3: is the 80 km zonal wind error in balance with the height field? regression of height error on latitude, 8-18N, away from the storms"""
s=open('/tmp/claude-0/disp/docs/diag/left4.py').read();exec(s[:s.index("O={}")])
GA,GO=np.meshgrid(np.arange(8,18.1),np.arange(80,91.1),indexing='ij');LV=(850,700,500);Y=[]
for st in YR:
    B=L(f'{S}dvf/lb_{st}.npz');E=np.load(f'{S}{st}_{YR[st]}.npz',allow_pickle=True);et=[str(x) for x in E['times']];t0=DT.datetime.strptime(str(B['t0']),'%Y-%m-%dT%H');dec=lambda k,n:E[k][n]*float(E[k+'__scale'])+float(E[k+'__off']);c8=cen(R[st]['g80']);bt={int(r[0]):(r[3],r[4]) for r in R[st]['r9'] if np.isfinite(r[3])}
    for h in(24,48,72,96):
        m=np.ones(GA.shape,bool)
        for c in(c8,bt):
            if h in c: m&=np.hypot((GO-c[h][1])*np.cos(np.radians(GA)),GA-c[h][0])*111.2>500
        if m.sum()<25: continue
        n=et.index((t0+DT.timedelta(hours=h)).strftime('%Y%m%d%H'));la,lo,F=f80(B,h);ps=B['ps'][h].astype(float);A,Bk=B['Ak'][:,None,None],B['Bk'][:,None,None];pf=A+Bk*ps
        if pf.max()<2e3: pf=pf*100
        q_=B['q'][h];q_=q_/1000 if q_.max()>.5 else q_;Tv=B['T'][h]*(1+.608*q_);dz=287*Tv/9.81*np.log(pf[1:]/np.maximum(pf[:-1],1.));zs=B['zs']/(9.81 if B['zs'].max()>9000 else 1);zh=np.concatenate([zs+np.cumsum(dz[::-1],0)[::-1],zs[None]],0)
        r=[]
        for k,p in enumerate(LV):
            lp=np.log(pf[1:]);i=np.clip((lp<np.log(p*100.)).sum(0),1,lp.shape[0]-1)[None]
            z1,z2=np.take_along_axis(zh[1:],i-1,0)[0],np.take_along_axis(zh[1:],i,0)[0];l1,l2=np.take_along_axis(lp,i-1,0)[0],np.take_along_axis(lp,i,0)[0];zp=z1+(z2-z1)*(np.log(p*100.)-l1)/(l2-l1)
            ez=dec(f'z{p}',n);ez=ez/9.81 if ez.mean()>9000 or(p==850 and ez.mean()>5000) else ez
            pt=(E['lat'].astype(float),E['lon'].astype(float));q=(GA[m],GO[m]);g=lambda a:griddata((np.ravel(la),np.ravel(lo)),np.ravel(a).astype(float),q)
            de=g(zp)-RI(pt,ez)(np.c_[q]);du=g(F[k][0])-RI(pt,dec(f'u{p}',n))(np.c_[q]);X=np.c_[np.ones(m.sum()),GA[m]-13,GO[m]-85.5];sl=np.linalg.lstsq(X,de,rcond=None)[0]
            r.append((du.mean(),-9.81/(2*7.292e-5*np.sin(np.radians(GA[m].mean())))*sl[1]/111.2e3,de.mean()))
        Y.append((st,h,np.array(r)))
A=np.array([y[2] for y in Y]);print('n',len(Y))
for k,p in enumerate(LV): print(p,'u err %.2f balanced part %.2f m/s, height err %.1f m, corr %.2f'%(*A[:,k].mean(0),np.corrcoef(A[:,k,0],A[:,k,1])[0,1]))
for h in(24,48,72,96): a=np.array([y[2] for y in Y if y[1]==h]).mean((0,1));print(h,'u err %.2f balanced %.2f height %.1f'%tuple(a))
print('all: u %.2f balanced %.2f ratio %.2f'%(A[...,0].mean(),A[...,1].mean(),A[...,1].mean()/A[...,0].mean()))
