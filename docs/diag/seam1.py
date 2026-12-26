"""SEAM-1 (registered 26 Dec): wind error over 18-25N, 82-93E with and without the 0.25 deg start pack (box edge 28N)."""
import sys;sys.argv=['x'];s=open('/tmp/claude-0/disp/docs/diag/jet0.py').read().split("if __name__")[0]
A={}
for nm,old in(('nivar_2020','r5b'),('michaung_2023','r5b'),('fengal_2024','r5b2'),('gaja_2018','r5b2'),('mandous_2022','r5b2')):
    g={};exec(s.replace("S+'nivar_2020.npz'","S+'%s.npz'"%nm),g);n=nm.split('_')[0]
    for tag,d in(('with pack','cghlb'),('no pack',old)):
        f=f"/tmp/claude-0/s5/{d}/lb_{n}.npz";print(n,tag,str(g['np'].load(f,allow_pickle=True)['t0']),end=' | ')
        for h in(0,6,12,24): o=g['err'](f,h);A.setdefault((tag,h),[]).append(o['v']+o['u']);print('%dh v200 %.1f v300 %.1f v850 %.1f'%(h,o['v'][0],o['v'][1],o['v'][4]),end=' ; ')
        print()
import numpy as np
for t in('with pack','no pack'):
    for h in(0,6,12,24): m=np.mean(A[t,h],0);print('MEAN %-9s %2d h  v'%(t,h),' '.join('%5.1f'%x for x in m[:6]),'| u',' '.join('%5.1f'%x for x in m[6:]))
