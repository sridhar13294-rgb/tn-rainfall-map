"""Hourly ERA5 (public Google copy) for the first 48 h of a storm run: u, v, z, w at six levels, 0.5 deg, 0-30N 70-100E.
Usage: python scripts/era5_hourly.py LISTFILE  (lines "name YYYY-MM-DDTHH" = model start)"""
import os, sys, time, json, datetime as dt, subprocess, concurrent.futures as cf, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from era5_lib import OUT, pack
import xarray as xr
DS = xr.open_zarr('gs://gcp-public-data-arco-era5/ar/full_37-1h-0p25deg-chunk-1.zarr-v3', storage_options={'token': 'anon'}, chunks=None)
LEV = [925, 850, 700, 500, 300, 200]; PL = {'u': 'u_component_of_wind', 'v': 'v_component_of_wind', 'z': 'geopotential', 'w': 'vertical_velocity'}
os.makedirs('/tmp/era5_out', exist_ok=True)
def read(a):
    k, t = a
    for i in range(5):
        try:
            x = DS[PL[k]].sel(time=np.datetime64(t)).sel(level=LEV).sel(latitude=slice(30, 0), longitude=slice(70, 100)); return a, x.values[:, ::2, ::2][:, ::-1].astype(np.float64)
        except Exception as e: err = e; time.sleep(5 * (i + 1))
    raise err
for line in open(sys.argv[1]):
    p = line.split('#')[0].split()
    if len(p) < 2: continue
    t0 = dt.datetime.strptime(p[1], '%Y-%m-%dT%H'); T = [t0 + dt.timedelta(hours=h) for h in range(49)]; log = {'name': p[0], 't0': p[1]}
    try:
        with cf.ThreadPoolExecutor(6) as ex: R = dict(ex.map(read, [(k, t) for k in PL for t in T]))
        o = dict(times=np.array([t.strftime('%Y%m%d%H') for t in T]), lat=np.arange(0, 30.1, .5), lon=np.arange(70, 100.1, .5))
        for k in PL:
            for j, l in enumerate(LEV):
                q, off, s = pack(np.stack([R[k, t][j] for t in T])); o[f'{k}{l}'] = q; o[f'{k}{l}__off'] = off; o[f'{k}{l}__scale'] = s
        fn = f'/tmp/era5_out/hourly_{p[0]}.npz'; np.savez_compressed(fn, **o)
        r = subprocess.run(['gh', 'release', 'upload', 'era5-cases', fn, '--clobber'], capture_output=True, text=True); log['upload'] = 'ok' if r.returncode == 0 else r.stderr[:300]; log['nan'] = int(sum(np.isnan(v).sum() for v in R.values()))
    except Exception as e: log['error'] = repr(e)[:500]
    print(log, flush=True); json.dump(log, open(os.path.join(OUT, f'hourly_{p[0]}.json'), 'w'))
