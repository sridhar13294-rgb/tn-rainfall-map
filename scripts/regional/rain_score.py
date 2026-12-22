"""Rain-only score for 9 km events with or without a cyclone (agent/rain, 22 Dec 2026). Truth: IMD 0.25 deg daily rain (day D =
03 UTC D-1 .. 03 UTC D), Tamil Nadu district means exactly as r5b_score.py; the 9 km day edge is linear between the 6-hourly maps
(r5b_score R5S_RAINW=1). For every IMD day whose window starts >= MINH hours after the start (default 21) and is fully covered:
correlation, RMSE of square-root rain, mean amounts, district hits / false alarms / misses at 15.6 and 64.5 mm, and FSS on the
IMD grid (land points of the file, 9 km averaged 3 x 3) at 64.5 mm for ~28, 83, 139 km. Days with observed TN mean < 1 mm count
for false alarms only. Information file: gates are set in docs/rootcause.md, not here.
usage: python rain_score.py OUT_JSON NAME:LB_NPZ:MAPS_NPZ:IMD_NPZ[:MAIN_DAY] ..."""
import os, sys, json, datetime as dt, numpy as np
from scipy import ndimage as ndi
from scipy.interpolate import RegularGridInterpolator as RGI
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import rain_product as rp
MINH = float(os.environ.get('RAIN_MINH', 21)); THR = (15.6, 64.5); WIN = (1, 3, 5)


def cont(o, m, t):
    k = np.isfinite(o) & np.isfinite(m); return dict(hit=int(((o >= t) & (m >= t) & k).sum()), miss=int(((o >= t) & (m < t) & k).sum()), false=int(((o < t) & (m >= t) & k).sum()))


def fss(o, m, t, n):
    ok = np.isfinite(o) & np.isfinite(m); f = lambda B: ndi.uniform_filter((B & ok).astype(float), n, mode='constant') / np.maximum(ndi.uniform_filter(ok.astype(float), n, mode='constant'), 1e-9)
    a, b = f(o >= t)[ok], f(m >= t)[ok]; return float(((a - b) ** 2).sum()), float((a ** 2 + b ** 2).sum())


def score(name, LB, Z, I, main=None):
    t0 = dt.datetime.strptime(str(LB['t0']), '%Y-%m-%dT%H'); r = LB['rain']; dts = float(LB['dt']); hm = max(int(k[5:]) for k in Z.files if k.startswith('rain_'))
    gx, gy = LB['lon'].astype(float), LB['lat'].astype(float); x, y = Z['lon'][:, 0].astype(float), Z['lat'][0].astype(float); ix, iy = I['lon'].astype(float), I['lat'].astype(float)
    X, Y = np.meshgrid(ix, iy, indexing='ij'); g = lambda h: r[min(max(int(round(h * 3600 / dts)), 0), len(r) - 1)].astype(float); rows = []
    dist = lambda a, b, F: rp.by_district(rp.to_cells(a, b, F))
    for k, d in enumerate(str(v) for v in I['days']):
        he = (dt.datetime.strptime(d + 'T03', '%Y-%m-%dT%H') - t0).total_seconds() / 3600
        if he - 24 < MINH or he > hm + 3: continue                      # last window may end 3 h after the last map (as r5b_score)
        O2 = I['rain'][k].T.astype(float); A = rp.day_reg(Z, he); G = g(he) - g(he - 24); o = dist(ix, iy, O2); row = dict(day=d, h_end=he, main=(d == main) if main else None, obs_mean=float(np.nanmean(o)), obs_max=float(np.nanmax(o)))
        for nm, a, b, F, F2 in (('glob', gx, gy, G, G), ('reg', x, y, A, ndi.uniform_filter(A, 3))):
            m = dist(a, b, F); j = np.isfinite(o) & np.isfinite(m); q = dict(mean=float(m[j].mean()), rmse_sqrt=float(np.sqrt(np.mean((np.sqrt(np.maximum(o[j], 0)) - np.sqrt(np.maximum(m[j], 0))) ** 2))))
            q['corr'] = float(np.corrcoef(o[j], m[j])[0, 1]) if row['obs_mean'] >= 1 and m[j].std() > 0 else None
            for t in THR: q[f'cont{t}'] = cont(o, m, t)
            on = RGI((a, b), F2, bounds_error=False, fill_value=np.nan)((X, Y)); q['fss64.5'] = [fss(O2, on, 64.5, n) for n in WIN]; row[nm] = q
        rows.append(row)
    return dict(name=name, t0=str(LB['t0']), days=rows)


def summary(res):
    D = [d for e in res for d in e['days']]; W = [d for d in D if d['obs_mean'] >= 1]; out = dict(n_events=len(res), n_days=len(D), n_wet=len(W), n_heavy=sum(d['obs_max'] >= 64.5 for d in D))
    ev = lambda f: [np.mean([f(d) for d in e['days'] if d['obs_mean'] >= 1]) for e in res if any(d['obs_mean'] >= 1 for d in e['days'])]
    for nm in ('glob', 'reg'):
        q = dict(corr=float(np.mean([d[nm]['corr'] for d in W if d[nm]['corr'] is not None])) if W else None, rmse_sqrt=float(np.mean([d[nm]['rmse_sqrt'] for d in W])) if W else None, amount_ratio=float(sum(d[nm]['mean'] for d in W) / max(sum(d['obs_mean'] for d in W), 1e-9)))
        for t in THR: q[f'cont{t}'] = {k: sum(d[nm][f'cont{t}'][k] for d in D) for k in ('hit', 'miss', 'false')}
        q['fss64.5'] = [float(1 - sum(d[nm]['fss64.5'][i][0] for d in D) / max(sum(d[nm]['fss64.5'][i][1] for d in D), 1e-9)) for i in range(len(WIN))]; out[nm] = q
    a = np.array(ev(lambda d: d['glob']['rmse_sqrt'])) - np.array(ev(lambda d: d['reg']['rmse_sqrt']))                                                  # by EVENT: days of one event are not independent
    if len(a) > 1: out['rmse_gain_reg_by_event'] = dict(mean=float(a.mean()), two_se=float(2 * a.std(ddof=1) / np.sqrt(len(a))), n=len(a))
    return out


if __name__ == '__main__':
    res = []
    for arg in sys.argv[2:]:
        p = arg.split(':'); res.append(score(p[0], np.load(p[1]), np.load(p[2]), np.load(p[3]), p[4] if len(p) > 4 else None))
    json.dump(dict(summary=summary(res), events=res), open(sys.argv[1], 'w'), indent=1); print(json.dumps(summary(res), indent=1))
