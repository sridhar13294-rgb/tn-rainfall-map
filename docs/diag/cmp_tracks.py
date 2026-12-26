"""new run against BASE-9b: position error and direction/speed. usage: cmp_tracks.py <tag> <lb dir> <storm,storm>"""
s=open('/tmp/claude-0/disp/docs/diag/lf1_drift.py').read().split("H=(12,24")[0]
import re
def go(d1,p1,lbd):
    t=s.replace("ST=[('cgh','cghlb',x)","ST=[('%s','%s',x)"%(p1,lbd)).replace("S+('cgh' if p=='cgh' else 'x1')","S+('%s' if p=='%s' else 'x1')"%(d1,p1));t=re.sub(r"\+\[\('b9b'.*?\]","",t);g={};exec(t,g);return g['R']
import sys
TG,LBD,SL=sys.argv[1],sys.argv[2],sys.argv[3].split(',')
A=go(TG,TG,LBD);B=go('cgh','cgh','cghlb')
for st in SL:
    print(st,'hour | real | 9km new, 9km old, 80km new, 80km old: err N,E km')
    for x in A[st]['r9']:
        h=int(x[0])
        if h%12==0:
            f=lambda R,t:next(('%4.0f,%4.0f'%tuple(q[1:3]) for q in R[st][t] if q[0]==h),'-');print(h,'%.1f %.1f'%(x[3],x[4]),f(A,'r9'),f(B,'r9'),f(A,'g80'),f(B,'g80'))
t=open('/tmp/claude-0/disp/docs/diag/lf2_motion.py').read();i=t.index('def seg(');exec("import math,numpy as np\n"+t[i:t.index("W=[(0+6")])
for st in SL:
    for w in((6,30),(30,54),(54,78),(78,102),(102,126)):
        o=seg(B[st]['r9'],*w,True)
        if o is None: continue
        q='%s %3d-%3d real %-3s %4.1f km/h'%(st,*w,CP(hd(o)),math.hypot(*o)/24)
        for nm,R_ in(('NEW',A),('OLD',B)):
            for tg in('r9','g80'):
                v=seg(R_[st][tg],*w,False)
                if v: q+=' | %s %s %-3s %4.1f (%+4.0f)'%(nm,tg,CP(hd(v)),math.hypot(*v)/24,(hd(v)-hd(o)+180)%360-180)
        print(q)
