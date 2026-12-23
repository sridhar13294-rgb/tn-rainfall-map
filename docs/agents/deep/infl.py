# composite lowest-level inflow angle, V1/V850, for storm times over sea, azimuthal mean Vt(RMW)>=17
import numpy as np,json,math,os
S='/tmp/claude-0/s5/';out=[]
for d,p,s in [('cmba2','cmba2',x) for x in('mandous','fengal','gaja')]+[('cmba','cmba','nivar'),('hric','hric','nivar'),('hric','hric','michaung'),('hric','hric','mandous'),('hric','hric','fengal'),('vi1g','vi1','nivar'),('vi1g','vi1','mandous'),('vi1g','vi1','fengal')]:
    z=np.load(S+f'{d}/{p}_{s}_rain.npz');sc=json.load(open(S+f'{"cmba2" if d=="cmba" else d}/final_sc2.json'))['storms'][s.capitalize()];la,lo=z['lat'],z['lon']
    for r in sc['rows']:
        k='%03d'%r['h']
        if 'u1_'+k not in z or r['reg'][0] is None: continue
        c=r['reg'];P=z['mslp_'+k];d0=np.hypot(la-c[0],(lo-c[1])*np.cos(np.radians(la)))*111.2;i=np.unravel_index(np.where(d0<150,P,9e9).argmin(),P.shape)
        x=(lo-lo[i])*math.cos(math.radians(la[i]));y=la-la[i];rr=np.maximum(np.hypot(x,y),1e-6);R=rr*111.2
        u,v=z['u1_'+k].astype(float),z['v1_'+k].astype(float);vt=(v*x-u*y)/rr;vr=(u*x+v*y)/rr
        b=np.arange(0,310,15);t=np.array([vt[(R>=a)&(R<e)].mean() for a,e in zip(b[:-1],b[1:])]);j=t.argmax();rm=b[j]+7.5
        if t[j]<17 or z['land'][R<150].mean()>.05: continue
        m=(R>rm)&(R<3*rm);a=np.degrees(np.arctan2(-vr[m].mean(),vt[m].mean()))
        rat=np.nan
        if 'u850_'+k in z:
            U,W=z['u850_'+k].astype(float),z['v850_'+k].astype(float);t8=((W*x-U*y)/rr);rat=np.hypot(u,v)[m].mean()/np.hypot(U,W)[m].mean()
        out.append((d,s,r['h'],t[j],rm,a,rat))
import collections
g=collections.defaultdict(list)
for o in out: g[o[0]+' '+o[1]].append(o[3:])
for k,v in g.items(): print(k,len(v),'Vt %.0f RMW %.0f inflow angle %.1f V30/V850 %.2f'%tuple(np.nanmean(v,0)))
A=np.array([o[3:] for o in out]);print('ALL',len(A),np.nanmean(A,0).round(2),'sd angle',A[:,2].std().round(1),'frac RMW<=30 km',(A[:,1]<=30).mean().round(2))
