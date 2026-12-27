"""JET-1 (registered 26 Dec): score of the short 80 km runs, 18-25N, 82-93E."""
import sys,os,glob;sys.argv=['x'];s=open('/tmp/claude-0/disp/docs/diag/jet0.py').read().split("if __name__")[0]
import numpy as np
S='/tmp/claude-0/s5/';ST=('nivar_2020','michaung_2023','fengal_2024','gaja_2018','mandous_2022');A={}
TG={'now':'cghlb/lb_%s.npz','v2 clouds':'gd_gifs2/lb_%s.npz','J1 no cmt':'jetk/jet1_%s_lb.npz','J2 75 lev':'jetk/jet2_%s_lb.npz','J3 dt 10':'jetk/jet3_%s_lb.npz','J4 diff x4':'jetk/jet4_%s_lb.npz','J5 dt 5':'jetk/jet5_%s_lb.npz','J6 dt10+75':'jetk/jet6_%s_lb.npz','J7 +v2':'jetk/jet7_%s_lb.npz','J8 iter3':'jetk/jet8_%s_lb.npz','J9 mono0':'jetk/jet9_%s_lb.npz','J10 offc0':'jetk/jet10_%s_lb.npz','J11 split':'jetk/jet11_%s_lb.npz'}
for nm in ST:
    g={};exec(s.replace("S+'nivar_2020.npz'","S+'%s.npz'"%nm),g)
    for t,f in TG.items():
        for h in(0,6,12,24): o=g['err'](S+f%nm.split('_')[0],h);A.setdefault((t,h),[]).append(o['v']+o['u']+o['T'])
for t in TG:
    for h in(0,6,12,24):
        x=np.array(A[t,h]);m=x.mean(0);n=np.array(A['now',h]);print('%-10s %2d h  v'%(t,h),' '.join('%5.1f'%q for q in m[:6]),'| u',' '.join('%5.1f'%q for q in m[6:12]),'| T',' '.join('%5.1f'%q for q in m[12:]),'| v200 by storm',' '.join('%5.1f'%q for q in x[:,0]),'| v200 change %+.0f %%, storms better by 40 %%: %d'%(100*(abs(m[0])/abs(n.mean(0)[0])-1),(np.abs(x[:,0])<=.6*np.abs(n[:,0])).sum()) if h else '')
