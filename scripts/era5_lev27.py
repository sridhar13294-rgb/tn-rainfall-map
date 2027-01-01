"""SEAQ-4: ERA5 start fields on all 27 levels 50-1000 hPa (public Google copy), 1.5 deg global. python era5_lev27.py LISTFILE (lines "name YYYY-MM-DDTHH")"""
import os, sys, time, json, subprocess, concurrent.futures as cf, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from era5_lib import OUT
import xarray as xr
DS = xr.open_zarr('gs://gcp-public-data-arco-era5/ar/full_37-1h-0p25deg-chunk-1.zarr-v3', storage_options={'token': 'anon'}, chunks=None); os.makedirs('/tmp/era5_out', exist_ok=True)
LEV = [int(x) for x in DS.level.values if 50 <= x <= 1000]; V = ['geopotential', 'temperature', 'u_component_of_wind', 'v_component_of_wind', 'specific_humidity']
def rd(a):
    v, t, l = a
    for i in range(5):
        try: return a, DS[v].sel(time=np.datetime64(t), level=l).values[::6, ::6][::-1].astype(np.float32)
        except Exception as e: err = e; time.sleep(5 * (i + 1))
    raise err
for line in open(sys.argv[1]):
    p = line.split('#')[0].split()
    if len(p) < 2: continue
    with cf.ThreadPoolExecutor(6) as ex: R = dict(ex.map(rd, [(v, p[1], l) for v in V for l in LEV]))
    o = dict(levs=np.array(LEV), v3=np.array(V), lats=np.arange(-90, 90.1, 1.5), lons=np.arange(0, 360, 1.5), f3=np.stack([np.stack([R[v, p[1], l] for l in LEV]) for v in V]), t0=p[1])
    fn = f'/tmp/era5_out/lev27_{p[0]}.npz'; np.savez_compressed(fn, **o); r = subprocess.run(['gh', 'release', 'upload', 'era5-cases', fn, '--clobber'], capture_output=True, text=True)
    log = dict(name=p[0], levs=LEV, nan=int(np.isnan(o['f3']).sum()), upload='ok' if r.returncode == 0 else r.stderr[:300]); print(log, flush=True); json.dump(log, open(os.path.join(OUT, f'lev27_{p[0]}.json'), 'w'))
