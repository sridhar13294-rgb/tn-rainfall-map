"""R5b score (registered 15 Dec; exact set-up 16 Dec 06:02, rain truth 06:03 IST). Per storm: global alone (its saved
columns) vs global + 9 km (r5_run maps every 6 h), against IBTrACS (data/cyclone/ibtracs_bob.json) and IMD gridded rain.
Criteria (all required, over the five storms):
 1 stable 120 h (finite) [+ mass: domain number and interior budget both reported; which is the criterion: Sridhar];
 2 mean 24-72 h track error (6-hourly) 9 km <= global;  3 intensity errors 9 km < global (min MSLP and max lowest-level
 wind vs best-track pressure and wind at 48 and 72 h, mean absolute over storms);  4 landfall position error 9 km <= 150 km
 (mean);  5 TN districts, IST landfall day: pattern correlation 9 km >= global and >= 64.5 mm hit rate 9 km > global.
Tracker (both alike): minimum MSLP within 250 km of the previous centre; first centre within 250 km of the IBTrACS start.
usage: python r5b_score.py OUT_JSON STORM:LB_NPZ:RUN_JSON:MAPS_NPZ[:IMD_NPZ] ..."""
import os, sys, json, datetime as dt, numpy as np
from scipy.interpolate import RegularGridInterpolator as RGI
HERE = __import__('os').path.dirname(__import__('os').path.abspath(__file__)); ROOT = HERE + '/../..'
G_, RD, KT = 9.80616, 287.04, 0.514444
IB = {x['name'].upper(): x for x in json.load(open(ROOT + '/data/cyclone/ibtracs_bob.json'))}
GEO = json.load(open(ROOT + '/data/geo.json')); CELLS = np.array([[c[0], c[1], c[2]] for c in GEO['cells']], float)
def hav(a, b):
    la1, lo1, la2, lo2 = map(np.radians, (a[0], a[1], b[0], b[1]))
    return 6371.0 * 2 * np.arcsin(np.sqrt(np.sin((la2 - la1) / 2) ** 2 + np.cos(la1) * np.cos(la2) * np.sin((lo2 - lo1) / 2) ** 2))
def track(fields, lat2, lon2, start):
    """fields: list of MSLP [nx, ny] (hPa); lat2/lon2 [nx, ny]. Returns [(lat, lon, pmin)]."""
    out, prev = [], start
    for f in fields:
        d = hav((lat2, lon2), prev); m = np.where(d <= 250.0, f, np.inf)
        if not np.isfinite(m).any(): out.append((np.nan, np.nan, np.nan)); continue
        i = np.unravel_index(np.argmin(m), m.shape); prev = (lat2[i], lon2[i]); out.append((lat2[i], lon2[i], float(f[i])))
    return out
def wmax_near(u, v, lat2, lon2, c, r=250.0):
    if not np.isfinite(c[0]): return np.nan
    return float(np.max(np.where(hav((lat2, lon2), c[:2]) <= r, np.hypot(u, v), 0.0)))
def landfall(tr, times, land_f):
    for k in range(1, len(tr)):
        a, b = tr[k - 1], tr[k]
        if np.isfinite(a[0]) and np.isfinite(b[0]) and not land_f(a) and land_f(b):
            return dict(t=times[k], lat=b[0], lon=b[1])
    return None
def districts(F_lon, F_lat, F):
    """district means of a field on a regular lon/lat grid (F [lon, lat]) over the site's 0.1-deg TN cells."""
    f = RGI((F_lon, F_lat), F, bounds_error=False, fill_value=np.nan)(CELLS[:, :2])
    return np.array([np.nanmean(f[CELLS[:, 2] == k]) if (CELLS[:, 2] == k).any() else np.nan for k in range(len(GEO['d']))])
res = dict(storms={})
for arg in sys.argv[2:]:
    parts = arg.split(':'); name, LBF, RJ, MP = parts[:4]; IMD = parts[4] if len(parts) > 4 else None
    LB = dict(np.load(LBF)); R = json.load(open(RJ)); Z = np.load(MP)
    t0 = dt.datetime.strptime(str(LB['t0']), '%Y-%m-%dT%H'); dts = float(LB['dt'])
    ib = [(dt.datetime.strptime(p[0], '%Y-%m-%dT%H'), p[1], p[2], p[3], p[4]) for p in IB[name.upper()]['pts']]
    ibd = {p[0]: p for p in ib}
    start = next((p[1], p[2]) for p in ib if p[0] >= t0)
    hmax = int(max(int(k[5:]) for k in Z.files if k.startswith('mslp_')))
    hs = list(range(6, hmax + 1, 6)); times = [t0 + dt.timedelta(hours=h) for h in hs]
    # global fields
    glat, glon = LB['lat'].astype(float), LB['lon'].astype(float); GLO, GLA = np.meshgrid(glon, glat, indexing='ij')
    def gm(n):
        T, ps, zs = LB['T'][n], LB['ps'][n], LB['zs']; return ps * np.exp(G_ * zs / (RD * (T[-1] + 0.0065 * zs / 2))) / 100.0
    gF = [gm(int(round(h * 3600 / dts))) for h in hs]
    rlat, rlon = Z['lat'].astype(float), Z['lon'].astype(float); rF = [Z[f'mslp_{h:03d}'].astype(float) for h in hs]
    ne = int(round(90000.0 / (float(Z['dx']) if 'dx' in Z.files else 9000.0)))   # 90 km = 10 points at 9 km, 30 at 3 km
    EDGE = np.ones(rlat.shape, bool); EDGE[ne:-ne, ne:-ne] = False   # SC-1 (16 Dec 15:40): never track inside the boundary zone
    rF = [np.where(EDGE, np.inf, f) for f in rF]
    trg = track(gF, GLA, GLO, start)
    # 9 km tracker starts when the best track is >= 90 km inside the 9 km domain (16 Dec 08:01: Mandous starts outside)
    inside = lambda la, lo: (rlat[0, ne] <= la <= rlat[0, -ne - 1]) and (rlon[ne, 0] <= lo <= rlon[-ne - 1, 0])
    k_in = next((k for k, t in enumerate(times) if t in ibd and inside(ibd[t][1], ibd[t][2])), None)
    trr = [(np.nan, np.nan, np.nan)] * len(times)
    if k_in is not None:
        trr = [(np.nan, np.nan, np.nan)] * k_in + track(rF[k_in:], rlat, rlon, (ibd[times[k_in]][1], ibd[times[k_in]][2]))
        trg = [(np.nan, np.nan, np.nan) if k < k_in else c for k, c in enumerate(trg)]   # like for like
    # errors
    rows = []
    for k, (h, t) in enumerate(zip(hs, times)):
        b = ibd.get(t)
        row = dict(h=h, ib=(b[1], b[2], b[3], b[4]) if b else None, glob=trg[k], reg=trr[k])
        if b:
            row['err_glob'] = float(hav(trg[k][:2], (b[1], b[2]))); row['err_reg'] = float(hav(trr[k][:2], (b[1], b[2])))
            n = int(round(h * 3600 / dts))
            row['w_glob'] = wmax_near(LB['u'][n][-1], LB['v'][n][-1], GLA, GLO, trg[k]); row['w_reg'] = wmax_near(Z[f'u1_{h:03d}'], Z[f'v1_{h:03d}'], rlat, rlon, trr[k])
        rows.append(row)
    sel = [r for r in rows if 24 <= r['h'] <= 72 and 'err_glob' in r and np.isfinite(r['err_glob']) and np.isfinite(r['err_reg'])]
    st = dict(n_track=len(sel), track_glob=float(np.mean([r['err_glob'] for r in sel])) if sel else None,
              track_reg=float(np.mean([r['err_reg'] for r in sel])) if sel else None)
    for h in (48, 72):
        r = next((r for r in rows if r['h'] == h and r['ib']), None)
        if r:
            st[f'p{h}_err_glob'] = abs(r['glob'][2] - r['ib'][3]); st[f'p{h}_err_reg'] = abs(r['reg'][2] - r['ib'][3])
            st[f'w{h}_err_glob'] = abs(r['w_glob'] - r['ib'][2] * KT); st[f'w{h}_err_reg'] = abs(r['w_reg'] - r['ib'][2] * KT)
    # landfall
    lf_ib = None
    LREF = np.load(os.environ['R5S_LAND'])['land'] if os.environ.get('R5S_LAND') else Z['land']   # SC-2 (16 Dec 21:04): one fixed reference coastline for every run
    rland = RGI((rlon[:, 0], rlat[0]), LREF.astype(float), bounds_error=False, fill_value=0.0)
    landf = lambda c: rland([[c[1], c[0]]])[0] > 0.5
    for k in range(1, len(ib)):
        if ib[k][0] >= t0 and not landf(ib[k - 1][1:3]) and landf(ib[k][1:3]):
            lf_ib = dict(t=ib[k][0], lat=ib[k][1], lon=ib[k][2]); break
    lfg, lfr = landfall(trg, times, landf), landfall(trr, times, landf)
    st['landfall_ib'] = [str(lf_ib['t']), lf_ib['lat'], lf_ib['lon']] if lf_ib else None
    for nm, lf in (('glob', lfg), ('reg', lfr)):
        st[f'landfall_{nm}'] = [str(lf['t']), lf['lat'], lf['lon']] if lf else None
        st[f'landfall_err_{nm}'] = float(hav((lf['lat'], lf['lon']), (lf_ib['lat'], lf_ib['lon']))) if (lf and lf_ib) else None
    # stability / mass
    rec = R['rec']; st['finite_120h'] = all(r['finite'] for r in rec if r['h'] <= 120.5) and max(r['h'] for r in rec) >= 119.5
    st['mass_domain_max'] = max(r['dmass_raw'] for r in rec); st['mass_budget_max'] = max(r['budget'] for r in rec)
    # rain on the IST landfall day (IMD day D = 03 UTC D-1 .. 03 UTC D)
    if IMD and lf_ib:
        I = np.load(IMD); lt_ist = lf_ib['t'] + dt.timedelta(hours=5, minutes=30)
        D = (lt_ist.date() if lt_ist.hour * 60 + lt_ist.minute <= 8 * 60 + 30 else lt_ist.date() + dt.timedelta(days=1))
        days = [str(x) for x in I['days']]
        if str(D) in days:
            obs = districts(I['lon'].astype(float), I['lat'].astype(float), I['rain'][days.index(str(D))].T.astype(float))
            e = dt.datetime(D.year, D.month, D.day, 3); s_ = e - dt.timedelta(days=1)
            he, hs_ = (e - t0).total_seconds() / 3600, (s_ - t0).total_seconds() / 3600
            def acc_glob(h):
                n = min(int(round(h * 3600 / dts)), len(LB['rain']) - 1); return LB['rain'][max(n, 0)]
            def acc_reg(h):
                if os.environ.get('R5S_RAINW') == '1' and h % 6 and 6 < h < hmax:      # agent/rain 22 Dec, default off: exact IMD day edge (linear between the 6 h maps; the rounding below is 3 h off)
                    a = int(h // 6) * 6; w = (h - a) / 6; return (1 - w) * Z[f'rain_{a:03d}'].astype(float) + w * Z[f'rain_{a + 6:03d}'].astype(float)
                k = min(max(int(round(h / 6)) * 6, 6), hmax); return Z[f'rain_{k:03d}'].astype(float)
            if hs_ >= 0 and he <= hmax:
                gr_ = districts(glon, glat, (acc_glob(he) - acc_glob(hs_)).astype(float))
                rr_ = districts(rlon[:, 0], rlat[0], acc_reg(he) - (acc_reg(hs_) if hs_ >= 6 else 0.0))
                ok = np.isfinite(obs) & np.isfinite(gr_) & np.isfinite(rr_)
                hit = lambda m: float(np.sum((m >= 64.5) & (obs >= 64.5) & ok) / max(np.sum((obs >= 64.5) & ok), 1))
                st['rain_day'] = str(D); st['rain_corr_glob'] = float(np.corrcoef(obs[ok], gr_[ok])[0, 1]); st['rain_corr_reg'] = float(np.corrcoef(obs[ok], rr_[ok])[0, 1])
                st['heavy_obs_n'] = int(np.sum((obs >= 64.5) & ok)); st['hit_glob'] = hit(gr_); st['hit_reg'] = hit(rr_)
                st['rain_mean_obs_glob_reg'] = [float(np.nanmean(obs[ok])), float(np.nanmean(gr_[ok])), float(np.nanmean(rr_[ok]))]
                if os.environ.get('R5S_RAINALL') == '1':                               # agent/rain 22 Dec, default off, information only: every IMD day (TN mean >= 1 mm) after hour 21
                    st['rain_all'] = []
                    for iD, dd in enumerate(days):
                        ob_ = districts(I['lon'].astype(float), I['lat'].astype(float), I['rain'][iD].T.astype(float)); e2 = dt.datetime.strptime(dd + 'T03', '%Y-%m-%dT%H')
                        h2 = (e2 - t0).total_seconds() / 3600; h1 = h2 - 24
                        if h1 < 21 or h2 > hmax + 3 or np.nanmean(ob_) < 1.0: continue
                        g2 = districts(glon, glat, (acc_glob(h2) - acc_glob(h1)).astype(float)); r2 = districts(rlon[:, 0], rlat[0], acc_reg(h2) - acc_reg(h1)); o2 = np.isfinite(ob_) & np.isfinite(g2) & np.isfinite(r2)
                        st['rain_all'].append(dict(day=dd, corr_glob=float(np.corrcoef(ob_[o2], g2[o2])[0, 1]), corr_reg=float(np.corrcoef(ob_[o2], r2[o2])[0, 1]), mean=[float(np.mean(v[o2])) for v in (ob_, g2, r2)]))
    st['rows'] = [dict(h=r['h'], ib=r['ib'], glob=[None if not np.isfinite(x) else round(float(x), 2) for x in r['glob']],
                       reg=[None if not np.isfinite(x) else round(float(x), 2) for x in r['reg']],
                       **{k: round(float(r[k]), 1) for k in ('err_glob', 'err_reg', 'w_glob', 'w_reg') if k in r and np.isfinite(r[k])}) for r in rows]
    res['storms'][name] = st
json.dump(res, open(sys.argv[1], 'w'), indent=1, default=str)
print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != 'rows'} for k, v in res['storms'].items()}, indent=1, default=str))
