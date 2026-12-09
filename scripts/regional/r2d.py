"""MEGAM-R, build step 1 (Stage 3, docs/regional_spec.md; test R1 registered in docs/rootcause.md 9 Dec 09:43 IST).

2-D (x, eta) DRY core in the approved formulation, flat ground, periodic in x:
  * fully compressible, flux form, dry hydrostatic-pressure ("mass") vertical coordinate
        eta = (p_h - p_top) / mu,  mu = p_h(surface) - p_top    (Laprise 1992; Skamarock & Klemp 2008, JCP 227)
  * Arakawa C-grid: U = mu u at x-faces / mass levels; W = mu w and phi = g z at w levels; Theta = mu theta and p at mass points
  * 3rd-order Runge-Kutta large step (Wicker & Skamarock 2002, MWR 130) with split-explicit acoustic sub-steps:
    forward-backward horizontally, vertically implicit for W and phi, off-centring beta and divergence damping as WRF
    (Klemp, Skamarock & Dudhia 2007, MWR 135 - "KSD07"). Small-step variables X'' are deviations from the stage-start
    state X^t. Large-step forcing per stage: slow terms at the latest RK state t*, fast acoustic terms at t (see stage_R).
  * advection: 5th-order upwind-biased horizontally, 3rd-order vertically (2nd next to the boundaries), flux form for
    U, W, Theta; advective form for phi (WRF-ARW)
  * constant kinematic viscosity nu on u, w, theta (second derivatives along x and along reference heights)
Boundaries: periodic in x (for the symmetric R1 tests this is exactly a free-slip wall at the domain edge); w = 0 at the
flat ground; constant-pressure top (eta = 0 is p = p_top, p'' = 0 there; W at the top level is prognostic), as WRF.

Units SI. Equation of state p = p0 (R theta / (p0 alpha))^gamma; hydrostatic relation d(phi)/d(eta) = -mu alpha.
Index conventions: mass level k = 0..nz-1 from the ground up; w level k = 0..nz (0 = ground, nz = top);
eta_w[0] = 1, eta_w[nz] = 0; dn[k] = eta_w[k] - eta_w[k+1] > 0; dnw[k] = eta_m[k-1] - eta_m[k] (k = 1..nz, eta_m[nz] := 0).
U[i] sits at x-face i+1/2 (between cells i and i+1)."""
import jax, jax.numpy as jnp, numpy as np
jax.config.update('jax_enable_x64', True)

G, RD, CP, P0 = 9.81, 287.0, 1004.0, 1.0e5
CV = CP - RD; GAM = CP / CV; KAP = RD / CP


# ---------------------------------------------------------------- grid + reference state
def make_grid(nx, nz, dx, ztop, theta0=300.0, ps=1.0e5):
    """Uniform dz in the neutral reference state: eta_w from the hydrostatic pressure at z = k dz."""
    zw = np.linspace(0.0, ztop, nz + 1)
    pih = lambda z: 1.0 - G * z / (CP * theta0)
    ph = P0 * pih(zw) ** (1.0 / KAP) * (ps / P0)             # ps = P0 here; kept general for clarity
    ptop = ph[-1]; mub = ph[0] - ptop
    eta_w = (ph - ptop) / mub; eta_w[0], eta_w[-1] = 1.0, 0.0
    eta_m = 0.5 * (eta_w[:-1] + eta_w[1:])
    dn = eta_w[:-1] - eta_w[1:]
    dnw = np.empty(nz + 1); dnw[0] = np.nan; dnw[1:nz] = eta_m[:-1] - eta_m[1:]; dnw[nz] = eta_m[-1] - 0.0
    pb = eta_m * mub + ptop                                    # reference (hydrostatic) pressure at mass levels
    ab = RD * theta0 / P0 * (pb / P0) ** (-1.0 / GAM)          # reference specific volume
    phib = np.concatenate([[0.0], np.cumsum(mub * ab * dn)])   # reference geopotential at w levels
    zbw = phib / G; zbm = 0.5 * (zbw[:-1] + zbw[1:])
    x = (np.arange(nx) + 0.5) * dx
    return dict(nx=nx, nz=nz, dx=dx, ptop=ptop, mub=mub, eta_w=eta_w, eta_m=eta_m, dn=dn, dnw=dnw, pb=pb, ab=ab,
                phib=phib, zbw=zbw, zbm=zbm, x=x, theta0=theta0)


def init_state(gr, theta):
    """Hydrostatically balanced start (as WRF ideal cases): column mass mu = mub everywhere, theta [nx, nz] on mass
    levels, alpha from the equation of state at the hydrostatic pressure, phi by integrating -mu alpha; at rest."""
    mu = np.full(gr['nx'], gr['mub'])
    ph = gr['eta_m'][None, :] * mu[:, None] + gr['ptop']
    al = RD * theta / P0 * (ph / P0) ** (-1.0 / GAM)
    phi = np.concatenate([np.zeros((gr['nx'], 1)), np.cumsum(mu[:, None] * al * gr['dn'][None, :], axis=1)], axis=1)
    return dict(mu=jnp.asarray(mu), U=jnp.zeros((gr['nx'], gr['nz'])), W=jnp.zeros((gr['nx'], gr['nz'] + 1)),
                Th=jnp.asarray(mu[:, None] * theta), phi=jnp.asarray(phi))


# ---------------------------------------------------------------- operators
xp1 = lambda a, s=1: jnp.roll(a, -s, axis=0)                   # a[i+s]
xm1 = lambda a, s=1: jnp.roll(a, s, axis=0)                    # a[i-s]
avx = lambda a: 0.5 * (a + xp1(a))                             # cell -> face i+1/2 (or face -> cell i+1 ... caller decides)


def face5(q, vel):
    """5th-order upwind-biased value at face i+1/2 between q[i], q[i+1] (periodic); vel > 0 flows towards i+1."""
    qm2, qm1, q0, qp1, qp2, qp3 = xm1(q, 2), xm1(q), q, xp1(q), xp1(q, 2), xp1(q, 3)
    cen = (37.0 * (q0 + qp1) - 8.0 * (qm1 + qp2) + (qm2 + qp3)) / 60.0
    upw = (10.0 * (qp1 - q0) - 5.0 * (qp2 - qm1) + (qp3 - qm2)) / 60.0
    return cen - jnp.sign(vel) * upw


def vface3(q, vel):
    """value at the interior faces between levels k-1 and k (k = 1..n-1) of q[..., n]; 3rd order where 2 points exist
    on each side, 2nd order next to the ends. vel > 0 flows towards larger k (upwards)."""
    n = q.shape[1]
    lo, hi = q[:, :-1], q[:, 1:]                              # k-1, k for k = 1..n-1
    out = 0.5 * (lo + hi)
    if n >= 4:
        qm2, qm1, q0, qp1 = q[:, 0:n - 3], q[:, 1:n - 2], q[:, 2:n - 1], q[:, 3:n]          # faces k = 2..n-2
        v = vel[:, 1:n - 2]
        f3 = (7.0 * (q0 + qm1) - (qp1 + qm2)) / 12.0 + jnp.sign(v) * ((qp1 - qm2) - 3.0 * (q0 - qm1)) / 12.0
        out = out.at[:, 1:n - 2].set(f3)
    return out


def thomas(a, b, c, d):
    """Tridiagonal solve along axis 1 for every column: a (sub), b (diag), c (super), d (rhs) all [nx, n]."""
    def fwd(carry, xs):
        cp, dp = carry; ak, bk, ck, dk = xs
        m = bk - ak * cp; cn = ck / m; dn_ = (dk - ak * dp) / m
        return (cn, dn_), (cn, dn_)
    z = jnp.zeros(a.shape[0])
    _, (cps, dps) = jax.lax.scan(fwd, (z, z), (a.T, b.T, c.T, d.T))
    def bwd(xn, xs):
        cpk, dpk = xs; xk = dpk - cpk * xn
        return xk, xk
    _, xs = jax.lax.scan(bwd, z, (cps[::-1], dps[::-1]))
    return xs[::-1].T


# ---------------------------------------------------------------- diagnostics
def diag(s, gr):
    mu, U, W, Th, phi = s['mu'], s['U'], s['W'], s['Th'], s['phi']
    dn = jnp.asarray(gr['dn'])
    al = (phi[:, 1:] - phi[:, :-1]) / (mu[:, None] * dn[None, :])
    th = Th / mu[:, None]
    p = P0 * (RD * th / (P0 * al)) ** GAM
    mu_u = avx(mu)
    return dict(al=al, th=th, p=p, pp=p - jnp.asarray(gr['pb'])[None, :], mu_u=mu_u, u=U / mu_u[:, None], w=W / mu[:, None])


def omega(U, gr):
    """Omega = mu eta-dot at w levels from continuity (zero at ground and top) and the column tendency d mu / dt."""
    dn = jnp.asarray(gr['dn']); gr_dx = gr['dx']
    divU = (U - xm1(U)) / gr_dx                                  # at cells
    dmu = -jnp.sum(divU * dn[None, :], axis=1)
    inc = dn[None, :] * (dmu[:, None] + divU)
    Om = jnp.concatenate([jnp.zeros((U.shape[0], 1)), jnp.cumsum(inc, axis=1)], axis=1)
    Om = Om.at[:, -1].set(0.0)                                   # exactly zero at the top (round-off)
    return Om, dmu


def to_w(f, gr):
    """mass-level field [nx, nz] -> w levels 1..nz (linear in eta; top level = top mass level)."""
    dn = jnp.asarray(gr['dn'])
    lo, hi = f[:, :-1], f[:, 1:]
    wl = (dn[1:][None, :] * lo + dn[:-1][None, :] * hi) / (dn[:-1] + dn[1:])[None, :]
    return jnp.concatenate([wl, f[:, -1:]], axis=1)              # [nx, nz] for w levels 1..nz


# ---------------------------------------------------------------- large-step tendency R at state s
def tendency(s, gr, nu):
    d = diag(s, gr); mu, U, W, Th, phi = s['mu'], s['U'], s['W'], s['Th'], s['phi']
    dx = gr['dx']; dn = jnp.asarray(gr['dn']); dnw = jnp.asarray(gr['dnw']); nz = gr['nz']
    Om, dmu = omega(U, gr)
    u, w, th, al, pp = d['u'], d['w'], d['th'], d['al'], d['pp']
    # --- Theta: flux form
    Fx = U * face5(th, U)
    Fz_int = Om[:, 1:nz] * vface3(th, -Om[:, 1:nz])              # faces at w levels 1..nz-1 ; upward vel = -Omega
    Fz = jnp.concatenate([jnp.zeros((Th.shape[0], 1)), Fz_int, jnp.zeros((Th.shape[0], 1))], axis=1)
    RTh = -(Fx - xm1(Fx)) / dx - (Fz[:, :-1] - Fz[:, 1:]) / dn[None, :]
    # --- U: flux form at faces i+1/2 ; x-fluxes at cell centres i (between U[i-1], U[i])
    Uc = 0.5 * (U + xm1(U))
    Fxu = Uc * face5(xm1(u), Uc)                                  # face5 on u shifted: value between u[i-1] and u[i]
    Omu = avx(Om)                                                 # Omega at (i+1/2, w levels)
    Fzu_int = Omu[:, 1:nz] * vface3(u, -Omu[:, 1:nz])
    Fzu = jnp.concatenate([jnp.zeros((U.shape[0], 1)), Fzu_int, jnp.zeros((U.shape[0], 1))], axis=1)
    RU = -(xp1(Fxu) - Fxu) / dx - (Fzu[:, :-1] - Fzu[:, 1:]) / dn[None, :]
    # horizontal pressure gradient (flat reference: d/dx of p_bar and phi_bar vanish)
    pw = jnp.concatenate([pp[:, :1] + 0.5 * (pp[:, :1] - pp[:, 1:2]), 0.5 * (pp[:, :-1] + pp[:, 1:]), jnp.zeros((U.shape[0], 1))], axis=1)
    pfull_w = pw + (jnp.asarray(gr['eta_w']) * gr['mub'] + gr['ptop'])[None, :]
    dpdeta = (pfull_w[:, :-1] - pfull_w[:, 1:]) / dn[None, :]     # d p / d eta at mass levels (> 0)
    phim = 0.5 * (phi[:, :-1] + phi[:, 1:])
    FU = -d['mu_u'][:, None] * avx(al) * (xp1(pp) - pp) / dx - avx(dpdeta) * (xp1(phim) - phim) / dx   # fast (acoustic)
    # --- W: flux form at w levels 1..nz (row index 0 = ground, kept zero)
    Uw = to_w(U, gr)                                              # U at (i+1/2, w 1..nz)
    wi = w[:, 1:]                                                 # w at levels 1..nz
    Uwc = 0.5 * (Uw + xm1(Uw))                                    # at (i, w)
    Fxw = Uw * face5(wi, Uw)                                      # x-flux of w at faces i+1/2
    Omm = 0.5 * (Om[:, :-1] + Om[:, 1:])                          # Omega at mass levels 0..nz-1
    # vertical flux of w at mass levels k (between w levels k and k+1): 3rd order on the w column, upward vel = -Omega
    Fzw = Omm * vface3(w, -Omm)                                   # [nx, nz] at mass levels 0..nz-1
    # W[k] control volume between mass levels k-1 and k (top: between nz-1 and the lid, flux 0 at the lid)
    Fzw_ext = jnp.concatenate([Fzw, jnp.zeros((W.shape[0], 1))], axis=1)  # index nz = lid
    RWi = -(Fxw - xm1(Fxw)) / dx - (Fzw_ext[:, :-1] - Fzw_ext[:, 1:]) / dnw[None, 1:]
    # buoyancy / vertical pressure gradient: g (d p/d eta - mu) = g (d p'/d eta - mu'), d pbar/d eta = mub exactly
    ppx = jnp.concatenate([pp, jnp.zeros((W.shape[0], 1))], axis=1)       # p' = 0 at the lid
    FWi = G * ((ppx[:, :-1] - ppx[:, 1:]) / dnw[None, 1:] - (mu - gr['mub'])[:, None])                 # fast (acoustic)
    # --- phi: advective form at w levels 1..nz
    phii = phi[:, 1:]
    dphidx = (face5(phii, Uwc) - face5(xm1(phii), Uwc)) / dx      # upwind-biased d phi/dx at (i, w)
    Omi = Om[:, 1:]
    etw = jnp.asarray(gr['eta_w'])
    dphideta = jnp.concatenate([(phi[:, :-2] - phi[:, 2:]) / (etw[:-2] - etw[2:])[None, :],
                                ((phi[:, -2] - phi[:, -1]) / (etw[-2] - etw[-1]))[:, None]], axis=1)
    Rphi = -(Uwc * dphidx + Omi * dphideta) / mu[:, None]
    Fphi = G * W[:, 1:] / mu[:, None]                                                                     # fast (acoustic)
    # --- diffusion (constant nu; second differences along x and along reference heights)
    if nu > 0:
        zm = jnp.asarray(gr['zbm']); zw = jnp.asarray(gr['zbw'])
        def dzz_m(f):                                             # mass-level field, zero flux at ground and lid
            g_ = (f[:, 1:] - f[:, :-1]) / (zm[1:] - zm[:-1])[None, :]
            g_ = jnp.concatenate([jnp.zeros((f.shape[0], 1)), g_, jnp.zeros((f.shape[0], 1))], axis=1)
            return (g_[:, 1:] - g_[:, :-1]) / (zw[1:] - zw[:-1])[None, :]
        dxx = lambda f: (xp1(f) - 2.0 * f + xm1(f)) / dx ** 2
        thp = th - gr['theta0']
        RTh = RTh + nu * mu[:, None] * (dxx(thp) + dzz_m(thp))
        RU = RU + nu * d['mu_u'][:, None] * (dxx(u) + dzz_m(u))
        g_ = (w[:, 1:] - w[:, :-1]) / (zw[1:] - zw[:-1])[None, :]  # w = 0 at ground; zero gradient above the lid
        g_ = jnp.concatenate([g_, jnp.zeros((W.shape[0], 1))], axis=1)
        zmx = jnp.concatenate([zm, zw[-1:]])
        wzz = (g_[:, 1:] - g_[:, :-1]) / (zmx[1:] - zmx[:-1])[None, :]
        RWi = RWi + nu * mu[:, None] * (dxx(wi) + wzz)
    z1 = jnp.zeros((W.shape[0], 1))
    RW = jnp.concatenate([z1, RWi], axis=1); Rphi = jnp.concatenate([z1, Rphi], axis=1)
    slow = dict(mu=dmu, U=RU, W=RW, Th=RTh, phi=Rphi)
    fast = dict(U=FU, W=jnp.concatenate([z1, FWi], axis=1), phi=jnp.concatenate([z1, Fphi], axis=1))
    return slow, fast


def stage_R(s_star, s_t, gr, nu):
    """Large-step forcing for one RK stage (WRF-ARW split): slow terms (advection, diffusion; and the mass and Theta
    flux divergences, which are kept together so Theta stays consistent with mu) at the RK state t*; the fast acoustic
    terms (pressure gradient, buoyancy, g W / mu) at the stage-start state t, so that with the small-step increments they
    are integrated in the small steps (forward-backward / vertically implicit) and never explicitly over the large step."""
    slow, _ = tendency(s_star, gr, nu); _, fast = tendency(s_t, gr, nu)
    # mass and Theta: the acoustic (compression) part is the flux divergence of the mass flux carrying theta^t on the
    # same centred faces the small steps use; it is taken at t, the rest of the advection at t*. For uniform theta the
    # Theta forcing is then exactly theta x (mu forcing), so Theta stays consistent with mu.
    th_t = s_t['Th'] / s_t['mu'][:, None]
    Rmu = omega(s_t['U'], gr)[1]
    RTh = slow['Th'] - cdiv(s_star['U'], th_t, gr) + cdiv(s_t['U'], th_t, gr)
    # phi: the vertical mass-flux term Omega alpha (eta surfaces moving with the mass flux) is acoustic; its linear part
    # with alpha^t (as in the small steps) is taken at t instead of t*.
    al_t = diag(s_t, gr)['al']; alw = to_w(al_t, gr)
    Oms = omega(s_star['U'], gr)[0][:, 1:]; Omt = omega(s_t['U'], gr)[0][:, 1:]
    z1 = jnp.zeros((alw.shape[0], 1))
    Rphi = slow['phi'] + jnp.concatenate([z1, (Omt - Oms) * alw], axis=1)
    return dict(mu=Rmu, Th=RTh, U=slow['U'] + fast['U'], W=slow['W'] + fast['W'], phi=Rphi + fast['phi'])


def cdiv(U, th_t, gr):
    """-div(mass flux x theta^t) with theta^t on centred faces (as in the acoustic steps), at mass points."""
    dn = jnp.asarray(gr['dn']); nx = U.shape[0]
    Om, _ = omega(U, gr)
    Fx = U * avx(th_t)
    thw = jnp.concatenate([jnp.zeros((nx, 1)), to_w(th_t, gr)[:, :-1], jnp.zeros((nx, 1))], axis=1)
    Fz = Om * thw
    return -(Fx - xm1(Fx)) / gr['dx'] - (Fz[:, :-1] - Fz[:, 1:]) / dn[None, :]


# ---------------------------------------------------------------- acoustic sub-steps for one RK stage
def acoustic(st, R, gr, dtau, nsteps, beta=0.1, smdiv=0.1):
    """Integrate X'' from 0 over nsteps of dtau with the linearised acoustic terms about st (stage-start state X^t)
    plus the large-step tendency R; returns st + X''."""
    dx = gr['dx']; dn = jnp.asarray(gr['dn']); dnw = jnp.asarray(gr['dnw']); nz = gr['nz']; nx = gr['nx']
    d = diag(st, gr); mu, Th = st['mu'], st['Th']
    al, p = d['al'], d['p']; gp = GAM * p
    A = gp / Th                                                   # p'' = A Theta'' - B (phi''[k+1]-phi''[k])
    B = gp / (mu[:, None] * al * dn[None, :])
    mu_u = d['mu_u']; al_u = avx(al)
    thx = avx(d['th'])                                            # theta^t at x-faces
    thw = jnp.concatenate([to_w(d['th'], gr)[:, :-1], jnp.zeros((nx, 1))], axis=1)   # w levels 1..nz (top unused: Omega''=0)
    alw = to_w(al, gr)                                            # alpha at w levels 1..nz
    a_, b_ = 0.5 * (1 + beta), 0.5 * (1 - beta)
    c = dtau * G * a_ / mu                                        # phi''_new = phi* + c W''_new
    E = dtau * G * a_ * c                                         # [nx]: coefficient of B dW in the W equation

    def pres(Thpp, phpp):
        return A * Thpp - B * (phpp[:, 1:] - phpp[:, :-1])

    def step(_, X):
        Upp, mupp, Thpp, Wpp, phpp, pprev = X
        pnow = pres(Thpp, phpp)
        pd = pnow + smdiv * (pnow - pprev)
        phm = 0.5 * (phpp[:, :-1] + phpp[:, 1:])
        Upp = Upp + dtau * (R['U'] - mu_u[:, None] * (al_u * (xp1(pd) - pd) / dx + (xp1(phm) - phm) / dx))
        divU = (Upp - xm1(Upp)) / dx
        dmu = -jnp.sum(divU * dn[None, :], axis=1)
        mupp = mupp + dtau * (R['mu'] + dmu)
        Om = jnp.concatenate([jnp.zeros((nx, 1)), jnp.cumsum(dn[None, :] * (dmu[:, None] + divU), axis=1)], axis=1)
        Om = Om.at[:, -1].set(0.0)
        Fx = Upp * thx
        Fz = Om * jnp.concatenate([jnp.zeros((nx, 1)), thw], axis=1)
        Thpp = Thpp + dtau * (R['Th'] - (Fx - xm1(Fx)) / dx - (Fz[:, :-1] - Fz[:, 1:]) / dn[None, :])
        # vertically implicit W'' (levels 1..nz) and phi''
        Wold = Wpp[:, 1:]
        phstar = phpp[:, 1:] + dtau * (R['phi'][:, 1:] + Om[:, 1:] * alw + (G / mu)[:, None] * b_ * Wold)
        phstar_full = jnp.concatenate([jnp.zeros((nx, 1)), phstar], axis=1)
        dphs = phstar_full[:, 1:] - phstar_full[:, :-1]; dpho = phpp[:, 1:] - phpp[:, :-1]
        P0k = A * Thpp - B * (a_ * dphs + b_ * dpho)              # [nx, nz] mass levels
        P0x = jnp.concatenate([P0k, jnp.zeros((nx, 1))], axis=1)   # p'' = 0 at the lid
        rhs = Wold + dtau * (R['W'][:, 1:] - G * mupp[:, None]) + dtau * G * (P0x[:, :-1] - P0x[:, 1:]) / dnw[None, 1:]
        Bx = jnp.concatenate([B, jnp.zeros((nx, 1))], axis=1)      # B_k for k = 0..nz (B_nz := 0, no layer above the lid)
        e = E[:, None] / dnw[None, 1:]
        lower = -e * Bx[:, :-1]; upper = -e * Bx[:, 1:]; diagc = 1.0 + e * (Bx[:, :-1] + Bx[:, 1:])
        lower = lower.at[:, 0].set(0.0); upper = upper.at[:, -1].set(0.0)
        Wn = thomas(lower, diagc, upper, rhs)
        phn = phstar + c[:, None] * Wn
        Wpp = jnp.concatenate([jnp.zeros((nx, 1)), Wn], axis=1)
        phpp = jnp.concatenate([jnp.zeros((nx, 1)), phn], axis=1)
        return (Upp, mupp, Thpp, Wpp, phpp, pnow)

    z = lambda a: jnp.zeros_like(a)
    X0 = (z(st['U']), z(st['mu']), z(st['Th']), z(st['W']), z(st['phi']), jnp.zeros_like(st['Th']))
    Upp, mupp, Thpp, Wpp, phpp, _ = jax.lax.fori_loop(0, nsteps, step, X0)
    return dict(U=st['U'] + Upp, mu=st['mu'] + mupp, Th=st['Th'] + Thpp, W=st['W'] + Wpp, phi=st['phi'] + phpp)


def make_stepper(gr, dt, ns, nu):
    """One RK3 large step: stages dt/3, dt/2, dt with ns/3, ns/2, ns acoustic steps (WRF)."""
    n1, n2 = max(1, round(ns / 3)), max(1, round(ns / 2))
    def step(s):
        s1 = acoustic(s, stage_R(s, s, gr, nu), gr, dt / 3 / n1, n1)
        s2 = acoustic(s, stage_R(s1, s, gr, nu), gr, dt / 2 / n2, n2)
        return acoustic(s, stage_R(s2, s, gr, nu), gr, dt / ns, ns)
    return jax.jit(step)


def run(gr, s, dt, ns, nu, tend, every=None, cb=None):
    stepper = make_stepper(gr, dt, ns, nu); n = int(round(tend / dt))
    def many(s, k):
        return jax.lax.fori_loop(0, k, lambda _, x: stepper(x), s)
    many = jax.jit(many, static_argnums=1)
    done = 0; every = every or n
    while done < n:
        k = min(every, n - done); s = many(s, k); done += k
        if cb: cb(done * dt, s)
    return s
