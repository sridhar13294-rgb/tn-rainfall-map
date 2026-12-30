"""LAND-5: hourly ERA5 surface fields (public Google copy) for 0-48 h, 1 deg, 30S-45N, all longitudes. Fluxes: sum of the hour before.
Usage: python scripts/era5_land.py LISTFILE  (lines "name YYYY-MM-DDTHH" = model start)"""
import os, sys, time, json, datetime as dt, subprocess, concurrent.futures as cf, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from era5_lib import OUT, pack
import xarray as xr
DS = xr.open_zarr('gs://gcp-public-data-arco-era5/ar/full_37-1h-0p25deg-chunk-1.zarr-v3', storage_options={'token': 'anon'}, chunks=None)
V = {'t2': '2m_temperature', 'skt': 'skin_temperature', 'sh': 'surface_sensible_heat_flux', 'lh': 'surface_latent_heat_flux', 'swd': 'surface_solar_radiation_downwards', 'swn': 'surface_net_solar_radiation', 'lwn': 'surface_net_thermal_radiation', 'tp': 'total_precipitation', 'blh': 'boundary_layer_height'}
os.makedirs('/tmp/era5_out', exist_ok=True)
def read(a):
    k, t = a
    for i in range(5):
        try: return a, DS[V[k]].sel(time=np.datetime64(t)).sel(latitude=slice(45, -30)).values[::4, ::4][::-1].astype(np.float64)
        except Exception as e: err = e; time.sleep(5 * (i + 1))
    raise err
for line in open(sys.argv[1]):
    p = line.split('#')[0].split()
    if len(p) < 2: continue
    t0 = dt.datetime.strptime(p[1], '%Y-%m-%dT%H'); T = [t0 + dt.timedelta(hours=h) for h in range(49)]; log = {'name': p[0], 't0': p[1]}
    try:
        with cf.ThreadPoolExecutor(6) as ex: R = dict(ex.map(read, [(k, t) for k in V for t in T]))
        o = dict(times=np.array([t.strftime('%Y%m%d%H') for t in T]), lat=np.arange(-30, 45.1), lon=np.arange(0., 360.))
        for k in V: q, off, sc = pack(np.stack([R[k, t] for t in T])); o[k] = q; o[k + '__off'] = off; o[k + '__scale'] = sc
        fn = f'/tmp/era5_out/land_{p[0]}.npz'; np.savez_compressed(fn, **o)
        r = subprocess.run(['gh', 'release', 'upload', 'era5-cases', fn, '--clobber'], capture_output=True, text=True); log['upload'] = 'ok' if r.returncode == 0 else r.stderr[:300]; log['nan'] = int(sum(np.isnan(v).sum() for v in R.values()))
    except Exception as e: log['error'] = repr(e)[:500]
    print(log, flush=True); json.dump(log, open(os.path.join(OUT, f'land_{p[0]}.json'), 'w'))
