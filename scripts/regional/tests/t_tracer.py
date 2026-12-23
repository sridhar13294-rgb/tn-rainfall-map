"""Package tracer checks W1-W2, D1, F1-F6 (docs/agents/tracer.md). python3 t_tracer.py [col|dyn]  (R3D_X64=1 for float64)"""
import sys, os, math, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(H, '..'), os.path.join(H, '..', '..', 'cyclone', 'mm')]
import jax, jax.numpy as jnp, r3d, rainfall, evapifs
which = sys.argv[1]
zf = np.linspace(0, 40000, 4001); Tf = np.where(zf < 16000, 300 - 0.0065 * zf, 196.0); pf = r3d.profile_p(zf, T=Tf)
def grid(nx, ny):
    lev = r3d.tp_eta(75); gr = r3d.make_grid(nx, ny, 75, 9000., 9000., np.zeros((nx, ny)), zf, pf, 0, levels=lev); return gr
if which == 'col':
    gr = grid(2, 2); s = r3d.init_state(gr, zf, Tf, pf); s['Qv'] = jnp.zeros_like(s['Th'])
    M = np.asarray(r3d.masses(s['mu'], gr)[0]); dpl = M * gr['dn']; pw = gr['pt'] + np.concatenate([np.cumsum(dpl[..., ::-1], -1)[..., ::-1], np.zeros((2, 2, 1))], -1)
    tf = lambda a: np.moveaxis(a, -1, 0)[::-1]
    pc = tf((pw[..., :-1] - pw[..., 1:]) / np.log(pw[..., :-1] / pw[..., 1:])); ms = tf(dpl) / r3d.G; ps = pw[..., 0]
    T = np.interp(np.log(pc), np.log(pf[::-1]), Tf[::-1]); rho = pc / (r3d.RD * T); dz = ms / rho; zc = np.cumsum(dz[::-1], 0)[::-1] - dz / 2; sig = pc / ps
    es = 611.21 * np.exp(17.502 * (T - 273.16) / (T - 32.19)); qs = 0.622 * es / np.maximum(pc - 0.378 * es, 1.); J = jnp.asarray
    src = np.where((zc > 3000) & (zc < 9000), 1.0, 0.0); src = src / src.sum(0) * 10.0 / 3600      # 10 mm/h
    def go(q, n, src=src, **k):
        # rho in rainfall uses q; pass q
        qr = J(np.zeros_like(T)); qn = qr; out = []
        f = jax.jit(lambda a, b, S: rainfall.step(a, b, S, J(T), J(q), J(qs), J(pc), J(ps), J(ms), J(sig), 0.3, 252.0, **k))
        for i in range(n):
            a, b, e, dTf, R, S = f(qr, qn, J(src) if np.ndim(src) == 3 else J(src(i)))
            out.append([np.asarray(x, float) for x in (qr, qn, a, b, e, dTf, R, S)]); qr, qn = a, b
        return out
    print('dtype', jnp.zeros(1).dtype)
    for nm, q in (('dry 60%', 0.6 * qs), ('saturated', qs)):
        o = go(q, 60); rel = []
        for r in o:
            W = lambda a, b: ((a + b) * ms).sum(0)
            rel.append(np.abs(W(r[2], r[3]) - W(r[0], r[1]) - 252 * (src.sum(0) - r[4].sum(0) - r[6] - r[7])).max() / (252 * 10 / 3600))
        r = o[-1]; print('F1', nm, 'max rel water error %.1e' % max(rel), '| F6 min', min(min(x[2].min(), x[3].min()) for x in o), '| evaporated share %.3f' % (r[4].sum(0)[0, 0] / src.sum(0)[0, 0]), 'surface rain share', round((r[6] + r[7])[0, 0] / (10 / 3600), 6), 'snow at ground', r[7][0, 0])
        if nm == 'saturated':
            w = 1 + 0.608 * q; rh_ = pc / (rainfall.RD * T * w); V = np.asarray(rainfall.v_rain(J(rh_ * r[2]), J(rh_))); F = rh_ * (r[2] * V + r[3] * 1.0); ex = np.cumsum(src, 0)
            m = ex > 0; print('F2 surface/source-1 %.1e' % ((r[6] + r[7])[0, 0] / src.sum(0)[0, 0] - 1), 'layer flux max rel err %.1e' % np.abs(F[m] / ex[m] - 1).max())
            k5 = np.argmin(abs(zc[:, 0, 0] - 1000)); print('   rain content at 1 km %.2f g/kg, V %.1f m/s; snow at 7 km %.2f g/kg; time for column to fill 95%%: %d min' % (1e3 * r[2][k5, 0, 0], V[k5, 0, 0], 1e3 * r[3][np.argmin(abs(zc[:, 0, 0] - 7000)), 0, 0], (np.argmax([x[6][0, 0] + x[7][0, 0] > .95 * 10 / 3600 for x in o]) + 1) * 252 / 60))
    for V in (4.0, 8.0):
        for z0 in (3000., 8000.):
            for ns in (1, 2, 4):
                k = np.argmin(abs(zc[:, 0, 0] - z0)); S = lambda i: np.where((np.arange(75) == k)[:, None, None], 1e-3 * (i == 0), 0.) * np.ones_like(T)
                o = go(qs, 60, S, v_r=V, v_s=V, nsub=ns); R = np.array([x[6][0, 0] + x[7][0, 0] for x in o]); t = (np.arange(60) + 0.5) * 252
                tm = (R * t).sum() / R.sum() - 126; ex = zc[k, 0, 0] / V; print('F3 V %g z %d nsub %d: arrival %.0f s, exact %.0f, diff %.0f (limit %.0f) arrived %.4f' % (V, z0, ns, tm, ex, tm - ex, .02 * ex + 252, R.sum() / 1e-3))
    q = 0.6 * qs; a = go(q, 3, vscale=1e4, nsub=1)[-1]
    P, e, _ = evapifs.fall_ifs(J(src), J(0 * src), J(q), J(qs), J(pc), J(ps), J(ms), J(sig), jnp.zeros((2, 2), bool), 0.3, 252.0, jax.lax.scan, jnp)
    print('F4 surface %.6f vs present %.6f mm/h; evap %.6f vs %.6f' % (3600 * (a[6] + a[7])[0, 0], 3600 * float(P[0, 0]), 3600 * a[4].sum(0)[0, 0], 3600 * float(np.asarray(e).sum(0)[0, 0])))
    for rq in (1e-4, 1e-3, 5e-3): print('F5 rho q %.0e: V %.2f, Kessler-KW %.2f, ratio %.2f' % (rq, float(rainfall.v_rain(jnp.asarray(rq), jnp.asarray(1.1))), 36.34 * (1e-3 * rq) ** .1364, float(rainfall.v_rain(jnp.asarray(rq), jnp.asarray(1.1))) / (36.34 * (1e-3 * rq) ** .1364)))
    b = go(qs, 60, lf=1.0)[-1]; net = (b[5] * ms).sum(0)[0, 0] * rainfall.CP; print('INFO fusion heat column net %.3f W/m2 (surface snow x Lf + storage change %.3f)' % (net, rainfall.LF * (b[7][0, 0] + ((b[3] - b[1]) * ms).sum(0)[0, 0] / 252 + 0)))
else:
    nx, ny = 48, 12; gr = grid(nx, ny); U = float(os.environ.get('U0', 20))
    def start(u):
        s = r3d.init_state(gr, zf, Tf, pf, u0=u); s['Qv'] = jnp.zeros_like(s['Th']); return r3d.refresh_slope(s, gr)
    dn = gr['dn']; tot = lambda Q: np.sum(np.asarray(Q, float) * dn, -1)
    X = np.arange(nx)[:, None, None]
    # W1 / W2: blob 6 cells from the west edge, easterly flow; reference = wide-domain translation of the same code (no edge met)
    for nm, op in (('present code', 0), ('open edges', 1)):
        g = dict(gr, xtr=('Qc',)); 
        if op: g['xtr_open'] = True
        st = jax.jit(r3d.make_step(g, 36.0, 4)); s = start(-U); M = np.asarray(r3d.masses(s['mu'], g)[0])
        for c0, n, lab in ((10, 260, 'W1'), (30, 100, 'W2')):
            Q = M * np.exp(-((X - c0) / 2.5) ** 2) * 1e-3 * np.ones((1, ny, 75)); x = dict(s, Qc=jnp.asarray(Q)); t0 = tot(Q).sum(); mn = 0
            for i in range(n): x = st(x); mn = min(mn, float(jnp.min(x['Qc'])))
            c = tot(x['Qc']).sum(1) / t0
            if lab == 'W1': print('W1', nm, 'after %.1f h: share in the east half (re-entered) %.2e, left in the west half %.2e, min/max %.1e' % (n / 100, c[24:].sum(), c[:24].sum(), mn / Q.max()))
            else: sv = np.asarray(x['Qc']); keep = globals().get('ref'); ref = sv; print('W2', nm, 'total', c.sum(), '' if keep is None else 'max diff vs present code %.1e' % (np.abs(sv - keep)[6:-6].max() / Q.max()))
    # budget: per-step loss equals the recorded one-way flux (recomputed from the change of the total for a uniform field): total decreases monotonically
    x = dict(s, Qc=jnp.asarray(M * 1e-3)); T0 = tot(x['Qc']).sum(); 
    for i in range(100): x = st(x)
    exp = U * 3600 / (nx * 9000.); print('W1b uniform cloud, 1 h: lost share %.5f, expected U t / Lx = %.5f; interior stays uniform: max dev %.1e' % (1 - tot(x['Qc']).sum() / T0, exp, np.abs(np.asarray(x['Qc'] / r3d.masses(x['mu'], g)[0]) / 1e-3 - 1)[4:30].max()))
    # D1 drift
    g = dict(gr, xtr=('Qr',), xtr_open=True); st = jax.jit(lambda x: jax.lax.fori_loop(0, 7, lambda _, y: r3d.make_step(g, 36.0, 4)(y), x))
    import r4phys
    for z0, V in ((3000., 5.), (8000., 5.)):
        s = start(U); c = r4phys.columns(dict(s), g); tf = r4phys.top_first; T, q, pc, ms, ps = tf(c['T']), tf(c['q']), tf(c['pc']), tf(c['dpl']) / r3d.G, c['ps']
        rho = pc / (r3d.RD * T); dz = ms / rho; zc = jnp.cumsum(dz[::-1], 0)[::-1] - dz / 2; k = int(np.argmin(abs(np.asarray(zc[:, 0, 0]) - z0)))
        sr = np.zeros(T.shape); sr[k, 10] = 1e-3; Mm = c['d']['M']
        f = jax.jit(lambda qr, S: rainfall.step(qr, qr * 0, S, T, q, q * 0, pc, ps, ms, pc / ps, 0.3, 252.0, v_r=V, v_s=V)); qr = jnp.zeros_like(T); G_ = np.zeros((nx, ny)); s = dict(s, Qr=jnp.zeros_like(s['Qv']))
        for i in range(24):
            a, b, e, _, R, S = f(tf(jnp.maximum(s['Qr'] / Mm, 0)), jnp.asarray(sr) * (i == 0)); G_ += 252 * np.asarray(R + S, float); s = st(dict(s, Qr=Mm * r4phys.ground_first(a + b)))
        lft = float((np.asarray(tf(s['Qr'] / Mm), float) * np.asarray(ms, float)).sum()); xs = (G_.sum(1) * np.arange(nx)).sum() / G_.sum() - 10
        ex = U * float(zc[k, 0, 0]) / V / 9000; print('D1 z %d m V %g U %g: ground-rain centre moved %.2f cells, exact %.2f, diff %.2f (limit 1); spread sd %.2f; water closure %.1e' % (z0, V, U, xs, ex, xs - ex, np.sqrt((G_.sum(1) * (np.arange(nx) - 10 - xs) ** 2).sum() / G_.sum()), (G_.sum() + lft) / (0.252 * ny) - 1))
