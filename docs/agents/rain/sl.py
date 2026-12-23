import sys,os;sys.argv=['x'];os.environ['R3D_X64']='0'
exec(open('/tmp/claude-0/wt/rain/_tmp/a.py').read());sys.path[:0]=[R+'scripts/regional',R+'scripts/cyclone/mm']
import vi1,vi2,r4phys,jax,jax.numpy as jnp
H=np.load(S+'hric_fields.npz');v3=list(H['v3']);v2=list(H['v2']);PL=np.asarray(H['levs'],float);HT=[str(t) for t in H['times']];hla=np.asarray(H['lats'],float)[::-1];hlo=np.asarray(H['lons'],float);F3,F2=H['f3'],H['f2']
CFG=json.load(open(R+'data/cyclone/kaggle_cfg/lib84_cand2_sshr.json'))['variants'][0]['set'];Z=np.load(R+'_tmp/lib5.npz');zV=[str(x) for x in Z['v3']];zT=[str(x) for x in Z['times']]
L13=[50,100,150,200,250,300,400,500,600,700,850,925,1000];L14=[1000,925,850,700,600,500,400,300,250,200,150,100,50,10];L37=[p for p in PL if p>=50]
NM=dict(T='temperature',q='specific_humidity',u='u_component_of_wind',v='v_component_of_wind')
sat=lambda T,p:611.2*np.exp(17.67*(T-273.15)/(T-29.65))
def fld(i,lv,n,smooth):
    """[lev, lat S->N, lon] on the 0.25 grid; n = box size (cells); smooth 'node' = mean then sampled at the node, 'grid' = mean stored on an n-cell grid, then bilinear"""
    o={}
    for a,nm in NM.items():
        X=F3[i,v3.index(nm)][[int(np.where(PL==p)[0][0]) for p in lv]][:,::-1].astype(float);X=ndi.uniform_filter(X,(1,n,n),mode='nearest') if n>1 else X
        if smooth=='grid':
            la,lo=hla[::n-1 if n==7 else n],hlo[::n-1 if n==7 else n];G_,g_=np.meshgrid(np.clip(hla,la[0],la[-1]),np.clip(hlo,lo[0],lo[-1]),indexing='ij');X=np.stack([RGI((la,lo),x[::n-1 if n==7 else n,::n-1 if n==7 else n])((G_,g_)) for x in X])
        o[a]=X
    return o
def columns(o,lv,ps,Ak,Bk,la,lo):
    P_=np.stack(np.meshgrid(lo,la,indexing='ij'),-1)[...,::-1];s=np.argsort(lv);lp=np.log(np.asarray(lv,float)[s]*100);pb=Ak[:,None,None]+Bk[:,None,None]*ps[None];pc=.5*(pb[1:]+pb[:-1]);x=np.log(pc);r={}
    for a in o:
        X=np.stack([RGI((hla,hlo),f)(P_) for f in o[a][s]]);j=np.clip(np.searchsorted(lp,x,'right')-1,0,len(lp)-2);w=np.clip((x-lp[j])/(lp[j+1]-lp[j]),0,1);r[a]=(1-w)*np.take_along_axis(X,j,0)+w*np.take_along_axis(X,j+1,0)
    return r,pb
PH={}
def rain(key,c,pb,LA,LO,land,L,dx):
    nx,ny=LA.shape
    if key not in PH:
        M=r4phys.make_physics(CFG,nx,ny,len(pb)-1,1200.,LA,LO,extra=dict(evap_out=1,rad_every=1,dx_m=dx),land=land);PH[key]=(M,jax.jit(lambda T,q,u,v,ps,pp,cr,ld,la,lo:r4phys._cols(M,T,q,u,v,ps,pp,cr,ld,la,lo)))
    M,fn=PH[key];pp=tuple(jnp.asarray(a,jnp.float32) for a in(.5*(pb[1:]+pb[:-1]),np.diff(pb,axis=0),pb));T,q,u,v=(jnp.asarray(np.maximum(c[a],0) if a=='q' else c[a],jnp.float32) for a in('T','q','u','v'));I=lambda F:RGI((L['lon'].astype(float),L['lat'].astype(float)),np.moveaxis(np.asarray(F,float),(-2,-1),(0,1)),bounds_error=False,fill_value=None)(np.stack([LO,LA],-1))
    sst=I(np.where(L['sst'][0]>200,L['sst'][0],302.)).astype(np.float32);sst=np.where(land,0,sst).astype(np.float32);cr=r4phys.make_carry(M,I(L['tl'][0]).astype(np.float32),sst,float(L['doy0']),float(L['utc0']),np.asarray(c['T'],np.float32),land_init=dict(tl=I(L['tl'][0]).astype(np.float32),w=I(L['w0']).astype(np.float32),ts=np.moveaxis(I(L['ts0']),-1,0).astype(np.float32)))
    for n in range(4):_,cr,dd=fn(T,q,u,v,pp[2][-1],pp,cr,jnp.asarray(land),jnp.asarray(LA,jnp.float32),jnp.asarray(LO,jnp.float32))
    return (np.asarray(dd['rain'])+np.asarray(dd['caut']))*3600,(np.asarray(dd['h_deep'],float)*np.asarray(pp[1])).sum(0)*1004.6/2.5e6*3600/9.81
def stats(c,pb,LA,LO,cen,rn,dp_):
    d=vi1.dist_km(LA,LO,*cen);m=d<300;pc=.5*(pb[1:]+pb[:-1]);rh=c['q']*pc/(.622+.378*c['q'])/sat(c['T'],pc);w=(pc>3e4)&(pc<8e4);ss=100*((rh*w)[:,m].max(0)>.97).mean()
    x=(LO-cen[1])*np.cos(np.radians(cen[0]));y=LA-cen[0];r=np.maximum(np.hypot(x,y),1e-6);VT=(c['v']*x-c['u']*y)/r;g=(d>=100)&(d<300);vt=[float(VT[np.abs(pc[:,g].mean(1)-p).argmin()][g].mean()) for p in(85000,50000)];return dict(rain=float(rn[m].mean()),conv=float(dp_[m].mean()),sat=float(ss),v85=vt[0],v50=vt[1])
add=lambda x:sorted(set(L14)|set(x))
G=dict(b950_975=[950,975],b875_900=[875,900],b775_825=[775,800,825],b750=[750],b650=[650],b550=[550],b450=[450],b350=[350],up=[70,125,175,225])
CASE={'1.5/13 (today)':(L13,7,'grid'),'1.5/37':(L37,7,'grid'),'0.75/13':(L13,3,'node'),'0.75/37 node':(L37,3,'node'),'0.75/37 on 0.75 grid':(L37,3,'grid'),'0.25 sampled/37':(L37,1,'node'),'0.75/14 live':(L14,3,'node'),**{'14+'+k:(add(v),3,'node') for k,v in G.items()},'14+all below 700':(add([950,975,875,900,775,800,825,750]),3,'node'),'GFS list':(add([950,975,900,800,750,650,550,450,350]),3,'node')}
if __name__=='__main__':
    RES={}
    for s in ST:
        b=S+f'r5b2/lb_{s.lower()}.npz';b=b if os.path.exists(b) else S+f'r5b/lb_{s.lower()}.npz';L=np.load(b);L={k:(L[k][:1] if L[k].ndim>=3 and len(L[k])>300 else L[k]) for k in L.files};t0=str(L['t0']);i=HT.index(t0);p=[q for q in IB[s.upper()]['pts'] if q[0]==t0][0]
        psh=F2[i,v2.index('surface_pressure')][::-1].astype(float);o=fld(i,L37,1,'node')
        # reference
        Cc=dict(u=np.swapaxes(o['u'],1,2),v=np.swapaxes(o['v'],1,2),lat=hla,lon=hlo,pb=(np.r_[2500.,.5*(np.array(L37)[1:]+np.array(L37)[:-1])*100,101500.])[:,None,None]*np.ones((1,len(hlo),len(hla))));cen=vi2.centre(Cc,p[1],p[2])[1:]
        a0,o0=round(cen[0]*4)/4,round(cen[1]*4)/4;la=np.arange(a0-4,a0+4.01,.25);lo=np.arange(o0-4,o0+4.01,.25);la=np.clip(la,hla[0],hla[-1]);LO,LA=np.meshgrid(lo,la,indexing='ij');sg=np.linspace(0,1,61)**1.6;Ak,Bk=10000*0+100.*(1-sg),sg;P2=np.stack([LA,LO],-1);ps=RGI((hla,hlo),psh)(P2);land=RGI((hla,hlo),F2[i,v2.index('land_sea_mask')][::-1].astype(float))(P2)>.5
        c,pb=columns(o,L37,ps,Ak,Bk,la,lo);rn,dc=rain('ref',c,pb,LA,LO,land,L,28000.);RES[s,'REF 0.25/37, 60 layers']=stats(c,pb,LA,LO,cen,rn,dc)
        gx,gy=L['lon'].astype(float),L['lat'].astype(float);GO,GA=np.meshgrid(gx,gy,indexing='ij');ld=L['land'].astype(bool);ps3=ndi.uniform_filter(psh,3,mode='nearest');psg=RGI((hla,hlo),ps3)(np.stack([GA,GO],-1))
        for n,(lv,k,sm) in CASE.items():
            c,pb=columns(fld(i,lv,k,sm),lv,psg,L['Ak'],L['Bk'],gy,gx);rn,dc=rain('t170',c,pb,GA,GO,ld,L,78187.);RES[s,n]=stats(c,pb,GA,GO,cen,rn,dc)
        print(s,'done',flush=True)
    import pickle;pickle.dump(RES,open(R+'_tmp/sl.pkl','wb'))
    print('%-26s'%'start','rain mm/h per storm (N Mi Ma F G) mean | convective mean | saturated % | swirl 850, 500 / ref (min over storms)')
    for n in ['REF 0.25/37, 60 layers']+list(CASE):
        q=[RES[s,n] for s in ST];f=[RES[s,'REF 0.25/37, 60 layers'] for s in ST];print('%-26s'%n,' '.join('%.2f'%x['rain'] for x in q),'= %.2f'%np.mean([x['rain'] for x in q]),'| %.2f'%np.mean([x['conv'] for x in q]),'| %.0f'%np.mean([x['sat'] for x in q]),'| %.2f %.2f'%(min(x['v85']/y['v85'] for x,y in zip(q,f)),min(x['v50']/y['v50'] for x,y in zip(q,f))),'| min rain ratio %.2f'%min(x['rain']/y['rain'] for x,y in zip(q,f)))
