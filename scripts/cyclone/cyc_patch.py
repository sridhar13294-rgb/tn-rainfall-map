"""1 Dec (Tracks 5-why, INPUT): the storm-start library libm_cycL2 is ERA5 at 1.5 deg (WeatherBench2 conservative), so every hindcast starts from a
vortex smoothed at 1.5 deg. This fetches ERA5 at 0.25 deg (ARCO) in a 20 x 20 deg box around each storm's best-track start position at its start time,
same 13 levels and 5 variables as the library, plus surface pressure and surface geopotential -> patch25_cyc.npz (keys '<name>|<t0>').
hind2 option patch25 blends it into the global start. GitHub 'stormpatch library'."""
import json, os, glob, datetime as dt, numpy as np, xarray as xr
A = xr.open_zarr('gs://gcp-public-data-arco-era5/ar/full_37-1h-0p25deg-chunk-1.zarr-v3', storage_options={'token': 'anon'}, chunks=None)
LEVS = [50, 100, 150, 200, 250, 300, 400, 500, 600, 700, 850, 925, 1000]
V3 = ['temperature', 'specific_humidity', 'u_component_of_wind', 'v_component_of_wind', 'geopotential']
rows = []
for f in sorted(glob.glob('data/cyclone/kaggle/tn-r1-cand1-*/h*.json')): rows += json.load(open(f))
LAT = A.latitude.values; LON = A.longitude.values
out = {}
for r in rows:
    t0 = dt.datetime.strptime(r['t0'], '%Y-%m-%dT%H'); la, lo = r['real'][0][1], r['real'][0][2] % 360
    la0 = np.floor((la - 10) * 2) / 2; lo0 = np.floor((lo - 10) * 2) / 2
    lats = la0 + 0.25 * np.arange(81); lons = (lo0 + 0.25 * np.arange(81)) % 360
    il = [int(np.argmin(abs(LAT - x))) for x in lats]; jl = [int(np.argmin(abs(LON - x))) for x in lons]
    t = np.datetime64(t0)
    f3 = np.stack([A[v].sel(time=t, level=LEVS).values[:, il][:, :, jl] for v in V3]).astype(np.float32)      # [var, lev, lat, lon]
    ps = A['surface_pressure'].sel(time=t).values[il][:, jl].astype(np.float32)
    zs = A['geopotential_at_surface'].values[il][:, jl].astype(np.float32) if 'time' not in A['geopotential_at_surface'].dims else A['geopotential_at_surface'].sel(time=t).values[il][:, jl].astype(np.float32)
    k = r['name'] + '|' + r['t0']
    out[k + '|f3'] = f3; out[k + '|ps'] = ps; out[k + '|zs'] = zs; out[k + '|lat'] = lats.astype(np.float32); out[k + '|lon'] = (lo0 + 0.25 * np.arange(81)).astype(np.float32)
    print(k, f3.shape, round(float(ps.min()) / 100, 1), flush=True)
os.makedirs('/tmp/cyc_out', exist_ok=True); np.savez_compressed('/tmp/cyc_out/patch25_cyc.npz', **out); print('saved', len(out) // 5)
