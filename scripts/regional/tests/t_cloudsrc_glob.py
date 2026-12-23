"""U1 global: T42, 2 h (6 steps), Michaung start. python3 t_cloudsrc_glob.py CODE_ROOT LIB.npz OUT.npz '{"options": ..}' """
import sys, os, json, numpy as np, datetime as D
R = sys.argv[1]; sys.path[:0] = [R + '/scripts/cyclone/mm', R + '/scripts/cyclone/analysis', R + '/scripts/regional']
import jax, jax.numpy as jnp, mm2, landinit
S = dict(json.load(open(R + '/data/cyclone/kaggle_cfg/lib84_cand2_sshr.json'))['variants'][0]['set'], **json.loads(sys.argv[4]))
Z = np.load(sys.argv[2]); V3, V2, TT = ([str(x) for x in Z[k]] for k in ('v3', 'v2', 'times')); k = TT.index('2023-12-01T00'); F3, F2 = Z['f3'][k], Z['f2'][k]; g = D.datetime(2023, 12, 1)
M = mm2.Model('T42', 32, 20.0, S)
st, cr = M.init({v: F3[V3.index(v)] for v in V3}, Z['levs'], Z['lats'], Z['lons'], F2[V2.index('surface_pressure')], F2[V2.index('geopotential_at_surface')] / 9.80616, F2[V2.index('sea_surface_temperature')], F2[V2.index('land_sea_mask')], when=g, **landinit.land_kwargs(F2, V2))
M.build(g); r = M.run(st, cr, 2, every_h=2)
def walk(x, n=''):
    if isinstance(x, dict):
        for a, b in x.items(): yield from walk(b, n + '/' + str(a))
    elif isinstance(x, (list, tuple)):
        for i, b in enumerate(x): yield from walk(b, n + '/' + str(i))
    elif hasattr(x, 'shape'): yield n, np.asarray(x)
o = {n.replace('/', '_'): a for n, a in walk(r) if a.dtype.kind == 'f'}; print(sys.argv[4], 'finite', all(np.isfinite(a).all() for a in o.values()), {n: (float('%.4g' % a.min()), float('%.4g' % a.max())) for n, a in list(o.items())[:14]}); np.savez(sys.argv[3], **o)
