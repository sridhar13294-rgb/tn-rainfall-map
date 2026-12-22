exec(open('/tmp/claude-0/wt/rain/_tmp/a.py').read());import pickle
rows=pickle.load(open(R+'_tmp/rows.pkl','rb'))
for q in rows:
    if q['s'] in('Fengal','Gaja','Nivar','Mandous') and q['obsmean']>10:
        m=lambda k:(round(float(np.nanmean(q[k])),1),int(np.isfinite(q[k]).sum()))
        c=lambda k:round(float(np.nanmean(q['obs'][np.isfinite(q[k])])),1);print(q['tag'],q['s'],q['d'],'TN mean obs %.1f'%q['obsmean'],'9km',m('rW'),'moved',m('rP'),'(obs on those',c('rP'),') glob',m('gS'),'moved',m('gP'))
o=pickle.load(open(R+'_tmp/w1.pkl','rb'))
for s in ST:
    v=[(a['h'],a) for a in o['base',s]];w=[(a['h'],a) for a in o['vi1',s]]
    for h in(24,72,120): 
        a=dict(v).get(h);b=dict(w).get(h)
        if a and b: print(s,h,'T170 TPW in 300 km of: global centre',round(a.get('glob_TPW',np.nan),1),'base centre',round(a.get('reg_TPW',np.nan),1),'vi1 centre',round(b.get('reg_TPW',np.nan),1),'ib kt',a['ib'][2] if a['ib'] else None,'w reg/vi1/glob',a['w_reg'],b['w_reg'],a['w_glob'])
