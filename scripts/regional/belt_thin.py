"""TROP-1: belt files on model levels -> u, v, z at 925/850/700/500/300/200 hPa, float32. python belt_thin.py FILE..."""
import sys, numpy as np
P = np.array([925, 850, 700, 500, 300, 200.])
for f in sys.argv[1:]:
    Z = dict(np.load(f, allow_pickle=True)); A, B = Z['Ak'], Z['Bk']; A = A * (100 if (A + B * 1e3).max() < 2e3 else 1); o = {k: [] for k in 'uvz'}; ps_ = []
    for i in range(Z['ps'].shape[0]):
        ps = Z['ps'][i].astype(float); ps = ps * (100 if ps.max() < 2e3 else 1); pf = A[:, None, None] + B[:, None, None] * ps; pm = .5 * (pf[1:] + pf[:-1])
        T = Z['T'][i].astype(float); q = Z['q'][i].astype(float); q = q / 1e3 if q.max() > .5 else q; Tv = T * (1 + .608 * q); zs = Z['zs'].astype(float); zs = zs / 9.81 if zs.max() > 9e3 else zs
        dz = 287.05 * Tv / 9.80665 * np.log(pf[1:] / np.maximum(pf[:-1], 1.)); zh = np.concatenate([zs + np.cumsum(dz[::-1], 0)[::-1], zs[None]], 0); zm = zh[1:] + 287.05 * Tv / 9.80665 * np.log(pf[1:] / pm)
        def ip(F):
            r = []
            for p in P * 100:
                k = np.clip((pm < p).sum(0), 1, pm.shape[0] - 1)[None]; g = lambda a, j: np.take_along_axis(a, j, 0)[0]; l1, l2 = g(np.log(pm), k - 1), g(np.log(pm), k); a1, a2 = g(F, k - 1), g(F, k)
                x = a1 + (a2 - a1) * (np.log(p) - l1) / (l2 - l1); r.append(np.where(ps > p, x, np.nan))
            return np.array(r, np.float32)
        for k, F in (('u', Z['u'][i].astype(float)), ('v', Z['v'][i].astype(float)), ('z', zm)): o[k].append(ip(F))
        ps_.append(ps.astype(np.float32))
    np.savez_compressed(f, **{k: np.array(v) for k, v in o.items()}, ps=np.array(ps_), rain=Z['rain'], sst=Z['sst'], lon=Z['lon'], lat=Z['lat'], P=P, dt=Z['dt'], t0=Z['t0']); print('thinned', f, o['u'][0].shape, flush=True)
