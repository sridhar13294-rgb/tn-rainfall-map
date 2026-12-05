"""5 Dec (Tracks 5-why, v2): ERA5 850 hPa relative-vorticity centroid (positive part, 1-2-1 smoothed, 200 km radius iterated 3x from the MSLP centre
of anatrk_truth). GitHub 'anavo truth' -> data/cyclone/wx/anavo_truth.json  key -> [(h, lat, lon)]"""
import json, os, glob, datetime as dt, numpy as np, xarray as xr
A = xr.open_zarr('gs://gcp-public-data-arco-era5/ar/full_37-1h-0p25deg-chunk-1.zarr-v3', storage_options={'token': 'anon'}, chunks=None)
M = json.load(open('data/cyclone/wx/anatrk_truth.json')); rows = []
for f in sorted(glob.glob('data/cyclone/kaggle/tn-r1-cand1-*/h*.json')): rows += json.load(open(f))
def sm(x):
    for ax in (0, 1): x = 0.25 * np.roll(x, 1, ax) + 0.5 * x + 0.25 * np.roll(x, -1, ax)
    return x
out = {}
for r in rows:
    k = r['name'] + '|' + r['t0']; t0 = dt.datetime.strptime(r['t0'], '%Y-%m-%dT%H'); res = []
    for h, la, lo, _ in M.get(k, []):
        lo = lo % 360; box = dict(latitude=slice(la + 4, la - 4), longitude=slice(lo - 4, lo + 4)); t = np.datetime64(t0 + dt.timedelta(hours=h))
        u = A['u_component_of_wind'].sel(time=t, level=850, **box).values.astype(float); v = A['v_component_of_wind'].sel(time=t, level=850, **box).values.astype(float)
        LA = A.latitude.sel(latitude=box['latitude']).values.astype(float); LO = A.longitude.sel(longitude=box['longitude']).values.astype(float)
        dx = 0.25 * 111.2e3 * np.cos(np.radians(LA))[:, None]; dy = 0.25 * 111.2e3
        vo = np.gradient(v, axis=1) / dx + np.gradient(u, axis=0) / dy   # latitude decreasing -> +du/dy sign flips
        vo = sm(vo) * np.sign(la)  # cyclonic positive in both hemispheres
        LOm, LAm = np.meshgrid(LO, LA); cla, clo = la, lo
        for _ in range(3):
            d = np.hypot(LAm - cla, (LOm - clo) * np.cos(np.radians(cla))) * 111.2; w = np.where((d <= 200) & (vo > 0), vo, 0)
            if w.sum() <= 0: break
            cla, clo = float((w * LAm).sum() / w.sum()), float((w * LOm).sum() / w.sum())
        res.append((h, round(cla, 3), round(clo, 3)))
    out[k] = res; print(k, len(res), flush=True)
os.makedirs('data/cyclone/wx', exist_ok=True); json.dump(out, open('data/cyclone/wx/anavo_truth.json', 'w'), indent=1)
