"""Column tests of the boundary layer + shallow convection: BOMEX (Siebesma et al. 2003), dry convective layer. Model's own column physics.  t_pbl.py OUT CASE '{opt}' ...   env NLEV=75|32"""
import sys, os, json; os.environ['R3D_X64'] = '0'
import numpy as np; H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(H, '..'), os.path.join(H, '..', '..', 'cyclone', 'mm')]
import r3d, r4phys, mm2, jax, jax.numpy as jnp
cfg = dict(json.load(open(os.path.join(H, '../../../data/cyclone/kaggle_cfg/cand2_d10_sshr_cmb1.json')))['variants'][0]['set']); G, RD, CP, LV = 9.80616, 287.04, 1004.6, 2.5e6
def levels(ps, n):
    if n == 75: eta, pt = r3d.tp_eta(75, ptop=3000.0); return (pt + eta * (ps - pt))[::-1]
    return np.maximum(np.asarray(mm2.sigma_bounds(n), float) * ps, 10.0)
def build(case, n):
    ps = 101500.0 if case == 'bomex' else 100000.0; pw = levels(ps, n); pc = (pw[1:] - pw[:-1]) / np.log(pw[1:] / pw[:-1]); L = len(pc); T = np.empty(L); q = np.empty(L); z = np.empty(L); zb = 0.0
    if case == 'bomex': fth = lambda z: np.interp(z, [0, 520, 1480, 2000, 3000], [298.7, 298.7, 302.4, 308.2, 311.85]) + 4e-3 * max(z - 3000, 0); fq = lambda z: np.interp(z, [0, 520, 1480, 2000, 3000, 8000], [17.0, 16.3, 10.7, 4.2, 3.0, .1]) / 1e3 / (1 + 0.0)
    else: fth = lambda z: 297.0 + 4e-3 * z; fq = lambda z: 1e-5
    Tk = fth(0.)
    for k in range(L - 1, -1, -1):
        for _ in range(3): zk = zb + RD * Tk * (1 + .61 * fq(zb)) / G * np.log(pw[k + 1] / pc[k]); Tk = max(min(fth(zk), 420.) * (pc[k] / 1e5) ** (RD / CP), 200.)
        z[k] = zk; T[k] = Tk; q[k] = fq(zk); zb = zk + RD * Tk / G * np.log(pc[k] / pw[k])
    return ps, pw, pc, T, q, z
def run(case, opt, n=75, hours=6):
    ps, pw, pc, T, q, z = build(case, n); dtp = 252.0 if n == 75 else 1200.0; a3 = lambda a: jnp.asarray(np.asarray(a)[:, None, None], jnp.float32); ps2 = jnp.full((1, 1), ps, jnp.float32); L = len(pc)
    M = r4phys.make_physics(dict(cfg, **opt), 1, 1, L, dtp, np.full((1, 1), 15.), np.full((1, 1), 85.), extra=dict(rad_every=2, tofd=0, conv_every=5 if n == 75 else 0)); bom = case == 'bomex'
    cr = r4phys.make_carry(M, T[-1:, None], np.full((1, 1), 300.4 if bom else 301., np.float32), 170., 0., a3(T), q_start=a3(q)); M._pp = (a3(pc), a3(np.diff(pw)), a3(pw)); rho = ps / (RD * T[-1])
    cr['flx'] = tuple(jnp.full((1, 1), x, jnp.float32) for x in ((rho * CP * 8e-3, rho * 5.2e-5, 0.28) if bom else (rho * CP * 0.06, 0.0, 0.05)))
    f = 0.376e-4 if bom else 0.0; ug = a3(-10 + 1.8e-3 * np.minimum(z, 3000)) if bom else a3(z * 0); u0 = a3(np.interp(z, [0, 700, 3000], [-8.75, -8.75, -4.61])) if bom else a3(z * 0 + .01)
    w = a3(np.interp(z, [0, 1500, 2100], [0, -.0065, 0]) * bom); Qr = a3(np.interp(z, [0, 1500, 3000], [-2 / 86400, -2 / 86400, 0]) * bom); dqa = a3(np.interp(z, [0, 300, 500], [-1.2e-8, -1.2e-8, 0]) * bom)
    Z3 = a3(z); pi = a3((pc / 1e5) ** (RD / CP)); m = a3(np.diff(pw) / G)
    dz = lambda X: jnp.concatenate([jnp.zeros_like(X[:1]), (X[:-1] - X[1:]) / (Z3[:-1] - Z3[1:])], 0)                      # upwind for sinking air: gradient to the layer above
    @jax.jit
    def go(T0, q0, cr):
        def st(c, _):
            T, q, u, v, cr = c; t, d = M.column(T, q, u, v, ps2, cr, want_diag=True, rad_fresh=True); cr2 = M.surface_cols(T, q, u, v, ps2, cr, t, d); cr2 = dict(cr2, flx=cr['flx'], sst=cr['sst']); cn = d.get('cnet', 0.0)
            du = t['u'] + f * v; dv = t['v'] - f * (u - ug)
            T2 = T + dtp * (t['T'] - d['rad_app'] + LV / CP * cn + pi * (-w * dz(T / pi) + Qr)); q2 = jnp.maximum(q + dtp * (t['q'] - cn - w * dz(q) + dqa), 0)
            Fu = -jnp.cumsum(d['u_bl'] * m, 0); Fc = -jnp.cumsum((t['u'] - d['u_bl']) * m, 0)                                 # downward... stress through each layer's bottom, kg m-1 s-2
            Fq = jnp.cumsum(d['q_bl'] * m, 0); Mb = M._sh2_diag['Mb'] if getattr(M, '_sh2_diag', None) is not None and not M.S.get('phys_ifs', 0) else (M._cmt_M.max(0) if M.S.get('phys_ifs', 0) else 0 * ps2)
            o = dict(hbl=d['hbl'], sh=d['on_sh'], dp=d['on_dp'], Mb=Mb, Fub=Fu, Fuc=Fc, Km=d['km_bl'], qsh=d['q_shal'], T=T2, q=q2, u=u, rain=d['rain'], zl=d['zlcl'])
            return (T2, q2, u + dtp * du, v + dtp * dv, cr2), o
        return jax.lax.scan(st, (T0, q0, u0, u0 * 0, cr), None, length=int(hours * 3600 / dtp))[1]
    o = {k: np.asarray(v, float)[..., 0, 0] for k, v in go(a3(T), a3(q), cr).items()}; n0 = len(o['hbl']) // 2; mean = lambda k: o[k][n0:].mean(0); zi = np.r_[(z[1:] + z[:-1]) / 2, 0.0]
    th0 = T / (pc / 1e5) ** (RD / CP); th = mean('T') / (pc / 1e5) ** (RD / CP); low = z < 2500; wt = np.diff(pw)[low]; F = mean('Fub') + mean('Fuc'); at = lambda X, h: float(np.interp(h, zi[::-1], X[::-1])); F = F - at(F, 3000.); s = F[-1]
    thv = th * (1 + .61 * mean('q')); r = dict(hbl=mean('hbl'), zlcl=mean('zl'), shallow_on=mean('sh'), deep_on=mean('dp'), Mb=mean('Mb'), dth=np.average(abs(th - th0)[low], weights=wt), dq=1e3 * np.average(abs(mean('q') - q)[low], weights=wt),
        Fu550=at(F, 550) / s, Fu1000=at(F, 1000) / s, Fu1500=at(F, 1500) / s, K300=float(np.interp(300, zi[:-1][::-1], mean('Km')[::-1])), K550=float(np.interp(550, zi[:-1][::-1], mean('Km')[::-1])), K1000=float(np.interp(1000, zi[:-1][::-1], mean('Km')[::-1])),
        thv_300_600=float(np.interp(600, z[::-1], thv[::-1]) - np.interp(300, z[::-1], thv[::-1])), q30=1e3 * mean('q')[-1], q700=1e3 * float(np.interp(700, z[::-1], mean('q')[::-1])), u_700=float(np.interp(700, z[::-1], o['u'][-1][::-1])), rain_mmd=86400 * mean('rain'))
    return {k: float(v) for k, v in r.items()}, dict(z=z, th=th, th0=th0, q=mean('q'), q0=q, o=o, F=F, zi=zi)
if __name__ == '__main__':
    n = int(os.environ.get('NLEV', 75)); R = {}
    for a in sys.argv[3:]: r, _ = run(sys.argv[2], json.loads(a), n); R[a] = r; print('%-2d %-22s' % (n, a), {k: round(v, 3) for k, v in r.items()}, flush=True)
    json.dump(R, open(sys.argv[1], 'w'), indent=1)
