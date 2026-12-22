"""RJ-9: small-box idealised storm, restartable (docs/agents/deep.md C). python3 rj9.py NAME '{"opt":v}' HOURS N"""
import sys, os, json, time, pickle, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(H, '..')]
import jax, jax.numpy as jnp, r3d, r4phys, r4_cases as R
nm, opt, hrs, n = sys.argv[1], json.loads(sys.argv[2]), float(sys.argv[3]), int(sys.argv[4]); lim = float(os.environ.get('LIM', 1300)); out = os.environ.get('RJ_OUT', '.'); t0 = time.time()
R.DP = float(os.environ.get('RJ_DP', R.DP)); R.RP = float(os.environ.get('RJ_RP', R.RP)); gr, s, aux, f = R.setup(n, 9000.0); dt, ns, nph = 36.0, 4, 7; gr.update(smag=0.25, smag_dt=dt, wdamp=True, wdamp_dt=dt); s = r3d.refresh_slope(s, gr); dtp = dt * nph
SST = float(opt.pop('_sst', 302.15)); smag = opt.pop('_smag', None)
if smag is not None: gr['smag'] = float(smag)
cfg = R.load_cfg(os.path.join(H, '../../../data/cyclone/kaggle_cfg/cand2_d10_sshr_cmb1.json'))
M = r4phys.make_physics(dict(cfg, **opt), n, n, 75, dtp, 10.0, 90.0, extra=dict(ent=0.0, evap_out=1, rad_every=2, tofd=0, conv_every=5)); M.nblock = 4
cr = r4phys.make_carry(M, aux['T_low'], np.full((n, n), SST, np.float32), 244.0, 0.0, r4phys.top_first(r4phys.columns(s, gr)['T']))
many, phys1 = r4phys.make_runner(gr, dt, ns, nph, M); P = f'{out}/rj9_{nm}.pkl'; J = f'{out}/rj9_{nm}.json'; rec = []; k = 0
if os.path.exists(P):
    s, cr, rec, k = pickle.load(open(P, 'rb')); s, cr = jax.tree_util.tree_map(jnp.asarray, (s, cr))
else: ph, cr, _ = phys1(s, cr); s = dict(s, phys=ph)
K = 43                                                                       # 43 x 252 s = 3.01 h
def look():
    c = r4phys.columns(s, gr); ps = np.asarray(c['ps']) / 100; i, j = np.unravel_index(ps.argmin(), ps.shape); g_ = np.arange(n); per = lambda d: (d + n / 2) % n - n / 2
    x, y = np.meshgrid(per(g_ - i), per(g_ - j), indexing='ij'); r = np.maximum(np.hypot(x, y), 1e-6); u, v = np.asarray(c['u']), np.asarray(c['v']); vt = (v * x[..., None] - u * y[..., None]) / r[..., None]; vr = (u * x[..., None] + v * y[..., None]) / r[..., None]
    Rk = r * 9; b = np.arange(0, 316, 9.0); az = lambda F: np.array([F[(Rk >= a) & (Rk < e)].mean() if ((Rk >= a) & (Rk < e)).any() else np.nan for a, e in zip(b[:-1], b[1:])])
    t = az(vt[..., 0]); rm = b[np.nanargmax(t)] + 4.5; m = (Rk > rm) & (Rk < 3 * rm); rn = np.asarray(cr['rain'])
    return dict(h=k * dtp / 3600, ps_min=float(ps.min()), env=float(ps[(Rk > 300) & (Rk < 330)].mean()), vmax=float(np.hypot(u, v)[..., 0].max()), vt=float(np.nanmax(t)), rmw=float(rm), angle=float(np.degrees(np.arctan2(-vr[..., 0][m].mean(), vt[..., 0][m].mean()))),
                vrmin=float(np.nanmin(az(vr[..., 0]))), rain100=float(rn[Rk < 100].mean()), rain_dom=float(rn.mean()), cwv=float(np.asarray((c['q'] * c['dpl']).sum(-1)).mean() / 9.81), wall=round(time.time() - t0))
if not rec: rec.append(look()); print(json.dumps(rec[-1]), flush=True)
while k * dtp < hrs * 3600 and time.time() - t0 < lim:
    s, cr = many((s, cr), K); k += K; rec.append(look()); print(json.dumps({a: round(b, 2) for a, b in rec[-1].items()}), flush=True)
    json.dump(dict(opt=opt, sst=SST, n=n, rec=rec), open(J, 'w'), indent=1); pickle.dump(jax.tree_util.tree_map(np.asarray, (s, cr)) + (rec, k), open(P, 'wb'))
