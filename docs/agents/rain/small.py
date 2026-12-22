"""small-box r5_run test: python small.py SRC OUT [env set by caller]; 40 x 36 points, 1 h, hourly maps"""
import sys, numpy as np
R='/tmp/claude-0/wt/rain/scripts/regional/';sys.path[:0]=[R]
import r5_link as L; _d=L.domain; L.domain=lambda o:_d('/tmp/claude-0/s5/sa1/reg_oro_etopo.npz',nx=40,ny=36,lon0=80.5,lat0=8.0)
src=open(sys.argv[1]).read().replace('6 * 3600.0','3600.0'); out=sys.argv[2]
sys.argv=['r5_run.py',sys.argv[3],'x',R+'../../data/cyclone/kaggle_cfg/cand2_d10_sshr_cmb1.json','1',out,'1']
g={'__file__':R+'r5_run.py','__name__':'__main__'}; exec(compile(src,'r5_run','exec'),g)
s,cr=g['s'],g['cr']; np.savez(out+'.state.npz',**{k:np.asarray(v) for k,v in s.items() if hasattr(v,'shape')},**{'c_'+k:np.asarray(v) for k,v in cr.items() if hasattr(v,'shape')})
if g.get('MOIST'):
    c=g['c']; Z=np.load(out.replace('.json','_rain.npz')); a=(np.asarray(c['q'],float)*np.asarray(c['dpl'],float)).sum(-1)/g['r3d'].G; print('CWV check',np.abs(Z['cwv_001']/a-1).max(),{k:(round(float(Z[k].min()),3),round(float(Z[k].max()),3)) for k in Z.files if k.endswith('_001')})
