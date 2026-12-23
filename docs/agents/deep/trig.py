# which comes first: a cell-scale rain burst or the tight core? 6-hourly, sea, within 150 km of the pressure minimum
import numpy as np,json,math,glob,os
S='/tmp/claude-0/s5/'
def one(f,j,s):
    z=np.load(f);sc=json.load(open(j))['storms']
    if s.capitalize() not in sc: return
    la,lo=z['lat'],z['lon'];rows={r['h']:r for r in sc[s.capitalize()]['rows']};pr=None;out=[]
    for h in range(6,79,6):
        k='%03d'%h
        if 'mslp_'+k not in z or h not in rows or rows[h]['reg'][0] is None: break
        c=rows[h]['reg'];P=z['mslp_'+k].astype(float);d0=np.hypot(la-c[0],(lo-c[1])*np.cos(np.radians(la)))*111.2;i=np.unravel_index(np.where(d0<150,P,9e9).argmin(),P.shape)
        x=(lo-lo[i])*math.cos(math.radians(la[i]));y=la-la[i];rr=np.maximum(np.hypot(x,y),1e-6);R=rr*111.2
        vt=(z['v1_'+k].astype(float)*x-z['u1_'+k].astype(float)*y)/rr;b=np.arange(0,310,15);t=np.array([vt[(R>=a)&(R<e)].mean() for a,e in zip(b[:-1],b[1:])])
        rn=z['rain_'+k].astype(float);r6=rn-(pr if pr is not None else 0);pr=rn;m=R<150
        out.append((h,t[:4].max(),r6[m].max(),(r6[m]>50).mean()*100,r6[m].mean(),z['land'][R<100].mean()))
    return out
if __name__=='__main__':
    for d,p,ss in(('cmba','cmba',('nivar','michaung')),('cmba2','cmba2',('mandous','fengal','gaja')),('hric','hric',('nivar','michaung','mandous')),('vi1g','vi1',('nivar','michaung','mandous','fengal','gaja'))):
        for s in ss:
            o=one(S+f'{d}/{p}_{s}_rain.npz',S+f'{"cmba2" if d=="cmba" else d}/final_sc2.json',s)
            if not o: continue
            a=[q for q in o if q[5]<.05];core=next((q[0] for q in a if q[1]>=12),None);burst=next((q[0] for q in a if q[2]>=100),None)
            print(d,s,'first burst (>=100 mm/6h cell):',burst,'first tight core (Vt>=12 inside 60 km):',core,'|',' '.join('%d:%.0f/%.0f'%(q[0],q[1],q[2]) for q in a))
