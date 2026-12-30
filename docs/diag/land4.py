"""LAND-4 (registered 30 Dec): layer temperature (from heights) and height errors over land and sea, 80 km belt runs"""
s=open('/tmp/claude-0/disp/docs/diag/sea1.py').read();s=s.replace("exec(s[:s.index(\"if __name__\")])","exec(s[:s.index(\"if __name__\")].replace('HH=(0,24,48,72,96)','HH=(0,6,12,18,24,48,72,96)'))");exec(s[:s.index("for h in(24,48):")])
ld=lsm>=.5;se=lsm<.2;TB=((925,850,0,1),(850,700,1,2),(700,500,2,3),(500,300,3,4))
def tl(d,a,b,pa,pb): return 9.80665/287.05*(d[2,b]-d[2,a])/np.log(pa/pb)
for h in HH:
    print(h,'h layer temperature error K (5 starts)')
    for pa,pb,a,b in TB:
        o=[]
        for n,k in(('land',ld),('sea',se)):
            for y0,y1 in((-15,5),(5,15),(15,30)):
                q=[np.nanmean(tl(DIF[st,h],a,b,pa,pb)[k&(LA>=y0)&(LA<y1)]) for st in ST];o.append('%s %d..%d %+.2f(%d neg)'%(n,y0,y1,np.mean(q),(np.array(q)<0).sum()))
        print('  %d-%d'%(pa,pb),' | '.join(o))
for h in(6,12,24,48): print(h,'h height error m, land by lat',list(range(-10,31,5)),{p:[round(float(np.mean([np.nanmean(DIF[st,h][2,l][(LA==y)&ld]) for st in ST])),1) for y in range(-10,31,5)] for l,p in((1,850),(2,700),(3,500))})
