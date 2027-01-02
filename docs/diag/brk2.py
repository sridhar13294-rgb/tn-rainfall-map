"""BRK-2 reading: python brk2.py (6-h / 24-h checks on the T170 grid)"""
import json,glob
for f in sorted(glob.glob('data/cyclone/kaggle/tn-brk2-*/*_*.json')):
    try: d=json.load(open(f))['steps']
    except Exception as e: print(f,e); continue
    print(f.split('/')[-1],'saves',len(d),'bad',[r['h'] for r in d if r['T_bad'] or r['ps_bad'] or r['tl_bad']])
    for r in d[::(1 if len(d)<9 else 3)]: print('  h',r['h'],'wind1',r.get('wind1_max'),'land max',r.get('wind1_land_max'),'cells>30',r.get('land_over_30'),'tl',r.get('tl_max',[0])[:3])
