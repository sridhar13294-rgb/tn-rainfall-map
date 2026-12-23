"""MEGAM-R, build step 2 (Stage 3, docs/regional_spec.md; test R2 registered in docs/rootcause.md 9 Dec 11:11 IST).

3-D (x, y, eta) DRY core over terrain. Numerics are those of r2d.py (R1 PASS, code 89d67201f), extended to:
  * a second horizontal direction (C-grid: U at x-faces i+1/2, V at y-faces j+1/2, W and phi at w levels)
  * the hybrid terrain-following -> pressure vertical coordinate (WRF hybrid, Park et al. 2019 MWR; Simmons & Burridge
    1981): dry hydrostatic pressure  p_h = B(eta) mu + (eta - B(eta)) (P0 - pt) + pt,  mu = p_s - pt,
    B = 0 for eta <= eta_c, B = 2.2 s^2 - 1.2 s^3 (s = (eta - eta_c)/(1 - eta_c)) above it for eta_c = 0.2 (B(1) = 1,
    B'(1) = 1, B and B' continuous at eta_c). Mass per unit eta in a layer: M = c1 mu + c2 (c1 = dB/deta, c2 = (1-c1)(P0-pt)),
    discretised exactly so M dn is the layer's pressure thickness.
  * perturbations from a FIXED base state (isothermal TB = 250 K, hydrostatic in the same coordinate over the terrain).
    The horizontal pressure gradient is WRF's perturbation form (Skamarock et al. 2019, eq. 2.xx), dry:
        -[ M (dphi'/dx + alpha dp'/dx + alpha' dpbar/dx) + dphi/dx (dp'/deta - c1 mu') ]
    which is exact for the base state at rest; the R2a rest test uses an atmosphere that differs from the base state.
  * Rayleigh damping of w near the top (Klemp, Dudhia & Hassiotis 2008), implicit in the acoustic steps
  * optional lateral relaxation zones towards a reference state (for the periodic Schar test only)
Lower boundary: Omega = 0 at the ground; w at the ground = v . grad(h) (diagnostic, used in w advection); phi(ground) = g h.
Top: constant pressure pt (p'' = 0), as r2d. No explicit diffusion (nu = 0 in R2). Map factor 1 (idealised).
Array layout: mass [nx, ny, nz], w levels [nx, ny, nz+1], k = 0 at the ground. U[i] at x-face i+1/2, V[j] at y-face j+1/2.
"""
import os, jax, jax.numpy as jnp, numpy as np
X64 = os.environ.get('R3D_X64', '1') != '0'                         # R3D_X64=0: single precision (WRF default)
jax.config.update('jax_enable_x64', X64)

G, RD, CP, P0 = 9.81, 287.0, 1004.0, 1.0e5
CV = CP - RD; GAM = CP / CV; KAP = RD / CP
TB = 250.0
RV_RD = 461.6 / 287.0                                              # Rv / Rd (moist equation of state, step 4)
BETA = 0.1


# ---------------------------------------------------------------- profiles
def profile_p(zf, T=None, theta=None, ps=P0):
    """hydrostatic p(z) on the fine grid zf (from z = zf[0] where p = ps) for a temperature or theta profile."""
    if T is not None:
        lnp = np.concatenate([[0.0], np.cumsum(-G / (RD * 0.5 * (T[1:] + T[:-1])) * np.diff(zf))])
        return ps * np.exp(lnp)
    pi = (ps / P0) ** KAP + np.concatenate([[0.0], np.cumsum(-G / (CP * 0.5 * (theta[1:] + theta[:-1])) * np.diff(zf))])
    return P0 * pi ** (1.0 / KAP)


def hybrid_B(eta, eta_c):
    if eta_c is None:
        return eta.copy()                                         # pure terrain-following (sigma-like)
    s = np.clip((eta - eta_c) / (1.0 - eta_c), 0.0, 1.0)
    return (2.0 + eta_c) * s ** 2 - (1.0 + eta_c) * s ** 3


# ---------------------------------------------------------------- grid + base state
def tp_eta(m=75, ptop=3000.0):
    """eta interfaces (ground -> top) with the global model's 'tpNN' packing (mm2.sigma_bounds: thin layers in the
    boundary layer, near the tropopause and at the top), fitted between the ground and the regional lid ptop (Pa):
    p = ptop + sigma (P0 - ptop) over sea-level ground. The global top interface is p = 0; copying it (lid 2 hPa)
    made a top layer spanning a 4.4-fold pressure drop and the core went unstable (R2-75 fail-5why, 10 Dec)."""
    s = np.linspace(0, 1, 20001)
    dens = 1.0 + 1.3 * np.exp(-((s - 0.17) / 0.08) ** 2) + 1.5 * np.exp(-((1 - s) / 0.08) ** 2) + 1.0 * np.exp(-(s / 0.05) ** 2)
    cum = np.concatenate([[0], np.cumsum(0.5 * (dens[1:] + dens[:-1]) * np.diff(s))]); cum /= cum[-1]
    b = np.interp(np.linspace(0, 1, m + 1), cum, s)                 # sigma, top (0) -> ground (1), as mm2.sigma_bounds
    return b[::-1].copy(), ptop                                    # eta = sigma between the lid and P0


def make_grid(nx, ny, nz, dx, dy, hs, zf, pf, ztop, eta_c=0.2, levels=None):
    """eta levels: uniform dz over flat ground (p(0) = P0) in the test profile (zf, pf); pt = p(ztop).
    hs [nx, ny] terrain height (m). Base state: isothermal TB, p(z=0) = P0, in the same coordinate."""
    if levels is None:                                             # uniform dz over flat ground in the test profile
        zw0 = np.linspace(0.0, ztop, nz + 1)
        pw0 = np.interp(zw0, zf, pf)
        pt = pw0[-1]
        eta_w = (pw0 - pt) / (P0 - pt)
    else:                                                          # given levels, e.g. tp_eta(75): (eta_w, pt)
        eta_w, pt = levels; eta_w = np.array(eta_w, float); assert len(eta_w) == nz + 1
    eta_w[0], eta_w[-1] = 1.0, 0.0
    eta_m = 0.5 * (eta_w[:-1] + eta_w[1:])
    dn = eta_w[:-1] - eta_w[1:]
    dnw = np.empty(nz + 1); dnw[0] = dn[0]; dnw[1:nz] = eta_m[:-1] - eta_m[1:]; dnw[nz] = eta_m[-1]
    Bw = hybrid_B(eta_w, eta_c); Bw[0], Bw[-1] = 1.0, 0.0
    Bm = 0.5 * (Bw[:-1] + Bw[1:])          # as WRF (c3h = mean of c3f): mass-level p_h is then the mean of its edges
    c1 = (Bw[:-1] - Bw[1:]) / dn; c2 = (1.0 - c1) * (P0 - pt)
    Bmx = np.concatenate([Bm, [0.0]])
    c1w = np.empty(nz + 1); c1w[1:] = (Bmx[:-1] - Bmx[1:]) / dnw[1:]; c1w[0] = c1[0]
    c2w = (1.0 - c1w) * (P0 - pt)
    psb = P0 * np.exp(-G * hs / (RD * TB))
    mub = psb - pt
    gr = dict(Bw=Bw, eta_w=eta_w, pt=pt)
    pb = ph_m(mub, gr, np)
    ab = RD * TB / pb
    Mb = c1[None, None, :] * mub[..., None] + c2[None, None, :]
    phib = np.concatenate([G * hs[..., None], G * hs[..., None] + np.cumsum(Mb * ab * dn, axis=2)], axis=2)
    # base-state pieces precomputed in double precision, so a single-precision run only ever differences perturbations
    peb = Bw * mub[..., None] + (eta_w - Bw) * (P0 - pt) + pt
    Db = np.log(peb[..., :-1] / peb[..., 1:]); wb = np.log(peb[..., :-1] * Db / (peb[..., :-1] - peb[..., 1:])) / Db
    dphib = phib[..., 1:] - phib[..., :-1]
    phibm = phib[..., :-1] + wb * dphib                            # = phi_mass(phib, mub) (isothermal base: exact)
    lpb = np.log(pb); phiba = 0.5 * (phib[..., :-1] + phib[..., 1:])
    etw = eta_w
    dphib_eta = np.concatenate([(phib[..., :-2] - phib[..., 2:]) / (etw[:-2] - etw[2:]),
                                ((phib[..., -2] - phib[..., -1]) / (etw[-2] - etw[-1]))[..., None]], axis=-1)
    dxf = lambda a: (np.roll(a, -1, 0) - a); dyf = lambda a: (np.roll(a, -1, 1) - a)
    return dict(nx=nx, ny=ny, nz=nz, dx=dx, dy=dy, pt=pt, eta_w=eta_w, eta_m=eta_m, dn=dn, dnw=dnw, Bw=Bw, Bm=Bm,
                c1=c1, c2=c2, c1w=c1w, c2w=c2w, hs=hs, mub=mub, pb=pb, ab=ab, phib=phib, ztop=ztop,
                wb=wb, dphib=dphib, phibm=phibm, dlpb_x=dxf(lpb), dlpb_y=dyf(lpb), dphibm_x=dxf(phibm), dphibm_y=dyf(phibm),
                dphiba_x=dxf(phiba), dphiba_y=dyf(phiba), dphib_eta=dphib_eta,
                thb=TB * (P0 / pb) ** KAP, Mb=Mb, peb=peb, Db=Db,
                x=(np.arange(nx) + 0.5) * dx, y=(np.arange(ny) + 0.5) * dy, rd=None, relax=None)


A_EARTH = 6.371e6


def mercator(lon0, lat0, nx, ny, dx, lat_ts=None):
    """Mercator grid (spec: C-grid on a Mercator projection): nx x ny mass points with grid spacing dx (m) true at
    latitude lat_ts (default: the domain centre), south-west mass point at (lon0, lat0). Returns lon [nx], lat [ny] of
    the mass points, lat of the V points (j+1/2), and the map-factor fields for gr: m = cos(lat_ts)/cos(lat) at mass
    (and U) points, m_v at V points, tanA = dm/dy = tan(lat)/a at mass and V points (Mercator curvature term)."""
    R = A_EARTH
    ymerc = lambda la: np.log(np.tan(np.pi / 4 + np.radians(la) / 2))
    if lat_ts is None:                                             # true at the domain's middle row (fixed point, converges fast)
        lat_ts = lat0 + np.degrees(0.5 * (ny - 1) * dx / R)
        for _ in range(20):
            yc = ymerc(lat0) + 0.5 * (ny - 1) * dx / (R * np.cos(np.radians(lat_ts)))
            lat_ts = np.degrees(2 * np.arctan(np.exp(yc)) - np.pi / 2)
    c = np.cos(np.radians(lat_ts)); Rc = R * c
    y0 = ymerc(lat0)
    lat = np.degrees(2 * np.arctan(np.exp(y0 + np.arange(ny) * dx / Rc)) - np.pi / 2)
    latv = np.degrees(2 * np.arctan(np.exp(y0 + (np.arange(ny) + 0.5) * dx / Rc)) - np.pi / 2)
    lon = lon0 + np.degrees(np.arange(nx) * dx / Rc)
    m = np.broadcast_to(c / np.cos(np.radians(lat))[None, :], (nx, ny)).copy()
    m_v = np.broadcast_to(c / np.cos(np.radians(latv))[None, :], (nx, ny)).copy()
    tanA = np.broadcast_to(np.tan(np.radians(lat))[None, :] / R, (nx, ny)).copy()
    tanA_v = np.broadcast_to(np.tan(np.radians(latv))[None, :] / R, (nx, ny)).copy()
    return dict(lon=lon, lat=lat, latv=latv, lat_ts=lat_ts, m=m, m_v=m_v, tanA=tanA, tanA_v=tanA_v)


def set_map(gr, mp):
    """put the map-factor fields of mercator() into the grid (switches the core to the map-factor form)."""
    for k in ('m', 'm_v', 'tanA', 'tanA_v'):
        gr[k] = mp[k]
    gr['area'] = (gr['dx'] / mp['m']) * (gr['dy'] / mp['m'])        # earth area of each cell (m2), for budgets
    return gr


def set_damping(gr, zd, gamma=0.2):
    """KDH08 w damping coefficient at w levels 1..nz from the base heights: gamma sin^2(pi/2 (1 - (ztop - z)/zd))."""
    z = gr['phib'][..., 1:] / G
    zt = gr['phib'][..., -1:] / G
    f = np.clip(1.0 - (zt - z) / zd, 0.0, 1.0)
    gr['rd'] = gamma * np.sin(0.5 * np.pi * f) ** 2
    return gr


def init_state(gr, zf, Tf, pf, u0=0.0, v0=0.0):
    """Hydrostatic start in the test profile (fine-grid zf, Tf, pf): mu from the profile's surface pressure over the
    terrain; the w-level heights are the profile's heights of the level pressures (exact), so each layer holds the
    profile's own thickness and its temperature is the layer-mean one (T = alpha p_h / R). Uniform wind u0, v0."""
    nx, ny, nz = gr['nx'], gr['ny'], gr['nz']
    ps = np.exp(np.interp(gr['hs'], zf, np.log(pf))); mu = ps - gr['pt']   # log-p interpolation (linear in p left a
    # 0.4 mm height error at the ground = 0.002 K in a 60 m bottom layer = 1e-5 m/s2 false push on steep slopes)
    M = gr['c1'][None, None, :] * mu[..., None] + gr['c2'][None, None, :]
    pe = gr['Bw'] * mu[..., None] + (gr['eta_w'] - gr['Bw']) * (P0 - gr['pt']) + gr['pt']
    ze = np.interp(np.log(pe), np.log(pf[::-1]), zf[::-1]); ze[..., 0] = gr['hs']
    phi = G * ze
    ph = ph_m(mu, gr, np)
    al = (phi[..., 1:] - phi[..., :-1]) / (M * gr['dn'])
    T = al * ph / RD
    th = T * (P0 / ph) ** KAP
    muu = 0.5 * (mu + np.roll(mu, -1, 0)); muv = 0.5 * (mu + np.roll(mu, -1, 1))
    Mu = gr['c1'] * muu[..., None] + gr['c2']; Mv = gr['c1'] * muv[..., None] + gr['c2']
    # prognostic mu and phi are PERTURBATIONS from the base state (as WRF): mu' = mu - mub, phi' = phi - phib
    return dict(mu=jnp.asarray(mu - gr['mub']), U=jnp.asarray(Mu * u0), V=jnp.asarray(Mv * v0),
                W=jnp.zeros((nx, ny, nz + 1)), Th=jnp.asarray(M * th), phi=jnp.asarray(phi - gr['phib']))


# ---------------------------------------------------------------- operators
xp = lambda a, s=1: jnp.roll(a, -s, axis=0)
xm = lambda a, s=1: jnp.roll(a, s, axis=0)
yp = lambda a, s=1: jnp.roll(a, -s, axis=1)
ym = lambda a, s=1: jnp.roll(a, s, axis=1)
avx = lambda a: 0.5 * (a + xp(a))
avy = lambda a: 0.5 * (a + yp(a))


def face5(q, vel, ax):
    """5th-order upwind-biased value at the face between q[i] and q[i+1] along axis ax (periodic). One wrap-pad and
    six slices (fusible) instead of five rolls (each a full copy on CPU): R2c memory work, 11 Dec."""
    n = q.shape[ax]
    pw = [(0, 0)] * q.ndim; pw[ax] = (2, 3)
    qp_ = jnp.pad(q, pw, mode='wrap')
    sl = lambda o: jax.lax.slice_in_dim(qp_, o, o + n, axis=ax)
    qm2, qm1, q0, qp1, qp2, qp3 = sl(0), sl(1), sl(2), sl(3), sl(4), sl(5)
    cen = (37.0 * (q0 + qp1) - 8.0 * (qm1 + qp2) + (qm2 + qp3)) / 60.0
    upw = (10.0 * (qp1 - q0) - 5.0 * (qp2 - qm1) + (qp3 - qm2)) / 60.0
    return cen - jnp.sign(vel) * upw


def vface3(q, vel):
    """value at interior faces between levels k-1 and k (k = 1..n-1) along the last axis; 3rd order inside."""
    n = q.shape[-1]
    lo, hi = q[..., :-1], q[..., 1:]
    out = 0.5 * (lo + hi)
    if n >= 4:
        qm2, qm1, q0, qp1 = q[..., 0:n - 3], q[..., 1:n - 2], q[..., 2:n - 1], q[..., 3:n]
        v = vel[..., 1:n - 2]
        f3 = (7.0 * (q0 + qm1) - (qp1 + qm2)) / 12.0 + jnp.sign(v) * ((qp1 - qm2) - 3.0 * (q0 - qm1)) / 12.0
        out = out.at[..., 1:n - 2].set(f3)
    return out


def thomas(a, b, c, d):
    """tridiagonal solve along the last axis: the library's batched solver (cuSPARSE gtsv on GPU, LAPACK on CPU).
    The hand-written scan below took 0.18 s of each 0.22 s acoustic sub-step on the T4 (R2c fail-5why, 12 Dec);
    results agree to rounding (2e-16)."""
    return jax.lax.linalg.tridiagonal_solve(a, b, c, d[..., None])[..., 0]


def thomas_scan(a, b, c, d):
    """the original sequential Thomas solve (kept for reference/tests)."""
    sh = d.shape; n = sh[-1]
    a, b, c, d = (t.reshape(-1, n) for t in (a, b, c, d))
    def fwd(carry, xs):
        cp, dp = carry; ak, bk, ck, dk = xs
        m_ = bk - ak * cp; cn = ck / m_; dn_ = (dk - ak * dp) / m_
        return (cn, dn_), (cn, dn_)
    z = jnp.zeros(a.shape[0])
    _, (cps, dps) = jax.lax.scan(fwd, (z, z), (a.T, b.T, c.T, d.T))
    def bwd(xn, xs):
        cpk, dpk = xs; xk = dpk - cpk * xn
        return xk, xk
    _, xs = jax.lax.scan(bwd, z, (cps[::-1], dps[::-1]))
    return xs[::-1].T.reshape(sh)


def ph_m(mu, gr, xp_):
    """hydrostatic pressure at mass levels = log-mean of the layer's edge pressures (Simmons & Burridge 1981 style):
    with alpha = R T / p_m the layer thickness is R T ln(p_lo/p_hi), exact for an isothermal layer."""
    Bw = xp_.asarray(gr['Bw']); ew = xp_.asarray(gr['eta_w']); pt = gr['pt']
    pe = Bw * mu[..., None] + (ew - Bw) * (P0 - pt) + pt
    lo, hi = pe[..., :-1], pe[..., 1:]
    return (lo - hi) / xp_.log(lo / hi)


def phi_mass(phi, mu, gr, sl=None):
    """phi at mass levels: linear in ln p_h between the layer edges (p_h at the level = log-mean of the edges), plus,
    when the lapse slope sl = dT/d(-ln p) is given, the quadratic term from T varying linearly in ln p across the
    layer: exact for a layer whose T is linear in ln p."""
    Bw = J(gr, 'Bw'); ew = J(gr, 'eta_w'); pt = gr['pt']
    pe = Bw * mu[..., None] + (ew - Bw) * (P0 - pt) + pt
    lo, hi = pe[..., :-1], pe[..., 1:]
    D = jnp.log(lo / hi)                                           # layer depth in -ln p (> 0)
    pm = (lo - hi) / D
    um = jnp.log(lo / pm)                                          # height of the level above the lower edge, in -ln p
    out = phi[..., :-1] + (um / D) * (phi[..., 1:] - phi[..., :-1])
    if sl is None:
        return out
    s_, q_ = sl[..., 0], sl[..., 1]
    h = um - 0.5 * D
    return out + RD * (s_ * um * (um - D) / 2.0 + q_ * (h ** 3 + D ** 3 / 8.0) / 6.0 - q_ * um * D ** 2 / 24.0)


def phi_mass_p(phip, mu, gr, sl=None):
    """perturbation of phi at mass levels from the base's phibm (phi_mass of the full phi minus phi_mass of the base),
    formed from perturbations only: phi'_lo + w dphi' + (w - wb) dphibar [+ lapse terms]."""
    Bw = J(gr, 'Bw'); ew = J(gr, 'eta_w'); pt = gr['pt']
    pe = Bw * mu[..., None] + (ew - Bw) * (P0 - pt) + pt
    lo, hi = pe[..., :-1], pe[..., 1:]
    D = jnp.log(lo / hi); pm = (lo - hi) / D; um = jnp.log(lo / pm); w = um / D
    out = phip[..., :-1] + w * (phip[..., 1:] - phip[..., :-1]) + (w - J(gr, 'wb')) * J(gr, 'dphib')
    if sl is None:
        return out
    s_, q_ = sl[..., 0], sl[..., 1]
    h = um - 0.5 * D
    return out + RD * (s_ * um * (um - D) / 2.0 + q_ * (h ** 3 + D ** 3 / 8.0) / 6.0 - q_ * um * D ** 2 / 24.0)


def layer_slope(T, lo, D, width=0.08, band=12):
    """slope and curvature of T in -ln p at mass levels from a WEIGHTED least-squares quadratic over a fixed depth
    (Gaussian weights, half-width `width` in -ln p, ~650 m): independent of the layer thickness, so thin layers
    (75-layer grid) do not turn rounding/interpolation noise into curvature (R2a-75 diagnosis, 10 Dec)."""
    c = jnp.log(P0 / lo) + 0.5 * D
    nz = T.shape[-1]; S, Q = [], []
    for k in range(nz):
        j0, j1 = max(0, k - band), min(nz, k + band + 1)
        x = c[..., j0:j1] - c[..., k:k + 1]; y = T[..., j0:j1] - T[..., k:k + 1]
        w = jnp.exp(-(x / width) ** 2)
        x2 = 0.5 * x * x
        # normal equations for y = a + b x + q x^2/2 (weighted)
        m = lambda u, v: jnp.sum(w * u * v, axis=-1)
        one = jnp.ones_like(x)
        A = jnp.stack([jnp.stack([m(one, one), m(one, x), m(one, x2)], -1),
                       jnp.stack([m(x, one), m(x, x), m(x, x2)], -1),
                       jnp.stack([m(x2, one), m(x2, x), m(x2, x2)], -1)], -2)
        r = jnp.stack([m(one, y), m(x, y), m(x2, y)], -1)
        sol = jnp.linalg.solve(A, r[..., None])[..., 0]
        S.append(sol[..., 1]); Q.append(sol[..., 2])
    return jnp.stack([jnp.stack(S, -1), jnp.stack(Q, -1)], axis=-1)


def layer_slope_nb(T, lo, D):
    """dT/d(-ln p) at mass levels: derivative of the quadratic through each level and its two neighbours
    (second order on uneven layers; one-sided quadratic through the bottom/top three levels at the ends)."""
    c = jnp.log(P0 / lo) + 0.5 * D                                 # layer centres in -ln p

    def d3(x0, x1, x2, y0, y1, y2, x):                              # derivative at x of the quadratic through 3 points
        return (y0 * (2 * x - x1 - x2) / ((x0 - x1) * (x0 - x2)) + y1 * (2 * x - x0 - x2) / ((x1 - x0) * (x1 - x2))
                + y2 * (2 * x - x0 - x1) / ((x2 - x0) * (x2 - x1)))
    mid = d3(c[..., :-2], c[..., 1:-1], c[..., 2:], T[..., :-2], T[..., 1:-1], T[..., 2:], c[..., 1:-1])
    bot = d3(c[..., 0], c[..., 1], c[..., 2], T[..., 0], T[..., 1], T[..., 2], c[..., 0])[..., None]
    top = d3(c[..., -3], c[..., -2], c[..., -1], T[..., -3], T[..., -2], T[..., -1], c[..., -1])[..., None]
    s = jnp.concatenate([bot, mid, top], axis=-1)

    def q3(x0, x1, x2, y0, y1, y2):                                 # second derivative of the same quadratic
        return 2.0 * (y0 / ((x0 - x1) * (x0 - x2)) + y1 / ((x1 - x0) * (x1 - x2)) + y2 / ((x2 - x0) * (x2 - x1)))
    qm = q3(c[..., :-2], c[..., 1:-1], c[..., 2:], T[..., :-2], T[..., 1:-1], T[..., 2:])
    q = jnp.concatenate([qm[..., :1], qm, qm[..., -1:]], axis=-1)
    return jnp.stack([s, q], axis=-1)                               # [..., 0] slope, [..., 1] curvature, in -ln p


def dph_dmu(mu, gr):
    Bw = J(gr, 'Bw'); ew = J(gr, 'eta_w'); pt = gr['pt']
    pe = Bw * mu[..., None] + (ew - Bw) * (P0 - pt) + pt
    lo, hi, blo, bhi = pe[..., :-1], pe[..., 1:], Bw[:-1], Bw[1:]
    L = jnp.log(lo / hi)
    return ((blo - bhi) * L - (lo - hi) * (blo / lo - bhi / hi)) / L ** 2


def J(gr, k):
    return jnp.asarray(gr[k])


# ---------------------------------------------------------------- map factors (step 5, Mercator; WRF form, Skamarock et al. 2019 sec. 2.3)
# Isotropic map factor m (grid distance / earth distance) at mass points 'm' (and 'm_v' at the V points j+1/2; on a
# Mercator grid m depends on y only, so the U points share the mass points' m). Coupled variables as WRF:
# U = M u / m, V = M v / m, W = M w / m, Theta = M theta, Qv = M qv; the vertical mass flux carried by the code
# (omega()) is m Omega = M etadot. Without gr['m'] every expression below is the map-factor-1 code, unchanged.
def MF(gr):
    return gr.get('m') is not None


def m3(gr, k='m'):
    return J(gr, k)[..., None]


def mufull(mup, gr):
    return J(gr, 'mub') + mup


# ---------------------------------------------------------------- diagnostics
def masses(mup, gr):
    """layer masses from the PERTURBATION column mass mu'."""
    mu = mufull(mup, gr)
    c1, c2, c1w, c2w = J(gr, 'c1'), J(gr, 'c2'), J(gr, 'c1w'), J(gr, 'c2w')
    M = c1 * mu[..., None] + c2
    Mu = c1 * avx(mu)[..., None] + c2
    Mv = c1 * avy(mu)[..., None] + c2
    Mw = c1w * mu[..., None] + c2w
    return M, Mu, Mv, Mw


def diag(s, gr):
    mu, phi = s['mu'], s['phi']
    M, Mu, Mv, Mw = masses(mu, gr)
    al = ((phi[..., 1:] - phi[..., :-1]) + J(gr, 'dphib')) / (M * J(gr, 'dn'))
    th = s['Th'] / M
    qv = s['Qv'] / M if 'Qv' in s else None                        # water vapour mixing ratio (kg per kg dry air), step 4
    thm = th if qv is None else th * (1.0 + RV_RD * qv)            # WRF moist theta in the equation of state (Skamarock et al. 2019 eq. 2.13)
    # p'/pbar from the equation of state written in ratios to the base state, so single precision keeps p' accurate:
    # ln(p/pb) = gamma [ln(theta/thb) - ln(alpha/ab)],  alpha/ab = (1 + dphi'/dphib) / (1 + c1 mu'/Mb)
    p = P0 * (RD * thm / (P0 * al)) ** GAM
    pp = p - J(gr, 'pb')
    lpp = jnp.log(p / J(gr, 'pb'))
    out = dict(M=M, Mu=Mu, Mv=Mv, Mw=Mw, al=al, th=th, p=p, pp=pp, lpp=lpp, alp=al - J(gr, 'ab'),
               u=s['U'] / Mu, v=s['V'] / Mv, w=s['W'] / Mw)
    if MF(gr):                                                     # physical winds (U = M u / m)
        out.update(u=out['u'] * m3(gr), v=out['v'] * m3(gr, 'm_v'), w=out['w'] * m3(gr))
    if qv is not None:
        out['qv'] = qv
    return out


def t_eff(d):
    """temperature in the pressure-gradient terms: alpha p / R with the FULL specific volume alpha = alpha_d / (1 + q)
    (WRF: alpha = alpha_d / (1 + qv + qc + ...); only vapour is carried by the dynamics, clouds stay in the physics)."""
    Tm = d['p'] * d['al'] / RD
    return Tm if 'qv' not in d else Tm / (1.0 + d['qv'])


def hydro_dev(pp, mu, gr):
    """d(p - p_h)/deta at w levels 1..nz (p = p_h = pt at the lid): zero exactly for a hydrostatic state."""
    # (in single precision p and p_h carry the same rounding, which cancels here in a hydrostatic state; forming
    #  p_h - pb from perturbations separately was tried and was worse: 9 Dec development notes)
    q = pp - (ph_m(mufull(mu, gr), gr, jnp) - J(gr, 'pb'))
    qx = jnp.concatenate([q, jnp.zeros(q.shape[:-1] + (1,))], axis=-1)
    return (qx[..., :-1] - qx[..., 1:]) / J(gr, 'dnw')[1:]


def w_to_m(Hw):
    """w levels 1..nz -> mass levels 0..nz-1 (ground level takes level 1)."""
    return jnp.concatenate([Hw[..., :1], 0.5 * (Hw[..., :-1] + Hw[..., 1:])], axis=-1)


def omega(U, V, gr):
    dn = J(gr, 'dn')
    divV = (U - xm(U)) / gr['dx'] + (V - ym(V)) / gr['dy']
    if MF(gr):
        divV = divV * m3(gr) ** 2                                  # m^2 div(U) (map factors)
    dmu = -jnp.sum(divV * dn, axis=-1)
    inc = dn * (J(gr, 'c1') * dmu[..., None] + divV)
    Om = jnp.concatenate([jnp.zeros(U.shape[:-1] + (1,)), jnp.cumsum(inc, axis=-1)], axis=-1)
    Om = Om.at[..., -1].set(0.0)
    return Om, dmu


def to_w(f, gr):
    dn = J(gr, 'dn')
    lo, hi = f[..., :-1], f[..., 1:]
    wl = (dn[1:] * lo + dn[:-1] * hi) / (dn[:-1] + dn[1:])
    return jnp.concatenate([wl, f[..., -1:]], axis=-1)


# ---------------------------------------------------------------- implicit-explicit vertical advection (D4-9)
ZIMP_ALPHA = 0.8


def om_split(Om, Mw, gr):
    """Wicker & Skamarock (2020) adaptive split of the vertical mass flux at w levels: explicit part with Courant
    number <= ZIMP_ALPHA, remainder for the implicit first-order upwind step. Cr = |Omega / Mwb| dt / dnw with the
    BASE-state mass Mwb (not the evolving Mw passed in): the split is then the same function of Omega in every RK stage,
    so explicit + implicit parts add up to exactly the flux that moved the dry mass (D4-9 check 3: using the evolving
    masses broke uniform-qv preservation by 3e-4)."""
    Mwb = J(gr, 'c1w') * J(gr, 'mub')[..., None] + J(gr, 'c2w')
    cr = jnp.abs(Om / Mwb) * gr['zimp_dt'] / J(gr, 'dnw')
    fe = jnp.minimum(1.0, ZIMP_ALPHA / jnp.maximum(cr, 1e-12))
    Oe = Om * fe
    return Oe, Om - Oe


def implicit_upwind(Q, M, Oi, dn, dt):
    """Q (coupled, = M q) at n cells, Oi vertical mass flux at the n+1 cell faces (zero at both ends, > 0 = toward
    LOWER index), dn cell widths: Q_new = Q - dt div(Oi q_new) with first-order upwind, solved exactly (tridiagonal).
    Conservative: the column sum of Q dn is unchanged."""
    lo_f, hi_f = Oi[..., :-1], Oi[..., 1:]                        # face below / above each cell
    c = dt / dn
    diag_ = M + c * (jnp.maximum(lo_f, 0.0) - jnp.minimum(hi_f, 0.0))
    upper = -c * jnp.maximum(hi_f, 0.0)
    lower = c * jnp.minimum(lo_f, 0.0)
    lower = lower.at[..., 0].set(0.0); upper = upper.at[..., -1].set(0.0)
    return M * thomas(lower, diag_, upper, Q)


def zimp_tend(R, s_t, s2, gr, dt):
    """D4-9, last RK stage, BEFORE the acoustic steps (Wicker & Skamarock 2020: the implicit part enters the stage
    tendency, so pressure and geopotential adjust to it in the acoustic loop): for theta, u, v, w predict X = X_t +
    dt R_X, take the implicit upwind step with the remainder flux Omega_i of the stage-start state s2, and add
    (X_implicit - X_pred)/dt to R_X."""
    nz = gr['nz']; dn = J(gr, 'dn'); dnw = J(gr, 'dnw')
    M, Mu, Mv, Mw = masses(s2['mu'], gr)
    def rem(st):
        Om, _ = omega(st['U'], st['V'], gr); _, O = om_split(Om, Mw, gr)
        return O.at[..., 0].set(0.0).at[..., nz].set(0.0)
    Oi = rem(s2)
    # theta: its vertical transport by the state-t flux runs inside the acoustic loop (cdiv_t + perturbation fluxes), so
    # the removed explicit share is that of the state-t flux -> the implicit step must carry exactly that share
    # (D4-9 check: using the stage's flux broke uniform-theta preservation by 0.19 K per step)
    Oi_t = rem(s_t)
    vdiv = lambda O, d: (O[..., 1:] - O[..., :-1]) / d
    R = dict(R)
    # the transported field is the stage's own state s2 (NOT s_t + dt R: R of u, v, w holds the large fast pressure
    # terms that the acoustic loop integrates in sub-steps; a one-jump prediction with them is meaningless)
    zv = gr.get('zimp_vars', ('Th', 'U', 'V', 'W', 'Qv'))
    for k, Mx, Ox in (('Th', M, Oi_t), ('U', Mu, avx(Oi)), ('V', Mv, avy(Oi))):
        if k not in zv: continue
        pred = s2[k]
        # mass AFTER the implicit share has moved (Mx + dt vdiv(O)), so a uniform field stays exactly uniform
        R[k] = R[k] + (implicit_upwind(pred, Mx + dt * vdiv(Ox, dn), Ox, dn, dt) - pred) / dt
    Om_m = 0.5 * (Oi[..., :-1] + Oi[..., 1:])
    z1 = jnp.zeros(Oi.shape[:-1] + (1,))
    Ow = jnp.concatenate([z1, Om_m[..., 1:nz - 1], z1], axis=-1)
    if 'W' not in zv:
        return R
    pred = s2['W'][..., 1:nz]
    Wn = implicit_upwind(pred, Mw[..., 1:nz] + dt * vdiv(Ow, dnw[1:nz]), Ow, dnw[1:nz], dt)
    R['W'] = R['W'].at[..., 1:nz].add((Wn - pred) / dt)
    return R


def zimp_qv(out, flx, gr, dt):
    """D4-9, vapour (transported after the acoustic steps with the stage's mean fluxes): implicit remainder with the
    vertical flux implied by those same fluxes, so explicit + implicit = the flux that moved the dry mass."""
    nz = gr['nz']
    M, _, _, Mw = masses(out['mu'], gr)
    Om, _ = omega(flx[0], flx[1], gr)
    _, Oi = om_split(Om, Mw, gr)
    Oi = Oi.at[..., 0].set(0.0).at[..., nz].set(0.0)
    return dict(out, Qv=implicit_upwind(out['Qv'], M, Oi, J(gr, 'dn'), dt))


# ---------------------------------------------------------------- large-step tendency
def slow_tend(s, gr):
    """advection (slow) tendencies, evaluated at the RK state t*."""
    d = diag(s, gr); mu, U, V, W, Th, phi = s['mu'], s['U'], s['V'], s['W'], s['Th'], s['phi']
    dx, dy, nz = gr['dx'], gr['dy'], gr['nz']; dn = J(gr, 'dn'); dnw = J(gr, 'dnw')
    Om, dmu = omega(U, V, gr)
    Oa = om_split(Om, d['Mw'], gr)[0] if gr.get('zimp') else Om   # D4-9: explicit part of the vertical transport
    zv = gr.get('zimp_vars', ('Th', 'U', 'V', 'W', 'Qv'))
    O_th = Oa if 'Th' in zv else Om; O_u = Oa if 'U' in zv else Om; O_v = Oa if 'V' in zv else Om; O_w = Oa if 'W' in zv else Om
    mf = MF(gr)
    if mf:                                                         # momentum is carried by Omega = (m Omega) / m
        mm = m3(gr); O_u, O_v, O_w = O_u / mm, O_v / mm, O_w / mm; m2 = mm ** 2
    u, v, w, th = d['u'], d['v'], d['w'], d['th']
    sh2 = U.shape[:-1] + (1,); z1 = jnp.zeros(sh2)
    # Theta
    Fx = U * face5(th, U, 0); Fy = V * face5(th, V, 1)
    Fz = jnp.concatenate([z1, O_th[..., 1:nz] * vface3(th, -O_th[..., 1:nz]), z1], axis=-1)
    if mf:
        RTh = -m2 * ((Fx - xm(Fx)) / dx + (Fy - ym(Fy)) / dy) - (Fz[..., :-1] - Fz[..., 1:]) / dn
    else:
        RTh = -(Fx - xm(Fx)) / dx - (Fy - ym(Fy)) / dy - (Fz[..., :-1] - Fz[..., 1:]) / dn
    # U (at i+1/2, j)
    Uc = 0.5 * (U + xm(U)); Fxu = Uc * face5(xm(u), Uc, 0)                   # at cell centres
    Vc_u = 0.5 * (V + xp(V)); Fyu = Vc_u * face5(u, Vc_u, 1)                 # at (i+1/2, j+1/2)
    Omu = avx(O_u)
    Fzu = jnp.concatenate([z1, Omu[..., 1:nz] * vface3(u, -Omu[..., 1:nz]), z1], axis=-1)
    if mf:
        RU = -mm * ((xp(Fxu) - Fxu) / dx + (Fyu - ym(Fyu)) / dy) - (Fzu[..., :-1] - Fzu[..., 1:]) / dn
    else:
        RU = -(xp(Fxu) - Fxu) / dx - (Fyu - ym(Fyu)) / dy - (Fzu[..., :-1] - Fzu[..., 1:]) / dn
    # V (at i, j+1/2)
    Uc_v = 0.5 * (U + yp(U)); Fxv = Uc_v * face5(v, Uc_v, 0)                 # at (i+1/2, j+1/2)
    Vc = 0.5 * (V + ym(V)); Fyv = Vc * face5(ym(v), Vc, 1)                   # at cell centres
    Omv = avy(O_v)
    Fzv = jnp.concatenate([z1, Omv[..., 1:nz] * vface3(v, -Omv[..., 1:nz]), z1], axis=-1)
    if mf:
        RV = -m3(gr, 'm_v') * ((Fxv - xm(Fxv)) / dx + (yp(Fyv) - Fyv) / dy) - (Fzv[..., :-1] - Fzv[..., 1:]) / dn
    else:
        RV = -(Fxv - xm(Fxv)) / dx - (yp(Fyv) - Fyv) / dy - (Fzv[..., :-1] - Fzv[..., 1:]) / dn
    ddx = lambda f: (xp(f) - f) / dx; ddy = lambda f: (yp(f) - f) / dy
    # W (levels 1..nz); w at the ground from the kinematic condition (for advection only)
    hs = J(gr, 'hs')
    w0 = 0.5 * (u[..., 0] * ddx(hs) + xm(u[..., 0] * ddx(hs))) + 0.5 * (v[..., 0] * ddy(hs) + ym(v[..., 0] * ddy(hs)))
    if mf:
        w0 = w0 * J(gr, 'm')                                       # physical slope = m dh/dx
    wf = w.at[..., 0].set(w0)
    Uw = to_w(U, gr); Vw = to_w(V, gr); wi = wf[..., 1:]
    Fxw = Uw * face5(wi, Uw, 0); Fyw = Vw * face5(wi, Vw, 1)
    Omm = 0.5 * (O_w[..., :-1] + O_w[..., 1:])
    Fzw = jnp.concatenate([Omm * vface3(wf, -Omm), z1], axis=-1)
    if mf:
        RWi = -mm * ((Fxw - xm(Fxw)) / dx + (Fyw - ym(Fyw)) / dy) - (Fzw[..., :-1] - Fzw[..., 1:]) / dnw[1:]
    else:
        RWi = -(Fxw - xm(Fxw)) / dx - (Fyw - ym(Fyw)) / dy - (Fzw[..., :-1] - Fzw[..., 1:]) / dnw[1:]
    # phi (advective form, levels 1..nz)
    phii = phi[..., 1:]; phbi = J(gr, 'phib')[..., 1:]
    Uwc = 0.5 * (Uw + xm(Uw)); Vwc = 0.5 * (Vw + ym(Vw))
    D5 = lambda q, vel, ax, sh: face5(q, vel, ax) - face5(sh(q), vel, ax)
    dphidx = (D5(phii, Uwc, 0, xm) + D5(phbi, Uwc, 0, xm)) / dx
    dphidy = (D5(phii, Vwc, 1, ym) + D5(phbi, Vwc, 1, ym)) / dy
    etw = J(gr, 'eta_w')
    dphideta = jnp.concatenate([(phi[..., :-2] - phi[..., 2:]) / (etw[:-2] - etw[2:]),
                                ((phi[..., -2] - phi[..., -1]) / (etw[-2] - etw[-1]))[..., None]], axis=-1) + J(gr, 'dphib_eta')
    Mw1 = d['Mw'][..., 1:]
    if mf:                                                         # dphi/dt = -(m^2 (U.grad phi) + (m Omega) dphi/deta) / M
        Rphi = -(m2 * (Uwc * dphidx + Vwc * dphidy) + Om[..., 1:] * dphideta) / Mw1
    else:
        Rphi = -(Uwc * dphidx + Vwc * dphidy + Om[..., 1:] * dphideta) / Mw1
    if gr.get('f') is not None:                                    # Coriolis (f-plane or f(y)); map factor 1, no cos(lat) w terms
        f = J(gr, 'f')
        Vu = 0.25 * (V + xp(V) + ym(V) + xp(ym(V)))                    # V at the U point (i+1/2, j)
        Uv = 0.25 * (U + xm(U) + yp(U) + xm(yp(U)))                    # U at the V point (i, j+1/2)
        if mf and gr.get('curv', True):                            # + Mercator curvature: f + u tan(lat)/a = f + u dm/dy
            fu = avx(f)[..., None] + u * m3(gr, 'tanA'); fv = avy(f)[..., None] + 0.25 * (u + xm(u) + yp(u) + xm(yp(u))) * m3(gr, 'tanA_v')
            RU = RU + fu * Vu
            RV = RV - fv * Uv
        else:
            RU = RU + avx(f)[..., None] * Vu
            RV = RV - avy(f)[..., None] * Uv
    return dict(mu=dmu, U=RU, V=RV, W=jnp.concatenate([z1, RWi], -1), Th=RTh, phi=jnp.concatenate([z1, Rphi], -1))


def fast_tend(s, gr):
    """acoustic (fast) tendencies - pressure gradient, buoyancy, g W/M - evaluated at the stage-start state t only, so
    they are computed ONCE per large step (memory and time: R2a-real out-of-memory, 11 Dec)."""
    d = diag(s, gr); mu, W, phi = s['mu'], s['W'], s['phi']
    dx, dy, nz = gr['dx'], gr['dy'], gr['nz']
    z1 = jnp.zeros(W.shape[:-1] + (1,))
    # pressure gradient (fast), WRF perturbation form with the hybrid mass
    Hw = hydro_dev(d['pp'], mu, gr)
    if 'qv' in d:                                                  # water loading: (1/(1+q)) dp/deta - mu_d (WRF eq. 2.11-2.12)
        qw = to_w(d['qv'], gr); Hw = (Hw - qw * d['Mw'][..., 1:]) / (1.0 + qw)
    Hm = w_to_m(Hw)
    # phi at mass levels interpolated linearly in ln p_h inside the layer, and the pressure term as R T d(ln p): both
    # exact for an isothermal hydrostatic layer, so a horizontally uniform isothermal atmosphere has zero PGF along any
    # coordinate surface (Simmons & Burridge 1981 idea); the base state's own discrete PGF is subtracted (WRF practice).
    Tm = t_eff(d)
    mf = mufull(mu, gr)
    phipm = phi_mass_p(phi, mf, gr, s['sl'])                       # phi_m - phibm, from perturbations only
    lpp = d['lpp']                                                 # ln p - ln pbar
    ddx = lambda f: (xp(f) - f) / dx; ddy = lambda f: (yp(f) - f) / dy
    dlx = (xp(lpp) - lpp) + J(gr, 'dlpb_x'); dly = (yp(lpp) - lpp) + J(gr, 'dlpb_y')
    # R int T d(ln p) between the two columns: trapezoid + end-slope (Euler-Maclaurin) term, exact for cubic T(ln p)
    pe_ = J(gr, 'Bw') * mf[..., None] + (J(gr, 'eta_w') - J(gr, 'Bw')) * (P0 - gr['pt']) + gr['pt']
    Dl = jnp.log(pe_[..., :-1] / pe_[..., 1:])
    sl, sq = s['sl'][..., 0], s['sl'][..., 1]
    um_ = jnp.log(pe_[..., :-1] * Dl / (pe_[..., :-1] - pe_[..., 1:]))                  # level above lower edge (-ln p)
    h_ = um_ - 0.5 * Dl
    Tp = Tm - sq * Dl ** 2 / 24.0 + sl * h_ + 0.5 * sq * h_ ** 2                         # T at the level, not layer mean
    Tl = -(sl + sq * h_)                                                                # dT/d(ln p) at the level
    # minus the base state's own discrete PGF (R TB dln pbar + d phibm), written so only small terms are differenced
    pint_x = RD * (avx(Tp) * (xp(lpp) - lpp) + (avx(Tp) - TB) * J(gr, 'dlpb_x') + dlx ** 2 / 12.0 * (Tl - xp(Tl)))
    pint_y = RD * (avy(Tp) * (yp(lpp) - lpp) + (avy(Tp) - TB) * J(gr, 'dlpb_y') + dly ** 2 / 12.0 * (Tl - yp(Tl)))
    dphim_x = ddx(phipm) + J(gr, 'dphibm_x') / dx; dphim_y = ddy(phipm) + J(gr, 'dphibm_y') / dy
    FU = -(d['Mu'] * (ddx(phipm) + pint_x / dx) + dphim_x * avx(Hm))
    FV = -(d['Mv'] * (ddy(phipm) + pint_y / dy) + dphim_y * avy(Hm))
    FWi = G * Hw
    Fphi = G * W[..., 1:] / d['Mw'][..., 1:]
    if MF(gr):                                                     # W = M w / m: dW/dt fast terms / m, dphi/dt = g w = m g W / M
        FWi = FWi / m3(gr); Fphi = Fphi * m3(gr)
    return dict(U=FU, V=FV, W=jnp.concatenate([z1, FWi], -1), phi=jnp.concatenate([z1, Fphi], -1))


def tendency(s, gr):
    return slow_tend(s, gr), fast_tend(s, gr)


def cdiv(U, V, th_t, gr, mu=None):
    dn = J(gr, 'dn'); Om, _ = omega(U, V, gr)
    if gr.get('zimp') and mu is not None and 'Th' in gr.get('zimp_vars', ('Th',)):   # D4-9: only the explicit part
        Om = om_split(Om, masses(mu, gr)[3], gr)[0]
    Fx = U * avx(th_t); Fy = V * avy(th_t)
    z1 = jnp.zeros(U.shape[:-1] + (1,))
    Fz = Om * jnp.concatenate([z1, to_w(th_t, gr)[..., :-1], z1], axis=-1)
    if MF(gr):
        return -m3(gr) ** 2 * ((Fx - xm(Fx)) / gr['dx'] + (Fy - ym(Fy)) / gr['dy']) - (Fz[..., :-1] - Fz[..., 1:]) / dn
    return -(Fx - xm(Fx)) / gr['dx'] - (Fy - ym(Fy)) / gr['dy'] - (Fz[..., :-1] - Fz[..., 1:]) / dn


def smag_tend(s, gr):
    """D4-5a: 2-D Smagorinsky horizontal diffusion as WRF km_opt 4 (Skamarock et al. 2019 sec. 4.2), on coordinate
    surfaces, from the state at t: Km = (cs dx)^2 sqrt((du/dx - dv/dy)^2 + (du/dy + dv/dx)^2), Kh = 3 Km (Pr 1/3),
    both capped at 0.1 dx^2/dt. Coupled tendencies M div(K grad phi) for u, v, w (Km) and theta, qv (Kh)."""
    d = diag(s, gr); dx, dy = gr['dx'], gr['dy']; cs = gr['smag']; dt = gr['smag_dt']
    u, v = d['u'], d['v']
    um = 0.5 * (u + xm(u)); vm = 0.5 * (v + ym(v))
    dudx = (u - xm(u)) / dx; dvdy = (v - ym(v)) / dy
    dudy = (yp(um) - ym(um)) / (2 * dy); dvdx = (xp(vm) - xm(vm)) / (2 * dx)
    cap = 0.1 * dx * dy / dt
    if MF(gr):                                                     # physical spacing dx / m (map factors)
        mm = m3(gr); dudx, dvdy, dudy, dvdx = dudx * mm, dvdy * mm, dudy * mm, dvdx * mm; cap = cap / mm ** 2
        Km = jnp.minimum((cs * dx / mm) ** 2 * jnp.sqrt((dudx - dvdy) ** 2 + (dudy + dvdx) ** 2), cap)
    else:
        Km = jnp.minimum((cs * dx) ** 2 * jnp.sqrt((dudx - dvdy) ** 2 + (dudy + dvdx) ** 2), cap)
    Kh = jnp.minimum(3.0 * Km, cap)
    Mm = d['M']
    def div_kgrad(f, K):                                           # flux form with the layer mass INSIDE the flux: exactly conservative
        Fx = avx(K) * avx(Mm) * (xp(f) - f) / dx; Fy = avy(K) * avy(Mm) * (yp(f) - f) / dy   # (14 Dec, D4-8: mass outside leaked 1e-9)
        return (Fx - xm(Fx)) / dx + (Fy - ym(Fy)) / dy
    lap = lambda f: (xp(f) - 2 * f + xm(f)) / dx ** 2 + (yp(f) - 2 * f + ym(f)) / dy ** 2
    out = dict(U=d['Mu'] * avx(Km) * lap(u), V=d['Mv'] * avy(Km) * lap(v), Th=div_kgrad(d['th'], Kh))
    Kw = to_w(Km, gr); w = d['w'][..., 1:]
    z1 = jnp.zeros(w.shape[:-1] + (1,))
    out['W'] = jnp.concatenate([z1, d['Mw'][..., 1:] * Kw * lap(w)], -1)
    if 'qv' in d:
        out['Qv'] = div_kgrad(d['qv'], Kh)
    if gr.get('xtr_open'):                                         # R5_XTRBC: the cloud/rain tracers get the vapour's mixing, none across the wrap
        cx = jnp.asarray(np.arange(gr['nx']) < gr['nx'] - 1)[:, None, None]; cy = jnp.asarray(np.arange(gr['ny']) < gr['ny'] - 1)[None, :, None]
        for k in gr.get('xtr', ()):
            if k in s:
                f = s[k] / Mm; Fx = cx * avx(Kh) * avx(Mm) * (xp(f) - f) / dx; Fy = cy * avy(Kh) * avy(Mm) * (yp(f) - f) / dy
                out[k] = ((Fx - xm(Fx)) / dx + (Fy - ym(Fy)) / dy) * (m3(gr) ** 2 if MF(gr) else 1.0)
    if MF(gr):                                                     # m^2 (physical divergence); U, V, W carry a further 1/m
        mm = m3(gr); out['Th'] = out['Th'] * mm ** 2; out['U'] = out['U'] * mm; out['V'] = out['V'] * m3(gr, 'm_v')
        out['W'] = out['W'] * mm
        if 'Qv' in out: out['Qv'] = out['Qv'] * mm ** 2
    return out


def wdamp_tend(s, gr):
    """D4-5b: WRF w damping (w_damping = 1): where the vertical Courant number Cr = |Omega/Mw| dt/dnw exceeds 1,
    rw_tend -= sign(w) * 0.3 m/s2 * (Cr - 1) * Mw (Skamarock et al. 2019)."""
    d = diag(s, gr); dt = gr['wdamp_dt']; nz = gr['nz']
    Om, _ = omega(s['U'], s['V'], gr)
    Mw = d['Mw']; cr = jnp.abs(Om / Mw) * dt / J(gr, 'dnw')
    t = -jnp.sign(d['w']) * 0.3 * jnp.maximum(cr - 1.0, 0.0) * Mw
    if MF(gr):
        t = t / m3(gr)
    return t.at[..., 0].set(0.0).at[..., nz].set(0.0)


def pre_t(s_t, gr):
    """everything stage_R needs from the stage-start state t (the same for all three RK stages)."""
    th_t = s_t['Th'] / masses(s_t['mu'], gr)[0]
    Omt, Rmu = omega(s_t['U'], s_t['V'], gr)
    out = dict(fast=fast_tend(s_t, gr), th_t=th_t, Rmu=Rmu, cdiv_t=cdiv(s_t['U'], s_t['V'], th_t, gr, s_t['mu']),
               alw=to_w(diag(s_t, gr)['al'], gr), Omt=Omt[..., 1:])
    if gr.get('smag'):
        out['diff'] = smag_tend(s_t, gr)
    if gr.get('wdamp'):
        out['wdamp'] = wdamp_tend(s_t, gr)
    return out


def stage_R(s_star, s_t, gr, pre=None):
    """as r2d.stage_R: slow terms at t*, acoustic terms at t (see r2d for the reasoning)."""
    pre = pre_t(s_t, gr) if pre is None else pre
    slow = slow_tend(s_star, gr); fast = pre['fast']; th_t = pre['th_t']; Rmu = pre['Rmu']
    RTh = slow['Th'] - cdiv(s_star['U'], s_star['V'], th_t, gr, s_star['mu']) + pre['cdiv_t']
    alw = pre['alw']
    Oms = omega(s_star['U'], s_star['V'], gr)[0][..., 1:]; Omt = pre['Omt']
    z1 = jnp.zeros(alw.shape[:-1] + (1,))
    Rphi = slow['phi'] + jnp.concatenate([z1, (Omt - Oms) * alw], axis=-1)
    R = dict(mu=Rmu, Th=RTh, U=slow['U'] + fast['U'], V=slow['V'] + fast['V'], W=slow['W'] + fast['W'],
             phi=Rphi + fast['phi'])
    if 'diff' in pre:                                              # D4-5a Smagorinsky diffusion (from state t)
        for k in ('U', 'V', 'W', 'Th'):
            R[k] = R[k] + pre['diff'][k]
    if 'wdamp' in pre:                                             # D4-5b w damping (from state t)
        R['W'] = R['W'] + pre['wdamp']
    if 'phys' in s_star:                                           # MEGAM column physics, held between physics calls (step 4)
        for k in ('Th', 'U', 'V'):
            R[k] = R[k] + s_star['phys'][k]
    rl = gr.get('relax')
    if rl is not None:                                             # lateral relaxation (Schar test only)
        r = jnp.asarray(rl['r'])[..., None]; ru = avx(jnp.asarray(rl['r']))[..., None]
        M, Mu, Mv, _ = masses(s_star['mu'], gr)
        R['U'] = R['U'] - ru * (s_star['U'] - Mu * rl['u0'])
        R['V'] = R['V'] - avy(jnp.asarray(rl['r']))[..., None] * (s_star['V'] - Mv * rl['v0'])
        R['Th'] = R['Th'] - r * (s_star['Th'] - M * jnp.asarray(rl['th0']))
        R['W'] = R['W'] - r * s_star['W']
    lb = gr.get('lbc')
    if lb is not None and 'B0' in s_star:                          # lateral boundaries from a driving model (step 3)
        tb = s_star['tb']
        for k, F1, F2 in (('mu', lb['F1m'][..., 0], lb['F2m'][..., 0]), ('U', lb['F1u'], lb['F2u']), ('V', lb['F1v'], lb['F2v']),
                          ('W', lb['F1m'], lb['F2m']), ('Th', lb['F1m'], lb['F2m']), ('phi', lb['F1m'], lb['F2m'])):
            D = s_star['B0'][k] + tb * (s_star['B1'][k] - s_star['B0'][k]) - s_star[k]
            lap = xp(D) + xm(D) + yp(D) + ym(D) - 4.0 * D
            R[k] = R[k] + F1 * D - F2 * lap
    return R


def set_lbc(gr, dt, nspec=1, nrelax=4):
    """Davies (1976) relaxation zone as in WRF (Skamarock et al. 2019, sec. 6.2): the outer `nspec` points are tied to
    the driving model (F1 = 1/(2 dt)), the next `nrelax` points relaxed with F1 = (nspec + nrelax - n)/(nrelax - 1) /
    (10 dt) and a smoothing term F2 = (same ramp)/(50 dt) on the 5-point Laplacian of (driver - model). The core stays
    periodic in its operators; whatever crosses an edge lands in the other side's zone and is replaced by the driver."""
    nx, ny, nz = gr['nx'], gr['ny'], gr['nz']
    def ramp(nd):
        F1 = np.where(nd < nspec, 0.5 / dt, np.where(nd < nspec + nrelax, (nspec + nrelax - nd) / (nrelax - 1) / (10 * dt), 0.0))
        F2 = np.where((nd >= nspec) & (nd < nspec + nrelax), (nspec + nrelax - nd) / (nrelax - 1) / (50 * dt), 0.0)
        return F1, F2
    i = np.arange(nx); j = np.arange(ny)
    dxm = np.minimum(i, nx - 1 - i); dym = np.minimum(j, ny - 1 - j)
    dxu = np.minimum(i + 0.5, nx - 1.5 - i).clip(0)                # U at i+1/2 (the wrap face counts as the edge)
    dyv = np.minimum(j + 0.5, ny - 1.5 - j).clip(0)
    nd_m = np.minimum(dxm[:, None], dym[None, :]).astype(float)
    nd_u = np.minimum(np.floor(dxu)[:, None], dym[None, :]).astype(float)
    nd_v = np.minimum(dxm[:, None], np.floor(dyv)[None, :]).astype(float)
    L = {}
    for nm, nd in (('m', nd_m), ('u', nd_u), ('v', nd_v)):
        F1, F2 = ramp(nd); L['F1' + nm] = jnp.asarray(F1)[..., None]; L['F2' + nm] = jnp.asarray(F2)[..., None]
    gr['lbc'] = L
    return gr


# ---------------------------------------------------------------- acoustic sub-steps
def acoustic_setup(st, gr):
    """state-t pieces of the acoustic system (identical for the three RK stages): computed once per large step."""
    dx, dy = gr['dx'], gr['dy']; dn = J(gr, 'dn'); dnw = J(gr, 'dnw')
    dq = dph_dmu(mufull(st['mu'], gr), gr); dqx = jnp.concatenate([dq, jnp.zeros(dq.shape[:-1] + (1,))], axis=-1)
    kw = (dqx[..., :-1] - dqx[..., 1:]) / dnw[1:]                  # d/dmu of d p_h/deta at w levels 1..nz (at t)
    d = diag(st, gr); Th = st['Th']
    al, p = d['al'], d['p']; gp = GAM * p
    A = gp / Th
    B = gp / (d['M'] * al * dn)
    Mu, Mv, Mw1 = d['Mu'], d['Mv'], d['Mw'][..., 1:]
    al_u, al_v = avx(al), avy(al)
    thx, thy = avx(d['th']), avy(d['th'])
    sh2 = Th.shape[:-1] + (1,); z1 = jnp.zeros(sh2)
    thw = jnp.concatenate([to_w(d['th'], gr)[..., :-1], z1], axis=-1)
    alw = to_w(al, gr)
    phim_t = 0.5 * (st['phi'][..., :-1] + st['phi'][..., 1:])
    dphx = (xp(phim_t) - phim_t + J(gr, 'dphiba_x')) / dx; dphy = (yp(phim_t) - phim_t + J(gr, 'dphiba_y')) / dy
    return dict(kw=kw, A=A, B=B, Mu=Mu, Mv=Mv, Mw1=Mw1, al_u=al_u, al_v=al_v, thx=thx, thy=thy, thw=thw, alw=alw,
                dphx=dphx, dphy=dphy)


def acoustic(st, R, gr, dtau, nsteps, beta=BETA, smdiv=0.1, P=None, avg=False):
    dx, dy = gr['dx'], gr['dy']; dn = J(gr, 'dn'); dnw = J(gr, 'dnw'); c1 = J(gr, 'c1')
    P = acoustic_setup(st, gr) if P is None else P
    kw, A, B, Mu, Mv, Mw1 = P['kw'], P['A'], P['B'], P['Mu'], P['Mv'], P['Mw1']
    al_u, al_v, thx, thy, thw, alw, dphx, dphy = (P[k] for k in ('al_u', 'al_v', 'thx', 'thy', 'thw', 'alw', 'dphx', 'dphy'))
    Th = st['Th']
    sh2 = Th.shape[:-1] + (1,); z1 = jnp.zeros(sh2)
    a_, b_ = 0.5 * (1 + beta), 0.5 * (1 - beta)
    c = dtau * G * a_ / Mw1                                        # phi''_new = phi* + c W''_new  (levels 1..nz)
    k_ = dtau * G * a_ / dnw[1:]
    mf = MF(gr)
    mm = m3(gr) if mf else 1.0                                     # map factors: g W terms x m in phi, g terms / m in W
    if mf:
        c = c * mm; k_ = k_ / mm; m2 = mm ** 2
    Bx = jnp.concatenate([B, z1], axis=-1)                         # B_0..B_nz (B_nz = 0 above the lid)
    cm = jnp.concatenate([z1, c[..., :-1]], axis=-1)               # c_{k-1}
    cp = jnp.concatenate([c[..., 1:], z1], axis=-1)                # c_{k+1}
    lower = -k_ * Bx[..., :-1] * cm; upper = -k_ * Bx[..., 1:] * cp
    diagc = 1.0 + k_ * c * (Bx[..., :-1] + Bx[..., 1:])
    lower = lower.at[..., 0].set(0.0); upper = upper.at[..., -1].set(0.0)
    rd = gr.get('rd'); rd = jnp.zeros_like(c) if rd is None else jnp.asarray(rd)
    Wt = st['W'][..., 1:]

    def pres(Thpp, phpp):
        return A * Thpp - B * (phpp[..., 1:] - phpp[..., :-1])

    def step(_, X):
        Upp, Vpp, mupp, Thpp, Wpp, phpp, pprev = X
        pnow = pres(Thpp, phpp)
        pd = pnow + smdiv * (pnow - pprev)
        phm = 0.5 * (phpp[..., :-1] + phpp[..., 1:])
        pdx_ = jnp.concatenate([pd, z1], axis=-1)
        Hm = w_to_m((pdx_[..., :-1] - pdx_[..., 1:]) / dnw[1:] - kw * mupp[..., None])
        Upp = Upp + dtau * (R['U'] - Mu * (al_u * (xp(pd) - pd) / dx + (xp(phm) - phm) / dx) - dphx * avx(Hm))
        Vpp = Vpp + dtau * (R['V'] - Mv * (al_v * (yp(pd) - pd) / dy + (yp(phm) - phm) / dy) - dphy * avy(Hm))
        if gr.get('seam_wall'):                                    # R5 ST-2 test (16 Dec): no mass flux through the wrap faces
            Upp = Upp.at[-1].set(-st['U'][-1]); Vpp = Vpp.at[:, -1].set(-st['V'][:, -1])
        divV = (Upp - xm(Upp)) / dx + (Vpp - ym(Vpp)) / dy
        if mf:
            divV = divV * m2
        dmu = -jnp.sum(divV * dn, axis=-1)
        mupp = mupp + dtau * (R['mu'] + dmu)
        Om = jnp.concatenate([z1, jnp.cumsum(dn * (c1 * dmu[..., None] + divV), axis=-1)], axis=-1)
        Om = Om.at[..., -1].set(0.0)
        Fx = Upp * thx; Fy = Vpp * thy
        Fz = Om * jnp.concatenate([z1, thw], axis=-1)
        if mf:
            Thpp = Thpp + dtau * (R['Th'] - m2 * ((Fx - xm(Fx)) / dx + (Fy - ym(Fy)) / dy) - (Fz[..., :-1] - Fz[..., 1:]) / dn)
        else:
            Thpp = Thpp + dtau * (R['Th'] - (Fx - xm(Fx)) / dx - (Fy - ym(Fy)) / dy - (Fz[..., :-1] - Fz[..., 1:]) / dn)
        Wold = Wpp[..., 1:]
        if mf:
            phstar = phpp[..., 1:] + dtau * (R['phi'][..., 1:] + Om[..., 1:] * alw + (G * mm / Mw1) * b_ * Wold)
        else:
            phstar = phpp[..., 1:] + dtau * (R['phi'][..., 1:] + Om[..., 1:] * alw + (G / Mw1) * b_ * Wold)
        phsf = jnp.concatenate([z1, phstar], axis=-1)
        dphs = phsf[..., 1:] - phsf[..., :-1]; dpho = phpp[..., 1:] - phpp[..., :-1]
        P0k = A * Thpp - B * (a_ * dphs + b_ * dpho)
        P0x = jnp.concatenate([P0k, z1], axis=-1)
        if mf:
            rhs = Wold + dtau * (R['W'][..., 1:] - G * kw * mupp[..., None] / mm) + dtau * G * (P0x[..., :-1] - P0x[..., 1:]) / dnw[1:] / mm
        else:
            rhs = Wold + dtau * (R['W'][..., 1:] - G * kw * mupp[..., None]) + dtau * G * (P0x[..., :-1] - P0x[..., 1:]) / dnw[1:]
        Wn = thomas(lower, diagc, upper, rhs)
        Wn = (Wn - dtau * rd * Wt) / (1.0 + dtau * rd)            # implicit Rayleigh damping of the total w
        phn = phstar + c * Wn
        return (Upp, Vpp, mupp, Thpp, jnp.concatenate([z1, Wn], -1), jnp.concatenate([z1, phn], -1), pnow)

    z = jnp.zeros_like
    X0 = (z(st['U']), z(st['V']), z(st['mu']), z(Th), z(st['W']), z(st['phi']), z(Th))
    if avg:                                                        # also the mean of the acoustic U'', V'' (scalar transport, step 4)
        def step2(i, XS):
            X, sU, sV = XS; X = step(i, X); return (X, sU + X[0], sV + X[1])
        X, sU, sV = jax.lax.fori_loop(0, nsteps, step2, (X0, z(st['U']), z(st['V'])))
        Upp, Vpp, mupp, Thpp, Wpp, phpp, _ = X
    else:
        Upp, Vpp, mupp, Thpp, Wpp, phpp, _ = jax.lax.fori_loop(0, nsteps, step, X0)
    out = {k: v for k, v in st.items() if k not in ('U', 'V', 'mu', 'Th', 'W', 'phi')}   # sl, B0, B1, tb ...
    out.update(U=st['U'] + Upp, V=st['V'] + Vpp, mu=st['mu'] + mupp, Th=Th + Thpp, W=st['W'] + Wpp, phi=st['phi'] + phpp)
    if avg:
        return out, (st['U'] + sU / nsteps, st['V'] + sV / nsteps)
    return out


def q_fluxes(q, Ua, Va, gr, Mw=None):
    """flux-form transport of a mixing ratio q (per dry mass) by the mass fluxes Ua, Va (and the Omega they imply):
    face values as theta (5th order horizontal, 3rd order vertical). Returns the three face fluxes."""
    nz = gr['nz']; Om, _ = omega(Ua, Va, gr); z1 = jnp.zeros(Ua.shape[:-1] + (1,))
    if gr.get('zimp') and Mw is not None and 'Qv' in gr.get('zimp_vars', ('Qv',)):
        Om = om_split(Om, Mw, gr)[0]
    Fx = Ua * face5(q, Ua, 0); Fy = Va * face5(q, Va, 1)
    Fz = jnp.concatenate([z1, Om[..., 1:nz] * vface3(q, -Om[..., 1:nz]), z1], axis=-1)
    return Fx, Fy, Fz


def flux_div(Fx, Fy, Fz, gr):
    if MF(gr):
        return -m3(gr) ** 2 * ((Fx - xm(Fx)) / gr['dx'] + (Fy - ym(Fy)) / gr['dy']) - (Fz[..., :-1] - Fz[..., 1:]) / J(gr, 'dn')
    return -(Fx - xm(Fx)) / gr['dx'] - (Fy - ym(Fy)) / gr['dy'] - (Fz[..., :-1] - Fz[..., 1:]) / J(gr, 'dn')


def pd_limit(Fx, Fy, Fz, avail, dt, gr):
    """positive-definite flux renormalisation (Skamarock 2006 MWR; WRF pd_moist, applied on the last RK stage): each
    cell's OUTGOING fluxes are scaled so it cannot export more than it holds; every face takes its donor cell's factor,
    so the total stays exactly conserved."""
    dx, dy, dn = gr['dx'], gr['dy'], J(gr, 'dn')
    hor = (jnp.maximum(Fx, 0) + jnp.maximum(-xm(Fx), 0)) / dx + (jnp.maximum(Fy, 0) + jnp.maximum(-ym(Fy), 0)) / dy
    if MF(gr):
        hor = hor * m3(gr) ** 2
    out = dt * (hor + (jnp.maximum(Fz[..., :-1], 0) + jnp.maximum(-Fz[..., 1:], 0)) / dn)
    r = jnp.clip(jnp.maximum(avail, 0.0) / jnp.maximum(out, 1e-30), 0.0, 1.0)
    Fx = Fx * jnp.where(Fx > 0, r, xp(r)); Fy = Fy * jnp.where(Fy > 0, r, yp(r))
    z1 = jnp.ones(r.shape[:-1] + (1,))
    rlo = jnp.concatenate([z1, r], -1); rhi = jnp.concatenate([r, z1], -1)      # cells below / above each w level
    Fz = Fz * jnp.where(Fz > 0, rhi, rlo)                                       # Fz > 0: downward, donor is the cell above
    return Fx, Fy, Fz


def qv_update(s_t, s_star, s_new, flx, dt_stage, gr, last, extra=0.0):
    """Qv after one RK stage: Qv_t + dt (transport of qv(t*) by the stage's mean mass fluxes + physics + boundaries).
    Using the acoustic-mean fluxes makes the transport consistent with the dry-mass change (uniform qv stays uniform)."""
    M_star, _, _, Mw_star = masses(s_star['mu'], gr)
    Fx, Fy, Fz = q_fluxes(s_star['Qv'] / M_star, flx[0], flx[1], gr, Mw_star)
    src = (s_star['phys']['Qv'] if 'phys' in s_star else 0.0) + extra
    lb = gr.get('lbc')
    if lb is not None and 'B0' in s_star and 'Qv' in s_star['B0']:
        D = s_star['B0']['Qv'] + s_star['tb'] * (s_star['B1']['Qv'] - s_star['B0']['Qv']) - s_star['Qv']
        src = src + lb['F1m'] * D - lb['F2m'] * (xp(D) + xm(D) + yp(D) + ym(D) - 4.0 * D)
    if last:
        Fx, Fy, Fz = pd_limit(Fx, Fy, Fz, s_t['Qv'] + dt_stage * src, dt_stage, gr)
    return dict(s_new, Qv=s_t['Qv'] + dt_stage * (flux_div(Fx, Fy, Fz, gr) + src))


def open_edges(q, Fx, Fy, Fz, Ua, Va, gr, w=3):
    """R5_XTRBC (22 Dec): the core is periodic and the driver has no cloud or rain, so these tracers left one edge and came back
    in at the opposite one. As WRF-ARW sec. 6.4 (flow-dependent: zero on inflow, free outflow): returns x, y fluxes that are first-order
    upwind within w faces of an edge (no stencil across the wrap) and the wrap faces as separate one-way outflows."""
    nx, ny = gr['nx'], gr['ny']; i, j = np.arange(nx), np.arange(ny)                             # face i lies between cells i and i+1
    ex = jnp.asarray((i < w) | (i >= nx - 1 - w))[:, None, None]; ey = jnp.asarray((j < w) | (j >= ny - 1 - w))[None, :, None]
    q = jnp.maximum(q, 0.0)
    Fx = jnp.where(ex, jnp.maximum(Ua, 0) * q + jnp.minimum(Ua, 0) * xp(q), Fx); Fy = jnp.where(ey, jnp.maximum(Va, 0) * q + jnp.minimum(Va, 0) * yp(q), Fy)
    return Fx, Fy


def open_div(Fx, Fy, Fz, gr):
    """flux divergence with the wrap faces one-way: the donor loses the flux, the cell across the wrap receives nothing."""
    d = flux_div(Fx, Fy, Fz, gr); m2 = m3(gr) ** 2 if MF(gr) else jnp.ones((gr['nx'], gr['ny'], 1))
    d = d.at[0].add(-m2[0] * jnp.maximum(Fx[-1], 0.0) / gr['dx']).at[-1].add(m2[-1] * jnp.minimum(Fx[-1], 0.0) / gr['dx'])
    return d.at[:, 0].add(-m2[:, 0] * jnp.maximum(Fy[:, -1], 0.0) / gr['dy']).at[:, -1].add(m2[:, -1] * jnp.minimum(Fy[:, -1], 0.0) / gr['dy'])


def tr_update(key, s_t, s_star, s_new, flx, dt_stage, gr, last, src=0.0):
    """SA-5 (16 Dec): an extra physics-owned tracer (cloud water Qc, cloud fraction Qa; coupled = M x mixing ratio)
    transported exactly like Qv (same fluxes, same positive-definite limiter); no physics source inside the step
    (the physics sets the tracer at each physics call) and no boundary relaxation (the driving model has no cloud)."""
    M_star, _, _, Mw_star = masses(s_star['mu'], gr)
    Fx, Fy, Fz = q_fluxes(s_star[key] / M_star, flx[0], flx[1], gr, Mw_star)
    if gr.get('xtr_open'):
        Fx, Fy = open_edges(s_star[key] / M_star, Fx, Fy, Fz, flx[0], flx[1], gr)
        if last: Fx, Fy, Fz = pd_limit(Fx, Fy, Fz, s_t[key] + dt_stage * src, dt_stage, gr)
        return dict(s_new, **{key: s_t[key] + dt_stage * (open_div(Fx, Fy, Fz, gr) + src)})
    if last:
        Fx, Fy, Fz = pd_limit(Fx, Fy, Fz, s_t[key], dt_stage, gr)
    return dict(s_new, **{key: s_t[key] + dt_stage * flux_div(Fx, Fy, Fz, gr)})


def make_stepper(gr, dt, ns):
    return jax.jit(make_step(gr, dt, ns))


def make_step(gr, dt, ns):
    """the large step, not jitted (so a caller can trace it with the grid's arrays as arguments: R4b attempt 3)."""
    n1, n2 = max(1, round(ns / 3)), max(1, round(ns / 2))
    assert not (MF(gr) and gr.get('zimp')), 'zimp (HELD) is not written for map factors'
    def step(s):
        pre = pre_t(s, gr); P = acoustic_setup(s, gr)
        if 'Qv' not in s:                                          # dry core: unchanged (steps 1-3)
            zt = (lambda R, ss, d: zimp_tend(R, s, ss, gr, d)) if gr.get('zimp') else (lambda R, ss, d: R)
            s1 = acoustic(s, zt(stage_R(s, s, gr, pre), s, dt / 3), gr, dt / 3 / n1, n1, P=P)
            s2 = acoustic(s, zt(stage_R(s1, s, gr, pre), s1, dt / 2), gr, dt / 2 / n2, n2, P=P)
            out = acoustic(s, zt(stage_R(s2, s, gr, pre), s2, dt), gr, dt / ns, ns, P=P)
        else:                                                      # moist core (step 4)
            zt = (lambda R, ss, d: zimp_tend(R, s, ss, gr, d)) if gr.get('zimp') else (lambda R, ss, d: R)
            zq = (lambda o, f, d: zimp_qv(o, f, gr, d)) if (gr.get('zimp') and 'Qv' in gr.get('zimp_vars', ('Qv',))) else (lambda o, f, d: o)
            s1, f1 = acoustic(s, zt(stage_R(s, s, gr, pre), s, dt / 3), gr, dt / 3 / n1, n1, P=P, avg=True)
            dq = pre['diff']['Qv'] if 'diff' in pre else 0.0
            s1 = zq(qv_update(s, s, s1, f1, dt / 3, gr, False, dq), f1, dt / 3)
            s2, f2 = acoustic(s, zt(stage_R(s1, s, gr, pre), s1, dt / 2), gr, dt / 2 / n2, n2, P=P, avg=True)
            s2 = zq(qv_update(s, s1, s2, f2, dt / 2, gr, False, dq), f2, dt / 2)
            out, f3 = acoustic(s, zt(stage_R(s2, s, gr, pre), s2, dt), gr, dt / ns, ns, P=P, avg=True)
            out = zq(qv_update(s, s2, out, f3, dt, gr, True, dq), f3, dt)
            for k_ in gr.get('xtr', ()):                           # SA-5 cloud tracers (off unless gr['xtr'] is set)
                if k_ in s:
                    dk = pre['diff'].get(k_, 0.0) if 'diff' in pre else 0.0
                    t1 = tr_update(k_, s, s, s1, f1, dt / 3, gr, False, dk)[k_]
                    t2 = tr_update(k_, s, dict(s1, **{k_: t1}), s2, f2, dt / 2, gr, False, dk)[k_]
                    out = tr_update(k_, s, dict(s2, **{k_: t2}), out, f3, dt, gr, True, dk)
        if 'tb' in out:
            out = dict(out, tb=out['tb'] + out['dtb'])             # boundary-time fraction advances one step
        if 'mflux' in s and 'Qv' in s:                             # open-domain mass budget (R5, 16 Dec): dry mass carried out of the
            nb = int(gr.get('budget_nb', 5)); Ua, Va = f3            # interior (>= nb points from the edge) by the step's mass fluxes
            dnk = J(gr, 'dn'); ie, je = gr['nx'] - 1 - nb, gr['ny'] - 1 - nb
            ox = jnp.sum((Ua[ie, nb:je + 1] - Ua[nb - 1, nb:je + 1]) * dnk) * gr['dy']
            oy = jnp.sum((Va[nb:ie + 1, je] - Va[nb:ie + 1, nb - 1]) * dnk) * gr['dx']
            out = dict(out, mflux=s['mflux'] + dt * (ox + oy))       # kg-equivalent (Pa m2): interior sum(mu area) should fall by this
        return out
    return step


def refresh_slope(s, gr):
    """lapse slope and curvature of T in -ln p per layer for the PGF curvature terms: a BACKGROUND field, taken once
    from the start (in real runs it is to come from the smooth driving-model profiles), never from the evolving state:
    refreshed from the state (every step, or even hourly) it feeds grid-scale T noise back into the pressure gradient,
    which was unstable over the 6 km ridge (R2a fail-5why, 9 Dec)."""
    d = diag(s, gr); Tm = t_eff(d)
    pe = J(gr, 'Bw') * mufull(s['mu'], gr)[..., None] + (J(gr, 'eta_w') - J(gr, 'Bw')) * (P0 - gr['pt']) + gr['pt']
    lo, D = pe[..., :-1], jnp.log(pe[..., :-1] / pe[..., 1:]); sl = layer_slope(Tm, lo, D)
    if gr.get('sl_fix'):                                           # 22 Dec (package dyncore), default off: layers thicker than 2.5 fit widths
        thick = np.asarray(jnp.median(D, axis=(0, 1))) > 0.22      # (the top layer of tp_eta(75): D = 0.25) have no neighbour inside the
        sl = jnp.where(jnp.asarray(thick)[:, None], layer_slope_nb(Tm, lo, D), sl)      # Gaussian window: the fit is singular in single precision
    return dict(s, sl=sl)





def run(gr, s, dt, ns, tend, every=None, cb=None):
    """every: steps per chunk (callback and slope refresh); default 1 h."""
    stepper = make_stepper(gr, dt, ns); n = int(round(tend / dt))
    many = jax.jit(lambda s, k: jax.lax.fori_loop(0, k, lambda _, x: stepper(x), s), static_argnums=1)
    done = 0; every = every or max(1, int(round(3600.0 / dt)))
    if 'sl' not in s:
        s = refresh_slope(s, gr)                                   # background lapse field, taken once from the start
    while done < n:
        k = min(every, n - done); s = many(s, k); done += k
        if cb: cb(done * dt, s)
    return s
