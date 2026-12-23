"""Finer start library for BOTH models (docs/agents/startlib.md, 23 Dec 2026). Each start time is read once from ERA5 (ARCO, 0.25 deg, 37 levels)
and written as separate files, so that a job downloads only its own start and a stopped build can go on where it ended:
  startg_<YYYYMMDDHH>.npz    80 km start, key layout of libm_*_fields.npz: T, q, u, v at 0.5 deg global on the 29 levels 50-1000 hPa (every second
                             0.25 deg point, no averaging); surface pressure, terrain and land mask as 0.75 deg means at the same points;
                             SST and land state nearest point. r5_ls.py global <this file> ... reads it unchanged.
  startr_<YYYYMMDDHH>.npz    key layout of hric_fields.npz (65-100E, 0-28N, 0.25 deg, 37 levels) for R5_HRIC (9 km start) and R5_GANA (80 km start)
  startsst_<YYYYMMDDHH>.npz  0.25 deg SST filled over land, key s<YYYYMMDDHH> as in sst_hr_*.npz
Numbers are rounded to 13 significant bits (T 0.02 K, wind 0.004 m/s at 50 m/s) so that they compress; q and pressure keep 14 / 18 bits.
env: START_TIMES comma list, or START_SET names of data/cyclone/start_sets.json joined by '+'; START_OUT (default /tmp/cyc_out);
START_KINDS = r,g,s (default all; 'r' = only the 0.25 deg box, no 0.5 deg global file); START_UPLOAD=1 uploads each file to the release and skips starts already there; START_FAKE=1 = analytic fields, no network (dry run)."""
import os, sys, json, subprocess, time, datetime as dt, concurrent.futures as cf, numpy as np
from scipy.ndimage import uniform_filter
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'); REL = 'era5-cases'
ARCO = 'gs://gcp-public-data-arco-era5/ar/full_37-1h-0p25deg-chunk-1.zarr-v3'
V3 = ['temperature', 'specific_humidity', 'u_component_of_wind', 'v_component_of_wind', 'geopotential']; G3 = V3[:4]
LAND = ['volumetric_soil_water_layer_1', 'soil_temperature_level_1', 'skin_temperature', 'snow_depth', 'soil_temperature_level_2', 'soil_temperature_level_3', 'soil_temperature_level_4']
G2 = ['surface_pressure', 'sea_surface_temperature', 'land_sea_mask', 'geopotential_at_surface'] + LAND          # order of cyc_libm.py V2
R2 = ['surface_pressure', 'sea_surface_temperature', 'land_sea_mask', 'geopotential_at_surface', 'volumetric_soil_water_layer_1', 'volumetric_soil_water_layer_2',
      'volumetric_soil_water_layer_3', 'volumetric_soil_water_layer_4', 'soil_temperature_level_1', 'soil_temperature_level_2', 'soil_temperature_level_3',
      'soil_temperature_level_4', 'skin_temperature', 'mean_sea_level_pressure', 'forecast_surface_roughness']             # order of hric_era5.py
MEAN = ('surface_pressure', 'land_sea_mask', 'geopotential_at_surface'); BITS = dict(specific_humidity=14, surface_pressure=18, mean_sea_level_pressure=18, geopotential=18, geopotential_at_surface=18)
BOX = (0.0, 28.0, 65.0, 100.0); OUT = os.environ.get('START_OUT', '/tmp/cyc_out'); FAKE = os.environ.get('START_FAKE') == '1'; UP = os.environ.get('START_UPLOAD') == '1'
KIND = [dict(r='startr', g='startg', s='startsst')[k] for k in os.environ.get('START_KINDS', 'r,g,s').split(',')]


def bits(a, n):
    """float32 rounded to n mantissa bits (relative error <= 2^-(n+1)); NaN kept"""
    a = np.asarray(a, np.float32); i = a.view(np.int32); k = 23 - n; r = ((i + (1 << (k - 1))) >> k) << k; return np.where(np.isfinite(a), r.astype(np.int32).view(np.float32), a)


def fill_nan(x, iters=800):
    """sea-over-land fill, same rule as cyc_sst_hr.fill_nan_grid (mean of the finite 8 neighbours, periodic in longitude)"""
    x = np.array(x, float); K = [(i, j) for i in (-1, 0, 1) for j in (-1, 0, 1) if i or j]
    for _ in range(iters):
        bad = ~np.isfinite(x)
        if not bad.any(): break
        v = np.pad(np.where(bad, 0.0, x), ((1, 1), (0, 0))); w = np.pad((~bad).astype(float), ((1, 1), (0, 0))); n = x.shape[0]
        sv = sum(np.roll(v, j, 1)[1 + i:n + 1 + i] for i, j in K); sw = sum(np.roll(w, j, 1)[1 + i:n + 1 + i] for i, j in K); x = np.where(bad & (sw > 0), sv / np.maximum(sw, 1e-9), x)
    return x


class Arco:
    def __init__(s):
        import xarray as xr
        s.A = xr.open_zarr(ARCO, storage_options={'token': 'anon'}, chunks=None); s.lat, s.lon, s.lev = s.A.latitude.values.astype(float), s.A.longitude.values.astype(float), s.A.level.values.astype(int)
    def get(s, v, T):
        for k in range(4):
            try:
                x = s.A[v]; x = x.sel(time=np.datetime64(T)) if 'time' in x.dims else x
                return x.transpose(*((['level'] if 'level' in x.dims else []) + ['latitude', 'longitude'])).values.astype(np.float32)
            except KeyError: raise
            except Exception:
                if k == 3: raise
                time.sleep(20 * (k + 1))


class Fake:
    """analytic atmosphere for the dry run: T, q, u, v linear in ln p and smooth in space"""
    lat, lon = np.arange(90, -90.01, -.25, dtype=np.float32), np.arange(0, 360, .25, dtype=np.float32); lev = np.array([1, 2, 3, 5, 7, 10, 20, 30, 50, 70, 100, 125, 150, 175, 200, 225, 250, 300, 350, 400, 450, 500, 550, 600, 650, 700, 750, 775, 800, 825, 850, 875, 900, 925, 950, 975, 1000])
    def get(s, v, T):
        a = np.sin(np.radians(3 * s.lon))[None] * np.cos(np.radians(s.lat))[:, None]; x = np.log(s.lev / 1000.0).astype(np.float32)[:, None, None]
        if v in V3: return {V3[0]: 290 + 25 * x + 3 * a, V3[1]: 0.018 * np.exp(3 * x) * (1 + .1 * a), V3[2]: 10 * a - 4 * x, V3[3]: -8 * a + 2 * x, V3[4]: -8e4 * x + 50 * a}[v].astype(np.float32)
        sea = (s.lon[None] > 80) & (s.lon[None] < 95) & (s.lat[:, None] > -40) & (s.lat[:, None] < 20)
        return np.asarray({'surface_pressure': 1e5 + 300 * a, 'mean_sea_level_pressure': 1.01e5 + 300 * a, 'sea_surface_temperature': np.where(sea, 301 + a, np.nan), 'land_sea_mask': (~sea).astype(float), 'geopotential_at_surface': np.where(sea, 0, 500 + 300 * a)}.get(v, np.where(v.startswith('vol'), .25, 295.) + 0 * a), np.float32)


def have():
    if not UP: return set()
    r = subprocess.run(['gh', 'release', 'view', REL, '--json', 'assets', '--jq', '.assets[].name'], capture_output=True, text=True); return set(r.stdout.split())


def put(fn):
    if UP:
        for k in range(3):
            if subprocess.run(['gh', 'release', 'upload', REL, fn, '--clobber'], capture_output=True).returncode == 0: os.remove(fn); return True
            time.sleep(15)
    return not UP


def one(S, t):
    T = dt.datetime.strptime(t, '%Y-%m-%dT%H'); tag = T.strftime('%Y%m%d%H'); t0 = time.time(); la, lo = S.lat, S.lon; miss = []
    kg = np.where(S.lev >= 50)[0]; il = np.where((la >= BOX[0]) & (la <= BOX[1]))[0]; io = np.where((lo >= BOX[2]) & (lo <= BOX[3]))[0]; box = np.ix_(il, io)
    def lev3(v):
        x = S.get(v, T); assert np.isfinite(x).all(), v + ' has gaps'
        n = BITS.get(v, 13); return v, (bits(x[kg][:, ::2, ::2], n) if v in G3 and 'startg' in KIND else None), bits(x[:, il][:, :, io], n)
    with cf.ThreadPoolExecutor(int(os.environ.get('START_PAR', 3))) as ex: R = {v: (g, r) for v, g, r in ex.map(lev3, V3)}
    def lev2(v):
        try: return v, S.get(v, T)
        except Exception as e: miss.append(f'{v}: {e!r}'[:120]); return v, None
    with cf.ThreadPoolExecutor(int(os.environ.get('START_PAR', 3))) as ex: D = dict(ex.map(lev2, sorted(set(G2 + R2))))
    must = [v for v in ('surface_pressure', 'sea_surface_temperature', 'land_sea_mask', 'geopotential_at_surface', 'mean_sea_level_pressure') if D[v] is None]; assert not must, must
    nan = np.full((len(la), len(lo)), np.nan, np.float32); g2 = lambda v: bits((uniform_filter(D[v], 3, mode=('nearest', 'wrap')) if v in MEAN else (nan if D[v] is None else D[v]))[::2, ::2], BITS.get(v, 13))
    out = []
    def save(kind, **k): fn = f'{OUT}/{kind}_{tag}.npz'; np.savez_compressed(fn, times=np.array([t]), **k); out.append((os.path.basename(fn), round(os.path.getsize(fn) / 1e6, 1))); assert put(fn), 'upload failed ' + fn
    o = np.argsort(la[::2]); fix = lambda a: a[..., o, :]                                         # south to north, as the old library
    if 'startr' in KIND: save('startr', f3=np.stack([R[v][1] for v in V3])[None], f2=np.stack([bits((nan if D[v] is None else D[v])[box], BITS.get(v, 13)) for v in R2])[None], lats=la[il], lons=lo[io], v3=np.array(V3), v2=np.array(R2), levs=S.lev)
    if 'startg' in KIND: save('startg', f3=np.stack([fix(R[v][0]) for v in G3])[None], f2=np.stack([fix(g2(v)) for v in G2])[None], lats=la[::2][o], lons=lo[::2], v3=np.array(G3), v2=np.array(G2), levs=S.lev[kg].astype(int))
    if 'startsst' in KIND: save('startsst', **{'s' + tag: bits(fill_nan(D['sea_surface_temperature']), 15)}, lat=la.astype(np.float32), lon=lo.astype(np.float32))
    return dict(start=t, ok=True, files=out, missing=miss, sec=round(time.time() - t0))


def main():
    J = json.load(open(ROOT + '/data/cyclone/start_sets.json')); T = os.environ['START_TIMES'].split(',') if os.environ.get('START_TIMES') else sorted({t for n in os.environ['START_SET'].split('+') for t in J[n]})
    os.makedirs(OUT, exist_ok=True); H = have(); S = Fake() if FAKE else Arco(); log = []
    for t in T:
        tag = t.replace('-', '').replace('T', ''); need = [f'{k}_{tag}.npz' for k in KIND]
        if all(n in H for n in need): log.append(dict(start=t, ok=True, already=True))
        else:
            try: log.append(one(S, t))
            except Exception as e: log.append(dict(start=t, ok=False, err=repr(e)[:300]))
        print(json.dumps(log[-1]), flush=True); json.dump(log, open((OUT if FAKE else ROOT + '/data/cyclone') + '/startlib_log.json', 'w'), indent=1)
    print('starts ok', sum(x['ok'] for x in log), 'of', len(T), flush=True)


if __name__ == '__main__': main()
