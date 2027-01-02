import sys,json,numpy as np,datetime as D,math
sys.argv=['x'];import importlib.util as u
sp=u.spec_from_file_location('sc','/tmp/claude-0/disp/scripts/regional/sc3_score.py');sc=u.module_from_spec(sp)
try: sp.loader.exec_module(sc)
except SystemExit: pass
q=open('/tmp/claude-0/disp/docs/diag/lf2_motion.py').read();i=q.index("ST=[('cgh'");j=q.index("\n",i);g={};exec(q[:i]+"ST=[('cgh','pkgb2',x) for x in('nivar','michaung')]"+q[j:q.index("def seg(")],g)
J=json.load(open('/tmp/claude-0/sc_new.json'))['storms']
for st in('nivar','michaung'):
    G=J[st.capitalize()]['cand']['S']['glob'];print(st,'landfall',G['lf_state'],G['lf_at'],'start',J[st.capitalize()]['cand']['t0'])
    L=np.load(f'/tmp/claude-0/s5/pkgb2/lb_{st}.npz');lo,la=L['lon'].astype(float),L['lat'].astype(float);GA,GO=np.broadcast_to(la,(len(lo),len(la))),np.broadcast_to(lo[:,None],(len(lo),len(la)));dt=float(L['dt'])
    a={int(r[0]):r for r in g['R'][st]['g80']}
    for h in range(60,109,6):
        if h not in a or not np.isfinite(a[h][:5]).all(): continue
        r=a[h];c=(r[3]+r[1]/111.2,r[4]+r[2]/111.2/math.cos(math.radians(r[3])));n=round(h*3600/dt);T=L['T'][n,-1].astype(float);p=L['ps'][n].astype(float)/100*np.exp(9.80616*L['zs']/(287.04*(T+.00325*L['zs'])));d=sc.dist(c[0],c[1],GA,GO);w=np.hypot(L['u'][n,-1].astype(float),L['v'][n,-1].astype(float));k=np.unravel_index(d.argmin(),d.shape)
        pm=np.where(d<=300,p,np.inf);z=np.unravel_index(pm.argmin(),pm.shape);print('  h%d model %.1fN %.1fE land %.2f | real %.1fN %.1fE | centre p %.1f ring p %.1f max wind<300km %.0f | lowest p at %.1fN %.1fE'%(h,*c,L['land'][k],r[3],r[4],p[d<=150].min(),p[(d>400)&(d<600)].mean(),w[d<=300].max(),la[z[1]],lo[z[0]]))
