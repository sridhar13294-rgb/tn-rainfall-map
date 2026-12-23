"""Test set X1/X2 (registered in docs/agents/testset.md, 22 Dec): applies the selection rule, checks every start against the real start
library and SST pack, writes data/cyclone/testset_x1.json. usage: testset_x1.py LIBM_NPZ SST_NPZ OUT.json"""
import sys, json, os, collections, datetime as D, numpy as np
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'); P = lambda s: D.datetime.strptime(s[:13], '%Y-%m-%dT%H')
L = json.load(open(ROOT + '/data/cyclone/lib_list.json')); B = {x['sid']: x for x in json.load(open(ROOT + '/data/cyclone/ibtracs_bob.json'))}
Z = np.load(sys.argv[1]); TT = [str(t) for t in Z['times']]; S = np.load(sys.argv[2]); DEV = {'Nivar', 'Michaung', 'Mandous', 'Fengal', 'Gaja'}; HOURS = 72
cl = collections.Counter(x['name'].upper() for x in L); cb = collections.Counter(x['name'] for x in B.values()); ins = lambda a, o: 5.8 <= a <= 19.3 and 75.9 <= o <= 91.1
CFG = '../../../data/cyclone/kaggle_cfg/'; C2 = 'cand2_d10_sshr_cmb1.json'; assert os.path.exists(ROOT + '/data/cyclone/kaggle_cfg/' + C2) and os.path.exists(ROOT + '/data/cyclone/kaggle_cfg/lib84_cand2_sshr.json')
f2v = [str(v) for v in Z['v2']]; f3v = [str(v) for v in Z['v3']]; ci = {t: k for k, t in enumerate(TT)}
F2 = Z['f2']; ok2 = {t: bool(np.isfinite(F2[k][f2v.index('surface_pressure')]).all()) for t, k in ci.items()}; del F2
F3 = Z['f3']; ok3 = {t: bool(np.isfinite(F3[k]).all()) for t, k in ci.items()}; del F3
X1, X2 = [], []
for x in L:
    g = P(x['t0']); g = g.replace(hour=g.hour // 6 * 6); key = g.strftime('%Y-%m-%dT%H'); p = [(P(q[0]), *q[1:4]) for q in x['path']]
    s0 = next((q for q in p if q[0] >= g), None); w = [q for q in p if 24 <= (q[0] - g).total_seconds() / 3600 <= 72]
    if not (s0 and ins(*s0[1:3]) and len(w) == 9 and sum(ins(*q[1:3]) for q in w) >= 7) or x['name'] in DEV: continue
    b = B.get(x['sid']); sk = 's' + g.strftime('%Y%m%d%H')
    e = dict(name=x['name'], sid=x['sid'], t0=key, cat=x['cat'], region=x['region'], start=[*s0[1:4]], max_kt=max(q[3] or 0 for q in p if (q[0] - g).total_seconds() <= 72 * 3600),
             landfall_h=None, checks=dict(library=key in ci and ok2[key] and ok3[key], sst=sk in S.files, best_track=bool(b) and any(q[0] == key for q in b['pts']), pressure=bool(b) and sum(q[4] is not None for q in b['pts'] if 0 <= (P(q[0]) - g).total_seconds() / 3600 <= 72) >= 12))
    (X1 if cl[x['name'].upper()] == 1 and cb[x['name'].upper()] == 1 else X2).append(e)
def job(c, e, HOURS):
    s = e['name'].lower(); cand = dict(cmba='', vi2='R5_VI=2 ')[c]; glob = f"R3D_X64=0 timeout 5400 python -W ignore ../../regional/r5_ls.py global /kaggle/working/libm_cycL2_fields.npz {CFG}lib84_cand2_sshr.json {e['name']} {HOURS} /kaggle/working/lb_{s}.npz > /kaggle/working/r5b.log 2>&1; "
    reg = f"R5_TOFD=1 {cand}R5_TRKREC=1 R5_CONVEV=5 R5_NPHYS=7 R5_RADEV=2 R3D_X64=0 timeout 21600 python -W ignore ../../regional/r5_run.py /kaggle/working/lb_{s}.npz /kaggle/working/reg_oro_etopo.npz {CFG}{C2} {HOURS} /kaggle/working/{c}_{s}.json 1 >> /kaggle/working/r5b.log 2>&1; grep -E 'saved|done|Error' /kaggle/working/r5b.log; tail -2 /kaggle/working/r5b.log"
    return dict(slug=f'tn-x1-{c}-{s}', inputs='libm_cycL2_fields.npz,sst_hr_storms84.npz,reg_oro_etopo.npz', cmd=glob + reg, note=f'X1 test set, {c} {e["name"]} {e["t0"]} {HOURS} h (rule registered 22 Dec, docs/agents/testset.md)')
json.dump(dict(rule='docs/agents/testset.md', hours=120, x1=X1, x2_reserve_needs_R5_SID=X2, queue_72h=[job(c, e, 72) for c in ('cmba', 'vi2') for e in X1], queue_120h=[job(c, e, 120) for c in ('cmba', 'vi2') for e in X1]), open(sys.argv[3], 'w'), indent=1)
for n, X in (('X1', X1), ('X2', X2)):
    print(n, len(X)); [print('  ', e['name'], e['sid'], e['t0'], e['cat'], e['region'], 'start', e['start'], 'max kt to 72 h', e['max_kt'], e['checks']) for e in X]
