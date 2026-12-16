"""TRK-1 steering score (registered 16 Dec 13:08 IST in docs/rootcause.md).
S = 850-200 hPa mass-weighted mean wind over the 200-600 km ring around each model's OWN centre, every 6 h, 24-96 h.
C = centre displacement over the previous 6 h / 6 h (as registered).
H1: mean |S9 - Sglob| > 2 m/s.  H2: <= 1 m/s and mean|C-S|_9km - mean|C-S|_glob > 1.5 m/s.  1-2 m/s: inconclusive.
Usage: python trk1_score.py OUT_JSON STORM:LB_NPZ:MAPS_NPZ ...   (maps from r5_run with R5_STEER=1)"""
import sys, json, datetime as dt, numpy as np
ROOT = __file__.rsplit('/scripts/', 1)[0]
G_, RD = 9.80665, 287.04
IB = {x['name'].upper(): x for x in json.load(open(ROOT + '/data/cyclone/ibtracs_bob.json'))}
def hav(a, b):
    la1, lo1, la2, lo2 = map(np.radians, (a[0], a[1], b[0], b[1]))
    return 6371.0 * 2 * np.arcsin(np.sqrt(np.sin((la2 - la1) / 2) ** 2 + np.cos(la1) * np.cos(la2) * np.sin((lo2 - lo1) / 2) ** 2))
def track(fields, lat2, lon2, start):
    out, prev = [], start
    for f in fields:
        d = hav((lat2, lon2), prev); m = np.where(d <= 250.0, f, np.inf)
        if not np.isfinite(m).any(): out.append((np.nan, np.nan)); continue
        i = np.unravel_index(np.argmin(m), m.shape); prev = (lat2[i], lon2[i]); out.append((lat2[i], lon2[i]))
    return out
def ring_mean(us, vs, lat2, lon2, c):
    if not np.isfinite(c[0]): return (np.nan, np.nan, 0)
    d = hav((lat2, lon2), c); w = ((d >= 200) & (d <= 600)) * np.cos(np.radians(lat2))
    return (float(np.sum(us * w) / np.sum(w)), float(np.sum(vs * w) / np.sum(w)), int(np.sum(w > 0)))
def motion(tr, k):
    if k == 0: return (np.nan, np.nan)
    a, b = tr[k - 1], tr[k]
    dy = (b[0] - a[0]) * 111195.0; dx = (b[1] - a[1]) * 111195.0 * np.cos(np.radians(0.5 * (a[0] + b[0])))
    return (dx / 21600.0, dy / 21600.0)
res = dict(storms={})
for arg in sys.argv[2:]:
    name, LBF, MP = arg.split(':')
    LB = dict(np.load(LBF)); Z = np.load(MP)
    t0 = dt.datetime.strptime(str(LB['t0']), '%Y-%m-%dT%H'); dts = float(LB['dt'])
    ib = [(dt.datetime.strptime(p[0], '%Y-%m-%dT%H'), p[1], p[2]) for p in IB[name.upper()]['pts']]; ibd = {p[0]: p for p in ib}
    start = next((p[1], p[2]) for p in ib if p[0] >= t0)
    hmax = int(max(int(k[5:]) for k in Z.files if k.startswith('mslp_')))
    hs = list(range(6, hmax + 1, 6)); times = [t0 + dt.timedelta(hours=h) for h in hs]
    glat, glon = LB['lat'].astype(float), LB['lon'].astype(float); GLO, GLA = np.meshgrid(glon, glat, indexing='ij')
    Ak, Bk = LB['Ak'], LB['Bk']
    def gm(n):
        T, ps, zs = LB['T'][n], LB['ps'][n], LB['zs']; return ps * np.exp(G_ * zs / (RD * (T[-1] + 0.0065 * zs / 2))) / 100.0
    def gsteer(n):
        ps = LB['ps'][n]; pc = 0.5 * (Ak[:-1] + Ak[1:])[:, None, None] + 0.5 * (Bk[:-1] + Bk[1:])[:, None, None] * ps
        dp = np.diff(Ak)[:, None, None] + np.diff(Bk)[:, None, None] * ps; w = dp * ((pc >= 2e4) & (pc <= 8.5e4))
        return np.sum(LB['u'][n] * w, 0) / np.sum(w, 0), np.sum(LB['v'][n] * w, 0) / np.sum(w, 0)
    N = [int(round(h * 3600 / dts)) for h in hs]
    trg = track([gm(n) for n in N], GLA, GLO, start)
    rlat, rlon = Z['lat'].astype(float), Z['lon'].astype(float)
    inside = lambda la, lo: (rlat[0, 10] <= la <= rlat[0, -11]) and (rlon[10, 0] <= lo <= rlon[-11, 0])
    k_in = next((k for k, t in enumerate(times) if t in ibd and inside(ibd[t][1], ibd[t][2])), None)
    EDGE = np.ones(rlat.shape, bool); EDGE[10:-10, 10:-10] = False   # SC-1
    trr = [(np.nan, np.nan)] * k_in + track([np.where(EDGE, np.inf, Z[f'mslp_{h:03d}'].astype(float)) for h in hs[k_in:]], rlat, rlon,
                                            (ibd[times[k_in]][1], ibd[times[k_in]][2]))
    rows = []
    for k, h in enumerate(hs):
        if not (24 <= h <= 96) or k < k_in: continue
        gu, gv = gsteer(N[k]); Sg = ring_mean(gu, gv, GLA, GLO, trg[k])
        Sr = ring_mean(Z[f'us_{h:03d}'].astype(float), Z[f'vs_{h:03d}'].astype(float), rlat, rlon, trr[k])
        Cg, Cr = motion(trg, k), motion(trr, k)
        rows.append(dict(h=h, glob=[round(float(x), 2) for x in trg[k]], reg=[round(float(x), 2) for x in trr[k]],
                         Sg=[round(Sg[0], 2), round(Sg[1], 2)], Sr=[round(Sr[0], 2), round(Sr[1], 2)], n_ring_reg=Sr[2],
                         Cg=[round(float(x), 2) for x in Cg], Cr=[round(float(x), 2) for x in Cr],
                         dS=float(np.hypot(Sr[0] - Sg[0], Sr[1] - Sg[1])),
                         CSg=float(np.hypot(Cg[0] - Sg[0], Cg[1] - Sg[1])), CSr=float(np.hypot(Cr[0] - Sr[0], Cr[1] - Sr[1]))))
    m = lambda key: float(np.nanmean([r[key] for r in rows]))
    dS, CSg, CSr = m('dS'), m('CSg'), m('CSr')
    verdict = 'H1 (steering differs)' if dS > 2 else ('H2 (vortex/beta motion differs)' if dS <= 1 and CSr - CSg > 1.5
              else ('inconclusive (1-2 m/s)' if dS > 1 else 'neither (steering same, motion gap <= 1.5)'))
    res['storms'][name] = dict(n=len(rows), dS_mean=dS, CS_glob=CSg, CS_reg=CSr, verdict=verdict, rows=rows)
    print(name, f'n={len(rows)} |S9-Sg|={dS:.2f}  |C-S| glob={CSg:.2f} 9km={CSr:.2f} -> {verdict}')
json.dump(res, open(sys.argv[1], 'w'), indent=1)
