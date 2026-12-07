"""7 Dec (S2-3 truth, amendment 2): ERA5 SST (ARCO 0.25 deg, every 2nd point = 0.5 deg) at the start and at start+168 h for the 7 wake storms,
box 0-30N 70-100E. GitHub 'wake truth' -> data/cyclone/wx/wake_truth.npz  (<storm>_s0, <storm>_s1 in K, NaN on land; lat, lon)"""
import os, datetime as dt, numpy as np, xarray as xr
A = xr.open_zarr('gs://gcp-public-data-arco-era5/ar/full_37-1h-0p25deg-chunk-1.zarr-v3', storage_options={'token': 'anon'}, chunks=None)
ST = {'nivar': '2020112206', 'michaung': '2023120100', 'vardah': '2016120606', 'burevi': '2020112918',
      'ockhi': '2017112818', 'fengal': '2024112318', 'ditwah': '2025112618'}
box = dict(latitude=slice(30, 0), longitude=slice(70, 100))
out = {}
for n, s in ST.items():
    t0 = dt.datetime.strptime(s, '%Y%m%d%H')
    for k, t in (('s0', t0), ('s1', t0 + dt.timedelta(hours=168))):
        v = A['sea_surface_temperature'].sel(time=np.datetime64(t), **box).values[::2, ::2]
        out[f'{n}_{k}'] = v.astype(np.float32)
    print(n, s, np.isfinite(out[f'{n}_s0']).mean(), flush=True)
out['lat'] = A.latitude.sel(latitude=box['latitude']).values[::2].astype(np.float32)
out['lon'] = A.longitude.sel(longitude=box['longitude']).values[::2].astype(np.float32)
os.makedirs('data/cyclone/wx', exist_ok=True); np.savez_compressed('data/cyclone/wx/wake_truth.npz', **out)
