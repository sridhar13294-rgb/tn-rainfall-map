"""Stage 2, D9 (8 Dec, registered in docs/rootcause.md before the result): HYCOM analysed SURFACE currents for the 18 exam starts.
water_u, water_v, water_temp at the top level, horizStride 3 (~0.24 deg), box 0-25N 40-100E (+1 deg). No regridding here.
GitHub 'hycom uv' -> release assets era5-cases/hycom_uv_exam_<YYYYMMDDHH>.npz (<YYYYMMDDHH>_u/_v/_t, lat, lon) + data/cyclone/wx/hycom_uv_log.json."""
import json, os, io, time, datetime as dt, urllib.request, subprocess
import numpy as np, xarray as xr
S, N, W, E = -1.0, 26.0, 39.0, 101.0
EXP = [('GLBy0.08/expt_93.0', '2018-12-04', '2024-09-05'), ('GLBv0.08/expt_93.0', '2018-01-01', '2020-02-19')]


def get(ex, t):
    u = (f'https://ncss.hycom.org/thredds/ncss/{ex}?var=water_u&var=water_v&var=water_temp&north={N}&west={W}&east={E}&south={S}'
         f'&disableProjSubset=on&horizStride=3&time={t}:00:00Z&vertCoord=0&accept=netcdf')
    err = None
    for k in range(3):
        try: return xr.open_dataset(io.BytesIO(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'megam'}), timeout=900).read()))
        except Exception as x:
            err = x; print(' retry', k, repr(x)[:120], flush=True); time.sleep(60 * (k + 1))
    raise err


# 8 Dec 20:40 IST: one file per start, uploaded as soon as it is fetched (the all-at-end version ran > 3 h and risks the 6 h cap);
# starts already on the release are skipped; order reversed so this run and the first one meet in the middle.
have = subprocess.run(['gh', 'release', 'view', 'era5-cases', '--json', 'assets', '-q', '.assets[].name'], capture_output=True, text=True).stdout.split()
log = {}
for c in reversed(json.load(open('data/cyclone/ocean_starts.json'))):
    t = c['time']; key = t.replace('-', '').replace('T', '')[:10]; ok = False; out = {}
    if f'hycom_uv_exam_{key}.npz' in have: print(t, 'already uploaded'); continue
    tries = [(ex, (dt.datetime.strptime(t, '%Y-%m-%dT%H') + dt.timedelta(hours=h)).strftime('%Y-%m-%dT%H'))
             for h in (0, 3, -3, 6, -6, 12, -12) for ex, a, b in EXP if a <= t[:10] < b]
    for ex, tu in tries:
        if ok: break
        try:
            d = get(ex, tu)
            la = d['lat'].values.astype(float); lo = d['lon'].values.astype(float) % 360
            for v, n in (('water_u', 'u'), ('water_v', 'v'), ('water_temp', 't')):
                out[f'{key}_{n}'] = d[v].squeeze().values.astype(np.float32)
            out.setdefault('lat', la); out.setdefault('lon', lo)
            if out['lat'].shape != la.shape or out['lon'].shape != lo.shape: raise ValueError('grid changed between starts')
            sp = np.hypot(out[f'{key}_u'], out[f'{key}_v'])
            log[t] = dict(ok=True, src=ex, t_used=tu, shape=list(sp.shape), sea=int(np.isfinite(sp).sum()), speed_mean=round(float(np.nanmean(sp)), 3), speed_p99=round(float(np.nanpercentile(sp, 99)), 3))
            f = f'/tmp/hycom_uv_exam_{key}.npz'; np.savez_compressed(f, **out)
            r = subprocess.run(['gh', 'release', 'upload', 'era5-cases', f, '--clobber'], capture_output=True, text=True); log[t]['upload'] = r.returncode == 0
            os.makedirs('data/cyclone/wx', exist_ok=True); json.dump(log, open('data/cyclone/wx/hycom_uv_log.json', 'w'), indent=1)
            ok = True; print(t, 'OK', ex, tu, log[t], flush=True)
        except Exception as x:
            log[t] = dict(ok=False, src=ex, t_used=tu, err=repr(x)[:200]); print(t, 'FAIL', ex, tu, repr(x)[:150], flush=True)
log['_done'] = dict(n=sum(1 for k in log if not k.startswith('_') and log[k].get('ok')))
os.makedirs('data/cyclone/wx', exist_ok=True); json.dump(log, open('data/cyclone/wx/hycom_uv_log.json', 'w'), indent=1)
