"""Checks P-1, P-2, P-4 (docs/agents/ops2.md). Needs eccodes, h5py. python test_inputs.py [live_GFSM.npz]"""
import datetime as dt, json, os, sys, tempfile, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, HERE + '/../regional']
import eccodes as E, h5py, ec_start as X, sst as S
D = tempfile.mkdtemp(); run = dt.datetime(2026, 12, 1, 0); ok = {}
def ck(n, c, i=''): ok[n] = bool(c); print('PASS' if c else 'FAIL', n, i, flush=True)
def true(p, l, la, lo):
    LO, LA = np.meshgrid(lo, la); w = np.sin(np.radians(3 * LA)) * np.cos(np.radians(2 * LO)); t = 300 * (max(l, 1) / 1000) ** .19
    return {'t': t + 5 * w, 'q': 0.018 * (max(l, 1) / 1000) ** 3 * (1 + .3 * w), 'u': 10 * w + l / 100, 'v': -8 * w, 'gh': 44330 * (1 - (max(l, 1) / 1013.25) ** .19) + 30 * w,
            'sp': 1.0e5 + 800 * w, 'lsm': (LO < 80) * 1.0, 'z': 2000 * (1 + w) * (LO < 80), 'skt': 301 + 3 * w, 'msl': 101000 + 800 * w, 'vsw': .25 + .1 * w + l / 100, 'sot': 298 + w + l}[p]
def msg(p, lt, l, d, bits=16):
    n = int(round(360 / d)); m = int(round(180 / d)) + 1; h = E.codes_grib_new_from_samples('regular_ll_pl_grib2'); la = np.linspace(90, -90, m); lo = 180 + d * np.arange(n)
    for k, v in dict(Ni=n, Nj=m, latitudeOfFirstGridPointInDegrees=90, latitudeOfLastGridPointInDegrees=-90, longitudeOfFirstGridPointInDegrees=180, longitudeOfLastGridPointInDegrees=(180 - d) % 360, iDirectionIncrementInDegrees=d, jDirectionIncrementInDegrees=d, dataDate=20261201, dataTime=0, bitsPerValue=bits).items(): E.codes_set(h, k, v)
    E.codes_set(h, 'level', int(l)); E.codes_set_values(h, true(p, l, la, lo % 360).ravel()); b = E.codes_get_message(h); E.codes_release(h); return b
def files(res, d, drop=()):
    kind = 'oper'; L = [(p, 'pl', l) for p in X.PL for l in X.LEVS] + [(p, 'sfc', 0) for p in X.SFC] + [(p, 'sol', l) for p in X.SOL for l in range(1, 5)]; F = {}
    for q in L:
        if q in drop: continue
        n = X.NAMES[res][0 if res == '0p25' or q[1] != 'pl' else 1].format(ymdh='2026120100', k=kind); F.setdefault(n, [b'', []]); b = msg(q[0], q[1], q[2], d); r = dict(param=q[0], levtype=q[1], step='0', _offset=len(F[n][0]), _length=len(b)); r.update({'levelist': str(q[2])} if q[1] != 'sfc' else {}); F[n][1].append(r); F[n][0] += b
    o = tempfile.mkdtemp(dir=D)
    for n, (b, r) in F.items(): open(f'{o}/{n}.grib2', 'wb').write(b); open(f'{o}/{n}.index', 'w').write('\n'.join(map(json.dumps, r)))
    return o
import r5_link as L
TOL = {'temperature': .05, 'specific_humidity': 1e-5, 'u_component_of_wind': .05, 'v_component_of_wind': .05, 'geopotential': 5.}
for res, d in (('0p25', 0.25), ('0p1', 0.1 if '--full' in sys.argv else 0.5)):
    o = files(res, d); i = X.build(o, run, f'{D}/{res}.npz', res); Z = np.load(f'{D}/{res}.npz'); inv = {v: k for k, v in X.PL.items()}
    e = {v: max(np.abs(Z['f3'][0, a, b] - true(inv[v], l, Z['lats'], Z['lons']) * (X.G if inv[v] == 'gh' else 1)).max() for b, l in enumerate(X.LEVS)) for a, v in enumerate(map(str, Z['v3']))}
    esp = np.abs(Z['f2'][0, 0] - true('sp', 0, Z['lats'], Z['lons'])).max(); ck(f'P-1 {res} fields', all(e[k] <= TOL[k] for k in TOL) and esp <= 5, dict(i, sp=round(float(esp), 3), **{k: float('%.2g' % x) for k, x in e.items()}))
    C = L.hric_columns(f'{D}/{res}.npz', '2026-12-01T00'); H = L.hric_land(f'{D}/{res}.npz', '2026-12-01T00', 0.15); ck(f'P-2 {res} columns + land', all(np.isfinite(C[k]).all() for k in 'Tquv') and C['T'].shape[0] == 60 and H['ts'].shape[0] == 4 and np.isfinite(H['w']).all() and np.isfinite(H['tl']).all() and float(np.abs(H['ts'][2] - H['ts'][1]).mean() - 1) < .1)
b01 = msg('t', 'pl', 850, 0.1); v, la, lo, _ = X.decode(b01, (0., 28., 65., 100.)); ck('P-1 real 0.1 deg grid', v.shape == (281, 351) and np.abs(v - true('t', 850, la, lo)).max() < .05, v.shape)
def refuses(f, word):
    try: f(); return False
    except (ValueError, SystemExit) as x: return word in str(x)
o = files('0p25', 1.0, drop=[('q', 'pl', 925)]); ck('P-1 missing level refused', refuses(lambda: X.build(o, run, D + '/m.npz'), "('q', 925)")); o = files('0p25', 1.0); os.rename(f'{o}/20261201000000-0h-oper-fc.grib2', f'{o}/20261202000000-0h-oper-fc.grib2'); os.rename(f'{o}/20261201000000-0h-oper-fc.index', f'{o}/20261202000000-0h-oper-fc.index')
ck('P-1 wrong date refused', refuses(lambda: X.build(o, dt.datetime(2026, 12, 2), D + '/m.npz'), 'file is for'))
# ---- R4: ECMWF 14 levels + GFS vertical detail
Z = np.load(f'{D}/0p25.npz'); la, lo = Z['lats'], Z['lons']; lp = np.log(np.array(X.GL) / 1000.)[:, None, None]; bend = np.exp(-((lp + .25) / .08) ** 2)
base = np.stack([np.stack([true(p, l, la, lo) * (X.G if p == 'gh' else 1) for l in X.GL]) for p in X.PL]); amp = np.array([2., 1e-3, 4., 3., 0.])[:, None, None, None]; full = base + amp * bend; k14 = [X.GL.index(l) for l in X.LEVS]
np.savez(D + '/e.npz', **{k: (full[None][:, :, k14] if k == 'f3' else Z[k]) for k in Z.files}); gf = full + np.array([.5, 3e-4, 1., -1., 0])[:, None, None, None] * (1 + lp)
X.more_levels(D + '/e.npz', gf, D + '/e2.npz'); e = np.load(D + '/e2.npz'); kg = [X.OL.index(l) for l in X.GL]; k14o = [X.OL.index(l) for l in X.LEVS]; q = np.abs(e['f3'][0][:, kg] - full).max((1, 2, 3)); ck('P-3b R4 exact detail', q[0] <= .02 and q[1] <= 2e-5 and q[2] <= .02 and q[3] <= .02, q[:4]); ck('P-3b R4 given levels untouched', np.abs(e['f3'][0][:4, k14o] - full[:4, k14]).max() < 1e-4); C = L.hric_columns(D + '/e2.npz', '2026-12-01T00'); ck('P-2 filled file runs', np.isfinite(C['T']).all())
o = tempfile.mkdtemp(dir=D); B = b''; I = []; m = {'TMP': 't', 'SPFH': 'q', 'UGRD': 'u', 'VGRD': 'v', 'HGT': 'gh'}
for v in m:
    for l in X.GL: I.append(f'{len(I) + 1}:{len(B)}:d=2026120100:{v}:{l} mb:anl:'); B += msg(m[v], 'pl', l, 1.0)
I.append(f'{len(I) + 1}:{len(B)}:d=2026120100:PRMSL:mean sea level:anl:'); B += msg('msl', 'sfc', 0, 1.0); open(o + '/gfs.t00z.pgrb2.0p25.f000', 'wb').write(B); open(o + '/gfs.t00z.pgrb2.0p25.f000.idx', 'w').write('\n'.join(I)); g3 = X.gfs_columns(o, run); ck('P-1 GFS reader', g3.shape == (5, 28, 29, 36) and np.abs(g3[0, X.GL.index(750)] - true('t', 750, np.arange(28., -1, -1), np.arange(65., 101))).max() < .05)
# ---- SST
def nc(path, day, var='analysed_sst', d=0.05, land=lambda LA, LO: (LO % 360 < 100) & (LA > 0), hot=0.0, mask=True):
    la = np.arange(-90 + d / 2, 90, d); lo = np.arange(-180 + d / 2, 180, d); LO, LA = np.meshgrid(lo, la); t = 285 + 15 * np.cos(np.radians(2 * LA)) + hot; ld = land(LA, LO)
    with h5py.File(path, 'w') as f:
        x = f.create_dataset(var, data=np.where(ld, 32000 if mask else -32768, np.rint((t - 273.15) / .01)).astype(np.int16)[None], compression='gzip'); x.attrs.update(scale_factor=.01, add_offset=273.15, _FillValue=np.int16(-32768)); x.attrs['units'] = 'kelvin'
        f['lat'] = la; f['lon'] = lo; f['time'] = np.array([(day - dt.datetime(1981, 1, 1)).total_seconds()]); f['time'].attrs['units'] = 'seconds since 1981-01-01 00:00:00'
        if mask: f.create_dataset('mask', data=np.where(ld, 2, 1).astype(np.int8)[None], compression='gzip')
nc(D + '/o.nc', dt.datetime(2026, 11, 30, 12)); r = S.make(run, D + '/s.npz', dict(OSTIA=D + '/o.nc')); Z = np.load(D + '/s.npz'); LO, LA = np.meshgrid(Z['lon'], Z['lat']); sea = np.isfinite(Z['sst']); t = 285 + 15 * np.cos(np.radians(2 * LA)); far = sea & (np.abs(LA) < 89)
ck('P-4 values', np.abs(Z['sst'] - t)[far].max() <= .01 and Z['sst'][sea].max() < 301 and not sea[(LO > 2) & (LO < 98) & (LA > 2)].any(), (r, float(np.abs(Z['sst'] - t)[far].max())))
nc(D + '/old.nc', dt.datetime(2026, 11, 20)); nc(D + '/few.nc', dt.datetime(2026, 11, 30), land=lambda A, B: A > -30); nc(D + '/hot.nc', dt.datetime(2026, 11, 30), hot=30)
ck('P-4 refusals', all(refuses(lambda p=p: S.make(run, D + '/z.npz', dict(OSTIA=D + p)), w) for p, w in (('/old.nc', 'days'), ('/few.nc', 'only'), ('/hot.nc', 'range'))))
nc(D + '/oi.nc', dt.datetime(2026, 11, 29, 12), 'sst', .25, mask=False); r = S.make(run, D + '/s2.npz', dict(OSTIA=D + '/old.nc', OISST=D + '/oi.nc')); Z = np.load(D + '/s2.npz'); far = np.isfinite(Z['sst']) & (np.abs(LA) < 89) & ((LO > 101) & (LO < 359) | (LA < -1))
ck('P-4 fallback OISST', r['source'] == 'OISST' and str(Z['source']) == 'OISST' and np.abs(Z['sst'] - t)[far].max() <= .02, float(np.abs(Z['sst'] - t)[far].max()))
g = [a for a in sys.argv[1:] if a.endswith('.npz')]
if g:
    d0 = dt.datetime.strptime(str(np.load(g[0])['times'][0]), '%Y-%m-%dT%H'); r = S.make(d0, D + '/s3.npz', dict(GFS=g[0])); Z = np.load(D + '/s3.npz'); b = (LA > 8) & (LA < 14) & (LO > 83) & (LO < 90); ck('P-4 real GFS file', r['source'] == 'GFS' and 298 < np.nanmean(Z['sst'][b]) < 305, round(float(np.nanmean(Z['sst'][b])), 2))
print(sum(ok.values()), 'of', len(ok)); import shutil; shutil.rmtree(D); sys.exit(0 if all(ok.values()) else 1)
