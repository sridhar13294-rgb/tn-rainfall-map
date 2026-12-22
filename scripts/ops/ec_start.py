"""9 km start columns from ECMWF open data, in the hric_fields.npz layout (used by r5_link.hric_columns / hric_land unchanged).
  python ec_start.py SRC RUN(YYYYMMDDHH) OUT_NPZ [--res 0p25|0p1]      SRC = folder or https base holding the step-0 files
File names as in the open-data store: 0.25 deg one file, 0.1 deg (from 20 Oct 2026) split into -sfc and -pl. The exact 0.1 deg name
is to be confirmed on the first live day (their server path says 0p10, their Python tool 0p1): NAMES holds it in one place.
Offered at step 0: T, q, u, v on 14 levels (1000 .. 10 hPa), 4 soil layers. No level is invented: a missing field stops the start."""
import argparse, datetime as dt, json, os, sys, urllib.request
import numpy as np
LEVS = [10, 50, 100, 150, 200, 250, 300, 400, 500, 600, 700, 850, 925, 1000]
PL = {'t': 'temperature', 'q': 'specific_humidity', 'u': 'u_component_of_wind', 'v': 'v_component_of_wind', 'gh': 'geopotential'}
SFC = {'sp': 'surface_pressure', 'lsm': 'land_sea_mask', 'z': 'geopotential_at_surface', 'skt': 'skin_temperature', 'msl': 'mean_sea_level_pressure'}
SOL = {'vsw': 'volumetric_soil_water_layer_', 'sot': 'soil_temperature_level_'}
NAMES = {'0p25': ['{ymdh}0000-0h-{k}-fc'], '0p1': ['{ymdh}0000-0h-{k}-fc-sfc', '{ymdh}0000-0h-{k}-fc-pl']}
G = 9.80665


def read(src, name, rng=None):
    if src.startswith('http'):
        r = urllib.request.Request(f'{src}/{name}', headers={'Range': f'bytes={rng[0]}-{rng[1]}'} if rng else {})
        with urllib.request.urlopen(r, timeout=90) as f: b = f.read()
        if rng and len(b) != rng[1] - rng[0] + 1: raise IOError(f'{name}: server ignored the byte range')
        return b
    with open(os.path.join(src, name), 'rb') as f:
        if rng: f.seek(rng[0]); return f.read(rng[1] - rng[0] + 1)
        return f.read()


def want(r):
    """index record -> key ('t', 850) / ('sp', 0) / ('vsw', 1) or None"""
    p, lt, lev = r.get('param'), r.get('levtype'), int(r.get('levelist', 0) or 0)
    if str(r.get('step', '0')) != '0': return None
    if lt == 'pl' and p in PL and lev in LEVS: return (p, lev)
    if lt == 'sfc' and p in SFC: return (p, 0)
    if lt == 'sol' and p in SOL and 1 <= lev <= 4: return (p, lev)
    return None


def decode(b, box):
    """GRIB message -> (field [lat N->S, lon], lats, lons) inside box = (la0, la1, lo0, lo1); any scan start, longitudes -180..180 or 0..360"""
    import eccodes as E
    h = E.codes_new_from_message(b)
    try:
        ni, nj = E.codes_get(h, 'Ni'), E.codes_get(h, 'Nj'); E.codes_set(h, 'missingValue', 1e20); v = E.codes_get_values(h)
        if E.codes_get(h, 'gridType') != 'regular_ll' or E.codes_get(h, 'iScansNegatively') or E.codes_get(h, 'jPointsAreConsecutive'): raise ValueError('grid not handled')
        f = [E.codes_get(h, k) for k in ('latitudeOfFirstGridPointInDegrees', 'latitudeOfLastGridPointInDegrees', 'longitudeOfFirstGridPointInDegrees', 'iDirectionIncrementInDegrees')]
        info = (E.codes_get(h, 'dataDate') * 100 + E.codes_get(h, 'dataTime') // 100, E.codes_get(h, 'level'))
    finally: E.codes_release(h)
    v = np.where(np.abs(v) > 9e19, np.nan, v).reshape(nj, ni); la = np.linspace(f[0], f[1], nj); lo = (f[2] + f[3] * np.arange(ni)) % 360
    if la[0] < la[-1]: v, la = v[::-1], la[::-1]
    o = np.argsort(lo); lo, v = lo[o], v[:, o]; e = 1e-6; i = (la >= box[0] - e) & (la <= box[1] + e); j = (lo >= box[2] - e) & (lo <= box[3] + e)
    return v[np.ix_(i, j)].astype(np.float32), la[i], lo[j], info


def build(src, run, out, res='0p25', box=(0.0, 28.0, 65.0, 100.0)):
    kind = 'oper' if run.hour in (0, 12) else 'scda'; F = {}; grid = None
    for n in NAMES[res]:
        n = n.format(ymdh=f'{run:%Y%m%d%H}', k=kind)
        for l in read(src, n + '.index').decode().splitlines():
            if not l.strip(): continue
            r = json.loads(l); k = want(r)
            if k is None or k in F: continue
            v, la, lo, info = decode(read(src, n + '.grib2', (r['_offset'], r['_offset'] + r['_length'] - 1)), box)
            if info[0] != int(f'{run:%Y%m%d%H}'): raise ValueError(f'{k}: file is for {info[0]}, not {run:%Y%m%d%H}')
            if k[0] in PL and info[1] != k[1]: raise ValueError(f'{k}: index and message disagree on the level')
            if grid is None: grid = (la, lo)
            elif len(la) != len(grid[0]) or len(lo) != len(grid[1]): raise ValueError(f'{k}: other grid')
            F[k] = v
    need = [(p, l) for p in PL for l in LEVS] + [(p, 0) for p in SFC] + [(p, l) for p in SOL for l in (1, 2, 3, 4)]
    miss = [k for k in need if k not in F]
    if miss: raise ValueError(f'ECMWF start incomplete, missing {miss[:8]}{" ..." if len(miss) > 8 else ""}')
    bad = [k for k in need if not np.isfinite(F[k]).all() and k[0] not in SOL]
    if bad: raise ValueError(f'missing values in {bad[:8]}')
    f3 = np.stack([np.stack([F[(p, l)] * (G if p == 'gh' else 1.0) for l in LEVS]) for p in PL]); land = F[('lsm', 0)] > 0.5
    V2 = [SFC[p] for p in SFC] + [SOL[p] + str(l) for p in SOL for l in (1, 2, 3, 4)] + ['sea_surface_temperature']
    f2 = np.stack([F[(p, 0)] for p in SFC] + [np.nan_to_num(F[(p, l)], nan=0.0) for p in SOL for l in (1, 2, 3, 4)] + [np.where(land, np.nan, F[('skt', 0)])])   # sea: skin temperature, NOT the run's SST (that comes from sst.py)
    np.savez_compressed(out, f3=f3[None].astype(np.float32), f2=f2[None].astype(np.float32), times=np.array([f'{run:%Y-%m-%dT%H}']), lats=grid[0], lons=grid[1], v3=np.array(list(PL.values())), v2=np.array(V2), levs=np.array(LEVS), source=f'ECMWF open data {res}')
    return dict(levels=len(LEVS), grid=[len(grid[0]), len(grid[1])], res=res)


if __name__ == '__main__':
    P = argparse.ArgumentParser(); P.add_argument('src'); P.add_argument('run'); P.add_argument('out'); P.add_argument('--res', default='0p25', choices=list(NAMES)); a = P.parse_args()
    print(json.dumps(build(a.src, dt.datetime.strptime(a.run, '%Y%m%d%H'), a.out, a.res)))
