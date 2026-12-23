"""GLR-1 (docs/agents/bc.md part 2): T170 hour-0 storm position for reloc_vo modes. usage: glr1.py LIB.npz OUTDIR MODES(0,2,3)"""
import sys, os, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, HERE + '/../analysis', HERE + '/../../regional']
import mm2, ourens as O, landinit, r5_link as L, vi1, vi2, datetime as D
ROOT = HERE + '/../../..'; C = json.load(open(ROOT + '/data/cyclone/kaggle_cfg/lib84_cand2_sshr.json')); S = dict(C['variants'][0]['set'])
Z = np.load(sys.argv[1]); V3, V2, TT = ([str(x) for x in Z[k]] for k in ('v3', 'v2', 'times')); F3, F2 = Z['f3'], Z['f2']; os.makedirs(sys.argv[2], exist_ok=True)
if os.environ.get("R5_GANA"): S["ana_hr"] = os.environ["R5_GANA"]
M = mm2.Model('T170', 32, 20.0, S)
for nm, t0 in (('Nivar', '2020-11-22T06'), ('Michaung', '2023-12-01T00'), ('Mandous', '2022-12-06T00'), ('Fengal', '2024-11-26T00'), ('Gaja', '2018-11-10T12')):
    k = TT.index(t0); g = D.datetime.strptime(t0, '%Y-%m-%dT%H'); s = [s for s in O.LIBL if s['name'] == nm][0]; p = next((p[1], p[2], p[3]) for p in O.path_of(s) if p[0] >= g)
    for md in [int(x) for x in sys.argv[3].split(',')]:
        M.S['reloc_vo'] = md
        st, cr = M.init({v: F3[k, V3.index(v)] for v in V3}, Z['levs'], Z['lats'], Z['lons'], F2[k, V2.index('surface_pressure')], F2[k, V2.index('geopotential_at_surface')] / 9.80616,
                        F2[k, V2.index('sea_surface_temperature')], F2[k, V2.index('land_sea_mask')], storm=dict(lat=p[0], lon=p[1], vmax_kt=p[2] or 25.0), when=g, **landinit.land_kwargs(F2[k], V2))
        M.build(g); c = L.global_cols(M, st, (70.0, 97.0, 0.0, 25.0)); np.savez(f'{sys.argv[2]}/{nm.lower()}_{md}.npz', **c)
        LA, LO = np.meshgrid(c['lat'], c['lon']); d = vi1.dist_km(LA, LO, p[0], p[1]); sl = c['ps'] * np.exp(9.80616 * c['zs'] / (287.04 * c['T'][-1])) / 100
        i = np.unravel_index(np.where(d < 300, sl, 9e9).argmin(), sl.shape); vt, a, o = vi2.centre(c, p[0], p[1]); q = dict(storm=nm, mode=md, circ_km=round(float(vi1.dist_km(np.array(a), np.array(o), p[0], p[1]))), vt=round(vt, 2), slp_km=round(float(d[i])), slp_depth=round(float(sl[(d > 250) & (d < 350)].mean() - sl[i]), 2), finite=all(np.isfinite(c[x]).all() for x in 'Tquv'))
        for lev in (850, 700, 500):
            pc = .5 * (c['pb'][1:] + c['pb'][:-1]); kk = int(np.argmin(abs(pc.mean((1, 2)) - lev * 100))); z = max(((vi2.vt_mean(c, LA, LO, p[0] + y, p[1] + x, [kk])), y, x) for y in np.arange(-2.4, 2.5, .3) for x in np.arange(-2.4, 2.5, .3)); q[f'c{lev}'] = round(float(np.hypot(z[1], z[2])) * 111)
        print(json.dumps(q), flush=True)
