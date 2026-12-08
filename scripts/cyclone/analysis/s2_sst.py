"""S2-2 SST skill scorer (registered 7 Dec 21:55 IST).

usage: python3 s2_sst.py SST_TRUTH_NPZ O_SST_NPZ K_SST_NPZ
O/K: wx2.py sst_out files (keys <YYYYMMDD>_<variant> -> [3, lon, lat] K at days 0/5/10, 0 on land; lat, lon).
Truth: sst_truth.npz (<YYYYMMDD>_d0/_d5/_d10 K, NaN on land; lat, lon), box 0-25N 40-100E.
RMSE over sea points where ERA5 (d0, d5, d10) and every model corner are sea; one common mask for O, K, P per start.
PASS if at day 5 and day 10: mean(O-P) + 2 SE < 0 and mean(O-K) + 2 SE < 0.
"""
import sys, json, numpy as np


def load(p):
    z = np.load(p); out = {k.split('_')[0]: z[k].astype(float) for k in z.files if k not in ('lat', 'lon') and '_acc_' not in k}
    return out, z['lat'].astype(float), z['lon'].astype(float)


def bilin(f, mo, ml, lat, lon):
    # f [lon, lat] on the model grid -> truth points; NaN if any corner is land (0)
    f = np.where(f > 250, f, np.nan)
    LA, LO = np.meshgrid(lat, lon, indexing='ij')
    fi = np.interp(LO, mo, np.arange(len(mo))); fj = np.interp(LA, ml, np.arange(len(ml)))
    i0, j0 = np.floor(fi).astype(int), np.floor(fj).astype(int)
    i1, j1 = np.minimum(i0 + 1, len(mo) - 1), np.minimum(j0 + 1, len(ml) - 1)
    a, b = fi - i0, fj - j0
    return (1-a)*(1-b)*f[i0, j0] + a*(1-b)*f[i1, j0] + (1-a)*b*f[i0, j1] + a*b*f[i1, j1]


def main():
    T = np.load(sys.argv[1]); lat, lon = T['lat'].astype(float), T['lon'].astype(float)
    O, ml, mo = load(sys.argv[2]); K, _, _ = load(sys.argv[3])
    starts = sorted({k.split('_')[0] for k in T.files if k.endswith('_d0')})
    rows = []
    for s in starts:
        if s not in O or s not in K:
            rows.append(dict(start=s, failed=True)); print(s, 'MISSING model output -> start FAILED'); continue
        tr = [T[f'{s}_d{d}'].astype(float) for d in (0, 5, 10)]
        mO = [bilin(O[s][i], mo, ml, lat, lon) for i in range(3)]; mK = [bilin(K[s][i], mo, ml, lat, lon) for i in range(3)]
        m = np.all([np.isfinite(x) for x in tr + mO + mK], axis=0)
        r = dict(start=s, n=int(m.sum()))
        for i, d in ((1, 5), (2, 10)):
            e = lambda f: float(np.sqrt(np.mean((f[m] - tr[i][m]) ** 2)))
            r[f'O{d}'], r[f'K{d}'], r[f'P{d}'] = e(mO[i]), e(mK[i]), e(tr[0])
        r['start_err_O'] = float(np.sqrt(np.mean((mO[0][m] - tr[0][m]) ** 2)))   # input check: model start SST vs ERA5 start
        rows.append(r)
        print(f"{s} n {r['n']:5d}  start-err O {r['start_err_O']:.2f}  d5 O {r['O5']:.3f} K {r['K5']:.3f} P {r['P5']:.3f}  d10 O {r['O10']:.3f} K {r['K10']:.3f} P {r['P10']:.3f}")
    ok = [r for r in rows if not r.get('failed')]; nfail = len(rows) - len(ok)
    res = dict(rows=rows, failed=nfail); verdict = nfail == 0
    for d in (5, 10):
        for ref in ('P', 'K'):
            x = np.array([r[f'O{d}'] - r[f'{ref}{d}'] for r in ok]); se = x.std(ddof=1) / np.sqrt(len(x))
            p = x.mean() + 2 * se < 0; verdict &= bool(p)
            res[f'O-{ref}_d{d}'] = dict(mean=float(x.mean()), se=float(se), passed=bool(p))
            print(f"day {d}: O - {ref} = {x.mean():+.4f} +- {se:.4f} K  -> {'PASS' if p else 'FAIL'}")
    res['verdict'] = ('PASS' if verdict else 'FAIL') if len(rows) == len(starts) and len(starts) == 18 else f'partial {len(ok)}/18'
    print(f"S2-2 over {len(ok)} starts ({nfail} failed): {res['verdict']}")
    json.dump(res, open(sys.argv[2].replace('.npz', '_s2_2.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
