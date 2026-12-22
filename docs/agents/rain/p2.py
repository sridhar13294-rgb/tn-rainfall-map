exec(open('/tmp/claude-0/wt/rain/_tmp/a.py').read());import pickle,itertools
F=pickle.load(open(R+'_tmp/F.pkl','rb'));RR=(0,50,100,150);WW=(0,.25,.5,.75,1);RP=(50,100,150,200)
rm=lambda o,m:np.sqrt(np.nanmean((np.sqrt(np.maximum(o,0))-np.sqrt(np.maximum(m,0)))**2));am=lambda e,r,w:w*e['a',r]+(1-w)*e['g']
def se(v):v=np.array(v);return '%.3f +- %.3f'%(v.mean(),2*v.std(ddof=1)/np.sqrt(len(v)))
for tag in('base','vi1'):
    E=[e for e in F if e['tag']==tag];by=lambda f,sel:{s:np.mean([f(e) for e in E if e['s']==s]) for s in sel}
    # flat reference by storm
    cl=lambda s:np.mean([np.sqrt(e['obs']) for e in E if e['s']!=s],0)**2
    print('##',tag,'days',len(E));R_={k:[] for k in('prod','raw','glob','flat','mean5050')};C_={k:[] for k in R_};pick=[]
    for s in ST:
        tr=[t for t in ST if t!=s];best=min(itertools.product(RR,WW),key=lambda c:np.mean(list(by(lambda e:rm(e['obs'],am(e,*c)),tr).values())));pick.append(best)
        for k,f in(('prod',lambda e:am(e,*best)),('raw',lambda e:e['a',0]),('glob',lambda e:e['g']),('flat',lambda e:cl(s)),('mean5050',lambda e:am(e,100,.5))):
            R_[k].append(by(lambda e:rm(e['obs'],f(e)),[s])[s]);C_[k].append(np.nanmean([cor(e['obs'],f(e)) for e in E if e['s']==s]))
    print('amount picks (R,w) per left-out storm',pick)
    for k in R_: print('  sqrt-RMSE %8s %s  per storm %s | corr %.2f'%(k,se(R_[k]),np.round(R_[k],2),np.mean(C_[k])))
    for k in('raw','glob','flat'): print('  prod minus',k,'RMSE',se(np.array(R_['prod'])-np.array(R_[k])),'corr',se(np.array(C_['prod'])-np.array(C_[k])))
    for t in(15.6,64.5):
        br=lambda e,p:np.nanmean((p-(e['obs']>=t))**2)
        pr=lambda e,r,w:w*e['p','r',t,r]+(1-w)*e['p','g',t,r]
        B={k:[] for k in('prod','raw01','glob01','clim')};pk=[]
        for s in ST:
            tr=[u for u in ST if u!=s];b=min(itertools.product(RP,WW),key=lambda c:np.mean(list(by(lambda e:br(e,pr(e,*c)),tr).values())));pk.append(b)
            pc=np.mean([np.nanmean(e['obs']>=t) for e in E if e['s']!=s])
            for k,f in(('prod',lambda e:pr(e,*b)),('raw01',lambda e:(e['a',0]>=t)*1.),('glob01',lambda e:(e['g']>=t)*1.),('clim',lambda e:pc+0*e['obs'])): B[k].append(by(lambda e:br(e,f(e)),[s])[s])
        print(' prob >=%s picks'%t,pk);
        for k in B: print('    Brier %7s %s %s'%(k,se(B[k]),np.round(B[k],3)))
        for k in('raw01','glob01','clim'): print('    prod minus',k,se(np.array(B['prod'])-np.array(B[k])))
        p=np.concatenate([pr(e,*pk[ST.index(e['s'])]) for e in E]);o=np.concatenate([e['obs']>=t for e in E])
        print('    reliability (bin: n, mean p, observed)',[(int(m.sum()),round(float(p[m].mean()),2),round(float(o[m].mean()),2)) for m in[(p>=a)&(p<b) for a,b in((0,.05),(.05,.25),(.25,.5),(.5,1.01))] if m.sum()])
