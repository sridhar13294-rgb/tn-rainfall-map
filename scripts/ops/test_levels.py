"""P-3 (docs/agents/ops2.md): what the 14 live ECMWF levels cost against ERA5's 37, same analysis, same hric_columns.
python test_levels.py HRIC_NPZ [OUT14_NPZ]   (OUT14 = the 5-start pack with only the live levels, for the GPU test HR-IC-14)"""
import os, sys, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, HERE + '/../regional']
import r5_link as L, vi1, ec_start as X
Z = np.load(sys.argv[1]); lev = [int(x) for x in Z['levs']]; i = [lev.index(l) for l in X.LEVS]; out = sys.argv[2] if len(sys.argv) > 2 else '/tmp/_h14.npz'
np.savez_compressed(out, **{k: (Z[k][:, :, i] if k == 'f3' else np.array(X.LEVS) if k == 'levs' else Z[k]) for k in Z.files})
IB = json.load(open(HERE + '/../../data/cyclone/ibtracs_bob.json')); R = {}
for t in map(str, Z['times']):
    a, b = L.hric_columns(sys.argv[1], t), L.hric_columns(out, t); LA, LO = np.meshgrid(a['lat'], a['lon']); box = (LA >= 5) & (LA <= 20) & (LO >= 75) & (LO <= 92); pc = .5 * (a['pb'][1:] + a['pb'][:-1])
    p = max((q for s in IB for q in s['pts'] if q[0] == t and 5 <= q[1] <= 20 and 75 <= q[2] <= 92), key=lambda q: q[3]); near = vi1.dist_km(LA, LO, p[1], p[2]) <= 300
    r = {}
    for nm, p0, p1 in (('850 hPa', 8.2e4, 8.8e4), ('975-1000', 9.6e4, 1.1e5), ('775-825', 7.7e4, 8.3e4), ('550-650', 5.4e4, 6.6e4), ('200-400', 2e4, 4e4), ('all >100', 1e4, 1.1e5)):
        m = (pc >= p0) & (pc <= p1) & box; r[nm] = {k: float('%.3g' % (np.sqrt(np.mean((a[k] - b[k])[m] ** 2)) * (1000 if k == 'q' else 1))) for k in 'Tquv'}
    low = (pc >= 9e4) & near; r['peak wind low km 37 / 14'] = [round(float(np.hypot(c['u'], c['v'])[low].max()), 2) for c in (a, b)]; dp = np.diff(a['pb'], axis=0); r['vapour kg/m2 near storm 37 / 14'] = [round(float(((c['q'] * dp).sum(0) / 9.81)[near].mean()), 2) for c in (a, b)]; R[t] = r; print(t, json.dumps(r), flush=True)
E8 = {k: max(R[t]['850 hPa'][k] for t in R) for k in 'Tuv'}; w = max(abs(np.subtract(*R[t]['peak wind low km 37 / 14'])) for t in R); ok = E8['T'] <= .10 and max(E8['u'], E8['v']) <= .3 and w <= 1
print('P-3', 'ACCEPTABLE' if ok else 'NOT acceptable', 'worst storm at 850:', E8, 'peak wind change', round(float(w), 2)); print('MEAN', {n: {k: float('%.3g' % np.mean([R[t][n][k] for t in R])) for k in 'Tquv'} for n in list(R[t])[:6]})
