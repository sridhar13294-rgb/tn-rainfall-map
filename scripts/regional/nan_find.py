"""BRK-1 (2 Jan 2027): where a global run breaks. python nan_find.py LB.npz OUT.json  (belt or globe file, every step)"""
import sys, json, numpy as np
Z = np.load(sys.argv[1], allow_pickle=True); lon, lat, land, zs, A, B = (Z[k] for k in ('lon', 'lat', 'land', 'zs', 'Ak', 'Bk')); R = []; dt = float(Z['dt'])
F = {k: Z[k] for k in ('T', 'u', 'v', 'q', 'ps', 'tl')}
for n in range(len(F['ps'])):
    r = dict(step=n, h=round(n * dt / 3600, 2))
    for k, a in F.items():
        x = a[n].astype(float); bad = ~np.isfinite(x); r[k + '_bad'] = int(bad.sum())
        if bad.any():
            if bad.mean() < .5: i = np.argwhere(bad)[0]; r[k + '_first'] = [int(q) for q in i[:-2]] + [float(lon[i[-2]]), float(lat[i[-1]]), int(land[i[-2], i[-1]]), round(float(zs[i[-2], i[-1]]))]
            continue
        for nm, f in (('max', np.argmax), ('min', np.argmin)):
            i = np.unravel_index(f(x), x.shape); r[k + '_' + nm] = [round(float(x[i]), 4)] + [int(q) for q in i[:-2]] + [float(lon[i[-2]]), float(lat[i[-1]]), int(land[i[-2], i[-1]]), round(float(zs[i[-2], i[-1]]))]
    w1 = np.hypot(F['u'][n][-1].astype(float), F['v'][n][-1].astype(float))
    if np.isfinite(w1).all(): i = np.unravel_index(w1.argmax(), w1.shape); L_ = land > .5; r['wind1_max'] = [round(float(w1[i]), 1), float(lon[i[0]]), float(lat[i[1]]), int(land[i]), round(float(zs[i]))]; r['wind1_land_max'] = round(float(w1[L_].max()), 1); r['land_over_30'] = int((w1[L_] > 30).sum())
    if n: 
        d = F['T'][n].astype(float) - F['T'][n - 1]
        if np.isfinite(d).all(): i = np.unravel_index(np.abs(d).argmax(), d.shape); r['dT'] = [round(float(d[i]), 2), int(i[0]), float(lon[i[1]]), float(lat[i[2]]), int(land[i[1], i[2]]), round(float(zs[i[1], i[2]]))]
    R.append(r); print(json.dumps(r), flush=True)
json.dump(dict(steps=R, Ak=A.tolist(), Bk=B.tolist()), open(sys.argv[2], 'w'))
