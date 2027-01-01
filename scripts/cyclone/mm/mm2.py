import functools, dataclasses
"""MEGAM - Multi-scale Engine for Global Atmospheric Modelling (Sridhar & Adhitya). Core atmosphere model."""
"""Our moist multi-level global model, version 2.
Dynamics: Dinosaur (Google Research's open-source spectral core): hydrostatic primitive equations on 32 terrain-following
levels over the whole globe, semi-Lagrangian transport (moisture carried on the grid, kept positive), 30-min steps.
Physics (ours, column by column; SI units inside):
  surface layer   - bulk fluxes with sea roughness from the wind (Charnock, high-wind drag cap) and stability (Louis);
                    land: soil temperature and a soil-moisture bucket; ocean: mixed layer that cools under strong wind
  boundary layer  - K-profile mixing up to a diagnosed boundary-layer height (Richardson number), implicit solver
  convection      - Betts-Miller-Janjic type: deep convection relaxes toward a moist-adiabatic reference with cloud-
                    efficiency humidity, energy conserved; shallow convection mixes; convective momentum mixing
  condensation    - saturation adjustment; rain falls and partly re-evaporates in dry air below (dry-air effect)
  radiation       - gray two-stream long-wave with water vapour and cloud; short-wave with the real sun position
                    (day-night cycle), water-vapour absorption and cloud reflection; stratosphere held near its start
  storm start     - optional balanced Holland vortex at the observed position and strength (replaces the coarse analysis vortex)
  model noise     - optional SPPT-like multiplier on the physics tendencies (ensemble members)
No forecast model and no past-storm statistics: the starting analysis, the sea temperature and the equations."""
import math, functools, numpy as np, jax, jax.numpy as jnp
from scipy.interpolate import RegularGridInterpolator as RGI
from scipy import ndimage as ndi
from ocean import step as ocean_step, profile_from_clim
import os as _os, sys as _sys                                                     # stage 2 ocean (scripts/ocean3d)
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..', '..', 'ocean3d'))
try:
    import currents as ocur, rgo as orgo
except Exception:                                                                 # ocean3d optional
    ocur = orgo = None
import radcloud
import cloudtop                                   # D2 cloud-top entrainment (numpy / jax)
import cloudsrc                                   # cloud source following the air (cld_src, 23 Dec)
import evapifs                                    # rain re-evaporation, IFS form (numpy / jax)
import bl_ifs
import ifs_phys2                                  # v2 (22 Dec, phys_ifs 2; docs/agents/ifs2.md)
import ifs_phys                                   # IFS Cy50r1 convection package (phys_ifs, 11 Nov; docs/ifs_package.md)
import landinit                                   # starting land state from analysed soil fields (numpy; test_land_init.py)
from dinosaur import coordinate_systems, spherical_harmonic, sigma_coordinates, primitive_equations, scales, time_integration, filtering, vertical_interpolation, hybrid_coordinates
# 10 Nov 2026: same arithmetic on every GPU. Dinosaur picks 6-pass bfloat16 emulation (BF16_BF16_F32_X6) for its float32
# spectral transforms on Ampere+ GPUs (A100) but true float32 (Precision.HIGHEST) on the T4 and CPU. On the E2E A100 that
# path needed Triton GEMM (failed with deterministic ops) and, with Triton off, gave day-1 z500 +10 m on all 19 starts.
# Telling Dinosaur the GPU has no bf16 dot algorithms makes it use HIGHEST, exactly as on the T4: no change on T4 / CPU.
from dinosaur import jax_numpy_utils as _dju
_dju._gpu_supports_bf16_dot_algorithms = lambda: False
units = scales.units
G, RD, RV, CP, LV, SB, KARM = 9.80616, 287.04, 461.5, 1004.6, 2.5e6, 5.67e-8, 0.4; KAP = RD / CP
def sigma_bounds(n=32):
    """n (int): the original spacing. 'tpNN' (str): NN levels packed near the tropopause (~170 hPa), the boundary layer
    and the model top (ECMWF-style), so the 100-300 hPa band and the lowest km get thin layers."""
    if isinstance(n, str) and n.startswith('tp'):
        m = int(n[2:]); s = np.linspace(0, 1, 20001)
        dens = 1.0 + 1.3 * np.exp(-((s - 0.17) / 0.08) ** 2) + 1.5 * np.exp(-((1 - s) / 0.08) ** 2) + 1.0 * np.exp(-(s / 0.05) ** 2)
        cum = np.concatenate([[0], np.cumsum(0.5 * (dens[1:] + dens[:-1]) * np.diff(s))]); cum /= cum[-1]
        return np.interp(np.linspace(0, 1, m + 1), cum, s).astype(np.float32)
    e = np.linspace(0, 1, n + 1); return (0.6 * e + 0.4 * (1 - (1 - e) ** 2)).astype(np.float32)
SND_LEVS = (1000, 975, 950, 925, 900, 850, 800, 750, 700, 650, 600, 550, 500, 450, 400, 350, 300, 250, 200, 150, 100)   # sounding levels (hPa) for the map viewer
# IFS/TESSEL vegetation table (ECMWF IFS documentation Part IV Table 8.1; same values in the ERA5 vegetation-type table):
# minimum stomatal resistance r_s,min (s/m) and g_D (hPa-1, high vegetation only) by ERA5 vegetation type 1..20
VEG_RSMIN = {1: 180, 2: 110, 3: 500, 4: 500, 5: 175, 6: 240, 7: 100, 8: 250, 9: 80, 10: 180, 11: 150, 13: 240, 16: 225, 17: 225, 18: 250, 19: 175, 20: 150}
VEG_GD = {3: 0.03, 4: 0.03, 5: 0.03, 6: 0.03, 18: 0.03, 19: 0.03}
def load_veg(path, LA, LO, month):
    """ERA5 vegetation (veg_static.npz from release era5-cases, built by cyc_veg.py): low/high vegetation type, cover and the
    month's LAI to the model grid (nearest point) -> r_s,min / LAI per tile, g_D, covers (land_rc, 22 Nov)."""
    cands = ([path] if path else []) + ['/kaggle/working/veg_static.npz', '/tmp/claude-0/in/veg_static.npz',
                                        _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), 'data', 'veg_static.npz'), 'veg_static.npz']
    fn = next((c for c in cands if c and _os.path.exists(c)), None)
    if fn is None: raise FileNotFoundError('land_rc: veg_static.npz not found')
    Z = np.load(fn); la, lo = np.asarray(Z['lats']), np.asarray(Z['lons']) % 360
    i = np.clip(np.round((LA - la[0]) / (la[1] - la[0])).astype(int), 0, len(la) - 1)
    j = np.clip(np.round((LO % 360 - lo[0]) / (lo[1] - lo[0])).astype(int), 0, len(lo) - 1)
    m = int(month) - 1
    tvl = np.asarray(Z['tvl'])[i, j].astype(int); tvh = np.asarray(Z['tvh'])[i, j].astype(int)
    cvl = np.clip(np.nan_to_num(np.asarray(Z['cvl'])[i, j]), 0, 1); cvh = np.clip(np.nan_to_num(np.asarray(Z['cvh'])[i, j]), 0, 1)
    tot = np.maximum(cvl + cvh, 1.0); cvl, cvh = cvl / tot, cvh / tot
    lail = np.maximum(np.nan_to_num(np.asarray(Z['lail'])[m][i, j]), 0.1); laih = np.maximum(np.nan_to_num(np.asarray(Z['laih'])[m][i, j]), 0.1)
    rsl = np.vectorize(lambda k: VEG_RSMIN.get(int(k), 150.0))(tvl); rsh = np.vectorize(lambda k: VEG_RSMIN.get(int(k), 250.0))(tvh)
    gdh = np.vectorize(lambda k: VEG_GD.get(int(k), 0.0))(tvh)
    print('land_rc: %s month %d  mean cover low %.2f high %.2f' % (fn, month, cvl.mean(), cvh.mean()), flush=True)
    f = lambda x: jnp.asarray(x, jnp.float32)
    return dict(rl=f(rsl / lail), rh=f(rsh / laih), gd=f(gdh), cvl=f(cvl), cvh=f(cvh))
def fill_lnp(X, levs, pw, old, cubic=True):
    """X [lev, ...] on pressure levels levs (hPa, rising) -> model pressures pw (hPa) in ln p; cubic spline or linear. Outside the levels: the old value."""
    from scipy.interpolate import CubicSpline
    lp = np.log(np.asarray(levs, float)); lw = np.log(np.maximum(pw, 1e-3)); k = np.clip(np.searchsorted(lp, lw.ravel()).reshape(lw.shape) - 1, 0, len(lp) - 2)
    g = lambda a, j: np.take_along_axis(a, j, 0); h = lp[k + 1] - lp[k]; t = (lw - lp[k]) / h; a0, a1 = g(X, k), g(X, k + 1)
    if cubic:
        D = CubicSpline(lp, X, axis=0, bc_type='natural').derivative()(lp); d0, d1 = g(D, k), g(D, k + 1)
        r = (2 * t**3 - 3 * t**2 + 1) * a0 + (t**3 - 2 * t**2 + t) * h * d0 + (3 * t**2 - 2 * t**3) * a1 + (t**3 - t**2) * h * d1
    else: r = a0 + t * (a1 - a0)
    return np.where((lw >= lp[0]) & (lw <= lp[-1]), r, old)
def load_landmap(path, LA, LO, month, z0d, albd, mode=1):
    """land_map 1 (30 Dec, LAND-6): monthly ERA5 maps of land roughness and albedo (scripts/era5_landmap.py, years 2016-2020) instead of one value for all
    land. mode 1 both, 2 roughness only, 3 albedo only. Bilinear; roughness in its logarithm."""
    from scipy.interpolate import RegularGridInterpolator as _RI
    cands = ([path] if path else []) + ['/kaggle/working/landmap.npz', _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), 'data', 'landmap.npz')]
    Z = np.load(next(c for c in cands if c and _os.path.exists(c))); m = int(month) - 1; lo = np.r_[Z['lons'], 360.0]
    f = lambda a: _RI((Z['lats'], lo), np.c_[a, a[:, :1]])(np.stack([LA, LO % 360], -1))
    z0 = np.exp(f(np.log(np.clip(Z['z0'][m], 1e-3, 3.0)))) if mode in (1, 2) else np.full(np.shape(LA), z0d); al = np.clip(f(Z['alb'][m]), 0.05, 0.85) if mode in (1, 3) else np.full(np.shape(LA), albd)
    return dict(z0=jnp.asarray(z0, jnp.float32), alb=jnp.asarray(al, jnp.float32))
def load_gwd(path, LA, LO):
    """Sub-grid orography (ARCO ERA5, 0.5 deg: geo_gwd.npz from release era5-cases) to the model grid (nearest point):
    mu = std dev of filtered sub-grid orography (m), gam = anisotropy, the = angle of the principal axis (rad), slo = slope."""
    cands = [path] if path else []
    cands += ['/kaggle/working/geo_gwd.npz', _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), 'data', 'geo_gwd.npz'), 'geo_gwd.npz']
    fn = next((c for c in cands if c and _os.path.exists(c)), None)
    if fn is None: print('gwd: geo_gwd.npz not found - drag OFF', flush=True); return None
    Z = np.load(fn); la, lo = np.asarray(Z['lat']), np.asarray(Z['lon']) % 360
    i = np.clip(np.searchsorted(-la, -LA), 0, len(la) - 1) if la[0] > la[-1] else np.clip(np.searchsorted(la, LA), 0, len(la) - 1)
    j = np.clip(np.round((LO % 360 - lo[0]) / (lo[1] - lo[0])).astype(int), 0, len(lo) - 1)
    g = lambda k: jnp.asarray(np.nan_to_num(np.asarray(Z[k])[i, j]), jnp.float32)
    out = dict(mu=g('standard_deviation_of_filtered_subgrid_orography'), gam=jnp.clip(g('anisotropy_of_sub_gridscale_orography'), 0.05, 1.0),
               the=g('angle_of_sub_gridscale_orography'), slo=jnp.clip(g('slope_of_sub_gridscale_orography'), 0.0, 0.2))
    print('gwd: loaded', fn, 'mu max', float(out['mu'].max()), flush=True); return out
def gwd_tend(gw, u, v, T, p, zc, ps, dsig, dt, Gw=1.0, Cb=1.0):
    """Lott & Miller (1997) as in IFS: (1) blocking - below the blocking height Zb the flow goes around the mountains and
    is decelerated (implicit); (2) gravity waves launched by the unblocked part of the mountains carry a stress upward that
    is deposited where the waves saturate (stress limited by rho U^3 / N) or reach a critical level (wind turns or stops).
    u, v, T, p, zc [L, X, Y] (level 0 = top); returns du, dv (m/s per s)."""
    mu = gw['mu']; gam = gw['gam']; slo = gw['slo']; on = mu > 50.0
    Hm = 2.0 * mu                                                                               # sub-grid peaks ~2 std dev above the mean
    th = T * (ps / p) ** KAP; rho = p / (RD * T)
    lay = (zc <= jnp.maximum(Hm, zc[-2])[None]); wl = lay * dsig                                   # low-level layer (at least 2 levels)
    sw = jnp.maximum(wl.sum(0), 1e-6); uL = (u * wl).sum(0) / sw; vL = (v * wl).sum(0) / sw; rL = (rho * wl).sum(0) / sw
    UL = jnp.sqrt(uL ** 2 + vL ** 2) + 1e-3; ex = uL / UL; ey = vL / UL
    ktop = jnp.argmax(lay, axis=0)                                                              # top level of the low-level layer
    thT = jnp.take_along_axis(th, ktop[None], 0)[0]; zT = jnp.take_along_axis(zc, ktop[None], 0)[0]
    NL = jnp.sqrt(jnp.maximum(G / th[-1] * (thT - th[-1]) / jnp.maximum(zT - zc[-1], 10.0), 1e-6))
    psi = gw['the'] - jnp.arctan2(vL, uL); c2 = jnp.cos(psi) ** 2; s2 = jnp.sin(psi) ** 2
    B = 1 - 0.18 * gam - 0.04 * gam ** 2; C = 0.48 * gam + 0.3 * gam ** 2; geo = B * c2 + C * s2
    Zb = jnp.where(on, jnp.maximum(Hm - 0.5 * UL / NL, 0.0), 0.0)                              # blocking height (critical inverse Froude 0.5)
    r = (c2 + gam * s2) / (gam * c2 + s2)
    fb = Cb * jnp.maximum(2 - 1 / r, 0.0) * slo / (2 * jnp.maximum(mu, 1.0)) * geo * 0.5
    a = fb[None] * jnp.sqrt(jnp.maximum(Zb[None] - zc, 0.0) / (zc + jnp.maximum(mu, 1.0)[None])) * jnp.sqrt(u ** 2 + v ** 2)
    dub = -u * a / (1 + dt * a); dvb = -v * a / (1 + dt * a)                                   # blocked-flow drag (implicit, never reverses the wind)
    Heff = jnp.where(on, jnp.minimum(Hm, 0.5 * UL / NL), 0.0)                                 # mountain height seen by the waves
    k = slo / (4 * jnp.maximum(mu, 1.0))
    tau0 = Gw * rL * NL * UL * Heff ** 2 * k * geo                                              # launched wave stress (N/m2)
    N = jnp.sqrt(jnp.maximum(G / th * jnp.gradient(th, axis=0) / jnp.minimum(jnp.gradient(zc, axis=0), -1.0), 1e-6))   # both gradients negative (level 0 = top)
    Up = u * ex[None] + v * ey[None]
    tsat = jnp.where(Up > 0.5, Gw * rho * Up ** 3 / N * k[None] * 0.25 * geo[None], 0.0)          # saturation stress (inverse Froude 0.5); 0 at a critical level
    prof = jnp.where(lay, tau0[None], jnp.minimum(tsat, tau0[None]))
    prof = jax.lax.cummin(prof[::-1], axis=0)[::-1]                                            # stress can only decrease upward
    dtau = jnp.concatenate([prof[:1], prof[1:] - prof[:-1]], 0) * (~lay)                       # deposited in each level above the layer (top keeps the rest)
    acc = jnp.clip(G * dtau / (dsig * ps), 0.0, 1e-3)                                            # m/s2, capped at ~86 m/s per day
    acc = jnp.minimum(acc, jnp.maximum(Up, 0.0) / dt)                                           # never reverse the projected wind in one step
    return dub - acc * ex[None], dvb - acc * ey[None]
def qsat(T, p):
    es = 611.2 * jnp.exp(17.67 * (T - 273.15) / (T - 29.65)); return 0.622 * es / jnp.maximum(p - 0.378 * es, 1.0)
def relax(x, ref, tau, dt):                       # stable relaxation over one step, returned as a rate
    return (ref - x) * (1.0 - jnp.exp(-dt / tau)) / dt
def tridiag(a, b, c, d):
    """Thomas algorithm along axis 0 (levels); a: sub, b: main, c: super diagonals."""
    def fwd(carry, x):
        cp_, dp_ = carry; ai, bi, ci, di = x; den = bi - ai * cp_; cn = ci / den; dn = (di - ai * dp_) / den; return (cn, dn), (cn, dn)
    z = jnp.zeros_like(b[0]); _, (C, D) = jax.lax.scan(fwd, (z, z), (a, b, c, d))
    def bwd(xn, x):
        ci, di = x; xi = di - ci * xn; return xi, xi
    _, X = jax.lax.scan(bwd, z, (C[::-1], D[::-1])); return X[::-1]
DEFAULTS = dict(rh_deep=0.8, tau_deep=2400.0, tau_shallow=3600.0, tau_cmt=6 * 3600.0, k_evap=2e-5, ck=1.2e-3, charnock=0.018, cd_cap=2.4e-3,
                z0_land=0.1, cap_land=2e5, bucket=0.15, alb_sea=0.07, alb_land=0.2, k_wv=0.1, k_dry=2.2e-4, k_cld=0.08, k_sw=0.012,
                h_ml=40.0, ent=0.6, tau_strat=15 * 86400.0, sponge=86400.0, sst_off=0.0, sppt=0.0, sppt_seed=0, gust=1.0, sppt_on=None,
                conv='mf', entr=1.5e-4, mf_cap=0.3, mf_closure='cape', rad='radcloud', rad_every=2,
                mf_kick_t=0.5, mf_kick_q=0.0005, mf_org=0.0, mf_wup=0.0, mf_dd=0.5, shallow='mse', sh_top=0.0, bmj_dt=0.5, rad_prm=None, bmj_ice=0.0, ck_z=0.5, sh_taper=0.0, pbl_tm=0.0, sh_trig=0.0, sh_clos=0.0, ev_frac=0.3, mf_wke=0.0, rad_top=0.12, mf_capdp=0.0, sp_quad=0.0, sp_top=0.05, src_dp=0.0, mf_dmin=25000.0, sh_dtop=0.0, sh_cap=0.0, sh_mflux=0.0, cmt_mf=0.0, cmt_cu=0.7, cld_pdf=0.0, ent_top=0.0, evap_ifs=0.0, sfc_imp=0.0, bl_lcl=0.0, sfc_sal=0.0, drag_imp=0.0, soil_fr=0.0, soil_mu=1400.0, land_rs=0.0, sh_depth=0.0, sh_eps=0.0, sh_det=0.0, sh_dmax=30000.0, edmf=0.0, sh_ifs2=0.0, sh_wtest=0.0, sbl_ifs=0.0, bl_exc_ws=0.0, tofd=0.0, sfc_mo_h=0.0, dp_ifs=0.0, dp_ifs_exc=0.0, sfc_mo_land=0.0, cld_prog=0.0, cld_det=0.0, mf_ice_ifs=0.0, sst_fill=0.0, tau_ifs=0.0, ifs_n=0, dp_off=0.0, cld_sed=0.0, cld_adv=0.0, cld_sub=0.0, cld_iaut=0.0, reloc_sub=0.0, phys_ifs=0.0, bl_entr=0.0, ifs_pbl=1.0, mf_mix_exact=0.0, skin_ifs=0.0, skin_lam=10.0, emis_land=1.0, dd_ifs=0.0, lsc_mix=0.0, midlev=0.0, lsc_sub=0.0, sh_off=0.0, phys_off=False, mono=True, mf_ice=0.0, ocean3d=None, ocean_ana=None)
RADKEYS = ('heating', 'sw_net_sfc', 'lw_dn_sfc', 'olr', 'cover')       # kept in the carry between radiation calls (rad_every > 1)
# settings an ensemble member may change without recompiling: carried as numbers inside the run (carry['prm'])
DT_MAX = {'T42': 60.0, 'T63': 40.0, 'T85': 30.0, 'T106': 20.0, 'T119': 20.0, 'T170': 20.0, 'T213': 15.0, 'T255': 12.0}
DYN = ('rh_deep', 'tau_deep', 'tau_shallow', 'ck', 'k_evap', 'ent', 'sppt', 'entr', 'mf_kick_t', 'mf_kick_q', 'mf_org', 'mf_wup', 'mf_dd', 'sh_top', 'bmj_dt', 'bmj_ice', 'ck_z', 'mf_ice', 'sh_taper', 'pbl_tm', 'sh_trig', 'sh_clos', 'ev_frac', 'mf_wke', 'rad_top', 'mf_capdp', 'sp_quad', 'sp_top', 'sponge', 'tau_strat', 'src_dp', 'mf_dmin', 'sh_dtop', 'sh_cap', 'sh_mflux', 'sfc_imp', 'bl_lcl', 'sfc_sal', 'drag_imp', 'land_rs', 'sh_depth', 'mf_mix_exact')
NWAVE = 8
# 14 Nov: extrapolate up to 4 level spacings beyond the top / bottom input level (Dinosaur default 1). With 13 levels (50/100, 925/1000)
# one spacing already reached 0 / 1075 hPa; with all ERA5 levels (975/1000) it stopped at 1025 hPa -> NaN under high surface pressure.
# Inside the old range nothing changes (13-level starts bit-identical).
_ITP4 = vertical_interpolation.vectorize_vertical_interpolation(functools.partial(vertical_interpolation._linear_interp_with_safe_extrap, n=4))

def fill_nan_grid(x, iters=400):
    """Fill NaN cells of a [lat, lon] field from finite 8-neighbours (periodic in longitude), iterated until full (sea-over-land)."""
    x = np.array(x, float)
    for _ in range(iters):
        bad = ~np.isfinite(x)
        if not bad.any(): break
        v = np.where(bad, 0.0, x); w = (~bad).astype(float)
        sv = np.zeros_like(v); sw = np.zeros_like(w)
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                if di == 0 and dj == 0: continue
                vv = np.roll(v, dj, 1); ww = np.roll(w, dj, 1)
                if di == 1: vv = np.concatenate([vv[1:], vv[-1:] * 0], 0); ww = np.concatenate([ww[1:], ww[-1:] * 0], 0)
                if di == -1: vv = np.concatenate([vv[:1] * 0, vv[:-1]], 0); ww = np.concatenate([ww[:1] * 0, ww[:-1]], 0)
                sv += vv; sw += ww
        x = np.where(bad & (sw > 0), sv / np.maximum(sw, 1e-9), x)
    return x
def ring_centre(U3, V3, levs, LA, LO, lat, lon, rmax=300.0):
    """storm centre from the winds: point within rmax km of (lat, lon) with the largest mean 700-900 hPa tangential wind over 75-300 km"""
    k = np.where((levs >= 700) & (levs <= 900))[0]; sg = 1.0 if lat >= 0 else -1.0
    near = np.hypot(LA - lat, ((LO - lon + 180) % 360 - 180) * math.cos(math.radians(lat))) * 111.2 < rmax + 420.0
    la, lo, u, v = LA[near], (LO[near] - lon + 180) % 360 - 180, U3[k][:, near].mean(0), V3[k][:, near].mean(0); best = (-1e9, 0.0, 0.0)
    for step, R, (a0, o0) in ((0.5, rmax, (lat, 0.0)), (0.1, 60.0, (None, None))):
        if a0 is None: a0, o0 = best[1:]
        n = int(R / 111.2 / step) + 1
        for i in range(-n, n + 1):
            for j in range(-n, n + 1):
                a, o = a0 + i * step, o0 + j * step; c = math.cos(math.radians(a))
                if math.hypot(a - lat, o * c) * 111.2 > rmax: continue
                x, y = (lo - o) * c, la - a; r = np.maximum(np.hypot(x, y), 1e-6); m = (r * 111.2 > 75) & (r * 111.2 <= 300)
                q = sg * float(((v * x - u * y) / r)[m].mean())
                if q > best[0]: best = (q, a, o)
    return best[1], best[2] + lon


class Model:
    def __init__(self, grid='T170', layers=32, dt_min=None, set_=None):
        self.ntrunc = int(''.join(c for c in str(grid) if c.isdigit()) or 170)                      # spectral truncation N (tau_ifs)
        self.S = dict(DEFAULTS); self.S.update(set_ or {})
        if self.S.get('ifs_n'): self.ntrunc = int(self.S['ifs_n'])                                  # SA-2 (16 Dec): N for tau_ifs at 9 km (Tco1279); 0 = from grid name
        if dt_min is None or (dt_min > DT_MAX.get(grid, 15.0)): dt_min = DT_MAX.get(grid, 15.0)   # longest stable step per grid (Kaggle benchmark: T119 blew up at 30 min)
        self.coords = coordinate_systems.CoordinateSystem((spherical_harmonic.Grid.construct(max_wavenumber=255, gaussian_nodes=192) if grid == 'T255' else getattr(spherical_harmonic.Grid, grid)()), sigma_coordinates.SigmaCoordinates(sigma_bounds(layers)))
        # rd_si > 0 (5 Nov 19:40): Dinosaur's default dry-air gas constant is cp*kappa = 1004*2/7 = 286.86 J/kg/K, while ERA5/IFS
        # use 287.06 and MEGAM's own physics RD = 287.04, CP = 1004.6 -> every hydrostatic thickness 0.07 % short (z500 -4 m from
        # hour 0) and dynamics/physics constants inconsistent. rd_si sets the dynamics to the physics values (off by default).
        if self.S.get('rd_si', 0) > 0:
            self.ps = primitive_equations.PrimitiveEquationsSpecs.from_si(ideal_gas_constant_si=RD * units.J / units.kilogram / units.degK, kappa_si=(RD / CP) * units.dimensionless)
        else:
            self.ps = primitive_equations.PrimitiveEquationsSpecs.from_si()
        nd = self.ps.nondimensionalize
        self.K, self.SEC, self.MPS, self.PA, self.M = [float(nd(1 * u)) for u in (units.degK, units.s, units.m / units.s, units.pascal, units.m)]
        self.dt_s = dt_min * 60.0; self.dt = nd(dt_min * units.minute)
        lon, sinlat = self.coords.horizontal.nodal_axes; self.lon = np.degrees(lon); self.lat = np.degrees(np.arcsin(sinlat))
        self.LO, self.LA = np.meshgrid(self.lon, self.lat, indexing='ij')
        self.fcor = jnp.asarray(2 * 7.292e-5 * np.sin(np.radians(self.LA)), jnp.float32)
        self.sig = self.coords.vertical.centers.astype(np.float32); self.dsig = self.coords.vertical.layer_thickness.astype(np.float32)
        self.sigb = self.coords.vertical.boundaries.astype(np.float32)
        # hyb (12 Nov, D3): hybrid vertical coordinate for the DYNAMICS and physics (IFS-type). Same reference pressures as the sigma
        # levels (A + B p0 = sigma p0 at p0 = 1013.25 hPa), B = ((s - 0.1)/0.9)^1.3 -> near-pressure levels above ~250 hPa, so the jet
        # levels no longer slope with the Tibetan Plateau (hyb_jet.py: Asia jet +1.1 m/s/day). self.coords stays sigma for the purely
        # horizontal diagnostics (T, u, v from the state are identical); self.coords_dyn carries the equations. Default 0 = sigma.
        self.hyb = bool(self.S.get('hyb', 0))
        if self.hyb:
            sb_ = self.sigb.astype(np.float64); Bb = np.clip((sb_ - 0.1) / 0.9, 0.0, 1.0) ** float(self.S.get('hyb_exp', 1.3)); Ab = (sb_ - Bb) * 101325.0
            self.hA_b, self.hB_b = Ab.astype(np.float32), Bb.astype(np.float32)
            self.hA_c, self.hB_c = (0.5 * (Ab[1:] + Ab[:-1])).astype(np.float32), (0.5 * (Bb[1:] + Bb[:-1])).astype(np.float32)
            self.hdA, self.hdB = np.diff(Ab).astype(np.float32), np.diff(Bb).astype(np.float32)
            self.coords_dyn = coordinate_systems.CoordinateSystem(self.coords.horizontal, hybrid_coordinates.HybridCoordinates(a_boundaries=Ab / 100.0, b_boundaries=Bb))
        else:
            self.coords_dyn = self.coords
        self.ref_t = np.full(len(self.sig), 250.0, np.float32) * self.K
        # SPPT code is compiled in when any member may use it (set sppt_on=True for an ensemble whose control has sppt=0)
        self.sppt_on = bool(self.S['sppt'] > 0) if self.S.get('sppt_on') is None else bool(self.S['sppt_on'])
        self._jit = {}                                                                              # compiled functions, reused across members
    def params(self, set_=None):
        """the member-varying settings as numbers (plus the SPPT wave pattern drawn from sppt_seed)."""
        S = dict(self.S); S.update(set_ or {}); rs = np.random.default_rng(int(S['sppt_seed'])); K = NWAVE
        P = {k: jnp.float32(S[k]) for k in DYN}
        P.update(kx=jnp.asarray(rs.integers(2, 12, K), jnp.float32), ky=jnp.asarray(rs.uniform(-1, 1, K) * 10, jnp.float32),
                 ph=jnp.asarray(rs.uniform(0, 2 * np.pi, K), jnp.float32), om=jnp.asarray(rs.uniform(0.5, 1.5, K) * 2 * np.pi / (2 * 86400.0), jnp.float32))
        return P
    def with_params(self, carry, set_):
        """same start, different member settings: no recompiling."""
        lost = [k for k in (set_ or {}) if k not in DYN and k != 'sppt_seed']
        if lost: print('WARNING with_params: compile-time settings ignored here (pass them to Model()):', lost, flush=True)
        c = dict(carry); c['prm'] = self.params(set_); return c
    # ------------------------------------------------------------------------------------------------ start state
    def to_nodes(self, a, lats, lons):
        la2 = lats[::-1] if lats[0] > lats[-1] else lats; a = a[..., ::-1, :] if lats[0] > lats[-1] else a
        ext = np.concatenate([a, a[..., :1]], -1); lo2 = np.concatenate([lons, [lons[0] + 360]]); pts = np.stack([self.LA.ravel(), self.LO.ravel()], -1)
        f = lambda x: RGI((la2, lo2), x, bounds_error=False, fill_value=None)(pts).reshape(self.LO.shape)
        return np.stack([f(x) for x in ext]) if ext.ndim == 3 else f(ext)
    def init(self, f3, levs, lats, lons, ps_pa, zs_m, sst_k, lsm, storm=None, ocean=None, when=None, soil_vol=None, soil_t=None, skin_t=None, soil_t2=None, soil_t3=None, soil_t4=None):
        """f3: temperature, specific_humidity, u/v_component_of_wind, geopotential -> [lev, lat, lon]. storm: dict(lat, lon,
        vmax_kt, rmw_km) to replace the analysis vortex with a balanced one. soil_vol (top-layer volumetric soil water, m3 m-3),
        soil_t / skin_t (K), [lat, lon] like sst_k: analysed land state for land points (landinit.py); None = the old guesses."""
        levs = np.asarray(levs, float); N = lambda x: self.to_nodes(x, lats, lons)
        T3, Q3, U3, V3 = [N(f3[k]) for k in ('temperature', 'specific_humidity', 'u_component_of_wind', 'v_component_of_wind')]
        ps = N(ps_pa); zs = np.maximum(N(zs_m), 0.0); land = N(lsm) > 0.5
        if self.S.get('ana_hr'): T3, Q3, U3, V3, ps, levs = self.ana_hr(T3, Q3, U3, V3, ps, zs, levs, when)
        if self.S.get('sst_fill', 0):
            # sst_fill (25 Nov, P5b 5-why INPUT defect): the old line filled SST NaNs over land with 0 K BEFORE interpolating to the model grid,
            # so coastal sea nodes were blended with 0 K (Bay sea nodes 2.7 K too cold on average, some ~278 K; nodes < 260 K became land).
            # Standard sea-over-land extrapolation: NaN cells take the mean of their finite neighbours, iterated, then interpolate.
            sst_k = fill_nan_grid(np.asarray(sst_k, float))
        sst = N(np.where(np.isfinite(sst_k), sst_k, 0.0)); sst = np.where(land | (sst < 260), 0.0, sst)
        if self.S.get('sst_hr'):
            # F1 (8 Dec, S2-2 fail-5why: start SST came from the 1.5 deg fields file, 0.18 of the 0.26 K start error): ERA5 0.25 deg SST at the
            # start hour, filled over land, straight to the model nodes; the sea/land mask stays the one above.
            zh = np.load(self.S['sst_hr']); hr = self.to_nodes(fill_nan_grid(np.asarray(zh['sst'], float)), np.asarray(zh['lat'], float), np.asarray(zh['lon'], float))
            sst = np.where(sst > 0, hr, 0.0); print('sst_hr: ERA5 0.25 deg start SST on', int((sst > 0).sum()), 'sea nodes', flush=True)
        self._bogus_zs = zs
        if storm and storm.get('vmax_kt', 0) >= 15: T3, Q3, U3, V3, ps = self.bogus(T3, Q3, U3, V3, ps, levs, **storm)
        # the model's own terrain is the spectrally smoothed one (self.oro); the analysis' surface pressure belongs to the real
        # terrain. Move the surface pressure to the model terrain hypsometrically (temperature and humidity of the analysis at
        # the surface), as ECMWF/GFS do. Without this the start had false pressure gradients near mountains and their spectral
        # ripples (500 hPa height off by up to 1400 m over the Andes, 250 m over India, at hour 0).
        hor = self.coords.horizontal
        self.oro = filtering.exponential_filter(hor, order=2)(hor.to_modal(zs[None] * self.M))
        zs_mod = np.asarray(hor.to_nodal(self.oro))[0] / self.M
        lp = np.log(levs)[:, None, None]; lps = np.log(ps / 100.0)[None]; L = len(levs)
        k1 = np.clip((lp < lps).sum(0), 1, L - 1); k0 = k1 - 1
        g_ = lambda X, k: np.take_along_axis(X, k[None], 0)[0]
        wgt = np.clip((lps[0] - g_(lp * np.ones_like(T3), k0)) / (g_(lp * np.ones_like(T3), k1) - g_(lp * np.ones_like(T3), k0)), 0.0, 1.0)
        Ts = g_(T3, k0) + wgt * (g_(T3, k1) - g_(T3, k0)); Qs = np.maximum(g_(Q3, k0) + wgt * (g_(Q3, k1) - g_(Q3, k0)), 0.0)
        dz = zs_mod - zs; Tm = (Ts - 0.0065 * dz / 2) * (1 + 0.608 * Qs)
        ps = ps * np.exp(-G * dz / (RD * Tm)); zs = zs_mod
        pc = vertical_interpolation.PressureCoordinates(levs)
        if self.hyb:                                                                                 # hybrid levels: interpolate to each column's own level pressures
            want = jnp.asarray(np.asarray(self.pres(ps, np)[0]) / 100.0)
            itp = vertical_interpolation.vectorize_vertical_interpolation(vertical_interpolation._linear_interp_with_safe_extrap)
            sg = {k_: np.asarray(itp(want, levs, x_)) for k_, x_ in (('t', T3), ('q', np.maximum(Q3, 0)), ('u', U3), ('v', V3))}
        else:
            sg = vertical_interpolation.interp_pressure_to_sigma({'t': T3, 'q': np.maximum(Q3, 0), 'u': U3, 'v': V3}, pc, self.coords.vertical, ps[None] / 100.0, _ITP4)
        if self.S.get('ini_lnp', 0):                                                                 # UP-3 (31 Dec): fill the model levels in ln p (T, u, v cubic; q linear), not in p
            pw = np.asarray(want, float) if self.hyb else np.asarray(self.sig, float)[:, None, None] * np.asarray(ps, float)[None] / 100.0
            for k_, x_ in (('t', T3), ('u', U3), ('v', V3), ('q', np.maximum(Q3, 0))): sg[k_] = fill_lnp(np.asarray(x_, float), levs, pw, np.asarray(sg[k_], float), k_ != 'q')
        sg = {k: np.asarray(v, np.float32) for k, v in sg.items()}
        vor, div = spherical_harmonic.uv_nodal_to_vor_div_modal(hor, sg['u'] * self.MPS, sg['v'] * self.MPS)
        st = primitive_equations.State(vorticity=vor, divergence=div, temperature_variation=hor.to_modal(sg['t'] * self.K - self.ref_t[:, None, None]),
                                       log_surface_pressure=hor.to_modal(np.log(ps[None] * self.PA)), tracers={'specific_humidity': jnp.asarray(sg['q'])})
        if self.cadv(): st = st.replace(tracers=dict(st.tracers, cloud_fraction=jnp.zeros_like(st.tracers['specific_humidity']), cloud_water=jnp.zeros_like(st.tracers['specific_humidity'])))
        self.zs = jnp.asarray(zs, jnp.float32); self.land = jnp.asarray(land); self.T0 = jnp.asarray(sg['t'])
        if (self.S.get('gwd', 0) or self.S.get('tofd', 0)) and getattr(self, 'gw', None) is None: self.gw = load_gwd(self.S.get('gwd_file'), np.asarray(self.LA), np.asarray(self.LO))
        if self.S.get('land_map', 0): self.lmap = load_landmap(self.S.get('land_map_file'), np.asarray(self.LA), np.asarray(self.LO), when.month if when is not None else 1, float(self.S['z0_land']), float(self.S['alb_land']), self.S['land_map'])
        if self.S.get('land_rc', 0): self.veg = load_veg(self.S.get('veg_file'), np.asarray(self.LA), np.asarray(self.LO), when.month if when is not None else 1)
        sst = sst + self.S['sst_off'] * (sst > 0); self.sst0 = jnp.asarray(sst, jnp.float32)
        # land temperature and soil-moisture bucket: analysed values on land when given (bucket = soil water / porosity 0.45 x
        # capacity; skin, else soil temperature); otherwise, and at sea, the old start (lowest-level temperature, bucket 60 % full)
        tl0, w0 = landinit.land_start(N, sg['t'][-1], land, self.S['bucket'], soil_vol, soil_t, skin_t)
        carry = dict(sst=jnp.asarray(sst, jnp.float32), tl=jnp.asarray(tl0, jnp.float32), w=jnp.asarray(w0, jnp.float32),
                     rain=jnp.zeros(zs.shape, jnp.float32), t=jnp.float32(0.0), sst0=jnp.asarray(sst, jnp.float32), T0=jnp.asarray(sg['t'], jnp.float32),
                     prm=self.params())
        if self.S.get('evap_out', 0): carry['evap'] = jnp.zeros(zs.shape, jnp.float32)
        if self.S.get('flux_out', 0): carry.update({k: jnp.zeros(zs.shape, jnp.float32) for k in ('acc_sw', 'acc_lw', 'acc_sh', 'acc_lh')})   # F2 (8 Dec): accumulated surface fluxes, J m-2, down positive for sw/lw, up positive for sh/lh
        if self.S.get('conv_diag', 0): carry['ondp'] = jnp.zeros(zs.shape, jnp.float32); carry['onsh'] = jnp.zeros(zs.shape, jnp.float32); carry['shq85'] = jnp.zeros(zs.shape, jnp.float32); carry['shmb'] = jnp.zeros(zs.shape, jnp.float32)
        if self.S.get('sfc_mo', 0): carry['q0v'] = jnp.zeros(zs.shape, jnp.float32)              # kinematic virtual heat flux of the last step (w*)
        if self.S.get('stress_out', 0): carry['tx'] = jnp.zeros(zs.shape, jnp.float32); carry['ty'] = jnp.zeros(zs.shape, jnp.float32); carry.update({k: jnp.zeros(zs.shape, jnp.float32) for k in ('fsta', 'staba', 'txn', 'zmo', 'wsta')})
        if self.S.get('land_rc', 0): carry['swd'] = jnp.zeros(zs.shape, jnp.float32)              # downward surface SW of the last step (canopy f1)
        if self.S.get('cld_fix', 0): carry['q0'] = jnp.asarray(sg['q'], jnp.float32)
        if self.S.get('cld_prog', 0): L_ = len(self.sig); carry.update(**({'cfa_in': jnp.zeros((L_,) + zs.shape, jnp.float32), 'cql_in': jnp.zeros((L_,) + zs.shape, jnp.float32)} if self.cadv() else {}), cfa=jnp.zeros((L_,) + zs.shape, jnp.float32), cql=jnp.zeros((L_,) + zs.shape, jnp.float32), cTp=jnp.zeros((L_,) + zs.shape, jnp.float32), cinit=jnp.zeros(zs.shape, jnp.float32), **({'cnet': jnp.zeros((L_,) + zs.shape, jnp.float32)} if self.S.get('cld_prog', 0) >= 2 else {}))
        if self.S.get('q_adv', 0):                                                                  # (13 Nov) advective moisture tendency for the IFS trigger (6.21) / QCV (6.32)
            carry['q_adv'] = jnp.zeros_like(jnp.asarray(sg['q'], jnp.float32)); carry['q_last'] = jnp.asarray(sg['q'], jnp.float32); carry['dqp'] = jnp.zeros_like(carry['q_adv'])                # cld_fix: start humidity for the frozen RH cloud
            if self.S.get('t_adv', 0): _z = jnp.zeros_like(carry['q_adv']); carry.update(t_adv=_z, t_last=jnp.asarray(sg['t'], jnp.float32), dtp=_z)   # 27 Dec (INP-1): IFS v2 needs dT/dt|adv here too; without it v2 silently got NO advective input at 80 km
        assert not self.S.get('t_adv', 0) or self.S.get('q_adv', 0), 't_adv needs q_adv'
        if self.S.get('skin_ifs', 0):                                                               # (19 Nov) IFS skin layer over a 4-layer soil
            _ts = jnp.asarray(landinit.land_start(N, sg['t'][-1], land, self.S['bucket'], None, soil_t, None)[0], jnp.float32)
            # ERA5 soil temperature levels 2-4 when the start file has them (19 Nov, libraries built after that date); else level 1 for all
            _lv = [_ts] + [jnp.asarray(landinit.land_start(N, sg['t'][-1], land, self.S['bucket'], None, x, None)[0], jnp.float32) if x is not None else _ts for x in (soil_t2, soil_t3, soil_t4)]
            carry['ts'] = jnp.stack(_lv)
        if self.S.get('soil_fr', 0):                                                                # force-restore deep soil temperature (5 Nov)
            carry['tl2'] = jnp.asarray(landinit.land_start(N, sg['t'][-1], land, self.S['bucket'], None, soil_t, None)[0], jnp.float32)
        if ocean is not None:                                                                       # 1-D ocean column under every sea point (ocean.py)
            oc0 = profile_from_clim(ocean, when, self.LA, self.LO, sst, sst > 0)
            if self.S.get('ocean_ana'):                                                             # stage 2 S2-1 (6 Dec): analysed ocean start (HYCOM) inside its box
                _an = dict(np.load(self.S['ocean_ana'])); _bx = np.asarray(_an['box'], float)
                _oa = profile_from_clim(_an, when, self.LA, self.LO, sst, sst > 0); _lo = np.asarray(self.LO) % 360
                _in = (np.asarray(self.LA) >= _bx[0]) & (np.asarray(self.LA) <= _bx[1]) & (_lo >= _bx[2]) & (_lo <= _bx[3])
                oc0 = {k: np.where(_in[None] if np.ndim(v) == 3 else _in, _oa[k], v) for k, v in oc0.items()}
                print('ocean_ana:', str(_an.get('source', ['?'])[0]), 'nodes replaced', int(_in.sum()), flush=True)
            carry['ocean'] = {k: jnp.asarray(v, jnp.float32) for k, v in oc0.items()}
            if self.S.get('ocean3d'):                                                               # stage 2: currents / reduced-gravity layer
                self.ocg = ocur.make_geom(self.LA, self.LO, oc0['dz'], sst > 0)
                if self.S['ocean3d'] == 'rgo':
                    self.rgg = orgo.make_geom(self.LA, self.LO, sst > 0)
                    rg0 = orgo.init_state(self.rgg, orgo.d20(np.asarray(oc0['T'], float), np.asarray(oc0['dz'], float)))
                    carry['rgo'] = {k: jnp.asarray(v, jnp.float32) for k, v in rg0.items()}
        if self.S.get('rad_lag', 0) and self.S['rad'] == 'radcloud' and self.S['rad_every'] <= 1:    # RAD-1 (1 Jan 2027): with rad_every 1 the cloud closures got ZERO radiation; keep the last step's heating for them
            carry['radh'] = jnp.zeros((len(self.sig),) + zs.shape, jnp.float32)
        if self.S['rad'] == 'radcloud' and self.S['rad_every'] > 1:                               # radiation cache, refreshed in surface()
            z2 = jnp.zeros(zs.shape, jnp.float32)
            carry['rad'] = dict(heating=jnp.zeros((len(self.sig),) + zs.shape, jnp.float32), sw_net_sfc=z2, lw_dn_sfc=z2, olr=z2, cover=z2)
            if self.S.get('ent_top', 0): carry['rad'].update(lw_cld=jnp.zeros((len(self.sig),) + zs.shape, jnp.float32), cloud=jnp.zeros((len(self.sig),) + zs.shape, jnp.float32))
        return st, carry
    def ana_hr(self, T3, Q3, U3, V3, ps, zs, levs, when, ramp=4.0):
        """ana_hr=<path of hric_fields.npz> (23 Dec, docs/agents/gaja.md; default off): the start analysis inside the pack's box from ERA5 0.25 deg
        on its own levels (>= 50 hPa) instead of the 1.5 deg / 13-level library. Pack fields are averaged 3 x 3 (0.75 deg, one T170 cell) before
        interpolation; weight 1 inside, 0 over the outer `ramp` degrees to the box edge; surface pressure blended as sea-level pressure on the
        library's terrain. Outside the box the library fields are kept (linear in ln p on the finer level list). Before the storm relocation."""
        Z = np.load(self.S['ana_hr']); key = when.strftime('%Y-%m-%dT%H'); tt = [str(t) for t in Z['times']]
        if key not in tt: raise SystemExit(f'ana_hr: {key} not in {self.S["ana_hr"]}')
        i = tt.index(key); v3 = [str(x) for x in Z['v3']]; v2 = [str(x) for x in Z['v2']]; pl = np.asarray(Z['levs'], float); kp = np.where(pl >= max(50.0, float(np.min(levs))))[0]
        la = np.asarray(Z['lats'], float); lo = np.asarray(Z['lons'], float); fl = la[0] > la[-1]; la = la[::-1] if fl else la; f3 = Z['f3'][i]; f2 = Z['f2'][i]
        inb = (self.LA >= la[0]) & (self.LA <= la[-1]) & (self.LO >= lo[0]) & (self.LO <= lo[-1]); pts = np.stack([self.LA[inb], self.LO[inb]], -1)
        w = np.clip(np.minimum(np.minimum(pts[:, 0] - la[0], la[-1] - pts[:, 0]), np.minimum(pts[:, 1] - lo[0], lo[-1] - pts[:, 1])) / ramp, 0.0, 1.0)
        def hr(a):
            a = np.asarray(a, float); a = a[::-1] if fl else a; return RGI((la, lo), ndi.uniform_filter(a, 3, mode='nearest'))(pts)
        lib = np.asarray(levs, float); new = np.unique(np.r_[lib, pl[kp]]); ll = np.log(lib); out = []
        def relev(X, src):                                                                          # [k, ...] on levels src -> new levels, linear in ln p, constant beyond the ends
            ls = np.log(src); q = np.clip(np.log(new), ls[0], ls[-1]); j = np.clip(np.searchsorted(ls, q, 'right') - 1, 0, len(ls) - 2); f = ((q - ls[j]) / (ls[j + 1] - ls[j])).reshape((-1,) + (1,) * (X.ndim - 1)); return (1 - f) * X[j] + f * X[j + 1]
        for X, nm in ((T3, 'temperature'), (Q3, 'specific_humidity'), (U3, 'u_component_of_wind'), (V3, 'v_component_of_wind')):
            Y = relev(np.asarray(X, float), lib); H = relev(np.stack([hr(f3[v3.index(nm), k]) for k in kp]), pl[kp]); Y[:, inb] = (1 - w) * Y[:, inb] + w * H; out.append(Y)
        zh = np.maximum(hr(f2[v2.index('geopotential_at_surface')]) / 9.80616, 0.0); slp_h = hr(np.asarray(f2[v2.index('mean_sea_level_pressure')], float))
        kl = np.clip((lib[:, None] * 100.0 < ps[inb][None]).sum(0) - 1, 0, len(lib) - 1); Tl = np.take_along_axis(np.asarray(T3, float)[:, inb], kl[None], 0)[0]; fac = np.exp(G * zs[inb] / (RD * (Tl + 0.0065 * zs[inb] / 2)))
        slp_l = ps[inb] * fac; hill = np.clip(1.0 - np.maximum(zs[inb], zh) / 500.0, 0.0, 1.0)      # sea-level pressure means little over high ground: library kept there
        ps = np.array(ps, float); ps[inb] = (slp_l + w * hill * (slp_h - slp_l)) / fac
        print('ana_hr: ERA5 0.25 deg start in', la[0], la[-1], lo[0], lo[-1], 'levels', len(new), 'weight-1 nodes', int((w >= 1).sum()), flush=True)
        return out[0], np.maximum(out[1], 0.0), out[2], out[3], ps, new
    def bogus(self, T3, Q3, U3, V3, ps, levs, lat, lon, vmax_kt, rmw_km=None, R_out=None, B=1.4, t_hours=None):
        """Replace the analysis vortex by a balanced Holland vortex: lowest-level max wind vmax_kt/0.85 at radius rmw_km,
        decaying upward (weak above 400 hPa), in gradient balance; warm core from hydrostatic balance; moist core."""
        cosl = math.cos(math.radians(lat)); d = np.hypot(self.LA - lat, ((self.LO - lon + 180) % 360 - 180) * cosl) * 111.2      # km
        grid_km = 111.2 * 180.0 / len(self.lat); rm = max(rmw_km or (150.0 if vmax_kt < 34 else 100.0), 1.3 * grid_km)
        def fill(X, R=4.0, dd=None):
            dd = d if dd is None else dd; m = dd <= R * 111.2; X = X.copy()
            for k in range(X.shape[0] if X.ndim == 3 else 1):
                f = X[k] if X.ndim == 3 else X; f[m] = np.nanmean(f[(dd > R * 111.2) & (dd <= (R + 2) * 111.2)])
                for _ in range(80): f[m] = ndi.uniform_filter(f, 5, mode='wrap')[m]
            return X
        if self.S.get('storm_mode', 'bogus') == 'relocate':
            # NCEP-style relocation: split each field into environment (vortex filled in from the ring 4-6 deg out) and the
            # analysis' own vortex, move the vortex to the observed centre, put it back. Keeps the analysed structure and size.
            # (21 Nov fix) find the analysis centre on SEA-LEVEL pressure: on raw ps the minimum within 350 km is the highest
            # terrain (Ghats, Sri Lanka, Myanmar, Malaysia), so the 'vortex' cut out and moved was a mountain's pressure imprint
            zs0 = getattr(self, '_bogus_zs', np.zeros_like(ps)); lv0 = np.asarray(levs, float)[:, None, None] * 100.0
            T0 = np.take_along_axis(T3, np.clip((lv0 < ps[None]).sum(0) - 1, 0, len(levs) - 1)[None], 0)[0]
            P = ndi.uniform_filter(ps * np.exp(G * zs0 / (RD * T0)), 3, mode='wrap'); near = d <= 350.0
            ja = np.unravel_index(np.argmin(np.where(near, P, np.inf)), P.shape)
            ca_la, ca_lo = float(self.LA[ja]), float(self.LO[ja])
            if self.S.get('reloc_vo', 0) == 1:
                # reloc_vo (29 Nov, Tracks 5-why: at hour 0 the SLP centre sits a median 93 km from the 700 hPa circulation while 850/700
                # agree within 33 km - in weak, flat lows the SLP minimum is not the vortex centre, so the circulation was moved by the wrong
                # offset). Analysis centre = the 850 hPa relative-vorticity peak (3-point smoothed, hemisphere-signed) within 350 km, sub-grid.
                k8 = int(np.argmin(abs(np.asarray(levs, float) - 850.0))); Rm = 6.371e6
                xr_ = np.radians(self.lon) * Rm; yr_ = np.radians(self.lat) * Rm; cl_ = np.cos(np.radians(self.LA))
                dvdx = np.gradient(V3[k8], xr_, axis=0) / np.maximum(cl_, 0.05); dudy = np.gradient(U3[k8] * cl_, yr_, axis=1) / np.maximum(cl_, 0.05)
                Z8 = ndi.uniform_filter((dvdx - dudy) * (1.0 if lat >= 0 else -1.0), 3, mode='wrap')
                jv = np.unravel_index(np.argmax(np.where(near, Z8, -np.inf)), Z8.shape)
                ca_la, ca_lo = subgrid_peak(Z8, jv, self.LA, self.LO)
            elif self.S.get('reloc_sub', 0):
                # reloc_sub (28 Nov, Tracks 5-why: the moved SLP centre missed best track by ~76 km at T85): take the analysis centre to sub-grid
                # precision (the tracker's own subgrid_peak on -P), so the vortex is shifted by the true offset, not by a grid-point estimate.
                ca_la, ca_lo = subgrid_peak(-P, ja, self.LA, self.LO)
            ps_c = None
            if self.S.get('reloc_vo', 0) == 3:
                # reloc_vo 3 (23 Dec, docs/agents/bc.md part 2): winds, temperature and humidity are moved from the CIRCULATION centre (largest
                # mean 700-900 hPa tangential wind over 75-300 km, as VI-2); sea-level pressure keeps its own low's shift, so both land on
                # the observed point. Weak flat lows: the pressure low lies up to ~100 km from the wind centre.
                ps_c = (ca_la, ca_lo); ca_la, ca_lo = ring_centre(U3, V3, np.asarray(levs, float), self.LA, self.LO, lat, lon)
            dlon = ((lon - ca_lo + 180) % 360) - 180; dlat = lat - ca_la
            dx = float(np.mean(np.diff(self.lon))); dy = float(np.mean(np.diff(self.lat)))
            sh = (dlon / dx, dlat / dy)
            da = np.hypot(self.LA - ca_la, ((self.LO - ca_lo + 180) % 360 - 180) * cosl) * 111.2   # around the analysis' own centre
            # (21 Nov fix) surface pressure carries the terrain (ps ~920 hPa over the Ghats/Myanmar hills inside the 4-deg disc):
            # moving raw ps moved terrain imprints onto the sea (-56 hPa spot, Nivar 26 Nov 2020; h0 up to -54 hPa too deep in
            # tn-r1-reloc-0). Move the vortex in sea-level pressure (ps exp(g zs / Rd T_low)) and scale ps by the slp ratio, so the
            # terrain factor cancels; 3-D anomalies below ground (p > ps at the source) are set to zero before the shift.
            zs_ = getattr(self, '_bogus_zs', np.zeros_like(ps)); lv = np.asarray(levs, float)[:, None, None] * 100.0
            kl = np.clip((lv < ps[None]).sum(0) - 1, 0, len(levs) - 1); Tlow = np.take_along_axis(T3, kl[None], 0)[0]
            below = lv > ps[None]
            def move(X, ug=False):
                E_ = fill(X, dd=da); A = X - E_
                if ug: A = np.where(below, 0.0, A)
                return E_ + ndi.shift(A, ((0,) if X.ndim == 3 else ()) + sh, order=1, mode='nearest')
            slp = ps * np.exp(G * zs_ / (RD * Tlow))
            if self.S.get('reloc_vo', 0) == 2:
                # reloc_vo 2 (29 Nov, Tracks 5-why, own design - not a published method): the ERA5 vortex is vertically incoherent (SLP to
                # 700 hPa circulation up to ~200 km), so ONE shift cannot put both on best track. Shift each level's anomaly from that level's
                # own vorticity centre (levels >= 500 hPa; above 500 the 500 hPa offset) to the observed centre -> a stacked vortex;
                # surface pressure keeps the SLP-centre shift.
                Rm = 6.371e6; xr_ = np.radians(self.lon) * Rm; yr_ = np.radians(self.lat) * Rm; cl_ = np.maximum(np.cos(np.radians(self.LA)), 0.05)
                lvf = np.asarray(levs, float); sg = 1.0 if lat >= 0 else -1.0; cen = {}
                for k in np.argsort(-lvf):
                    if lvf[k] < 500: continue
                    Zk = ndi.uniform_filter((np.gradient(V3[k], xr_, axis=0) - np.gradient(U3[k] * cl_, yr_, axis=1)) / cl_ * sg, 3, mode='wrap')
                    jk = np.unravel_index(np.argmax(np.where(d <= 350.0, Zk, -np.inf)), Zk.shape); cen[k] = subgrid_peak(Zk, jk, self.LA, self.LO)
                k5 = min(cen, key=lambda k: abs(lvf[k] - 500))
                def move_lv(X, ug=True):
                    X = X.copy()
                    for k in range(X.shape[0]):
                        cla, clo = cen.get(k, cen[k5]); dak = np.hypot(self.LA - cla, ((self.LO - clo + 180) % 360 - 180) * cosl) * 111.2
                        E_ = fill(X[k][None], dd=dak)[0]; A = X[k] - E_
                        if ug: A = np.where(below[k], 0.0, A)
                        X[k] = E_ + ndi.shift(A, ((((lon - clo + 180) % 360) - 180) / dx, (lat - cla) / dy), order=1, mode='nearest')
                    return X
                T3, Q3, U3, V3 = move_lv(T3), np.maximum(move_lv(Q3), 0.0), move_lv(U3), move_lv(V3)
            else:
                T3, Q3, U3, V3 = move(T3, True), np.maximum(move(Q3, True), 0.0), move(U3, True), move(V3, True)
            if ps_c is not None:
                da = np.hypot(self.LA - ps_c[0], ((self.LO - ps_c[1] + 180) % 360 - 180) * cosl) * 111.2
                sh = ((((lon - ps_c[1] + 180) % 360) - 180) / dx, (lat - ps_c[0]) / dy)
            ps = ps * move(slp[None])[0] / slp
            return T3, Q3, U3, V3, ps
        U3, V3 = fill(U3), fill(V3)
        # remove the analysis' own low too (pressure and warm core, within 3 deg): otherwise its centre, often 50-100 km from
        # the observed one, stays as a second low and the start position is a blend of the two (72 km median at 0 h in tests)
        T3 = fill(T3, R=3.0); ps = fill(ps[None], R=3.0)[0]
        f0 = 2 * 7.292e-5 * math.sin(math.radians(lat)); Vm = vmax_kt * 0.5144 / 0.85; rho = 1.15
        # wind profile (modified Rankine, decay exponent x, tapered to calm beyond R_out), then the balancing geopotential from
        # gradient balance. The outer winds (300-1000 km) set the beta drift: the old profile (x 0.5, taper from 600 km over
        # 400 km) was far broader than real depressions and drifted the storm ~0.4 deg/day too far north in past-storm tests.
        R_out = R_out or float(self.S.get('bogus_rout', 180.0)); xd = float(self.S.get('bogus_x', 0.4))
        rr = np.linspace(0, R_out + 900, 600) * 1e3; rk = rr / 1e3
        Vr = np.where(rk < rm, Vm * rk / rm, Vm * (rm / np.maximum(rk, 1e-3)) ** xd) * np.exp(-(np.maximum(rk - R_out, 0) / 150.0) ** 2)
        dph1 = Vr ** 2 / np.maximum(rr, 1.0) + abs(f0) * Vr
        ph1 = -np.cumsum((dph1 * np.gradient(rr))[::-1])[::-1]                                  # phi(r) - phi(far), negative
        r = np.maximum(d, 1.0) * 1e3
        dpth = float(np.clip((vmax_kt - 20.0) / 50.0, 0.0, 1.0)) if self.S.get('bogus_depth', 'auto') == 'auto' else float(self.S['bogus_depth'])
        hi = np.array([0.0, 0.05, 0.25, 0.6, 0.85, 1.0, 1.0]); lo_ = np.array([0.0, 0.0, 0.03, 0.2, 0.6, 1.0, 1.0])   # deep (strong) vs shallow (weak)
        Fp = np.interp(levs, [100, 150, 250, 400, 600, 850, 1100], lo_ + dpth * (hi - lo_))      # vertical structure: depressions are shallow
        dF = np.gradient(Fp) / np.gradient(np.log(levs)); sgn = 1.0 if lat >= 0 else -1.0
        for k, p in enumerate(levs):
            g_ = np.interp(r, rr, dph1) * Fp[k]                                                 # d(phi)/dr at this level
            Vt = -abs(f0) * r / 2 + np.sqrt((f0 * r / 2) ** 2 + np.maximum(r * g_, 0))          # gradient wind
            ang = np.arctan2((self.LA - lat), ((self.LO - lon + 180) % 360 - 180) * cosl)
            U3[k] = U3[k] - sgn * Vt * np.sin(ang); V3[k] = V3[k] + sgn * Vt * np.cos(ang)
            dT = -(np.interp(r, rr, ph1) * dF[k]) / RD                                          # warm core
            T3[k] = T3[k] + np.where(d < R_out + 900, dT, 0.0)
            if p >= 400:
                qs = 0.622 * 611.2 * np.exp(17.67 * (T3[k] - 273.15) / (T3[k] - 29.65)) / (p * 100.0)
                core = np.clip(1 - d / (2.5 * rm), 0, 1); Q3[k] = Q3[k] + core * np.maximum(0.9 * qs - Q3[k], 0)
        ps = ps + rho * np.interp(r, rr, ph1)                                                   # pressure deficit at the surface
        return T3, Q3, U3, V3, ps
    # ------------------------------------------------------------------------------------------------ column physics
    def sh_momentum(self, u, v, mass, dt, okmf):
        """sh_cmt 1 (23 Dec, docs/agents/flow80.md; default off): shallow cumulus moves momentum with the SAME mass flux as its heat and water (IFS Cy50r1
        Part IV 6.8: all convection types, lambda = 0). Updraught wind = sub-cloud mean less 0.3 m/s (6.58), entraining like the plume; implicit in the cloud
        layer with Courant limit 1 (6.10 text), linear to zero flux at the ground below cloud base: momentum of the column conserved."""
        f = self._sh_flx; M, cl, sub, Z, kcb = f['M'], f['cl'], f['sub'], f['Z'], f['kcb']; ii = jnp.arange(u.shape[0])[:, None, None]; below = (ii > kcb[None]) * mass
        sm = jnp.minimum(1.0, jnp.min(jnp.where(M > 0, mass / (dt * jnp.maximum(M, 1e-9)), 1e9), axis=0)) * (~okmf); M = M * sm[None]; Mb = f['Mb'] * sm; out = []
        for x in (u, v):
            x0 = (x * below).sum(0) / jnp.maximum(below.sum(0), 1e-9); x0 = jnp.where(below.sum(0) > 0, x0, x[-1]); x0 = x0 - jnp.minimum(0.3, jnp.abs(x0)) * jnp.sign(x0)
            def up(c, a): xe, e_, dz_, on = a; c = jnp.where(on, (c + e_ * dz_ * xe) / (1.0 + e_ * dz_), c); return c, c
            _, xu = jax.lax.scan(up, x0, (x[::-1], f['eps'][::-1], f['dz'][::-1], (ii <= kcb[None])[::-1])); xu = xu[::-1]; xin = jnp.concatenate([xu[1:], xu[-1:]], 0)
            xb = jnp.take_along_axis(x, kcb[None], 0)[0]; Fx = jnp.where(sub, Z * (Mb * (jnp.take_along_axis(xin, kcb[None], 0)[0] - xb))[None], 0.0)
            def stp(Ft, a):                                                                          # solved for the change (single precision)
                m_, x_, M_, xi_, fx_, c_ = a; d = jnp.where(c_, (M_ * (xi_ - x_) - Ft) / (m_ / dt + M_), dt * (fx_ - Ft) / m_); return jnp.where(c_, M_ * (xi_ - x_ - d), fx_), d
            _, d = jax.lax.scan(stp, jnp.zeros_like(x[0]), (mass, x, M, xin, Fx, cl * jnp.ones(x.shape, bool))); out.append(d / dt)
        return out
    def conv_mf(self, Tn, qn, p, mass, zc, sig, dsig, ps, ksrc, S, dt, div=None, E=None, shallow=False, Hs=None, mid=None, om_b=None):
        """Bulk mass-flux deep convection (Tiedtke/Bechtold type). One entraining updraft per column rises from the most
        unstable low level; entrainment grows in dry air (eps = entr x (1.3 - RH)), so convection needs a moist column -
        the moistening feedback that lets a weak low organise. Condensate rains out (re-evaporating below in the rain
        step). Environment changes from the updraft-environment flux differences (energy and water conserved, with the
        rain as the only sink); compensating subsidence warms and dries. Closure: the plume's CAPE is removed over
        tau_deep. Returns dT, dq (per s), rain production per layer (kg m-2 s-1), cloud mask, deep flag.
        shallow=True (setting shallow='mf'): the same plume for shallow cumulus (ECMWF style) - clouds less than 250 hPa deep,
        closure over tau_shallow, no rain and no downdraft: the plume's condensate evaporates where it forms/detrains, which
        cools and moistens the cloud layer while the updraft carries heat and moisture up from the boundary layer."""
        L = Tn.shape[0]; ii = jnp.arange(L)[:, None, None]; h_e = CP * Tn + G * zc + LV * qn
        rh_e = jnp.clip(qn / qsat(Tn, p), 0, 1); sig_src = jnp.take_along_axis(sig * jnp.ones_like(Tn), ksrc[None], 0)[0]
        qs_e = qsat(Tn, p); qs_src = jnp.maximum(jnp.take_along_axis(qs_e, ksrc[None], 0)[0], 1e-6)
        # parcel kick (mf_kick_t K, mf_kick_q kg/kg): the extra warmth and moisture of rising boundary-layer thermals, as in
        # ECMWF's trigger test; organised entrainment (mf_org > 0): mixing falls off with height as (qsat / qsat at the
        # source)^(3 mf_org) (Bechtold et al. 2008), so a deep moist plume can reach the upper troposphere
        rh_src = jnp.take_along_axis(rh_e, ksrc[None], 0)[0]
        h_kick = CP * S['mf_kick_t'] + LV * S['mf_kick_q']
        q_kick = S['mf_kick_q']
        if mid is not None: h_kick = 0.0; q_kick = 0.0                                              # midlev: updraught starts from the environment at the base (IFS CUBASMCN)
        # sh_wtest > 0 (24 Nov, Tracks/P5b 5-why; IFS Cy47r1 Part IV eqs. 6.19-6.20): the shallow TEST parcel's excess comes from the
        # surface fluxes and w* (dT = max(0.2, 1.5 H/(rho cp w*)), dq = max(1e-4, 1.5 E/(rho w*))), not the fixed deep-plume kick
        wt_on = shallow and self.S.get('sh_wtest', 0) > 0 and Hs is not None and E is not None
        if wt_on:
            T1 = Tn[-1]; rho1 = p[-1] / (RD * T1); z1 = jnp.maximum(zc[-1], 1.0)
            bflx = jnp.maximum(Hs / CP + 0.61 * T1 * E, 0.0) / rho1
            wst = 1.2 * jnp.power(0.1 ** 3 + 1.5 * G * KARM * z1 / T1 * bflx, 1.0 / 3.0)
            dT_t = jnp.maximum(0.2, 1.5 * jnp.maximum(Hs, 0.0) / (rho1 * CP * wst)); dq_t = jnp.maximum(1e-4, 1.5 * jnp.maximum(E, 0.0) / (rho1 * wst))
            h_kick_t = CP * dT_t + LV * dq_t; q_kick_t = dq_t
        else:
            h_kick_t = h_kick; q_kick_t = q_kick
        if (not shallow) and mid is None and self.S.get('dp_ifs_exc', 0) > 0 and Hs is not None and E is not None:
            # dp_ifs_exc (25 Nov, dp_ifs fail-5why): IFS 6.4 deep TEST parcel excess - first departure level (our source at/near the lowest
            # levels): eq. 6.19 from the surface fluxes and w*, capped 3 K / 2 g/kg; higher departure levels: 0.2 K / 0.1 g/kg (6.21)
            T1 = Tn[-1]; rho1 = p[-1] / (RD * T1); z1 = jnp.maximum(zc[-1], 1.0)
            bflx = jnp.maximum(Hs / CP + 0.61 * T1 * E, 0.0) / rho1
            wsd = 1.2 * jnp.power(0.1 ** 3 + 1.5 * G * KARM * z1 / T1 * bflx, 1.0 / 3.0)
            dT1 = jnp.clip(1.5 * jnp.maximum(Hs, 0.0) / (rho1 * CP * wsd), 0.2, 3.0); dq1 = jnp.clip(1.5 * jnp.maximum(E, 0.0) / (rho1 * wsd), 1e-4, 2e-3)
            low = ksrc >= Tn.shape[0] - 2
            dTd = jnp.where(low, dT1, 0.2); dqd = jnp.where(low, dq1, 1e-4)
            h_kick_t = CP * dTd + LV * dqd; q_kick_t = dqd
        def make_plume(test):
          def plume(c, x):
            hu, qu, alive, lfc, started, zp, Kw = c; Te, qe, he, pk, zk, sk, rk, k = x
            src = (k == ksrc); dz = jnp.maximum(zk - zp, 0.0)
            eps = S['entr'] * (1.3 - rk) * jnp.power(jnp.clip(qsat(Te, pk) / qs_src, 1e-3, 1.0), 3.0 * S['mf_org'])
            if shallow:                                                                                 # sh_eps > 0 (10 Nov, IFS Cy50r1 eq. 6.7): shallow entrainment
                eps = jnp.where(S['sh_eps'] > 0, S['sh_eps'] * (1.3 - rk) * jnp.power(jnp.clip(qsat(Te, pk) / qs_src, 1e-3, 1.0), 3.0), eps)   # = 2 x 1.75e-3 (1.3 - RH) f_scale
                if test: eps = 0.8 / jnp.maximum(zk, 10.0) + 3e-4                                      # IFS eq. 6.18: weakly entraining TEST parcel decides if shallow convection exists
            if test and not shallow: eps = 0.8 / jnp.maximum(zk, 10.0) + 3e-4                         # dp_test: same IFS test parcel (eq. 6.18) decides DEEP existence
            dpi = test and (not shallow) and mid is None and self.S.get('dp_ifs', 0) > 0
            if dpi: eps = 0.4 * S['entr'] * (1.3 - rh_src) * jnp.power(jnp.clip(qsat(Te, pk) / qs_src, 1e-3, 1.0), 3.0)   # dp_ifs (25 Nov): IFS 6.4 deep test parcel eps = 0.4 eps_up(1) (qs/qs_surf)^3
            if mid is not None: eps = 2.0 * eps                                                       # midlev: f_eps = 2 for shallow / mid-level (IFS Cy50r1 eq. 6.7)
            # mf_mix_exact > 0 (18 Nov, A/P1 BOMEX): integrate the entrainment mixing d(phi_u)/dz = -eps (phi_u - phi_e) exactly over the
            # layer (phi_e + (phi_u - phi_e) exp(-eps dz)) instead of one explicit step, so the result does not depend on layer thickness
            # (explicit eps dz reached 0.6 in the lowest layers: the shallow test parcel was ~60 % environment after one layer)
            fmix = jnp.where(S['mf_mix_exact'] > 0, 1.0 - jnp.exp(-eps * dz), eps * dz)
            hk_, qk_ = (h_kick_t, q_kick_t) if (test and (shallow or (mid is None and self.S.get('dp_ifs_exc', 0) > 0))) else (h_kick, q_kick)
            hu1 = jnp.where(src, he + hk_, hu + fmix * (he - hu)); qu1 = jnp.where(src, qe + qk_, qu + fmix * (qe - qu))
            Td = (hu1 - G * zk - LV * qu1) / CP; sat = qu1 > qsat(Td, pk); Tu = Te
            for _ in range(4):
                qs_ = qsat(Tu, pk); f_ = CP * Tu + G * zk + LV * qs_ - hu1; df = CP + LV * qs_ * 17.67 * 243.5 / (Tu - 29.65) ** 2
                Tu = jnp.clip(Tu - f_ / df, 150.0, 350.0)
            Tu = jnp.where(sat, Tu, Td); qv = jnp.where(sat, qsat(Tu, pk), qu1); cond = jnp.maximum(qu1 - qv, 0.0)
            b = Tu * (1 + 0.61 * qv) - Te * (1 + 0.61 * qe)
            st2 = started | src; run = started & alive & ~src                                         # above the source, still rising
            lfc2 = jnp.where(run, lfc | (b > 0), lfc)
            # mf_wke > 0 (ECMWF IFS Cy50r1 eq. 6.10): updraught kinetic energy K = w^2/2, starting at 0.5 (w = 1 m/s) when the plume
            # first becomes buoyant: dK/dz = -eps (1 + beta Cd) 2K + g b / (f (1 + gamma) Tv), beta Cd = 0.949, f (1 + gamma) = 3.
            # The cloud top is where K reaches zero, so plumes can push through thin stable layers (e.g. near the 0 C level)
            # instead of stopping at the first level of negative buoyancy (old rule: plumes died in mid-levels, heating too low)
            Kn = jnp.where(lfc, (Kw + dz * G * b / (3.0 * Te)) / (1.0 + dz * eps * 2.0 * 1.949), 0.5)
            ok_k = jnp.where(S['mf_wke'] > 0, jnp.where(lfc, Kn > 0, b > 0), b > 0)
            alv2 = jnp.where(src, True, jnp.where(run, alive & (ok_k | (~lfc & (sig_src - sk < 0.2))) & (sk > 0.08), alive & ~started))
            Kw2 = jnp.where(run & (lfc | (b > 0)), jnp.maximum(Kn, 0.0), Kw)
            if dpi:   # dp_ifs: w = 1 m/s at the departure level (K 0.5), K eq. 6.10 at every level; the test cloud top is where w vanishes
                Kn = (Kw + dz * G * b / (3.0 * Te)) / (1.0 + dz * eps * 2.0 * 1.949)
                alv2 = jnp.where(src, True, jnp.where(run, alive & (Kn > 0) & (sk > 0.08), alive & ~started))
                Kw2 = jnp.where(run, jnp.maximum(Kn, 0.0), Kw)
            act = st2 & alv2 & (run | src)
            # freezing (mf_ice = share of the new condensate that freezes in the updraft): above 0 C its latent heat of fusion
            # warms the plume, as in the old scheme's bmj_ice; without it the tropical upper troposphere runs 3-5 K cold
            hu1 = hu1 + S['mf_ice'] * 3.34e5 * jnp.clip((273.15 - Tu) / 20.0, 0.0, 1.0) * cond
            if self.S.get('mf_ice_ifs', 0):
                # mf_ice_ifs (25 Nov, deep-top 5-why: plumes stop at 500-650 hPa, near the 0 C level): IFS mixed-phase split (Part IV eq. 7.6 form,
                # alpha = ((T - 250.16) / 23)^2 liquid share) - the ice share (1 - alpha) of each layer's new condensate freezes and releases L_f
                # in the updraught. Carried condensate (cld_det l_up) freezing later is not added (stated).
                hu1 = hu1 + 3.34e5 * (1.0 - jnp.clip((Tu - 250.16) / 23.0, 0.0, 1.0) ** 2) * cond
            nh = jnp.where(act, jnp.where(src, he + hk_, hu1), hu); nq = jnp.where(act, jnp.where(src, qe + qk_, qv), qu)
            return (nh, nq, alv2, lfc2, st2, jnp.where(act | ~st2, zk, zp), Kw2), (act, jnp.where(run & act, b, 0.0), jnp.where(run & act, cond, 0.0), nh, nq, eps, Kw2)
          return plume
        z0 = jnp.zeros_like(ps); f0 = jnp.zeros(ps.shape, bool)
        # src_dp > 0 (Pa): the rising parcel starts from the mass-weighted mean moist static energy and humidity of a src_dp-thick
        # layer centred on the source level (ECMWF-style mixed departure layer), not one model layer - so the trigger and the
        # plume do not change when layers get thinner (50/75 levels)
        win = (jnp.abs(sig - sig_src[None]) * ps[None] <= 0.5 * S['src_dp']) | (ii == ksrc[None])
        wm = mass * win; h_avg = (h_e * wm).sum(0) / wm.sum(0); q_avg = (qn * wm).sum(0) / wm.sum(0)
        use = (S['src_dp'] > 0) & (ii == ksrc[None]) & (mid is None)
        h_in = jnp.where(use, h_avg[None], h_e); q_in = jnp.where(use, q_avg[None], qn)
        xs = tuple(a[::-1] for a in (Tn, q_in, h_in, p * jnp.ones_like(Tn), zc, sig * jnp.ones_like(Tn), rh_e, ii * jnp.ones(Tn.shape, jnp.int32)))
        (_, _, _, lfc, _, _, _), (inc, b, cond, hu, qu, eps_l, Kw_l) = jax.lax.scan(make_plume(False), (z0, z0, f0, f0, f0, z0 - 1.0, z0 + 0.5), xs)
        inc, b, cond, hu, qu, eps_l, Kw_l = [a[::-1] for a in (inc, b, cond, hu, qu, eps_l, Kw_l)]
        if (shallow and self.S.get('sh_eps', 0) > 0) or (not shallow and mid is None and (self.S.get('dp_test', 0) or self.S.get('dp_ifs', 0))):   # trigger from the IFS test parcel (eq. 6.18); dp_test (24 Nov): also for DEEP
            (_, _, _, _, _, _, _), (inc_t, b_t, cond_t, _, _, eps_t, _) = jax.lax.scan(make_plume(True), (z0, z0, f0, f0, f0, z0 - 1.0, z0 + 0.5), xs)
            inc_t, cond_t, b_t, eps_t = inc_t[::-1], cond_t[::-1], b_t[::-1], eps_t[::-1]
            if wt_on:
                # IFS eq. 6.10 for the test parcel from the first level (K = w*^2/2) up to its LCL: dK/dz = -eps (1 + beta Cd)^2 K
                # + g b / (f (1 + gamma) Tv) (same implicit form as mf_wke); shallow needs K > 0 at the LCL (Part IV 6.5.1)
                Kt = 0.5 * wst ** 2; okw = jnp.zeros_like(ps, bool); done = jnp.zeros_like(ps, bool); zp_ = jnp.take_along_axis(zc, ksrc[None], 0)[0]
                for k in range(L - 2, -1, -1):
                    above = (k < ksrc) & ~done & inc_t[k]
                    dzk_ = jnp.maximum(zc[k] - zp_, 0.0)
                    Kn_ = (Kt + dzk_ * G * b_t[k] / (3.0 * Tn[k])) / (1.0 + dzk_ * eps_t[k] * 2.0 * 1.949)
                    Kt = jnp.where(above, Kn_, Kt)
                    lcl = above & (cond_t[k] > 0)
                    okw = jnp.where(lcl, Kt > 0, okw); done = done | lcl | (above & (Kt <= 0))
                    zp_ = jnp.where(above, zc[k], zp_)
                cond_t = cond_t * okw[None]
        else:
            inc_t, cond_t = inc, cond
        sig_top = jnp.min(jnp.where(inc, sig, 1.0), axis=0); cape = (RD * jnp.maximum(b, 0) * dsig / sig * inc).sum(0)
        deep = lfc & ((sig_src - sig_top) * ps > S['mf_dmin']) & (cape > 50.0)   # mf_dmin: minimum cloud depth (Pa) for deep convection (ECMWF ~20000)
        if (not shallow) and mid is None and self.S.get('dp_test', 0):
            # dp_test (24 Nov, slow-start root: at ERA5's state our deep trigger fired in 64 % of its later columns): IFS decides whether deep
            # convection exists from the weakly entraining TEST parcel's cloud depth (> 200 hPa, Part IV 6.x / eq. 6.18), not from the fully
            # entraining updraught; the updraught (eps above) still sets the mass flux, CAPE closure and heating. No CAPE threshold in the test.
            sig_top_t = jnp.min(jnp.where(inc_t, sig, 1.0), axis=0)
            deep = ((sig_src - sig_top_t) * ps > 20000.0) & (cond_t > 0).any(0) & (cape > 0.0)
        if (not shallow) and mid is None and self.S.get('dp_ifs', 0):
            # dp_ifs (25 Nov, Bay trigger named: deep-active 0.08 vs ERA5 convective-rain area 0.23): IFS 6.4 deep test - LCL found and test cloud
            # thicker than 200 hPa; no CAPE threshold (the updraught's CAPE still sets the closure). Departure: our most-unstable low level (IFS loops
            # departure levels up to 350 hPa above ground - stated simplification); condensate removal (50 %) not modelled (our b has no loading).
            sig_top_t = jnp.min(jnp.where(inc_t, sig, 1.0), axis=0)
            deep = ((sig_src - sig_top_t) * ps > 20000.0) & (cond_t > 0).any(0)
        if shallow: deep = lfc & ((sig_src - sig_top) * ps <= 25000.0) & (cape > 0.0) & (sig_src > 0.8)      # 'deep' = this plume is active
        if mid is not None: deep = mid & (cond > 0).any(0) & (inc & (ii < ksrc[None])).any(0)            # midlev: active where the plume makes cloud and rises
        if shallow:
            # sh_trig > 0 (ECMWF-type trigger): shallow cumulus wherever the boundary-layer parcel reaches its condensation level
            # (the plume makes cloud) and the cloud stays under 300 hPa deep - it need not become buoyant first. The old test
            # (positive buoyancy and CAPE > 0) almost never passed: the shallow plume did nothing (h_shal ~0 in the budget).
            cloud = (cond_t > 0).any(0); sig_top_t = jnp.min(jnp.where(inc_t, sig, 1.0), axis=0)        # test parcel (= the plume itself unless sh_eps > 0)
            deep = jnp.where(S['sh_trig'] > 0, cloud & ((sig_src - sig_top_t) * ps <= S['sh_dmax']) & (sig_src > 0.8), deep)   # sh_dmax: IFS uses 20000 Pa
        frac = (sig_src - sig) / jnp.maximum(sig_src - sig_top, 1e-3)
        eta = jnp.where(inc & (ii != ksrc), jnp.clip(jnp.where(frac < 0.6, 1.0, (1 - frac) / 0.4), 0, 1), 0.0) * deep    # mass flux entering each cloud layer from below
        if shallow:
            # sh_det > 0 (10 Nov, IFS Cy50r1 eq. 6.9): turbulent detrainment D = E (1.6 - RH), so dlnM/dz = eps (RH - 0.6) inside the
            # cloud; what reaches the top layer detrains there (its top flux is zero). Replaces the fixed eta shape for shallow.
            dzk = jnp.concatenate([jnp.maximum(zc[:-1] - zc[1:], 0.0), jnp.zeros_like(zc[:1])], 0)        # layer k above layer k+1
            seg = jnp.where(inc & (ii < ksrc[None]), eps_l * (rh_e - 0.6) * dzk, 0.0)
            lneta = jnp.cumsum(seg[::-1], axis=0)[::-1]                                                  # integrated from the source up to layer k
            eta_ifs = jnp.where(inc & (ii != ksrc), jnp.exp(jnp.clip(lneta, -20.0, 5.0)), 0.0) * deep
            eta = jnp.where(S['sh_det'] > 0, eta_ifs, eta)
        sh = lambda a: jnp.concatenate([a[1:], a[-1:]], 0)                                          # value of the layer below
        Fh = eta * (sh(hu) - h_e); Fq = eta * (sh(qu) - qn)                                         # across each layer's bottom interface, per unit Mb
        top = lambda F: jnp.concatenate([jnp.zeros_like(F[:1]), F[:-1]], 0)                        # = bottom flux of the layer above
        dh1 = (Fh - top(Fh)) / mass; P1 = eta * cond; dq1 = (Fq - top(Fq)) / mass - (0.0 if shallow else P1 / mass)   # shallow: condensate re-evaporates in place
        # the source layer: air leaves upward through its top (handled: its top flux = the bottom flux of the layer above)
        det_on = (not shallow) and mid is None and self.S.get('cld_det', 0) > 0
        if det_on:
            # cld_det (25 Nov, cld_prog fail-5why: convective detrainment source missing). Updraught condensate l_up kept in the plume and
            # converted to rain by IFS Cy47r1 Part IV eq. 6.39: G = c0 / (0.75 w_up) l_up (1 - exp(-(l_up/l_crit)^2)) per metre, c00 1.4e-3 s-1,
            # l_crit 0.5 g/kg, w_up <= 15 m/s, conversion only where l_up > 0.3 g/kg (sea) / 0.5 g/kg (land); w_up from the plume's eq. 6.10
            # kinetic energy (floor 1 m/s, stated). The rest DETRAINS where the mass flux decreases: D_k l_up (eq. 7.22), so per unit Mb the
            # detrained condensate is (eta_k - eta_above) l_k and the liquid flux telescopes exactly (water conserved). Not included (stated):
            # the (1 + 0.3 alpha_T) and Bergeron factors (6.40-6.41), dilution of l_up by entrainment (our bulk eta has no lateral inflow).
            wup = jnp.clip(jnp.sqrt(2.0 * jnp.maximum(Kw_l, 0.0)), 1.0, 15.0)
            thr = jnp.where(self.land, 5e-4, 3e-4)
            dzl = jnp.concatenate([jnp.maximum(zc[:-1] - zc[1:], 0.0), jnp.zeros_like(zc[:1])], 0)
            lu = jnp.zeros_like(ps); Lk = []; Gk = []
            for k in range(L - 1, -1, -1):
                on = eta[k] > 0
                l1 = jnp.where(on, lu + cond[k], 0.0)
                g = jnp.where(l1 > thr, jnp.minimum(l1, dzl[k] * 1.4e-3 / (0.75 * wup[k]) * l1 * (1.0 - jnp.exp(-(l1 / 5e-4) ** 2))), 0.0)
                lu = l1 - g; Lk.append(lu); Gk.append(g)
            l_up = jnp.stack(Lk[::-1], 0); G_up = jnp.stack(Gk[::-1], 0)
            dEta = jnp.maximum(eta - top(eta), 0.0)
            Pdet = dEta * l_up
            P1 = eta * G_up
            dq1 = (Fq - top(Fq)) / mass - eta * cond / mass                                         # 25 Nov 23:1x FIX: vapour leaves where it CONDENSES (as before); rain (P1) and detrained water (Pdet) are liquid sinks of l_up, not of vapour
        dT1 = (dh1 - LV * dq1) / CP
        gam = LV / CP * qsat(Tn, p) * 17.67 * 243.5 / (Tn - 29.65) ** 2
        dhs = jnp.take_along_axis(dh1, ksrc[None], 0)[0]
        dcape = (RD * (dhs[None] / (CP * (1 + gam)) - dT1) * dsig / sig * (inc & (ii != ksrc))).sum(0)    # CAPE change per unit mass flux
        mmin = jnp.min(jnp.where(eta > 0, mass, 1e9), axis=0)
        # mf_capdp > 0 (Pa): the stability cap on the cloud-base mass flux uses at least the mass of a mf_capdp-thick layer
        # instead of the thinnest cloud layer - otherwise thinner model layers (more levels) cap convection lower (it was
        # tuned on 32 levels; 50 levels cut TN rain skill)
        mmin = jnp.maximum(mmin, S['mf_capdp'] / G)
        # CAPE closure (Bechtold / ECMWF): CAPE removed over tau; with mf_wup > 0, tau = cloud depth / updraft speed (ECMWF's
        # convective turnover time), between 10 min and tau_deep
        zsrc = jnp.take_along_axis(zc, ksrc[None], 0)[0]; ztop = jnp.max(jnp.where(inc, zc, 0.0), axis=0)
        tau = jnp.where(S['mf_wup'] > 0, jnp.clip((ztop - zsrc) / jnp.maximum(S['mf_wup'], 1e-3), 600.0, S['tau_deep']), S['tau_deep'])
        if (not shallow) and mid is None and self.S.get('tau_ifs', 0):
            # tau_ifs (25 Nov, deep-top 5-why: convecting columns cap themselves within a day; ours removes CAPE over a fixed 2400 s): IFS Cy47r1
            # Part IV deep closure time scale tau = (z_top - z_base) / w_up_mean x (1 + 264 / N), N the spectral truncation (T170 -> x2.55),
            # w_up from the plume's eq. 6.10 kinetic energy (floor 1 m/s), averaged over the cloud layers.
            cl_ = inc & (ii < ksrc[None]); wu_ = jnp.sqrt(2.0 * jnp.maximum(Kw_l, 0.0))
            wbar = jnp.maximum(jnp.sum(jnp.where(cl_, wu_, 0.0), 0) / jnp.maximum(jnp.sum(cl_, 0), 1), 1.0)
            tau = jnp.maximum((ztop - zsrc) / wbar, 600.0) * (1.0 + 264.0 / self.ntrunc)
        if shallow: tau = S['tau_shallow'] * jnp.ones_like(tau)
        Mb = cape / (tau * jnp.maximum(-dcape, 1e-6))
        if shallow and Hs is not None and E is not None:
            # sh_clos > 0 (ECMWF shallow closure, boundary-layer moist static energy budget): the cloud-base mass flux carries
            # away sh_clos x the surface moist-static-energy flux (H + L E): Mb = sh_clos (H + L E) / (h_updraft - h_env) at the
            # level above the source (difference kept >= 1 kJ/kg)
            kb = jnp.maximum(ksrc - 1, 0)
            dhb = jnp.maximum(jnp.take_along_axis(hu - h_e, kb[None], 0)[0], 1000.0)
            Mb = jnp.where(S['sh_clos'] > 0, S['sh_clos'] * jnp.maximum(Hs + LV * E, 0.0) / dhb, Mb)
        if shallow and self.S.get('sh_ifs2', 0) > 0 and Hs is not None and E is not None:
            # sh_ifs2 > 0 (11 Nov, IFS Cy50r1 Part IV 6.4.2, 6.5, 6.7): shallow cumulus vented as in the IFS.
            #  (i) closure at CLOUD BASE (eq. 6.35/6.37): Mb = (H + L E) / (h_up - h_env)_base; denominator >= 0.75 cp only when Mb
            #      would exceed the CFL limit (as IFS). The rhs uses the surface MSE flux (LeMone & Pennell: cloud-base moisture flux
            #      ~ surface flux), not the full sub-cloud tendency.
            # (ii) sub-cloud layer (eqs. 6.40-6.41, m = 1): the cloud-base fluxes decrease linearly in pressure to zero at the ground,
            #      so the whole sub-cloud layer is vented, not one source layer.
            #(iii) transport in the cloud layer solved IMPLICITLY (eq. 6.69, shifted/upwind environment values) instead of the explicit
            #      0.3 x thinnest-layer / dt cap (IFS: that cap made results depend on the time step); IFS limits kept: M <= 3 dp/(g dt)
            #      per layer and 2 kg m-2 s-1. Energy (h) and water conserved exactly (telescoping fluxes, zero at top and ground).
            kcb = jnp.max(jnp.where(inc & (cond > 0), ii, -1), axis=0)                               # cloud-base layer (lowest condensing)
            has_cb = (kcb >= 0) & deep; kcb_ = jnp.maximum(kcb, 0)
            tk = lambda a, k_: jnp.take_along_axis(a, k_[None], 0)[0]
            dh_b = tk(hu, kcb_) - tk(h_e, kcb_)
            eta_cb = jnp.maximum(tk(eta_ifs, kcb_), 1e-6)
            eta_c = jnp.where(ii < kcb_[None], eta_ifs / eta_cb[None], 0.0) * has_cb[None]            # flux through the bottom of each cloud layer above the base, per unit Mb
            Fs = jnp.maximum(Hs + LV * E, 0.0)
            lim = jnp.minimum(jnp.min(jnp.where(eta_c > 0, 3.0 * mass / (dt * jnp.maximum(eta_c, 1e-6)), 1e9), axis=0), 3.0 * tk(mass, kcb_) / dt)
            lim = jnp.minimum(lim, 2.0)
            Mb0 = Fs / jnp.maximum(dh_b, 1.0)
            Mb2 = jnp.where(Mb0 > lim, Fs / jnp.maximum(dh_b, 0.75 * CP), Mb0)
            Mb2 = jnp.where(has_cb & (dh_b > 0), jnp.clip(Mb2, 0.0, lim), 0.0)
            # explicit fluxes through the cloud-base interface and below (sub-cloud, linear in p to 0 at the ground)
            p_bot = p + 0.5 * mass * G
            pb_cb = tk(p_bot, kcb_)
            Z = jnp.clip((ps[None] - p_bot) / jnp.maximum(ps - pb_cb, 1.0)[None], 0.0, 1.0)
            hb_in = tk(sh(hu), kcb_); qb_in = tk(sh(qu), kcb_)
            Fh_b = Mb2 * (hb_in - tk(h_e, kcb_)); Fq_b = Mb2 * (qb_in - tk(qn, kcb_))
            subc = (ii >= kcb_[None]) & has_cb[None] & (ii < L - 1)
            Fh_x = jnp.where(subc, Z * Fh_b[None], 0.0); Fq_x = jnp.where(subc, Z * Fq_b[None], 0.0)
            Mk = Mb2[None] * eta_c
            def imp(Ftop, x):
                m_k, h0, q0, M_k, hup, qup, fhx, fqx, cl = x
                Fht, Fqt = Ftop
                hn = jnp.where(cl, (m_k * h0 / dt + M_k * hup - Fht) / (m_k / dt + M_k), h0 + dt * (fhx - Fht) / m_k)
                qn_ = jnp.where(cl, (m_k * q0 / dt + M_k * qup - Fqt) / (m_k / dt + M_k), q0 + dt * (fqx - Fqt) / m_k)
                Fhb = jnp.where(cl, M_k * (hup - hn), fhx); Fqb = jnp.where(cl, M_k * (qup - qn_), fqx)
                return (Fhb, Fqb), (hn, qn_)
            cl = (ii < kcb_[None]) & has_cb[None]
            xs_i = (mass, h_e, qn, Mk, sh(hu), sh(qu), Fh_x, Fq_x, cl * jnp.ones(Tn.shape, bool))
            _, (h_new, q_new) = jax.lax.scan(imp, (jnp.zeros_like(ps), jnp.zeros_like(ps)), xs_i)
            dh_s = (h_new - h_e) / dt; dq_s = (q_new - qn) / dt
            self._det_sh = None
            if self.S.get('cld_det', 0) >= 2 and self.S.get('cld_prog', 0) >= 2:
                # cld_det 2 (26 Nov, low-cloud 5-why): SHALLOW updraught detrainment into the carried cloud (IFS eqs. 7.22-7.23 apply to all
                # updraughts). The plume's condensate is taken from the vapour where it condenses (Mk cond / mass; before this it re-evaporated in
                # place through the vapour-flux convergence) and carried as l_up; it detrains where the flux falls ((Mk - Mk_above) l_up) and all
                # of it at the top. No shallow rain (the shallow call has no precipitation output; IFS shallow l_up rarely passes 6.39's
                # thresholds - stated), so water is conserved exactly: vapour removed = liquid detrained.
                lu = jnp.zeros_like(ps); Lk = []
                for k in range(L - 1, -1, -1):
                    lu = jnp.where(Mk[k] > 0, lu + cond[k], 0.0); Lk.append(lu)
                l_sh = jnp.stack(Lk[::-1], 0)
                dM = jnp.maximum(Mk - top(Mk), 0.0); Det_sh = dM * l_sh
                dq_s = dq_s - Mk * cond / mass
                self._det_sh = dict(D=dM, Lw=Det_sh, Mtop=top(Mk))
            self._sh2_diag = dict(Mb=Mb2, kcb=kcb)
            if self.S.get('sh_cmt', 0): self._sh_flx = dict(M=Mk, cl=cl, sub=subc, Z=Z, Mb=Mb2, kcb=kcb_, eps=eps_l * jnp.ones_like(Tn), dz=dzk)
            return (dh_s - LV * dq_s) / CP, dq_s, jnp.zeros_like(Tn), inc & deep[None], deep
        if S['mf_closure'] == 'hybrid' and div is not None:
            # moisture-convergence closure (Tiedtke 1989, ECMWF's original scheme): the updraft carries away at least the moisture
            # that the boundary layer gathers by low-level inflow plus surface evaporation. This ties convection to the low's
            # convergence - the feedback by which a weak low organises.
            pbl = sig >= 0.85
            conv_q = jnp.maximum(-(qn * div * mass * pbl).sum(0) + (E if E is not None else 0.0), 0.0)        # kg m-2 s-1
            kb = jnp.maximum(ksrc - 1, 0); Tb = jnp.take_along_axis(Tn, kb[None], 0)[0]; qb = jnp.take_along_axis(qn, kb[None], 0)[0]
            pb = jnp.take_along_axis(p * jnp.ones_like(Tn), kb[None], 0)[0]
            Mb = jnp.maximum(Mb, conv_q / jnp.maximum(qsat(Tb, pb) - qb, 5e-4))
        if mid is not None:
            # midlev closure, IFS Cy50r1 eq. 6.38: M_base = max(-omega_base / g, (Js + Jq) / (g z_base)) >= 1e-6
            zb = jnp.maximum(jnp.take_along_axis(zc, ksrc[None], 0)[0], 1.0)
            Mb = jnp.maximum(jnp.maximum(-om_b / G, jnp.maximum(Hs + LV * E, 0.0) / (G * zb)), 1e-6)
        Mb = jnp.clip(Mb, 0.0, jnp.minimum(S['mf_cap'] * mmin / dt, 1.0)) * deep
        if self.S.get('mf_gz', 0) and not shallow:                       # grey zone (21 Dec, scale audit #3): GFS SAMF scale-aware factor (samfdeepcnv.f):
            _dx = getattr(self, 'dx_m', None) or 111.2e3 * 180.0 / len(self.lat)   # sigma = pi (0.2/eps_b)^2 / dx^2, eps_b clamped to 3e-4 m-1 (ours >= 3e-4 at cloud base),
            _sg = min(max(3.14 * (0.2 / 3e-4) ** 2 / _dx ** 2, 0.001), 0.999)        # Mb x (1 - sigma)^2 below 15 km: 0.966 at 9 km, 0.71 at 3 km, 1 at 80 km
            Mb = Mb * ((1.0 - _sg) ** 2 if _dx < 15000.0 else 1.0)
        if det_on: self._det = dict(D=dEta * Mb[None], Lw=Pdet * Mb[None], Mtop=top(eta) * Mb[None])                       # kg m-2 s-1 per layer: detrained air and condensate
        if not shallow and mid is None: self._cmt_M = eta * Mb[None]                                               # updraft mass flux per layer (kg m-2 s-1), for mass-flux momentum transport
        # downdraft (mf_dd = its mass flux as a share of the updraft's, ECMWF ~0.3): air from the level of free sink (lower
        # third of the cloud) is cooled to saturation by evaporating rain and sinks moist-adiabatically (moist static energy of
        # that level kept) to the ground, where it spreads out: cools and moistens the lowest layers, takes rain back up.
        sig_lfs = sig_src - 0.35 * (sig_src - sig_top); k_lfs = jnp.argmin(jnp.abs(sig - sig_lfs[None]), axis=0)
        h_d = jnp.take_along_axis(h_e, k_lfs[None], 0)[0]
        ind = (ii >= k_lfs[None]) & deep[None]                                                     # LFS down to the ground
        Td = Tn
        for _ in range(4):
            qs_ = qsat(Td, p); f_ = CP * Td + G * zc + LV * qs_ - h_d[None]; df = CP + LV * qs_ * 17.67 * 243.5 / (Td - 29.65) ** 2
            Td = jnp.clip(Td - f_ / df, 150.0, 350.0)
        q_d = qsat(Td, p); hd3 = h_d[None] * jnp.ones_like(Tn)
        last = ii == L - 1
        Fhd = jnp.where(ind & ~last, hd3 - sh(h_e), 0.0); Fqd = jnp.where(ind & ~last, q_d - sh(qn), 0.0)          # down across each layer's bottom
        q_prev = jnp.concatenate([qn[:1], q_d[:-1]], 0)
        Ev = jnp.where(ind, jnp.maximum(jnp.where(ii == k_lfs[None], q_d - qn, q_d - q_prev), 0.0), 0.0)             # evaporation into the downdraft, per unit flux
        eta_dd = S['mf_dd']
        if self.S.get('dd_ifs', 0):
            # 20 Nov (A, IFS Cy38r1 Part IV sec. 6.3.2): initial downdraft flux at the LFS = 0.35 x cloud-base updraft flux (eq. 6.13);
            # a downdraft that stays negatively buoyant to the surface has its mass flux decreased LINEARLY over the lowest 60 hPa,
            # i.e. it detrains through that layer instead of dumping all its air into the bottom model level
            eta_dd = 0.35
            sbj = jnp.asarray(self.sigb)[:, None, None]; f_bot = jnp.clip((1.0 - sbj[1:]) * ps[None] / 6000.0, 0.0, 1.0); f_top = jnp.clip((1.0 - sbj[:-1]) * ps[None] / 6000.0, 0.0, 1.0)
            Fhd = Fhd * f_bot; Fqd = Fqd * f_bot; Ev = Ev * f_top
        Ed = (Ev).sum(0); Pu = (P1 * Mb).sum(0)
        a_dd = eta_dd * jnp.minimum(1.0, Pu / jnp.maximum(eta_dd * Mb * Ed, 1e-12)) * (0.0 if shallow else 1.0)   # cannot evaporate more rain than the updraft made; none for shallow
        Md = a_dd * Mb
        if self.S.get('cld_dbg', 0) and not shallow and mid is None: self._dd = dict(Md=Md, Mb=Mb, Pu=(P1 * Mb).sum(0))   # diagnostics only
        dh_dd = (top(Fhd) - Fhd) / mass * Md; dq_dd = ((top(Fqd) - Fqd) + Ev) / mass * Md
        Pscale = jnp.clip(1.0 - Md * Ed / jnp.maximum(Pu, 1e-12), 0.0, 1.0)
        dT_dd = (dh_dd - LV * dq_dd) / CP
        if shallow: return dT1 * Mb, dq1 * Mb, jnp.zeros_like(P1), inc & deep[None], deep
        if self.S.get('cld_dbg', 0) and mid is None: self._dd.update(dTup=dT1 * Mb, dTdd=dT_dd)   # diagnostics only (K/s)
        return dT1 * Mb + dT_dd, dq1 * Mb + dq_dd, P1 * Mb * Pscale, inc & deep[None], deep
    def column(self, T, q, u, v, ps, cr, want_diag=False, rad_fresh=False, div=None, om=None):
        """All arrays nodal: T, q, u, v [L, X, Y] (SI); ps [X, Y] Pa; cr = surface carry. Returns tendencies (per second)
        and diagnostics (surface rain, surface fluxes)."""
        self._det = None; self._det_sh = None
        S = dict(self.S); S.update(cr['prm']); dt = self.dt_s; sig = jnp.asarray(self.sig)[:, None, None]; dsig = jnp.asarray(self.dsig)[:, None, None]
        sb = jnp.asarray(self.sigb)[:, None, None]; p = sig * ps; dp = dsig * ps; mass = dp / G; L = T.shape[0]
        if self.hyb:                                                                                 # D3: per-column level pressures; sig = p / ps keeps every sigma test as p / ps
            p, dp, pb_ = self.pres(ps); sig = p / ps[None]; dsig = dp / ps[None]; sb = pb_ / ps[None]; mass = dp / G
        land = self.land; sea = (~land) & (cr['sst'] > 0)
        Ts = jnp.where(sea, cr['sst'], cr['tl'])
        # heights of layer centres and interfaces above the ground
        lnr = jnp.log(jnp.maximum(sb[1:], 1e-6) / jnp.maximum(sb[:-1], 1e-6)); lnr = lnr.at[0].set(jnp.log(sb[1, 0, 0] / jnp.maximum(sig[0, 0, 0], 1e-6)) * 2.0)
        dz = RD * T * lnr / G; zi = jnp.cumsum(dz[::-1], axis=0)[::-1]                               # height of each layer's top interface
        zc = zi - dz / 2
        # ---------------- surface layer
        z1 = zc[-1]; u1, v1, T1, q1, p1 = u[-1], v[-1], T[-1], q[-1], p[-1]
        V1 = jnp.sqrt(u1 ** 2 + v1 ** 2 + S['gust'] ** 2)
        th1 = T1 * (ps / p1) ** KAP; thv1 = th1 * (1 + 0.61 * q1); thvs = Ts * (1 + 0.61 * qsat(Ts, ps))
        Z0L = cr['z0l'] if 'z0l' in cr else (self.lmap['z0'] if self.S.get('land_map', 0) else S['z0_land'])                # HR-Z0 (21 Dec): land roughness map (ERA5 forecast surface roughness) when the carry has one
        z0 = jnp.full_like(V1, 1.0) * Z0L
        ust = 0.04 * V1
        for _ in range(3):
            z0 = jnp.where(sea, S['charnock'] * ust ** 2 / G + 1.5e-5, Z0L)
            cdn = (KARM / jnp.log(z1 / z0)) ** 2; ust = jnp.sqrt(cdn) * V1
        # cd_cap10 (21 Dec, SF-1): cd_cap is a 10-m value (Powell 2003 / Donelan 2004); applied at z1 it does not cap the 10-m drag
        # (z1 85 m: Cd10 up to 4.5e-3 at 60 m/s). With cd_cap10 = 1 the cap is moved to z1 by the neutral log law: Cd(z1) = (k / (k/sqrt(cap) + ln(z1/10)))^2
        _cap = (KARM / (KARM / jnp.sqrt(S['cd_cap']) + jnp.log(z1 / 10.0))) ** 2 if self.S.get('cd_cap10', 0) else S['cd_cap']
        cdn = jnp.where(sea, jnp.minimum(cdn, _cap), cdn)
        rib = G * z1 * (thv1 - thvs) / (thv1 * V1 ** 2)
        fst = jnp.where(rib > 0, 1.0 / (1 + 10 * rib) ** 2, 1 - 10 * rib / (1 + 75 * cdn * jnp.sqrt(z1 / z0 * jnp.abs(rib))))
        cd = cdn * fst
        zt_d = wst_d = jnp.zeros_like(V1)
        if self.S.get('sfc_mo', 0):
            # sfc_mo (A/P1 drag-sink root cause, 22 Nov: ERA5 Cd10 1.28x ours, Charnock/height cleared): IFS CY47r1 Part IV ch.3
            # surface layer for MOMENTUM: free-convection gust |U|^2 = u^2 + v^2 + w*^2, w* = (z_i g/T Q0v)^(1/3), z_i 1000 m (3.17-3.18);
            # sea z0M = 0.11 nu/u* + 0.018 u*^2/g, z0H = 0.40 nu/u* (3.26); Monin-Obukhov with Dyer-Hicks unstable (3.19-3.20) and
            # Holtslag-De Bruin stable (3.22, a 1, b 2/3, c 5, d 0.35) functions, zeta = z1/L from the bulk Richardson number by
            # fixed-point iteration, |zeta| capped at 5 (sec 3.2). Heat/moisture exchange (ck) left as before (scope: momentum only).
            nu = 1.5e-5
            wst = (1000.0 * G / T1 * jnp.maximum(cr['q0v'], 0.0)) ** (1.0 / 3.0)
            Vg = jnp.sqrt(u1 ** 2 + v1 ** 2 + wst ** 2 + 0.01)
            usm = 0.04 * Vg
            def psis(zt):
                x = (1.0 - 16.0 * jnp.minimum(zt, 0.0)) ** 0.25
                pm_u = jnp.pi / 2 - 2 * jnp.arctan(x) + jnp.log((1 + x) ** 2 * (1 + x ** 2) / 8.0); ph_u = 2 * jnp.log((1 + x ** 2) / 2.0)
                zs_ = jnp.maximum(zt, 0.0); e = jnp.exp(-0.35 * zs_)
                pm_s = -(2 / 3) * (zs_ - 5 / 0.35) * e - zs_ - (2 / 3) * 5 / 0.35
                ph_s = -(2 / 3) * (zs_ - 5 / 0.35) * e - (1 + (2 / 3) * zs_) ** 1.5 - (2 / 3) * 5 / 0.35 + 1
                return jnp.where(zt < 0, pm_u, pm_s), jnp.where(zt < 0, ph_u, ph_s)
            z0m = jnp.where(sea, 0.11 * nu / usm + S['charnock'] * usm ** 2 / G, Z0L); z0h = jnp.where(sea, 0.40 * nu / usm, Z0L / 10.0)
            ribg = G * z1 * (thv1 - thvs) / (thv1 * Vg ** 2)
            zt = jnp.zeros_like(Vg)
            for _ in range(6):
                pm, ph = psis(zt)
                lm = jnp.log(z1 / z0m) - pm; lh = jnp.log(z1 / z0h) - ph
                zt = jnp.clip(ribg * lm ** 2 / jnp.maximum(lh, 0.5), -5.0, 5.0)
                usm = KARM * Vg / jnp.maximum(lm, 1.0)
                z0m = jnp.where(sea, 0.11 * nu / jnp.maximum(usm, 0.01) + S['charnock'] * usm ** 2 / G, Z0L); z0h = jnp.where(sea, 0.40 * nu / jnp.maximum(usm, 0.01), Z0L / 10.0)
            pm, ph = psis(zt)
            cd_mo = (KARM / jnp.maximum(jnp.log(z1 / z0m) - pm, 1.0)) ** 2 * (Vg / V1) ** 2   # stress = rho cd V1 u1 with the gusty |U|
            cd = jnp.where(sea, cd, cd_mo) if self.S.get('sfc_mo_land', 0) else cd_mo                 # sfc_mo_land (25 Nov): MO momentum over LAND only (ocean part = the 0.7 m cost?)
            # sfc_mo_h (24 Nov, Land night BL 5-why: night H half of ERA5): the same MO / Holtslag-De Bruin solution for HEAT over land,
            # ck = kappa^2 / ((ln(z1/z0m) - psi_m)(ln(z1/z0h) - psi_h)) (IFS 3.2), replacing cdn x Louis-sharp fst there; sea unchanged
            ck_mo = KARM ** 2 / (jnp.maximum(jnp.log(z1 / z0m) - pm, 1.0) * jnp.maximum(jnp.log(z1 / z0h) - ph, 1.0)) * (Vg / V1)
            zt_d, wst_d = zt, wst
        # ck is a 10-m-height value (bulk formulas, COARE): brought to the lowest model level (~80 m) with the log law;
        # using it directly with the faster wind up there overstated sea evaporation by ~30% (ck_z=1 on, 0 off; off until tested)
        zfac = jnp.where(sea, (jnp.log(10.0 / z0) / jnp.log(z1 / z0)) ** 2, 1.0) ** S['ck_z']
        ckn = jnp.where(sea, S['ck'] * zfac, 0.8 * cdn); ck = ckn * fst
        if self.S.get('sfc_mo', 0) and self.S.get('sfc_mo_h', 0): ck = jnp.where(sea, ck, ck_mo)
        rho = p1 / (RD * T1 * (1 + 0.61 * q1)); ust = jnp.sqrt(cd) * V1
        # land_wilt 1 (31 Dec, LAND-9): soil-water limit with a wilting point, IFS HTESSEL medium soil (theta - 0.151) / (0.347 - 0.151); before: theta / 0.3375
        fsw = jnp.clip((cr['w'] / (S['bucket'] * 1000) * 0.45 - 0.151) / (0.347 - 0.151), 0, 1) if self.S.get('land_wilt', 0) else jnp.clip(cr['w'] / (0.75 * S['bucket'] * 1000), 0, 1)
        beta = jnp.where(sea, 1.0, fsw)
        # land_rs > 0 (track / P4 root cause, 5 Nov): land evaporation through a SURFACE resistance in series with the
        # aerodynamic one (Monteith 1965; Jarvis 1976; ECMWF TESSEL / ISBA): E = rho (q_s - q_1) / (r_a + r_s),
        # r_a = 1 / (ck V1), r_s = land_rs / f(soil water) (land_rs = minimum surface resistance, s/m; f = the bucket stress
        # factor above). Without it the land evaporated like open water: April central India LE 470-620 W/m2 at midday,
        # H ~ 0 -> cold land, high pressure over central India, dry-season rain excess.
        beta = jnp.where((S['land_rs'] > 0) & ~sea, 1.0 / (1.0 + ck * V1 * S['land_rs'] / jnp.maximum(beta, 0.02)), beta)
        if self.S.get('land_rc', 0):
            # land_rc (P5b TN dry-bias root cause, 22 Nov: land_rs named): IFS/TESSEL tiles (Part IV 8.2.3, eqs 8.8-8.17, 8.21):
            #   E_i = rho (q_sat - q_1) / (r_a + r_i), grid box E = sum C_i E_i over low vegetation, high vegetation, bare soil;
            #   r_c = (r_s,min / LAI) f1(Rs) f2(theta) f3(D_a)   (8.9),  1/f1 = min[1, (b Rs + c) / (a (b Rs + 1))], a 0.81,
            #   b 0.004 W-1 m2, c 0.05 (8.10);  f2 = 1 / (soil-water stress, here the bucket fraction as theta index) (8.11);
            #   1/f3 = exp(-g_D D_a), D_a in hPa, g_D > 0 for high vegetation only (8.14);  bare soil r_soil = 50 f2 (8.15).
            # Not included (stated): interception reservoir and snow tiles.
            Vg = self.veg; bs = fsw; f2 = 1.0 / jnp.maximum(bs, 0.02)
            bR = 0.004 * jnp.maximum(cr['swd'], 0.0); f1 = 1.0 / jnp.minimum(1.0, (bR + 0.05) / (0.81 * (bR + 1.0)))
            e1 = q1 * p1 / (0.622 + 0.378 * q1); es1 = 611.2 * jnp.exp(17.67 * (T1 - 273.15) / (T1 - 29.65)); Da = jnp.maximum(es1 - e1, 0.0) / 100.0
            gav = ck * V1                                                                           # 1 / r_a
            b_l = 1.0 / (1.0 + gav * Vg['rl'] * f1 * f2); b_h = 1.0 / (1.0 + gav * Vg['rh'] * f1 * f2 * jnp.exp(Vg['gd'] * Da))
            b_b = 1.0 / (1.0 + gav * 50.0 * f2)
            beta = jnp.where(self.land, Vg['cvl'] * b_l + Vg['cvh'] * b_h + (1.0 - Vg['cvl'] - Vg['cvh']) * b_b, beta)
        # sfc_sal > 0 (P4, 5 Nov): saturation humidity over sea water is 2 % lower than over fresh water (salinity, as in COARE 3.5
        # and the IFS: q_s = 0.98 q_sat(SST)). Without it ocean evaporation is ~5 % too large (flux_check vs COARE).
        fsal = jnp.where(sea & (S['sfc_sal'] > 0), 0.98, 1.0)
        E = rho * ck * V1 * beta * jnp.maximum(fsal * qsat(Ts, ps) - q1, -1e-3)                    # kg m-2 s-1
        H = rho * CP * ck * V1 * (Ts - th1)                                                         # W m-2 (lowest-level air brought to surface pressure)
        taux = -rho * cd * V1 * u1; tauy = -rho * cd * V1 * v1
        if 'flx' in cr:                                                                                # prescribed surface fluxes (column tests only: BOMEX etc.): H W m-2, E kg m-2 s-1, ust m/s
            H, E, ust = cr['flx']; cd = (ust / V1) ** 2; taux = -rho * cd * V1 * u1; tauy = -rho * cd * V1 * v1
        # ---------------- boundary layer: K-profile with implicit diffusion
        th = T * (ps / p) ** KAP; thv = th * (1 + 0.61 * q)
        wstar = jnp.cbrt(jnp.maximum(G / thv1 * (H / (rho * CP) + 0.61 * th1 * E / rho), 0) * 1000.0)
        Vz2 = u ** 2 + v ** 2 + 1e-2; excess = jnp.where(H > 0, 6.5 * H / (rho * CP) / jnp.maximum(ust, 0.1), 0.0)
        if self.S.get('bl_exc_ws', 0) > 0:
            # bl_exc_ws (24 Nov, Land BL day 5-why): Troen & Mahrt (1986) thermal excess = b w'theta'_0 / w_s with the mixed-layer velocity
            # w_s = (u*^3 + 7 eps kappa w*^3)^(1/3), not u* (u* gave ~2.65 K by day over 20-40 N land, w_s gives ~0.5 K; the IFS diagnostic
            # BLH uses no excess at all). w* from the 1000 m first guess (wstar above).
            ws0 = jnp.cbrt(ust ** 3 + 7.0 * 0.1 * KARM * wstar ** 3)
            excess = jnp.where(H > 0, 6.5 * H / (rho * CP) / jnp.maximum(ws0, 0.1), 0.0)
        rib_z = G * zc * (thv - (thv1 + excess)) / (thv1 * Vz2)
        above = rib_z > 0.25
        hbl = jnp.clip(jnp.min(jnp.where(above, zc, 3000.0), axis=0), 100.0, 3000.0)
        # bl_lcl > 0 (P1, 4 Nov): in a cloud-topped boundary layer the dry K-profile mixes only up to cloud base (the lifting
        # condensation level of the lowest-level air); above it the transport belongs to the cumulus scheme (IFS EDMF,
        # Part IV ch. 3). F2 had the BL top above the LCL in 77-100 % of tropical columns (870 vs 550 m) and moistened
        # 850-925 hPa by +2.3..+2.8 g/kg/day -> the low cloud deck.
        e1_ = jnp.maximum(q1 * p1 / (0.622 + 0.378 * q1), 1.0); Td1_ = 243.5 * jnp.log(e1_ / 611.2) / (17.67 - jnp.log(e1_ / 611.2)) + 273.15
        zlcl = jnp.maximum(125.0 * (T1 - Td1_), 0.0)
        # bl_lcl = 2 (12 Nov): cloud base ABOVE GROUND = height of the lowest level + its LCL (the 125 m/K estimate is relative to
        # the parcel's own level; bl_lcl = 1 measured it from the ground, ~70-100 m too low). ERA5 BL height over the 40S-40N ocean is
        # 786 m vs the model's 412 m (flux_vs_era5.py).
        zcb = zlcl + jnp.where(S['bl_lcl'] > 1.5, zc[-1], 0.0)
        hblm = hbl                                                                                  # bl_mom: depth for wind, before the cloud-base limit
        hbl = jnp.where((S['bl_lcl'] > 0) & (zcb < hbl), jnp.maximum(zcb, 100.0), hbl)
        if self.S.get('bl_vh', 0) in (1, 2):
            # bl_vh (22 Dec, storm over-deepening 5-why, docs/agents/deep.md): in a storm core the lowest air is nearly saturated, so the
            # cloud-base limit (bl_lcl) cuts the mixing depth to ~100-300 m although the turbulence there is driven by SHEAR and passes cloud base.
            # Shear-driven depth after Vogelezang & Holtslag (1996), as for hurricane K-profile schemes (NOAA repository 49013, eq. 16):
            # Ri(z) = g/thv1 (thv - thv1)(z - z1) / ((u-u1)^2 + (v-v1)^2 + 100 u*^2) reaches 0.25, linear between levels. Sea only.
            riv = G / thv1 * (thv - thv1) * (zc - zc[-1:]) / ((u - u1) ** 2 + (v - v1) ** 2 + 100.0 * ust ** 2 + 1e-3)
            _n = zc.shape[0]; kv = jnp.max(jnp.where(riv > 0.25, jnp.arange(_n)[:, None, None], -1), axis=0); kv_ = jnp.clip(kv, 0, _n - 2)
            _ta = lambda X, k: jnp.take_along_axis(X * jnp.ones_like(T), k[None], 0)[0]
            _w = jnp.clip((0.25 - _ta(riv, kv_ + 1)) / jnp.maximum(_ta(riv, kv_) - _ta(riv, kv_ + 1), 1e-6), 0.0, 1.0)
            hvh = jnp.clip(_ta(zc, kv_ + 1) + _w * (_ta(zc, kv_) - _ta(zc, kv_ + 1)), 0.0, 3000.0)
            # bl_vh 2: weighted by the mechanical share u*^3 / (u*^3 + 7 eps kappa w*^3) of the Troen-Mahrt mixing velocity (w*^3 = B h): in a buoyant
            # trade-wind layer cloud base stays the limit (P1 fix, 4 Nov), in a storm the shear depth applies
            _B = jnp.maximum(G / thv1 * (H / (rho * CP) + 0.61 * th1 * E / rho), 0)
            _m = ust ** 3 / jnp.maximum(ust ** 3 + 7.0 * 0.1 * KARM * _B * hvh, 1e-9) if self.S['bl_vh'] >= 2 else 1.0
            hbl = jnp.where(sea, hbl + _m * jnp.maximum(hvh - hbl, 0.0), hbl)
        # pbl_tm = 1: Troen & Mahrt (1986) / Hong & Pan (1996) as in NCEP and ECMWF-type K-profiles: w* from the actual
        # boundary-layer height, ws = (u*^3 + 7 eps kappa w*^3)^(1/3) with eps = 0.1 (the old line had 0.6 x 0.1 x kappa:
        # ~12x too small, so daytime mixing was ~2.3x too weak), and a counter-gradient heat/moisture flux (below)
        bflux = jnp.maximum(G / thv1 * (H / (rho * CP) + 0.61 * th1 * E / rho), 0)
        wstar = jnp.where(S['pbl_tm'] > 0, jnp.cbrt(bflux * hbl), wstar)
        ws = jnp.where(S['pbl_tm'] > 0, jnp.cbrt(ust ** 3 + 7.0 * 0.1 * KARM * wstar ** 3), jnp.cbrt(ust ** 3 + 0.6 * KARM * wstar ** 3 * 0.1))
        zh = zi[1:]                                                                                 # interior interfaces (between k and k+1), height above ground
        Kbl = KARM * ws * zh * (1 - jnp.clip(zh / hbl, 0, 1)) ** 2
        dUdz = jnp.sqrt((u[:-1] - u[1:]) ** 2 + (v[:-1] - v[1:]) ** 2) / jnp.maximum(zc[:-1] - zc[1:], 1.0)
        rii = G * (thv[:-1] - thv[1:]) / (thv[1:] * (zc[:-1] - zc[1:])) / jnp.maximum(dUdz ** 2, 1e-6)
        Kfree = 30.0 ** 2 * dUdz * jnp.where(rii > 0, 1.0 / (1 + 10 * rii) ** 2, jnp.sqrt(1 - 18 * jnp.minimum(rii, 0)))
        Kh = jnp.clip(jnp.maximum(Kbl, Kfree), 0.0, 500.0); Km = Kh
        if self.S.get('fa_ltg', 0) > 0:
            # fa_ltg (1 Dec, Day-10 5-why; IFS CY47r1 Part IV 3.3.2 eqs. 3.53, 3.56): stable layers above the BL use the revised Louis-Tiedtke-
            # Geleyn long-tail functions (b 5, d 1) and 1/l = 1/(kappa z) + 1/30 m, momentum and heat separately, instead of the 'sharp'
            # 1/(1 + 10 Ri)^2 for both (at Ri 1: 0.008 vs IFS 0.124 M / 0.066 H). Unstable layers keep the current form.
            lfa = 1.0 / (1.0 / (KARM * jnp.maximum(zh, 1.0)) + 1.0 / 30.0); rp_ = jnp.maximum(rii, 0.0)
            fmf = 1.0 / (1.0 + 10.0 * rp_ / jnp.sqrt(1.0 + rp_)); fhf = 1.0 / (1.0 + 10.0 * rp_ * jnp.sqrt(1.0 + rp_))
            Kfm = jnp.where(rii > 0, lfa ** 2 * dUdz * fmf, Kfree); Kfh = jnp.where(rii > 0, lfa ** 2 * dUdz * fhf, Kfree)
            Kh = jnp.clip(jnp.maximum(Kbl, Kfh), 0.0, 500.0); Km = jnp.clip(jnp.maximum(Kbl, Kfm), 0.0, 500.0)
        if self.S.get('sbl_ifs', 0) > 0:
            # sbl_ifs (24 Nov, Land night BL 5-why; IFS Cy47r1 Part IV 3.3.2(b)): where the surface buoyancy flux is <= 0 (stable BL) the
            # K-profile kappa u* z (1 - z/h)^2 has no stability dependence. The IFS uses K = l^2 |dU/dz| f_LTG(Ri) (revised Louis-Tiedtke-
            # Geleyn, b = 5, d = 1: f_m = 1/(1 + 2 b Ri (1 + d Ri)^-1/2), f_h = 1/(1 + 2 b Ri (1 + d Ri)^1/2)), 1/l = 1/(kappa z) + 1/lambda,
            # lambda = 0.1 h_BL inside the stable BL. Above the BL our Kfree (lambda 30 m, as the IFS) is kept.
            stab_c = (G / thv1 * (H / (rho * CP) + 0.61 * th1 * E / rho)) <= 0.0
            lam = jnp.maximum(0.1 * hbl, 10.0)[None]; lmix = 1.0 / (1.0 / (KARM * zh) + 1.0 / lam)
            rip = jnp.maximum(rii, 0.0)
            fm = 1.0 / (1.0 + 10.0 * rip / jnp.sqrt(1.0 + rip)); fh = 1.0 / (1.0 + 10.0 * rip * jnp.sqrt(1.0 + rip))
            inb = stab_c[None] & (zh < hbl[None])
            Kh = jnp.where(inb, jnp.clip(lmix ** 2 * dUdz * fh, 0.0, 500.0), Kh); Km = jnp.where(inb, jnp.clip(lmix ** 2 * dUdz * fm, 0.0, 500.0), Km)
        if self.S.get('bl_vh', 0) >= 3:
            # bl_vh 3 (23 Dec, docs/agents/deep.md F + review_bl.md): the cloud-base cap stays, the missing SHEAR mixing above it is added:
            # K = l^2 (S^2 - max(N^2, 0))^(1/2), 1/l^2 = 1/(kappa z)^2 + 1/(75 m)^2 (Bryan & Rotunno 2009; Bryan et al. 2017 eqs 1-2). N^2 is the moist
            # value in the cloudy part of the box (the model's own cloud fraction): g/T (dT/dz + Gamma_m)(1 + L qs/(R T)), dry elsewhere; the condensate
            # loading term is left out. max(N^2, 0): buoyant mixing stays with the cumulus schemes. Not inside a stable boundary layer (sbl_ifs).
            dzv = jnp.maximum(zc[:-1] - zc[1:], 1.0); Tb = 0.5 * (T[:-1] + T[1:]); pbv = 0.5 * (p[:-1] + p[1:]); qsv = qsat(Tb, pbv); lr = LV * qsv / (RD * Tb)
            Gm = G / CP * (1 + lr) / (1 + LV ** 2 * qsv * 0.622 / (CP * RD * Tb ** 2))
            N2d = G * (thv[:-1] - thv[1:]) / (0.5 * (thv[:-1] + thv[1:]) * dzv); N2m = G / Tb * ((T[:-1] - T[1:]) / dzv + Gm) * (1 + lr)
            ac = jnp.clip(0.5 * (cr['cfa'][:-1] + cr['cfa'][1:]), 0.0, 1.0) if 'cfa' in cr else 0.0
            K3 = jnp.sqrt(jnp.maximum(dUdz ** 2 - jnp.maximum(ac * N2m + (1 - ac) * N2d, 0.0), 0.0)) / (1.0 / (KARM * jnp.maximum(zh, 1.0)) ** 2 + 1.0 / 75.0 ** 2)
            if self.S['bl_vh'] >= 4:                                                                # bl_vh 4: only the cloudy part of the box (clear-air mixing unchanged)
                K3 = ac * jnp.sqrt(jnp.maximum(dUdz ** 2 - jnp.maximum(N2m, 0.0), 0.0)) / (1.0 / (KARM * jnp.maximum(zh, 1.0)) ** 2 + 1.0 / 75.0 ** 2)
            stab3 = ((H + 0.61 * CP * th1 * E) <= 0.0)[None] & (zh < hbl[None])
            K3 = jnp.where(stab3, 0.0, jnp.clip(K3, 0.0, 500.0)); Kh = jnp.maximum(Kh, K3); Km = jnp.maximum(Km, K3)
        if self.S.get('bl_mom', 0) > 0:
            # bl_mom (30 Dec, BLM-1; docs/agents/bltop.md): the cloud-base cut (bl_lcl) is for heat and moisture; with it only 3-9 % of the surface stress
            # reaches 550 m in trades (LES 25-65 %), so the wind at 925 hPa runs too fast all round the tropics (ZON-1). Cumulus carry wind across cloud base;
            # the wind keeps the K-profile with the depth from the bulk Richardson number (0.25) before that cut. Unstable surface only.
            unsm = ((H + 0.61 * CP * th1 * E) > 0.0)[None]; hbm = jnp.maximum(hblm, hbl)
            wsm = jnp.where(S['pbl_tm'] > 0, jnp.cbrt(ust ** 3 + 7.0 * 0.1 * KARM * bflux * hbm), ws)
            Kmm = KARM * wsm * zh * (1 - jnp.clip(zh / hbm, 0, 1)) ** 2
            Km = jnp.where(unsm, jnp.clip(jnp.maximum(Km, Kmm), 0.0, 500.0), Km)
        bli = None
        if self.S.get('bl_ifs', 0) > 0:                                                             # IFS Cy50r1 sec. 3.3 for unstable surfaces (bl_ifs.py, 23 Dec); replaces the cloud-base cut there
            bli = bl_ifs.unstable(T, q, u, v, p * jnp.ones_like(T), zc, zh, th, thv, ps, H, E, ust, rho, mass, dt); uns = (H + 0.61 * CP * th1 * E) > 0
            Kh = jnp.where(uns[None], jnp.clip(bli[0], 0.0, 500.0), Kh); Km = jnp.where(uns[None], jnp.clip(bli[1], 0.0, 500.0), Km); hbl = jnp.where(uns, bli[4], hbl)
        if self.S.get('bl_entr', 0) > 0:
            # bl_entr (11 Nov, IFS Cy50r1 Part IV eq. 3.50): entrainment at the top of the convective boundary layer, w'thv'_top =
            # -0.2 w'thv'_surface, as a diffusion coefficient on the first interface at/above the BL top: K_e = 0.2 B_s dz / dthv.
            # Mixes free-tropospheric (dry, warm) air into the boundary layer; our K-profile goes to zero there and had no such flux.
            Bs = jnp.maximum(H / (rho * CP) + 0.61 * th1 * E / rho, 0.0)                              # surface virtual heat flux, K m s-1
            kt = jnp.argmax(zh >= hbl[None], axis=0)                                                    # first interface at/above the BL top
            dzh = jnp.maximum(zc[:-1] - zc[1:], 1.0); dthv = jnp.maximum(thv[:-1] - thv[1:], 0.1)
            Ke = 0.2 * Bs[None] * dzh / dthv
            top = (jnp.arange(Kh.shape[0])[:, None, None] == kt[None]) & (Bs[None] > 0)
            Kh = jnp.where(top, jnp.clip(jnp.maximum(Kh, Ke), 0.0, 500.0), Kh)
        rhoh = 0.5 * (p[:-1] / (RD * T[:-1]) + p[1:] / (RD * T[1:])); coef = rhoh * Kh / jnp.maximum(zc[:-1] - zc[1:], 1.0)   # kg m-2 s-1
        A = jnp.concatenate([jnp.zeros_like(coef[:1]), coef], 0); C_ = jnp.concatenate([coef, jnp.zeros_like(coef[:1])], 0)
        a = -dt * A / mass; c = -dt * C_ / mass; b = 1 - a - c
        def diffuse(X, sfc):
            rhs = X.at[-1].add(dt * sfc / mass[-1]); return (tridiag(a, b, c, rhs) - X) / dt
        if self.S.get('sbl_ifs', 0) > 0 or self.S.get('fa_ltg', 0) > 0 or bli is not None or self.S.get('bl_mom', 0) > 0:                             # momentum with its own K (f_m), heat/moisture with f_h
            coefm = rhoh * Km / jnp.maximum(zc[:-1] - zc[1:], 1.0)
            am = -dt * jnp.concatenate([jnp.zeros_like(coefm[:1]), coefm], 0) / mass; cm_ = -dt * jnp.concatenate([coefm, jnp.zeros_like(coefm[:1])], 0) / mass; bm = 1 - am - cm_
        else:
            am, bm, cm_ = a, b, c
        if self.S.get('tofd', 0) > 0 and getattr(self, 'gw', None) is not None:
            # tofd (24 Nov, Land night BL 5-why; IFS Cy47r1 Part IV eqs. 3.58-3.59, Beljaars et al. 2004): turbulent orographic form drag
            # dU/dt = -C(z) |U| U, C = alpha beta Cmd Ccorr 2.109 exp(-(z/1500)^1.5) a2 z^-1.2, alpha 35, beta 1, Cmd 0.005, Ccorr 0.6,
            # a1 = sigma_flt^2 / (IH kflt^n1), a2 = a1 k1^(n1 - n2), n1 -1.9, n2 -2.8, k1 0.003, kflt 0.00035, IH 0.00102 (sigma_flt = std of
            # FILTERED sub-grid orography). |U| from the old level, U implicit, solved with the diffusion (as VDFTOFDC/VDFDIFM).
            sgf = self.gw['mu']; a1 = sgf ** 2 / (0.00102 * 0.00035 ** (-1.9)); a2 = a1 * 0.003 ** (-1.9 + 2.8)
            zz = jnp.maximum(zc, 1.0); Ct = 35.0 * 1.0 * 0.005 * 0.6 * 2.109 * jnp.exp(-(zz / 1500.0) ** 1.5) * a2[None] * zz ** (-1.2)
            Ut = jnp.sqrt(u ** 2 + v ** 2); bm = bm + dt * Ct * Ut
        def diffuse_m(X, sfc):
            rhs = X.at[-1].add(dt * sfc / mass[-1]); return (tridiag(am, bm, cm_, rhs) - X) / dt
        du = diffuse_m(u, taux); dv = diffuse_m(v, tauy); dq = diffuse(q, E)
        # drag_imp > 0 (P2 crash 2, 5 Nov): surface stress IMPLICIT in the lowest-layer wind (backward Euler, as IFS / GFS):
        # tau = -rho cd V1 u^{n+1}. Explicit form overshoots when dt rho cd V1 / (layer mass) > 2: 75-level 7-hPa bottom layer
        # with a 100 m mixing depth (cloud-base limit) -> wind sign flip with growing amplitude (trace: 93 -> 743 m/s in 3 steps).
        cdv = rho * cd * V1
        def drag_imp(X):
            b2 = bm.at[-1].add(dt * cdv / mass[-1]); return (tridiag(am, b2, cm_, X) - X) / dt
        di = S['drag_imp'] > 0
        du = jnp.where(di, drag_imp(u), du); dv = jnp.where(di, drag_imp(v), dv)
        taux = jnp.where(di, -cdv * (u1 + dt * du[-1]), taux); tauy = jnp.where(di, -cdv * (v1 + dt * dv[-1]), tauy)
        dubl_, dvbl_ = du, dv
        dth = diffuse(th, H / CP * (ps / p1) ** KAP)
        # sfc_imp > 0 (P2, 4 Nov): surface heat and moisture fluxes IMPLICIT in the lowest layer (backward Euler, as in IFS /
        # GFS). Explicit form is unstable when dt * rho ck V1 / (layer mass) > 2: thin 75-level bottom layers (7 hPa) with
        # 50-100 m/s winds over the Andes gave H up to 12 kW/m2 and the blow-up. Flux = chv (X_s - X_1^{n+1}).
        chv = rho * ck * V1; fk = (ps / p1) ** KAP; qss = fsal * qsat(Ts, ps)
        def diffuse_imp(X, coef, Xs):
            b2 = b.at[-1].add(dt * coef / mass[-1]); rhs = X.at[-1].add(dt * coef * Xs / mass[-1])
            return (tridiag(a, b2, c, rhs) - X) / dt
        dth_i = diffuse_imp(th, chv * fk, Ts); dq_i = diffuse_imp(q, chv * beta, qss)
        imp = S['sfc_imp'] > 0 if 'flx' not in cr else False
        dth = jnp.where(imp, dth_i, dth); dq = jnp.where(imp, dq_i, dq)
        H = jnp.where(imp, CP * chv * (Ts - (th[-1] + dt * dth_i[-1])), H)                         # fluxes consistent with the implicit step
        E = jnp.where(imp, chv * beta * (qss - (q[-1] + dt * dq_i[-1])), E)
        # counter-gradient transport (pbl_tm): upward flux rho K gamma inside the boundary layer, gamma = 6.5 w'x'_0 / (ws h)
        inbl = (zh < hbl[None]) & (S['pbl_tm'] > 0) & (H > 0)[None]
        wsh = jnp.maximum(ws * hbl, 1e-3)
        g_th = 6.5 * (H / (rho * CP)) * (ps / p1) ** KAP / wsh; g_q = 6.5 * (E / rho) / wsh
        def cg(gam):
            # Troen-Mahrt: flux = K_profile * gamma = rho kappa z (1 - z/h)^2 * 6.5 w'x'_0 / h  (ws cancels) <= 0.39 rho w'x'_0.
            # It must use the profile K (Kbl), NOT Kh = max(Kbl, Kfree) clipped at 500: with Kfree or the clip, ws no longer
            # cancels and the explicit flux becomes K/ws-times the surface flux (3 Nov: 75-level blow-up starts here)
            F = jnp.where(inbl, rhoh * jnp.clip(Kbl, 0.0, 500.0) * gam[None], 0.0)                  # kg m-2 s-1 x unit, upward, at interfaces
            z0_ = jnp.zeros_like(F[:1]); return (jnp.concatenate([F, z0_], 0) - jnp.concatenate([z0_, F], 0)) / mass
        dth = dth + cg(g_th); dq = dq + cg(g_q)
        if bli is not None: dth = dth + jnp.where(uns[None], bli[2], 0.0); dq = dq + jnp.where(uns[None], bli[3], 0.0)   # dry mass flux of heat and water (3.42-3.43)
        # edmf > 0 (10 Nov, IFS Cy50r1 Part IV ch. 3, eqs. 3.42-3.43 with the plume of eqs. 6.18-6.20 and 6.10): dry boundary-layer
        # MASS FLUX (the 'MF' of EDMF). A surface thermal (w* of eq. 6.20 from the lowest level; excess dT = 1.5 H/(rho cp w*) in [0.2, 1] K, dq = 1.5 E/(rho w*) in
        # [1e-4, 5e-4]) rises with entrainment 0.8/z + 3e-4; its kinetic energy follows eq. 6.10; it stops where it saturates (cloud
        # base: above that the shallow scheme carries the flux) or where w = 0. M = 0.1 rho sigma_w (z/zn)(1 - z/zi)^2,
        # sigma_w = (1.2 u*^3 + 1.5 kappa w*^3 zn/zi)^(1/3) (1 - zn/zi)^(1/2). Heat and moisture only (not momentum); energy and
        # water conserved (pure redistribution); explicit, CFL-limited (M dt <= 0.5 layer mass).
        if self.S.get('edmf', 0) > 0:
            wst = jnp.cbrt(jnp.maximum(bflux, 0.0) * hbl); act0 = (bflux > 0) & (H > 0)
            wsx = jnp.maximum(jnp.cbrt(1.2 * jnp.maximum(ust, 0.1) ** 3 + 1.5 * KARM * zc[-1] * jnp.maximum(bflux, 0.0)), 0.1)   # eq. 6.20: surface-layer w*, z = lowest level
            dTx = jnp.clip(1.5 * H / (rho * CP * wsx), 0.2, 1.0); dqx = jnp.clip(1.5 * E / (rho * wsx), 1e-4, 5e-4)
            psf = ps
            def emf(c, x):
                thu, qu, Ku, alive, zp = c; th_k, q_k, thv_k, z_k, p_k = x
                first = zp < 0
                dzk = jnp.where(first, 0.0, jnp.maximum(z_k - zp, 0.0)); eps = 0.8 / jnp.maximum(z_k, 10.0) + 3e-4
                thu1 = jnp.where(first, th_k + dTx, thu + eps * dzk * (th_k - thu)); qu1 = jnp.where(first, q_k + dqx, qu + eps * dzk * (q_k - qu))
                Tu = thu1 * (p_k / psf) ** KAP; sat = qu1 >= qsat(Tu, p_k)
                b = (thu1 * (1 + 0.61 * qu1) - thv_k) / thv_k
                K1 = jnp.where(first, 0.5 * wsx ** 2, (Ku + dzk * G * b / 3.0) / (1.0 + dzk * eps * 2.0 * 1.949))
                al = jnp.where(first, act0, alive & (K1 > 0) & ~sat)
                return (thu1, qu1, K1, al, z_k), (al, thu1, qu1)
            xs_e = tuple(a_[::-1] for a_ in (th, q, thv, zc, p * jnp.ones_like(th)))
            zz = jnp.zeros_like(ps)
            _, (al_e, thu_e, qu_e) = jax.lax.scan(emf, (zz, zz, zz, jnp.zeros(ps.shape, bool), zz - 1.0), xs_e)
            al_e, thu_e, qu_e = al_e[::-1], thu_e[::-1], qu_e[::-1]
            zi_mf = jnp.max(jnp.where(al_e, zc + 0.5 * dz, 0.0), axis=0)                          # top interface of the highest active layer
            zn = zc[-1]; ok_mf = act0 & (zi_mf > zn)
            rzi = jnp.clip(zn / jnp.maximum(zi_mf, 1.0), 0.0, 1.0)
            sigw = jnp.cbrt(1.2 * ust ** 3 + 1.5 * KARM * wst ** 3 * rzi) * jnp.sqrt(jnp.maximum(1.0 - rzi, 0.0))
            Msf = 0.1 * rho * sigw
            Mi = Msf[None] * (zh / jnp.maximum(zn, 1.0)[None]) * jnp.clip(1.0 - zh / jnp.maximum(zi_mf, 1.0)[None], 0.0, 1.0) ** 2
            Mi = jnp.where(ok_mf[None] & al_e[1:] & (zh < zi_mf[None]), Mi, 0.0)                    # interface k|k+1 needs the plume at k+1
            Mi = jnp.minimum(Mi, 0.5 * jnp.minimum(mass[:-1], mass[1:]) / dt)
            Fth = Mi * (thu_e[1:] - th[1:]); Fq = Mi * (qu_e[1:] - q[1:])                           # upward, upwind (plume excess of the layer below)
            zf = jnp.zeros_like(Fth[:1])
            dth = dth + (jnp.concatenate([Fth, zf], 0) - jnp.concatenate([zf, Fth], 0)) / mass
            dq = dq + (jnp.concatenate([Fq, zf], 0) - jnp.concatenate([zf, Fq], 0)) / mass
        dT = dth * (p / ps) ** KAP
        dTbl, dqbl = dT, dq                                                                         # boundary-layer part (kept out of SPPT)
        # ---------------- convection (Betts-Miller-Janjic type)
        # conv_dt (s, TRG 16 Dec): convection sees the boundary-layer forcing of a reference step max(dt, conv_dt) - the trigger was
        # time-step dependent (deep convection off at the 9 km 252-s step); 0 = off (global: dt, unchanged)
        # conv_every = k > 1 (TRG-3, 16 Dec, regional only): convection refreshed once every k physics calls and its tendencies held in
        # the carry ('conv'), like the radiation cache; at a refresh it sees the boundary-layer increments ACTUALLY accumulated over
        # the k calls (not extrapolated, cf. TRG-1) and relaxes over the interval k*dt. 0/1 = off (global graph unchanged).
        ck = int(self.S.get('conv_every', 0)); csplit = ck > 1 and 'conv' in cr; dt0 = dt
        if csplit:
            CV = cr['conv']; fr_c = (jnp.round(cr['t'] / dt0).astype(jnp.int32) % ck) == ck - 1
            st_c = (jnp.round(cr['t'] / dt0).astype(jnp.int32) % ck) == 0                           # first call of an interval: store its start state
            T0c = jnp.where(st_c, T, CV['T0c']); q0c = jnp.where(st_c, q, CV['q0c'])
            accT = CV['accT'] + dt0 * dT; accq = CV['accq'] + dt0 * dq
            Tn = T0c + accT; qn = jnp.maximum(q0c + accq, 0); dt = ck * dt0                          # TRG-3b: start state + BL forcing (TRG-3 counted it twice)
        else:
            dtc = max(dt, float(self.S.get('conv_dt', 0.0)))
            Tn = T + dtc * dT; qn = jnp.maximum(q + dtc * dq, 0)
        the_l = Tn * (100000.0 / p) ** KAP * jnp.exp(LV * qn / (CP * Tn))
        low = sig >= 0.87; ksrc = jnp.argmax(jnp.where(low, the_l, -1.0), axis=0)
        take = lambda X: jnp.take_along_axis(X, ksrc[None], axis=0)[0]
        Tsrc, qsrc, psrc = take(Tn), take(qn), take(p * jnp.ones_like(Tn)); the = take(the_l)
        Td = Tsrc * (p / psrc) ** KAP; Tm = Tn
        for _ in range(6):
            qs_ = qsat(Tm, p); ex = (100000.0 / p) ** KAP * jnp.exp(LV * qs_ / (CP * Tm))
            f_ = Tm * ex - the; df = ex * (1 + LV ** 2 * qs_ / (CP * RV * Tm ** 2) - LV * qs_ / (CP * Tm)); Tm = jnp.clip(Tm - f_ / df, 150.0, 350.0)
        # freezing: above the 0 C level part of the cloud water freezes and gives up its latent heat of fusion (3.34e5 J/kg),
        # warming the rising air (ignored by a liquid-only moist adiabat: tropical upper troposphere ~2-3 K too cold).
        # bmj_ice = share of the condensed water that freezes in the updraft (the rest has rained out first).
        fice = jnp.clip((273.15 - Tm) / 20.0, 0.0, 1.0); qs_m = qsat(Tm, p); gam_m = 1 + LV ** 2 * qs_m / (CP * RV * Tm ** 2)
        Tm = Tm + S['bmj_ice'] * 3.34e5 * fice * jnp.maximum(qsrc[None] - qs_m, 0.0) / (CP * gam_m)
        Tp = jnp.where(qsrc < qsat(Td, p), Td, Tm)
        abovesrc = sig < jnp.take_along_axis(sig * jnp.ones_like(Tn), ksrc[None], axis=0)[0]
        buoy = (Tp > Tn) & abovesrc & (sig > 0.08)
        cape = (RD * jnp.maximum(Tp - Tn, 0) * dsig / sig * buoy).sum(0)
        sig_top = jnp.min(jnp.where(buoy, sig, 1.0), axis=0)
        sat_base = qsrc >= qsat(Td, p); sig_base = jnp.max(jnp.where(sat_base & (sig <= 1.0), sig, 0.0), axis=0)
        depth = (sig_base - sig_top) * ps
        deep = (cape > 100.0) & (depth > 20000.0)
        shallow = (cape > 0.0) & (~deep) & (sig_base > 0.75) & ((sig_top > S['sh_dtop']) | (S['sh_cap'] > 0))
        # sh_depth > 0 (P1/P4 hidden fault, 5 Nov - found by the health run): 'shallow' only for a cloud less than 200 hPa deep
        # (IFS definition, Bechtold et al. 2008). Without it a deep parcel with weak CAPE (< 100 J/kg, so not 'deep') fell into
        # 'shallow' and the 1-h mixing ran from cloud base to the parcel top (up to 300 hPa): 3-4 % of tropical columns,
        # 21-31 % of all shallow heating, at 313-386 K/day in the mid / upper troposphere.
        shallow = jnp.where(S['sh_depth'] > 0, shallow & (depth <= 20000.0), shallow)           # sh_cap > 0: deep-parcel columns keep boundary-layer mixing, capped at sh_cap; sh_dtop > 0: no 'shallow' mixing in columns whose parcel top is above sh_dtop (those are deep clouds, not shallow)
        reg = (sig >= sig_top) & (cape > 0)
        Tref = Tp - S['bmj_dt']; qref = S['rh_deep'] * qsat(Tref, p)
        dTc = jnp.where(reg & deep, relax(Tn, Tref, S['tau_deep'], dt), 0.0); dqc = jnp.where(reg & deep, relax(qn, qref, S['tau_deep'], dt), 0.0)
        Pq = -(dqc * mass).sum(0); PT = (CP / LV * dTc * mass).sum(0)
        ok = deep & (Pq > 0) & (PT > 0)
        nmass = jnp.maximum((reg * mass).sum(0), 1.0)
        dTc = jnp.where(reg & ok, dTc - (PT - Pq) * LV / CP / nmass, 0.0); dqc = jnp.where(reg & ok, dqc, 0.0)
        Pc = jnp.where(ok, Pq, 0.0)                                                                  # convective rain, kg m-2 s-1
        # shallow: mix heat and moisture over the shallow cloud layer (no rain)
        if S['shallow'] == 'theta':                                                                  # old: mixes potential temperature - creates heat
            sreg = shallow[None] & (sig >= sig_top - 0.05)                                           # (moving theta down a deep layer raises enthalpy): +2 K/day at 850 hPa
            mth = ((th * mass) * sreg).sum(0) / jnp.maximum((mass * sreg).sum(0), 1.0); mq = ((qn * mass) * sreg).sum(0) / jnp.maximum((mass * sreg).sum(0), 1.0)
            dTs = jnp.where(sreg, relax(th, mth, S['tau_shallow'], dt) * (p / ps) ** KAP, 0.0); dqs = jnp.where(sreg, relax(qn, mq, S['tau_shallow'], dt), 0.0)
        else:                                                                                        # mixes moist static energy h = cp T + g z + L q and water: column
            # sh_taper > 0: the mixing fades out linearly over sh_taper (sigma) above sh_top instead of stopping in one layer
            # (a hard top left a cold, moist 850 hPa layer); tendencies re-centred so energy and water stay conserved
            top_ = jnp.maximum(sig_top, S['sh_top'] - S['sh_taper'])
            top_ = jnp.where((S['sh_cap'] > 0) & (sig_top <= S['sh_dtop']), jnp.maximum(top_, S['sh_cap']), top_)   # deep parcel: mix only up to sh_cap (e.g. 0.8 = ~800 hPa), leave the instability aloft to the deep scheme
            sreg = shallow[None] & (sig >= top_)                                                     # energy and water conserved exactly (no rain from shallow cloud); sh_top caps its depth
            wgt = jnp.where(S['sh_taper'] > 0, jnp.clip((sig - (S['sh_top'] - S['sh_taper'])) / jnp.maximum(S['sh_taper'], 1e-6), 0.0, 1.0), 1.0) * sreg
            hs_ = CP * Tn + G * zc + LV * qn; msum = jnp.maximum((mass * sreg).sum(0), 1.0)
            mh = ((hs_ * mass) * sreg).sum(0) / msum; mq = ((qn * mass) * sreg).sum(0) / msum
            # sh_mflux > 0 (kg m-2 s-1): the mixing time is set by a realistic shallow-cumulus mass flux (observed ~0.02-0.03,
            # e.g. BOMEX) instead of a fixed tau_shallow: relaxing a layer of mass m to its mean in tau is an exchange of ~m / (2 tau);
            # with tau_shallow = 1 h over 200-600 hPa that is 0.3-0.9 kg m-2 s-1, i.e. 10-40x too strong
            tsh = jnp.where(S['sh_mflux'] > 0, jnp.maximum(msum / (2.0 * jnp.maximum(S['sh_mflux'], 1e-6)), S['tau_shallow']), S['tau_shallow'])[None]
            dhs = wgt * relax(hs_, mh, tsh, dt); dqs = wgt * relax(qn, mq, tsh, dt)
            dhs = jnp.where(sreg, dhs - (dhs * mass * sreg).sum(0) / msum, 0.0); dqs = jnp.where(sreg, dqs - (dqs * mass * sreg).sum(0) / msum, 0.0)
            dTs = (dhs - LV * dqs) / CP
        # convective momentum mixing
        if self.S.get('phys_ifs', 0):
            # phys_ifs (11 Nov, docs/ifs_package.md): IFS Cy50r1 convection (deep + shallow, downdraughts, Kessler sub-cloud evaporation,
            # melting, PCAPE / sub-cloud MSE closures, implicit transport) replaces conv_mf and the shallow schemes
            radh = cr['rad']['heating'] if (S['rad'] == 'radcloud' and 'rad' in cr) else cr['radh'] if 'radh' in cr else 0.0
            if self.S.get('rad_dbg', 0): self._ifs_in = (Tn, qn, p * jnp.ones_like(Tn), mass, zc, ps, H, E, ust, rho, ~sea, dt, (getattr(self, 'dx_m', None) or 111.2e3 * 180.0 / len(self.lat)), dTbl + radh, dqbl, V1)
            if self.S['phys_ifs'] >= 2:                                                            # v2 (22 Dec): reviewed copy, with the advective tendencies of T and q
                adv_ = bool(self.S.get('q_adv', 0)) and 't_adv' in cr
                Cv = ifs_phys2.convection(Tn, qn, p * jnp.ones_like(Tn), mass, zc, ps, H, E, ust, rho, ~sea, dt, (getattr(self, 'dx_m', None) or 111.2e3 * 180.0 / len(self.lat)),
                                          dTbl + radh, dqbl, V1, u, v, use_pbl=self.S.get('ifs_pbl', 1.0) > 0, q_adv=(cr['q_adv'] if adv_ else None), T_adv=(cr['t_adv'] if adv_ else None),
                                          a_qcv=float(self.S.get('a_qcv', 0.0)), ke_load=not self.S.get('ke_noload', 0), adv_in_state=not csplit, w_dz=bool(self.S.get('ifs_wdz', 0)), wst620=bool(self.S.get('ifs_wst', 0)), recheck=bool(self.S.get('ifs_type', 0)), qe_sea=bool(self.S.get('ifs_qe', 0)))
            else:
                Cv = ifs_phys.convection(Tn, qn, p * jnp.ones_like(Tn), mass, zc, ps, H, E, ust, rho, ~sea, dt, (getattr(self, 'dx_m', None) or 111.2e3 * 180.0 / len(self.lat)),
                                         dTbl + radh, dqbl, V1, use_pbl=self.S.get('ifs_pbl', 1.0) > 0, det_prec=float(self.S.get('det_prec', 0.0)),
                                         q_adv=(cr['q_adv'] if (self.S.get('q_adv', 0) and 'q_adv' in cr) else None), a_qcv=float(self.S.get('a_qcv', 0.0)),
                                         ke_load=not self.S.get('ke_noload', 0), lf_fix=bool(self.S.get('lf_fix', 0)))
            dTc, dqc, Pmf = Cv['dT'], Cv['dq'], Cv['prc']; reg = Cv['mask']; okmf = Cv['deep'] | Cv['shallow']; ok = okmf
            dTs = jnp.zeros_like(dTc); dqs = jnp.zeros_like(dqc)
            on_dp = Cv['deep'].astype(jnp.float32); on_sh = Cv['shallow'].astype(jnp.float32)
            self._cmt_M = Cv['M']; P_ifs = Cv['P_sfc']; LF_ifs = Cv['lf_col']
            if self.S.get('cld_det', 0) and self.S.get('cld_src', 0):              # 23 Dec: detrained condensate feeds the cloud instead of evaporating in place
                self._det = cloudsrc.ifs_detrain(Cv); dqc = dqc - self._det['Lw'] / mass; dTc = dTc + LV / CP * self._det['Lw'] / mass
            # 21 Dec: column fusion-heat source of IFS convection (W m-2), for the energy budget
        elif S['conv'] == 'mf':                                                                       # mass-flux scheme replaces the adjustment
            dTc, dqc, Pmf, regmf, okmf = self.conv_mf(Tn, qn, p, mass, zc, sig, dsig, ps, ksrc, S, dt, div=div, E=E, Hs=H)
            if self.S.get('dp_off', 0):                                                            # dp_off (22 Dec, 3 km): no parameterised DEEP convection (resolved by the grid); shallow plume kept
                dTc, dqc, Pmf = jnp.zeros_like(dTc), jnp.zeros_like(dqc), jnp.zeros_like(Pmf); regmf, okmf = jnp.zeros_like(regmf), jnp.zeros_like(okmf)
                self._cmt_M = jnp.zeros_like(dTc); self._det = None
            reg, ok = regmf, okmf
            on_dp = okmf.astype(jnp.float32); on_sh = jnp.zeros_like(on_dp)
            if S['shallow'] == 'mf':                                                                 # shallow cumulus as a non-raining mass-flux plume
                dTs, dqs, _, _, oks = self.conv_mf(Tn, qn, p, mass, zc, sig, dsig, ps, ksrc, S, dt, shallow=True, E=E, Hs=H)
                on_sh = (oks & ~okmf).astype(jnp.float32)
                if self.S.get('sh_cmt', 0): self._sh_du = self.sh_momentum(u, v, mass, dt, okmf)
            dTs = jnp.where(okmf[None], 0.0, dTs); dqs = jnp.where(okmf[None], 0.0, dqs)
            if self.S.get('sh_off', 0): dTs = jnp.zeros_like(dTs); dqs = jnp.zeros_like(dqs)   # 20 Nov: DIAGNOSTIC DENIAL only (shallow scheme off), never a fix
            if self.S.get('midlev', 0) and om is not None:
                # midlev (20 Nov, P-pole; IFS Cy50r1 Part IV 6.4.3): where neither deep nor shallow convection exists, elevated convection
                # starts at the lowest level with 0 < z < 10 km, large-scale ascent (omega < 0) and RH > 0.8 (mixed-phase saturation, as
                # the IFS); closure eq. 6.38 (large-scale vertical mass flux). Not in v1: sub-cloud m = 2 (6.40), autoconversion factors.
                es_w = 611.21 * jnp.exp(17.502 * (Tn - 273.16) / (Tn - 32.19)); es_i = 611.21 * jnp.exp(22.587 * (Tn - 273.16) / (Tn + 0.7))
                al_ = jnp.clip((Tn - 250.16) / 23.0, 0.0, 1.0) ** 2; es_m = al_ * es_w + (1.0 - al_) * es_i
                rh_m = qn / (0.622 * es_m / jnp.maximum(p - 0.378 * es_m, 1.0))
                iiL = jnp.arange(L)[:, None, None] * jnp.ones(Tn.shape, jnp.int32)
                cand = (om < 0) & (rh_m > 0.8) & (zc > 0) & (zc < 1.0e4)
                kmid = jnp.max(jnp.where(cand, iiL, -1), axis=0)
                noconv = ~okmf & (~oks if S['shallow'] == 'mf' else True)
                has = (kmid >= 0) & noconv; ksm = jnp.maximum(kmid, 0)
                om_b = jnp.take_along_axis(om, ksm[None], 0)[0]
                dTm, dqm, Pm, regm, okm = self.conv_mf(Tn, qn, p, mass, zc, sig, dsig, ps, ksm, S, dt, E=E, Hs=H, mid=has, om_b=om_b)
                dTc = dTc + dTm; dqc = dqc + dqm; Pmf = Pmf + Pm; on_mid = okm.astype(jnp.float32)
        cm = reg & ok[None]
        mu = ((u * mass) * cm).sum(0) / jnp.maximum((mass * cm).sum(0), 1.0); mv = ((v * mass) * cm).sum(0) / jnp.maximum((mass * cm).sum(0), 1.0)
        dT = dT + dTc + dTs; dq = dq + dqc + dqs
        if self.S.get('conv_diag', 0):                                                              # 25 Nov: shallow-scheme size diagnostics (output only)
            k85 = int(np.argmin(np.abs(np.asarray(self.coords.vertical.centers) - 0.85)))
            self._shd = dict(shq85=dqs[k85] * jnp.ones_like(ps), shmb=(self._sh2_diag['Mb'] if (S['shallow'] == 'mf' and getattr(self, '_sh2_diag', None) is not None and self.S.get('sh_ifs2', 0)) else jnp.zeros_like(ps)))
        du_pre, dv_pre = du, dv                                                                    # momentum budget diagnostic (CMT part)
        if self.S.get('phys_ifs', 0) >= 2:                                                          # v2: momentum from the same plume (IFS 6.57-6.60)
            du = du + Cv['du']; dv = dv + Cv['dv']
        elif self.S.get('cmt_mf', 0) and (S['conv'] == 'mf' or self.S.get('phys_ifs', 0)) and getattr(self, '_cmt_M', None) is not None:
            # mass-flux convective momentum transport (Gregory et al. 1997; ECMWF IFS): du/dt = g d/dp [M (u_u - u)],
            # updraft wind from the source up: du_u/dz = -eps (u_u - u) + C_u du/dz (C_u = 0.7: pressure-gradient effect).
            # Strength follows the actual mass flux M, so it acts strongly only in strong, organised convection.
            Mf = self._cmt_M; Cu = float(self.S.get('cmt_cu', 0.7))
            rhq = jnp.clip(q / qsat(T, p), 0, 1); epsq = S['entr'] * (1.3 - rhq)
            dzl = jnp.concatenate([jnp.maximum(zc[:-1] - zc[1:], 1.0), jnp.ones_like(zc[:1])], 0)        # height from the level below
            def upd(c, x):
                uu_b, vu_b, u_b, v_b = c; u_k, v_k, M_k, dz_k, e_k = x
                act = M_k > 0
                uu_k = jnp.where(act, uu_b + dz_k * (-e_k * (uu_b - u_b) + Cu * (u_k - u_b) / dz_k), u_k)
                vu_k = jnp.where(act, vu_b + dz_k * (-e_k * (vu_b - v_b) + Cu * (v_k - v_b) / dz_k), v_k)
                return (uu_k, vu_k, u_k, v_k), (uu_k, vu_k)
            xs = (u[::-1], v[::-1], Mf[::-1], dzl[::-1], epsq[::-1])
            _, (uu_r, vu_r) = jax.lax.scan(upd, (u[-1], v[-1], u[-1], v[-1]), xs)
            uu_, vu_ = uu_r[::-1], vu_r[::-1]
            def cmt_tend(F):
                Fi = jnp.concatenate([jnp.zeros_like(F[:1]), 0.5 * (F[1:] + F[:-1]), jnp.zeros_like(F[:1])], 0)   # interfaces, top -> bottom
                return G * (Fi[1:] - Fi[:-1]) / dp
            du = du + cmt_tend(Mf * (uu_ - u)); dv = dv + cmt_tend(Mf * (vu_ - v))
        else:
            du = du + jnp.where(cm, relax(u, mu, S['tau_cmt'], dt), 0.0); dv = dv + jnp.where(cm, relax(v, mv, S['tau_cmt'], dt), 0.0)
        if self.S.get('sh_cmt', 0) and getattr(self, '_sh_du', None) is not None: du = du + self._sh_du[0]; dv = dv + self._sh_du[1]
        du_cmt, dv_cmt = du - du_pre, dv - dv_pre
        conv_cache = None
        if csplit:                                                                                   # TRG-3: refresh or reuse the held convection
            dt = dt0
            Mcu_ = self._cmt_M if getattr(self, '_cmt_M', None) is not None else jnp.zeros_like(dTc)
            new = dict(dTc=dTc, dqc=dqc, dTs=dTs, dqs=dqs, du=du_cmt, dv=dv_cmt, Pmf=Pmf * jnp.ones_like(dTc), cm=cm.astype(jnp.float32),
                       on_dp=on_dp, on_sh=on_sh, Mcu=Mcu_ * jnp.ones_like(dTc))
            if self.S.get('phys_ifs', 0) and 'Pifs' in CV: new['Pifs'] = P_ifs * jnp.ones_like(on_dp)   # 21 Dec: IFS surface rain held with its tendencies (water budget)
            if self.S.get('phys_ifs', 0) and 'LFifs' in CV: new['LFifs'] = LF_ifs * jnp.ones_like(on_dp)
            if 'Dd' in CV: new.update(Dd=self._det['D'] if self._det is not None else jnp.zeros_like(dTc), Dl=self._det['Lw'] if self._det is not None else jnp.zeros_like(dTc))   # cld_src + cld_det: held with its tendencies
            sel = {k: jnp.where(fr_c, new[k], CV[k]).astype(jnp.float32) for k in new}
            dTc, dqc, dTs, dqs, du_cmt, dv_cmt, Pmf = (sel[k] for k in ('dTc', 'dqc', 'dTs', 'dqs', 'du', 'dv', 'Pmf'))
            cm = sel['cm'] > 0.5; reg = cm; ok = jnp.any(cm, axis=0); okmf = ok; on_dp, on_sh = sel['on_dp'], sel['on_sh']
            if getattr(self, '_cmt_M', None) is not None: self._cmt_M = sel['Mcu']
            if 'Dd' in sel: self._det = dict(D=sel['Dd'], Lw=sel['Dl'], Mtop=sel['Mcu'])
            if 'Pifs' in sel: P_ifs = sel['Pifs']
            if 'LFifs' in sel: LF_ifs = sel['LFifs']
            dT = dTbl + dTc + dTs; dq = dqbl + dqc + dqs; du = du_pre + du_cmt; dv = dv_pre + dv_cmt
            conv_cache = dict(sel, accT=jnp.where(fr_c, 0.0, accT).astype(jnp.float32), accq=jnp.where(fr_c, 0.0, accq).astype(jnp.float32), T0c=T0c.astype(jnp.float32), q0c=q0c.astype(jnp.float32))
        # ---------------- large-scale condensation (adjustment) + rain re-evaporation
        Tn = T + dt * dT; qn = jnp.maximum(q + dt * dq, 0)
        qs = qsat(Tn, p)
        if self.S.get('lsc_mix', 0):
            # 20 Nov (A, poleward t700): IFS Cy38r1 Part IV ch. 7 saturation for stratiform condensation is MIXED-PHASE: e_s = alpha e_w +
            # (1 - alpha) e_i, alpha = ((T - 250.16) / (273.16 - 250.16))^2 between 250.16 and 273.16 K (water above, ice below); our
            # Bolton water-only q_s lets the air hold ~9 % more vapour at -12 C before it condenses. Latent heat kept at LV (no ice
            # phase in this model; energy stays consistent with rain evaporation).
            es_w = 611.21 * jnp.exp(17.502 * (Tn - 273.16) / (Tn - 32.19)); es_i = 611.21 * jnp.exp(22.587 * (Tn - 273.16) / (Tn + 0.7))
            al = jnp.clip((Tn - 250.16) / 23.0, 0.0, 1.0) ** 2; es_m = al * es_w + (1.0 - al) * es_i
            qs = 0.622 * es_m / jnp.maximum(p - 0.378 * es_m, 1.0)
        gam = 1 + LV ** 2 * qs / (CP * RV * Tn ** 2); cond = jnp.maximum(qn - qs, 0) / gam / dt
        if self.S.get('lsc_sub', 0) and om is not None:
            # lsc_sub (20 Nov, P-pole latent deficit; IFS Cy50r1 Part IV ch. 7 eqs. 7.16-7.22): stratiform condensation inside the cloudy
            # part of a SUB-SATURATED box (saturated boxes keep the adjustment above -> no double count). dqs/dt (7.16) = (dqs/dp)_ma
            # (omega + g M_cu) + (dqs/dT) (dT/dt)_diab, diab = cached radiation + boundary-layer tendency. a = Sundqvist diagnostic cover
            # with IFS RH_crit (7.19: RHc 0.8, sigma1 0.8) - MEGAM has no prognostic cloud; C1 = -a dqs/dt (7.18); C2 = -0.5 da dqs/dt,
            # da = dt (1 - a)^2 / 2 / (qs - q) (-dqs/dt) (7.21), <= 1 - a. Condensate rains at once (MEGAM has no cloud-water store).
            def qs_m(T_, p_):
                ew = 611.21 * jnp.exp(17.502 * (T_ - 273.16) / (T_ - 32.19)); ei = 611.21 * jnp.exp(22.587 * (T_ - 273.16) / (T_ + 0.7))
                a_ = jnp.clip((T_ - 250.16) / 23.0, 0.0, 1.0) ** 2; e_ = a_ * ew + (1.0 - a_) * ei; return 0.622 * e_ / jnp.maximum(p_ - 0.378 * e_, 1.0)
            qsm = qs_m(Tn, p); rhm = qn / qsm
            gma = (RD * Tn / (CP * p)) * (1 + LV * qsm / (RD * Tn)) / (1 + LV ** 2 * qsm / (CP * RV * Tn ** 2))        # dT/dp along the moist adiabat
            dqs_dp = (qs_m(Tn + gma * 100.0, p + 100.0) - qsm) / 100.0
            dqs_dT = (qs_m(Tn + 0.05, p) - qs_m(Tn - 0.05, p)) / 0.1
            Mcu = self._cmt_M if (getattr(self, '_cmt_M', None) is not None and S['conv'] == 'mf') else 0.0
            diab = dTbl + (cr['rad']['heating'] if (S['rad'] == 'radcloud' and 'rad' in cr) else cr['radh'] if 'radh' in cr else 0.0)
            dqsdt = dqs_dp * (om + G * Mcu) + dqs_dT * diab
            rhc = jnp.where(sig > 0.8, 0.8 + 0.2 * ((sig - 0.8) / 0.2) ** 2, 0.8)
            a_c = jnp.where(rhm > rhc, 1.0 - jnp.sqrt(jnp.clip((1.0 - jnp.clip(rhm, 0.0, 1.0)) / jnp.maximum(1.0 - rhc, 1e-3), 0.0, 1.0)), 0.0)
            down = jnp.maximum(-dqsdt, 0.0)
            da = jnp.minimum(dt * (1.0 - a_c) ** 2 / 2.0 / jnp.maximum(qsm - qn, 1e-7) * down, 1.0 - a_c) * (rhm > rhc)
            csub = jnp.where(rhm < 1.0, (a_c + 0.5 * da) * down, 0.0)
            csub = jnp.minimum(csub, 0.5 * qn / dt)
            cond = cond + csub
        src = cond * mass + jnp.where(reg & ok, -dqc * mass, 0.0) * 0.0                              # large-scale rain source per layer
        if self.S.get('cld_src', 0): src = jnp.zeros_like(src)                                       # cld_src: this water goes into the cloud, rain only by autoconversion
        rh = jnp.clip(qn / qs, 0, 1)
        af = jnp.where(S['ev_frac'] > 0, S['ev_frac'], 1.0)
        def fall(P, x):
            # ev_frac > 0: precipitation-area fraction (ECMWF; default 0.3 since 27 Oct: exam z500 tropics d5 34.4 -> 28.0, TN rain kept,
            # genesis 26%, tracks within noise, Bay day-5 shear error 7.1 -> 4.1 m/s): rain covers only a share a of the box, so the local rain rate is
            # P / a and the box-mean evaporation is a k (1 - RH) sqrt(P / a) = k (1 - RH) sqrt(a P); off (a = 1) by default
            s_, rh_, m_ = x; P = P + s_; e_ = jnp.minimum(S['k_evap'] * (1 - rh_) * jnp.sqrt(jnp.maximum(P, 0) * af) * m_, P); return P - e_, e_
        Pconv_src = jnp.where(reg & ok, -dqc * mass, 0.0) / jnp.maximum(Pq, 1e-12) * Pc                # where convective rain forms
        if S['conv'] == 'mf' or self.S.get('phys_ifs', 0): Pconv_src = Pmf
        if self.S.get('evap_ifs', 0):
            # rain re-evaporation in the IFS Cy50r1 form (evapifs.py): convective and grid-scale rain fall separately, evaporation
            # driven by the deficit below a critical humidity (0.85 sea / 0.70 land for convective rain; ~0.8 for grid-scale),
            # none in a near-saturated layer (the old (1 - RH) form kept cooling a moist boundary layer)
            # 21 Dec (SA-IFS fail-5why): with phys_ifs the convective rain has ALREADY fallen/evaporated inside ifs_phys (P_sfc) -
            # passing its production profile here again evaporated it twice and dropped P_ifs from the surface rain (water + energy budget breaks)
            # rain_prog (22 Dec): grid-scale rain is carried as Qr/Qs and falls in rainfall.step below; only convective rain falls here
            Psurf, ev, _lim = evapifs.fall_ifs((jnp.zeros_like(src) if self.S.get('rain_prog', 0) else src), (jnp.zeros_like(Pconv_src) if self.S.get('phys_ifs', 0) else Pconv_src), qn, qs, p * jnp.ones_like(qn), ps, mass, sig * jnp.ones_like(qn), self.land, jnp.clip(af, 0.05, 0.95), dt,
                                              jax.lax.scan, jnp)
            if self.S.get('phys_ifs', 0): Psurf = Psurf + P_ifs
        else:
            Psurf, ev = jax.lax.scan(fall, jnp.zeros_like(ps), (src + (0.0 if self.S.get('phys_ifs', 0) else Pconv_src), rh, mass))   # phys_ifs: convective rain already evaporated/fallen in ifs_phys
            if self.S.get('phys_ifs', 0): Psurf = Psurf + P_ifs
        evap = ev / mass
        dq = dq - cond + evap; dT = dT + LV / CP * (cond - evap)
        # ---------------- radiation
        Tn = T + dt * dT; qn = jnp.maximum(q + dt * dq, 0)
        cfa_n = cql_n = None
        if self.S.get('cld_prog', 0) and 'cfa' in cr:
            # cld_prog (25 Nov, root of the growing low cloud: a diagnostic RH-cloud has no memory/sink -> cooling-RH-cloud loop). Stage 1 of the IFS
            # PROGNOSTIC cloud (Part IV ch.7): large-scale cloud fraction a and condensate ql carried in the carry (NOT advected - stated
            # simplification), updated each step by: formation when dqs/dt < 0 and RH > RH_crit (7.27): da = -(1-a)^2/(2(qs-qv)) dqs/dt (7.29),
            # condensation C1 = -a dqs/dt + C2 = -0.5 da dqs/dt (7.26, 7.30); evaporation E1 = a dqs/dt for dqs/dt > 0 (7.46); erosion
            # E2 = 0.333 a(1-a) K (qs - qv), K 1e-5 (1e-4 with shallow convection) with da = E2 / q_cld (7.48-7.49); autoconversion (Sundqvist,
            # 7.50-7.52) a c0 q_cld (1 - exp(-(q_cld/q_crit)^2)), c0 1.67e-4 s-1, q_crit 0.25 (sea) / 0.55 (land) g/kg; a = 0 when ql -> 0.
            # Stage 1 feeds RADIATION only (no T/q feedback; the existing large-scale condensation still does the latent heating) - stated.
            # Convective detrainment source: cld_det (deep updraught only; shallow condensate still evaporates in place - stated).
            Tc_ = T; qc_ = q
            es_w_ = 611.21 * jnp.exp(17.502 * (Tc_ - 273.16) / (Tc_ - 32.19)); es_i_ = 611.21 * jnp.exp(22.587 * (Tc_ - 273.16) / (Tc_ + 0.7))
            al = jnp.clip((Tc_ - 250.16) / 23.0, 0.0, 1.0) ** 2; es_ = al * es_w_ + (1 - al) * es_i_; qsn = 0.622 * es_ / jnp.maximum(p - 0.378 * es_, 1.0)
            Tp = cr['cTp']; es_wp = 611.21 * jnp.exp(17.502 * (Tp - 273.16) / (Tp - 32.19)); es_ip = 611.21 * jnp.exp(22.587 * (Tp - 273.16) / (Tp + 0.7))
            alp = jnp.clip((Tp - 250.16) / 23.0, 0.0, 1.0) ** 2; esp = alp * es_wp + (1 - alp) * es_ip; qsp = 0.622 * esp / jnp.maximum(p - 0.378 * esp, 1.0)
            init = cr['cinit'] > 0.5
            gam = 1.0 + LV / CP * qsn * 17.502 * 240.97 / jnp.maximum(Tc_ - 32.19, 50.0) ** 2         # 1 + L/cp dqs/dT (moist adjustment, IFS 7.3.2)
            dqs = jnp.where(init, (qsn - qsp) / dt / gam, 0.0)                                      # kg/kg/s, condensation-adjusted; 0 on the first step
            rh_ = jnp.clip(qc_ / qsn, 0.0, 1.0); sgm = sig * jnp.ones_like(Tn)
            rhcr = jnp.minimum(jnp.where(sgm > 0.8, 0.8 + 0.2 * ((jnp.minimum(sgm, 1.0) - 0.8) / 0.2) ** 2, 0.8), 0.999)
            a0r = jnp.where(init, cr['cfa'], 1.0 - jnp.sqrt(jnp.clip((1.0 - rh_) / (1.0 - rhcr), 0.0, 1.0)))   # first step: start from the diagnostic cloud
            q0r = jnp.where(init, cr['cql'], a0r * 0.01 * qsn)
            # consistency of the cloudy/clear split (IFS: cloudy part saturated, qv = a qs + (1 - a) q_env >= a qs) -> a <= RH; cloud beyond that
            # is evaporated with its condensate (q_cld kept), cooling and moistening (stage 2 applies it through cnet)
            a0 = jnp.minimum(a0r, rh_); q0 = q0r * jnp.where(a0r > 1e-6, a0 / jnp.maximum(a0r, 1e-6), 1.0); ev0 = (q0r - q0) / dt
            sub = jnp.maximum(qsn - qc_, 1e-7)
            da_f = jnp.where((dqs < 0) & (rh_ > rhcr), -(1.0 - a0) ** 2 / (2.0 * sub) * dqs, 0.0)
            a1 = jnp.clip(a0 + dt * da_f, 0.0, 1.0)
            cnd = jnp.where(dqs < 0, -a0 * dqs - 0.5 * (a1 - a0) / dt * dqs, 0.0)
            ev1 = jnp.where(dqs > 0, a0 * dqs, 0.0)
            Kr = jnp.where(on_sh[None] > 0, 1e-4, 1e-5) if S['conv'] == 'mf' else 1e-5
            ev2 = 0.333 * a1 * (1.0 - a1) * Kr * sub
            qcl = q0 / jnp.maximum(a1, 1e-3); qcr = jnp.where(self.land[None], 5.5e-4, 2.5e-4)
            aut = a1 * 1.67e-4 * qcl * (1.0 - jnp.exp(-(qcl / qcr) ** 2))
            if self.S.get('cld_iaut', 0):
                # cld_iaut (26 Nov, cirrus 5-why: model IWP 1.9-5.7x ERA5): IFS Cy47r1 Part IV 7.2(g) - the Sundqvist form (7.50) with ICE parameters:
                # c0 = 1e-3 exp(0.03 (T - 273.15)) s-1 (7.56), q_crit,i = 3e-5 kg/kg, applied to the in-cloud ice share (1 - alpha); the liquid share keeps
                # c0 = 1.67e-4 and its q_crit. The snow is counted as surface precipitation in the same step (no snow prognostic, no sublimation below
                # cloud - stated, same as our liquid autoconversion).
                qlc_ = al * qcl; qic_ = (1.0 - al) * qcl
                aut = a1 * (1.67e-4 * qlc_ * (1.0 - jnp.exp(-(qlc_ / qcr) ** 2)) + 1e-3 * jnp.exp(0.03 * (Tc_ - 273.15)) * qic_ * (1.0 - jnp.exp(-(qic_ / 3e-5) ** 2)))
            q1 = jnp.maximum(q0 + dt * (jnp.minimum(cnd - ev1 - ev2, 0.5 * jnp.maximum(qc_, 0.0) / dt) - aut), 0.0)
            _ct = dict(q0=q0, base=q1, cnd=cnd * dt, aut=aut * dt, qv=qc_) if self.S.get('cld_dbg', 0) else None
            a2 = jnp.clip(a1 - dt * ev2 / jnp.maximum(qcl, 1e-7), 0.0, 1.0)
            if self.S.get('cld_det', 0) and getattr(self, '_det', None) is not None:
                # cld_det: convective sources (IFS Cy47r1 Part IV eqs. 7.22-7.23): da = D_up dt, dql = D_up l_up dt (D_up = detrained mass / layer mass);
                # the compensating-subsidence advection terms (M_up/rho d/dz) are not included (stated). The condensate was already taken from the
                # vapour inside conv_mf, so it is NOT part of cnet (no second latent heating).
                a2 = jnp.clip(a2 + dt * self._det['D'] / mass, 0.0, 1.0); q1 = q1 + dt * self._det['Lw'] / mass
                if _ct is not None: _ct['deep'] = q1
            if self.S.get('cld_det', 0) >= 2 and getattr(self, '_det_sh', None) is not None:
                a2 = jnp.clip(a2 + dt * self._det_sh['D'] / mass, 0.0, 1.0); q1 = q1 + dt * self._det_sh['Lw'] / mass      # shallow detrainment (7.22-7.23)
                if _ct is not None: _ct['sh'] = q1
            if self.S.get('cld_src', 0):
                assert om is not None and self.S.get('evap_ifs', 0) and self.S.get('cld_prog', 0) >= 2, 'cld_src needs omega, evap_ifs, cld_prog 2'
                _rad = cr['rad']['heating'] if (S['rad'] == 'radcloud' and 'rad' in cr) else cr['radh'] if 'radh' in cr else 0.0
                a2, q1, x_src, aut_src, _cs = cloudsrc.source(Tn, qn, p * jnp.ones_like(Tn), ps, mass, sgm, self.land, dt, a0r, q0r, om, (self._cmt_M if getattr(self, '_cmt_M', None) is not None else 0.0),
                                                              dTbl + _rad, cond, on_sh, det=(getattr(self, '_det', None) if self.S.get('cld_det', 0) else None))
                if self.S.get('cld_dbg', 0): self._csd = dict(_cs, cond=cond, x=x_src, aut=aut_src, ql=q1)
            if self.S.get('cld_sub', 0) and self.S.get('cld_det', 0):
                # cld_sub (26 Nov, high-cloud 5-why): the compensating-SUBSIDENCE terms of IFS eqs. 7.22-7.23 (M_c/rho d a/dz, M_c/rho d l/dz):
                # the environment around the updraughts sinks with the updraught mass flux, carrying cloud down into warmer air where it
                # evaporates (the dq_s/dt > 0 term then removes it). Upwind, through each layer's top interface: dx_k = dt M_top/m_k (x_above - x_k),
                # Courant number capped at 1 (stated). Water is conserved: what leaves a layer enters the one below.
                Mt = jnp.zeros_like(a2)
                if getattr(self, '_det', None) is not None: Mt = Mt + self._det['Mtop']
                if getattr(self, '_det_sh', None) is not None: Mt = Mt + self._det_sh['Mtop']
                cr_ = jnp.clip(dt * Mt / mass, 0.0, 1.0)
                up_ = lambda x: jnp.concatenate([jnp.zeros_like(x[:1]), x[:-1]], 0)
                ql_ = q1 * mass; flx = jnp.minimum(dt * Mt, up_(mass)) * up_(q1)                                  # liquid entering each layer from above (kg m-2 per step)
                flx_out = jnp.concatenate([flx[1:], jnp.zeros_like(flx[:1])], 0)              # = what the layer below receives from this one
                q1 = jnp.maximum((ql_ + flx - flx_out) / mass, 0.0)
                a2 = jnp.clip(a2 + cr_ * (up_(a2) - a2), 0.0, 1.0)
                if _ct is not None: _ct['sub'] = q1
            sed_sfc = 0.0
            if self.S.get('cld_sed', 0):
                # cld_sed (25 Nov, cover 5-why: detrained cirrus has no sink): IFS Cy47r1 Part IV 7.2(i) sedimentation of cloud ICE with a constant
                # fall speed V_i = 0.13 m/s (eq. 7.83), solved implicitly top-down (as 7.84-7.86): q_k' (1 + dt V/dz_k) = q_k + dt F_in / m_k. The ice share
                # of the carried condensate is (1 - alpha), alpha = ((T - 250.16)/23)^2; what falls out of the lowest layer reaches the ground as precipitation.
                ice = (1.0 - al) * q1; liq = q1 - ice; mk = mass; dzk = jnp.maximum(dz, 1.0); Fin = jnp.zeros_like(ps); out_i = []
                for k in range(L):
                    qn_ = (ice[k] + dt * Fin / mk[k]) / (1.0 + dt * 0.13 / dzk[k]); Fin = mk[k] * qn_ * 0.13 / dzk[k]; out_i.append(qn_)
                q1 = liq + jnp.stack(out_i, 0); sed_sfc = Fin
                if _ct is not None: _ct['sed'] = q1
            a2 = jnp.where(q1 < 1e-8, 0.0, a2)
            cfa_n, cql_n = a2, q1
            if _ct is not None: self._ct = _ct
            if self.S.get('cld_dbg', 0): self._cdbg = dict(da_f=da_f, a0=a0, a1=a1, a2=a2, rh=rh_, rhcr=rhcr, ev2a=ev2 / jnp.maximum(qcl, 1e-7), D=(self._det['D'] / mass if getattr(self, '_det', None) is not None else jnp.zeros_like(a2)))   # diagnostics only
            cnet = cnet_aut = None; cTp_new = T
            if self.S.get('cld_prog', 0) >= 2:
                # stage 2 (25 Nov): the cloud's net condensation (C1 + C2 - E1 - E2) changes T and q and autoconversion falls as rain. Applied as its
                # OWN split step after the physics (cloud_apply, from the surface() call), so dq_sat/dt seen by the cloud excludes the cloud's own
                # latent heating (the first try fed it back inside the physics step and blew up: Clausius-Clapeyron feedback ~2.5x per step).
                cnet = jnp.where(init, jnp.clip(cnd - ev1 - ev2, -jnp.maximum(q0, 0.0) / dt, 0.5 * jnp.maximum(qc_, 0.0) / dt) - ev0, 0.0)   # cannot condense vapour that is not there; ev0 = consistency evaporation
                cnet_aut = jnp.where(init, (jnp.minimum(aut, jnp.maximum(q0, 0.0) / dt) * mass).sum(0), 0.0)
                aut_k = jnp.where(init, jnp.minimum(aut, jnp.maximum(q0, 0.0) / dt), 0.0) * mass            # autoconversion rain per layer (kg m-2 s-1)
                if self.S.get('cld_src', 0): cnet = x_src; aut_k = aut_src * mass; cnet_aut = aut_k.sum(0)
                if self.S.get('rain_prog', 0) and 'qrp' in cr:
                    # rain_prog (22 Dec, scale audit #6 part 2): grid-scale condensation rain + autoconversion become prognostic rain/snow
                    # with a fall speed; evaporation goes through cnet (as aut_ev); surface rain + snow through caut
                    import rainfall
                    assert self.S.get('evap_ifs', 0), 'rain_prog needs evap_ifs'
                    _esw = 611.21 * jnp.exp(17.502 * (Tn - 273.16) / (Tn - 32.19)); _esi = 611.21 * jnp.exp(22.587 * (Tn - 273.16) / (Tn + 0.7))
                    _al = jnp.clip((Tn - 250.16) / 23.0, 0.0, 1.0) ** 2; _em = _al * _esw + (1.0 - _al) * _esi; _qsr = 0.622 * _em / jnp.maximum(p - 0.378 * _em, 1.0)
                    _rs = src + aut_k
                    qrp_n, qsp_n, _evr, _dTf, _PR, _PS = rainfall.step(cr['qrp'], cr['qsp'], _rs, Tn, qn, _qsr, p * jnp.ones_like(qn), ps, mass, sig * jnp.ones_like(qn),
                                                                       jnp.clip(af, 0.05, 0.95), dt, nsub=int(self.S.get('rain_nsub', 2)), lf=float(self.S.get('rain_lf', 0.0)))
                    cnet = cnet - _evr / mass; cnet_aut = _PR + _PS; dT = dT + _dTf
                elif (self.S.get('aut_ev', 0) or self.S.get('cld_src', 0)) and self.S.get('evap_ifs', 0):
                    # aut_ev (21 Dec, SA-V defect D2 / scale audit #6): the cloud scheme's autoconversion rain falls through the column and evaporates
                    # below cloud with the same IFS grid-scale rain evaporation as the other rain (evapifs.fall_ifs); the evaporation is a vapour gain
                    # and cooling, i.e. negative net condensation, so it is taken out of cnet (cloud_apply applies cnet to T and q only, not to the
                    # cloud water). Before: it reached the ground in the same step with no evaporation. Default 0 = unchanged.
                    _asrc = aut_k
                    _Pa, _eva, _ = evapifs.fall_ifs(_asrc, jnp.zeros_like(_asrc), qn, qs, p * jnp.ones_like(qn), ps, mass, sig * jnp.ones_like(qn), self.land,
                                                    jnp.clip(af, 0.05, 0.95), dt, jax.lax.scan, jnp)
                    cnet = cnet - _eva / mass; cnet_aut = _Pa
                cnet_aut = cnet_aut + sed_sfc                                                       # cld_sed: ice reaching the ground
                cTp_new = T + dt * LV / CP * cnet
                if self.S.get('cld_dbg', 0): self._cdbg2 = dict(evap=(jnp.maximum(-cnet, 0.0) * mass).sum(0), cond=(jnp.maximum(cnet, 0.0) * mass).sum(0), aut=cnet_aut, det=((self._det['Lw']).sum(0) if getattr(self, '_det', None) is not None else jnp.zeros_like(ps)))   # kg m-2 s-1, diagnostics
        doy0 = cr['doy0'] if 'doy0' in cr else self.doy0; utc0 = cr['utc0'] if 'utc0' in cr else self.utc0   # start date as data: no recompile per start
        t_h = cr['t'] / 3600.0; doy = doy0 + t_h / 24.0; decl = math.radians(23.44) * jnp.sin(2 * jnp.pi * (doy - 81) / 365.0)
        hour = (utc0 + t_h) % 24.0; ha = jnp.radians(15.0 * (hour - 12.0) + jnp.asarray(self.LO))
        latr = jnp.radians(jnp.asarray(self.LA)); mu0 = jnp.maximum(jnp.sin(latr) * jnp.sin(decl) + jnp.cos(latr) * jnp.cos(decl) * jnp.cos(ha), 0.0)
        if S['rad'] == 'radcloud':
            # radcloud.py: diagnostic clouds (Sundqvist large-scale, Slingo convective + anvil, max-random overlap),
            # 17-term long-wave, 7-term delta-Eddington short-wave
            ecc = 1.0 + 0.0334 * jnp.cos(2 * jnp.pi * (doy - 3.0) / 365.0)                          # Earth-Sun distance factor
            def fresh():
                ent_on = bool(self.S.get('ent_top', 0))                                              # D2 needs the cloud part of the LW heating
                rprm = dict(dict(alb_land=self.lmap['alb'] if self.S.get('land_map', 0) else S['alb_land']), **(self.S.get('rad_prm') or {}))
                if cfa_n is not None: rprm.update(cls_prog=cfa_n, qls_prog=cql_n)
                if self.S.get('cld_pdf', 0): rprm['pdf'] = 1.0                                       # D1: one sub-grid water PDF for cloud fraction and water
                if self.S.get('rad_dbg', 0): self._rad_in = dict(T=Tn, q=qn, p=p, dp=dp, ps=ps, Ts=Ts, sea=sea, mu0=mu0, cm=cm, Psrc=Pconv_src, cond=cond, s0=1361.0 * ecc, prm=rprm)   # diagnostics only (eager calls)
                Rr = radcloud.radiation(Tn, qn, p, dp, ps, Ts, sea, mu0, conv_mask=cm, conv_rain=Pconv_src.sum(0), conv_src=Pconv_src,
                                        ls_cond=cond, xp=jnp, s0=1361.0 * ecc, prm=rprm, clear_sky=ent_on,
                                        cloud_Tq=((cr['T0'], cr['q0']) if self.S.get('cld_fix', 0) else None))   # cld_fix (12 Nov): RH cloud frozen at the start state (feedback denial)
                o = {k: Rr[k] for k in RADKEYS}
                if ent_on: o.update(lw_cld=Rr['lw_heating'] - Rr['lw_heating_clr'], cloud=Rr['cloud'])
                elif S['rad_every'] <= 1 and 'cloud' in Rr: o.update({k: Rr[k] for k in ('cloud', 'c_ls', 'c_tow', 'c_anv') if k in Rr})                         # 19 Nov: cloud profile as a diagnostic when no cache (no effect on results)
                return o
            if S['rad_every'] <= 1: Rr = fresh()                                                     # every call
            elif rad_fresh:                                                                          # surface(): once per step, every rad_every steps
                nstep = jnp.round(cr['t'] / dt).astype(jnp.int32)
                Rr = jax.lax.cond(nstep % int(S['rad_every']) == 0, fresh, lambda: cr['rad'])
            else: Rr = cr['rad']                                                                     # inside the dynamics step: the cache
            rad = jnp.where(sig > S['rad_top'], Rr['heating'], -(Tn - cr['T0']) / S['tau_strat'])   # rad_top: computed radiation above this sigma only (default 0.12 = stratosphere held near its start)
            if self.S.get('rad_low_add', 0.0) != 0.0:
                # rad_low_add (12 Nov, DIAGNOSTIC sufficiency test only, never a fix): add this many K/day to the radiative heating of the
                # 850-1000 hPa layer = the measured MEGAM-minus-RRTMG low-level heating difference (rad_allsky.py: -0.3 at h0, -0.5 at h24)
                rad = rad + jnp.where(p >= 85000.0, float(self.S['rad_low_add']) / 86400.0, 0.0)
            sw_sfc, lw_dn = Rr['sw_net_sfc'], Rr['lw_dn_sfc']
        else:                                                                                        # old gray scheme, unchanged
            rhn = jnp.clip(qn / qsat(Tn, p), 0, 1); Rr = None
            cld = jnp.clip((rhn - 0.85) / 0.15, 0, 1) * (sig > 0.1)
            dtau = (S['k_wv'] * qn + S['k_dry']) * mass + S['k_cld'] * cld * mass / 10.0
            tr = jnp.exp(-1.66 * dtau); Bk = SB * Tn ** 4
            def dn(D, x):
                t_, b_ = x; D = D * t_ + b_ * (1 - t_); return D, D
            _, Dbot = jax.lax.scan(dn, jnp.zeros_like(ps), (tr, Bk))                                      # downward flux at each layer's bottom
            def up(U, x):
                t_, b_ = x; U = U * t_ + b_ * (1 - t_); return U, U
            Usfc = SB * Ts ** 4
            _, Utop_r = jax.lax.scan(up, Usfc, (tr[::-1], Bk[::-1])); Utop = Utop_r[::-1]                # upward flux at each layer's top
            Ubot = jnp.concatenate([Utop[1:], Usfc[None]], 0); Dtop = jnp.concatenate([jnp.zeros_like(ps)[None], Dbot[:-1]], 0)
            lw = ((Ubot - Dbot) - (Utop - Dtop)) * G / (CP * dp)                                          # K/s
            S0 = 1361.0 * mu0; ccol = 1 - jnp.prod(1 - 0.6 * cld, axis=0); alb = 0.45 * ccol
            absw = 1 - jnp.exp(-S['k_sw'] * qn * mass / jnp.maximum(mu0, 0.05))
            def sw(Fd, x):
                a_ = x; ab = Fd * a_; return Fd - ab, ab
            Fsfc, swab = jax.lax.scan(sw, S0 * (1 - alb), absw)
            swh = swab * G / (CP * dp)
            rad = jnp.where(sig > 0.12, lw + swh, -(Tn - cr['T0']) / S['tau_strat'])
            sw_sfc = Fsfc * (1 - jnp.where(sea, S['alb_sea'], self.lmap['alb'] if self.S.get('land_map', 0) else S['alb_land'])); lw_dn = Dbot[-1]
        dT = dT + rad; h_ent = None
        if self.S.get('ent_top', 0) and Rr is not None and 'lw_cld' in Rr:
            # D2 cloud-top entrainment (cloudtop.py): rho w_e cp dtheta = A x cloud-top LW cooling; exchanges s and q with the layer above
            dTe, dqe, _ = cloudtop.cloud_top_entrainment(Tn, qn, p, ps, zc, mass, Rr['lw_cld'], Rr['cloud'], float(self.S['ent_top']), dt, jnp, no_deep=~ok)
            dT = dT + dTe; dq = dq + dqe; h_ent = dTe
        dq = dq + jnp.maximum(-q, 0) / dt                                                            # keep humidity non-negative
        # ---------------- sub-grid orography: low-level blocking + gravity-wave drag (Lott & Miller 1997 / IFS style; off unless gwd > 0)
        if self.S.get('gwd', 0) and getattr(self, 'gw', None) is not None:
            dug, dvg = gwd_tend(self.gw, u, v, T, p, zc, ps, dsig, dt, float(self.S.get('gwd', 1.0)), float(self.S.get('gwd_blk', 1.0)))
            du = du + dug; dv = dv + dvg
        # ---------------- top sponge
        # sp_quad > 0: deeper sponge (as NCEP/ECMWF): damping grows quadratically from sp_top up to the model top, so
        # upward-moving waves are absorbed over several layers instead of reflecting off a thin lid (old: constant above 0.05)
        # sp_quad >= 2: confined sin^2 sponge (as ECMWF/GFS): zero below sp_top (e.g. 0.03 = 30 hPa), rising smoothly to
        # 1/sponge at sigma 0.004 (~4 hPa) and above; winds only, no temperature relaxation
        rmp = jnp.clip((S['sp_top'] - sig) / jnp.maximum(S['sp_top'] - 0.004, 1e-4), 0.0, 1.0)
        spg = jnp.where(S['sp_quad'] >= 2, jnp.sin(0.5 * jnp.pi * rmp) ** 2 / S['sponge'],
                        jnp.where(S['sp_quad'] > 0, jnp.clip((S['sp_top'] - sig) / S['sp_top'], 0.0, 1.0) ** 2 / S['sponge'],
                        jnp.where(sig < 0.05, 1.0 / S['sponge'], 0.0))); du = du - spg * u; dv = dv - spg * v
        # ---------------- SPPT-like noise on the physics (not radiation)
        if self.sppt_on:
            lonr = jnp.radians(jnp.asarray(self.LO, jnp.float32)); latr2 = jnp.radians(jnp.asarray(self.LA, jnp.float32))
            pat = sum(jnp.sin(S['kx'][i] * lonr + S['ky'][i] * latr2 + S['ph'][i] + S['om'][i] * cr['t']) for i in range(NWAVE)) / math.sqrt(NWAVE / 2)
            taper = jnp.clip((sig - 0.1) / 0.15, 0, 1) * jnp.clip((0.97 - sig) / 0.1, 0, 1)            # off near the ground and in the stratosphere (as ECMWF's SPPT)
            fac = 1 + jnp.clip(S['sppt'] * pat, -0.5, 0.5) * taper
            # noise on convection, condensation and rain only: scaling the implicit boundary-layer mixing past 1 overshoots
            # and blows the run up (seen in 1 of 3 test runs)
            dT = dTbl + (dT - rad - dTbl) * fac + rad; dq = dqbl + (dq - dqbl) * fac
        _Rr = locals().get('Rr'); _cov = _Rr['cover'] if isinstance(_Rr, dict) and 'cover' in _Rr else jnp.zeros_like(Ts)   # diagnostic only (19 Nov)
        diag = dict(**({'lf_ifs': LF_ifs} if self.S.get('phys_ifs', 0) else {}), cover=_cov, rain=Psurf + Pc * 0.0, H=H, E=E, ust=ust, tx=taux, ty=tauy, fst=fst, stab=(rib > 0).astype(jnp.float32), txn=-rho * cdn * V1 * u1, zmo=zt_d, wst=wst_d, V1=V1, sw_sfc=sw_sfc, lw_dn=lw_dn, Ts=Ts, chv=chv, beta=beta, dqsdT=qss * 17.67 * 243.5 / (Ts - 29.65) ** 2)
        if cfa_n is not None: diag.update(cfa_n=cfa_n, cql_n=cql_n, cTp_n=cTp_new, **({'cnet': cnet, 'caut': cnet_aut} if cnet is not None else {}), **({'qrp_n': qrp_n, 'qsp_n': qsp_n, 'rfus': _dTf} if 'qrp' in cr else {}))
        # P1 diagnostic (3 Nov): boundary-layer top vs lifting condensation level of the lowest-level air
        # (Bolton-type estimate z_lcl ~ 125 m per K of dew-point depression)
        rib0 = G * zc * (thv - thv1) / (thv1 * Vz2)                                                  # 24 Nov: IFS 3.10.1 diagnostic BLH (no parcel excess), output only
        hbl_ifs = jnp.clip(jnp.min(jnp.where(rib0 > 0.25, zc, 3000.0), axis=0), 0.0, 3000.0); hbl_tm = jnp.clip(jnp.min(jnp.where(above, zc, 3000.0), axis=0), 0.0, 3000.0)
        z0d = jnp.where(self.land, 0.1, 2e-4); f10 = jnp.log(10.0 / z0d) / jnp.log(jnp.maximum(z1, 12.0) / z0d)   # 24 Nov: hbl10 diagnostic (output only)
        thv10 = thvs + f10 * (thv1 - thvs); rib10 = G * (zc - 10.0) * (thv - thv10) / (thv10 * Vz2)
        hbl10 = jnp.clip(jnp.min(jnp.where((rib10 > 0.25) & (zc > 10.0), zc, 3000.0), axis=0), 0.0, 3000.0)
        # hbl10i (24 Nov): same, linearly interpolated in Ri between the first level above 0.25 and the level below it (as usual BLH diagnostics)
        Lv = zc.shape[0]; kk = jnp.max(jnp.where((rib10 > 0.25) & (zc > 10.0), jnp.arange(Lv)[:, None, None], -1), axis=0)
        kk_ = jnp.clip(kk, 0, Lv - 2); r_hi = jnp.take_along_axis(rib10, kk_[None], 0)[0]; r_lo = jnp.take_along_axis(rib10, (kk_ + 1)[None], 0)[0]
        z_hi = jnp.take_along_axis(zc, kk_[None], 0)[0]; z_lo = jnp.take_along_axis(zc, (kk_ + 1)[None], 0)[0]
        wgt = jnp.clip((0.25 - r_lo) / jnp.maximum(r_hi - r_lo, 1e-6), 0.0, 1.0)
        hbl10i = jnp.where((kk >= 0) & (kk <= Lv - 2), z_lo + wgt * (z_hi - z_lo), hbl10)
        hbl10 = jnp.where(rib10[-1] > 0.25, 10.0 + (zc[-1] - 10.0) * 0.25 / jnp.maximum(rib10[-1], 1e-6), hbl10)   # inversion below level 1: linear in Ri
        hbl10i = jnp.where(rib10[-1] > 0.25, hbl10, hbl10i)
        # hbl_ifsi (24 Nov): IFS 3.10.1 definition (reference = lowest model level, no excess) WITH Ri interpolation between bracketing levels
        k2 = jnp.max(jnp.where(rib0 > 0.25, jnp.arange(Lv)[:, None, None], -1), axis=0); k2_ = jnp.clip(k2, 0, Lv - 2)
        q_hi = jnp.take_along_axis(rib0, k2_[None], 0)[0]; q_lo = jnp.take_along_axis(rib0, (k2_ + 1)[None], 0)[0]
        y_hi = jnp.take_along_axis(zc, k2_[None], 0)[0]; y_lo = jnp.take_along_axis(zc, (k2_ + 1)[None], 0)[0]
        hbl_ifsi = jnp.where((k2 >= 0) & (k2 <= Lv - 2), y_lo + jnp.clip((0.25 - q_lo) / jnp.maximum(q_hi - q_lo, 1e-6), 0.0, 1.0) * (y_hi - y_lo), hbl_ifs)
        diag.update(km_bl=Km, hbl=hbl, zlcl=zlcl, hbl_ifs=hbl_ifs, hbl_tm=hbl_tm, excess=excess, hbl10=hbl10, hbl10i=hbl10i, hbl_ifsi=hbl_ifsi)
        diag.update(rain_csrc=jnp.sum(Pconv_src, 0), rain_lsrc=jnp.sum(src, 0), ev_prof=ev)   # diagnostic only (20 Nov): rain produced by convection / grid-scale, evaporation per layer
        if self.S.get('conv_diag', 0) and getattr(self, '_shd', None) is not None: diag.update(**self._shd)
        if S['conv'] == 'mf': diag.update(on_dp=on_dp, on_sh=on_sh, on_bmjsh=(shallow & ~okmf).astype(jnp.float32))
        if 'on_mid' in locals(): diag.update(on_mid=on_mid)
        if S['conv'] == 'mf':
            # D3 diagnostic (B-C1): 'orphan' columns = the undiluted parcel test says deep (so no shallow mixing) but the entraining
            # mass-flux plume is not deep (no deep convection) -> neither scheme acts; only grid-scale condensation is left
            orph = deep & ~okmf
            diag.update(on_orph=orph.astype(jnp.float32), lsc_orph=jnp.where(orph, (cond * mass).sum(0), 0.0), lsc_all=(cond * mass).sum(0))   # share of columns: deep plume / shallow plume / old shallow test
        diag.update(h_bl=dTbl, h_deep=dTc, h_shal=dTs, h_lsc=LV / CP * cond, h_evap=-LV / CP * evap)
        diag.update(u_bl=dubl_, v_bl=dvbl_, u_cmt=du_cmt, v_cmt=dv_cmt)
        diag['rad_app'] = rad                                                                       # the heating actually applied (relaxation above rad_top)                                   # momentum tendencies by process (m/s/s)        # heating by process (K/s), for budget diagnostics
        diag.update(q_bl=dqbl, q_deep=dqc, q_shal=dqs, q_lsc=-cond, q_evap=evap)                            # moistening by process (kg/kg/s), 850-925 moisture budget (peer 3 Nov)
        if Rr is not None: diag['rad'] = Rr
        if conv_cache is not None: diag['conv'] = conv_cache
        if Rr is not None and 'cloud' in Rr: diag['cld'] = Rr['cloud']
        if Rr is not None and 'c_ls' in Rr: diag.update(c_ls=Rr['c_ls'], c_tow=Rr['c_tow'], c_anv=Rr['c_anv'])                                     # cloud fraction (only on fresh radiation calls)
        if h_ent is not None: diag['h_ent'] = h_ent
        return dict(T=dT, q=dq, u=du, v=dv), diag
    # ------------------------------------------------------------------------------------------------ dynamics + time loop
    def build(self, when_utc, split=False):
        """when_utc: datetime of the start (sun position)."""
        self.doy0 = float(when_utc.timetuple().tm_yday); self.utc0 = float(when_utc.hour); hor = self.coords.horizontal; M = self
        same = (getattr(self, '_built', None) is not None and self._built[0] == split and np.array_equal(self._built[1], np.asarray(self.oro))
                and np.array_equal(self._built[2], np.asarray(self.zs)) and np.array_equal(self._built[3], np.asarray(self.land)))
        self.built_for = when_utc
        if same: return                                                                             # same grid, terrain and coast: reuse the compiled model
        self._jit = {}; self._built = (split, np.asarray(self.oro), np.asarray(self.zs), np.asarray(self.land))
        self.eq = (primitive_equations.SemiLagrangianPrimitiveEquationsHybrid if self.hyb else primitive_equations.SemiLagrangianPrimitiveEquations)(self.ref_t, self.oro, self.coords_dyn, self.ps, humidity_key='specific_humidity',
                                                                       monotone_tracers=True, nodal_tracers=self.trkeys(), departure_iterations=int(self.S.get('sl_iter', 1)), monotone_dynamics=bool(self.S.get('mono', True)),
                                                                       **({'vertical_interpolation_order': 'cubic'} if self.S.get('sl_vcubic', 0) > 0 else {}))   # sl_vcubic (5 Nov 23:00): cubic vertical SL interpolation (Dinosaur default linear smears the tropopause: +1.5 K/day physics-off)
        _vc = str(self.S.get('vc_fields', '') or '')
        if self.S.get('sl_vcubic', 0) > 0 and _vc in ('t', 'uv'):
            # vc_fields (5 Dec, Day-10 5-why): cubic vertical SL interpolation for ONE field group only, linear for the rest. sl_vcubic was brought in
            # for the tropopause TEMPERATURE (5 Nov); the Day-10 excess may come from cubic on the WINDS. 't': temperature cubic, winds + tracers linear;
            # 'uv': winds cubic, temperature + tracers linear. Dinosaur moves winds (transport_wind) and T (transport_scalar with
            # limiter_bound_reference) in separate calls, so the order is overridden per call. Process-wide (one variant per job).
            _sl = primitive_equations.semi_lagrangian
            _tw = getattr(_sl, '_orig_transport_wind', _sl.transport_wind); _ts = getattr(_sl, '_orig_transport_scalar', _sl.transport_scalar)
            _sl._orig_transport_wind, _sl._orig_transport_scalar = _tw, _ts
            _wo = 'cubic' if _vc == 'uv' else 'linear'; _to = 'cubic' if _vc == 't' else 'linear'
            def _tw2(*a, **k): k['vertical_order'] = _wo; return _tw(*a, **k)
            def _ts2(*a, **k): k['vertical_order'] = (_to if 'limiter_bound_reference' in k else 'linear'); return _ts(*a, **k)
            _sl.transport_wind, _sl.transport_scalar = _tw2, _ts2
        _vt = float(self.S.get('vc_top', 0) or 0)
        if self.S.get('sl_vcubic', 0) > 0 and _vt > 0 and _vc not in ('t', 'uv'):
            # vc_top (6 Dec, Day-10 5-why): split by HEIGHT. Every call that cand2 makes cubic is done both ways and blended by sigma: cubic above
            # sigma = vc_top - 0.05, linear below vc_top + 0.05, linear ramp between (jet + tropopause cubic, lower troposphere linear). Process-wide.
            _sl = primitive_equations.semi_lagrangian
            _tw = getattr(_sl, '_orig_transport_wind', _sl.transport_wind); _ts = getattr(_sl, '_orig_transport_scalar', _sl.transport_scalar)
            _sl._orig_transport_wind, _sl._orig_transport_scalar = _tw, _ts
            _sg = np.asarray(self.coords_dyn.vertical.centers, dtype=float)
            _wt = jnp.asarray(np.clip((_vt + 0.05 - _sg) / 0.1, 0.0, 1.0), dtype=jnp.float32)
            def _bl(c, l): w = _wt.reshape((-1,) + (1,) * (c.ndim - 1)); return w * c + (1 - w) * l
            def _tw3(*a, **k):
                if k.get('vertical_order', 'linear') != 'cubic': return _tw(*a, **k)
                kc = dict(k, vertical_order='cubic'); kl = dict(k, vertical_order='linear'); uc, vc_ = _tw(*a, **kc); ul, vl = _tw(*a, **kl)
                return _bl(uc, ul), _bl(vc_, vl)
            def _ts3(*a, **k):
                if k.get('vertical_order', 'linear') != 'cubic': return _ts(*a, **k)
                return _bl(_ts(*a, **dict(k, vertical_order='cubic')), _ts(*a, **dict(k, vertical_order='linear')))
            _sl.transport_wind, _sl.transport_scalar = _tw3, _ts3
            print(f'vc_top {_vt}: cubic weight by level', np.round(np.asarray(_wt), 2).tolist(), flush=True)
        cl = hor.cos_lat
        class Phys(time_integration.ExplicitODE):
            def explicit_terms(self_, state):
                aux = primitive_equations.compute_diagnostic_state_sigma(state.replace(tracers={}), M.coords)
                T = (aux.temperature_variation + M.ref_t[:, None, None]) / M.K; q = state.tracers['specific_humidity']
                u = aux.cos_lat_u[0] / cl / M.MPS; v = aux.cos_lat_u[1] / cl / M.MPS
                ps = jnp.exp(hor.to_nodal(state.log_surface_pressure))[0] / M.PA
                cr_ = M._carry
                if M.S.get('t_adv', 0):                                                              # 27 Dec (INP-1): exact advective tendencies of THIS step = (after dynamics - end of last step) / dt
                    assert split, 't_adv needs process splitting'
                    qn_ = cr_['cnet'] if 'cnet' in cr_ else 0.0                                      # the cloud's net condensation of the last step, applied after t_last / q_last were stored
                    M._adv = dict(t_adv=jnp.asarray((T - (jnp.where(cr_['cTp'] > 100.0, cr_['cTp'], cr_['t_last']) if 'cnet' in cr_ else cr_['t_last'])) / M.dt_s, jnp.float32), q_adv=jnp.asarray((q - cr_['q_last']) / M.dt_s + qn_, jnp.float32)); cr_ = dict(cr_, **M._adv)
                tend, d_ = M.column(T, q, u, v, ps, cr_, div=hor.to_nodal(state.divergence) * M.SEC, om=M.omega_nodal(state) if (M.S.get('midlev', 0) or M.S.get('lsc_sub', 0) or M.S.get('cld_src', 0)) else None)
                if M.S.get('rain_step', 0): assert split, 'rain_step needs process splitting'; M._dstep = dict(rain=d_['rain'], E=d_['E'])   # CNT-1 (1 Jan 2027)
                if M.S.get('phys_off'): tend = jax.tree_util.tree_map(jnp.zeros_like, tend)        # dynamics only (energy checks)
                vt = hor.to_modal(jax.tree_util.tree_map(lambda x: x * M.MPS / M.SEC / cl, (tend['u'], tend['v'])))
                return primitive_equations.State(vorticity=hor.curl_cos_lat(vt), divergence=hor.div_cos_lat(vt),
                                                 temperature_variation=hor.to_modal(tend['T'] * M.K / M.SEC), log_surface_pressure=jnp.zeros_like(state.log_surface_pressure),
                                                 tracers=dict({'specific_humidity': tend['q'] / M.SEC}, **({'cloud_fraction': jnp.zeros_like(tend['q']), 'cloud_water': jnp.zeros_like(tend['q'])} if M.cadv() else {})), sim_time=None if state.sim_time is None else 0.0)
        self.phys = Phys()
        res = hor.latitude_nodes / 128; tau = self.ps.nondimensionalize(8.6 / (2.4 ** np.log2(res)) * float(self.S.get('diff_x', 1.0)) * units.hours)   # diff_x: e-folding time multiplier (larger = weaker damping of the smallest scales)
        self.filt = primitive_equations.step_filter_excluding_nodal_tracers(time_integration.horizontal_diffusion_step_filter(hor, dt=self.dt, tau=tau, order=int(self.S.get('diff_order', 2))), nodal_tracers=self.trkeys())
        split = split or bool(self.S.get('phys_split', 0))                                          # 27 Dec: selectable from the config, default off
        if split:
            # process splitting: dynamics first, then the physics once per step from the new state (half the physics cost;
            # how most operational models couple their physics)
            dyn = time_integration.step_with_filters(time_integration.semi_lagrangian_crank_nicolson_rk2(self.eq, self.dt, off_centering=float(self.S.get('si_off', 0.05)), warm_start_corrector=True), [self.filt])
            if self.S.get('q_fix', 0):
                # q_fix 1 (1 Jan 2027, CONS-3): the semi-Lagrangian transport does not conserve vapour (CONS-1/2: 0.7-0.9 mm/day lost with phys_ifs 2);
                # proportional global mass fixer after the dynamics: vapour x (mass before / mass after). The column physics conserves by itself.
                gw_ = np.polynomial.legendre.leggauss(len(self.lat)); gw_ = np.interp(np.sin(np.radians(np.asarray(self.lat))), gw_[0], gw_[1]); gw_ = jnp.asarray(gw_ / gw_.sum(), jnp.float32); dyn0_ = dyn
                def mass_(s_):
                    ps_ = jnp.exp(hor.to_nodal(s_.log_surface_pressure))[0] / self.PA; return ((s_.tracers['specific_humidity'] * self.pres(ps_)[1]).sum(0).mean(0) * gw_).sum()
                def dyn(s_):
                    n_ = dyn0_(s_); r_ = jnp.clip(mass_(s_) / mass_(n_), 0.98, 1.02); return n_.replace(tracers=dict(n_.tracers, specific_humidity=n_.tracers['specific_humidity'] * r_))
            def step(st):
                st = dyn(st); tnd = self.phys.explicit_terms(st)
                return jax.tree_util.tree_map(lambda a, b: a + self.dt * b, st, tnd)
            self.step = step
        else:
            eqs = time_integration.compose_equations([self.eq, self.phys])
            self.step = time_integration.step_with_filters(time_integration.semi_lagrangian_crank_nicolson_rk2(eqs, self.dt, off_centering=float(self.S.get('si_off', 0.05)), warm_start_corrector=True), [self.filt])
    def cadv(self):
        return bool(self.S.get('cld_adv', 0)) and self.S.get('cld_prog', 0) >= 2
    def trkeys(self):
        return ('specific_humidity', 'cloud_fraction', 'cloud_water') if self.cadv() else ('specific_humidity',)
    def cloud_apply(self, st, cr):
        """cld_prog >= 2: apply the prognostic cloud's net condensation (latent heat, vapour) as its own split step."""
        if 'cnet' not in cr: return st, cr
        hor = self.coords.horizontal; dts = self.dt_s
        dTv = hor.to_modal(LV / CP * cr['cnet'] * dts * self.K)
        q = st.tracers['specific_humidity']
        st = st.replace(temperature_variation=st.temperature_variation + dTv, tracers=dict(st.tracers, specific_humidity=jnp.maximum(q - cr['cnet'] * dts, 0.0)))
        if self.cadv():
            # cld_adv (26 Nov, cloud 5-why: 2/3 of ERA5 cloud area sits over non-convecting points): a and q_l are SL-advected nodal tracers (IFS: advected
            # prognostic variables). The physics computed its new a, q_l from the PRE-step values (cfa_in/cql_in); its INCREMENT is added to the
            # advected tracer so neither the advection nor the physics is lost.
            fa = jnp.clip(cr['cfa'], 0.0, 1.0); fq = jnp.maximum(cr['cql'], 0.0)                     # 28 Nov: physics output on the advected cloud, stored directly
            fa = jnp.where(fq < 1e-8, 0.0, fa)
            st = st.replace(tracers=dict(st.tracers, cloud_fraction=fa, cloud_water=fq)); cr = dict(cr, cfa=fa, cql=fq, cfa_in=fa, cql_in=fq)
        # the spectral transform smooths the point-wise latent heating, so the reference temperature for the next dq_sat/dt must be the TRUE
        # nodal temperature after this step (25 Nov: storing the predicted value made T - cTp grow 0.3 -> 7.8 K in 5 steps -> runaway)
        aux = primitive_equations.compute_diagnostic_state_sigma(st.replace(tracers={}), self.coords)
        return st, dict(cr, cTp=(aux.temperature_variation + self.ref_t[:, None, None]) / self.K)
    def pres(self, ps, xp=jnp):
        """(12 Nov, D3) layer-centre pressure, layer thickness and interface pressure (Pa) for surface pressure ps [X, Y]."""
        if not self.hyb:
            return (xp.asarray(self.sig)[:, None, None] * ps[None], xp.asarray(self.dsig)[:, None, None] * ps[None], xp.asarray(self.sigb)[:, None, None] * ps[None])
        return (xp.asarray(self.hA_c)[:, None, None] + xp.asarray(self.hB_c)[:, None, None] * ps[None], xp.asarray(self.hdA)[:, None, None] + xp.asarray(self.hdB)[:, None, None] * ps[None],
                xp.asarray(self.hA_b)[:, None, None] + xp.asarray(self.hB_b)[:, None, None] * ps[None])
    def geopot(self, T, q, ps, zs_n):
        """(12 Nov, D3) hydrostatic geopotential (m2 s-2) at layer centres from interface pressures, virtual temperature; for hyb."""
        pc, dp, pb = self.pres(ps); Tv = T * (1 + 0.608 * q)
        dphi_lay = RD * Tv * jnp.log(pb[1:] / jnp.maximum(pb[:-1], 1.0))                          # thickness of each layer
        phi_top = G * zs_n[None] + jnp.cumsum(dphi_lay[::-1], axis=0)[::-1]                          # geopotential at each layer's top interface
        return (phi_top - dphi_lay) + RD * Tv * jnp.log(pb[1:] / pc)                                 # centre = bottom interface + the part between it and the centre
    def dfi(self, state):
        if self.S.get('dfi_off', 0) > 0: return state                                   # dfi_off (6 Nov): the adiabatic DFI removes part of the solar thermal tide (rootcause 13:10)
        if 'dfi' in self._jit: return self._jit['dfi'](state)
        f = self._jit['dfi'] = jax.jit(time_integration.digital_filter_initialization(equation=self.eq, ode_solver=functools.partial(time_integration.semi_lagrangian_crank_nicolson_rk2, warm_start_corrector=True, off_centering=0.05),
                                                                  filters=[self.filt], time_span=self.ps.nondimensionalize(float(self.S.get('dfi_span', 6.0)) * units.hour), cutoff_period=self.ps.nondimensionalize(6 * units.hour), dt=self.dt))
        return f(state)
    def omega_nodal(self, state):
        """large-scale omega (Pa/s, nodal [L, X, Y]) from Dinosaur's sigma-coordinate vertical velocity (for midlev)."""
        assert not self.hyb, 'midlev: omega_nodal is sigma-coordinate only'
        hor = self.coords.horizontal; vert = self.coords.vertical
        alpha = primitive_equations.get_sigma_ratios(vert)[:, None, None]; dsg = jnp.asarray(vert.layer_thickness)[:, None, None]; sgc = jnp.asarray(vert.centers)[:, None, None]
        cu = [hor.to_nodal(x) for x in spherical_harmonic.get_cos_lat_vector(state.vorticity, state.divergence, hor, clip=False)]
        cg = [hor.to_nodal(x) for x in hor.cos_lat_grad(state.log_surface_pressure, clip=False)]
        udg = sum(a * b * hor.sec2_lat for a, b in zip(cu, cg))
        F = sigma_coordinates.cumulative_sigma_integral(hor.to_nodal(state.divergence) + udg, vert)
        aF = alpha * F; gpart = (aF + jnp.pad(aF, [(1, 0), (0, 0), (0, 0)])[:-1]) / dsg
        ps = jnp.exp(hor.to_nodal(state.log_surface_pressure))[0] / self.PA
        return (udg - gpart) * sgc * ps[None] * self.SEC
    def surface(self, state, cr):
        """after each step: ocean mixed layer, land temperature and soil moisture, rain total."""
        if self.cadv():
            # 28 Nov FIX (cldpkg runaway): the cloud physics runs on the ADVECTED cloud (sequential splitting - each process conserves water);
            # before, it ran on the pre-advection cloud and its change was added as an increment, which created water where the dynamics and
            # the physics' vertical transports moved the same water.
            cr = dict(cr, cfa=state.tracers['cloud_fraction'], cql=state.tracers['cloud_water'])
        if self.S.get('t_adv', 0): cr = dict(cr, **self._adv)                                         # same trace as step(): the tendencies the physics of this step has seen
        hor = self.coords.horizontal; cl = hor.cos_lat; S = dict(self.S); S.update(cr['prm'])
        aux = primitive_equations.compute_diagnostic_state_sigma(state.replace(tracers={}), self.coords)
        T = (aux.temperature_variation + self.ref_t[:, None, None]) / self.K; q = state.tracers['specific_humidity']
        u = aux.cos_lat_u[0] / cl / self.MPS; v = aux.cos_lat_u[1] / cl / self.MPS; ps = jnp.exp(hor.to_nodal(state.log_surface_pressure))[0] / self.PA
        tnd, d = self.column(T, q, u, v, ps, cr, rad_fresh=True, div=hor.to_nodal(state.divergence) * self.SEC, om=self.omega_nodal(state) if (self.S.get('midlev', 0) or self.S.get('lsc_sub', 0) or self.S.get('cld_src', 0)) else None)
        if self.S.get('rain_step', 0): d = dict(d, **self._dstep)                                     # CNT-1: same trace as step(): the rain and evaporation that changed the air, not those of this second call (which sees the state after the clouds and rains less)
        return self.surface_cols(T, q, u, v, ps, cr, tnd, d)
    def surface_cols(self, T, q, u, v, ps, cr, tnd, d):
        """(13 Dec, MEGAM-R step 4) the grid-independent part of surface(): ocean, land, rain total and the carry, from the
        column fields and one column() call. Shared with the regional model (scripts/regional/r4phys.py); unchanged code."""
        S = dict(self.S); S.update(cr['prm']); dt = self.dt_s; sea = (~self.land) & (cr['sst'] > 0)
        # mixed layer: strong winds stir up cooler water (about ent K/day at 25 m/s), recovering slowly toward the start
        if 'ocean' in cr:                                                                           # ocean column: heat, wind stirring, cold wake
            p1 = self.pres(ps)[0][-1]; rho1 = p1 / (RD * T[-1] * (1 + 0.61 * q[-1]))
            kt = rho1 * d['ust'] ** 2 / d['V1']                                                     # stress on the sea = rho cd V1 (u1, v1)
            Qns = d['lw_dn'] - SB * cr['sst'] ** 4 - d['H'] - LV * d['E']
            ocn, sst_o = ocean_step(cr['ocean'], Qns, d['sw_sfc'], kt * u[-1], kt * v[-1], self.fcor, dt, mask=sea, fw=d['E'] - d['rain'], xp=jnp)
            sst = jnp.where(sea, sst_o, cr['sst'])
            if self.S.get('ocean3d'):                                                               # stage 2: currents, upwelling, thermocline waves
                tx, ty = kt * u[-1], kt * v[-1]; q_ = None
                if self.S['ocean3d'] == 'rgo':
                    rg = orgo.step(cr['rgo'], tx, ty, self.rgg, dt, xp=jnp)
                    q_ = orgo.column_transports(rg, self.rgg, self.ocg, tx, ty, self.fcor, xp=jnp)
                ocn = ocur.step(ocn, tx, ty, self.fcor, self.ocg, dt, xp=jnp, q=q_)
                sst = jnp.where(sea, ocn['T'][0], cr['sst'])
        else:                                                                                       # old slab
            cool = -S['ent'] / 86400.0 * jnp.maximum(d['V1'] - 10.0, 0) ** 2 / 225.0 * (40.0 / S['h_ml'])
            warm = (cr['sst0'] - cr['sst']) / (5 * 86400.0)
            sst = jnp.where(sea, jnp.maximum(cr['sst'] + dt * (cool + warm), cr['sst0'] - 5.0), cr['sst'])
        # emis_land (19 Nov): land broadband emissivity; net LW = eps (LW_dn - sigma T^4) (Kirchhoff: reflects (1 - eps) LW_dn).
        # ERA5-implied over 20-40N land 0.967 (str vs skin, 36 h); IFS Part IV Table 2.8 0.99 outside / 0.93-0.96 in the window. Default 1 = unchanged.
        eml = S['emis_land']
        if float(self.S.get('emis_land', 1.0)) != 1.0: net = d['sw_sfc'] + eml * (d['lw_dn'] - SB * cr['tl'] ** 4) - d['H'] - LV * d['E']
        else: net = d['sw_sfc'] + d['lw_dn'] - SB * cr['tl'] ** 4 - d['H'] - LV * d['E']                 # default: the original expression (bit-identical control)
        # sfc_imp: land skin temperature implicit too - net flux linearised in tl (LW emission, sensible, latent)
        kk = 4 * SB * cr['tl'] ** 3 + CP * d['chv'] + LV * d['chv'] * d['beta'] * d['dqsdT']
        cap = S['cap_land'] + jnp.where(S['sfc_imp'] > 0, dt * kk, 0.0)
        if self.S.get('skin_ifs', 0):
            # skin_ifs (A/P1 land root cause, 19 Nov): IFS Cy38r1 Part IV eq. 3.75 - the skin has NO heat capacity:
            #   SW + LW + H + LE (into the surface) = Lambda_sk (Tsk - T1), Lambda_sk 10 W m-2 K-1 (low vegetation, Table 8.2; 15 bare);
            # solved implicitly (one Newton step, K = d(net)/dTsk as sfc_imp). Soil: 4 layers 0.07/0.21/0.72/1.89 m (Table 8.6),
            # (rho C) 2.19e6 J m-3 K-1 (8.5.1), lambda_T = Ke (lambda_sat - 0.19) + 0.19, Ke = log10(max(0.1, theta/theta_sat)) + 1 (8.57-8.59),
            # lambda_sat = 3.44^(1-0.472) 0.57^0.472 = 1.47 (8.58, theta_sat 0.472); zero flux at the bottom (8.55).
            lam = self.S['skin_lam']; kk0 = 4 * eml * SB * cr['tl'] ** 3 + CP * d['chv'] + LV * d['chv'] * d['beta'] * d['dqsdT']
            ts = cr['ts']; tsk = cr['tl'] + (net - lam * (cr['tl'] - ts[0])) / (kk0 + lam)
            tl = jnp.where(self.land, jnp.clip(tsk, 230.0, 340.0), cr['tl'])
            Dz = jnp.asarray([0.07, 0.21, 0.72, 1.89]); rc = 2.19e6
            ke = jnp.log10(jnp.maximum(0.1, jnp.clip(cr['w'] / (S['bucket'] * 1000), 0, 1))) + 1.0; lt = ke * (1.47 - 0.19) + 0.19
            g0 = lam * (tl - ts[0]); gi = [lt * (ts[k] - ts[k + 1]) / (0.5 * (Dz[k] + Dz[k + 1])) for k in range(3)]
            fin = [g0] + gi; fout = gi + [jnp.zeros_like(g0)]
            ts2 = jnp.stack([ts[k] + dt * (fin[k] - fout[k]) / (rc * Dz[k]) for k in range(4)])
            ts_new = jnp.where(self.land[None], ts2, ts)
        elif self.S.get('soil_fr', 0):
            # soil_fr (track root cause, 5 Nov): force-restore soil (Deardorff 1978, JGR 83; Noilhan & Planton 1989 ISBA):
            #   dTs/dt = G / C_eff - (2 pi / tau) (Ts - T2),   dT2/dt = (Ts - T2) / tau,   tau = 1 day,
            #   C_eff = mu sqrt(tau) / (2 sqrt(pi)) (mu = soil thermal inertia, J m-2 K-1 s-1/2; 1400 -> 1.17e5 J m-2 K-1).
            # The one-slab land had no restore term: a net night-time loss kept cooling the skin (central India -2.7 K by 24 h).
            tau_s = 86400.0; ceff = self.S['soil_mu'] * math.sqrt(tau_s) / (2 * math.sqrt(math.pi))
            capf = ceff + jnp.where(S['sfc_imp'] > 0, dt * kk, 0.0)
            tlf = cr['tl'] + dt * (net / capf - 2 * math.pi / tau_s * (cr['tl'] - cr['tl2']))
            tl = jnp.where(self.land, jnp.clip(tlf, 230.0, 330.0), cr['tl'])
            tl2 = jnp.where(self.land, cr['tl2'] + dt * (cr['tl'] - cr['tl2']) / tau_s, cr['tl2'])
        else:
            tl = jnp.where(self.land, jnp.clip(cr['tl'] + dt * net / cap, 230.0, 330.0), cr['tl'])
        rain_w = d['rain'] + (d['caut'] if (self.S.get('bucket_caut', 0) and 'caut' in d) else 0.0)   # SA-D1 (18 Dec): bucket_caut 1 -> the cloud scheme's autoconversion rain also wets the soil (default 0: unchanged)
        w = jnp.where(self.land, jnp.clip(cr['w'] + dt * (rain_w - d['E']), 0.0, S['bucket'] * 1000), cr['w'])
        out = dict(cr, sst=sst, tl=tl, w=w, rain=cr['rain'] + dt * d['rain'], t=cr['t'] + dt)
        if 'acc_sw' in cr:                                                                         # F2 (8 Dec): output only, no physics
            out.update(acc_sw=cr['acc_sw'] + dt * d['sw_sfc'], acc_lw=cr['acc_lw'] + dt * (d['lw_dn'] - SB * d['Ts'] ** 4), acc_sh=cr['acc_sh'] + dt * d['H'], acc_lh=cr['acc_lh'] + dt * LV * d['E'])
        if 'cfa' in cr:
            out['cfa'] = d['cfa_n']; out['cql'] = d['cql_n']; out['cTp'] = d['cTp_n']; out['cinit'] = jnp.ones_like(cr['cinit'])   # cld_prog carry
            if 'qrp_n' in d: out['qrp'] = d['qrp_n']; out['qsp'] = d['qsp_n']                        # rain_prog
            if 'cnet' in d: out['cnet'] = d['cnet']; out['rain'] = out['rain'] + dt * d['caut']
        if 'ondp' in cr: out['ondp'] = cr['ondp'] + dt * d['on_dp']                                   # conv_diag: time-integrated deep-active flag
        if 'onsh' in cr: out['onsh'] = cr['onsh'] + dt * d['on_sh']                                   # conv_diag: time-integrated shallow-active flag
        if 'shq85' in cr: out['shq85'] = cr['shq85'] + dt * d['shq85']; out['shmb'] = cr['shmb'] + dt * d['shmb']
        if 'q0v' in cr: out['q0v'] = d['H'] / (1.2 * CP) + 0.61 * 290.0 * d['E'] / 1.2          # Q0v = H/(rho cp) + 0.61 T E/rho (rho 1.2, T 290)
        if 'tx' in cr: out['tx'] = cr['tx'] + dt * d['tx']; out['ty'] = cr['ty'] + dt * d['ty']; out['fsta'] = cr['fsta'] + dt * d['fst']; out['staba'] = cr['staba'] + dt * d['stab']; out['txn'] = cr['txn'] + dt * d['txn']; out['zmo'] = cr['zmo'] + dt * d['zmo']; out['wsta'] = cr['wsta'] + dt * d['wst']          # stress_out: time-integrated surface stress (N m-2 s)
        if 'evap' in cr: out['evap'] = cr['evap'] + dt * d['E']                                     # evap_out: total surface evaporation since start (kg m-2)
        if self.S.get('soil_fr', 0): out['tl2'] = tl2
        if self.S.get('skin_ifs', 0): out['ts'] = ts_new
        if self.S.get('land_rc', 0): out['swd'] = d['sw_sfc'] / (1.0 - (self.lmap['alb'] if self.S.get('land_map', 0) else S['alb_land']))                # downward SW (land albedo) for the canopy f1
        if 'ocean' in cr: out['ocean'] = ocn
        if 'rgo' in cr: out['rgo'] = rg
        if 'rad' in cr: out['rad'] = d['rad']
        if 'radh' in cr: out['radh'] = jnp.asarray(d['rad']['heating'] * jnp.ones_like(cr['radh']), jnp.float32)
        if 'conv' in cr and 'conv' in d: out['conv'] = d['conv']
        if 'q_adv' in cr:
            # q_adv: dynamics-only moisture tendency of the last step = total change - physics tendency (evaluated at the previous end state)
            out['q_adv'] = jnp.asarray((q - cr['q_last']) / dt - cr['dqp'], jnp.float32)
            if 't_adv' in cr:
                # phys_ifs 2: also the temperature, and both averaged over the calls since the start of the held-convection interval (conv_every)
                ck_ = max(int(self.S.get('conv_every', 0)), 1); i_ = ((jnp.round(cr['t'] / dt).astype(jnp.int32) - 1) % ck_).astype(jnp.float32)
                av_ = lambda new, old: jnp.asarray(jnp.where(i_ == 0, new, (old * i_ + new) / (i_ + 1.0)), jnp.float32)
                out['q_adv'] = av_(out['q_adv'], cr['q_adv']); out['t_adv'] = av_((T - cr['t_last']) / dt - cr['dtp'], cr['t_adv'])
                if self.S.get('t_adv', 0): out['q_adv'], out['t_adv'] = cr['q_adv'], cr['t_adv']       # 80 km: exact values from the step
                out['t_last'] = jnp.asarray(T, jnp.float32); out['dtp'] = jnp.asarray(tnd['T'] + (LV / CP * d['cnet'] if 'cnet' in d else 0.0), jnp.float32)   # incl. the cloud's net condensation (applied as its own split step)
            out['q_last'] = jnp.asarray(q, jnp.float32); out['dqp'] = jnp.asarray(tnd['q'], jnp.float32)
            if 't_adv' in cr and 'cnet' in d: out['dqp'] = jnp.asarray(tnd['q'] - d['cnet'], jnp.float32)   # 22 Dec: phys_ifs 1 + q_adv misses this term (kept unchanged there)
        return out
    def run(self, state, carry, hours, every_h=6, box=(40.0, 120.0, -10.0, 45.0)):
        """returns per-output dict of cropped fields (lon/lat box): mslp, vo850, vo700, z850, z700, u/v lowest level, rain total."""
        hor = self.coords.horizontal; k850 = int(np.argmin(abs(self.sig - 0.85))); k700 = int(np.argmin(abs(self.sig - 0.70)))
        ix = np.where((self.lon >= box[0]) & (self.lon <= box[1]))[0]; iy = np.where((self.lat >= box[2]) & (self.lat <= box[3]))[0]
        self.blon, self.blat = self.lon[ix], self.lat[iy]; crop = lambda a: a[..., ix[0]:ix[-1] + 1, iy[0]:iy[-1] + 1]
        zs_n = jnp.asarray(self.zs)
        klay = np.array([int(np.argmin(abs(self.sig - x))) for x in (0.85, 0.70, 0.50, 0.30, 0.20)])
        wdl = np.where((self.sig >= 0.2) & (self.sig <= 0.85), np.asarray(self.dsig), 0.0); wdl = jnp.asarray(wdl / wdl.sum(), jnp.float32)
        def post(state, cr):
            u, v = spherical_harmonic.vor_div_to_uv_nodal(hor, state.vorticity, state.divergence); u, v = u / self.MPS, v / self.MPS
            T = (hor.to_nodal(state.temperature_variation) + self.ref_t[:, None, None]) / self.K
            ps = jnp.exp(hor.to_nodal(state.log_surface_pressure))[0] / self.PA
            phi = self.geopot(T, state.tracers['specific_humidity'], ps, zs_n) if self.hyb else primitive_equations.get_geopotential_on_sigma(T * (1 + 0.608 * state.tracers['specific_humidity']) * self.K, nodal_orography=zs_n[None] * self.M, sigma=self.coords.vertical,   # virtual temperature: moist air is lighter (~50 m at 500 hPa in the tropics)
                                                                gravity_acceleration=self.ps.gravity_acceleration, ideal_gas_constant=self.ps.ideal_gas_constant) / (self.M ** 2 / self.SEC ** 2)
            mslp = ps * jnp.exp(G * zs_n / (RD * (T[-1] + 0.0065 * zs_n / 2)))
            vo = hor.to_nodal(state.vorticity) * self.SEC
            return dict(mslp=crop(mslp), vo850=crop(vo[k850]), vo700=crop(vo[k700]), z850=crop(phi[k850] / G), z700=crop(phi[k700] / G),
                        ul=crop(u[-1]), vl=crop(v[-1]), u850=crop(u[k850]), v850=crop(v[k850]), rain=crop(cr['rain']), sst=crop(cr['sst']),
                        udlm=crop((u * wdl[:, None, None]).sum(0)), vdlm=crop((v * wdl[:, None, None]).sum(0)),   # 28 Nov: deep-layer (sigma 0.2-0.85) mass-weighted mean wind
                        **({'ulay': crop(u[klay]), 'vlay': crop(v[klay])} if self.S.get('lay_out', 0) else {}))   # 29 Nov (Tracks steering depth): winds at sigma 0.85/0.70/0.50/0.30/0.20, output only
        inner = int(round(every_h * 3600 / self.dt_s)); outer = int(hours // every_h)
        def one(c, _):
            st, cr = c; self._carry = cr; st2 = self.step(st); cr2 = self.surface(st2, cr); st2, cr2 = self.cloud_apply(st2, cr2); return (st2, cr2), None
        def block(c, _):
            c, _ = jax.lax.scan(one, c, None, length=inner); return c, post(*c)
        key = ('run', hours, every_h, tuple(box))
        if key not in self._jit: self._jit[key] = (jax.jit(lambda s, c: jax.lax.scan(block, (s, c), None, length=outer)), jax.jit(post))
        f, fpost = self._jit[key]
        carry = dict(carry, doy0=jnp.float32(self.doy0), utc0=jnp.float32(self.utc0))
        (sN, cN), traj = f(state, carry); first = fpost(state, carry)
        return {k: np.concatenate([np.asarray(first[k])[None], np.asarray(v)], 0) for k, v in traj.items()}
    def run_wx(self, state, carry, hours, every_h=24):
        """General-weather output for verification against ERA5 (whole globe, on the model grid [lon, lat]):
        z500 (m), t850 (K), mslp (Pa), rain total since start (mm), t2 (K, lowest level brought down to 2 m with 6.5 K/km),
        u850/v850 and u200/v200 (m/s), every every_h hours from 0."""
        hor = self.coords.horizontal; zs_n = jnp.asarray(self.zs)
        def to_p(F, lp, P):                                                                        # linear in log pressure; below ground -> lowest level
            lt = jnp.log(P); idx = jnp.sum(lp < lt, axis=0); k1 = jnp.clip(idx, 1, F.shape[0] - 1); k0 = k1 - 1
            g = lambda X, k: jnp.take_along_axis(X, k[None], 0)[0]
            w = jnp.clip((lt - g(lp, k0)) / (g(lp, k1) - g(lp, k0)), 0.0, 1.0); return g(F, k0) + w * (g(F, k1) - g(F, k0))
        def t_below(T, lp, P, v):                                                                  # below ground: ECMWF/ERA5 style, 6.5 K/km from the lowest level
            return jnp.where(jnp.log(P) > lp[-1], T[-1] * (P / jnp.exp(lp[-1])) ** (RD * 0.0065 / G), v)
        def post(state, cr):
            u, v = spherical_harmonic.vor_div_to_uv_nodal(hor, state.vorticity, state.divergence); u, v = u / self.MPS, v / self.MPS
            T = (hor.to_nodal(state.temperature_variation) + self.ref_t[:, None, None]) / self.K
            ps = jnp.exp(hor.to_nodal(state.log_surface_pressure))[0] / self.PA
            phi = self.geopot(T, state.tracers['specific_humidity'], ps, zs_n) if self.hyb else primitive_equations.get_geopotential_on_sigma(T * (1 + 0.608 * state.tracers['specific_humidity']) * self.K, nodal_orography=zs_n[None] * self.M, sigma=self.coords.vertical,   # virtual temperature: moist air is lighter (~50 m at 500 hPa in the tropics)
                                                                gravity_acceleration=self.ps.gravity_acceleration, ideal_gas_constant=self.ps.ideal_gas_constant) / (self.M ** 2 / self.SEC ** 2)
            lp = jnp.log(self.pres(ps)[0])
            s_low = (self.pres(ps)[0][-1] / ps) if self.hyb else float(self.sig[-1])            # D3: lowest level's p / ps
            # mean sea-level pressure the ECMWF way (IFS documentation): T* at the surface from the lowest level, warm and
            # cold limits so high warm plateaus (Tibet) do not give absurd values.
            a0 = 0.0065 * RD / G; Tst = T[-1] * (1 + a0 * (1.0 / s_low - 1)); T0 = Tst + 0.0065 * zs_n
            alpha = jnp.where((T0 > 290.5) & (Tst <= 290.5), RD * (290.5 - Tst) / jnp.maximum(G * zs_n, 1.0), 0.0065 * RD / G)
            alpha = jnp.where((T0 > 290.5) & (Tst > 290.5), 0.0, alpha); Tst = jnp.where((T0 > 290.5) & (Tst > 290.5), 0.5 * (290.5 + Tst), Tst)
            Tst = jnp.where(Tst < 255.0, 0.5 * (255.0 + Tst), Tst); x = G * zs_n / (RD * Tst)
            mslp = jnp.where(zs_n > 1.0, ps * jnp.exp(x * (1 - alpha * x / 2 + (alpha * x) ** 2 / 3)), ps)
            z1 = RD * T[-1] / G * jnp.log(1.0 / s_low)                                # height of the lowest level above ground
            # 2-m temperature from the surface-layer (log) profile between the skin and the lowest level, as forecast centres do
            land = self.land; Tsk = jnp.where((~land) & (cr['sst'] > 0), cr['sst'], cr['tl']); z0 = jnp.where(land, 0.1, 2e-4)
            th1 = T[-1] + G / CP * z1; f = jnp.log(2.0 / z0) / jnp.log(jnp.maximum(z1, 3.0) / z0)
            t2 = Tsk + f * (th1 - Tsk) - G / CP * 2.0
            t850 = t_below(T, lp, 85000.0, to_p(T, lp, 85000.0))
            ex = dict(evap=cr['evap']) if 'evap' in cr else {}
            if 'ondp' in cr: ex.update(ondp=cr['ondp'])
            if 'onsh' in cr: ex.update(onsh=cr['onsh'])
            if 'shq85' in cr: ex.update(shq85=cr['shq85'], shmb=cr['shmb'])
            if 'acc_sw' in cr: ex.update(acc_sw=cr['acc_sw'], acc_lw=cr['acc_lw'], acc_sh=cr['acc_sh'], acc_lh=cr['acc_lh'])
            if 'tx' in cr: ex.update(tx=cr['tx'], ty=cr['ty'], fsta=cr['fsta'], staba=cr['staba'], txn=cr['txn'], zmo=cr['zmo'], wsta=cr['wsta'])
            return dict(**ex, z500=to_p(phi, lp, 50000.0) / G, t850=t850, mslp=mslp, rain=cr['rain'], t2=t2, t2_old=T[-1] + 0.0065 * (z1 - 2.0),
                        u850=to_p(u, lp, 85000.0), v850=to_p(v, lp, 85000.0), u200=to_p(u, lp, 20000.0), v200=to_p(v, lp, 20000.0),
                        **(self._map_extras(state, T, u, v, ps, lp, phi, to_p) if self.S.get('map_out') else {}),
                        **({'sst': cr['sst']} if (self.S.get('map_out') or self.S.get('sst_out')) else {}))   # stage 2 (6 Dec): SST for the cold-wake test; sst_out (7 Dec, S2-2): SST only, output, no physics
        inner = int(round(every_h * 3600 / self.dt_s)); outer = int(hours // every_h)
        def one(c, _):
            st, cr = c; self._carry = cr; st2 = self.step(st); cr2 = self.surface(st2, cr); st2, cr2 = self.cloud_apply(st2, cr2); return (st2, cr2), None
        def block(c, _):
            c, _ = jax.lax.scan(one, c, None, length=inner); return c, post(*c)
        key = ('wx', hours, every_h)
        if key not in self._jit: self._jit[key] = (jax.jit(lambda s, c: jax.lax.scan(block, (s, c), None, length=outer)), jax.jit(post))
        f, fpost = self._jit[key]
        carry = dict(carry, doy0=jnp.float32(self.doy0), utc0=jnp.float32(self.utc0))
        (sN, cN), traj = f(state, carry); first = fpost(state, carry)
        return {k: np.concatenate([np.asarray(first[k])[None], np.asarray(v)], 0) for k, v in traj.items()}
    def _map_extras(self, state, T, u, v, ps, lp, phi, to_p):
        """extra fields for the forecast maps (setting map_out=True): humidity, column water, 10 m wind, 850/700 heights."""
        q = state.tracers['specific_humidity']; rh = q / qsat(T, jnp.exp(lp))
        tcw = ((q * self.pres(ps)[1]).sum(0) / G) if self.hyb else ((q * jnp.asarray(self.dsig)[:, None, None]).sum(0) * ps / G)
        return dict(rh850=to_p(rh, lp, 85000.0), rh700=to_p(rh, lp, 70000.0), rh500=to_p(rh, lp, 50000.0), tcw=tcw,
                    u10=u[-1] * 0.85, v10=v[-1] * 0.85, z850=to_p(phi, lp, 85000.0) / G, t500=to_p(T, lp, 50000.0),
                    u500=to_p(u, lp, 50000.0), v500=to_p(v, lp, 50000.0),
                    **({f'snd_{n}{P}': to_p(X, lp, P * 100.0) for P in SND_LEVS for n, X in (('t', T), ('q', q), ('u', u), ('v', v))} | {'snd_ps': ps}
                       if self.S.get('map_snd') else {}))
    # ------------------------------------------------------------------------------------------------ storm tracker (GFDL style)
    def track(self, out, la0, lo0, every_h=6, keep_h=0):
        subgrid = subgrid_peak
        """centre from up to five fixes near the expected position (last position + 0.75 x last motion): minimum MSLP, maximum
        850 and 700 hPa vorticity, minimum 850 and 700 hPa height; each a weighted centroid within 150 km of its extremum.
        Fixes further than 225 km from their mean are dropped; the rest are averaged. Stops when fewer than 2 fixes agree or
        the vortex is too weak for 12 h. Also: min MSLP (hPa), max lowest-level wind within 300 km (kt, x0.85 for 10 m)."""
        LO, LA = np.meshgrid(self.blon, self.blat, indexing='ij'); sgn = 1 if la0 >= 0 else -1
        dist = lambda a, b: np.hypot(LA - a, ((LO - b + 180) % 360 - 180) * math.cos(math.radians(a))) * 111.2
        res = []; la, lo = la0, lo0; vel = (0.0, 0.0); weak = 0
        for i in range(out['mslp'].shape[0]):
            g = (la + 0.75 * vel[0], lo + 0.75 * vel[1]); d = dist(*g); fixes = []; fxk = {}
            for key, s_ in (('mslp', -1), ('vo850', sgn), ('vo700', sgn), ('z850', -1), ('z700', -1)):
                F = ndi.uniform_filter(np.asarray(out[key][i], float), 3) * s_
                m = np.where(d <= (330 if i else 250), F, -np.inf); j = np.unravel_index(np.argmax(m), m.shape)
                if np.isfinite(m[j]): fixes.append(subgrid(F, j, LA, LO)); fxk[key] = (round(float(fixes[-1][0]), 2), round(float(fixes[-1][1]), 2))
            if not fixes: break
            fa = np.array(fixes); mla, mlo = np.median(fa, 0)                                    # median first: one stray fix cannot drag the mean
            keep = [f for f in fixes if math.hypot(f[0] - mla, (f[1] - mlo) * math.cos(math.radians(mla))) * 111.2 <= 225]
            if not keep: keep = [min(fixes, key=lambda f: math.hypot(f[0] - g[0], (f[1] - g[1]) * math.cos(math.radians(g[0]))))]
            nl, no = np.array(keep).mean(0)
            if i:
                vel = (nl - la, ((no - lo + 180) % 360) - 180); sp = math.hypot(*vel)
                if sp > 3.0: nl, no = la + vel[0] * 3.0 / sp, lo + vel[1] * 3.0 / sp; vel = (vel[0] * 3.0 / sp, vel[1] * 3.0 / sp)   # no jumps over 3 deg in 6 h
            la, lo = float(nl), float(no % 360); dd = dist(la, lo)
            wmax = float(np.hypot(out['ul'][i], out['vl'][i])[dd <= 300].max()) * 0.85 / 0.5144 if (dd <= 300).any() else 0.0
            pmin = float(np.asarray(out['mslp'][i])[dd <= 200].min()) / 100 if (dd <= 200).any() else None
            vo = float(np.asarray(out['vo850'][i])[dd <= 150].mean()) * sgn * 1e5 if (dd <= 150).any() else 0.0
            weak = weak + 1 if vo < 1.0 else 0
            res.append((i * every_h, round(la, 2), round(lo, 2), round(wmax, 1), None if pmin is None else round(pmin, 1), round(vo, 1), len(keep), fxk))                                       # 29 Nov: per-fix positions kept (Tracks 5-why)
            if weak >= 4 and i * every_h >= keep_h: break                                         # vortex gone for 24 h (after keep_h: a seedling may be weak at first)
        return res

# ---------------------------------------------------------------------------------------------------- tracker helper
def subgrid_peak(F, j, LA, LO):
    """position of a field maximum to a fraction of a grid cell: least-squares quadratic surface over the 3x3 cells around
    the highest grid point; its vertex if it is a true maximum within one cell, else the grid point. (A centroid pulls the
    centre toward the grid point; on a 140-km grid that alone gave ~60 km error at the start.)"""
    i0, k0 = j; ni, nk = F.shape
    if not (0 < i0 < ni - 1 and 0 < k0 < nk - 1): return float(LA[j]), float(LO[j])
    cl = math.cos(math.radians(LA[j])); sub = F[i0 - 1:i0 + 2, k0 - 1:k0 + 2]
    x = (((LO[i0 - 1:i0 + 2, k0 - 1:k0 + 2] - LO[j] + 180) % 360) - 180) * cl; y = LA[i0 - 1:i0 + 2, k0 - 1:k0 + 2] - LA[j]   # degrees
    A = np.stack([np.ones(9), x.ravel(), y.ravel(), x.ravel() ** 2, x.ravel() * y.ravel(), y.ravel() ** 2], 1)
    try: c = np.linalg.lstsq(A, sub.ravel(), rcond=None)[0]
    except Exception: return float(LA[j]), float(LO[j])
    H = np.array([[2 * c[3], c[4]], [c[4], 2 * c[5]]])
    if np.linalg.det(H) <= 0 or H[0, 0] >= 0: return float(LA[j]), float(LO[j])
    vx, vy = np.linalg.solve(H, -c[1:3]); dx = abs(LO[i0 + 1, k0] - LO[j]) * cl or 1.0; dy = abs(LA[i0, k0 + 1] - LA[j]) or 1.0
    if abs(vx) > dx or abs(vy) > dy: return float(LA[j]), float(LO[j])
    return float(LA[j] + vy), float(LO[j] + vx / cl)
# ---------------------------------------------------------------------------------------------------- ensemble helpers
def integrate(M, state, carry, hours):
    """run without saving output; returns the final (state, carry)."""
    n = int(round(hours * 3600 / M.dt_s)); key = ('int', n)
    def one(c, _):
        st, cr = c; M._carry = cr; st2 = M.step(st); cr2 = M.surface(st2, cr); return M.cloud_apply(st2, cr2), None
    if key not in M._jit: M._jit[key] = jax.jit(lambda s, c: jax.lax.scan(one, (s, c), None, length=n)[0])
    return M._jit[key](state, dict(carry, doy0=jnp.float32(M.doy0), utc0=jnp.float32(M.utc0)))
def iau_init(M, st_pre, cr_pre, st_t0, window_h=6.0, pieces=6):
    """Incremental Analysis Update start (Bloom et al. 1996, MWR 124, 6-h window as used operationally), 24 Nov - the slow
    convective start: (1) run from ERA5(t0 - window) freely to t0 -> background; (2) increment = ERA5(t0) - background for
    vorticity, divergence, temperature, log ps and q; (3) rerun from ERA5(t0 - window) adding increment/pieces at the start of
    each of `pieces` equal sub-windows. Returns (state, carry) at t0: ERA5's large scale with the model's own convection already
    running. Accumulators (rain, evap, stress) are reset so verification starts at t0. M must be built for t0 - window."""
    flds = ('vorticity', 'divergence', 'temperature_variation', 'log_surface_pressure')
    bg, cb = st_pre, cr_pre
    for _ in range(pieces): bg, cb = integrate(M, bg, cb, window_h / pieces)          # same compiled piece as below (memory)
    inc = {f: getattr(st_t0, f) - getattr(bg, f) for f in flds}
    inc_q = {k: st_t0.tracers[k] - bg.tracers[k] for k in st_t0.tracers}
    s, c = st_pre, cr_pre
    for _ in range(pieces):
        s = dataclasses.replace(s, **{f: getattr(s, f) + inc[f] / pieces for f in flds},
                                tracers={k: jnp.maximum(s.tracers[k] + inc_q[k] / pieces, 0.0) for k in s.tracers})
        s, c = integrate(M, s, c, window_h / pieces)
    for k in ('rain', 'evap', 'tx', 'ty', 'txn', 'fsta', 'staba', 'zmo', 'wsta', 'ondp', 'onsh', 'shq85', 'shmb'):
        if k in c: c = dict(c, **{k: jnp.zeros_like(c[k])})
    return s, c
def bred_vectors(M, state, carry, n=6, hours=12.0, seed=0, amp=1.0):
    """bred vectors (NCEP-style): small random seeds are grown by the model itself for `hours`; what grows is the part of
    today's uncertainty that matters (troughs, the storm's surroundings). Each is scaled so its 850-hPa-ish wind
    difference is `amp` m/s rms over the tropics and subtropics (40S-40N)."""
    hor = M.coords.horizontal; rs = np.random.default_rng(seed)
    ctl, _ = integrate(M, state, carry, hours); k = int(np.argmin(abs(M.sig - 0.85)))
    band = jnp.asarray(np.abs(M.LA) <= 40)
    def wind_rms(d):
        u, v = spherical_harmonic.vor_div_to_uv_nodal(hor, d.vorticity, d.divergence)
        return jnp.sqrt(((u[k] / M.MPS) ** 2 + (v[k] / M.MPS) ** 2)[band].mean())
    out = []
    for j in range(n):
        noise = rs.standard_normal(np.asarray(state.vorticity).shape).astype(np.float32)
        L = np.arange(noise.shape[-1])[None, None, :]; noise = noise * (L < 40) * (L > 3)
        seedp = state.replace(vorticity=state.vorticity + 0.02 * jnp.std(state.vorticity) * noise)
        pj, _ = integrate(M, seedp, carry, hours)
        d = jax.tree_util.tree_map(lambda a, b: a - b, pj, ctl)
        out.append(jax.tree_util.tree_map(lambda x: x * (amp / jnp.maximum(wind_rms(d), 1e-6)), d))
    return out
def add_perturbation(state, bvs, coefs):
    pert = state
    for c, b in zip(coefs, bvs): pert = jax.tree_util.tree_map(lambda a, x: a + c * x, pert, b)
    q = pert.tracers['specific_humidity']; return pert.replace(tracers=dict(pert.tracers, specific_humidity=jnp.maximum(q, 0.0)))

def track_from_peak(M, out, box=(5.0, 22.0, 78.0, 99.0), every_h=6, t_from=24, t_to=144):
    """The Bay system at its strongest: the highest smoothed 850-hPa vorticity over the Bay sea (box) between t_from and
    t_to h; then followed backward to the start and forward to the end with the same tracker. Useful before a
    depression has formed, when today's seedlings are weak and several compete."""
    from cyc import on_land
    LO, LA = np.meshgrid(M.blon, M.blat, indexing='ij'); inb = (LA >= box[0]) & (LA <= box[1]) & (LO >= box[2]) & (LO <= box[3])
    sea = inb & ~np.vectorize(lambda a, b: on_land(b, a))(LA, LO)
    best = None
    for i in range(int(t_from // every_h), min(out['vo850'].shape[0], int(t_to // every_h) + 1)):
        F = ndi.uniform_filter(np.asarray(out['vo850'][i], float), 3); m = np.where(sea, F, -np.inf); j = np.unravel_index(np.argmax(m), m.shape)
        if best is None or m[j] > best[0]: best = (m[j], i, float(LA[j]), float(LO[j]))
    if best is None: return []
    _, ip, la, lo = best
    fwd = M.track({k: v[ip:] for k, v in out.items()}, la, lo, every_h, keep_h=10 ** 6)
    bwd = M.track({k: v[:ip + 1][::-1] for k, v in out.items()}, la, lo, every_h, keep_h=10 ** 6)
    trk = [((ip - t[0] // every_h) * every_h,) + tuple(t[1:]) for t in bwd[1:]][::-1] + [((ip + t[0] // every_h) * every_h,) + tuple(t[1:]) for t in fwd]
    return trk

# ---------------------------------------------------------------------------------------------------- every system, mergers
def track_all(M, out, box=(0.0, 25.0, 50.0, 100.0), every_h=6, vo_min=3.5, link_km=450.0, merge_km=800.0, min_len=3):
    """All low-level vortices in the Bay of Bengal and Arabian Sea (box: lat0, lat1, lon0, lon1), not just one.
    Each output time: centres = local maxima of smoothed 850-hPa vorticity >= vo_min (1e-5/s) over sea or near the coast,
    at least 500 km apart. Centres are linked into tracks (nearest within link_km of the expected position). When a
    track ends within merge_km of another live track, it is recorded as merged into it (the survivor). Returns tracks
    [{id, basin, pts: [(h, lat, lon, vo, pmin_hPa, wmax_kt)], merged_into, merged_at}] longest-lived first, and the
    dominant one (lowest pressure reached)."""
    LO, LA = np.meshgrid(M.blon, M.blat, indexing='ij'); inb = (LA >= box[0]) & (LA <= box[1]) & (LO >= box[2]) & (LO <= box[3])
    km = lambda a, b, c, d: math.hypot(a - c, ((b - d + 180) % 360 - 180) * math.cos(math.radians((a + c) / 2))) * 111.2
    tracks = []; live = []
    for i in range(out['vo850'].shape[0]):
        sgn = np.where(LA >= 0, 1.0, -1.0); F = ndi.uniform_filter(np.asarray(out['vo850'][i], float) * sgn * 1e5, 3)
        pk = (F == ndi.maximum_filter(F, size=5)) & (F >= vo_min) & inb
        cand = sorted([(F[j], float(LA[j]), float(LO[j])) for j in zip(*np.where(pk))], reverse=True); cent = []
        for c in cand:
            if all(km(c[1], c[2], x[1], x[2]) >= 500 for x in cent): cent.append(c)
        P = np.asarray(out['mslp'][i]) / 100; W = np.hypot(out['ul'][i], out['vl'][i]) * 0.85 / 0.5144
        def info(la, lo):
            d = np.hypot(LA - la, ((LO - lo + 180) % 360 - 180) * math.cos(math.radians(la))) * 111.2
            return float(P[d <= 200].min()), float(W[d <= 300].max())
        used = set(); nxt = []
        for tr in sorted(live, key=lambda t: -t['pts'][-1][3]):                                   # strongest tracks pick first
            h, la, lo = tr['pts'][-1][:3]
            if len(tr['pts']) > 1: la, lo = la + 0.75 * (la - tr['pts'][-2][1]), lo + 0.75 * (lo - tr['pts'][-2][2])
            best = min(((km(la, lo, c[1], c[2]), n) for n, c in enumerate(cent) if n not in used), default=None)
            if best and best[0] <= link_km:
                c = cent[best[1]]; used.add(best[1]); tr['pts'].append((i * every_h, round(c[1], 2), round(c[2], 2), round(c[0], 1)) + tuple(round(x, 1) for x in info(c[1], c[2]))); nxt.append(tr)
            else: tr['end'] = i * every_h
        for n, c in enumerate(cent):
            if n not in used:
                tr = dict(id=len(tracks), basin='Arabian Sea' if c[2] < 77.5 else 'Bay of Bengal', pts=[(i * every_h, round(c[1], 2), round(c[2], 2), round(c[0], 1)) + tuple(round(x, 1) for x in info(c[1], c[2]))])
                tracks.append(tr); nxt.append(tr)
        for tr in live:                                                                           # ended next to a survivor: merged
            if 'end' in tr and 'merged_into' not in tr:
                h, la, lo = tr['pts'][-1][:3]
                near = [(km(la, lo, o['pts'][-1][1], o['pts'][-1][2]), o['id']) for o in nxt]
                if near and min(near)[0] <= merge_km: tr['merged_into'] = min(near)[1]; tr['merged_at'] = i * every_h
        live = nxt
    tracks = [t for t in tracks if len(t['pts']) >= min_len]
    for t in tracks: t.pop('end', None); t['pmin'] = min(p[4] for p in t['pts'])
    dom = min(tracks, key=lambda t: t['pmin'])['id'] if tracks else None
    return dict(tracks=sorted(tracks, key=lambda t: -len(t['pts'])), dominant=dom)
