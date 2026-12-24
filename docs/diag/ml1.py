"""ML-1 (registered 24 Dec): the three missed landfalls."""
s=open('/tmp/claude-0/disp/docs/diag/lf1_drift.py').read();exec(s[:s.index("H=(12,24")])
from scipy.ndimage import distance_transform_edt as edt
for s in('mandous','ditwah','titli'):
    p='cgh' if s=='mandous' else 'b9b';Z=np.load(S+('cgh' if p=='cgh' else 'x1')+f'/{p}_{s}_rain.npz');la,lo=Z['lat'].astype(float),Z['lon'].astype(float);d=edt(Z['land']<.5)*9.
    j=json.load(open(S+('cgh' if p=='cgh' else 'x1')+f'/{p}_{s}.json'))['rec'];rc={round(r['h']):r for r in j};print('==',s,'run ends',round(j[-1]['h']))
    A,B=R[s]['r9'],{int(x[0]):x for x in R[s]['g80']}
    for x in A:
        h=int(x[0]);
        if h%12 or not np.isfinite(x).all(): 
            if h%12==0: print(h,'9 km no centre / storm over')
            continue
        a,o=x[3]+x[1]/111.2,x[4]+x[2]/111.2/math.cos(math.radians(x[3]));i=np.unravel_index(np.argmin(np.hypot(la-a,lo-o)),la.shape);r=np.hypot(la-a,(lo-o)*.98)*111.2;m=Z[f'mslp_{h:03d}'].astype(float) if f'mslp_{h:03d}' in Z.files else None
        dep=(m[(r>350)&(r<450)].mean()-m[r<100].min()) if m is not None and (r<100).any() else np.nan;g=B.get(h)
        print('%3d h real %.1fN %.1fE | 9 km %.1fN %.1fE err N %4.0f E %4.0f depth %.1f hPa coast %3.0f km | 80 km err N %4.0f E %4.0f'%(h,x[3],x[4],a,o,x[1],x[2],dep,d[i],*(g[1:3] if g is not None else (np.nan,)*2)))
