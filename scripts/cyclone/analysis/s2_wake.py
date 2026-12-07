"""S2-3 cold-wake scorer (registered 6 Dec, truth amendment 7 Dec 09:22 IST).

usage: python3 s2_wake.py DATA_DIR [variant ...]     variant in C, A, B (default C)
DATA_DIR holds the ERA5 case files <storm>_YYYY.npz, days_YYYY.npz and the model outputs
wake_s2_<storm>.npz (C), wake_s2a_<storm>.npz (A), wake_s2b_<storm>.npz (B).

Truth (amendment 2, 7 Dec): ARCO ERA5 SST at the exact start and +168 h, every 2nd 0.25 deg point
(data/cyclone/wx/wake_truth.npz; copy it into DATA_DIR). Mask: Bay sea points 5-23N 77-95E
where ERA5 cools by more than 1 K. Model SST change bilinear to the same 0.5 deg points.
Value = mean over storms of model mean change on mask vs ERA5 mean change on mask; PASS within 30 %.
"""
import sys, os, json, numpy as np
from datetime import datetime, timedelta

STORMS = {'nivar': '2020112206', 'michaung': '2023120100', 'vardah': '2016120606', 'burevi': '2020112918',
          'ockhi': '2017112818', 'fengal': '2024112318', 'ditwah': '2025112618'}
BOX = (5.0, 23.0, 77.0, 95.0)


def field(d, k, i):
    raw = d[k][i]
    v = raw.astype(float) * float(d[k + '__scale']) + float(d[k + '__off'])
    return np.where(raw == -32768, np.nan, v)


def regrid(la, lo, f, la2, lo2):
    # bilinear from the 1 deg days grid to the 0.5 deg case grid; NaN if any corner is land
    fj = np.interp(la2, la, np.arange(len(la))); fi = np.interp(lo2, lo, np.arange(len(lo)))
    J, I = np.meshgrid(fj, fi, indexing='ij')
    j0, i0 = np.floor(J).astype(int), np.floor(I).astype(int)
    j1, i1 = np.minimum(j0 + 1, len(la) - 1), np.minimum(i0 + 1, len(lo) - 1)
    b, a = J - j0, I - i0
    return (1-a)*(1-b)*f[j0, i0] + a*(1-b)*f[j0, i1] + (1-a)*b*f[j1, i0] + a*b*f[j1, i1]


def era5_change(D, name, start):
    # amendment 2 (7 Dec): ARCO ERA5 SST at the exact start and +168 h, 0.5 deg (wake_truth.npz from cyc_wake_truth.py)
    w = np.load(os.path.join(D, 'wake_truth.npz'))
    return w['lat'].astype(float), w['lon'].astype(float), (w[name + '_s1'] - w[name + '_s0']).astype(float)


def model_change(path, lat, lon):
    m = np.load(path)
    assert int(m['hours'][-1]) == 168, m['hours'][-1]
    ml, mo = m['lat'].astype(float), m['lon'].astype(float)
    sst = m['sst'].astype(float)                     # (t, lon, lat), 0 on land
    dS = sst[-1] - sst[0]
    sea = (sst[0] > 250) & (sst[-1] > 250)
    dS = np.where(sea, dS, np.nan)
    LA, LO = np.meshgrid(lat, lon % 360, indexing='ij')
    fi = np.interp(LO, mo, np.arange(len(mo)))
    fj = np.interp(LA, ml, np.arange(len(ml)))
    i0, j0 = np.floor(fi).astype(int), np.floor(fj).astype(int)
    i1, j1 = np.minimum(i0 + 1, len(mo) - 1), np.minimum(j0 + 1, len(ml) - 1)
    a, b = fi - i0, fj - j0
    out = ((1 - a) * (1 - b) * dS[i0, j0] + a * (1 - b) * dS[i1, j0] + (1 - a) * b * dS[i0, j1] + a * b * dS[i1, j1])
    return out                                       # NaN if any corner is land


TRACKS = os.path.join(os.path.dirname(__file__), '..', '..', '..', 'data', 'cyclone', 'ibtracs_bob.json')


def track_dist(name, start, LA, LO):
    # km from each point to the nearest IBTrACS fix in start..start+168 h
    t0 = datetime.strptime(start, '%Y%m%d%H'); t1 = t0 + timedelta(hours=168)
    P = np.array([(q[1], q[2]) for s in json.load(open(TRACKS)) if s['name'].lower() == name and abs(s['season'] - t0.year) <= 1
                  for q in s['pts'] if t0 <= datetime.strptime(q[0], '%Y-%m-%dT%H') <= t1])
    assert len(P) > 0, name
    return np.min(111.0 * np.hypot(LA[..., None] - P[:, 0], (LO[..., None] - P[:, 1]) * np.cos(np.radians(P[:, 0]))), axis=-1)


def main_track(D, variants):
    # S2-3 as re-registered 7 Dec 20:44 IST (user decision): sea points within 300 km of the track, all changes
    pre = {'C': 'wake_s2_', 'A': 'wake_s2a_', 'B': 'wake_s2b_', 'D': 'wake_s2d_'}
    res = {}
    for v in variants:
        rows = []
        for n, st in STORMS.items():
            p = os.path.join(D, pre[v] + n + '.npz')
            if not os.path.exists(p):
                continue
            lat, lon, dE = era5_change(D, n, st)
            dM = model_change(p, lat, lon)
            LA, LO = np.meshgrid(lat, lon, indexing='ij')
            near = (track_dist(n, st, LA, LO) <= 300.0) & (LA >= 0)
            nE = int((near & np.isfinite(dE)).sum())
            mask = near & np.isfinite(dE) & np.isfinite(dM)
            rows.append(dict(storm=n, n_mask=int(mask.sum()), n_era5=nE, era5=float(dE[mask].mean()), model=float(dM[mask].mean())))
            r = rows[-1]
            print(f"{v} {n:9s} track-mask {r['n_mask']:4d}/{nE:4d}  ERA5 {r['era5']:+.2f}  model {r['model']:+.2f}")
        if rows:
            E = np.mean([r['era5'] for r in rows]); M = np.mean([r['model'] for r in rows]); ratio = M / E
            verdict = ('PASS' if abs(ratio - 1) <= 0.30 else 'FAIL') if len(rows) == 7 else f'partial {len(rows)}/7'
            print(f"{v} TRACK MEAN over {len(rows)} storms: ERA5 {E:.3f} K  model {M:.3f} K  ratio {ratio:.2f}  -> {verdict}")
            res[v] = dict(rows=rows, era5=E, model=M, ratio=ratio, n=len(rows), verdict=verdict)
    json.dump(res, open(os.path.join(D, 's2_wake_track.json'), 'w'), indent=1)


def main():
    D = sys.argv[1]
    if '--track' in sys.argv:
        return main_track(D, [a for a in sys.argv[2:] if a != '--track'] or ['C'])
    variants = sys.argv[2:] or ['C']
    pre = {'C': 'wake_s2_', 'A': 'wake_s2a_', 'B': 'wake_s2b_'}
    res = {}
    for v in variants:
        rows = []
        for n, st in STORMS.items():
            p = os.path.join(D, pre[v] + n + '.npz')
            if not os.path.exists(p):
                continue
            lat, lon, dE = era5_change(D, n, st)
            dM = model_change(p, lat, lon)
            LA, LO = np.meshgrid(lat, lon, indexing='ij')
            box = (LA >= BOX[0]) & (LA <= BOX[1]) & (LO >= BOX[2]) & (LO <= BOX[3])
            mask = box & np.isfinite(dE) & (dE < -1.0) & np.isfinite(dM)
            nm = int((box & np.isfinite(dE) & (dE < -1.0)).sum())
            rows.append(dict(storm=n, n_mask=int(mask.sum()), n_mask_era5=nm,
                             era5=float(dE[mask].mean()) if mask.any() else None,
                             model=float(dM[mask].mean()) if mask.any() else None,
                             era5_min=float(np.nanmin(np.where(box, dE, np.nan))),
                             model_min=float(np.nanmin(np.where(box, dM, np.nan)))))
            r = rows[-1]
            print(f"{v} {n:9s} mask {r['n_mask']:4d}/{nm:4d}  ERA5 {r['era5'] if r['era5'] is None else round(r['era5'],2)}  "
                  f"model {r['model'] if r['model'] is None else round(r['model'],2)}  box-min ERA5 {r['era5_min']:.2f} model {r['model_min']:.2f}")
        ok = [r for r in rows if r['era5'] is not None]
        if ok:
            E = np.mean([r['era5'] for r in ok]); M = np.mean([r['model'] for r in ok])
            ratio = M / E
            verdict = 'PASS' if (abs(ratio - 1) <= 0.30 and len(ok) == 7) else ('PASS-so-far' if abs(ratio - 1) <= 0.30 else 'FAIL') if len(ok) == 7 else f'partial {len(ok)}/7'
            print(f"{v} MEAN over {len(ok)} storms: ERA5 {E:.3f} K  model {M:.3f} K  ratio {ratio:.2f}  -> {verdict}")
            res[v] = dict(rows=rows, era5=E, model=M, ratio=ratio, n=len(ok), verdict=verdict)
    json.dump(res, open(os.path.join(D, 's2_wake.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
