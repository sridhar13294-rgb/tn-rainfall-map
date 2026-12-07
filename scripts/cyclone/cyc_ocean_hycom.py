"""Stage 2, S2-1 (6 Dec): analysed ocean START for past dates from HYCOM (open NCSS, no account), in the format of ocean_clim.npz
(T, S [1, depth, lat, lon] deg C / psu on the 1.5-degree grid LATS x LONS and the standard depths 0-325 m) plus 'box' = (lat_s, lat_n,
lon_w, lon_e) of the analysed area (outside it the arrays are NaN; the model keeps the WOA climatology there: mm2 option ocean_ana).
List of starts: data/cyclone/ocean_starts.json [{"name":..., "time":"YYYY-MM-DDTHH"}]. GitHub 'ocean ana' -> release asset
era5-cases/ocean_ana_<name>_<YYYYMMDDHH>.npz (+ data/cyclone/wx/ocean_ana_log.json)."""
import json, os, io, time, datetime as dt, urllib.request, subprocess
import numpy as np, xarray as xr
LATS = np.arange(-40.5, 40.51, 1.5); LONS = np.arange(30.0, 150.01, 1.5)
DEPTHS = np.array(list(range(0, 101, 5)) + list(range(125, 326, 25)), float)
BOX = (-15.0, 31.5, 40.5, 109.5)                                   # north Indian Ocean (lat_s, lat_n, lon_w, lon_e)
EXP = [('GLBy0.08/expt_93.0', '2018-12-04', '2024-09-05'), ('GLBv0.08/expt_93.0', '2018-01-01', '2020-02-19'),
       ('GLBv0.08/expt_92.9', '2017-06-01', '2018-01-01'), ('GLBv0.08/expt_92.8', '2017-02-01', '2017-06-01'),
       ('GLBv0.08/expt_57.7', '2017-01-01', '2017-02-01'), ('GLBv0.08/expt_57.2', '2016-05-01', '2017-01-01'),
       ('GLBv0.08/expt_56.3', '2014-07-01', '2016-05-01'), ('ESPC-D-V02/t3z', '2024-08-10', '2030-01-01')]
def _get(u):
    for k in range(3):
        try: return xr.open_dataset(io.BytesIO(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'megam'}), timeout=900).read()))
        except Exception as x:
            err = x; print(' retry', k, repr(x)[:120], flush=True); time.sleep(60 * (k + 1))
    raise err
def fetch(ex, t):
    s, n, w, e = BOX
    if ex.startswith('ESPC-D-V02'):                                # 6 Dec: ESPC-D (HYCOM after Aug 2024) keeps T and S in separate yearly datasets
        q = f'?north={n + 1}&west={w - 1}&east={e + 1}&south={s - 1}&disableProjSubset=on&horizStride=6&time={t}:00:00Z&vertCoord=&accept=netcdf'   # stride 6: the full box at stride 3 gives HTTP 500 (7 Dec probe)
        dT = _get(f'https://ncss.hycom.org/thredds/ncss/grid/ESPC-D-V02/t3z/{t[:4]}{q}&var=water_temp')
        dS = _get(f'https://ncss.hycom.org/thredds/ncss/grid/ESPC-D-V02/s3z/{t[:4]}{q}&var=salinity')
        return xr.merge([dT[['water_temp']], dS[['salinity']]], compat='override', join='override')
    u = (f'https://ncss.hycom.org/thredds/ncss/{ex}?var=water_temp&var=salinity&north={n + 1}&west={w - 1}&east={e + 1}&south={s - 1}'
         f'&disableProjSubset=on&horizStride=3&time={t}:00:00Z&vertCoord=&accept=netcdf')
    for k in range(3):
        try: return xr.open_dataset(io.BytesIO(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'megam'}), timeout=900).read()))
        except Exception as x:
            err = x; print(' retry', k, repr(x)[:120], flush=True); time.sleep(60 * (k + 1))
    raise err
def regrid(d):
    T = d['water_temp'].squeeze().values.astype(float); S = d['salinity'].squeeze().values.astype(float)
    dep = d['depth'].values.astype(float); la = d['lat'].values.astype(float); lo = d['lon'].values.astype(float) % 360
    # vertical: linear onto DEPTHS (NaN below the floor stays NaN)
    def vz(A):
        out = np.full((len(DEPTHS),) + A.shape[1:], np.nan)
        for i, z in enumerate(DEPTHS):
            k = np.searchsorted(dep, z)
            if k == 0: out[i] = A[0]
            elif k < len(dep): w = (z - dep[k - 1]) / (dep[k] - dep[k - 1]); out[i] = (1 - w) * A[k - 1] + w * A[k]
        return out
    T, S = vz(T), vz(S)
    # horizontal: mean of the HYCOM points inside each 1.5-degree cell (cell centred on LATS x LONS)
    OT = np.full((len(DEPTHS), len(LATS), len(LONS)), np.nan); OS = OT.copy()
    iy = np.round((la - LATS[0]) / 1.5).astype(int); ix = np.round((lo - LONS[0]) / 1.5).astype(int)
    for j in np.unique(iy):
        if not 0 <= j < len(LATS): continue
        for i in np.unique(ix):
            if not 0 <= i < len(LONS): continue
            a = T[:, iy == j][:, :, ix == i].reshape(len(DEPTHS), -1); b = S[:, iy == j][:, :, ix == i].reshape(len(DEPTHS), -1)
            with np.errstate(all='ignore'): OT[:, j, i] = np.nanmean(a, 1); OS[:, j, i] = np.nanmean(b, 1)
    inbox = (LATS[:, None] >= BOX[0]) & (LATS[:, None] <= BOX[1]) & (LONS[None, :] >= BOX[2]) & (LONS[None, :] <= BOX[3])
    OT[:, ~inbox] = np.nan; OS[:, ~inbox] = np.nan
    return OT, OS
log = {}
for c in json.load(open('data/cyclone/ocean_starts.json')):
    t = c['time']; tag = f"ocean_ana_{c['name'].lower()}_{t.replace('-', '').replace('T', '')[:10]}.npz"; t0 = time.time(); ok = False
    # 8 Dec 03:45 IST: some GLBy expt_93.0 times give HTTP 500 on every try (server-side gaps); try the nearest
    # 3-hourly times up to +-12 h and log the time actually used (registered in docs/rootcause.md before the result)
    tries = [(ex, (dt.datetime.strptime(t, '%Y-%m-%dT%H') + dt.timedelta(hours=h)).strftime('%Y-%m-%dT%H'))
             for h in (0, 3, -3, 6, -6, 12, -12) for ex, a, b in EXP if a <= t[:10] < b]
    for ex, tu in tries:
        if ok: break
        try:
            d = fetch(ex, tu); OT, OS = regrid(d)
            np.savez_compressed('/tmp/' + tag, T=OT[None].astype(np.float32), S=OS[None].astype(np.float32), depth=DEPTHS, lat=LATS, lon=LONS,
                                box=np.array(BOX), time=np.array([t]), source=np.array([f'HYCOM {ex}']))
            r = subprocess.run(['gh', 'release', 'upload', 'era5-cases', '/tmp/' + tag, '--clobber'], capture_output=True, text=True)
            sea = np.isfinite(OT[0]); log[c['name'] + '|' + t] = dict(ok=True, src=ex, s=round(time.time() - t0), cells=int(sea.sum()),
                sst_mean=round(float(np.nanmean(OT[0])), 2), t100_mean=round(float(np.nanmean(OT[list(DEPTHS).index(100.0)])), 2), upload=r.returncode == 0, file=tag, t_used=tu)
            ok = True; print(c['name'], t, 'OK', ex, tu, flush=True)
        except Exception as x:
            log[c['name'] + '|' + t] = dict(ok=False, src=ex, err=repr(x)[:200], t_used=tu); print(c['name'], t, 'FAIL', ex, tu, repr(x)[:150], flush=True)
    if not ok and c['name'] + '|' + t not in log: log[c['name'] + '|' + t] = dict(ok=False, err='no HYCOM experiment covers this date')
os.makedirs('data/cyclone/wx', exist_ok=True); json.dump(log, open('data/cyclone/wx/ocean_ana_log.json', 'w'), indent=1)
