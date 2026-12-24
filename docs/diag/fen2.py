"""FEN-2 (registered 24 Dec): is the 80 km storm's outer circulation too strong in general? 850 hPa swirl against ERA5."""
import sys,math,numpy as np,datetime as D,json
S='/tmp/claude-0/s5/';sys.path.insert(0,'/tmp/claude-0/disp/scripts/regional')
import r5_nudge
bt=json.load(open('/tmp/claude-0/disp/data/cyclone/ibtracs_bob.json'))
def sw(U,V,la,lo,a,o,r0,r1):
    X=(lo-o)*math.cos(math.radians(a))*111.2;Y=(la-a)*111.2;r=np.hypot(X,Y);m=(r>r0)&(r<=r1);return ((-U*Y+V*X)/r)[m].mean()
def lev(L,n,q=850):
    ps=L['ps'][n].astype(float);pb=L['Ak'][:,None,None]+L['Bk'][:,None,None]*ps[None];lp=np.log(np.maximum(.5*(pb[1:]+pb[:-1]),1));x=np.log(q*100.);k=np.clip((lp<x).sum(0)-1,0,lp.shape[0]-2)[None]
    t=lambda a:(np.take_along_axis(a,k,0)[0],np.take_along_axis(a,k+1,0)[0]);l0,l1=t(lp);w=(x-l0)/(l1-l0);return [(1-w)*a+w*b for a,b in(t(L[c+'_'][n].astype(float)) for c in'uv')]
def track(f,la,lo,s0,hs):
    c=s0;o={}
    for h in hs:
        u,v=f(h);c=r5_nudge.ring_centre(u,v,la,lo,c,250.) or c;o[h]=c
    return o
for vn,vd,names in(('control','cghlb',('gaja_2018','mandous_2022','nivar_2020','michaung_2023','fengal_2024')),('control','x1lb',('burevi_2020','ditwah_2025')),('gifs2','gd_gifs2',('gaja_2018','mandous_2022','nivar_2020','michaung_2023','fengal_2024'))):
    for nm in names:
        s=nm.split('_')[0];Z=np.load(f'{S}{vd}/lb_{s}.npz',allow_pickle=True);L={k:Z[k] for k in('ps','Ak','Bk')};L['u_'],L['v_']=Z['u'],Z['v'];dt=float(Z['dt']);t0=D.datetime.strptime(str(Z['t0']),'%Y-%m-%dT%H')
        GO,GA=np.meshgrid(Z['lon'].astype(float),Z['lat'].astype(float),indexing='ij');E=np.load(S+nm+'.npz',allow_pickle=True);et=list(E['times']);dec=lambda k,n:E[k][n]*float(E[k+'__scale'])+float(E[k+'__off']);ELA,ELO=np.meshgrid(E['lat'].astype(float),E['lon'].astype(float),indexing='ij')
        b={q[0]:(q[1],q[2]) for x in bt if x['name'].lower()==s and x['season']==int(nm[-4:]) for q in x['pts']};key=lambda h:(t0+D.timedelta(hours=h)).strftime('%Y-%m-%dT%H');er=lambda h:et.index((t0+D.timedelta(hours=h)).strftime('%Y%m%d%H'))
        if key(0) not in b: print(nm,'no start in best track',key(0));continue
        g=lambda h:lev(L,round(h*3600/dt));tr=track(g,GA,GO,b[key(0)],range(0,97,6));row=[];ex=[]
        for h in(0,24,48,72,96):
            try: e=[dec(f'{c}850',er(h)) for c in'uv']
            except ValueError: row.append(f'{h}h -');continue
            if key(h) not in b: row.append(f'{h}h (storm over)');continue
            c=r5_nudge.ring_centre(*e,ELA,ELO,b[key(h)],160.) or b[key(h)];m,o=sw(*g(h),GA,GO,*tr[h],300,800),sw(*e,ELA,ELO,*c,300,800);row.append('%dh %.1f/%.1f %+.0f%%'%(h,m,o,100*(m/o-1)))
        er_=lambda h:(tr[h][0]-b[key(h)][0])*111.2 if key(h) in b else np.nan;last=max(h for h in(48,72,96) if key(h) in b);print('%-8s %-14s'%(vn,nm),' | '.join(row),'| north error 24 h %.0f, %d h %.0f km'%(er_(24),last,er_(last)))
