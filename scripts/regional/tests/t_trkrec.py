"""Stub test of R5_TRKREC: runs the REAL lines of r5_run.py (cut out by their markers) on synthetic pressure fields."""
import os, sys, json, re, copy, textwrap, numpy as np
HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); SRC = open(HERE + '/r5_run.py').read()
init = SRC[SRC.index("TRKREC = None"):SRC.index("STEER = os.environ")]; body = SRC[SRC.index("        ok = bool(np.isfinite(ps).all()); ii, jj"):SRC.index("        res.update(rec=rec, wiring=wiring)")]
body_off = re.sub(r"        if TRKREC is not None:.*?(?=        rec\.append)", "", body, flags=re.S); assert body_off != body and 'trk_lat' not in body_off
code = lambda b: compile(textwrap.dedent(b), 'r5_run-lines', 'exec')
lon = 75 + np.arange(206) * 9 / 111.2 / np.cos(np.radians(12.66)); lat = 5 + np.arange(188) * 9 / 111.2; LON, LAT = np.meshgrid(lon, lat, indexing='ij'); nx, ny = LON.shape
nd = np.minimum(np.minimum(np.arange(nx), nx - 1 - np.arange(nx))[:, None], np.minimum(np.arange(ny), ny - 1 - np.arange(ny))[None, :]); inn = nd >= 5
def field(la, lo, deep, la2, lo2, deep2):
    g = lambda a, o, w: np.exp(-(((LON - o) * np.cos(np.radians(12))) ** 2 + (LAT - a) ** 2) * (111.2 / w) ** 2)
    return 101000. - deep * g(la, lo, 120) - deep2 * g(la2, lo2, 120)
def run(option, start, vx=-6.0, vy=5.3, hours=72, name='Nivar', t0='2020-11-22T06', nanat=None, body=body):
    os.environ.pop('R5_TRKREC', None)
    if option: os.environ['R5_TRKREC'] = '1'
    ns = dict(os=os, json=json, np=np, HERE=HERE, LB=dict(storm=np.array(name), t0=np.array(t0)), LAT=LAT, LON=LON, inn=inn, Mi=lambda s: 1.0, m0=1.0, s=dict(mflux=0.0), dtp=252.0, cr=dict(rain=np.zeros((nx, ny))),
              u1=np.zeros((nx, ny)), v1=np.zeros((nx, ny)), time=__import__('time'), t0=0.0, rec=[], print=lambda *a, **k: None)
    exec(code(init), ns)
    if option and start is not None: ns['TRKREC'] = start
    la, lo = (7.8, 86.1) if start is None else start; pos = []
    for h in range(1, hours + 1):
        a = la + vy * 3600 * h / 111200; o = lo + vx * 3600 * h / 111200 / np.cos(np.radians(a)); ps = field(a, o, 600., a - 2.6, o - 2.6, 1500.);
        if nanat == h: ps[50, 50] = np.nan
        before = ps.copy(); ns.update(ps=ps, i=round(h * 3600 / 252) - 1); exec(code(body), ns); assert np.array_equal(ps, before, equal_nan=True); pos.append((a, o))
    return ns['rec'], pos
off, pos = run(False, None); r0, _ = run(False, None, body=body_off)
st = lambda R: [{k: v for k, v in r.items() if k != 'wall'} for r in R]
print('(i) unset identical to code without the option:', st(off) == st(r0), 'keys', sorted(off[0]) == sorted(r0[0]))
on, pos = run(True, None); d = [np.hypot(r['trk_lat'] - a, (r['trk_lon'] - o) * np.cos(np.radians(a))) * 111.2 for r, (a, o) in zip(on, pos) if a < 19 and o > 76]
dm = [np.hypot(r['lat'] - a, (r['lon'] - o) * np.cos(np.radians(a))) * 111.2 for r, (a, o) in zip(on, pos)]
print('(ii) storm 8 m/s + deeper low 400 km away: hours inside', len(d), 'max distance km %.1f' % max(d), '| domain minimum median km %.0f' % np.median(dm), '| other values unchanged', [{k: v for k, v in r.items() if not k.startswith('trk')} for r in st(on)] == st(off))
out, _ = run(True, (18.5, 77.0), hours=48); print('(iii) leaves the domain: no exception, records', len(out), 'last', out[-1].get('trk_lat'), out[-1].get('trk_lon'))
o2, _ = run(True, (3.0, 88.0), vx=0, vy=8, hours=24); print('      starts outside (3.0N): first hour with a centre', next((k + 1 for k, r in enumerate(o2) if 'trk_lat' in r), None))
o3, _ = run(True, None, nanat=10, hours=12); print('      NaN in the pressure field: finite flag', [r['finite'] for r in o3][8:11])
