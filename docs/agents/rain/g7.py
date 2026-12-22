exec(open('/tmp/claude-0/wt/rain/_tmp/a.py').read());import pickle,contextlib,io
sys.path[:0]=[R+'scripts/cyclone/mm',R+'scripts/cyclone/analysis',R+'scripts/regional']
import mm2,ourens as OE,landinit,vi1,vi2,r5_link as RL
LVL=(850,700,500,400)
def prof(C,la,lo,rmax=300.):
    """own centre + mean tangential wind 100-300 km, and centre offset by level"""
    vt,a,o=vi2.centre(C,la,lo,rmax);LA,LO=np.meshgrid(C['lat'],C['lon']);pc=.5*(C['pb'][1:]+C['pb'][:-1]);d=vi1.dist_km(LA,LO,a,o);lp=np.log(pc);out=[]
    x=(LO-o)*np.cos(np.radians(a));y=LA-a;r=np.maximum(np.hypot(x,y),1e-6);VT=(C['v']*x-C['u']*y)/r;UR=(C['u']*x+C['v']*y)/r;ring=(d>=100)&(d<300)
    def at(X,p):
        q=np.log(p*100.);j=np.clip((lp<q).sum(0)-1,0,len(lp)-2);t=lambda X,k:np.take_along_axis(X,k[None],0)[0];l0,l1=t(lp,j),t(lp,j+1);f=np.clip((q-l0)/(l1-l0),0,1);return t(X,j)+f*(t(X,j+1)-t(X,j))
    vts=[round(float(at(VT,p)[ring].mean()),1) for p in LVL];rg2=(d>=225)&(d<375);ur=[round(float(at(UR,p)[rg2].mean()),1) for p in(925,850,700,200)]
    c5=None;kk=[int(np.argmin(abs(pc.mean((1,2))-5e4)))]
    z=max((vi2.vt_mean(C,LA,LO,a+yy,o+xx,kk),yy,xx) for yy in np.arange(-3,3.1,.3) for xx in np.arange(-3,3.1,.3));tw=None
    if 'q' in C: tw=round(float(((C['q']*np.diff(C['pb'],axis=0)).sum(0)/9.81)[d<300].mean()),1)
    return dict(vt=vts,own500=round(z[0],1),tilt=int(np.hypot(z[1],z[2]*np.cos(np.radians(a)))*111),ur=ur,cwv=tw,c=(round(a,1),round(o,1)))
def grid(F,lat,lon,levs,ps):          # pressure-level field [lev,lat,lon] (hPa top first) -> columns dict
    i=np.argsort(lat);w=(lat[i]>=0)&(lat[i]<=25);x=(lon>=69)&(lon<=98);g=lambda A:np.swapaxes(np.asarray(A,float)[...,i[w],:][...,x],-1,-2)
    p=np.asarray(levs,float)*100;h=np.r_[p[0]*.5,.5*(p[1:]+p[:-1]),p[-1]+.5*(p[-1]-p[-2])][:,None,None]*np.ones((1,x.sum(),w.sum()));P_=g(ps)[None];return dict(u=g(F['u']),v=g(F['v']),q=g(F['q']),lat=lat[i][w],lon=lon[x],pb=np.minimum(h,P_))
if __name__=='__main__':
    Z=np.load(R+'_tmp/lib5.npz');V3=[str(x) for x in Z['v3']];V2=[str(x) for x in Z['v2']];TT=[str(t) for t in Z['times']];H=np.load(S+'hric_fields.npz');hv3,hv2=list(H['v3']),list(H['v2']);HT=[str(t) for t in H['times']]
    C_=json.load(open(R+'data/cyclone/kaggle_cfg/lib84_cand2_sshr.json'));Sx=dict(C_['variants'][0]['set']);Sx.pop('sst_hr',None);M=object.__new__(mm2.Model);_x,_w=np.polynomial.legendre.leggauss(256);M.S=dict(mm2.DEFAULTS,**Sx);M.lat=np.degrees(np.arcsin(_x));M.lon=np.arange(512)*360/512;M.LO,M.LA=np.meshgrid(M.lon,M.lat);M.LO,M.LA=M.LO.T,M.LA.T
    _L=np.load(S+'r5b/lb_nivar.npz');assert np.abs(M.lat[np.searchsorted(M.lat,_L['lat'][0]-1e-3):][:len(_L['lat'])]-_L['lat']).max()<1e-3 and np.isin(np.round(_L['lon'],4),np.round(M.lon,4)).all();K3=dict(u='u_component_of_wind',v='v_component_of_wind',q='specific_humidity',T='temperature');RES={}
    for s in ST:
        l=s.lower();b=S+f'r5b2/lb_{l}.npz';b=b if os.path.exists(b) else S+f'r5b/lb_{l}.npz';L=np.load(b);t0=str(L['t0']);p=[q for q in IB[s.upper()]['pts'] if q[0]==t0][0];la,lo=p[1],p[2];k=TT.index(t0);out={}
        i=HT.index(t0);out['1 ERA5 0.25 deg']=prof(grid({a:H['f3'][i][hv3.index(n)] for a,n in K3.items()},np.asarray(H['lats'],float),np.asarray(H['lons'],float),H['levs'],H['f2'][i][hv2.index('surface_pressure')]),la,lo)
        out['2 library 1.5 deg/13 lev']=prof(grid({a:Z['f3'][k][V3.index(n)] for a,n in K3.items()},np.asarray(Z['lats'],float),np.asarray(Z['lons'],float),Z['levs'],Z['f2'][k][V2.index('surface_pressure')]),la,lo)
        N=lambda x:M.to_nodes(np.asarray(x,float),Z['lats'],Z['lons']);T3,Q3,U3,V_=(np.asarray(N(Z['f3'][k][V3.index(K3[a])])) for a in('T','q','u','v'));ps=np.asarray(N(Z['f2'][k][V2.index('surface_pressure')]));M._bogus_zs=np.maximum(np.asarray(N(Z['f2'][k][V2.index('geopotential_at_surface')]))/9.80616,0)
        def ng(U,V,Q,P_):
            ix=(M.lon>=69)&(M.lon<=98);iy=(M.lat>=0)&(M.lat<=25);lv=np.asarray(Z['levs'],float)*100;h=np.r_[lv[0]*.5,.5*(lv[1:]+lv[:-1]),1.05e5][:,None,None]*np.ones((1,ix.sum(),iy.sum()));c=lambda A:np.asarray(A,float)[...,ix,:][...,iy];return dict(u=c(U),v=c(V),q=c(Q),lat=np.asarray(M.lat)[iy],lon=np.asarray(M.lon)[ix],pb=np.minimum(h,c(P_)))
        out['3 on T170 grid']=prof(ng(U3,V_,Q3,ps),la,lo);r=M.bogus(T3,Q3,U3,V_,ps,np.asarray(Z['levs'],float),lat=la,lon=lo,vmax_kt=p[3] or 25.);out['4 after relocation']=prof(ng(r[2],r[3],r[1],r[4]),la,lo)
        G=json.load(open(S+'vi1g/final_sc2.json'))['storms'][s]['rows'];c=(la,lo)
        for h in(0,1,3,6,12,24):
            q=prof(RL.lbc_columns({x:(L[x][3*h:3*h+1] if L[x].ndim>=3 and len(L[x])>300 else L[x]) for x in('T','q','u','v','ps','Ak','Bk','zs','lon','lat')},0),*c,rmax=300. if h==0 else 150.);c=q['c'];out[f'5 run {h:02d} h']=q
        y=t0[:4];D=np.load(R+f'_tmp/days_{y}.npz');T=[str(t) for t in D['times']]
        for h in(0,12,24,6,18,30):
            t=(P(t0)+dt.timedelta(hours=h)).strftime('%Y%m%d%H');qb=[q for q in IB[s.upper()]['pts'] if P(q[0])==P(t0)+dt.timedelta(hours=h)]
            if t in T and qb:
                j=T.index(t);ef=lambda k_:D[k_][j].astype(float)*float(D[k_+'__scale'])+float(D[k_+'__off']);LX=(200,300,500,700,850,925);out[f'6 ERA5 1 deg {h:02d} h']=prof(grid({a:np.stack([ef(f'{a}{z}') for z in LX])/(1000 if a=='q' else 1) for a in 'uvq'},np.asarray(D['lat'],float),np.asarray(D['lon'],float),LX,np.full((41,61),1.0e5)),qb[0][1],qb[0][2],200.)
        RES[s]=out;print(s)
        for n in sorted(out): q=out[n];print(f'   {n:26s} Vt 850/700/500/400 {q["vt"]} own-centre 500 hPa {q["own500"]} tilt {q["tilt"]} km | radial wind 925/850/700/200 {q["ur"]} cwv {q["cwv"]} at {q["c"]}',flush=True)
    pickle.dump(RES,open(R+'_tmp/g7.pkl','wb'))
