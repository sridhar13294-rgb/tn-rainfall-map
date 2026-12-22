"""Independent re-computation of the R5b scores (package verify, 22 Dec). Own code; no import of r5b_score.py.
usage: verify_indep.py OUT.json LAND.npz STORM:LB:RUN_JSON_unused:MAPS:IMD ...   Prints/saves 'reg0' (registered definitions) and variants."""
import sys, json, os, datetime as D, math, numpy as np
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'); KT = 1852 / 3600
BT = {}
for x in json.load(open(ROOT + '/data/cyclone/ibtracs_bob.json')): BT[x['name']] = x['pts']         # last storm of a name wins
GEO = json.load(open(ROOT + '/data/geo.json')); CE = np.array([c[:3] for c in GEO['cells']], float); ND = len(GEO['d'])
P = lambda s: D.datetime.strptime(s, '%Y-%m-%dT%H')
def gc(a, b, c, d):
    a, b, c, d = [np.asarray(x) * math.pi / 180 for x in (a, b, c, d)]
    return 6371.0 * np.arccos(np.clip(np.sin(a) * np.sin(c) + np.cos(a) * np.cos(c) * np.cos(b - d), -1, 1))
def dist(a, b, c, d):                                                    # accurate at small distances
    k = math.pi / 180; y = (np.asarray(c) - a) * k; x = (np.asarray(d) - b) * k
    return 12742.0 * np.arcsin(np.sqrt(np.sin(y / 2) ** 2 + np.cos(np.asarray(a) * k) * np.cos(np.asarray(c) * k) * np.sin(x / 2) ** 2))
def bil(lon, lat, F, x, y):                                              # F[lon,lat], ascending regular/irregular axes; nan outside
    x, y = np.asarray(x, float), np.asarray(y, float); i = np.clip(np.searchsorted(lon, x) - 1, 0, len(lon) - 2); j = np.clip(np.searchsorted(lat, y) - 1, 0, len(lat) - 2)
    a = (x - lon[i]) / (lon[i + 1] - lon[i]); b = (y - lat[j]) / (lat[j + 1] - lat[j])
    W = lambda w, f: np.where(w == 0, 0.0, w * f)                          # a NaN neighbour with zero weight does not count
    r = W((1 - a) * (1 - b), F[i, j]) + W(a * (1 - b), F[i + 1, j]) + W((1 - a) * b, F[i, j + 1]) + W(a * b, F[i + 1, j + 1])
    return np.where((x < lon[0]) | (x > lon[-1]) | (y < lat[0]) | (y > lat[-1]), np.nan, r)
def dmean(lon, lat, F):
    v = bil(lon, lat, F, CE[:, 0], CE[:, 1]); out = np.full(ND, np.nan)
    for k in range(ND):
        q = v[CE[:, 2] == k]; q = q[np.isfinite(q)]
        if q.size: out[k] = q.mean()
    return out
def follow(F, la, lo, seed, r=250., sub=False):
    out = []; c = seed
    for f in F:
        m = dist(c[0], c[1], la, lo) <= r; g = np.where(m, f, np.inf)
        if not np.isfinite(g).any(): out.append((np.nan,) * 3); continue
        i, j = np.unravel_index(g.argmin(), g.shape); a, o = la[i, j], lo[i, j]
        if sub and 0 < i < f.shape[0] - 1 and 0 < j < f.shape[1] - 1 and np.isfinite(f[i - 1:i + 2, j - 1:j + 2]).all():
            v = lambda m_, z, p: 0.0 if m_ + p - 2 * z <= 0 else np.clip(0.5 * (m_ - p) / (m_ + p - 2 * z), -.5, .5)
            o += v(f[i - 1, j], f[i, j], f[i + 1, j]) * (lo[i + 1, j] - lo[i, j]); a += v(f[i, j - 1], f[i, j], f[i, j + 1]) * (la[i, j + 1] - la[i, j])
        c = (float(a), float(o)); out.append((*c, float(f[i, j])))
    return out
def circ(U, V, la, lo, seed, r=250.):
    """centre = point with the largest mean tangential wind 75-300 km (0.25 deg search, then 0.08)"""
    out = []; c = seed
    def q(u, v, a, o):
        X = (lo - o) * math.cos(math.radians(a)); Y = la - a; R = np.hypot(X, Y); m = (R > .674) & (R <= 2.7)
        if m.sum() < 8: return -1e9
        return float(((v * X - u * Y) / R)[m].mean()) if m.any() else -1e9
    for u, v in zip(U, V):
        best = (-1e9, *c)
        for st, h, b in ((.25, 9, c), (.08, 3, None)):
            b = b or best[1:]
            for i in range(-h, h + 1):
                for j in range(-h, h + 1):
                    a, o = b[0] + i * st, b[1] + j * st
                    if dist(c[0], c[1], a, o) > r or not (la.min() + .8 < a < la.max() - .8 and lo.min() + .8 < o < lo.max() - .8): continue
                    s = q(u, v, a, o)
                    if s > best[0]: best = (s, a, o)
        c = best[1:]; out.append((*c, np.nan))
    return out
def u10(w, z, ch=0.018):
    w = np.maximum(w, .1); z0 = 1e-4
    for _ in range(30): us = .4 * w / np.log(z / z0); z0 = 1.5e-5 * .11 / np.maximum(us, .01) + ch * us ** 2 / 9.81
    return us / .4 * np.log(10 / z0)
def smooth(f, la, lo, R=39.):
    """mean over a disc of R km on the 9 km grid (about one 0.7 deg cell)"""
    n = int(R // 9); from_ = np.zeros_like(f); c = 0; g = np.where(np.isfinite(f), f, np.nan)
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            if (i * i + j * j) * 81 <= R * R: from_ += np.roll(np.roll(g, i, 0), j, 1); c += 1
    return np.where(np.isfinite(from_), from_ / c, np.inf)
res = {}; LR = np.load(sys.argv[2])['land'].astype(float)
for a in sys.argv[3:]:
    nm, LB, _, MP, IM = a.split(':'); L = np.load(LB); Z = np.load(MP); t0 = P(str(L['t0'])); dt = float(L['dt'])
    pts = [(P(p[0]), *p[1:5]) for p in BT[nm.upper()]]; bt = {p[0]: p for p in pts}
    hs = sorted(int(k[5:]) for k in Z.files if k.startswith('mslp_')  and k != 'mslp_000'); T = [t0 + D.timedelta(hours=h) for h in hs]
    glo, gla = L['lon'], L['lat']; GA, GO = np.broadcast_to(gla, (len(glo), len(gla))), np.broadcast_to(glo[:, None], (len(glo), len(gla)))
    n = [round(h * 3600 / dt) for h in hs]; Tl = L['T'][:, -1][n].astype(float); ps = L['ps'][n].astype(float); zs = L['zs']
    gp = ps / 100 * np.exp(9.80616 * zs / (287.04 * (Tl + .00325 * zs))); gu = L['u'][:, -1][n].astype(float); gv = L['v'][:, -1][n].astype(float)
    ra, ro = Z['lat'].astype(float), Z['lon'].astype(float); rp = []
    for h in hs:
        f = np.full(ra.shape, np.inf); f[10:-10, 10:-10] = Z[f'mslp_{h:03d}'][10:-10, 10:-10]; rp.append(f)
    ru = [Z[f'u1_{h:03d}'].astype(float) for h in hs]; rv = [Z[f'v1_{h:03d}'].astype(float) for h in hs]
    ins = lambda p: ra[0, 10] <= p[1] <= ra[0, -11] and ro[10, 0] <= p[2] <= ro[-11, 0]
    k0 = next(k for k, t in enumerate(T) if t in bt and ins(bt[t])); s0 = bt[t0][1:3]
    lf = lambda la, lo: np.nan_to_num(bil(ro[:, 0], ra[0], LR, lo, la)) > .5
    def cross(tr, tt, interp):
        for k in range(1, len(tr)):
            p, q = tr[k - 1], tr[k]
            if np.isfinite(p[0] + q[0]) and not lf(*p[:2]) and lf(*q[:2]):
                if not interp: return (q[0], q[1], tt[k])
                w = next(w for w in np.linspace(0, 1, 101) if lf(p[0] + w * (q[0] - p[0]), p[1] + w * (q[1] - p[1])))
                return (p[0] + w * (q[0] - p[0]), p[1] + w * (q[1] - p[1]), tt[k - 1] + w * (tt[k] - tt[k - 1]))
    ob = [p for p in pts if p[0] >= t0 - D.timedelta(hours=0)]; OL = {i: cross([p[1:3] for p in ob], [p[0] for p in ob], i) for i in (0, 1)}
    I = np.load(IM); o = {}
    def score(trk, U, V, la, lo, z, w10=False, li=0):
        e = [float(dist(b[1], b[2], c[0], c[1])) if (b := bt.get(t)) and np.isfinite(c[0]) else np.nan for t, c in zip(T, trk)]
        r = dict(e=[None if x != x else round(x, 1) for x in e], early=np.nanmean([x for h, x in zip(hs, e) if h <= 12]), track=np.nanmean([x for h, x in zip(hs, e) if 24 <= h <= 72]))
        for h in (48, 72):
            k = hs.index(h); b = bt.get(T[k])
            if not b: continue
            r[f'p{h}'] = trk[k][2] - b[4]; m = dist(trk[k][0], trk[k][1], la, lo) <= 250; w = np.hypot(U[k], V[k])[m].max(); r[f'w{h}'] = float((u10(w, z) if w10 else w) - b[3] * KT)
        c = cross(trk, T, li); r['lf'] = None if not (c and OL[li]) else [round(float(dist(OL[li][0], OL[li][1], c[0], c[1])), 1), round(float(c[0]), 2), round(float(c[1]), 2), str(c[2])[:16]]
        return r
    blank = [(np.nan,) * 3] * k0; seed = bt[T[k0]][1:3]
    g0 = blank + follow(gp, GA, GO, s0)[k0:]; r0 = blank + follow(rp[k0:], ra, ro, seed)
    G = (gu, gv, GA, GO, 84.5); R = (ru, rv, ra, ro, 30.4)
    o['reg0'] = dict(glob=score(g0, *G), reg=score(r0, *R)); o['W1'] = dict(glob=score(g0, *G, w10=True), reg=score(r0, *R, w10=True)); o['L1'] = dict(glob=score(g0, *G, li=1), reg=score(r0, *R, li=1))
    o['T1'] = dict(glob=score(g0, *G), reg=score(follow(rp, ra, ro, s0), *R))
    o['T2'] = dict(glob=score(follow(gp, GA, GO, s0, sub=True), *G), reg=score(follow([smooth(f, ra, ro) for f in rp], ra, ro, s0, sub=True), *R))
    o['T3'] = dict(glob=score(circ(gu, gv, GA, GO, s0), *G), reg=score(circ([x[::3, ::3] for x in ru], [x[::3, ::3] for x in rv], ra[::3, ::3], ro[::3, ::3], s0), *R))
    sm = [smooth(f, ra, ro) for f in rp]                                  # V2 = recommended corrected definition
    def withp(tr, F, la, lo):
        return [(*c[:2], float(np.where(dist(c[0], c[1], la, lo) <= 150, f, np.inf).min())) for c, f in zip(tr, F)]
    o['V2'] = dict(glob=score(withp(circ(gu, gv, GA, GO, s0), gp, GA, GO), *G, w10=True, li=1),
                   reg=score(withp(circ([x[::3, ::3] for x in ru], [x[::3, ::3] for x in rv], ra[::3, ::3], ro[::3, ::3], s0), sm, ra, ro), *R, w10=True, li=1))
    # rain
    lfx = OL[0]; i = lfx[2] + D.timedelta(hours=5.5); day = i.date() + D.timedelta(days=int((i.hour, i.minute) > (8, 30))); ds = [str(x) for x in I['days']]
    e = (D.datetime(day.year, day.month, day.day, 3) - t0).total_seconds() / 3600; o['rain_win'] = [e - 24, e]
    def end_h(x): return (D.datetime.strptime(x, '%Y-%m-%d') + D.timedelta(hours=3) - t0).total_seconds() / 3600
    cand = [(np.nanmean(dmean(I['lon'].astype(float), I['lat'].astype(float), I['rain'][k].T.astype(float))), x) for k, x in enumerate(ds) if 24 <= end_h(x) <= hs[-1]]
    wet = max(cand)[1] if cand else str(day); o['wet_day'] = wet
    for tag, dy in (('', str(day)), ('w', wet)):
      e = end_h(dy)
      if dy in ds and 24 <= e <= hs[-1]:
        obs = dmean(I['lon'].astype(float), I['lat'].astype(float), I['rain'][ds.index(dy)].T.astype(float)); rg = L['rain']
        gl = dmean(glo, gla, (rg[round(e * 3600 / dt)] - rg[round((e - 24) * 3600 / dt)]).astype(float)); ac = lambda h: Z[f'rain_{h:03d}'].astype(float) if h >= 6 else 0 * ra
        near = lambda h: 6 * round(h / 6); lin = lambda h: ac(6 * int(h // 6)) + (h % 6) / 6 * (ac(6 * int(h // 6) + 6) - ac(6 * int(h // 6)) if h % 6 else 0)
        o['rain_near' + tag] = [near(e - 24), near(e)]
        for t, f in (('R0', near), ('R1', lin)):
            A = (lin(e) - lin(e - 24)) if t == 'R1' else ac(near(e)) - ac(near(e - 24)); rr = dmean(ro[:, 0], ra[0], A); ok = np.isfinite(obs + gl + rr); H = ok & (obs >= 64.5)
            c = lambda m: [round(float(np.corrcoef(obs[ok], m[ok])[0, 1]), 3), round(float((m[H] >= 64.5).mean()), 3) if H.any() else 0.0, round(float(m[ok].mean()), 1), int(((m >= 64.5) & ok & ~H).sum())]
            o[t + tag] = dict(glob=c(gl), reg=c(rr), obs_mean=round(float(obs[ok].mean()), 1), nheavy=int(H.sum()), nd=int(ok.sum()))
    res[nm] = o; print(nm, 'done', flush=True)
json.dump(res, open(sys.argv[1], 'w'), indent=1, default=float)
