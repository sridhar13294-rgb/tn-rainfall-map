"""29 Nov (Tracks vortex depth): ERA5 azimuthal-mean TANGENTIAL wind (100-300 km) and ring-mean (200-600 km) wind at 850/700/500/300/200 hPa around each BEST-TRACK position,
every 12 h from 0 to 72 h, same 83 storms as dlm truth. Tests whether REAL storms are carried by a shallower layer too.
GitHub 'vtan truth' -> data/cyclone/wx/vtan_truth.json   rows: key -> [(h, [vt per level])]"""
import json, os, glob, datetime as dt, numpy as np, xarray as xr
A = xr.open_zarr('gs://gcp-public-data-arco-era5/ar/full_37-1h-0p25deg-chunk-1.zarr-v3', storage_options={'token': 'anon'}, chunks=None)
LEV = [925, 850, 700, 500, 400, 300, 200]
rows = []
for f in sorted(glob.glob('data/cyclone/kaggle/tn-r1-cand1-*/h*.json')): rows += json.load(open(f))
out = {}
for r in rows:
    t0 = dt.datetime.strptime(r['t0'], '%Y-%m-%dT%H'); R = {p[0]: (p[1], p[2]) for p in r['real']}; res = []
    for h in range(0, 73, 12):
        if h not in R: continue
        la, lo = R[h]; lo = lo % 360; t = np.datetime64(t0 + dt.timedelta(hours=h))
        box = dict(latitude=slice(la + 6, la - 6), longitude=slice(lo - 6 / np.cos(np.radians(la)), lo + 6 / np.cos(np.radians(la))))
        u = A['u_component_of_wind'].sel(time=t, level=LEV, **box).values; v = A['v_component_of_wind'].sel(time=t, level=LEV, **box).values
        LA = A.latitude.sel(latitude=box['latitude']).values; LO = A.longitude.sel(longitude=box['longitude']).values; LOm, LAm = np.meshgrid(LO, LA)
        dx = ((LOm - lo + 180) % 360 - 180) * np.cos(np.radians(la)) * 111.2; dy = (LAm - la) * 111.2; d = np.hypot(dx, dy); m = (d >= 100) & (d <= 300)
        sg = 1.0 if la >= 0 else -1.0; vt = sg * (-u * dy + v * dx) / np.maximum(d, 1.0)
        res.append((h, [round(float(vt[k][m].mean()), 2) for k in range(len(LEV))]))
    out[r['name'] + '|' + r['t0']] = res; print(r['name'], r['t0'], len(res), flush=True)
os.makedirs('data/cyclone/wx', exist_ok=True); json.dump(out, open('data/cyclone/wx/vtan_truth.json', 'w'), indent=1)
