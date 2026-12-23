"""P-1 / P-2 scoring. Same days, districts and lead for every model; a day missing in one model is dropped for all and counted.
A margin counts as 'better' only when its 95 % interval (block bootstrap, 5-day blocks: rain days are not independent)
excludes zero. Rain: MAE, POD, FAR, ETS at 64.5 and 115.6 mm. Track: error per storm, then storms resampled."""
import numpy as np


def table(f, o, thr):
    ok = np.isfinite(f) & np.isfinite(o); f, o = f[ok] >= thr, o[ok] >= thr
    return np.array([np.sum(f & o), np.sum(~f & o), np.sum(f & ~o), np.sum(~f & ~o)], float)               # hit, miss, false, none


def rates(t):
    a, b, c, d = t; n = t.sum(); r = (a + b) * (a + c) / n if n else np.nan
    q = lambda x, y: float(x / y) if y > 0 else float('nan')
    return dict(pod=q(a, a + b), far=q(c, a + c), ets=q(a - r, a + b + c - r), n_obs=int(a + b))


def _score(F, O, m, thr):
    if m == 'mae': return float(np.nanmean(np.abs(F - O)))
    return rates(table(F, O, thr))[m]


def compare(ours, ref, obs, metric, thr=64.5, nboot=2000, block=5, seed=1):
    """arrays [days, districts]; margin > 0 = ours better"""
    ok = np.isfinite(ours) & np.isfinite(ref) & np.isfinite(obs); day = ok.any(1); A, R, O = (np.where(ok, z, np.nan)[day] for z in (ours, ref, obs)); n = len(O)
    s = -1.0 if metric in ('mae', 'far') else 1.0; f = lambda i: s * (_score(A[i], O[i], metric, thr) - _score(R[i], O[i], metric, thr)); g = np.random.default_rng(seed); nb = int(np.ceil(n / block)); v = []
    for _ in range(nboot):
        st = g.integers(0, max(n - block, 0) + 1, nb); v.append(f((st[:, None] + np.arange(min(block, n))).ravel()[:n]))
    v = np.array(v); v = v[np.isfinite(v)]; lo, hi = np.percentile(v, [2.5, 97.5]) if len(v) >= 100 else (np.nan, np.nan)
    return dict(metric=metric, ours=_score(A, O, metric, thr), ref=_score(R, O, metric, thr), margin=f(np.arange(n)), ci=[float(lo), float(hi)], better=bool(lo > 0), days=n, dropped=int((~day).sum()))


def compare_storms(ours, ref, nboot=2000, seed=1):
    """{storm: mean error km}; margin > 0 = ours better. With < 5 storms the result is reported but never called better."""
    k = [s for s in ours if s in ref]; d = np.array([ref[s] - ours[s] for s in k], float); g = np.random.default_rng(seed); b = d[g.integers(0, len(d), (nboot, len(d)))].mean(1)
    lo, hi = np.percentile(b, [2.5, 97.5]); return dict(margin=float(d.mean()), ci=[float(lo), float(hi)], storms=len(k), better=bool(lo > 0 and len(k) >= 5))


def reliability(states, deadline_h):
    """P-2: share of scheduled cycles with a full product before the deadline. states: list of dict(run, status, finished) - one per
    SCHEDULED cycle, a cycle that never started must be listed with status None."""
    import datetime as dt
    ok = [s['status'] == 'DONE' and (dt.datetime.strptime(s['finished'], '%Y-%m-%dT%H:%MZ') - dt.datetime.strptime(s['run'], '%Y-%m-%dT%H')).total_seconds() / 3600 <= deadline_h for s in states]
    return dict(on_time=sum(ok), scheduled=len(ok), share=sum(ok) / len(ok), pass_=sum(ok) / len(ok) >= 0.95)
