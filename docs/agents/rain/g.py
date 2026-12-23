exec(open('/tmp/claude-0/wt/rain/_tmp/a.py').read());import pickle
rows=pickle.load(open(R+'_tmp/rows.pkl','rb'))
def corn(a,b):
    m=np.isfinite(a)&np.isfinite(b);return (round(np.corrcoef(a[m],b[m])[0,1],2) if m.sum()>4 else np.nan,int(m.sum()))
for q in rows:
    if q['lfday'] and q['s']=='Nivar': 
        j=np.isfinite(q['rP']);print(q['tag'],'Nivar moved',corn(q['obs'],q['rP']),'unmoved on same districts',corn(np.where(j,q['obs'],np.nan),q['rW']),'global same',corn(np.where(j,q['obs'],np.nan),q['gS']))
# terrain: station height from global zs too coarse -> use ETOPO 9 km
z=np.load('/tmp/claude-0/s5/sa1/reg_oro_etopo.npz');print({k:z[k].shape for k in z.files})
