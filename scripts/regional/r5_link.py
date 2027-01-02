"""MEGAM-R build step 5 (Stage 3; R5 and R5 build checks registered in docs/rootcause.md 15 Dec 15:41 and 21:41 IST):
the link from the global model (scripts/cyclone/mm/mm2.py) to the 9 km regional model (r3d.py).

  domain()        Mercator 9 km grid (75-92 E x 5-20 N development domain), real terrain (ERA5 0.25 deg orography,
                  wavelengths < 6 dx removed: spec), land mask, map factors, Coriolis, damping layer.
  global_cols()   the global model's columns in a lat/lon box: T, q, u, v (layers, top first), surface pressure,
                  surface height, interface pressures - read from a global state exactly as mm2.Model.run's post().
  to_regional()   global columns -> a regional state (coupled prognostic fields, perturbations from the base state):
                  horizontal bilinear, surface pressure moved hydrostatically to the regional terrain (as WRF real.exe),
                  dry column mass from the vapour weight, level heights from the global z(ln p), vapour by ln p,
                  winds at the C-grid faces, then the discrete moist balance (r4_cases.moist_rebalance).
The same to_regional() makes the boundary states B0/B1 from the global saves (every global step).
"""
import os, sys, numpy as np, jax, jax.numpy as jnp
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import r3d

G, RD = r3d.G, r3d.RD
GAMMA_STD = 0.0065                                                 # K/m below the lowest global level (ECMWF / WRF real)


# ---------------------------------------------------------------- domain
def bilinear(lat_s, lon_s, F, lat_t, lon_t):
    """F [..., nlat, nlon] on a regular lat/lon grid (lat may be descending) -> points (lat_t, lon_t) (same shape)."""
    lat_s = np.asarray(lat_s, float); lon_s = np.asarray(lon_s, float)
    if lat_s[0] > lat_s[-1]:
        lat_s = lat_s[::-1]; F = F[..., ::-1, :]
    fy = np.interp(lat_t, lat_s, np.arange(len(lat_s))); fx = np.interp(lon_t, lon_s, np.arange(len(lon_s)))
    j0 = np.clip(np.floor(fy).astype(int), 0, len(lat_s) - 2); i0 = np.clip(np.floor(fx).astype(int), 0, len(lon_s) - 2)
    wy = fy - j0; wx = fx - i0
    return ((1 - wy) * (1 - wx) * F[..., j0, i0] + (1 - wy) * wx * F[..., j0, i0 + 1]
            + wy * (1 - wx) * F[..., j0 + 1, i0] + wy * wx * F[..., j0 + 1, i0 + 1])


def lowpass(h, ncut):
    """remove wavelengths shorter than ncut grid lengths (spec: terrain keeps >= 6 dx): FFT on the mirror-extended field
    (no wrap-around jump), smooth cos^2 roll-off between ncut and 1.5 ncut grid lengths."""
    nx, ny = h.shape
    H = np.concatenate([h, h[::-1]], 0); H = np.concatenate([H, H[:, ::-1]], 1)
    kx = np.fft.fftfreq(2 * nx)[:, None]; ky = np.fft.rfftfreq(2 * ny)[None, :]
    k = np.sqrt(kx ** 2 + ky ** 2)                                  # cycles per grid length
    k1, k0 = 1.0 / ncut, 1.0 / (1.5 * ncut)
    w = np.where(k <= k0, 1.0, np.where(k >= k1, 0.0, np.cos(0.5 * np.pi * (k - k0) / (k1 - k0)) ** 2))
    return np.fft.irfft2(np.fft.rfft2(H) * w, s=H.shape)[:nx, :ny]


# areas (km3, 22 Dec). dev9 = the development area (domain() defaults). dev9w = the same grid points + 30 columns to the west
# (72.51 E; every dev9 point is a dev9w point). tn3 = 3 km Tamil Nadu + 200 km (74.4-82.2 E, 6.2-15.4 N; 288 x 344).
DOMS = dict(dev9={}, dev9w=dict(lon0=75.0 - 30 * 0.08295527058182017, nx=236), tn3=dict(lon0=74.4, lat0=6.2, nx=288, ny=344, dx=3000.0))


def dom_env():
    """domain() arguments from R5_DOM (preset) and R5_DOM_ARGS (JSON overrides); unset = the development area"""
    import json
    a = dict(DOMS[os.environ.get('R5_DOM') or 'dev9']); a.update(json.loads(os.environ.get('R5_DOM_ARGS') or '{}')); return a


def covers(lat_s, lon_s, LAT, LON, what):
    """bilinear() holds the edge value outside its source: refuse instead of running on a wrong input"""
    ok = min(lon_s) <= LON.min() and max(lon_s) >= LON.max() and min(lat_s) <= LAT.min() and max(lat_s) >= LAT.max()
    if not ok: raise ValueError(f'{what} covers {min(lon_s):.2f}-{max(lon_s):.2f}E {min(lat_s):.2f}-{max(lat_s):.2f}N, domain needs {LON.min():.2f}-{LON.max():.2f}E {LAT.min():.2f}-{LAT.max():.2f}N')


def domain(oro_npz, lon0=75.0, lat0=5.0, nx=206, ny=188, dx=9000.0, nz=75, ptop=3000.0, zd=7000.0, ncut=6, parent=None, nblend=(5, 5)):
    """the development domain. Returns gr (with map factors, f, land) and the map dict (lon, lat, ...)."""
    mp = r3d.mercator(lon0, lat0, nx, ny, dx)
    O = np.load(oro_npz)
    LON, LAT = np.meshgrid(mp['lon'], mp['lat'], indexing='ij')
    covers(O['lat'], O['lon'], LAT, LON, 'terrain file')
    hs_raw = bilinear(O['lat'], O['lon'], O['zs'], LAT, LON)
    hs = np.maximum(lowpass(np.maximum(hs_raw, 0.0), ncut), 0.0)   # sea level at 0 (ERA5 has small negatives offshore)
    if parent is not None:                                          # nest: outer nblend[0] rows on the driving model's terrain, linear to our own over the next nblend[1]
        hp = np.maximum(bilinear(parent['lat'], parent['lon'], np.swapaxes(np.asarray(parent['zs'], float), -1, -2), LAT, LON), 0.0)
        nd = np.minimum(np.minimum(np.arange(nx), nx - 1 - np.arange(nx))[:, None], np.minimum(np.arange(ny), ny - 1 - np.arange(ny))[None, :])
        wb = np.clip((nd - nblend[0] + 1) / (nblend[1] + 1.0), 0.0, 1.0); hs = wb * hs + (1 - wb) * hp
    lsm = bilinear(O['lat'], O['lon'], O['lsm'], LAT, LON)
    zf = np.linspace(0.0, 40000.0, 4001); pf = r3d.profile_p(zf, T=np.where(zf < 16000, 300 - 0.0065 * zf, 196.0))
    gr = r3d.make_grid(nx, ny, nz, dx, dx, hs, zf, pf, None, levels=r3d.tp_eta(nz, ptop=ptop))
    gr = r3d.set_damping(gr, zd)
    gr = r3d.set_map(gr, mp)
    gr['f'] = 2 * 7.292e-5 * np.sin(np.radians(LAT))
    gr['land'] = lsm >= 0.5; gr['lsm'] = lsm; gr['hs_raw'] = hs_raw
    gx = np.abs(np.diff(hs, axis=0)) / dx * mp['m'][:-1]; gy = np.abs(np.diff(hs, axis=1)) / dx * mp['m'][:, :-1]
    info = dict(hs_max=float(hs.max()), hs_raw_max=float(hs_raw.max()), slope_max=float(max(gx.max(), gy.max())),
                lat=[float(mp['lat'][0]), float(mp['lat'][-1])], lon=[float(mp['lon'][0]), float(mp['lon'][-1])],
                lat_ts=float(mp['lat_ts']), m=[float(mp['m'].min()), float(mp['m'].max())], land_frac=float(gr['land'].mean()))
    return gr, mp, LON, LAT, info


# ---------------------------------------------------------------- global side
def global_cols(M, state, box):
    """the global model's columns in box = (lon0, lon1, lat0, lat1) (inclusive), as mm2.Model.run's post():
    T, q, u, v [L, X, Y] top first (K, kg/kg, m/s), ps (Pa), zs (m), pb interface pressures [L+1, X, Y], lon, lat."""
    from dinosaur import spherical_harmonic
    hor = M.coords.horizontal
    ix = np.where((M.lon >= box[0]) & (M.lon <= box[1]))[0]; iy = np.where((M.lat >= box[2]) & (M.lat <= box[3]))[0]
    sl = (slice(None), slice(ix[0], ix[-1] + 1), slice(iy[0], iy[-1] + 1))
    u, v = spherical_harmonic.vor_div_to_uv_nodal(hor, state.vorticity, state.divergence); u, v = u / M.MPS, v / M.MPS
    T = (hor.to_nodal(state.temperature_variation) + M.ref_t[:, None, None]) / M.K
    ps = jnp.exp(hor.to_nodal(state.log_surface_pressure))[0] / M.PA
    q = state.tracers['specific_humidity']
    pb = M.pres(ps)[2]
    one = jnp.ones((1, 1))                                           # level definition pb = A + B ps (hybrid or sigma)
    Ak = np.asarray(M.pres(0.0 * one)[2], np.float64)[:, 0, 0]; Bk = (np.asarray(M.pres(1e5 * one)[2], np.float64)[:, 0, 0] - Ak) / 1e5
    c = lambda a: np.asarray(a, np.float64)[sl]
    c2 = lambda a: np.asarray(a, np.float64)[sl[1:]]
    return dict(T=c(T), q=c(q), u=c(u), v=c(v), ps=c2(ps), zs=c2(M.zs), pb=c(pb), Ak=Ak, Bk=Bk,
                lon=np.asarray(M.lon)[ix[0]:ix[-1] + 1], lat=np.asarray(M.lat)[iy[0]:iy[-1] + 1])


# ---------------------------------------------------------------- global -> regional
def _hinterp(C, LAT, LON):
    """global columns -> regional points (bilinear in lat/lon); C arrays are [..., X(lon), Y(lat)]."""
    sw = lambda a: np.swapaxes(a, -1, -2)                          # [..., lat, lon] for bilinear()
    out = {}
    for k in ('T', 'q', 'u', 'v', 'ps', 'zs'):
        out[k] = bilinear(C['lat'], C['lon'], sw(C[k]), LAT, LON)
    return out


def _col_heights(T, q, pb, zs):
    """global interface heights [L+1, ...] (top first) from the hydrostatic relation with virtual temperature."""
    Tv = T * (1 + 0.608 * q)
    lo, hi = pb[1:], np.maximum(pb[:-1], 1e-3)
    dz = RD * Tv / G * np.log(lo / hi)
    zb = np.empty_like(pb); zb[-1] = zs
    zb[:-1] = zs + np.cumsum(dz[::-1], axis=0)[::-1]
    return zb


def _interp_lnp(lnp_t, lnp_s, F_s, below=None):
    """per column: values F_s at ascending-in-lnp source points lnp_s [K, N] -> targets lnp_t [J, N]; beyond the
    deepest source point: 'below' (callable of the excess) or the end value."""
    J_, N = lnp_t.shape; out = np.empty((J_, N))
    for n in range(N):
        out[:, n] = np.interp(lnp_t[:, n], lnp_s[:, n], F_s[:, n])
    return out


def to_regional(C, gr, LAT, LON, latv=None, lonu=None, vortex=None):
    """global columns C (global_cols) -> regional state dict (mu', U, V, W, Th, phi', Qv). LAT, LON [nx, ny] mass points."""
    import r4_cases as R4
    nx, ny, nz = gr['nx'], gr['ny'], gr['nz']; pt = gr['pt']
    L = C['T'].shape[0]
    # interface pressures of the global levels: pb = A + B ps, recovered from two columns of the box (exact for hybrid or sigma)
    nest = 'pb3' in C                                               # 3 km from 9 km (r5_nest): true interface pressures per column, winds at faces
    if nest: assert vortex is None, 'vortex initialisation is a 9 km option'
    else: Ak, Bk = np.asarray(C['Ak'], float), np.asarray(C['Bk'], float)    # interfaces pb = A + B ps (top first)
    v2x = None
    if vortex is not None and vortex.get('kind') == 2:               # VI-2 (22 Dec): keep the analysed storm, move it, sharpen its core only
        import vi2
        _box = (float(np.min(LON)), float(np.max(LON)), float(np.min(LAT)), float(np.max(LAT))) if vortex.get('edge') else None
        _v = {k: vortex[k] for k in ('lat0', 'lon0', 'vmax_ms', 'rmw_km')}; vortex = None
        C0_ = C
        for _it in range(2):                                         # pass 2: shift by the pressure-low offset found in pass 1
            C, v2info = vi2.relocate(C0_, _v['lat0'], _v['lon0'], _off if _it else (0.0, 0.0))
            H = _hinterp(C, LAT, LON); _pb = Ak[:, None, None] + Bk[:, None, None] * H['ps'][None]; _pc = 0.5 * (_pb[:-1] + _pb[1:])
            v2x = vi2.core(LAT, LON, H, _pc, **_v); v2x['box'] = _box; H['T'], H['ps'] = vi2.core_mass(v2x, H['T'], H['q'], H['ps'], _pc)
            if _it == 0: _off = vi2.low_offset(H, LAT, LON, _v['lat0'], _v['lon0'])
        v2info['off_deg'] = [float(x) for x in _off]
    else: H = _hinterp(C, LAT, LON)
    if vortex is not None:                                          # VI-1 (20 Dec): 9 km vortex initialisation, start state only
        import vi1
        _d = vi1.dist_km(np.asarray(LAT), np.asarray(LON), vortex['lat0'], vortex['lon0']); _ring = (_d > 300) & (_d < 600)
        _ue = float(np.hypot(H['u'][-1][_ring].mean(), H['v'][-1][_ring].mean()))   # VI-1b: environment wind at the lowest level
        _kw = dict(vortex); _kw['vmax_ms'] = max(vortex['vmax_ms'] - _ue, 0.6 * vortex['vmax_ms'])   # IBTrACS Vmax is the TOTAL wind
        vx = vi1.make(LAT, LON, **_kw)
        pbh = Ak[:, None, None] + Bk[:, None, None] * H['ps'][None]; pch = 0.5 * (pbh[:-1] + pbh[1:])
        H['T'], H['q'], H['ps'], _vi = vi1.apply_mass(vx, H['T'], H['q'], H['ps'], pch, H['zs'])
    N = nx * ny; f = lambda a: a.reshape(a.shape[0], N) if a.ndim == 3 else a.reshape(N)
    T, q, ps_g, zs_g = f(H['T']), f(H['q']), f(H['ps']), f(H['zs'])
    pb = bilinear(C['lat'], C['lon'], np.swapaxes(C['pb3'], -1, -2), LAT, LON).reshape(L + 1, N) if nest else Ak[:, None] + Bk[:, None] * ps_g[None]
    zb = _col_heights(T, q, pb, zs_g)
    hs = gr['hs'].reshape(N)
    # surface pressure at the regional ground: log-p linear in height inside the column; below the lowest global level
    # (regional ground lower than global): hydrostatic with the 6.5 K/km standard lapse from the lowest layer's T
    lnpb = np.log(np.maximum(pb, 1e-3))
    Ts = T[-1] * (1 + 0.608 * q[-1])                                # lowest layer virtual temperature (near the ground)
    ps_r = np.empty(N)
    for n in range(N):
        if hs[n] >= zb[-1, n]:
            ps_r[n] = np.exp(np.interp(hs[n], zb[::-1, n], lnpb[::-1, n]))
        else:
            ps_r[n] = ps_g[n] * (1 + GAMMA_STD * (zb[-1, n] - hs[n]) / Ts[n]) ** (G / (RD * GAMMA_STD))
    # extend the global column below its ground for the height / vapour interpolation (same standard lapse)
    zx = np.concatenate([zb, (hs - 50.0)[None]], 0)
    lpx = np.concatenate([lnpb, np.log(ps_g * (1 + GAMMA_STD * np.maximum(zb[-1] - hs + 50.0, 0) / Ts) ** (G / (RD * GAMMA_STD)))[None]], 0)
    lpx[-1] = np.maximum(lpx[-1], lnpb[-1] + 1e-6)
    pc_g = 0.5 * (pb[:-1] + pb[1:]); lnpc = np.log(np.maximum(pc_g, 1e-3))
    lnpT = np.log((pb[1:] - pb[:-1]) / np.log(pb[1:] / pb[:-1])) if nest else lnpc      # r5_nest: layer temperature from the 9 km heights, at the log-mean pressure
    qv_g = q / (1 - q)
    # dry column mass: iterate the vapour weight above each regional level (the regional discrete relation, as moist_rebalance)
    Bw, ew, dnw, dn = gr['Bw'], gr['eta_w'], gr['dnw'], gr['dn']
    mu = ps_r - pt
    for _ in range(4):
        pe_d = Bw[:, None] * mu[None] + (ew - Bw)[:, None] * (r3d.P0 - pt) + pt          # [nz+1, N] dry interfaces, k = 0 ground
        M_ = gr['c1'][:, None] * mu[None] + gr['c2'][:, None]
        # vapour at mass levels from the full-pressure estimate of the previous pass
        pm_d = 0.5 * (pe_d[:-1] + pe_d[1:])
        if _ == 0:
            Dw = np.zeros_like(pe_d)
        pm_full = pm_d + 0.5 * (Dw[:-1] + Dw[1:])
        qv = np.clip(_interp_lnp(np.log(pm_full), lnpc, qv_g), 0.0, None)              # lnpc ascends top -> bottom
        qw = np.concatenate([(dn[1:, None] * qv[:-1] + dn[:-1, None] * qv[1:]) / (dn[:-1, None] + dn[1:, None]), qv[-1:]], 0)
        Mw = gr['c1w'][1:, None] * mu[None] + gr['c2w'][1:, None]
        Dw = np.zeros((nz + 1, N))
        for k in range(nz, 0, -1):
            Dw[k - 1] = Dw[k] + dnw[k] * qw[k - 1] * Mw[k - 1]
        mu = ps_r - pt - Dw[0]
    pe_d = Bw[:, None] * mu[None] + (ew - Bw)[:, None] * (r3d.P0 - pt) + pt
    pe_full = pe_d + Dw
    # level heights: T interpolated linearly in ln p to each regional layer (below the lowest global layer centre: the
    # 6.5 K/km standard lapse), then integrated hydrostatically up from the regional ground with virtual temperature, as
    # WRF real.exe. (Interpolating the global HEIGHTS linearly in ln p gave each regional layer the global layer's mean
    # lapse: +-0.5-1.8 K level-to-level errors in the synthetic check, 15 Dec.)
    lo_, hi_ = pe_full[:-1], pe_full[1:]
    pm_f = (lo_ - hi_) / np.log(lo_ / hi_)
    Tr = _interp_lnp(np.log(pm_f), lnpT, T)
    deep = pm_f > pc_g[-1][None]
    Tr = np.where(deep, T[-1][None] * (pm_f / pc_g[-1][None]) ** (RD * GAMMA_STD / G), Tr)
    qr = qv / (1 + qv)
    dze = RD * Tr * (1 + 0.608 * qr) / G * np.log(lo_ / hi_)
    ze = np.concatenate([hs[None], hs[None] + np.cumsum(dze, axis=0)], 0)
    M_ = gr['c1'][:, None] * mu[None] + gr['c2'][:, None]
    sh = lambda a: np.moveaxis(a.reshape(a.shape[0], nx, ny), 0, -1)       # [K, N] -> [nx, ny, K]
    phi = G * sh(ze); qv3 = sh(qv); mu2 = mu.reshape(nx, ny)
    # winds at the faces: horizontal interpolation to the face points, vertical to the face's mean full pressure
    mp_lat_u = LAT; mp_lon_u = LON + 0.5 * (LON[1, 0] - LON[0, 0])
    mp_lat_v = (np.broadcast_to(latv[None, :], LAT.shape) if latv is not None else LAT + 0.5 * (LAT[0, 1] - LAT[0, 0])); mp_lon_v = LON
    out_w = {}
    pm_full3 = sh(0.5 * (pe_full[:-1] + pe_full[1:]))
    for nm, key, la, lo, avg in (('U', 'u', mp_lat_u, mp_lon_u, r3d.avx), ('V', 'v', mp_lat_v, mp_lon_v, r3d.avy)):
        Hf = bilinear(C['lat_v'] if nest and key == 'v' else C['lat'], C['lon_u'] if nest and key == 'u' else C['lon'], np.swapaxes(C[key], -1, -2), la, lo).reshape(L, N)
        psf_ = bilinear(C['lat'], C['lon'], np.swapaxes(C['ps'], -1, -2), la, lo).reshape(N)
        if nest:
            pbf = bilinear(C['lat'], C['lon'], np.swapaxes(C['pb3'], -1, -2), la, lo).reshape(L + 1, N); lpc_f = np.log(0.5 * (pbf[1:] + pbf[:-1]))
        else: lpc_f = np.log(np.maximum(0.5 * ((Ak[:-1] + Ak[1:])[:, None] + (Bk[:-1] + Bk[1:])[:, None] * psf_[None]), 1e-3))
        pf_t = np.asarray(avg(jnp.asarray(pm_full3)))                # full pressure at the face (mean of the two columns)
        val = _interp_lnp(np.log(pf_t.reshape(N, nz).T), lpc_f, Hf)
        if vortex is not None: val = vi1.face_wind(vx, val, la, lo, pf_t.reshape(N, nz).T, key)
        if v2x is not None: val = vi2.core_wind(v2x, val, la, lo, pf_t.reshape(N, nz).T, key)
        out_w[key] = sh(val)
    s = dict(mu=jnp.asarray(mu2 - gr['mub']), phi=jnp.asarray(phi - gr['phib']), W=jnp.zeros((nx, ny, nz + 1)),
             Qv=jnp.asarray(sh(M_) * qv3))
    _, Mu, Mv, _ = r3d.masses(s['mu'], gr)
    s['U'] = Mu * jnp.asarray(out_w['u']) / r3d.m3(gr); s['V'] = Mv * jnp.asarray(out_w['v']) / r3d.m3(gr, 'm_v')
    s['Th'] = jnp.zeros((nx, ny, nz))
    s = R4.moist_rebalance(s, gr)
    return s, dict(ps_r=ps_r.reshape(nx, ny), ps_g=ps_g.reshape(nx, ny), T_h=H['T'], q_h=H['q'], u_h=H['u'], v_h=H['v'],
                   pc_g=pc_g.reshape(L, nx, ny), zs_g=zs_g.reshape(nx, ny), **({'vi2': dict(v2info, ue=v2x['ue'], vm=v2x['vm'])} if v2x is not None else {}))


# ---------------------------------------------------------------- digital-filter initialisation (R5 ST-2 fix, registered 16 Dec 02:16 IST)
PROG = ('mu', 'U', 'V', 'W', 'Th', 'phi', 'Qv')


def lanczos_weights(N, dt, tc):
    """2N+1 weights of a Lanczos-windowed low-pass filter (cut-off period tc s, step dt s), Lynch & Huang (1994)."""
    n = np.arange(-N, N + 1); th = 2 * np.pi * dt / tc
    h = np.where(n == 0, th / np.pi, np.sin(n * th) / (np.pi * np.where(n == 0, 1, n)))
    sig = np.where(n == 0, 1.0, np.sin(n * np.pi / (N + 1)) / (n * np.pi / (N + 1) + (n == 0)))
    w = h * sig
    return w / w.sum()


def _reverse(s):
    out = dict(s)
    for k in ('U', 'V', 'W'):
        out[k] = -s[k]
    for b in ('B0', 'B1'):
        if b in s:
            out[b] = dict(s[b], U=-s[b]['U'], V=-s[b]['V'], W=-s[b]['W'])
    return out


def _filtered_run(gr, s, dt, ns, w):
    """integrate len(w)-1 steps from s, return sum_n w_n s_n over the prognostic fields (other entries from the start)."""
    stepper = r3d.make_stepper(gr, dt, ns)
    acc = {k: w[0] * s[k] for k in PROG if k in s}

    def body(n, X):
        st, ac = X
        st = stepper(st)
        wn = jnp.asarray(w)[n]
        return st, {k: ac[k] + wn * st[k] for k in ac}
    _, acc = jax.jit(lambda X: jax.lax.fori_loop(1, len(w), body, X))((s, acc))
    out = dict(s); out.update(acc)
    return out


def tdfi(gr, s, dt, ns, span=3600.0, tc=3600.0):
    """twice-DFI (WRF dfi_opt = 3), adiabatic: backward over `span` (time reversal: velocities and f reversed), filtered
    to -span/2; forward over `span` from there, filtered to the start time. gr must carry no physics; boundaries as in s."""
    N = int(round(span / dt / 2)); w = lanczos_weights(N, dt, tc)
    grb = dict(gr)
    if gr.get('f') is not None:
        grb['f'] = -np.asarray(gr['f'])
    sb = _filtered_run(grb, _reverse(s), dt, ns, w)
    sm = _reverse(sb)                                               # filtered state at -span/2
    sf = _filtered_run(gr, sm, dt, ns, w)                           # filtered state at the start time
    return sf


# ---------------------------------------------------------------- boundary data from the global run (step 5.4)
def global_lbc(M, state, carry, hours, box=(70.0, 97.0, 0.0, 25.0), every=1):
    """run the global model (full physics, exactly M.run's step: dynamics, surface, clouds) for `hours` and return the box
    columns T, q, u, v [n, L, X, Y] and ps [n, X, Y] at every `every`-th global step (n = 0 is the start), float32,
    plus lon, lat, Ak, Bk, zs and the step length (s). Spec: boundaries saved every global step (20 min)."""
    from dinosaur import spherical_harmonic
    hor = M.coords.horizontal
    ix = np.where((M.lon >= box[0]) & (M.lon <= box[1]))[0]; iy = np.where((M.lat >= box[2]) & (M.lat <= box[3]))[0]
    crop = lambda a: a[..., ix[0]:ix[-1] + 1, iy[0]:iy[-1] + 1]

    def cols(st, cr=None):
        u, v = spherical_harmonic.vor_div_to_uv_nodal(hor, st.vorticity, st.divergence)
        T = (hor.to_nodal(st.temperature_variation) + M.ref_t[:, None, None]) / M.K
        ps = jnp.exp(hor.to_nodal(st.log_surface_pressure))[0] / M.PA
        o = dict(T=crop(T).astype(jnp.float32), q=crop(st.tracers['specific_humidity']).astype(jnp.float32),
                 u=crop(u / M.MPS).astype(jnp.float32), v=crop(v / M.MPS).astype(jnp.float32), ps=crop(ps).astype(jnp.float32))
        if cr is not None:                                          # land / sea surface (R5 5.6 check LS-2)
            o.update(tl=crop(cr['tl']).astype(jnp.float32), sst=crop(cr['sst']).astype(jnp.float32),
                     rain=crop(cr['rain']).astype(jnp.float32))                       # accumulated rain (R5b rain comparison)
        return o

    if os.environ.get('R5_PERT'):                                     # NOI-1 (27 Dec): tiny random temperature noise at the start (chance test), default off
        import dataclasses
        _n = np.random.default_rng(1000 + int(os.environ['R5_PERT'])).normal(0.0, 0.2, hor.to_nodal(state.temperature_variation).shape)
        state = dataclasses.replace(state, temperature_variation=state.temperature_variation + hor.to_modal(jnp.asarray(_n * M.K, state.temperature_variation.dtype)))
    def one(c, _):
        st, cr = c; M._carry = cr; st2 = M.step(st); cr2 = M.surface(st2, cr); st2, cr2 = M.cloud_apply(st2, cr2); return (st2, cr2), None

    def block(c, _):
        c, _ = jax.lax.scan(one, c, None, length=every); return c, cols(c[0], c[1])
    nout = int(round(hours * 3600 / M.dt_s / every))
    n6 = max(int(round(6 * 3600 / M.dt_s / every)), 1)               # 2 Jan (PKGB): run in pieces of 6 h and STOP when values break, no GPU time on a broken run
    f = jax.jit(lambda s, c, n: jax.lax.scan(block, (s, c), None, length=n), static_argnums=2)
    carry = dict(carry, doy0=jnp.float32(M.doy0), utc0=jnp.float32(M.utc0)); first = jax.jit(cols)(state, carry)
    sc, parts, left = (state, carry), [], nout
    while left > 0:
        n = min(n6, left); sc, tr = f(*sc, n); parts.append({k: np.asarray(v) for k, v in tr.items()}); left -= n
        if not np.isfinite(parts[-1]['ps']).all():
            print('STOPPED: values broke (not finite) within', round((nout - left) * every * M.dt_s / 3600, 1), 'h of the global run', flush=True); break
    out = {k: np.concatenate([np.asarray(first[k])[None]] + [q[k] for q in parts], 0) for k in first}
    one_ = jnp.ones((1, 1))
    Ak = np.asarray(M.pres(0.0 * one_)[2], np.float64)[:, 0, 0]; Bk = (np.asarray(M.pres(1e5 * one_)[2], np.float64)[:, 0, 0] - Ak) / 1e5
    out.update(lon=np.asarray(M.lon)[ix[0]:ix[-1] + 1], lat=np.asarray(M.lat)[iy[0]:iy[-1] + 1], Ak=Ak, Bk=Bk,
               zs=np.asarray(M.zs, np.float64)[ix[0]:ix[-1] + 1, iy[0]:iy[-1] + 1], dt=float(M.dt_s * every),
               land=np.asarray(M.land)[ix[0]:ix[-1] + 1, iy[0]:iy[-1] + 1])
    for k in ('w', 'ts'):                                            # start land state (R5 5.6)
        if k in carry: out[k + '0'] = np.asarray(carry[k], np.float32)[..., ix[0]:ix[-1] + 1, iy[0]:iy[-1] + 1]
    return out


def lbc_columns(LB, n):
    """the n-th saved global columns of global_lbc() in the global_cols() layout (for to_regional)."""
    if 'nest_dir' in LB: import r5_nest; return r5_nest.columns(LB, n)
    C = {k: np.asarray(LB[k][n], np.float64) for k in ('T', 'q', 'u', 'v', 'ps')}
    C['pb'] = LB['Ak'][:, None, None] + LB['Bk'][:, None, None] * C['ps'][None]
    C.update(zs=LB['zs'], lon=LB['lon'], lat=LB['lat'], Ak=LB['Ak'], Bk=LB['Bk'])
    return C



# ---------------------------------------------------------------- land start from the global carry (R5 5.6, registered 16 Dec 03:40 IST)
def masked_bilinear(lat_s, lon_s, F, valid, LAT, LON):
    """bilinear from the valid source points only (F, valid [..., X, Y] global layout); NaN where no valid point is near."""
    sw = lambda a: np.swapaxes(np.asarray(a, float), -1, -2)
    a = bilinear(lat_s, lon_s, sw(np.where(valid, F, 0.0)), LAT, LON); c = bilinear(lat_s, lon_s, sw(valid.astype(float)), LAT, LON)
    return np.where(c > 1e-3, a / np.where(c > 1e-3, c, 1.0), np.nan)


def land_from_global(G, gr, LAT, LON, T_low, bucket_m):
    """9 km land start from global carry fields G (lat, lon, land, tl, w, ts [4,X,Y] optional, sst): land fields from global
    land points, SST from global sea points; gaps: tl = 9 km lowest-level air temperature, w = 60 % bucket, SST = plain bilinear."""
    lg = np.asarray(G['land'], bool); sea_g = (~lg) & (np.asarray(G['sst']) > 0)
    # gaps (9 km land with no global land point near: coasts, small islands): the NEAREST global land point's value
    # (LS-1 attempt 2, 16 Dec 03:55: the first design filled tl with the 9 km air temperature, which can fall outside
    # the global land range and failed LS-1)
    GLO, GLA = np.meshgrid(np.asarray(G['lon'], float), np.asarray(G['lat'], float), indexing='ij')
    gl_pts = np.stack([GLO[lg], GLA[lg]], 1)

    def fill(R, F):
        bad = ~np.isfinite(R)
        if bad.any():
            q = np.stack([LON[bad], LAT[bad]], 1)
            dd = ((q[:, None, 0] - gl_pts[None, :, 0]) * np.cos(np.radians(q[:, None, 1]))) ** 2 + (q[:, None, 1] - gl_pts[None, :, 1]) ** 2
            R = R.copy(); R[bad] = np.asarray(F, float)[lg][np.argmin(dd, axis=1)]
        return R
    tl = fill(masked_bilinear(G['lat'], G['lon'], G['tl'], lg, LAT, LON), G['tl'])
    out = dict(tl=tl)
    if G.get('w') is not None:
        out['w'] = fill(masked_bilinear(G['lat'], G['lon'], G['w'], lg, LAT, LON), G['w'])
    if G.get('ts') is not None:
        out['ts'] = np.stack([fill(masked_bilinear(G['lat'], G['lon'], G['ts'][i], lg, LAT, LON), G['ts'][i]) for i in range(G['ts'].shape[0])])
    sst = masked_bilinear(G['lat'], G['lon'], G['sst'], sea_g, LAT, LON)
    plain = bilinear(G['lat'], G['lon'], np.swapaxes(np.asarray(G['sst'], float), -1, -2), LAT, LON)
    out['sst'] = np.where(np.isfinite(sst), sst, plain)
    if G.get('z0') is not None: out['z0'] = np.exp(fill(masked_bilinear(G['lat'], G['lon'], np.log(G['z0']), lg, LAT, LON), np.log(G['z0'])))   # HR-Z0: log-mean
    out['n_gap_tl'] = int((~np.isfinite(masked_bilinear(G['lat'], G['lon'], G['tl'], lg, LAT, LON)) & gr['land']).sum())
    return out


# ---------------------------------------------------------------- HR-IC (21 Dec): 9 km start from ERA5 0.25 deg / 37 levels
def hric_columns(path, t0, nlay=60, ptop=100.0):
    """global_cols()-layout columns from the hric_fields.npz analysis at time t0 ('%Y-%m-%dT%H'), on nlay hybrid-sigma layers
    (pure sigma, interfaces packed toward the ground, top ptop Pa): T, q, u, v interpolated linearly in ln p from the 37 ERA5
    pressure levels to each column's layer pressures; ps and terrain from the same analysis. to_regional() then does the
    horizontal interpolation and the move to the 9 km terrain exactly as for the global columns."""
    Z = np.load(path); ti = list(Z['times']).index(t0)
    v3 = list(Z['v3']); v2 = list(Z['v2']); lev = np.asarray(Z['levs'], float) * 100.0           # Pa, top first
    f3 = np.asarray(Z['f3'][ti], np.float64); f2 = np.asarray(Z['f2'][ti], np.float64)
    lat = np.asarray(Z['lats'], float); lon = np.asarray(Z['lons'], float)
    if lat[0] > lat[-1]: lat = lat[::-1]; f3 = f3[..., ::-1, :]; f2 = f2[..., ::-1, :]
    sw = lambda a: np.swapaxes(a, -1, -2)                                                     # [.., lat, lon] -> [.., lon, lat]
    ps = sw(f2[v2.index('surface_pressure')]); zs = sw(f2[v2.index('geopotential_at_surface')]) / 9.80665
    x = np.linspace(0.0, 1.0, nlay + 1); sig = x ** 1.6                                         # interface sigma, finer near the ground
    Ak = ptop * (1.0 - sig); Bk = sig                                                         # p = Ak + Bk ps: top ptop, ground ps
    pb = Ak[:, None, None] + Bk[:, None, None] * ps[None]; pc = 0.5 * (pb[:-1] + pb[1:])
    lp = np.log(lev); C = dict(ps=ps, zs=zs, lon=lon, lat=lat, Ak=Ak, Bk=Bk, pb=pb)
    lpc = np.log(pc)
    for key, nm in (('T', 'temperature'), ('q', 'specific_humidity'), ('u', 'u_component_of_wind'), ('v', 'v_component_of_wind')):
        F = sw(f3[v3.index(nm)])                                                              # [37, lon, lat]
        k1 = np.clip((lp[:, None, None, None] < lpc[None]).sum(0), 1, len(lev) - 1); k0 = k1 - 1
        a0 = np.take_along_axis(F, k0, 0); a1 = np.take_along_axis(F, k1, 0)
        w = np.clip((lpc - lp[k0]) / (lp[k1] - lp[k0]), 0.0, 1.0)
        C[key] = a0 + w * (a1 - a0)
    C['q'] = np.maximum(C['q'], 0.0)
    return C


def hric_land(path, t0, bucket_m, porosity=0.45):
    """HR-LAND (21 Dec): land_from_global()-style source fields from the 0.25 deg ERA5 analysis (hric_fields.npz) at t0:
    tl = skin temperature, w = clip(soil water layer 1 / porosity, 0, 1) x bucket (kg m-2, the landinit.py mapping),
    ts = soil temperature levels 1-4. Returned in the global-carry layout [X(lon), Y(lat)] with lon/lat 1-D."""
    Z = np.load(path); ti = list(Z['times']).index(t0); v2 = list(Z['v2']); f2 = np.asarray(Z['f2'][ti], np.float64)
    lat = np.asarray(Z['lats'], float); lon = np.asarray(Z['lons'], float)
    if lat[0] > lat[-1]: lat = lat[::-1]; f2 = f2[:, ::-1, :]
    sw = lambda a: np.swapaxes(a, -1, -2); g = lambda n: sw(f2[v2.index(n)])
    land = g('land_sea_mask') > 0.5
    w = np.clip(g('volumetric_soil_water_layer_1') / porosity, 0.0, 1.0) * bucket_m * 1000.0
    ts = np.stack([g(f'soil_temperature_level_{i}') for i in (1, 2, 3, 4)])
    out = dict(lat=lat, lon=lon, land=land, tl=g('skin_temperature'), w=w, ts=ts, sst=np.where(land, 0.0, np.nan_to_num(g('sea_surface_temperature'))))
    if 'forecast_surface_roughness' in v2: out['z0'] = np.clip(g('forecast_surface_roughness'), 1e-4, 3.0)   # HR-Z0 (21 Dec), m
    return out
