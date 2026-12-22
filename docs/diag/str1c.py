exec(open('/tmp/claude-0/s5/str1.py').read().split('for s in A:')[0])
import os
for s in A:
    l=s.lower();b=S+f'r5b2/lb_{l}.npz';b=b if os.path.exists(b) else S+f'r5b/lb_{l}.npz'
    z=np.load(b,allow_pickle=True);D={k:(z[k][:1] if z[k].ndim>=3 else z[k]) for k in z.files};v=json.load(open(S+f'vi1g/vi1_{l}.json'))['vi1'];la,lo=v['lat0'],v['lon0'];C=L.lbc_columns(D,0)
    LAT,LON=np.meshgrid(C['lat'],C['lon']);d=vi1.dist_km(LAT,LON,la,lo);m=(d>300)&(d<600)
    ue=np.hypot(C['u'][-1][m].mean(),C['v'][-1][m].mean());vm=max(v['vmax_ms']-ue,.6*v['vmax_ms'])
    n=(d>75)&(d<=300);print(s,'env %.1f Vmax used %.1f, Holland mean 75-300 km: low %.1f  700hPa %.1f 500hPa %.1f'%(ue,vm,*(vi1.holland(d[n],vm,50.).mean()*w for w in(1,.727,.364))))
