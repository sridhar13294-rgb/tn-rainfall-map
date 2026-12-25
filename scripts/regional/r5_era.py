"""ERB-1 (25 Dec): draw the 9 km model's driving data to ERA5 - a DIAGNOSTIC (perfect-driver test), never a forecast option.
usage: python r5_era.py LB_IN.npz ERA5_CASE.npz LB_OUT.npz"""
import sys, datetime as dt, numpy as np
P = np.array([200., 300., 500., 700., 850., 925.]) * 100.0                          # ERA5 case-file levels, top first


def bil(la, lo, F, LA, LO):
    fy, fx = np.interp(LA, la, np.arange(len(la))), np.interp(LO, lo, np.arange(len(lo))); j = np.clip(fy.astype(int), 0, len(la) - 2); i = np.clip(fx.astype(int), 0, len(lo) - 2); wy, wx = fy - j, fx - i
    return (1 - wy) * (1 - wx) * F[..., j, i] + (1 - wy) * wx * F[..., j, i + 1] + wy * (1 - wx) * F[..., j + 1, i] + wy * wx * F[..., j + 1, i + 1]


def levels(F, lp):
    """F [nz, x, y] on ln p lp [nz, x, y] (top first) -> the six levels"""
    o = []
    for x in np.log(P):
        k = np.clip((lp < x).sum(0) - 1, 0, lp.shape[0] - 2)[None]; g = lambda a: (np.take_along_axis(a, k, 0)[0], np.take_along_axis(a, k + 1, 0)[0]); (l0, l1), (f0, f1) = g(lp), g(F); w = np.clip((x - l0) / (l1 - l0), 0, 1); o.append((1 - w) * f0 + w * f1)
    return np.stack(o)


def back(D, lp):
    """difference on the six levels -> model levels: linear in ln p, held below 925 hPa, linear to zero from 200 to 100 hPa"""
    x = np.log(P); k = np.clip(np.searchsorted(x, lp) - 1, 0, 4); w = np.clip((lp - x[k]) / (x[k + 1] - x[k]), 0, 1); f = (1 - w) * np.take_along_axis(D, k, 0) + w * np.take_along_axis(D, k + 1, 0)
    return f * np.clip((np.exp(lp) - 1e4) / 1e4, 0, 1)


def slp(ps, T, zs):
    """sea-level pressure from the lowest layer temperature (standard lapse rate)"""
    t = T[-1] + 0.0065 * 0.5 * zs; return ps * np.exp(9.80665 * zs / (287.04 * t))


def main(fi, fe, fo, scale=1.0):
    Z = np.load(fi, allow_pickle=True); L = {k: Z[k] for k in Z.files}; E = np.load(fe, allow_pickle=True); d = float(L['dt']); t0 = dt.datetime.strptime(str(L['t0']), '%Y-%m-%dT%H')
    et = {str(t): n for n, t in enumerate(E['times'])}; dec = lambda k, n: E[k + ''][n] * float(E[k + '__scale']) + float(E[k + '__off'])
    raw = {k: E[k] for k in [f'{v}{int(p / 100)}' for v in 'uvtq' for p in P] + ['msl']}; sc = {k: (float(E[k + '__scale']), float(E[k + '__off'])) for k in raw}
    qk = 'q850'; f = 1e-3 if np.nanmean(raw[qk][0] * sc[qk][0] + sc[qk][1]) > 0.5 else 1.0                    # case files hold q in g/kg
    sc = {k: (a * f, b * f) if k[0] == 'q' else (a, b) for k, (a, b) in sc.items()}
    LO, LA = np.meshgrid(L['lon'].astype(float), L['lat'].astype(float), indexing='ij'); el, eo = E['lat'].astype(float), E['lon'].astype(float); zs = np.asarray(L['zs'], float); N = len(L['ps']); st = round(21600 / d)
    era = lambda k, n: bil(el, eo, raw[k][n] * sc[k][0] + sc[k][1], LA, LO); src = {'u': L['u'].copy(), 'v': L['v'].copy(), 'T': L['T'].copy(), 'q': L['q'].copy(), 'ps': L['ps'].copy()}
    lpf = lambda ps: np.log(np.maximum(.5 * ((L['Ak'][1:] + L['Ak'][:-1])[:, None, None] + (L['Bk'][1:] + L['Bk'][:-1])[:, None, None] * ps[None]), 1.0))
    def diff(m):
        tm = (t0 + dt.timedelta(hours=6 * m)).strftime('%Y%m%d%H'); n = m * st
        if tm not in et or n >= N: return None
        ps = src['ps'][n].astype(float); lp = lpf(ps); ms = era('msl', et[tm]); ms = ms * 100 if ms.mean() < 2000 else ms; o = {'lps': 0.0}; tgt = {v: np.stack([era(f'{v.lower()}{int(p / 100)}', et[tm]) for p in P]) for v in 'uvTq'}
        for v in 'uvTq': o[v] = tgt[v] - levels(src[v][n].astype(float), lp)
        for _ in range(4):                                       # the 6 levels and the model levels are not each other's inverse: put the remainder back in
            T_ = src['T'][n] + back(o['T'], lp); o['lps'] = np.log(ms / slp(ps, T_, zs)); l2 = lpf(ps * np.exp(o['lps']))
            for v in 'uvTq': o[v] = o[v] + tgt[v] - levels(src[v][n] + back(o[v], lp), l2)
        return {k: scale * x for k, x in o.items()}
    D = [diff(m) for m in range((N - 1) // st + 1)]; assert D[0] is not None, 'ERA5 file does not hold the start time'
    miss = [6 * m for m, x in enumerate(D) if x is None]; last = max(m for m, x in enumerate(D) if x is not None); D = [x if x is not None else D[last] for x in D]; assert not [h for h in miss if h < 6 * last], miss
    for n in range(N):
        m = min(n // st, len(D) - 1); w = (n - m * st) / st if m + 1 < len(D) else 0.0; a, b = D[m], D[min(m + 1, len(D) - 1)]; mix = lambda k: (1 - w) * a[k] + w * b[k]; ps = src['ps'][n].astype(float); lp = lpf(ps)
        for v in 'uvTq':
            x = src[v][n] + back(mix(v), lp); L[v][n] = np.maximum(x, 1e-7) if v == 'q' else x
        L['ps'][n] = ps * np.exp(mix('lps'))
    np.savez(fo, **L, erb=np.array(1)); print('saved', fo, 'ERA5 differences at', len(D) - len(miss), 'times, held after', 6 * last, 'h; mean |du| 850 hPa %.2f m/s' % np.mean([np.abs(x['u'][4]).mean() for x in D]))
    return D


if __name__ == '__main__':
    main(*sys.argv[1:4])
