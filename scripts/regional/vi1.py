"""VI-1 (design 20 Dec, scale_audit #18): 9 km vortex initialisation for MEGAM-R.

The 9 km start is the global T170 state, whose storm is the T170 bogus (radius of max wind >= 100-150 km, low-level
vorticity ~1e-4 s-1). VI-1 replaces it, on the 9 km horizontal grid, by a balanced Holland vortex at the IBTrACS
position and intensity with a 9 km-sized radius of maximum wind:
  1. remove the analysis vortex: inside R_fill the fields are replaced by a smooth fill from the ring outside
     (same method as mm2.bogus 'fill', on the regional grid);
  2. tangential wind V(r, p) = w(p) V_H(r), V_H Holland (1980) with Vmax and RMW, w = 1 below 850 hPa, linear to 0 at 300 hPa;
  3. gradient balance on each global level: d phi'/dr = V^2/r + f V, phi' = 0 at R_out;
  4. hydrostatic warm core T' = -(1/Rd) d phi'/d ln p; surface pressure ps' from the lowest-level phi' (hypsometric);
  5. winds at the C-grid faces get the same analytic V (cyclonic), after the old vortex is filled out of them.
Everything beyond R_fill is unchanged (to rounding). Used through r5_link.to_regional(..., vortex=dict(...)).
"""
import math, numpy as np
from scipy import ndimage as ndi

RD, G = 287.04, 9.80616
OM = 7.292e-5


def dist_km(LAT, LON, lat0, lon0):
    return np.hypot(LAT - lat0, (LON - lon0) * math.cos(math.radians(lat0))) * 111.2


def holland(r_km, vmax, rmw, B=1.5):
    x = (rmw / np.maximum(r_km, 1e-3)) ** B
    return vmax * np.sqrt(x * np.exp(1.0 - x))


def wlev(p_pa):
    """vertical weight of the vortex wind: 1 below 850 hPa, 0 above 300 hPa, linear in p between."""
    return np.clip((p_pa - 30000.0) / (85000.0 - 30000.0), 0.0, 1.0)


def fill(F, d, R_km, ring_km=150.0, iters=120):
    """F [..., nx, ny]: values inside d <= R replaced by a smooth fill from the ring R..R+ring (per leading index)."""
    F = np.array(F, float, copy=True); m = d <= R_km; ring = (d > R_km) & (d <= R_km + ring_km)
    lead = F.shape[:-2]
    for idx in np.ndindex(*lead) if lead else [()]:
        f = F[idx]; f[m] = f[ring].mean()
        for _ in range(iters):
            f[m] = ndi.uniform_filter(f, 7, mode='nearest')[m]
        F[idx] = f
    return F


def make(LAT, LON, lat0, lon0, vmax_ms, rmw_km, R_fill=400.0, R_out=600.0, B=1.5):
    d = dist_km(LAT, LON, lat0, lon0)
    f0 = 2 * OM * math.sin(math.radians(lat0))
    rr = np.linspace(0.0, R_out, 3001); Vr = holland(rr, vmax_ms, rmw_km, B)
    taper = np.clip((R_out - rr) / (R_out - R_fill), 0.0, 1.0) if R_out > R_fill else np.ones_like(rr)   # V -> 0 at R_out
    Vr = Vr * np.where(rr <= R_fill, 1.0, taper)
    return dict(d=d, f0=f0, rr=rr, Vr=Vr, lat0=lat0, lon0=lon0, R_fill=R_fill, R_out=R_out, vmax=vmax_ms, rmw=rmw_km)


def phi_profile(vx, w):
    """phi'(r) for wind V = w Vr: integrate (V^2/r + f V) dr from R_out (phi' = 0) inward. Returns phi'(rr) [m2 s-2]."""
    rr, Vr = vx['rr'], vx['Vr'] * w; r_m = np.maximum(rr * 1000.0, 1.0)
    g = Vr ** 2 / r_m + vx['f0'] * Vr
    dr = np.diff(rr) * 1000.0; seg = 0.5 * (g[1:] + g[:-1]) * dr
    cum_from_out = np.concatenate([np.cumsum(seg[::-1])[::-1], [0.0]])
    return -cum_from_out                                                  # negative inside (low pressure)


def apply_mass(vx, T, q, ps, pc, zs):
    """T, q [L, nx, ny] on global levels (top first), ps [nx, ny], pc [L, nx, ny] layer pressures (Pa).
    Returns new T, q, ps with the analysis vortex filled out and the Holland vortex's warm core / low added."""
    d = vx['d']
    T = fill(T, d, vx['R_fill']); q = fill(q, d, vx['R_fill'])
    # fill SEA-LEVEL pressure, not ps (ps carries the terrain: filling it moves hill imprints onto the sea - mm2.bogus 21 Nov fix)
    Tl = T[-1]; red = np.exp(G * zs / (RD * Tl)); ps0 = fill(ps * red, d, vx['R_fill']) / red
    pcf = fill(pc, d, vx['R_fill'])
    L = T.shape[0]; inside = d <= vx['R_out']
    phi = np.zeros_like(T)
    for k in range(L):
        wk = wlev(pcf[k][inside].mean())
        if wk <= 0: continue
        prof = phi_profile(vx, wk)
        phi[k][inside] = np.interp(d[inside], vx['rr'], prof)
    lnp = np.log(np.maximum(pcf, 1.0))
    dT = -np.gradient(phi, axis=0) / np.gradient(lnp, axis=0) / RD
    Tv_low = T[-1] * (1 + 0.608 * q[-1])
    ps_new = ps0 * np.exp(phi[-1] / (RD * Tv_low))
    return T + dT, q, ps_new, dict(phi=phi, dT=dT)


def face_wind(vx, val, la, lo, pf, comp):
    """val [nz, N] regional face wind (already vertically interpolated), la/lo [nx, ny] face positions, pf [nz, N]
    face full pressure. Fills the old vortex out and adds the Holland wind component comp ('u' or 'v')."""
    nx, ny = la.shape; nz = val.shape[0]
    d = dist_km(la, lo, vx['lat0'], vx['lon0'])
    V3 = val.reshape(nz, nx, ny)
    V3 = fill(V3, d, vx['R_fill'])
    sgn = 1.0 if vx['lat0'] >= 0 else -1.0
    Vd = np.interp(d, vx['rr'], vx['Vr'], right=0.0)
    xk = (lo - vx['lon0']) * math.cos(math.radians(vx['lat0'])) * 111.2; yk = (la - vx['lat0']) * 111.2
    rk = np.maximum(np.hypot(xk, yk), 1e-3)
    unit = (-yk / rk) if comp == 'u' else (xk / rk)
    w = wlev(pf.reshape(nz, nx, ny))
    return (V3 + sgn * w * (Vd * unit)[None]).reshape(nz, nx * ny)
