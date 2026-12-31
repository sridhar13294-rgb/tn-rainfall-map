"""LAND-10: ERA5 soil water layers 1-4 (public Google copy) at the storm starts, 0.5 deg global. python era5_soil.py LISTFILE (lines "name YYYY-MM-DDTHH")"""
import os, sys, json, subprocess, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from era5_lib import OUT
import xarray as xr
DS = xr.open_zarr('gs://gcp-public-data-arco-era5/ar/full_37-1h-0p25deg-chunk-1.zarr-v3', storage_options={'token': 'anon'}, chunks=None); os.makedirs('/tmp/era5_out', exist_ok=True)
o = dict(lats=np.arange(-90, 90.1, .5), lons=np.arange(0., 360., .5)); log = {}
for l in open(sys.argv[1]):
    p = l.split('#')[0].split()
    if len(p) > 1: o[p[1]] = np.stack([DS[f'volumetric_soil_water_layer_{i}'].sel(time=np.datetime64(p[1])).values[::2, ::2][::-1] for i in (1, 2, 3, 4)]).astype(np.float32); log[p[0]] = [float(np.nanmean(x)) for x in o[p[1]]]
fn = '/tmp/era5_out/soilw.npz'; np.savez_compressed(fn, **o); r = subprocess.run(['gh', 'release', 'upload', 'era5-cases', fn, '--clobber'], capture_output=True, text=True); log['upload'] = 'ok' if r.returncode == 0 else r.stderr[:300]
print(log, flush=True); json.dump(log, open(os.path.join(OUT, 'soilw.json'), 'w'))
