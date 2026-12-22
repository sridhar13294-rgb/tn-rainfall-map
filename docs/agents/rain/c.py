exec(open('/tmp/claude-0/wt/rain/_tmp/a.py').read());import pickle
rows=pickle.load(open(R+'_tmp/rows.pkl','rb'));m=lambda v:(np.nanmean(v),2*np.nanstd(v,ddof=1)/np.sqrt(np.isfinite(v).sum()),np.isfinite(v).sum())
for tag in('base','vi1'):
  for nm,sel in(('landfall day',lambda q:q['lfday']),('all wet days',lambda q:True)):
    Q=[q for q in rows if q['tag']==tag and sel(q)];C=lambda k:np.array([cor(q['obs'],q[k]) for q in Q]);g,r=C('gS'),C('rS')
    print('##',tag,nm,'n',len(Q),'global %.2f 9km %.2f gap %.2f +- %.2f'%(g.mean(),r.mean(),(g-r).mean(),m(g-r)[1]))
    for k in('rW','rC','rP','rPC','gP'):
        c=C(k);b=C('rW') if k in('rC','rP','rPC') else(g if k=='gP' else r);d=c-b;ok=np.isfinite(c);print('   ',k,'mean %.2f'%np.nanmean(c),'change vs %s %.2f +- %.2f n %d; same-day global %.2f, global-moved %.2f, base-same-days %.2f'%('global' if k=='gP' else 'W' if k!='rW' else 'scored',*m(d),g[ok].mean(),np.nanmean(C('gP')[ok]),b[ok].mean()))
    Tr=np.array([np.nanmax(q['T'][:,0]) for q in Q]);Tg=np.array([np.nanmax(q['T'][:,1]) for q in Q]);print('    best time r %.2f g %.2f gap %.2f | best shift r %.2f g %.2f'%(Tr.mean(),Tg.mean(),(Tg-Tr).mean(),np.mean([q['BS'][0][0] for q in Q]),np.mean([q['BS'][1][0] for q in Q])))
    cat=lambda k:np.concatenate([q[k] for q in Q]);o=cat('obs')
    for k in('gS','rW','rP','gP'):
        f=cat(k);j=np.isfinite(o)&np.isfinite(f);H=(o>=64.5)&j;F=(f>=64.5)&j;print('    ',k,'pooled corr %.2f  amount ratio %.2f  MAE %.1f  heavy obs %d fcst %d hit %d false %d'%(np.corrcoef(o[j],f[j])[0,1],f[j].sum()/o[j].sum(),np.abs(o-f)[j].mean(),H.sum(),F.sum(),(H&F).sum(),(F&~H).sum()))
# offsets
for tag in('base','vi1'):
    Q=[q for q in rows if q['tag']==tag];print(tag,'pos err at mid-day km 9km %.0f glob %.0f'%(np.mean([np.hypot(*(np.array(q['offr'])*111)) for q in Q]),np.mean([np.hypot(*(np.array(q['offg'])*111)) for q in Q])))
    a=np.array([[np.hypot(*(np.array(q['offg'])))-np.hypot(*(np.array(q['offr']))),cor(q['obs'],q['rW'])-cor(q['obs'],q['gS'])] for q in Q]);print('  corr(pos advantage, rain-corr advantage) %.2f'%np.corrcoef(a.T)[0,1])
    a=np.array([[np.hypot(*(np.array(q[k]))),cor(q['obs'],q[f])] for q in Q for k,f in(('offr','rW'),('offg','gS'))]);print('  corr(pos error, rain corr) both models pooled %.2f; <=1.5deg %.2f >1.5deg %.2f'%(np.corrcoef(a.T)[0,1],a[a[:,0]<=1.5,1].mean(),a[a[:,0]>1.5,1].mean()))
