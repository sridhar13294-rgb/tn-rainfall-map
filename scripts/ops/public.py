"""Public layer: district + taluk rain and cyclone text/map JSON from a run's map file. No website change, nothing is sent.
Rules built in: (1) no 'chance' word or percentage unless a calibration table with enough independent cases is given (MIN_CASES);
(2) rain is a central value plus the spread of NEARBY MODEL POINTS (50 km), which is NOT a probability and is labelled so;
(3) every output says experimental, names the start data, and points to IMD for warnings; (4) no person-safety instruction."""
import datetime as dt, json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import products as P
MIN_CASES = 20
IMD_LINE = 'Experimental model output by MEGAM, not an official forecast or warning. For warnings follow the India Meteorological Department (mausam.imd.gov.in) and the district administration.'
ST = list(json.load(open(P.ROOT + '/data/stations.json')).values())
def hav(a, b, c, d): r = np.radians; return 6371 * 2 * np.arcsin(np.sqrt(np.sin(r(c - a) / 2) ** 2 + np.cos(r(a)) * np.cos(r(c)) * np.sin(r(d - b) / 2) ** 2))
def band(mm): return 'no rain or very little' if mm < 2.5 else 'light to moderate rain' if mm < 64.5 else 'heavy rain' if mm < 115.6 else 'very heavy rain' if mm < 204.5 else 'extremely heavy rain'     # limits: site / IMD classes, see products.CLASSES
def r5(x): return int(5 * round(float(x) / 5)) if x >= 10 else int(round(float(x)))


def rain(Z, t0, day):
    e = dt.datetime(day.year, day.month, day.day, 3); h = (e - t0).total_seconds() / 3600; F = P.acc(Z, h) - P.acc(Z, h - 24); lat, lon = Z['lat'].astype(float), Z['lon'].astype(float)
    v = P.districts(lon[:, 0], lat[0], F); f = P.RGI((lon[:, 0], lat[0]), F, bounds_error=False, fill_value=np.nan); D = []
    for k, n in enumerate(P.GEO['d']):
        c = P.CELLS[P.CELLS[:, 2] == k]; m = np.zeros(F.shape, bool)
        for q in c: m |= hav(q[1], q[0], lat, lon) <= 50
        a = F[m]; lo, hi = (np.percentile(a, [10, 90]) if a.size else (np.nan, np.nan)); x = float(v[k])
        D.append(dict(district=n, mm=None, text=f'{n}: outside the model area.') if not np.isfinite(x) else dict(district=n, mm=round(x, 1), nearby_mm=[r5(lo), r5(hi)], band=band(x), text=f'{n}: {band(x)}, about {r5(x)} mm averaged over the district. Model points within 50 km range from {r5(lo)} to {r5(hi)} mm.'))
    T = {}
    for s in ST: T.setdefault((s['district'], s['taluk']), []).append((s['lon'], s['lat']))
    A = []
    for (d, t), p in sorted(T.items()):
        x = f(np.array(p, float)); x = float(np.nanmean(x)) if np.isfinite(x).any() else None; A.append(dict(district=d, taluk=t, gauges=len(p), mm=None if x is None else round(x, 1), band=None if x is None else band(x)))
    return dict(day=str(day), period=f'08:30 IST {day - dt.timedelta(days=1):%d %b} to 08:30 IST {day:%d %b}', districts=D, taluks=A, taluk_note='Taluk value = model rain at the taluk gauge places; a 9 km model cannot place one thunderstorm in the right taluk.')


def track(tr, calib):
    """tr [(hour, lat, lon)]; calib = dict(cases, lead_h, mean_err_km, model). Circle = radius that would hold 2 of 3 storms if errors are
    equal in all directions and normal: 1.183 x mean error (Rayleigh: mean = 1.2533 s, 2/3 radius = 1.4823 s)."""
    e = lambda h: float(np.interp(h, calib['lead_h'], calib['mean_err_km'])); return [dict(h=h, lat=round(la, 2), lon=round(lo, 2), radius_km=int(round(1.1827 * e(h)))) for h, la, lo in tr]


def landfall(tr, land, calib, n=4000, seed=1):
    """share of shifted copies of the track that cross the coast, and where (district nearest to the crossing). land(lat, lon) -> bool array.
    Each copy keeps one random direction and size (in units of the error at that lead): neighbouring hours err together."""
    g = np.random.default_rng(seed); z = g.normal(size=(n, 2)); h = np.array([q[0] for q in tr], float); f = np.arange(h[0], h[-1] + .01, 1.0); la, lo = (np.interp(f, h, [q[i] for q in tr]) for i in (1, 2)); s = np.interp(f, calib['lead_h'], calib['mean_err_km']) / 1.2533
    A = la + z[:, :1] * s / 111.2; O = lo + z[:, 1:] * s / 111.2 / np.cos(np.radians(la)); L = land(A, O); start = ~L[:, 0]; hit = start & L.any(1); i = L.argmax(1); r = np.arange(n); c = P.CELLS; D = {}
    lat, lon = A[r, i][hit], O[r, i][hit]
    for a, b in zip(lat, lon):
        q = hav(a, b, c[:, 1], c[:, 0]); j = int(q.argmin()); k = P.GEO['d'][int(c[j, 2])] if q[j] <= 40 else ('north of Tamil Nadu' if a > 13.6 else 'Sri Lanka or south of Tamil Nadu' if a < 10.2 else 'outside Tamil Nadu'); D[k] = D.get(k, 0) + 1
    m = max(int(start.sum()), 1); return dict(any=float(hit.sum() / m), where={k: v / m for k, v in sorted(D.items(), key=lambda q: -q[1])}, hours=[float(x) for x in np.percentile(f[i[hit]], [10, 50, 90])] if hit.any() else None)


def words(p): return 'very likely' if p >= .9 else 'likely' if p >= .66 else 'about as likely as not' if p >= .33 else 'unlikely' if p >= .1 else 'very unlikely'     # own scale, printed with the number


def cyclone(t0, tr, land, calib):
    lf = landfall(tr, land, calib); ok = calib['cases'] >= MIN_CASES; C = track(tr, calib); ist = lambda h: f'{t0 + dt.timedelta(hours=h + 5.5):%d %b %H:%M} IST'; e = lambda h: int(round(float(np.interp(h, calib['lead_h'], calib['mean_err_km'])), -1)); T = []
    k = next((i for i in range(1, len(tr)) if land(np.array([tr[i][1]]), np.array([tr[i][2]]))[0]), None)
    if k is None: T.append('In this run the storm does not reach the coast within the forecast period.')
    else: T.append(f'In this run the storm centre reaches the coast near {tr[k][1]:.1f}N {tr[k][2]:.1f}E around {ist(tr[k][0])}.')
    h = tr[k][0] if k else tr[-1][0]; T.append(f'At {h:.0f} hours ahead this model has been wrong by about {e(h)} km on average, so do not read the line as an exact path.')
    if ok: T.append(f"Coast crossing in the period: {words(lf['any'])} ({round(100 * lf['any'])} %). " + '; '.join(f'{a} {round(100 * b)} %' for a, b in list(lf['where'].items())[:4] if b >= .05) + f". Based on {calib['cases']} past storms.")
    else: T.append(f"No landfall percentages are given: the model has been checked on only {calib['cases']} storms, and at least {MIN_CASES} are needed.")
    T.append('Rain and strong wind extend far from the centre.'); return dict(track=C, circle='2 of 3 past errors would fall inside, if errors are equal in all directions', landfall=lf if ok else None, landfall_internal=None if ok else 'computed, withheld', text=T, calibrated=ok)


def write(x, fn, out, tr=None, calib=None):
    Z = np.load(fn); t0 = dt.datetime.strptime(x['run'], '%Y-%m-%dT%H'); R = []; d = t0.date() + dt.timedelta(days=1)
    for _ in range(10):
        try: R.append(rain(Z, t0, d))
        except ValueError: pass
        d += dt.timedelta(days=1)
    o = dict(notice=IMD_LINE, run=x['run'], start='+'.join(x['sources']), credits=x['credits'], rain=R)
    if x.get('reduced_start'): o['data_note'] = 'One of the usual start sources was missing; this run may be less accurate.'
    if tr:
        f = P.RGI((Z['lon'][:, 0].astype(float), Z['lat'][0].astype(float)), Z['land'].astype(float), bounds_error=False, fill_value=0.0); o['cyclone'] = cyclone(t0, tr, lambda a, b: f(np.stack([np.ravel(b), np.ravel(a)], -1)).reshape(np.shape(a)) > .5, calib)
    json.dump(o, open(out + '.tmp', 'w'), indent=1, ensure_ascii=False); os.replace(out + '.tmp', out); return o
