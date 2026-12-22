exec(open('/tmp/claude-0/wt/rain/_tmp/a.py').read());import pickle
o=pickle.load(open(R+'_tmp/w1.pkl','rb'));g=lambda a,k:np.nan if a.get(k) is None else a[k]
A=[(t,s,a) for (t,s),v in o.items() for a in v]
V=lambda k,sel=lambda t,s,a:True:np.array([g(a,k) for t,s,a in A if sel(t,s,a)],float)
G=lambda t,s,a:t=='base' and a['h']>12
P,C,E,D,CL=(V('glob_'+k,G) for k in('300','C','E','dW','Clow'));m=np.isfinite(P+C+E+D);print('global budget: P %.2f C+E-dW %.2f resid/P %.2f; corr %.2f'%(P[m].mean(),(C+E-D)[m].mean(),(P-C-E+D)[m].mean()/P[m].mean(),np.corrcoef(P[m],(C+E-D)[m])[0,1]))
m=np.isfinite(CL+P+E);print('global P/(Clow+E) %.2f'%(P[m].sum()/(CL+E)[m].sum()),'Clow/C',CL[m].sum()/C[m].sum())
for t in('base','vi1'):
  for s in ST:
    r=lambda t_,s_,a:t_==t and s_==s and a['h']>12 and np.isfinite(g(a,'reg_Clow')) and g(a,'reg_cover')>.9
    p,c,e=(V('reg_'+k,r) for k in('300','Clow','E'));gp,gc,ge=(V('glob_'+k,r) for k in('300','Clow','E'))
    if len(p)>3:
        k=np.isfinite(p+c+e);kk=np.isfinite(gp+gc+ge);print(t,s,len(p),'9km P %.2f Clow+E %.2f ratio %.2f | glob P %.2f ratio %.2f | P ratio 9km/glob %.2f'%(p[k].mean(),(c+e)[k].mean(),p[k].sum()/(c+e)[k].sum(),np.nanmean(gp),gp[kk].sum()/(gc+ge)[kk].sum(),np.nanmean(p)/np.nanmean(gp)))
# burst
for t in('base','vi1'):
    a=[V('dom_r',lambda t_,s_,a:t_==t and s_==s and a['h']<=12).mean()/V('dom_r',lambda t_,s_,a:t_==t and s_==s and 24<a['h']<=48).mean() for s in ST];print(t,'burst ratio 0-12/24-48',np.round(a,2),'glob',np.round([V('dom_g',lambda t_,s_,a:t_==t and s_==s and a['h']<=12).mean()/V('dom_g',lambda t_,s_,a:t_==t and s_==s and 24<a['h']<=48).mean() for s in ST],2))
# rings by wind class mm/day
cl=((0,17),(17,25),(25,33),(33,99))
for t,k in(('base','reg'),('vi1','reg'),('base','glob')):
    for a,b in cl:
        r=[x for t_,s,x in A if t_==t and x['h']>12 and a<=g(x,'w_'+k)<b]
        if r: print(t,k,'wind %d-%d n %d'%(a,b,len(r)),'mm/day rings',np.nanmean([x[k+'_ring'] for x in r],0)*24)
