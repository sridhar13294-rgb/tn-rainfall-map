"""CAP-1 / WTG-1 (env WTG=1: ascent responds, cases = wind speed): who makes the rain under growing moisture convergence, the convection scheme or the grid? (docs/agents/deep.md G2)"""
import sys, os, json; os.environ['R3D_X64'] = '0'; sys.argv = [sys.argv[0]] + sys.argv[1:]
H = os.path.dirname(os.path.abspath(__file__)); src = open(os.path.join(H, 't_tcbl.py')).read()
g = {'__file__': os.path.join(H, 't_tcbl.py'), '__name__': 'x'}
WTG = os.environ.get('WTG') == '1'; FF = [5, 10, 15, 20, 25] if WTG else [0.5, 1, 2, 3, 6, 12]
a = src.index('CASES = ['); b = src.index('\n', a); src = src[:a] + "CASES = [('F%g' % f, 10, .82, 0) for f in " + repr(FF) + "]" + src[b:]
exec(compile(src.replace('max(rh, .9) * qs(Tk, pc[k])', '.80 * qs(Tk, pc[k])'), 't_tcbl', 'exec'), g)
np, jnp, jax, r4phys, pc, pw, T, q, z, nx, pp, ps, cfg, G, RD = (g[k] for k in 'np jnp jax r4phys pc pw T q z nx pp ps cfg G RD'.split())
sh = np.where((pc < 95000) & (pc > 15000), np.sin(np.pi * (95000 - pc) / 80000), 0.0)                                   # -omega shape
def run(opt, hours=(120 if WTG else 24), dtp=252.0):
    M = r4phys.make_physics(dict(cfg, **opt), nx, 1, 75, dtp, np.full((nx, 1), 12.), np.full((nx, 1), 85.), extra=dict(rad_every=2, tofd=0, conv_every=5))
    cr = r4phys.make_carry(M, T[-1], np.full((nx, 1), 301.65, np.float32), 330., 0., jnp.asarray(T), q_start=jnp.asarray(q)); M._pp = pp
    P3 = jnp.asarray(pc[:, None, None], jnp.float32); S3 = jnp.asarray(sh[:, None, None], jnp.float32); Fm = jnp.asarray(np.array(FF)[None, :, None] / 3600., jnp.float32); dp3 = jnp.asarray(np.diff(pw)[:, None, None], jnp.float32)
    u = jnp.full(T.shape, 10., jnp.float32); v = u * 0
    if WTG: u = u * 0 + jnp.asarray(np.array(FF, np.float32)[None, :, None])
    Tref = jnp.asarray(T, jnp.float32); pi = (P3 / 1e5) ** 0.2857; k85 = int(np.abs(pc - 85000).argmin()); f85 = jnp.asarray(np.clip((ps0 - pc) / (ps0 - 85000), 0, 1)[:, None, None], jnp.float32); fre = jnp.asarray(((pc <= 85000) & (pc >= 15000))[:, None, None])
    q0 = jnp.asarray(q); amp = Fm / (( S3 * jnp.gradient(q0, axis=0) / jnp.gradient(P3, axis=0) * dp3).sum(0, keepdims=True) / G)      # start profile sets the ascent, then held
    @jax.jit
    def go(T0, q0, cr):
        def st(c, _):
            T, q, cr = c; om = -amp * S3; dTdp = jnp.gradient(T, axis=0) / jnp.gradient(P3, axis=0); dqdp = jnp.gradient(q, axis=0) / jnp.gradient(P3, axis=0)
            if WTG:                                                     # omega = -(theta - theta_ref) / (tau (-dtheta/dp)); stability floor 1 K / 50 hPa; linear below 850 hPa
                sp = jnp.maximum(-jnp.gradient(T / pi, axis=0) / jnp.gradient(P3, axis=0), 1.0 / 5000.0); om = jnp.where(fre, -(T - Tref) / pi / (10800.0 * sp), 0.0); om = jnp.where(P3 > 85000, om[k85][None] * f85, om)
                om = jnp.clip(om, -5.0, 5.0)
            t, d = M.column(T, q, u, v, ps, cr, want_diag=True, rad_fresh=True); cr2 = M.surface_cols(T, q, u, v, ps, cr, t, d); cn = d.get('cnet', 0.0)
            T2 = T + dtp * (t['T'] + 2.5e6 / 1004.6 * cn); q2 = jnp.maximum(q + dtp * (t['q'] - cn), 0)
            for _s in range(7):                                         # vertical advection: upwind, 36-s sub-steps (the first version, centred + 252 s, was unstable above ~1 Pa/s)
                dn = lambda X: jnp.concatenate([(X[1:] - X[:-1]) / (P3[1:] - P3[:-1]), jnp.zeros_like(X[:1])], 0); up = lambda X: jnp.concatenate([jnp.zeros_like(X[:1]), (X[1:] - X[:-1]) / (P3[1:] - P3[:-1])], 0)
                ad = lambda X: jnp.where(om < 0, dn(X), up(X)); th = T2 / (P3 / 1e5) ** 0.2857; th = th - dtp / 7 * om * ad(th); q2 = q2 - dtp / 7 * om * ad(q2); T2 = th * (P3 / 1e5) ** 0.2857
            rh = q2 / g['qsj'](T2, P3)
            return (T2, q2, cr2), (d['rain_csrc'], d['rain_lsrc'], d['rain'] + d.get('caut', 0.0), d['E'], d['on_dp'], ((rh > .99) * dp3 * (P3 > 3e4)).sum(0) / 7e4, d.get('lf_ifs', 0 * ps), d['H'] + 2.5e6 * d['E'], (P3 * dp3 * jnp.maximum(d['h_deep'] + d['h_lsc'], 0)).sum(0), (dp3 * jnp.maximum(d['h_deep'] + d['h_lsc'], 0)).sum(0), (q2 * dp3).sum(0) / G, -om.min(0), (d['rad_app'] * dp3).sum(0) * 1004.6 / G)
        (Tn, qn, _), o = jax.lax.scan(st, (T0, q0, cr), None, length=int(hours * 3600 / dtp)); return Tn, qn, o
    Tn, qn, o = go(jnp.asarray(T), jnp.asarray(q), cr); o = [np.asarray(x)[:, :, 0] for x in o]; n = int(len(o[0]) * (0.4 if WTG else 0.5)); out = {}
    for i, f in enumerate(FF):
        m = [x[n:, i].mean() * 3600 for x in o[:4]]; tot = m[2]
        ser = [float(o[7][int(h * 3600 / dtp) - 1, i]) for h in (1, 3, 6, 12, 24)]
        out['F%g' % f] = dict(sfc_t=ser, conv=m[0], grid_src=m[1], rain=tot, evap=m[3], conv_share=float(m[0] / max(m[0] + max(tot - m[0], m[1]), 1e-9)), deep_on=float(o[4][n:, i].mean()), lf=float(o[6][n:, i].mean()), sfc=float(o[7][n:, i].mean()), hp=float(o[8][n:, i].mean() / max(o[9][n:, i].mean(), 1e-9) / 100), cwv=float(o[10][n:, i].mean()), om=float(o[11][n:, i].mean()), rad=float(o[12][n:, i].mean()), p95=float(np.percentile(o[2][n:, i], 95) * 3600), T1=float(np.asarray(Tn)[-1, i, 0]), q1=float(np.asarray(qn)[-1, i, 0] * 1000), q850=float(np.asarray(qn)[abs(pc - 85000).argmin(), i, 0] * 1000), saturated=float(o[5][n:, i].mean()), dT500=float(np.asarray(Tn)[abs(pc - 5e4).argmin(), i, 0] - T[abs(pc - 5e4).argmin(), i, 0]))
    return out
import mm2; g['qsj'] = mm2.qsat; ps0 = g['ps0']
if __name__ == '__main__':
    R = {}
    for a in sys.argv[2:]:
        r = run(json.loads(a)); R[a] = r; print('##', a)
        for k, d in r.items(): print('  ', k, {x: np.round(y, 2).tolist() for x, y in d.items()}, flush=True)
    json.dump(R, open(sys.argv[1], "w"), indent=1, default=float)
