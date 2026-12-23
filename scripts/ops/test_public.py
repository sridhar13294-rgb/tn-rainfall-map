"""P-6. python test_public.py NIVAR_RAIN_NPZ NIVAR_FINAL_SC2 OUT_JSON"""
import copy, datetime as dt, json, math, os, re, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import products as P, public as U
ok = {}
def ck(n, c, i=''): ok[n] = bool(c); print('PASS' if c else 'FAIL', n, i)
fn, sc, out = sys.argv[1:4]; Z = np.load(fn); t0 = dt.datetime(2020, 11, 22, 6); x = dict(run='2020-11-22T06', sources=['ECM', 'GFSM'], credits=['Contains ECMWF open data (CC BY 4.0), modified'], reduced_start=False)
tr = [(r['h'], r['reg'][0], r['reg'][1]) for r in json.load(open(sc))['storms']['Nivar']['rows'] if r['reg'][0]]; cal = json.load(open(HERE + '/track_calib.json')); o = U.write(x, fn, out, tr, cal)
d = o['rain'][2]; v = P.district_day(Z, t0, dt.date.fromisoformat(d['day'])); ck('P-6 districts', len(d['districts']) == 38 and all((a['mm'] is None) == (not np.isfinite(b)) and (a['mm'] is None or abs(a['mm'] - b) <= .051) for a, b in zip(d['districts'], v)))
ck('P-6 taluks', len(d['taluks']) == 285 and all(a['mm'] is not None and a['mm'] >= -1e-6 for a in d['taluks'])); t = json.dumps(o['cyclone']); ck('P-6 no percentages with 5 storms', not re.search(r'\d+ %', t) and o['cyclone']['landfall'] is None and 'only 5 storms' in t)
# exact case: due-west track along 11N at 20 km/h towards a north-south coast at 80E, constant error; crossing latitude is normal(11N, s) once it is over land
S = 100.0; c2 = dict(cases=40, lead_h=[0, 200], mean_err_km=[S * 1.2533] * 2); k = 111.2 * math.cos(math.radians(11)); T = [(h, 11.0, 85 - 20 * h / k) for h in range(0, 31, 6)]; land = lambda a, b: b < 80.0
end = 5 - 20 * T[-1][0] / k; Phi = lambda z: .5 * (1 + math.erf(z / 2 ** .5)); exact = Phi((-end) * k / S); L = U.landfall(T, land, c2, n=20000); ck('P-6 crossing share', abs(L['any'] - exact) <= .02, (round(L['any'], 3), round(exact, 3)))
n = sum(q for a, q in L['where'].items() if a == 'north of Tamil Nadu') / L['any']; ex = 1 - Phi((13.6 - 11) * 111.2 / S); far = sum(L['where'].values()) / L['any']; ck('P-6 where adds up', abs(far - 1) < 1e-9 and n <= ex + .02, (round(n, 4), round(ex, 4)))
r = U.track(T, c2)[3]['radius_km']; g = np.random.default_rng(0).normal(size=(200000, 2)) * S; ck('P-6 circle holds 2/3', abs((np.hypot(*g.T) <= r).mean() - 2 / 3) <= .02, r)
C = U.cyclone(t0, T, land, c2); ck('P-6 percentages with 40 storms', C['calibrated'] and re.search(r'\d+ %', ' '.join(C['text']))); ck('P-6 notice', 'not an official' in o['notice'] and 'India Meteorological Department' in o['notice'])
print('\n'.join(o['cyclone']['text'])); print([a['text'] for a in d['districts'] if a['district'] in ('Chennai', 'Cuddalore')]); print(' '.join(C['text'])); print(os.path.getsize(out) // 1024, 'kB', sum(ok.values()), 'of', len(ok)); sys.exit(0 if all(ok.values()) else 1)
