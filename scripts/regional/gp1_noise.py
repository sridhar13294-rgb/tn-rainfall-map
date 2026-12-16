"""GP-1 2-grid noise (registered 16 Dec 13:08): N = mean |w - 9-point mean of w| over points with w > 20 m/s,
w = lowest-level wind from 6-hourly u1/v1 maps; land and sea separately. Usage: gp1_noise.py MAPS.npz ... (pooled)"""
import sys, numpy as np
acc = {True: [], False: []}
for f in sys.argv[1:]:
    Z = np.load(f); land = Z['land'].astype(bool)
    for k in Z.files:
        if not k.startswith('u1_'): continue
        w = np.hypot(Z[k].astype(float), Z['v1_' + k[3:]].astype(float))
        m = sum(w[1 + i:w.shape[0] - 1 + i, 1 + j:w.shape[1] - 1 + j] for i in (-1, 0, 1) for j in (-1, 0, 1)) / 9.0
        wc, lc = w[1:-1, 1:-1], land[1:-1, 1:-1]; sel = wc > 20
        for L in (True, False):
            acc[L].extend(np.abs(wc - m)[sel & (lc == L)].tolist())
print('land %.2f (n=%d)  sea %.2f (n=%d)' % (np.mean(acc[True]) if acc[True] else np.nan, len(acc[True]), np.mean(acc[False]) if acc[False] else np.nan, len(acc[False])))
