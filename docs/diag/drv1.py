"""DRV-1 (registered 24 Dec): level of the 80 km steering error, east-west and north-south."""
s=open('/tmp/claude-0/disp/docs/diag/fen2.py').read();exec(s[:s.index("for vn,vd,names in")])
t=open('/tmp/claude-0/disp/docs/diag/lf3_steer.py').read();exec(t[t.index('def env('):t.index("W=[(6,30)")])
P=(925,850,700,500,300,200)
for vn,vd in(('control','cghlb'),('gifs2','gd_gifs2')):
    for nm in('nivar_2020','michaung_2023','fengal_2024','gaja_2018','mandous_2022'):
        s=nm.split('_')[0];Z=np.load(f'{S}{vd}/lb_{s}.npz',allow_pickle=True);L={k:Z[k] for k in('ps','Ak','Bk')};L['u_'],L['v_']=Z['u'],Z['v'];dt=float(Z['dt']);t0=D.datetime.strptime(str(Z['t0']),'%Y-%m-%dT%H')
        GO,GA=np.meshgrid(Z['lon'].astype(float),Z['lat'].astype(float),indexing='ij');E=np.load(S+nm+'.npz',allow_pickle=True);et=list(E['times']);dec=lambda k,n:E[k][n]*float(E[k+'__scale'])+float(E[k+'__off']);ELA,ELO=np.meshgrid(E['lat'].astype(float),E['lon'].astype(float),indexing='ij')
        b={q[0]:(q[1],q[2]) for x in bt if x['name'].lower()==s and x['season']==int(nm[-4:]) for q in x['pts']};key=lambda h:(t0+D.timedelta(hours=h)).strftime('%Y-%m-%dT%H')
        g=lambda h,q=850:lev(L,round(h*3600/dt),q);tr=track(g,GA,GO,b[key(0)],range(0,73,6));A=[];B=[];O=[];M=[]
        for h in range(12,61,6):
            n=et.index((t0+D.timedelta(hours=h)).strftime('%Y%m%d%H'));a=[];c=[];o=[]
            for q in P:
                m=g(h,q);e=[dec(f'{k}{q}',n) for k in'uv'];x,y=env(*m,GA,GO,*tr[h]),env(*e,ELA,ELO,*b[key(h)]);a.append(x-y);o.append(y)
                w=(GA>5)&(GA<20)&(GO>71)&(GO<96);z=(ELA>5)&(ELA<20)&(ELO>71)&(ELO<96);c.append([m[i][w].mean()-e[i][z].mean() for i in(0,1)])
            A.append(a);B.append(c);O.append(o)
            k=111.2/21.6/2;mv=lambda d,f:np.array([(f(h+6)[1]-f(h-6)[1])*math.cos(math.radians(f(h)[0])),f(h+6)[0]-f(h-6)[0]])*111.2/43.2;M.append(mv(0,lambda j:tr[j])-mv(0,lambda j:b[key(j)]))
        A,B,O,M=(np.mean(x,0) for x in(A,B,O,M));f=lambda a,i:' '.join('%5.1f'%x[i] for x in a)
        print('%-7s %-13s motion error E %.1f N %.1f m/s | storm env E %s  N %s | box mean E %s N %s | ERA5 env E %s'%(vn,nm,*M,f(A,0),f(A,1),f(B,0),f(B,1),f(O,0)))
print('levels',P)
