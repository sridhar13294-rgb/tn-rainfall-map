"""Start sea temperature for the live run -> npz (sst K [lat, lon] 0.25 deg global, lat, lon, source, date), the mm2 'sst_hr' layout.
Order: OSTIA (0.05 deg, Copernicus Marine, credit line needed) -> NOAA OISST (0.25 deg) -> GFS surface temperature (coarse, last resort).
  python sst.py RUN(YYYYMMDDHH) OUT_NPZ [--ostia FILE.nc] [--oisst FILE.nc] [--gfs live_GFSM.npz]
OSTIA is a FOUNDATION temperature (free of the day's sun warming). Files are GHRSST L4: analysed_sst K = packed * scale + offset, mask bit 0 = water, bit 1 = land, bit 3 = ice."""
import argparse, datetime as dt, json, os
import numpy as np
LAT = np.arange(-90, 90.01, 0.25); LON = np.arange(0, 360, 0.25)
MAX_AGE_D = 3; MIN_SEA = 0.60                                             # refuse an older map / one with too few of the ~0.66-0.71 sea points


def _nc(path, var):
    import h5py
    with h5py.File(path, 'r') as f:
        x = f[var]; at = dict(x.attrs); v = np.asarray(x[()]); g = lambda k, d: float(np.ravel(at[k])[0]) if k in at else d
        fill = at.get('_FillValue'); bad = (v == np.ravel(fill)[0]) if fill is not None else np.zeros(v.shape, bool)
        y = np.where(bad, np.nan, v.astype(np.float64) * g('scale_factor', 1.0) + g('add_offset', 0.0)); u = at.get('units', b''); u = u.decode() if isinstance(u, bytes) else str(np.ravel(u)[0] if np.ndim(u) else u)
        nm = lambda *a: next(np.asarray(f[n][()], float) for n in a if n in f)
        la, lo = nm('lat', 'latitude'), nm('lon', 'longitude'); t = f['time']; tu = t.attrs['units']; tu = tu.decode() if isinstance(tu, bytes) else str(tu)
        w, ref = tu.split(' since '); ref = dt.datetime.fromisoformat(ref.strip().replace('T', ' ')[:19].strip()); day = ref + dt.timedelta(**{w.strip(): float(np.ravel(t[()])[0])})
        mask = np.asarray(f['mask'][()]) if 'mask' in f else None
    return np.squeeze(y), la, lo, day, u, (np.squeeze(mask) if mask is not None else None)


def to_quarter(y, la, lo):
    """mean of the valid (sea) fine cells in each 0.25 deg box; a cell centred exactly on a box edge counts half on each side
    (0.05 deg cells do this; giving them to one side shifted the box by up to 0.025 deg: P-4 first run, 0.015 K). NaN where none"""
    ok = np.isfinite(y); y0 = np.where(ok, y, 0.0); n = np.zeros(721 * 1440); s = np.zeros(721 * 1440); e = 1e-6
    for di in (-e, e):
        i = np.clip(np.floor((la + 90) / 0.25 + 0.5 + di), 0, 720).astype(int)
        for dj in (-e, e):
            j = np.floor((lo % 360) / 0.25 + 0.5 + dj).astype(int) % 1440; k = (i[:, None] * 1440 + j[None]).ravel()
            n += np.bincount(k, ok.ravel().astype(float), 721 * 1440); s += np.bincount(k, y0.ravel(), 721 * 1440)
    return np.where(n > 0, s / np.maximum(n, 1e-9), np.nan).reshape(721, 1440)

def check(s, day, run):
    age = (run - day).total_seconds() / 86400
    if age > MAX_AGE_D or age < -0.5: raise ValueError(f'SST map of {day:%Y-%m-%d} is {age:.1f} days from the run')
    sea = np.isfinite(s).mean()
    if sea < MIN_SEA: raise ValueError(f'only {sea:.2f} of the globe has SST')
    if np.nanmin(s) < 270 or np.nanmax(s) > 310: raise ValueError(f'SST range {np.nanmin(s):.1f}..{np.nanmax(s):.1f} K')


def ostia(path, run):
    y, la, lo, day, u, m = _nc(path, 'analysed_sst')
    if m is not None: y = np.where((m.astype(int) & 1) > 0, y, np.nan)
    if not u.lower().startswith('k'): y = y + 273.15
    s = to_quarter(y, la, lo); check(s, day, run); return s, day


def oisst(path, run):
    y, la, lo, day, u, m = _nc(path, 'sst'); y = y if u.lower().startswith('k') else y + 273.15
    import scipy.ndimage as nd                                           # OISST cell centres lie at .125: move to the .0 grid with the mean of valid neighbours
    o = np.argsort(lo % 360); lo, y = (lo % 360)[o], y[:, o]; a = np.isfinite(y).astype(float); z = np.nan_to_num(y); f = lambda q: sum(np.roll(np.pad(q, ((1, 1), (0, 0)))[1 - di: 722 - di], dj, 1) for di in (0, 1) for dj in (0, 1))
    w = f(a); s = np.where(w > 0, f(z) / np.maximum(w, 1), np.nan); check(s, day, run); return s, day


def gfs(path, run):
    Z = np.load(path); v = [str(q) for q in Z['v2']]; s = np.asarray(Z['f2'][0, v.index('sea_surface_temperature')], float); la, lo = Z['lats'], Z['lons']; day = dt.datetime.strptime(str(Z['times'][0]), '%Y-%m-%dT%H')
    s = np.where((s < 271.0) | (s > 310), np.where(s < 271.0, 271.35, np.nan), s)                         # GFS gives ICE skin temperature over sea ice: use the freezing point
    i = np.abs(LAT[:, None] - la[None]).argmin(1); j = np.abs((LON[:, None] - lo[None] + 180) % 360 - 180).argmin(1); q = s[np.ix_(i, j)]; check(q, day, run); return q, day


def make(run, out, files):
    log = []
    for n, f in (('OSTIA', ostia), ('OISST', oisst), ('GFS', gfs)):
        p = files.get(n)
        if not p: log.append(f'{n}: no file'); continue
        try: s, day = f(p, run)
        except Exception as e: log.append(f'{n}: refused - {e}'); continue
        np.savez_compressed(out + '.tmp.npz', sst=s.astype(np.float32), lat=LAT, lon=LON, source=n, date=f'{day:%Y-%m-%d}'); os.replace(out + '.tmp.npz', out); return dict(source=n, date=f'{day:%Y-%m-%d}', log=log)
    raise SystemExit('no usable SST: ' + '; '.join(log))


if __name__ == '__main__':
    P = argparse.ArgumentParser(); P.add_argument('run'); P.add_argument('out'); [P.add_argument('--' + k) for k in ('ostia', 'oisst', 'gfs')]; a = P.parse_args()
    print(json.dumps(make(dt.datetime.strptime(a.run, '%Y%m%d%H'), a.out, dict(OSTIA=a.ostia, OISST=a.oisst, GFS=a.gfs))))
