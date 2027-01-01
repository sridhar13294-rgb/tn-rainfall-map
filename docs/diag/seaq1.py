"""SEAQ-1 (registered 1 Jan): drift of vapour and temperature by level over the tropical sea, five starts"""
import sys,numpy as np
S='/tmp/claude-0/s5/jet/l10/';ST=('nivar','michaung','mandous','fengal','gaja')
for v in sys.argv[1:]:
    Q=[]
    for st in ST:
        z=np.load(f'{S}{v}_{st}.npz');lat=z['lat'];k=(abs(lat)<=20)[None]&(z['land']<.5);w=np.cos(np.radians(lat))[None]*k;m=lambda a:(a*w).sum((-1,-2))/w.sum();n=(z['T'].shape[0]-1)//4;f=1e3 if z['q'].max()<.5 else 1
        A,B=z['Ak'],z['Bk'];A=A*(100 if (A+B*1e3).max()<2e3 else 1);pf=(A+B*101000)/100;pm=.5*(pf[1:]+pf[:-1]);Q.append([[m(z[x][i*n].astype(float))*(f if x=='q' else 1) for i in(0,1,2,4)] for x in('q','T')])
    Q=np.array(Q);M=Q.mean(0);print(v,'level hPa | q at 0 h, change 12, 24, 48 h g/kg | T change 12, 24, 48 h K | starts with q gain at 48 h')
    for l in range(len(pm)):
        if pm[l]>450: print('  %4.0f | %5.2f %+.2f %+.2f %+.2f | %+.2f %+.2f %+.2f | %d'%((pm[l],M[0,0,l])+tuple(M[0,i,l]-M[0,0,l] for i in(1,2,3))+tuple(M[1,i,l]-M[1,0,l] for i in(1,2,3))+((Q[:,0,3,l]>Q[:,0,0,l]).sum(),)))
