"""MEGAM rain product (post-processing only, agent/rain 22 Dec 2026): district rain amount and probability from the 9 km run
blended with the 80 km global run. Nothing here feeds back into the model.
  amount      = w * mean of the 9 km rain within R km + (1 - w) * global rain, then district mean over the 0.1 deg TN cells
  probability = wp * share of 9 km points within Rp km at or above the threshold + (1 - wp) * the same from the global rain
Defaults come from the leave-one-storm-out test in docs/agents/rain2.md (5 storms only: treat as provisional).
usage: python rain_product.py LB_NPZ RAIN_NPZ H_END OUT_JSON      (24 h ending H_END hours after the start)"""
import os, sys, json, numpy as np
from scipy.signal import fftconvolve
from scipy.interpolate import RegularGridInterpolator as RGI
HERE = os.path.dirname(os.path.abspath(__file__)); THR = (15.6, 64.5, 115.6, 204.5)      # IMD: moderate, heavy, very heavy, extremely heavy
R_KM, W, RP_KM, WP = 0.0, 0.0, 200.0, 0.25          # LOSO choice 22 Dec: the 9 km AMOUNT adds nothing yet (w = 0); refit when the 9 km track improves
_G = json.load(open(HERE + '/../../data/geo.json')); CELLS = np.array([[c[0], c[1], c[2]] for c in _G['cells']], float); DIST = _G['d']


def nbh(F, dx_km, R):
    """mean of F [nx, ny] (dx_km = (dx, dy)) over the disc of radius R km; only points inside the domain count"""
    if R <= 0.5 * max(dx_km): return np.asarray(F, float)
    a, b = int(R // dx_km[0]) + 1, int(R // dx_km[1]) + 1; I, J = np.meshgrid(np.arange(-a, a + 1), np.arange(-b, b + 1), indexing='ij')
    k = (np.hypot(I * dx_km[0], J * dx_km[1]) <= R).astype(float); one = fftconvolve(np.ones(F.shape), k, mode='same')
    return fftconvolve(np.asarray(F, float), k, mode='same') / one


def to_cells(x, y, F): return RGI((x, y), F, bounds_error=False, fill_value=np.nan)(CELLS[:, :2])


def by_district(c):
    k = CELLS[:, 2].astype(int); return np.array([np.nanmean(c[k == i]) if (k == i).any() and np.isfinite(c[k == i]).any() else np.nan for i in range(len(DIST))])


def day_reg(Z, he, hours=24):
    """9 km rain in the `hours` before he; linear between the 6-hourly maps"""
    hm = max(int(k[5:]) for k in Z.files if k.startswith('rain_'))
    def acc(h):
        h = min(max(h, 0), hm); a = int(h // 6) * 6; f = (h - a) / 6; g = lambda n: 0.0 if n == 0 else Z[f'rain_{n:03d}'].astype(float)
        return g(a) if f == 0 else (1 - f) * g(a) + f * g(a + 6)
    return acc(he) - acc(he - hours)


def grids(lon, lat):
    c = np.cos(np.radians(lat.mean())); return (abs(lon[1] - lon[0]) * 111.2 * c, abs(lat[1] - lat[0]) * 111.2)


def product(x, y, Ar, gx, gy, Ag, R=R_KM, w=W, Rp=RP_KM, wp=WP, thr=THR):
    """x, y, Ar: 9 km grid + 24 h rain; gx, gy, Ag: global. Returns dict(amount, p{thr}) per district."""
    dr = grids(x, y); fr = to_cells(x, y, nbh(Ar, dr, R)); fg = to_cells(gx, gy, Ag); out = dict(amount=by_district(w * fr + (1 - w) * fg))
    X, Y = np.meshgrid(x, y, indexing='ij'); g9 = RGI((gx, gy), Ag, bounds_error=False, fill_value=None)((X, Y))      # global rain on the 9 km points
    for t in thr:
        pr, pg = (np.clip(nbh((F >= t).astype(float), dr, Rp), 0, 1) for F in (Ar, g9))
        out[f'p{t}'] = by_district(to_cells(x, y, wp * pr + (1 - wp) * pg))
    return out


if __name__ == '__main__':
    LB, Z, he = np.load(sys.argv[1]), np.load(sys.argv[2]), float(sys.argv[3]); dt = float(LB['dt']); r = LB['rain']; n = lambda h: min(max(int(round(h * 3600 / dt)), 0), len(r) - 1)
    o = product(Z['lon'][:, 0].astype(float), Z['lat'][0].astype(float), day_reg(Z, he), LB['lon'].astype(float), LB['lat'].astype(float), (r[n(he)] - r[n(he - 24)]).astype(float))
    json.dump(dict(h_end=he, R_km=R_KM, w=W, Rp_km=RP_KM, wp=WP, provisional=True, districts={str(d): {k: (None if not np.isfinite(v[i]) else round(float(v[i]), 3)) for k, v in o.items()} for i, d in enumerate(DIST)}), open(sys.argv[4], 'w'), indent=1)
