"""30 Nov (Tracks propagation): ERA5 12-h rain centroid offset (km east/north) within 400 km of the BEST-TRACK centre at mid-time (h+6),
for h = 0, 12, ..., 60 h, same 83 storms as dlm truth. GitHub 'rcen truth' -> data/cyclone/wx/rcen_truth.json  rows: key -> [(h, dx, dy, mean mm)]"""
import json, os, glob, datetime as dt, numpy as np, xarray as xr
A = xr.open_zarr('gs://gcp-public-data-arco-era5/ar/full_37-1h-0p25deg-chunk-1.zarr-v3', storage_options={'token': 'anon'}, chunks=None)
rows = []
for f in sorted(glob.glob('data/cyclone/kaggle/tn-r1-cand1-*/h*.json')): rows += json.load(open(f))
out = {}
for r in rows:
    t0 = dt.datetime.strptime(r['t0'], '%Y-%m-%dT%H'); R = {p[0]: (p[1], p[2]) for p in r['real']}; res = []
    for h in range(0, 61, 12):
        if h + 6 not in R: continue
        la, lo = R[h + 6]; lo = lo % 360
        box = dict(latitude=slice(la + 4, la - 4), longitude=slice(lo - 4 / np.cos(np.radians(la)), lo + 4 / np.cos(np.radians(la))))
        ts = [np.datetime64(t0 + dt.timedelta(hours=h + k)) for k in range(1, 13)]
        tp = A['total_precipitation'].sel(time=ts, **box).values.sum(0) * 1000.0
        LA = A.latitude.sel(latitude=box['latitude']).values; LO = A.longitude.sel(longitude=box['longitude']).values; LOm, LAm = np.meshgrid(LO, LA)
        dx = ((LOm - lo + 180) % 360 - 180) * np.cos(np.radians(la)) * 111.2; dy = (LAm - la) * 111.2; m = np.hypot(dx, dy) <= 400
        w = np.where(m, np.maximum(tp, 0), 0); tw = float(w.sum())
        if tw > 0: res.append((h, round(float((w * dx).sum() / tw), 1), round(float((w * dy).sum() / tw), 1), round(float(tp[m].mean()), 3)))
    out[r['name'] + '|' + r['t0']] = res; print(r['name'], r['t0'], len(res), flush=True)
os.makedirs('data/cyclone/wx', exist_ok=True); json.dump(out, open('data/cyclone/wx/rcen_truth.json', 'w'), indent=1)
