"""MEGAM-R step 4, test R4a (registered docs/rootcause.md 13 Dec 09:40 IST): idealised tropical cyclone of Reed &
Jablonowski (2011, MWR 139; JAMES 3; DCMIP-2012 test 5-1 / DCMIP-2016 TC) on an f-plane at 10 N, doubly periodic,
SST 302.15 K fixed, MEGAM column physics (the adopted global configuration cand2 + sst_hr), 75 layers (tp75, lid 30 hPa).

Analytic start (DCMIP-2016 TC document, eqs. for the moist vortex):
  q(z) = q0 exp(-z/zq1) exp(-(z/zq2)^2)  (z <= zt), qt above;  Tv0 = T0 (1 + 0.608 q0)
  Tv(r,z) = (Tv0 - G z) / (1 + 2 Rd (Tv0 - G z) z / (g zp^2 [1 - pb/dp exp((r/rp)^1.5 + (z/zp)^2)]))
  p(r,z)  = (pb - dp exp(-(r/rp)^1.5 - (z/zp)^2)) ((Tv0 - G z)/Tv0)^(g/(Rd G))       (z <= zt)
          = pt exp(g (zt - z)/(Rd Tvt))                                               (z > zt)
  vT(r,z) = -f r/2 + sqrt(f^2 r^2/4 - 1.5 (r/rp)^1.5 (Tv0 - G z) Rd /
                          (1 + 2 Rd (Tv0 - G z) z/(g zp^2) - pb/dp exp((r/rp)^1.5 + (z/zp)^2)))   (0 above zt)
  T0 302.15 K, G 0.007 K/m, pb 101500 Pa, dp 1115 Pa, rp 282 km, zp 7 km, q0 0.021, zq1 3 km, zq2 8 km, zt 15 km, qt 1e-11.
Model start: dry hydrostatic pressure p_d(z) = pt + int_z^top rho g (1 - q) dz per column -> mu and the level heights
(exact geometry); qv = q/(1-q) at the level height; full pressure at the levels from the DISCRETE moist hydrostatic
relation of the core (so W starts in balance); theta from the moist equation of state; winds from vT at the U/V points.
"""
import os, sys, json, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import jax, jax.numpy as jnp
import r3d, r4phys

g, Rd = r3d.G, r3d.RD
T0, GAM_, PB, DP, RP, ZP, Q0, ZQ1, ZQ2, ZT, QT = 302.15, 0.007, 101500.0, 1115.0, 282000.0, 7000.0, 0.021, 3000.0, 8000.0, 15000.0, 1e-11
TV0 = T0 * (1 + 0.608 * Q0); TVT = TV0 - GAM_ * ZT; PTT = PB * (TVT / TV0) ** (g / (Rd * GAM_))
EXPN = g / (Rd * GAM_)


def rj_q(z):
    return np.where(z <= ZT, Q0 * np.exp(-z / ZQ1) * np.exp(-(z / ZQ2) ** 2), QT)


def rj_p(r, z):
    lo = (PB - DP * np.exp(-(r / RP) ** 1.5 - (z / ZP) ** 2)) * (np.maximum(TV0 - GAM_ * z, 1.0) / TV0) ** EXPN
    return np.where(z <= ZT, lo, PTT * np.exp(g * (ZT - z) / (Rd * TVT)))


def rj_tv(r, z):
    tb_ = TV0 - GAM_ * z
    lo = tb_ / (1 + 2 * Rd * tb_ * z / (g * ZP ** 2 * (1 - PB / DP * np.exp((r / RP) ** 1.5 + (z / ZP) ** 2))))
    return np.where(z <= ZT, lo, TVT)


def rj_vt(r, z, f):
    tb_ = TV0 - GAM_ * z
    den = 1 + 2 * Rd * tb_ * z / (g * ZP ** 2) - PB / DP * np.exp((r / RP) ** 1.5 + (z / ZP) ** 2)
    v = -f * r / 2 + np.sqrt(np.maximum(f ** 2 * r ** 2 / 4 - 1.5 * (r / RP) ** 1.5 * tb_ * Rd / den, 0.0))
    return np.where(z <= ZT, v, 0.0)


def dry_table(rr, zf):
    """p_d(r, z) on a radial table: dry pressure integrated down from the top of zf, where q ~ 0 (p_d = p there)."""
    R, Z = np.meshgrid(rr, zf, indexing='ij')
    p = rj_p(R, Z); tv = rj_tv(R, Z); q = rj_q(Z)
    rho_d = p / (Rd * tv) * (1 - q)
    dz = np.diff(zf)
    inc = 0.5 * (rho_d[:, 1:] + rho_d[:, :-1]) * g * dz
    pd = p[:, -1:] + np.concatenate([np.cumsum(inc[:, ::-1], axis=1)[:, ::-1], np.zeros((len(rr), 1))], axis=1)
    return pd


def rj_init(gr, xc, yc, f):
    nx, ny, nz = gr['nx'], gr['ny'], gr['nz']
    x, y = gr['x'], gr['y']
    zf = np.arange(0.0, 32000.0, 10.0); rr = np.arange(0.0, 1.5e6 + 1, 1000.0)
    PD = dry_table(rr, zf)
    def periodic(d, L):
        return (d + L / 2) % L - L / 2
    Lx, Ly = nx * gr['dx'], ny * gr['dy']
    dxm = periodic(x[:, None] - xc, Lx); dym = periodic(y[None, :] - yc, Ly); rm = np.hypot(dxm, dym)
    # mu and level heights per column (radial interpolation of the dry table, then height of each eta-level pressure)
    ir = np.clip(rm / 1000.0, 0, len(rr) - 1.001); i0 = ir.astype(int); w = ir - i0
    pdc = (1 - w)[..., None] * PD[i0] + w[..., None] * PD[i0 + 1]          # [nx, ny, nzf]
    pt = gr['pt']; mu = pdc[..., 0] - pt
    pe = gr['Bw'] * mu[..., None] + (gr['eta_w'] - gr['Bw']) * (r3d.P0 - pt) + pt
    ze = np.empty((nx, ny, nz + 1))
    lpd = np.log(pdc[..., ::-1])
    for i in range(nx):
        for j in range(ny):
            ze[i, j] = np.interp(np.log(pe[i, j]), lpd[i, j], zf[::-1])
    ze[..., 0] = 0.0
    zm = 0.5 * (ze[..., 1:] + ze[..., :-1])
    q = rj_q(zm); qv = q / (1 - q)
    phi = g * ze
    M = gr['c1'] * mu[..., None] + gr['c2']
    al = (phi[..., 1:] - phi[..., :-1]) / (M * gr['dn'])
    # full pressure at the levels from the core's discrete moist hydrostatic relation: Hw = qw Mw at w levels 1..nz
    ph = r3d.ph_m(mu, gr, np)
    qw = np.concatenate([(gr['dn'][1:] * qv[..., :-1] + gr['dn'][:-1] * qv[..., 1:]) / (gr['dn'][:-1] + gr['dn'][1:]), qv[..., -1:]], axis=-1)
    Mw = gr['c1w'][1:] * mu[..., None] + gr['c2w'][1:]
    D = np.zeros((nx, ny, nz + 1))
    for k in range(nz, 0, -1):
        D[..., k - 1] = D[..., k] + gr['dnw'][k] * qw[..., k - 1] * Mw[..., k - 1]
    p = ph + D[..., :nz]
    thm = (p / r3d.P0) ** (1.0 / r3d.GAM) * r3d.P0 * al / Rd
    th = thm / (1 + r3d.RV_RD * qv)
    # winds at the U (i+1/2, j) and V (i, j+1/2) points, at the level height
    def wind(xs, ys, comp):
        ddx = periodic(xs[:, None] - xc, Lx); ddy = periodic(ys[None, :] - yc, Ly); r = np.hypot(ddx, ddy)
        vt = rj_vt(r[..., None], zm, f)
        return (-vt * ddy[..., None] / np.maximum(r[..., None], 1.0)) if comp == 'u' else (vt * ddx[..., None] / np.maximum(r[..., None], 1.0))
    u = wind(x + 0.5 * gr['dx'], y, 'u'); v = wind(x, y + 0.5 * gr['dy'], 'v')
    muu = 0.5 * (mu + np.roll(mu, -1, 0)); muv = 0.5 * (mu + np.roll(mu, -1, 1))
    Mu = gr['c1'] * muu[..., None] + gr['c2']; Mv = gr['c1'] * muv[..., None] + gr['c2']
    s = dict(mu=jnp.asarray(mu - gr['mub']), U=jnp.asarray(Mu * u), V=jnp.asarray(Mv * v), W=jnp.zeros((nx, ny, nz + 1)),
             Th=jnp.asarray(M * th), phi=jnp.asarray(phi - gr['phib']), Qv=jnp.asarray(M * qv))
    return s, dict(T_low=th[..., 0] * (p[..., 0] / r3d.P0) ** r3d.KAP)


def moist_rebalance(s, gr):
    """make a state with vapour Qv consistent with the moist core, keeping its geometry (phi, mu): full pressure at the
    levels from the core's DISCRETE moist hydrostatic relation (as rj_init), theta from the moist equation of state.
    Used where vapour is added to a dry-balanced start (R4b bench; the 14 Dec NaN: adding Qv alone raised the equation-
    of-state pressure by ~3.6 % and left the water's weight unbalanced)."""
    mu = np.asarray(s['mu'], np.float64) + gr['mub']; phi = np.asarray(s['phi'], np.float64) + gr['phib']
    M = gr['c1'] * mu[..., None] + gr['c2']; qv = np.asarray(s['Qv'], np.float64) / M
    al = (phi[..., 1:] - phi[..., :-1]) / (M * gr['dn'])
    ph = r3d.ph_m(mu, gr, np); nz = gr['nz']
    qw = np.concatenate([(gr['dn'][1:] * qv[..., :-1] + gr['dn'][:-1] * qv[..., 1:]) / (gr['dn'][:-1] + gr['dn'][1:]), qv[..., -1:]], axis=-1)
    Mw = gr['c1w'][1:] * mu[..., None] + gr['c2w'][1:]
    D = np.zeros(mu.shape + (nz + 1,))
    for k in range(nz, 0, -1):
        D[..., k - 1] = D[..., k] + gr['dnw'][k] * qw[..., k - 1] * Mw[..., k - 1]
    p = ph + D[..., :nz]
    th = (p / r3d.P0) ** (1.0 / r3d.GAM) * r3d.P0 * al / Rd / (1 + r3d.RV_RD * qv)
    return dict(s, Th=jnp.asarray(M * th))


def setup(n=222, dx=9000.0, nz=75, lat=10.0, zd=5000.0):
    hs = np.zeros((n, n))
    zf = np.linspace(0, 30000, 3001); pf = rj_p(0 * zf + 1e7, zf)
    gr = r3d.make_grid(n, n, nz, dx, dx, hs, zf, pf, None, levels=r3d.tp_eta(nz, ptop=3000.0))
    gr = r3d.set_damping(gr, zd)
    f = 2 * 7.292e-5 * np.sin(np.radians(lat)); gr['f'] = np.full((n, n), f)
    s, aux = rj_init(gr, n * dx / 2, n * dx / 2, f)
    return gr, s, aux, f


def breakdown(s, cr, gr, M, phys1, stem):
    """D4-2: heating by process (K/h) in the column of the largest held physics heating, top-first levels, plus the
    column's T, q, w and the carried cloud. Saves the profiles and the column inputs to <stem>.npz/.json."""
    c = r4phys.columns(s, gr); d = c['d']
    q = np.asarray(s['phys']['Th'] / d['M']) * 3600.0
    i, j, k = np.unravel_index(np.argmax(np.abs(q)), q.shape)
    phys, cr2, dd = phys1(s, cr)
    col = lambda a: np.asarray(a)[:, i, j] * 3600.0
    out = {nm: col(dd[nm]).tolist() for nm in ('h_bl', 'h_deep', 'h_shal', 'h_lsc', 'h_evap', 'rad_app') if nm in dd}
    if 'cnet' in dd: out['h_cnet'] = (col(dd['cnet']) * r4phys.LV / r4phys.CP_PHYS).tolist()
    tf = lambda a: np.asarray(r4phys.top_first(a))[:, i, j]
    out.update(i=int(i), j=int(j), k_ground=int(k), held_kph=float(q[i, j, k]), T=tf(c['T']).tolist(), q=tf(c['q']).tolist(),
               p=tf(c['pc']).tolist(), w=np.asarray(d['w'])[i, j].tolist(), cql=np.asarray(cr['cql'])[:, i, j].tolist(),
               cfa=np.asarray(cr['cfa'])[:, i, j].tolist(), rain_col=float(np.asarray(dd['rain'])[i, j]))
    # D4-4: horizontal structure of the updraft around the hottest column (21 x 21 points, periodic), +-6 levels
    nx, ny = q.shape[:2]; ii = (np.arange(-10, 11) + i) % nx; jj = (np.arange(-10, 11) + j) % ny
    wm = np.asarray(r3d.w_to_m(d['w'][..., 1:])) if False else 0.5 * (np.asarray(d['w'])[..., 1:] + np.asarray(d['w'])[..., :-1])
    ks = np.clip(np.arange(k - 6, k + 7), 0, q.shape[2] - 1)
    win = wm[np.ix_(ii, jj, ks)]; thw = np.asarray(d['th'])[np.ix_(ii, jj, ks)]; qvw = np.asarray(d['qv'])[np.ix_(ii, jj, ks)]
    w0 = win[..., 6]; wmax = float(w0.max()); nhalf = int((w0 > 0.5 * wmax).sum())
    a = w0 - w0.mean(); P = np.abs(np.fft.fft2(a)) ** 2; kx = np.fft.fftfreq(21); KX, KY = np.meshgrid(kx, kx, indexing='ij'); K = np.hypot(KX, KY)
    band = (K >= 1 / 3.0) & (K <= 0.5 * np.sqrt(2) + 1e-9)
    out.update(d44=dict(w_max=wmax, n_half=nhalf, half_width_dx=float(np.sqrt(nhalf / np.pi)), frac_2_3dx=float(P[band].sum() / max(P.sum(), 1e-30)),
                        w_row=w0[:, 10].tolist(), w_col=w0[10, :].tolist()))
    np.savez(stem + '.npz', w=win, th=thw, qv=qvw, i=i, j=j, k=k)
    print('D4-4 updraft: w_max %.2f m/s, points above half max %d (equivalent half-width %.2f dx), variance at 2-3 dx %.0f %%' % (wmax, nhalf, out['d44']['half_width_dx'], 100 * out['d44']['frac_2_3dx']), flush=True)
    print('D4-4 w along x through the core:', ' '.join('%.1f' % v for v in w0[:, 10][5:16]), flush=True)
    json.dump(out, open(stem + '.json', 'w'), indent=1)
    L = len(out['p']); kk = L - 1 - k
    print('D4-2 column', i, j, 'level(top-first)', kk, 'p %.0f hPa' % (out['p'][kk] / 100), 'held %.1f K/h' % out['held_kph'], flush=True)
    for nm in ('h_bl', 'h_deep', 'h_shal', 'h_lsc', 'h_evap', 'rad_app', 'h_cnet'):
        if nm in out: print('  %-8s at level %7.2f  column max %7.2f  min %7.2f K/h' % (nm, out[nm][kk], max(out[nm]), min(out[nm])), flush=True)


def load_cfg(path):
    c = json.load(open(path)); return c['variants'][0]['set']


def stats(s, cr, gr, M, dx):
    c = r4phys.columns(s, gr)
    ps = np.asarray(c['ps']); u1 = np.asarray(c['u'][..., 0]); v1 = np.asarray(c['v'][..., 0]); wsp = np.hypot(u1, v1)
    i, j = np.unravel_index(np.argmin(ps), ps.shape)
    vap, cl = r4phys.water(s, cr, gr)
    return dict(ps_min=float(ps.min()) / 100.0, wmax=float(wsp.max()), ci=int(i), cj=int(j), x_km=float((i + 0.5) * dx / 1e3), y_km=float((j + 0.5) * dx / 1e3),
                vap=float(np.asarray(vap).sum()), cld=float(np.asarray(cl).sum()), rain=float(np.asarray(cr['rain']).sum()),
                evap=float(np.asarray(cr['evap']).sum()) if 'evap' in cr else None, mu=float(np.asarray(s['mu'], np.float64).sum()),
                wabs=float(np.abs(np.asarray(s['W'])).max()), finite=bool(np.isfinite(ps).all()), **courant(s, gr, c))


DT_RUN = [54.0]


def courant(s, gr, c):
    """D4-1 diagnostics: max vertical Courant |Omega / Mw| dt / dnw (eta units) with its level, max horizontal Courant,
    max |w| (m/s) and max physics heating rate (K/h)."""
    dt = DT_RUN[0]; d = c['d']
    Om, _ = r3d.omega(s['U'], s['V'], gr); Om = np.asarray(Om[..., 1:-1]); Mw = np.asarray(d['Mw'][..., 1:-1])
    cz = np.abs(Om / Mw) * dt / gr['dnw'][1:-1]
    kz = int(np.unravel_index(np.argmax(cz), cz.shape)[-1]) + 1
    ch = max(float(np.abs(np.asarray(d['u'])).max()), float(np.abs(np.asarray(d['v'])).max())) * dt / gr['dx']
    out = dict(cz=float(cz.max()), cz_k=kz, ch=ch, w=float(np.abs(np.asarray(d['w'])).max()))
    if 'phys' in s:
        out['qth_kph'] = float(np.abs(np.asarray(s['phys']['Th'] / d['M'])).max()) * 3600.0
    return out


def main():
    import argparse
    a = argparse.ArgumentParser()
    a.add_argument('--n', type=int, default=222); a.add_argument('--dx', type=float, default=9000.0)
    a.add_argument('--dt', type=float, default=54.0); a.add_argument('--ns', type=int, default=4)
    a.add_argument('--nphys', type=int, default=5); a.add_argument('--hours', type=float, default=240.0)
    a.add_argument('--every', type=float, default=6.0); a.add_argument('--cfg', default=os.path.join(HERE, '..', '..', 'data', 'cyclone', 'kaggle_cfg', 'cand2_d10_sshr.json'))
    a.add_argument('--rad_every', type=int, default=2); a.add_argument('--out', default='R4a.json')
    a.add_argument('--phys_off', type=int, default=0)
    a.add_argument('--smag', type=float, default=0.0)            # D4-5a: Smagorinsky cs (0 = off)
    a.add_argument('--wdamp', type=int, default=0)               # D4-5b: WRF w damping
    a.add_argument('--zimp', type=int, default=0)                # D4-9: implicit-explicit vertical advection
    a.add_argument('--nblock', type=int, default=1)               # physics in x-strips (memory), r4phys.run_columns
    a.add_argument('--dump_q', type=float, default=0.0)            # D4-2: at the first output whose max physics heating exceeds this (K/h), break it down by process and stop
    A = a.parse_args()
    t0 = time.time(); DT_RUN[0] = A.dt
    gr, s, aux, f = setup(A.n, A.dx)
    if A.smag > 0: gr['smag'] = A.smag; gr['smag_dt'] = A.dt
    if A.wdamp: gr['wdamp'] = True; gr['wdamp_dt'] = A.dt
    if A.zimp: gr['zimp'] = True; gr['zimp_dt'] = A.dt
    s = r3d.refresh_slope(s, gr)
    dtp = A.dt * A.nphys
    cfg = load_cfg(A.cfg)
    # fixed SST (DCMIP: the slab's wind cooling off), evaporation total kept for the water budget, radiation every rad_every calls
    M = r4phys.make_physics(cfg, A.n, A.n, gr['nz'], dtp, 10.0, 90.0, extra=dict(ent=0.0, evap_out=1, rad_every=A.rad_every, phys_off=bool(A.phys_off)))
    M.nblock = A.nblock
    cr = r4phys.make_carry(M, aux['T_low'], np.full((A.n, A.n), T0, np.float32), 244.0, 0.0, r4phys.top_first(r4phys.columns(s, gr)['T']))
    many, phys1 = r4phys.make_runner(gr, A.dt, A.ns, A.nphys, M)
    phys, cr, _ = phys1(s, cr)
    s = dict(s, phys=phys)
    k_out = int(round(A.every * 3600 / dtp)); nout = int(round(A.hours / A.every))
    st0 = stats(s, cr, gr, M, A.dx); st0['h'] = 0.0; rec = [st0]
    print('init %.0f s' % (time.time() - t0), json.dumps(st0), flush=True)
    for n in range(nout):
        t1 = time.time(); s, cr = many((s, cr), k_out)
        st = stats(s, cr, gr, M, A.dx); st['h'] = (n + 1) * A.every; st['wall_s'] = time.time() - t1; rec.append(st)
        print(json.dumps(st), flush=True)
        json.dump(dict(args=vars(A), rec=rec), open(A.out, 'w'), indent=1)
        if A.dump_q > 0 and st.get('qth_kph', 0) > A.dump_q:
            breakdown(s, cr, gr, M, phys1, A.out.replace('.json', '_dump'))
            break
        if not st['finite']: break


if __name__ == '__main__':
    main()
