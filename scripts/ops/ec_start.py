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


# ------------------------------------------------------------------ missing levels (docs/agents/ops2.md sections 2-4)
GL = [10, 15, 20, 30, 40, 50, 70, 100, 150, 200, 250, 300, 350, 400, 450, 500, 550, 600, 650, 700, 750, 800, 850, 900, 925, 950, 975, 1000]
GV = {'TMP': 'temperature', 'SPFH': 'specific_humidity', 'UGRD': 'u_component_of_wind', 'VGRD': 'v_component_of_wind', 'HGT': 'geopotential'}
RD = 287.04
OL = sorted(GL + [125, 175, 225, 775, 825, 875])                      # written levels: also the bends between the 50 hPa steps (cubic), since hric_columns itself draws straight lines


def gfs_columns(src, run, box=(0.0, 28.0, 65.0, 100.0)):
    """GFS analysis (gfs.tHHz.pgrb2.0p25.f000 + .idx in SRC) on GL levels: f3 [var as PL, lev, lat, lon]"""
    n = f'gfs.t{run:%H}z.pgrb2.0p25.f000'; R = [q.split(':') for q in read(src, n + '.idx').decode().splitlines() if q.strip()]; F = {}
    for i, q in enumerate(R):
        if q[3] not in GV or not q[4].endswith(' mb'): continue
        try: l = float(q[4][:-3])
        except ValueError: continue
        if l not in GL or (q[3], int(l)) in F: continue
        if q[2] != f'd={run:%Y%m%d%H}': raise ValueError(f'GFS file is for {q[2]}')
        nxt = next((int(z[1]) for z in R[i + 1:] if int(z[1]) > int(q[1])), None)
        if nxt is None: continue                                          # last message: end unknown from the index alone (never one of ours)
        F[(q[3], int(l))], la, lo, _ = decode(read(src, n, (int(q[1]), nxt - 1)), box)
    miss = [(v, l) for v in GV for l in GL if (v, l) not in F]
    if miss: raise ValueError(f'GFS start incomplete, missing {miss[:8]}')
    return np.stack([np.stack([F[(v, l)] * (G if v == 'HGT' else 1.0) for l in GL]) for v in GV])


def lin(x, levs, out):
    """straight lines in ln p; x [.., levs, lat, lon] with levs on axis 1"""
    a = np.log(np.asarray(levs, float)); b = np.log(np.asarray(out, float)); i = np.clip(np.searchsorted(a, b, 'right'), 1, len(a) - 1); w = ((b - a[i - 1]) / (a[i] - a[i - 1]))[None, :, None, None]
    return (1 - w) * x[:, i - 1] + w * x[:, i]


def bend(o, z, levs, out):
    """bend T (parabola between two given levels) so that each layer's thickness equals the analysed geopotential difference
    (hypsometric: dz = Rd Tv dlnp). o [T q ..., out, lat, lon] is changed in place; z [levs, lat, lon] m2 s-2."""
    b = np.log(np.asarray(out, float)); k = [list(out).index(l) for l in levs]; tv = o[0] * (1 + 0.608 * o[1])
    for m, (i, j) in enumerate(zip(k[:-1], k[1:])):
        if j == i + 1: continue
        s = slice(i, j + 1); d = (z[m] - z[m + 1]) - RD * np.trapezoid(tv[s], b[s], axis=0); y = (b[s] - b[i]) / (b[j] - b[i]); h = 4 * y * (1 - y)
        o[0, s] += h[:, None, None] * np.clip(d / (RD * np.trapezoid(h, b[s])), -3, 3)[None] / (1 + 0.608 * o[1, s])
    return o


def cubic(x, levs, out):
    from scipy.interpolate import PchipInterpolator
    o = PchipInterpolator(np.log(np.asarray(levs, float)), x, axis=1)(np.log(np.asarray(out, float))); o[:, [list(out).index(l) for l in levs]] = x; o[1] = np.maximum(o[1], 0); return o


def more_levels(npz, gfs=None, out=None):
    """rewrite a start file with the levels ECMWF does not offer. gfs = gfs_columns() on the same grid -> its vertical detail is added (R4);
    without it: R2 (temperature improves, wind and humidity detail stays missing)."""
    Z = np.load(npz); levs = list(map(int, Z['levs'])); x = Z['f3'][0].astype(np.float64)
    if gfs is None: f = bend(cubic(x, levs, OL), x[4], levs, OL)
    else:
        if gfs.shape[2:] != x.shape[2:]: raise ValueError('GFS and ECMWF grids differ')
        g = np.asarray(gfs, np.float64); f = lin(x, levs, GL) + g - lin(g[:, [GL.index(l) for l in levs]], levs, GL); f[1] = np.maximum(f[1], 0)      # straight lines both times: exact for any difference that is straight
        f = cubic(f, GL, OL)
    np.savez_compressed(out or npz, **{k: Z[k] for k in Z.files if k not in ('f3', 'levs', 'source')}, f3=f[None].astype(np.float32), levs=np.array(OL), source=str(Z['source']) + (' + GFS vertical detail' if gfs is not None else ' + filled levels'))

if __name__ == '__main__':
    P = argparse.ArgumentParser(); P.add_argument('src'); P.add_argument('run'); P.add_argument('out'); P.add_argument('--res', default='0p25', choices=list(NAMES)); P.add_argument('--gfs', help='folder or https base with the GFS f000 file: adds its vertical detail (0.25 deg only)'); a = P.parse_args(); r = dt.datetime.strptime(a.run, '%Y%m%d%H')
    print(json.dumps(build(a.src, r, a.out, a.res)))
    if a.gfs: more_levels(a.out, gfs_columns(a.gfs, r) if a.res == '0p25' else sys.exit('GFS detail needs the 0.25 deg grid'))
