import sys;sys.argv=['x']
exec(open('/tmp/claude-0/wt/rain/_tmp/g5.py').read().split("if __name__=='__main__'")[0])
os.environ['R3D_X64']='0';import r4phys,mm2,jax,jax.numpy as jnp,time
CFG=json.load(open(R+'data/cyclone/kaggle_cfg/lib84_cand2_sshr.json'))['variants'][0]['set'];O=pickle.load(open(R+'_tmp/g5.pkl','rb'));RES={}
VAR=dict(cur={},ifs=json.loads(os.environ['V2SET']))
def setup(v,nx,ny,L,land,LA,LO):
    M=r4phys.make_physics(dict(CFG,**VAR[v]),nx,ny,L,1200.,LA,LO,extra=dict(evap_out=1,rad_every=1,dx_m=78187.,ifs_n=170),land=land);return M
HRS=(0,3,6,12,24)
for v in VAR:
    M=None
    for s in ST:
        l=s.lower();b=S+f'r5b2/lb_{l}.npz';b=b if os.path.exists(b) else S+f'r5b/lb_{l}.npz';Z=np.load(b);ix=[3*h for h in HRS];D={k:Z[k][ix].astype(np.float32) for k in('T','q','u','v','ps','sst','tl')};gx,gy=Z['lon'].astype(float),Z['lat'].astype(float);LO,LA=np.meshgrid(gx,gy,indexing='ij');land=Z['land'].astype(bool);nx,ny=LA.shape;Ak,Bk=Z['Ak'],Z['Bk'];rn=Z['rain']
        if M is None:
            M=setup(v,nx,ny,32,land,LA,LO);G0=M.gw;MU=np.asarray(mm2.load_gwd(None,LA.astype(np.float32),LO.astype(np.float32))['mu']) if G0 is not None else None
            fn=jax.jit(lambda T,q,u,vv,ps,pp,cr,ld:r4phys._cols(M,T,q,u,vv,ps,pp,cr,ld,jnp.asarray(LA,jnp.float32),jnp.asarray(LO,jnp.float32)))
        for i,h in enumerate(HRS):
            ps=jnp.asarray(D['ps'][i]);pb=Ak[:,None,None]+Bk[:,None,None]*D['ps'][i][None];pp=tuple(jnp.asarray(a,jnp.float32) for a in(.5*(pb[1:]+pb[:-1]),np.diff(pb,axis=0),pb));T,q,u,w=(jnp.asarray(D[k][i]) for k in('T','q','u','v'))
            ts=np.asarray(Z['ts0'],np.float32);cr=r4phys.make_carry(M,D['tl'][i],D['sst'][i],float(Z['doy0']),float(Z['utc0'])+0*h,D['T'][0],q_start=D['q'][i],land_init=dict(tl=D['tl'][i],w=np.asarray(Z['w0'],np.float32),ts=ts));cr=dict(cr,t=jnp.float32(h*3600.))
            for n in range(4):                                             # frozen T, q: let the prognostic cloud adjust
                tnd,cr,dd=fn(T,q,u,w,ps,pp,cr,jnp.asarray(land))
            c=O[s]['K'][h];d=vi1.dist_km(LA,LO,*c);m=d<300;wt=np.cos(np.radians(LA))*m;wt=wt/wt.sum();a=lambda x:(np.asarray(x,float)*wt).sum((-2,-1));dp=np.asarray(pp[1]);pc=a(np.asarray(pp[0]))
            hd,hs,hl=(a(dd[k]) for k in('h_deep','h_shal','h_lsc'));cn=a(dd['cnet'])*2.5e6/1004.6;dm=a(dp);tot=hd+hs+hl+cn;W=lambda x,lo=0,hi=1.1e5:float((x*dm*((pc>=lo)&(pc<hi))).sum()/9.81*1004.6/2.5e6*3600)
            RES[v,s,h]=dict(pc=pc,dm=dm,deep=hd*86400,sh=hs*86400,ls=hl*86400,cn=cn*86400,rain=float(a(np.asarray(dd['rain'])+np.asarray(dd['caut']))*3600),col=W(tot),deepcol=W(hd),cncol=W(cn),up=W(tot,0,5e4),run=float(a((rn[3*h+3]-rn[3*h])))) 
print('300 km mean, mm/h rain-equivalent heating on the same stored states. run = rain the T170 run made in the next hour')
for s in ST:
    for h in HRS:
        x,y=RES['cur',s,h],RES['ifs',s,h];print(f'{s:9s}{h:3d}h run {x["run"]:.2f} | current: conv {x["deepcol"]:.2f} cloud {x["cncol"]:.2f} total {x["col"]:.2f} above500 {x["up"]:.2f} rain {x["rain"]:.2f} | IFS: conv {y["deepcol"]:.2f} cloud {y["cncol"]:.2f} total {y["col"]:.2f} above500 {y["up"]:.2f} rain {y["rain"]:.2f} | IFS/current total {y["col"]/x["col"]:.2f} above500 {y["up"]/max(x["up"],.01):.2f}')
pickle.dump(RES,open(R+'_tmp/ib2.pkl','wb'))
for s in('Nivar','Mandous'):
    print(s,'0-6 h mean total heating K/day by level hPa');
    for v in VAR:
        p=np.mean([RES[v,s,h]['pc'] for h in(0,3,6)],0);t=np.mean([sum(RES[v,s,h][k] for k in('deep','sh','ls','cn')) for h in(0,3,6)],0);print('  ',v,[(int(a/100),round(float(b),1)) for a,b in zip(p,t) if a>8e3][::2])
