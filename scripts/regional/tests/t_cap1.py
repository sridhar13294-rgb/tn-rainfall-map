"""CAP-1: who makes the rain under growing moisture convergence, the convection scheme or the grid? (docs/agents/deep.md G2)"""
import sys, os, json; os.environ['R3D_X64'] = '0'; sys.argv = [sys.argv[0]] + sys.argv[1:]
H = os.path.dirname(os.path.abspath(__file__)); src = open(os.path.join(H, 't_tcbl.py')).read()
g = {'__file__': os.path.join(H, 't_tcbl.py'), '__name__': 'x'}
FF = [0.5, 1, 2, 3, 6, 12]
a = src.index('CASES = ['); b = src.index('\n', a); src = src[:a] + "CASES = [('F%g' % f, 10, .82, 0) for f in " + repr(FF) + "]" + src[b:]
exec(compile(src.replace('max(rh, .9) * qs(Tk, pc[k])', '.80 * qs(Tk, pc[k])'), 't_tcbl', 'exec'), g)
np, jnp, jax, r4phys, pc, pw, T, q, z, nx, pp, ps, cfg, G, RD = (g[k] for k in 'np jnp jax r4phys pc pw T q z nx pp ps cfg G RD'.split())
sh = np.where((pc < 95000) & (pc > 15000), np.sin(np.pi * (95000 - pc) / 80000), 0.0)                                   # -omega shape
def run(opt, hours=24, dtp=252.0):
    M = r4phys.make_physics(dict(cfg, **opt), nx, 1, 75, dtp, np.full((nx, 1), 12.), np.full((nx, 1), 85.), extra=dict(rad_every=2, tofd=0, conv_every=5))
    cr = r4phys.make_carry(M, T[-1], np.full((nx, 1), 301.65, np.float32), 330., 0., jnp.asarray(T), q_start=jnp.asarray(q)); M._pp = pp
    P3 = jnp.asarray(pc[:, None, None], jnp.float32); S3 = jnp.asarray(sh[:, None, None], jnp.float32); Fm = jnp.asarray(np.array(FF)[None, :, None] / 3600., jnp.float32); dp3 = jnp.asarray(np.diff(pw)[:, None, None], jnp.float32)
    u = jnp.full(T.shape, 10., jnp.float32); v = u * 0
    q0 = jnp.asarray(q); amp = Fm / (( S3 * jnp.gradient(q0, axis=0) / jnp.gradient(P3, axis=0) * dp3).sum(0, keepdims=True) / G)      # start profile sets the ascent, then held
    @jax.jit
    def go(T0, q0, cr):
        def st(c, _):
            T, q, cr = c; om = -amp * S3; dTdp = jnp.gradient(T, axis=0) / jnp.gradient(P3, axis=0); dqdp = jnp.gradient(q, axis=0) / jnp.gradient(P3, axis=0)
            t, d = M.column(T, q, u, v, ps, cr, want_diag=True, rad_fresh=True); cr2 = M.surface_cols(T, q, u, v, ps, cr, t, d); cn = d.get('cnet', 0.0)
            T2 = T + dtp * (t['T'] + 2.5e6 / 1004.6 * cn - om * (dTdp - RD * T / (1004.6 * P3))); q2 = jnp.maximum(q + dtp * (t['q'] - cn - om * dqdp), 0)
            rh = q2 / g['qsj'](T2, P3)
            return (T2, q2, cr2), (d['rain_csrc'], d['rain_lsrc'], d['rain'] + d.get('caut', 0.0), d['E'], d['on_dp'], ((rh > .99) * dp3 * (P3 > 3e4)).sum(0) / 7e4, d.get('P_dummy', 0 * ps))
        (Tn, qn, _), o = jax.lax.scan(st, (T0, q0, cr), None, length=int(hours * 3600 / dtp)); return Tn, qn, o
    Tn, qn, o = go(jnp.asarray(T), jnp.asarray(q), cr); o = [np.asarray(x)[:, :, 0] for x in o]; n = len(o[0]) // 2; out = {}
    for i, f in enumerate(FF):
        m = [x[n:, i].mean() * 3600 for x in o[:4]]; tot = m[2]
        out['F%g' % f] = dict(conv=m[0], grid_src=m[1], rain=tot, evap=m[3], conv_share=float(m[0] / max(m[0] + max(tot - m[0], m[1]), 1e-9)), deep_on=float(o[4][n:, i].mean()), saturated=float(o[5][n:, i].mean()), dT500=float(np.asarray(Tn)[abs(pc - 5e4).argmin(), i, 0] - T[abs(pc - 5e4).argmin(), i, 0]))
    return out
import mm2; g['qsj'] = mm2.qsat
if __name__ == '__main__':
    R = {}
    for a in sys.argv[2:]:
        r = run(json.loads(a)); R[a] = r; print('##', a)
        for k, d in r.items(): print('  ', k, {x: round(float(y), 2) for x, y in d.items()}, flush=True)
    json.dump(R, open(sys.argv[1], "w"), indent=1, default=float)
