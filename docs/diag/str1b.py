exec(open('/tmp/claude-0/s5/str1.py').read().split('for s in A:')[0])
import os
def es(T):return 611.2*np.exp(17.67*(T-273.15)/(T-29.65))
for s in A:
    l=s.lower();b=S+f'r5b2/lb_{l}.npz';b=b if os.path.exists(b) else S+f'r5b/lb_{l}.npz'
    z=np.load(b,allow_pickle=True);D={k:(z[k][:1] if z[k].ndim>=3 else z[k]) for k in z.files}
    v=json.load(open(S+f'vi1g/vi1_{l}.json'))['vi1'];la,lo=v['lat0'],v['lon0']
    for nm,C in(('T170',L.lbc_columns(D,0)),('ERA5',L.hric_columns(S+'hric_fields.npz',str(z['t0'])))):
        LAT,LON=np.meshgrid(C['lat'],C['lon']);d=vi1.dist_km(LAT,LON,la,lo);pb=C['pb'];pc=.5*(pb[1:]+pb[:-1]);out=[]
        for fl in(0,1):
            T,q=(vi1.fill(C[k],d,400.) if fl else np.array(C[k]) for k in('T','q'));rh=q*pc/(.622+.378*q)/es(T)*100
            for p0,p1 in((7e4,8.5e4),(4e4,7e4)):
                w=np.clip(np.minimum(pb[1:],p1)-np.maximum(pb[:-1],p0),0,None)*(d<=200);out.append(round((rh*w).sum()/w.sum()))
            w=np.diff(pb,axis=0)*(d<=200);out.append(round((q*w).sum()/9.81/(d<=200).sum(),1))
        # vorticity depth: mean tangential wind 100-300km
        x=(LON-lo)*math.cos(math.radians(la));y=LAT-la;r=np.hypot(x,y)+1e-6;vt=(C['v']*x-C['u']*y)/r
        vv=[]
        for p in(9e4,8.5e4,7e4,5e4,3e4):
            w=(np.abs(np.log(pc/p))<.08)*((d>75)&(d<=300));vv.append(round((vt*w).sum()/max(w.sum(),1),1))
        print(s,nm,'RH850-700,RH700-400,TPW before',out[:3],'after fill',out[3:],'Vt 900/850/700/500/300',vv)
