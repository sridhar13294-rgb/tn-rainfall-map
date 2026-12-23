"""Products from the 6-hourly map file of a run (r5_run / the global export: lat, lon [nx, ny], rain_HHH accumulated mm).
District rain per Indian rain day: 'day D' = 03 UTC D-1 .. 03 UTC D, as IMD. Saves are 6-hourly, so 03 UTC is interpolated
linearly between them (method='interp'); method='nearest' reproduces r5b_score.py. district_day/hit are shared with P-1."""
import datetime as dt, json, os
import numpy as np
from scipy.interpolate import RegularGridInterpolator as RGI
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')
GEO = json.load(open(ROOT + '/data/geo.json')); CELLS = np.array([[c[0], c[1], c[2]] for c in GEO['cells']], float)
CLASSES = [(204.5, 'extremely heavy'), (115.6, 'very heavy'), (64.5, 'heavy')]          # mm in 24 h, as used on the site


def districts(lon, lat, F):
    f = RGI((lon, lat), F, bounds_error=False, fill_value=np.nan)(CELLS[:, :2])
    return np.array([np.nanmean(f[CELLS[:, 2] == k]) if np.isfinite(f[CELLS[:, 2] == k]).any() else np.nan for k in range(len(GEO['d']))])


def acc(Z, h, method='interp'):
    hs = sorted(int(k[5:]) for k in Z.files if k.startswith('rain_')); g = lambda k: Z[f'rain_{k:03d}'].astype(float) if k > 0 else np.zeros(Z['lat'].shape)
    if h > hs[-1] or h < 0: raise ValueError(f'hour {h} outside the run')
    if method == 'interp' and f'rainx_{int(h):03d}' in Z.files and h == int(h): return Z[f'rainx_{int(h):03d}'].astype(float)      # exact 03 UTC map (R5_RAIN03=1)
    if method == 'nearest': k = min(max(int(round(h / 6)) * 6, 0), hs[-1]); return g(k)
    a = int(h // 6) * 6; w = (h - a) / 6.0; return g(a) if w == 0 else (1 - w) * g(a) + w * g(a + 6)


def district_day(Z, t0, day, method='interp'):
    e = dt.datetime(day.year, day.month, day.day, 3); h1 = (e - t0).total_seconds() / 3600
    return districts(Z['lon'][:, 0].astype(float), Z['lat'][0].astype(float), acc(Z, h1, method) - acc(Z, h1 - 24, method))


def write(x, fn):
    Z = np.load(fn); t0 = dt.datetime.strptime(x['run'], '%Y-%m-%dT%H'); days = []; D = t0.date() + dt.timedelta(days=1)
    for _ in range(10):
        try: v = district_day(Z, t0, D)
        except ValueError: v = None
        if v is not None:
            if not np.isfinite(v).any() or np.nanmin(v) < -0.5 or np.nanmax(v) > 1500: raise ValueError(f'unphysical district rain on {D}')
            days.append(dict(day=str(D), rain_mm=[None if not np.isfinite(q) else round(float(q), 1) for q in v], cls=[next((n for t, n in CLASSES if np.isfinite(q) and q >= t), None) for q in v]))
        D += dt.timedelta(days=1)
    if not days: raise ValueError('no complete rain day')
    out = dict(run=x['run'], model=x['model'], start='+'.join(x['sources']), reduced_start=x['reduced_start'], districts=GEO['d'], days=days, credits=x['credits'],
               note='Experimental model output, not an official warning. For warnings see IMD.')
    json.dump(out, open(x['dir'] + '/product.json.tmp', 'w')); os.replace(x['dir'] + '/product.json.tmp', x['dir'] + '/product.json'); return {}
