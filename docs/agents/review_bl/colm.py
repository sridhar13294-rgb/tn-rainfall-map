exec(open('/tmp/claude-0/wt/rain/_tmp/col.py').read().split("if __name__")[0])
zi=np.r_[0,np.cumsum(np.minimum(60*1.08**np.arange(40),400))];zi=zi[zi<=4300]
print('case angle depth umin K500 h transport(rel. uncapped) ust')
for V in(40.,20.):
    for rh in(.8,.85,.9,.95):
        ref=run(V=V,rh=rh,cap=False,zi=zi)[0]
        for n,kw in(('uncapped (Ri 0.25)',dict(cap=False)),('CAPPED (code)',{}),('capped, moist Ri in cloud (l 30)',dict(free='moist')),('capped, l 75 dry Ri',dict(free='l75')),('capped, Bryan free K',dict(free='bryan'))):
            if rh in(.8,.85) and kw.get('free'): continue
            o=ref if kw.get('cap') is False else run(V=V,rh=rh,zi=zi,**kw)[0]
            print(f"V{V:.0f} RH{rh*100:.0f} {n:34s} {o['angle']:5.1f} {o['dep']:5.0f} {o['umin']:6.1f} {o['Kq']:5.0f} {o['h']:5.0f} {o['Mtr']/ref['Mtr']:.2f} {o['ust']:.2f}",flush=True)
