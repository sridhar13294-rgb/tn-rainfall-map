"""cloudsrc checks A1-A3, O1a (docs/agents/cloudsrc.md)."""
import sys, os, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(H, '..'), os.path.join(H, '..', '..', 'cyclone', 'mm')]
import jax, jax.numpy as jnp, r3d, r4phys, cloudsrc as C
J = jnp.asarray; dt = 252.0
# saturated moist adiabat on 5-hPa levels
pe = np.arange(10000., 100001., 500.); p = 0.5 * (pe[1:] + pe[:-1]); T = np.zeros_like(p); T[-1] = 298.
rt = jax.jit(lambda T, p: C.rates(T, p))
def gma(T, P): q, dma, dqT, g = [float(x) for x in rt(J(T), J(P))]; dq = float((C.qs_mix(J(T), J(P * 1.001)) - C.qs_mix(J(T), J(P * .999))) / (.002 * P)); return (C.RD * T * (1 + .608 * q) / (C.CP * P) - C.LV / C.CP * dq) / g
for k in range(len(p) - 2, -1, -1): a = gma(T[k + 1], p[k + 1]); b = gma(T[k + 1] - 500 * a, p[k]); T[k] = T[k + 1] - 500 * 0.5 * (a + b)
sh = lambda a: J(np.broadcast_to(np.asarray(a)[:, None, None], (len(p), 1, 1)).copy()); P3, m = sh(p), sh(np.full(len(p), 500 / C.G)); ps = J(np.full((1, 1), 1e5)); sig = P3 / 1e5; land = J(np.zeros((1, 1), bool))
src = jax.jit(lambda T, q, a, ql, om, cond, diab: C.source(T, q, P3, ps, m, sig, land, dt, a, ql, om, 0.0, diab, cond, J(np.zeros((1, 1)))))
def adjust(T, q):
    qs, _, dq, g = C.rates(T, P3); c = jnp.maximum(q - qs, 0) / g; return T + C.LV / C.CP * c, q - c, c / dt
for w in (0.05, 0.5, 5.0):
    om = sh(-w * np.where((p > 35000) & (p < 75000), np.sin(np.pi * (p - 35000) / 40000), 0)); T0 = Tn = sh(T); q0 = q = C.qs_mix(Tn, P3); a = jnp.ones_like(Tn); ql = jnp.zeros_like(Tn); tot = 0; old = 0
    dTdp = np.gradient(T, p); dqdp = np.gradient(np.asarray(q)[:, 0, 0], p); qs0, dma, _, _ = C.rates(Tn, P3); ex = -np.asarray(dma * om)
    dTd = om * (C.RD * T0 * (1 + .608 * q0) / (C.CP * P3) - sh(dTdp)); dqd = -om * sh(dqdp); n = 40; Tp = Tn
    for i in range(n):
        T1, q1, cond = adjust(Tn + dt * dTd, q + dt * dqd); old += float(jnp.abs(C.qs_mix(Tn, P3) - C.qs_mix(Tp, P3)).max()); Tp = Tn
        a, ql, x, aut, d = src(T1, q1, a, ql, om, cond, 0 * T1); Tn = T1 + dt * C.LV / C.CP * x; q = q1 - dt * x; s_ = np.asarray(cond + x); tot = tot + s_ / n; nd = float((s_ - np.maximum(np.asarray(cond), np.asarray(d['cnd']))).max() / s_.max())
    k = np.asarray(om)[:, 0, 0] < -0.1 * w; f = lambda z: np.asarray(z)[k, 0, 0]
    print('A1 omega -%.2f Pa/s: source / analytic %.4f..%.4f; T drift %.4f K, q drift %.4f %%; A3 excess %.1e; present scheme source / analytic %.1e; cloud water max %.2f g/kg, rain/source %.3f' % (
        w, (f(tot) / f(ex)).min(), (f(tot) / f(ex)).max(), np.abs(f(Tn - T0)).max(), 100 * np.abs(f(q / q0) - 1).max(), nd, old / n / dt / f(ex).max(), 1e3 * float(ql.max()), float((aut * m).sum() / (J(s_) * m).sum())))
Tn = sh(T); qs, dma, dqT, g = C.rates(Tn, P3); k = (p > 40000) & (p < 70000); q = 0.9 * qs; om = sh(np.full(len(p), -0.5)); a0 = jnp.full_like(Tn, .5); ql0 = jnp.full_like(Tn, 1e-4)
a, ql, x, aut, d = src(Tn, q, a0, ql0, om, 0 * Tn, 0 * Tn); D = -np.asarray(dma * om); da = np.minimum(dt * .25 / (2 * .1 * np.asarray(qs)) * D, .5); ex = (.5 + .5 * da) * D
print('A2 ascent max rel err %.1e' % np.abs(np.asarray(d['cnd'])[k] / ex[k] - 1).max()); a, ql, x, aut, d = src(Tn, q, a0, ql0, -om, 0 * Tn, 0 * Tn)
ev = -np.asarray(x); want = np.minimum(.5 * D, 1e-4 / dt); print('A2 descent: evaporation minus a dqs/dt (erosion included) rel max %.1e, water min %.1e' % (np.abs(ev[k] / want[k] - 1).max(), float(ql.min())))
# O1a omega of the core: uniform convergence u = -D (x - xc) on a flat grid at rest otherwise
nx, ny = 24, 8; zf = np.linspace(0, 40000, 4001); Tf = np.where(zf < 16000, 300 - .0065 * zf, 196.); pf = r3d.profile_p(zf, T=Tf); gr = r3d.make_grid(nx, ny, 75, 9000., 9000., np.zeros((nx, ny)), zf, pf, 0, levels=r3d.tp_eta(75))
s = r3d.init_state(gr, zf, Tf, pf); s['Qv'] = 0 * s['Th']; Dv = 1e-5 * np.where(gr['eta_m'] > .5, 1., -1.) ; xf = (np.arange(nx) + 1 - nx / 2) * 9000.; Mu = r3d.masses(s['mu'], gr)[1]; s['U'] = Mu * J(-(Dv[None, None] * xf[:, None, None]) * np.ones((1, ny, 1)))
c = r4phys.columns(s, gr); o = np.asarray(r4phys.omega_dyn(s, gr, c))[nx // 2, 3]; dpl = np.asarray(c['dpl'])[nx // 2, 3]; t = np.cumsum((Dv * dpl)[::-1])[::-1] - .5 * Dv * dpl   # omega = int_top^p D dp (convergence D)
print('O1a max |omega - analytic| / max %.1e (surface tendency %.3f Pa/s)' % (np.abs(o - t).max() / np.abs(t).max(), t[0]))
