"""5 Dec (Tracks 5-why): ERA5 analysis storm centre = sea-level-pressure minimum (0.25 deg) within 300 km of the best-track position, quadratic
sub-grid refinement, at 0..72 h every 12 h for the 83 storms. GitHub 'anatrk truth' -> data/cyclone/wx/anatrk_truth.json  key -> [(h, lat, lon, pmin)]"""
import json, os, glob, datetime as dt, numpy as np, xarray as xr
A = xr.open_zarr('gs://gcp-public-data-arco-era5/ar/full_37-1h-0p25deg-chunk-1.zarr-v3', storage_options={'token': 'anon'}, chunks=None)
rows = []
for f in sorted(glob.glob('data/cyclone/kaggle/tn-r1-cand1-*/h*.json')): rows += json.load(open(f))
out = {}
for r in rows:
    t0 = dt.datetime.strptime(r['t0'], '%Y-%m-%dT%H'); R = {p[0]: (p[1], p[2]) for p in r['real']}; res = []
    for h in range(0, 73, 12):
        if h not in R: continue
        la, lo = R[h]; lo = lo % 360
        box = dict(latitude=slice(la + 4, la - 4), longitude=slice(lo - 4, lo + 4))
        P = A['mean_sea_level_pressure'].sel(time=np.datetime64(t0 + dt.timedelta(hours=h)), **box).values
        LA = A.latitude.sel(latitude=box['latitude']).values; LO = A.longitude.sel(longitude=box['longitude']).values; LOm, LAm = np.meshgrid(LO, LA)
        d = np.hypot(LAm - la, (LOm - lo) * np.cos(np.radians(la))) * 111.2; Pm = np.where(d <= 300, P, np.inf)
        i, j = np.unravel_index(np.argmin(Pm), Pm.shape); cla, clo = float(LA[i]), float(LO[j])
        if 0 < i < P.shape[0] - 1 and 0 < j < P.shape[1] - 1:
            for ax in (0, 1):
                a, b, c = (P[i - 1, j], P[i, j], P[i + 1, j]) if ax == 0 else (P[i, j - 1], P[i, j], P[i, j + 1]); den = a - 2 * b + c
                if den > 0:
                    off = 0.5 * (a - c) / den * 0.25
                    if ax == 0: cla -= off
                    else: clo += off
        res.append((h, round(float(cla), 3), round(float(clo), 3), round(float(P[i, j]) / 100, 1)))
    out[r['name'] + '|' + r['t0']] = res; print(r['name'], r['t0'], len(res), flush=True)
os.makedirs('data/cyclone/wx', exist_ok=True); json.dump(out, open('data/cyclone/wx/anatrk_truth.json', 'w'), indent=1)
