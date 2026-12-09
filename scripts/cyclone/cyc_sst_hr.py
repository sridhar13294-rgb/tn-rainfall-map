"""8 Dec (F1, S2-2 fail-5why): ERA5 SST at 0.25 deg (ARCO), global, at each exam start hour, filled over land (sea-over-land, as sst_fill)
so the model only interpolates. GitHub 'sst hr' -> release era5-cases sst_hr_exam_<YYYYMMDDHH>.npz (sst [lat, lon] K float32, lat, lon)
and data/cyclone/wx/sst_hr_log.json.
9 Dec (F1-DNH): env SST_HR_SET=exam73|storms84 -> one pack era5-cases sst_hr_<set>.npz (keys s<YYYYMMDDHH>, lat, lon; starts in
data/cyclone/sst_hr_sets.json) + data/cyclone/wx/sst_hr_<set>_log.json. Starts not in the store are logged and left out."""
import os, sys, json, datetime as dt, subprocess, numpy as np, xarray as xr


def fill_nan_grid(x, iters=400):
    """Fill NaN cells of a [lat, lon] field from finite 8-neighbours (periodic in longitude), iterated until full (sea-over-land)."""
    x = np.array(x, float)
    for _ in range(iters):
        bad = ~np.isfinite(x)
        if not bad.any(): break
        v = np.where(bad, 0.0, x); w = (~bad).astype(float)
        sv = np.zeros_like(v); sw = np.zeros_like(w)
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                if di == 0 and dj == 0: continue
                vv = np.roll(v, dj, 1); ww = np.roll(w, dj, 1)
                if di == 1: vv = np.concatenate([vv[1:], vv[-1:] * 0], 0); ww = np.concatenate([ww[1:], ww[-1:] * 0], 0)
                if di == -1: vv = np.concatenate([vv[:1] * 0, vv[:-1]], 0); ww = np.concatenate([ww[:1] * 0, ww[:-1]], 0)
                sv += vv; sw += ww
        x = np.where(bad & (sw > 0), sv / np.maximum(sw, 1e-9), x)
    return x


A = xr.open_zarr('gs://gcp-public-data-arco-era5/ar/full_37-1h-0p25deg-chunk-1.zarr-v3', storage_options={'token': 'anon'}, chunks=None)
SET = os.environ.get('SST_HR_SET')
ST = json.load(open('data/cyclone/sst_hr_sets.json'))[SET] if SET else [c['time'] for c in json.load(open('data/cyclone/ocean_starts.json')) if c['name'] == 'exam']
lat = A.latitude.values.astype(np.float32); lon = A.longitude.values.astype(np.float32); log = []; PACK = {}
for s in ST:
    t0 = dt.datetime.strptime(s, '%Y-%m-%dT%H')
    try:
        v = A['sea_surface_temperature'].sel(time=np.datetime64(t0)).values.astype(float); sea = float(np.isfinite(v).mean())
        if sea < 0.5: raise ValueError(f'sea fraction {sea:.3f}: SST missing at this time')
        f = fill_nan_grid(v, iters=800).astype(np.float32); tag = f'sst_hr_exam_{t0:%Y%m%d%H}.npz'
        if SET:
            PACK[f's{t0:%Y%m%d%H}'] = f; ok = True
        else:
            np.savez_compressed('/tmp/' + tag, sst=f, lat=lat, lon=lon)
            ok = subprocess.run(['gh', 'release', 'upload', 'era5-cases', '/tmp/' + tag, '--clobber'], capture_output=True, text=True).returncode == 0
        log.append(dict(start=s, sea_frac=round(sea, 3), nan_left=int((~np.isfinite(f)).sum()), mean=round(float(np.nanmean(np.where(np.isfinite(v), v, np.nan))), 2), upload=ok, file=tag if not SET else 'pack'))
    except Exception as e:
        log.append(dict(start=s, err=repr(e)[:200]))
    print(log[-1], flush=True)
if SET:
    f = f'/tmp/sst_hr_{SET}.npz'; np.savez_compressed(f, lat=lat, lon=lon, **PACK)
    r = subprocess.run(['gh', 'release', 'upload', 'era5-cases', f, '--clobber'], capture_output=True, text=True)
    log.append(dict(pack=f, n=len(PACK), of=len(ST), upload=r.returncode == 0, err=r.stderr[-200:]))
os.makedirs('data/cyclone/wx', exist_ok=True); json.dump(log, open(f'data/cyclone/wx/sst_hr{"_" + SET if SET else ""}_log.json', 'w'), indent=1)
