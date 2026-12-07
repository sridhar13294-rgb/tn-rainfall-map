"""7 Dec (S2-2 truth): ERA5 SST (ARCO 0.25 deg, every 2nd point = 0.5 deg) at day 0, 5 and 10 of the 18 exam part-1 starts (2020, 00 UTC),
box 0-25N 40-100E. GitHub 'sst truth' -> data/cyclone/wx/sst_truth.npz  (<YYYYMMDD>_d0/_d5/_d10 in K, NaN on land; lat, lon)"""
import os, json, datetime as dt, numpy as np, xarray as xr
A = xr.open_zarr('gs://gcp-public-data-arco-era5/ar/full_37-1h-0p25deg-chunk-1.zarr-v3', storage_options={'token': 'anon'}, chunks=None)
ST = [c['time'] for c in json.load(open('data/cyclone/ocean_starts.json')) if c['name'] == 'exam']
box = dict(latitude=slice(25, 0), longitude=slice(40, 100))
out = {}
for s in ST:
    t0 = dt.datetime.strptime(s, '%Y-%m-%dT%H')
    for d in (0, 5, 10):
        v = A['sea_surface_temperature'].sel(time=np.datetime64(t0 + dt.timedelta(days=d)), **box).values[::2, ::2]
        out[f'{t0:%Y%m%d}_d{d}'] = v.astype(np.float32)
    print(s, np.isfinite(out[f'{t0:%Y%m%d}_d0']).mean(), flush=True)
out['lat'] = A.latitude.sel(latitude=box['latitude']).values[::2].astype(np.float32)
out['lon'] = A.longitude.sel(longitude=box['longitude']).values[::2].astype(np.float32)
os.makedirs('data/cyclone/wx', exist_ok=True); np.savez_compressed('data/cyclone/wx/sst_truth.npz', **out)
