"""Score R4a (registered 13 Dec 09:40 IST) from the r4_cases.py output json.
(a) at some output in days 7-10 (h 168..240): min surface pressure <= 965 hPa AND max lowest-level wind >= 40 m/s (same output)
(b) centre (pressure minimum) drift <= 300 km: scored strictly as the LARGEST displacement from the start centre at any
    output (periodic distance); the day-10 displacement is reported too
(c) |change of total water (vapour + cloud water) - (evaporation - precipitation)| <= 1 % of total precipitation
(d) dry mass change <= 1e-10 relative; all outputs finite and the run reached 240 h."""
import json, sys, math
R = json.load(open(sys.argv[1])); rec = R['rec']; A = R['args']; L = A['n'] * A['dx'] / 1e3
r0 = rec[0]
def dist(a, b):
    dx = (a['x_km'] - b['x_km'] + L / 2) % L - L / 2; dy = (a['y_km'] - b['y_km'] + L / 2) % L - L / 2
    return math.hypot(dx, dy)
late = [r for r in rec if 168.0 <= r['h'] <= 240.0]
a_ok = any(r['ps_min'] <= 965.0 and r['wmax'] >= 40.0 for r in late)
dmax = max(dist(r, r0) for r in rec); dend = dist(rec[-1], r0)
last = rec[-1]
dW = (last['vap'] + last['cld']) - (r0['vap'] + r0['cld']); EP = (last['evap'] - r0['evap']) - (last['rain'] - r0['rain'])
P = last['rain'] - r0['rain']; werr = abs(dW - EP) / max(P, 1e-9)
dm = abs(last['mu'] - r0['mu']) / abs(r0['mu'] + 1e-30)
fin = all(r['finite'] for r in rec) and last['h'] >= 240.0 - 1e-6
out = dict(a=a_ok, ps_min_late=min((r['ps_min'] for r in late), default=None), wmax_late=max((r['wmax'] for r in late), default=None),
           b=dmax <= 300.0, drift_max_km=dmax, drift_end_km=dend, c=werr <= 0.01, water_err_frac=werr, dW=dW, E_minus_P=EP, P=P,
           d=(dm <= 1e-10) and fin, dmass_rel=dm, reached_h=last['h'])
out['PASS'] = out['a'] and out['b'] and out['c'] and out['d']
print(json.dumps(out, indent=1))
