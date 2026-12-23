"""TCBL: single-column tropical-cyclone boundary layer with the model's own column physics (docs/agents/deep.md, B).
Mesoscale terms: Bryan et al. (2017, BLM) eqs 4 and 10.  python3 t_tcbl.py OUT.json '{"opt": val}' ..."""
import sys, os, json, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(H, '..'), os.path.join(H, '..', '..', 'cyclone', 'mm')]
import r3d, r4phys, mm2, jax, jax.numpy as jnp
cfg = dict(json.load(open(os.path.join(H, '..', '..', '..', 'data/cyclone/kaggle_cfg/cand2_d10_sshr_cmb1.json')))['variants'][0]['set'])
eta, pt = r3d.tp_eta(75, ptop=3000.0); G, RD, KAP = 9.80616, 287.04, 287.04 / 1004.6
CASES = [('V40 RH95', 40, .95, 0), ('V20 RH95', 20, .95, 0), ('V40 RH80', 40, .80, 0), ('V20 RH80', 20, .80, 0), ('V60 RH95', 60, .95, 0), ('trade 8', 8, .80, 1), ('core95', 40, .95, 2), ('core90', 40, .90, 2), ('TNday', 5, .5, 3), ('TNnight', 10, .6, 4)]   # kind: 0 TC, 1 trade, 2 TC saturated above cloud base (cloud 1), 3 land day, 4 land night
nx = len(CASES); ps0 = 98000.0
pw = (pt + eta * (ps0 - pt))[::-1]                                          # interfaces, top first
pc = (pw[1:] - pw[:-1]) / np.log(pw[1:] / pw[:-1]); L = len(pc); ML = (pc / ps0 > .82) & (pc / ps0 < .95)
def qs(T, p): e = 611.2 * np.exp(17.67 * (T - 273.15) / (T - 29.65)); return .622 * e / (p - .378 * e)
def prof(rh, trade):
    T = np.empty(L); q = np.empty(L); z = np.empty(L); T1 = 299.7 if trade in (0, 2) else 299.3
    zb = 0.0; Tk = T1
    for k in range(L - 1, -1, -1):
        zk = zb + RD * Tk / G * np.log(pw[k + 1] / pc[k]); z[k] = zk
        if trade >= 3:                                                      # TN land: day 1500 m mixed layer 303 K; night surface-cooled 300 m layer; 4.5 K/km above
            th = (303. + 4.5e-3 * max(zk - 1500, 0)) if trade == 3 else 299. + 10e-3 * min(zk, 300) + 1.0e-3 * max(min(zk, 1500) - 300, 0) + 4.5e-3 * max(zk - 1500, 0)
            Tk = min(th, 345.) * (pc[k] / ps0) ** KAP; q[k] = max(min(rh * qs(299.3, ps0), .8 * qs(Tk, pc[k])), 1e-6)
        elif trade == 1:                                                           # 550 m dry mixed layer, 1 K jump over 100 m, then 4.5 K/km to 1500 m, 3 K inversion, moist adiabat-like
            th = 299.3 + (0 if zk < 550 else 1.0 * min((zk - 550) / 100, 1) + 3.0e-3 * max(min(zk, 1500) - 650, 0) + 3.0 * np.clip((zk - 1500) / 300, 0, 1) + 4.5e-3 * max(zk - 1800, 0))
            Tk = min(th, 345.) * (pc[k] / ps0) ** KAP; r = (rh * qs(299.3, ps0) if zk < 550 else None)
            q[k] = min(rh * qs(299.3, ps0), .97 * qs(Tk, pc[k])) if zk < 550 else max(min(rh * qs(299.3, ps0) - 3e-6 * (zk - 550), .9 * qs(Tk, pc[k])), 1e-6)
        else:                                                               # dry adiabat to the LCL, saturated-adiabat lapse above (RH held)
            q1 = rh * qs(T1, ps0); Td = T1 * (pc[k] / ps0) ** KAP
            if q1 < qs(Td, pc[k]): Tk = Td; q[k] = q1
            else:
                Tm = Tl; qq = qs(Tm, pc[k]); gm = (RD * Tm + 2.5e6 * qq) / (1004.6 + 2.5e6 ** 2 * qq * .622 / (RD * Tm ** 2)) / pc[k]
                Tk = max(Tl - gm * (pl - pc[k]), 195.); q[k] = (1.0 if trade == 2 else max(rh, .9)) * qs(Tk, pc[k])
        T[k] = Tk; Tl, pl = Tk, pc[k]; zb = zk + RD * Tk / G * np.log(pc[k] / pw[k])
    return T, q, z
Ps = [prof(c[2], c[3]) for c in CASES]; T, q, z = (np.stack([p[i] for p in Ps], 1)[:, :, None].astype(np.float32) for i in range(3))
b3 = lambda a: jnp.asarray(np.broadcast_to(a[:, None, None], (len(a), nx, 1)), jnp.float32)
pp = (b3(pc), b3(np.diff(pw)), b3(pw)); ps = jnp.full((nx, 1), ps0, jnp.float32)
V0 = np.array([c[1] for c in CASES], float)[None, :, None]; kd = np.array([c[3] for c in CASES]); tr = ((kd == 1) | (kd >= 3))[None, :, None]; land = (kd >= 3)[:, None]
Vg = jnp.asarray(V0 * np.where(tr, 1.0, np.clip(1 - z / 18000., 0, 1)), jnp.float32); R = 40e3; iR = jnp.asarray(np.where(tr, 0.0, 1 / R), jnp.float32); f = 5e-5
dVdR = -0.8 * Vg * iR
def run(opt, hours=12, dtp=252.0, nsub=7):
    M = r4phys.make_physics(dict(cfg, **opt), nx, 1, 75, dtp, np.full((nx, 1), 12.), np.full((nx, 1), 85.), extra=dict(rad_every=2, tofd=0, conv_every=5), land=land)
    TL = np.where(kd == 3, 310., np.where(kd == 4, 296., T[-1][:, 0]))[:, None].astype(np.float32)
    cr = r4phys.make_carry(M, TL, np.full((nx, 1), 301.65, np.float32), 330., 0., jnp.asarray(T), q_start=jnp.asarray(q)); M._pp = pp
    if 'cfa' in cr: cr['cfa'] = jnp.asarray(((kd == 2)[None, :, None] & (q >= .999 * qs(T, pc[:, None, None]))) * float(os.environ.get('CFA', 1.0)), jnp.float32); cr['cinit'] = jnp.ones((nx, 1), jnp.float32); cr['cTp'] = jnp.asarray(T)
    @jax.jit
    def go(u, v):
        def st(c, _):
            u, v = c; _, d = M.column(jnp.asarray(T), jnp.asarray(q), u, v, ps, cr, want_diag=True, rad_fresh=True)
            for _i in range(nsub):                                          # u = radial (out +), v = tangential; Heun
                F = lambda a, b: (a * a * iR + b * Vg * iR - (f * Vg + Vg ** 2 * iR) + f * b + d['u_bl'], -a * dVdR - a * Vg * iR - f * a + d['v_bl'])
                h = dtp / nsub; a1, b1 = F(u, v); a2, b2 = F(u + h * a1, v + h * b1); u, v = u + h / 2 * (a1 + a2), v + h / 2 * (b1 + b2)
            return (u, v), (u[-1], v[-1])
        (u, v), hist = jax.lax.scan(st, (u, v), None, length=int(hours * 3600 / dtp)); _, d = M.column(jnp.asarray(T), jnp.asarray(q), u, v, ps, cr, want_diag=True, rad_fresh=True)
        return u, v, d['km_bl'], d['hbl'], d['zlcl'], d['ust'], d['E'], d['H'], hist, d['q_bl']
    u, v, K, h, zl, us, E, Hs, hist, Q = (np.asarray(x) if not isinstance(x, tuple) else x for x in go(jnp.zeros_like(Vg), Vg)); o = {}
    hu = np.asarray(hist[0])[-60:, :, 0]
    for i, c in enumerate(CASES):
        ui, vi, zi = u[:, i, 0], v[:, i, 0], z[:, i, 0]; low = zi < 4000; k = np.where(low, ui, 9).argmin(); up = [j for j in range(k, -1, -1) if ui[j] > .1 * ui[k]]
        zk = .5 * (zi[1:] + zi[:-1]); sp = np.hypot(ui, vi)
        o[c[0]] = dict(angle=float(np.degrees(np.arctan2(-ui[-1], vi[-1]))), inflow_depth=float(zi[up[0]]) if up else None, ur_min=float(ui[k]), v_max=float(vi[low].max()), z_vmax=float(zi[np.where(low, vi, -1).argmax()]),
                       spd1=float(sp[-1]), K500=float(np.interp(500., zk[::-1], K[::-1, i, 0])), Kmax=float(K[zk < 3000, i, 0].max()), hbl=float(h[i, 0]), zlcl=float(zl[i, 0]), ust=float(us[i, 0]), LE=float(2.5e6 * E[i, 0]), qbl=float(np.average(Q[ML, i, 0], weights=np.diff(pw)[ML]) * 8.64e7), steady=float(np.ptp(hu[:, i])))
    return o, (u, v, K)
if __name__ == '__main__':
    res = {}; Ks = {}
    for a in sys.argv[2:]:
        r, _x = run(json.loads(a)); res[a] = r; Ks[a] = _x[2]; print('##', a)
        for k, d in r.items(): print('  %-9s' % k, {x: round(y, 2) if y is not None else None for x, y in d.items()}, flush=True)
    a0 = next(iter(Ks)); zk = .5 * (z[1:, :, 0] + z[:-1, :, 0]); dzk = z[:-1, :, 0] - z[1:, :, 0]
    for a in Ks:
        for i, c in enumerate(CASES):
            if c[3] >= 1 and c[3] != 2: m = zk[:, i] < 2000; print(a, c[0], 'mean |dKm| / mean Km below 2 km: %.3f' % ((abs(Ks[a][m, i, 0] - Ks[a0][m, i, 0]) * dzk[m, i]).sum() / (Ks[a0][m, i, 0] * dzk[m, i]).sum()))
    json.dump(res, open(sys.argv[1], 'w'), indent=1)
