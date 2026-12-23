import sys;sys.argv=['x']
exec(open('/tmp/claude-0/wt/rain/_tmp/g5.py').read().split("if __name__=='__main__'")[0])
O=pickle.load(open(R+'_tmp/g5.pkl','rb'));E=np.array([1030,940,880,800,700,600,500.])*100
print('mass inflow through 300 km by layer (hPa), 1e9 kg/s, storm-relative: hour 0 (mean of 0, 20, 40 min) | 3-6 h | 6-12 h | 18-24 h')
for s in ST:
    l=s.lower();b=S+f'r5b2/lb_{l}.npz';b=b if os.path.exists(b) else S+f'r5b/lb_{l}.npz';Z=np.load(b);L={k:Z[k][:75].astype(float) for k in('u','v','ps')};gx,gy=Z['lon'].astype(float),Z['lat'].astype(float);K,cu,cv=(O[s][k] for k in('K','cu','cv'));A=[]
    for n in range(73):
        h=min(n//3,48);c=K[h];pb=Z['Ak'][:,None,None]+Z['Bk'][:,None,None]*L['ps'][n][None];dp=np.diff(pb,axis=0);I=lambda a:RGI((gx,gy),np.moveaxis(a,(-2,-1),(0,1)))(polar(c,300.));u,v,d,bb=I(L['u'][n]),I(L['v'][n]),I(dp),I(pb).mean(0);f=-(((u-cu[h])*np.cos(AZ)[:,None]+(v-cv[h])*np.sin(AZ)[:,None])*d).mean(0)*2*np.pi*3e5/9.81/1e9;cs=np.r_[0,np.cumsum(f)];q=np.interp(E,bb,cs);A.append(q[:-1]-q[1:])
    A=np.array(A);g=lambda a,b_:A[a:b_].mean(0);r=[g(0,3),g(9,18),g(18,36),g(54,72)]
    print(f'{s:9s}',' | '.join(' '.join(f'{x:5.2f}' for x in q)+f' = {q.sum():5.2f}' for q in r),f'| 6-12 h / hour 0: total {r[2].sum()/r[0].sum():.2f}, 940-700 {r[2][1:4].sum()/r[0][1:4].sum():.2f}, below 940 {r[2][0]/r[0][0]:.2f}')
