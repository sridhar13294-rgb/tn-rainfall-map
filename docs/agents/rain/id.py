"""why so little rain at hour 0: saturation of the start columns vs 6-24 h, run and ERA5 0.25 deg start"""
exec(open('/tmp/claude-0/wt/rain/_tmp/a.py').read());import pickle
sys.path.insert(0,R+'scripts/regional');import vi1
O=pickle.load(open(R+'_tmp/g5.pkl','rb'));es=lambda T:611.2*np.exp(17.67*(T-273.15)/(T-29.65));H=np.load(S+'hric_fields.npz');v3=list(H['v3']);HT=[str(t) for t in H['times']]
def rh(q,T,p):return q*p/(.622+.378*q)/es(T)*100
for s in ST:
    l=s.lower();b=S+f'r5b2/lb_{l}.npz';b=b if os.path.exists(b) else S+f'r5b/lb_{l}.npz';Z=np.load(b);gx,gy=Z['lon'].astype(float),Z['lat'].astype(float);LO,LA=np.meshgrid(gx,gy,indexing='ij');Q,T,PS=Z['q'][:73],Z['T'][:73],Z['ps'][:73];o=[]
    for h in(0,1,3,6,12,24):
        pb=Z['Ak'][:,None,None]+Z['Bk'][:,None,None]*PS[3*h];p=.5*(pb[1:]+pb[:-1]);m=vi1.dist_km(LA,LO,*O[s]['K'][h])<300;x=rh(Q[3*h],T[3*h],p);f=lambda a,b_:(x*((p>=a)&(p<b_)))[:,m].sum()/((p>=a)&(p<b_))[:,m].sum()
        satf=100*((x*((p>3e4)&(p<8e4)))[:,m].max(0)>97).mean();o.append((h,round(f(7e4,8.5e4)),round(f(5e4,7e4)),round(f(3e4,5e4)),round(satf)))
    i=HT.index(str(Z['t0']));lo,la=np.meshgrid(H['lons'],H['lats']);m=vi1.dist_km(la,lo,*O[s]['K'][0])<300;lv=list(H['levs']);e=[round(float(np.mean([rh(H['f3'][i][v3.index('specific_humidity')][lv.index(k)].astype(float),H['f3'][i][v3.index('temperature')][lv.index(k)].astype(float),k*100.)[m].mean() for k in ks]))) for ks in((700,750,800),(500,600,650),(300,350,400))]
    x=np.stack([rh(H['f3'][i][v3.index('specific_humidity')][lv.index(k)].astype(float),H['f3'][i][v3.index('temperature')][lv.index(k)].astype(float),k*100.)[m] for k in(300,350,400,450,500,550,600,650,700,750,800)])
    print(s,'RH% 850-700/700-500/500-300, share of columns saturated somewhere (>97 %) by hour',o,'| ERA5 0.25 start',e,round(100*(x.max(0)>97).mean()))
