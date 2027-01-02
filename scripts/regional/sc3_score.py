"""SC-3 score (22 Dec): registered R5b definitions ('R') and corrected ones ('S') side by side, for any candidate directory.

usage: sc3_score.py OUT.json CAND BASE [LBDIR ...] [--land land_ref.npz] [--rain data/cases] [--storms A,B]
  CAND / BASE = DIR:PREFIX[+DIR2:PREFIX2 ...]  (files DIR/PREFIX_<storm>.json and ..._rain.npz; the first one that exists wins)
  --land      = the one fixed coast for all runs (default land_ref_era5.npz, 2 Jan 2027: leaving it out changed landfall errors by up to 58 km); 'own' = each run's own mask.
  LBDIR       = directories holding lb_<storm>.npz; the file whose start time t0 equals the run's t0 is used.
BASE may be '-' (candidate against the global model only).

S definitions (docs/agents/verify.md, 22 Dec): both models start the search from the best track at the last 6-hourly time before
the storm is inside the 9 km box (t0 when it starts inside); centre = largest mean lowest-level tangential wind 75-300 km within
250 km of the previous centre, lost when that wind is <= 0; pressure = lowest MSLP within 150 km of it, 9 km field first averaged
over 39 km (one global cell); wind = maximum within 250 km reduced to 10 m (neutral log profile, Charnock 0.018); landfall =
coast crossing interpolated on the 6 h segment, coast reference as SC-2; rain = exact 03-03 UTC day (6-hourly totals interpolated),
on the landfall day and on the wettest TN day of the IMD file inside the run; hits, false alarms and threat score at 64.5 mm."""
import sys, json, os, math, argparse, datetime as D, numpy as np
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'); KT = 1852 / 3600; Z_GLOB, Z_REG = 84.5, 30.4
P = lambda s: D.datetime.strptime(s, '%Y-%m-%dT%H')
GEO = json.load(open(ROOT + '/data/geo.json')); CE = np.array([c[:3] for c in GEO['cells']], float); ND = len(GEO['d'])
BTL = json.load(open(ROOT + '/data/cyclone/ibtracs_bob.json'))


def best_track(name, t0, sid=None):
    c = [x for x in BTL if (x['sid'] == sid if sid else x['name'] == name.upper())]
    c = [x for x in c if any(p[0] == t0 for p in x['pts'])] or c
    if len(c) != 1: raise SystemExit(f'{name} {t0}: {len(c)} best tracks')
    return [(P(p[0]), *p[1:5]) for p in c[0]['pts']]


def dist(a, b, c, d):
    k = math.pi / 180; y = (np.asarray(c) - a) * k; x = (np.asarray(d) - b) * k
    return 12742.0 * np.arcsin(np.sqrt(np.sin(y / 2) ** 2 + np.cos(np.asarray(a) * k) * np.cos(np.asarray(c) * k) * np.sin(x / 2) ** 2))


def bil(lon, lat, F, x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    i = np.clip(np.searchsorted(lon, x) - 1, 0, len(lon) - 2); j = np.clip(np.searchsorted(lat, y) - 1, 0, len(lat) - 2)
    a = (x - lon[i]) / (lon[i + 1] - lon[i]); b = (y - lat[j]) / (lat[j + 1] - lat[j]); W = lambda w, f: np.where(w == 0, 0.0, w * f)
    r = W((1 - a) * (1 - b), F[i, j]) + W(a * (1 - b), F[i + 1, j]) + W((1 - a) * b, F[i, j + 1]) + W(a * b, F[i + 1, j + 1])
    return np.where((x < lon[0]) | (x > lon[-1]) | (y < lat[0]) | (y > lat[-1]), np.nan, r)


def dmean(lon, lat, F, reg=False):
    if reg:                                                                # registered interpolation: a cell is lost when any neighbour is missing, even with zero weight
        from scipy.interpolate import RegularGridInterpolator as RGI
        v = RGI((lon, lat), F, bounds_error=False, fill_value=np.nan)(CE[:, :2])
    else: v = bil(lon, lat, F, CE[:, 0], CE[:, 1])
    out = np.full(ND, np.nan)
    for k in range(ND):
        q = v[(CE[:, 2] == k) & np.isfinite(v)]
        if q.size: out[k] = q.mean()
    return out


def lowest(F, la, lo, seed, r=250.):
    out = []; c = seed
    for f in F:
        g = np.where(dist(c[0], c[1], la, lo) <= r, f, np.inf)
        if not np.isfinite(g).any(): out.append((np.nan,) * 3); continue
        i, j = np.unravel_index(g.argmin(), g.shape); c = (float(la[i, j]), float(lo[i, j])); out.append((*c, float(f[i, j])))
    return out


def circ(U, V, la, lo, seed, r=250.):
    out = []; c = seed; a0, a1, o0, o1 = la.min() + .8, la.max() - .8, lo.min() + .8, lo.max() - .8
    for u, v in zip(U, V):
        best = (0.0, None, None)
        for st, h in ((.25, 9), (.08, 3)):
            b = c if st == .25 else best[1:]
            if b[0] is None: break
            for i in range(-h, h + 1):
                for j in range(-h, h + 1):
                    a, o = b[0] + i * st, b[1] + j * st
                    if dist(c[0], c[1], a, o) > r or not (a0 < a < a1 and o0 < o < o1): continue
                    X = (lo - o) * math.cos(math.radians(a)); Y = la - a; R = np.hypot(X, Y); m = (R > .674) & (R <= 2.7)
                    if m.sum() < 8: continue
                    s = float(((v[m] * X[m] - u[m] * Y[m]) / R[m]).mean())
                    if s > best[0]: best = (s, a, o)
        if best[1] is None: out.append((np.nan,) * 3); continue
        c = best[1:]; out.append((*c, np.nan))
    return out


def u10(w, z, ch=0.018):
    w = np.maximum(w, .1); z0 = 1e-4
    for _ in range(30): us = .4 * w / np.log(z / z0); z0 = 1.5e-5 * .11 / np.maximum(us, .01) + ch * us ** 2 / 9.81
    return us / .4 * np.log(10 / z0)


def smooth(f, R=39.):
    n = int(R // 9); s = np.zeros_like(f); c = 0
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            if (i * i + j * j) * 81 <= R * R: s += np.roll(np.roll(f, i, 0), j, 1); c += 1
    return s / c                                                           # inf (boundary zone) stays inf


class Truth:
    def __init__(s, name, t0, land, rlon, rlat, raindir, sid=None):
        s.pts = best_track(name, t0, sid); s.bt = {p[0]: p for p in s.pts}; s.t0 = P(t0)
        s.on = lambda la, lo: bool(np.nan_to_num(bil(rlon, rlat, land, lo, la)) > .5)
        ob = [p for p in s.pts if p[0] >= s.t0]; i0 = s.pts.index(ob[0]); ob = s.pts[max(i0 - 1, 0):]                       # registered: segment ending at or after t0
        s.lf = {i: s.cross([p[1:3] for p in ob], [p[0] for p in ob], i) for i in (0, 1)}
        f = [d for d in sorted(os.listdir(raindir)) if (d == sid if sid else d.startswith(f'{name.lower()}_{t0[:4]}')) and os.path.exists(f'{raindir}/{d}/imd_rain.npz')]
        s.I = np.load(f'{raindir}/{f[0]}/imd_rain.npz') if f else None
    def cross(s, tr, tt, interp):
        for k in range(1, len(tr)):
            p, q = tr[k - 1], tr[k]
            if np.isfinite(p[0] + q[0]) and not s.on(*p[:2]) and s.on(*q[:2]):
                if not interp: return (q[0], q[1], tt[k])
                w = next(w for w in np.linspace(0, 1, 101) if s.on(p[0] + w * (q[0] - p[0]), p[1] + w * (q[1] - p[1])))
                return (p[0] + w * (q[0] - p[0]), p[1] + w * (q[1] - p[1]), tt[k - 1] + w * (tt[k] - tt[k - 1]))


def one(T, trk, hs, U, V, la, lo, z, S):
    e = [float(dist(b[1], b[2], c[0], c[1])) if (b := T.bt.get(T.t0 + D.timedelta(hours=h))) and np.isfinite(c[0]) else np.nan for h, c in zip(hs, trk)]
    sel = lambda a, b: [x for h, x in zip(hs, e) if a <= h <= b and x == x]
    r = dict(e=[None if x != x else round(x, 1) for x in e], early=np.mean(sel(6, 12)) if sel(6, 12) else None, track=np.mean(sel(24, 72)) if sel(24, 72) else None, n=len(sel(24, 72)))
    for h in (48, 72):
        b = T.bt.get(T.t0 + D.timedelta(hours=h))
        if h not in hs or not b or b[4] is None: continue
        k = hs.index(h)
        if not np.isfinite(trk[k][0]): continue
        w = float(np.hypot(U[k], V[k])[dist(trk[k][0], trk[k][1], la, lo) <= 250].max())
        r[f'p{h}'] = trk[k][2] - b[4]; r[f'w{h}'] = float(u10(w, z) if S else w) - b[3] * KT
    c = T.cross(trk, [T.t0 + D.timedelta(hours=h) for h in hs], int(S)); o = T.lf[int(S)]
    r['lf_at'] = None if c is None else [round(float(c[0]), 2), round(float(c[1]), 2), str(c[2])[:16]]
    r['landfall'] = float(dist(o[0], o[1], c[0], c[1])) if c and o else None
    end = T.t0 + D.timedelta(hours=hs[-1]); ob_in = o is not None and o[2] <= end
    r['lf_state'] = 'made' if c and ob_in else 'missed' if ob_in else 'extra' if c else 'none due'
    if c and 5.8 <= c[0] <= 10.0 and 79.6 <= c[1] <= 82.0: r['lf_state'] += ', Sri Lanka'
    return r


def rain(T, hs, lon, lat, tot, S, dy):
    """tot(h) accumulated rain map at hour h (exact or nearest map); returns skill on IMD day dy"""
    if T.I is None or dy is None: return None
    ds = [str(x) for x in T.I['days']]; e = (D.datetime.strptime(dy, '%Y-%m-%d') + D.timedelta(hours=3) - T.t0).total_seconds() / 3600
    if dy not in ds or e < 24 or e > hs[-1]: return None
    obs = dmean(T.I['lon'].astype(float), T.I['lat'].astype(float), T.I['rain'][ds.index(dy)].T.astype(float), not S); m = dmean(lon, lat, tot(e) - tot(e - 24), not S)
    ok = np.isfinite(obs + m); H = ok & (obs >= 64.5); M = ok & (m >= 64.5); h = int((H & M).sum()); fa = int((M & ~H).sum())
    return dict(day=dy, corr=float(np.corrcoef(obs[ok], m[ok])[0, 1]), hit=h / max(int(H.sum()), 1), hits=h, false=fa, heavy=int(H.sum()),
                ts=h / max(int((H | M).sum()), 1) if (H | M).any() else None, mean=float(m[ok].mean()), obs=float(obs[ok].mean()))


def score(name, run, maps, lbf, land, raindir):
    L = np.load(lbf); Z = np.load(maps); t0 = str(L['t0']); dt = float(L['dt']); J = json.load(open(run)); ra, ro = Z['lat'].astype(float), Z['lon'].astype(float)
    land = Z['land'].astype(float) if land is None else land
    T = Truth(name, t0, land, ro[:, 0], ra[0], raindir, str(L['sid']) if 'sid' in L.files else None); glo, gla = L['lon'].astype(float), L['lat'].astype(float)
    GA, GO = np.broadcast_to(gla, (len(glo), len(gla))), np.broadcast_to(glo[:, None], (len(glo), len(gla)))
    hs = sorted(int(k[5:]) for k in Z.files if k.startswith('mslp_') and k != 'mslp_000'); n = [round(h * 3600 / dt) for h in hs]
    Tl = L['T'][:, -1][n].astype(float); zs = L['zs']; gp = L['ps'][n].astype(float) / 100 * np.exp(9.80616 * zs / (287.04 * (Tl + .00325 * zs)))
    gu, gv = L['u'][:, -1][n].astype(float), L['v'][:, -1][n].astype(float); rp = []
    for h in hs: f = np.full(ra.shape, np.inf); f[10:-10, 10:-10] = Z[f'mslp_{h:03d}'][10:-10, 10:-10]; rp.append(f)
    ru, rv = [Z[f'u1_{h:03d}'].astype(float) for h in hs], [Z[f'v1_{h:03d}'].astype(float) for h in hs]
    tt = [T.t0 + D.timedelta(hours=h) for h in hs]; ins = lambda p: ra[0, 10] <= p[1] <= ra[0, -11] and ro[10, 0] <= p[2] <= ro[-11, 0]
    k0 = next(k for k, t in enumerate(tt) if t in T.bt and ins(T.bt[t])); bl = [(np.nan,) * 3] * k0
    s0 = next(p[1:3] for p in T.pts if p[0] >= T.t0); G = (gu, gv, GA, GO, Z_GLOB); R = (ru, rv, ra, ro, Z_REG)
    o = dict(t0=t0, hours=hs[-1], finite=all(r['finite'] for r in J['rec']), complete=max(r['h'] for r in J['rec']) >= hs[-1] - .5, budget=max(r['budget'] for r in J['rec']))
    lf0 = T.lf[0]; i = lf0[2] + D.timedelta(hours=5.5) if lf0 else None; day = str(i.date() + D.timedelta(days=int((i.hour, i.minute) > (8, 30)))) if i else None; wet = None
    if T.I is not None:
        end = lambda x: (D.datetime.strptime(x, '%Y-%m-%d') + D.timedelta(hours=3) - T.t0).total_seconds() / 3600
        c = [(np.nanmean(dmean(T.I['lon'].astype(float), T.I['lat'].astype(float), T.I['rain'][k].T.astype(float))), str(x)) for k, x in enumerate(T.I['days']) if 24 <= end(str(x)) <= hs[-1]]; wet = max(c)[1] if c else None
    grt = lambda h: L['rain'][round(h * 3600 / dt)].astype(float); m6 = lambda h: Z[f'rain_{h:03d}'].astype(float) if h >= 6 else np.zeros(ra.shape)
    near = lambda h: m6(min(6 * round(h / 6), hs[-1])); lin = lambda h: m6(6 * int(h // 6)) if h % 6 == 0 else m6(6 * int(h // 6)) + (h % 6) / 6 * (m6(6 * int(h // 6) + 6) - m6(6 * int(h // 6)))
    rs0 = T.bt[tt[k0]][1:3]; o['R'] = dict(glob=one(T, bl + lowest(gp, GA, GO, s0)[k0:], hs, *G, False), reg=one(T, bl + lowest(rp[k0:], ra, ro, rs0), hs, *R, False))
    sd = T.bt.get(tt[k0] - D.timedelta(hours=6), T.bt[tt[k0]])[1:3]; sm = [smooth(f) for f in rp]
    wp = lambda tr, F, la, lo: [(*c[:2], float(np.where(dist(c[0], c[1], la, lo) <= 150, f, np.inf).min()) if np.isfinite(c[0]) else np.nan) for c, f in zip(tr, F)]
    q = slice(None, None, 3); rc = [x[q, q] for x in ru], [x[q, q] for x in rv]
    o['S'] = dict(glob=one(T, bl + wp(circ(gu[k0:], gv[k0:], GA, GO, sd), gp[k0:], GA, GO), hs, *G, True), reg=one(T, bl + wp(circ(rc[0][k0:], rc[1][k0:], ra[q, q], ro[q, q], sd), sm[k0:], ra, ro), hs, *R, True))
    for t, lon, lat, near_, ex in (('glob', glo, gla, grt, grt), ('reg', ro[:, 0], ra[0], near, lin)):
        o['R'][t]['rain'] = rain(T, hs, lon, lat, near_, False, day); o['S'][t]['rain'] = rain(T, hs, lon, lat, ex, True, day); o['S'][t]['wet'] = rain(T, hs, lon, lat, ex, True, wet)
    return o


def paired(a, b):
    """a, b lists (None = missing): n, means, mean diff, t interval 95 %, p"""
    from scipy import stats
    x = np.array([(p, q) for p, q in zip(a, b) if p is not None and q is not None and np.isfinite(p) and np.isfinite(q)], float)
    if len(x) < 2: return None
    d = x[:, 0] - x[:, 1]; se = d.std(ddof=1) / len(d) ** .5; h = stats.t.ppf(.975, len(d) - 1) * se
    return dict(n=len(d), se2=2 * se, a=x[:, 0].mean(), b=x[:, 1].mean(), diff=d.mean(), lo=d.mean() - h, hi=d.mean() + h, p=float(stats.ttest_1samp(d, 0).pvalue) if se > 0 else 1.0)


def val(o, d, t, k):
    r = o[d][t]
    if k in ('early', 'track', 'landfall'): return r.get(k)
    if k[0] in 'pw' and k[1:] in ('48', '72'): return None if r.get(k) is None else abs(r[k])
    g, f = k.split('.'); return None if not r.get(g) else r[g][f]
KEYS = ('track', 'early', 'p48', 'p72', 'w48', 'w72', 'landfall', 'rain.corr', 'rain.hit', 'wet.corr', 'wet.hit', 'wet.ts', 'wet.false')


def files(spec, storm):
    for s in spec.split('+'):
        d, p = s.rsplit(':', 1); f = f'{d}/{p}_{storm.lower()}'
        if os.path.exists(f + '.json') and os.path.exists(f + '_rain.npz'): return f + '.json', f + '_rain.npz'


def main():
    a = argparse.ArgumentParser(); a.add_argument('out'); a.add_argument('cand'); a.add_argument('base'); a.add_argument('lb', nargs='+'); a.add_argument('--land', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'land_ref_era5.npz')); a.add_argument('--rain', default=ROOT + '/data/cases'); a.add_argument('--storms')
    a = a.parse_args(); land = np.load(a.land)['land'].astype(float) if a.land != 'own' else None; res = {}
    names = a.storms.split(',') if a.storms else sorted({f[len(s.rsplit(':', 1)[1]) + 1:-5] for s in a.cand.split('+') for f in os.listdir(s.rsplit(':', 1)[0]) if f.startswith(s.rsplit(':', 1)[1] + '_') and f.endswith('.json') and files(a.cand, f[len(s.rsplit(':', 1)[1]) + 1:-5])})
    for nm in names:
        out = {}
        for tag, spec in (('cand', a.cand), ('base', a.base)):
            f = None if spec == '-' else files(spec, nm)
            if not f: continue
            t0 = json.load(open(f[0]))['t0']; lb = [x for d in a.lb if os.path.exists(x := f'{d}/lb_{nm.lower()}.npz') and str(np.load(x)['t0']) == t0]
            if not lb: print(nm, tag, 'no global file with start', t0); continue
            out[tag] = score(nm, *f, lb[0], land, a.rain)
        if 'cand' not in out: continue
        if 'base' in out and (out['base']['t0'], out['base']['hours']) != (out['cand']['t0'], out['cand']['hours']): print('WARNING', nm, 'start or length differ:', out['base']['t0'], out['base']['hours'], out['cand']['t0'], out['cand']['hours'])
        res[nm] = out
    summ = {}
    for d in ('R', 'S'):
        for k in KEYS:
            if d == 'R' and k.startswith('wet'): continue
            c = [val(res[s]['cand'], d, 'reg', k) for s in res]; g = [val(res[s]['cand'], d, 'glob', k) for s in res]; b = [val(res[s]['base'], d, 'reg', k) if 'base' in res[s] else None for s in res]
            summ[f'{d}.{k}'] = dict(cand=c, base=b, glob=g, vs_base=paired(c, b), vs_glob=paired(c, g))
    json.dump(dict(cand=a.cand, base=a.base, storms=res, summary=summ), open(a.out, 'w'), indent=1, default=float)
    f = lambda v: ' '.join('   -  ' if x is None else f'{x:6.2f}' if abs(x) < 10 else f'{x:6.0f}' for x in v); pf = lambda p: 'n<2' if not p else f"{p['diff']:+.2f} [{p['lo']:+.2f}, {p['hi']:+.2f}] n={p['n']}"
    print('storms:', ' '.join(res)); print('R = registered definitions, S = SC-3; difference = candidate minus reference, 95 % paired t interval')
    for k, v in summ.items(): print(f'{k:12s} cand {f(v["cand"])} | base {f(v["base"])} | glob {f(v["glob"])} | vs base {pf(v["vs_base"])} | vs glob {pf(v["vs_glob"])}')
    for d in 'RS':
        for t, tg in (('cand', 'reg'), ('base', 'reg'), ('cand', 'glob')): print(d, 'landfall', t if tg == 'reg' else 'global', [res[s][t][d][tg]['lf_state'] if t in res[s] else '-' for s in res])


if __name__ == '__main__': main()
