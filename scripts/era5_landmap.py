"""LAND-6: monthly land maps of roughness and albedo from ERA5 (public Google copy), 0.5 deg, mean of days 3, 13, 23 at 12 UTC of 2016-2020 for each month:
forecast_surface_roughness (geometric mean) and forecast_albedo. No storm date is used. Usage: python era5_landmap.py LISTFILE(ignored)"""
import os, sys, time, json, subprocess, concurrent.futures as cf, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from era5_lib import OUT
import xarray as xr
DS = xr.open_zarr('gs://gcp-public-data-arco-era5/ar/full_37-1h-0p25deg-chunk-1.zarr-v3', storage_options={'token': 'anon'}, chunks=None); os.makedirs('/tmp/era5_out', exist_ok=True)
V = dict(z0='forecast_surface_roughness', alb='forecast_albedo'); log = {'missing': [v for v in V.values() if v not in DS]}; print(log, flush=True)
def rd(a):
    k, t = a
    for i in range(5):
        try: return a, DS[V[k]].sel(time=np.datetime64(t)).values[::2, ::2][::-1].astype(np.float64)
        except Exception as e: err = e; time.sleep(5 * (i + 1))
    raise err
o = dict(lats=np.arange(-90, 90.1, .5), lons=np.arange(0., 360., .5))
for k in V:
    if V[k] not in DS: continue
    J = [(k, f'{y}-{m:02d}-{d:02d}T12') for m in range(1, 13) for y in range(2016, 2021) for d in (3, 13, 23)]
    with cf.ThreadPoolExecutor(6) as ex: Rr = dict(ex.map(rd, J))
    f = (lambda a: np.exp(np.log(np.maximum(a, 1e-5)).mean(0))) if k == 'z0' else (lambda a: a.mean(0))
    o[k] = np.stack([f(np.stack([Rr[j] for j in J if j[1][5:7] == f'{m:02d}'])) for m in range(1, 13)]).astype(np.float32); log[k] = [float(np.nanmin(o[k])), float(np.nanmax(o[k])), int(np.isnan(o[k]).sum())]
fn = '/tmp/era5_out/landmap.npz'; np.savez_compressed(fn, **o); r = subprocess.run(['gh', 'release', 'upload', 'era5-cases', fn, '--clobber'], capture_output=True, text=True); log['upload'] = 'ok' if r.returncode == 0 else r.stderr[:300]
print(log, flush=True); json.dump(log, open(os.path.join(OUT, 'landmap.json'), 'w'))
