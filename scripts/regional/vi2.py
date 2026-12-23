"""VI-2 (registered 22 Dec): 9 km storm start that KEEPS the analysed storm. relocate() works on the analysis columns
(global_cols layout, [.., X(lon), Y(lat)]): cuts the storm out as a perturbation (all levels), moves it to the IBTrACS point.
core() then builds the inner-core wind deficit on the 9 km grid (Holland minus the storm's azimuthal mean, within 150-200 km)
with its gradient-balanced mass field. VI-1 (vi1.py) deleted the whole storm and put back a small shallow one."""
import math, numpy as np
from scipy import ndimage as ndi
import vi1
RD, G = vi1.RD, vi1.G
R1, R2, RC1, RC2 = 300.0, 450.0, 150.0, 200.0


def vt_mean(C, LA, LO, la, lo, k, r0=75.0, r1=300.0):
    x = (LO - lo) * math.cos(math.radians(la)); y = LA - la; r = np.maximum(np.hypot(x, y), 1e-6); d = r * 111.2
    m = (d > r0) & (d <= r1); return float(((C['v'][k] * x - C['u'][k] * y) / r)[..., m].mean())


def centre(C, lat0, lon0, rmax=300.0):
    LA, LO = np.meshgrid(C['lat'], C['lon']); pc = 0.5 * (C['pb'][1:] + C['pb'][:-1])
    ic = np.argmin(vi1.dist_km(LA, LO, lat0, lon0)); pm = pc.reshape(pc.shape[0], -1)[:, ic]
    k = np.where((pm >= 7e4) & (pm <= 9e4))[0]; best = (-1e9, lat0, lon0)
    for step, R, base in ((0.5, rmax, None), (0.1, 60.0, 1)):
        a0, o0 = (lat0, lon0) if base is None else best[1:]
        n = int(R / 111.2 / step) + 1
        for i in range(-n, n + 1):
            for j in range(-n, n + 1):
                a, o = a0 + i * step, o0 + j * step
                if vi1.dist_km(np.array(a), np.array(o), lat0, lon0) > rmax: continue
                q = vt_mean(C, LA, LO, a, o, k)
                if q > best[0]: best = (q, a, o)
    return best


def relocate(C, lat0, lon0, off=(0.0, 0.0), cen=None):
    """-> new columns dict with the storm moved to (lat0, lon0) + off (deg), info. off = second pass that puts the pressure low on the point"""
    C = dict(C); vt, la, lo = centre(C, lat0, lon0) if cen is None else (float('nan'),) + tuple(cen)
    LA, LO = np.meshgrid(C['lat'], C['lon']); d = vi1.dist_km(LA, LO, la, lo)
    t = np.clip((R2 - d) / (R2 - R1), 0.0, 1.0)
    dx, dy = C['lon'][1] - C['lon'][0], C['lat'][1] - C['lat'][0]; sx, sy = (lon0 + off[1] - lo) / dx, (lat0 + off[0] - la) / dy
    I, J = np.meshgrid(np.arange(LA.shape[0]), np.arange(LA.shape[1]), indexing='ij'); at = np.array([I - sx, J - sy])
    t2 = ndi.map_coordinates(t, at, order=1, mode='constant')
    def mv(F, clip=False):
        F = np.asarray(F, float); P = t * (F - vi1.fill(F, d, R2)); P2 = np.stack([P]) if P.ndim == 2 else P
        Q = np.stack([ndi.map_coordinates(p, at, order=1, mode='constant') for p in P2]).reshape(P.shape)
        if not clip: return F - P + Q
        S = np.stack([ndi.map_coordinates(p, at, order=1, mode='nearest') for p in F])      # humidity: no new maxima
        return np.clip(F - P + Q, 0.0, np.where(t2 > 0, np.maximum(S, F), F - P + Q))
    Tl = np.asarray(C['T'][-1], float); red = np.exp(G * C['zs'] / (RD * Tl)); ps = mv(C['ps'] * red) / red
    for k in ('T', 'u', 'v'): C[k] = mv(C[k])
    C['q'] = mv(C['q'], True); C['ps'] = ps
    C['pb'] = np.asarray(C['Ak'])[:, None, None] + np.asarray(C['Bk'])[:, None, None] * ps[None]
    return C, dict(lat_a=la, lon_a=lo, vt_a=vt, shift_km=float(vi1.dist_km(np.array(la), np.array(lo), lat0, lon0)))


def core(LAT, LON, H, pc, lat0, lon0, vmax_ms, rmw_km, B=1.5):
    """inner-core deficit on the 9 km points from the relocated analysis H (u, v, .. [L, nx, ny]); pc layer pressures"""
    LAT, LON = np.asarray(LAT), np.asarray(LON); d = vi1.dist_km(LAT, LON, lat0, lon0); f0 = 2 * vi1.OM * math.sin(math.radians(lat0))
    x = (LON - lon0) * math.cos(math.radians(lat0)); y = LAT - lat0; r = np.maximum(np.hypot(x, y), 1e-6)
    ring = (d > 300) & (d < 600); ue = float(np.hypot(H['u'][-1][ring].mean(), H['v'][-1][ring].mean()))
    vm = max(vmax_ms - ue, 0.6 * vmax_ms); rr = np.linspace(0.0, RC2, 1001); e = np.arange(0.0, RC2 + 13.0, 12.0); rc = 0.5 * (e[1:] + e[:-1])
    L = pc.shape[0]; dV = np.zeros((L, rr.size)); dphi = np.zeros_like(dV); pk = np.array([pc[k][d <= RC2].mean() for k in range(L)])
    tap = np.clip((RC2 - rr) / (RC2 - RC1), 0.0, 1.0); r_m = np.maximum(rr * 1e3, 1.0)
    for k in range(L):
        w = float(vi1.wlev(pk[k]))
        if w <= 0: continue
        vt = (H['v'][k] * x - H['u'][k] * y) / r
        old = np.interp(rr, np.r_[0.0, rc], np.r_[0.0, [vt[(d >= a) & (d < b)].mean() for a, b in zip(e[:-1], e[1:])]])
        dV[k] = np.maximum(w * vi1.holland(rr, vm, rmw_km, B) - np.maximum(old, 0.0), 0.0) * tap
        o = np.maximum(old, 0.0); g = ((o + dV[k]) ** 2 - o ** 2) / r_m + f0 * dV[k]
        seg = 0.5 * (g[1:] + g[:-1]) * np.diff(rr) * 1e3; dphi[k] = -np.r_[np.cumsum(seg[::-1])[::-1], 0.0]
    return dict(d=d, rr=rr, dV=dV, dphi=dphi, pk=pk, lat0=lat0, lon0=lon0, ue=ue, vm=vm, LAT=LAT, LON=LON)


def edge_w(cx, la, lo, e0=54.0, e1=135.0):
    """1 inside, 0 within e0 km of the area's edge (the relaxation zone, 5 cells + 1): there the start must equal the boundary data"""
    if cx.get('box') is None: return 1.0
    x0, x1, y0, y1 = cx['box']; c = np.cos(np.radians(la))
    e = np.minimum(np.minimum(lo - x0, x1 - lo) * c, np.minimum(la - y0, y1 - la)) * 111.2
    return np.clip((e - e0) / (e1 - e0), 0.0, 1.0)


def core_mass(cx, T, q, ps, pc):
    d = cx['d']; phi = np.stack([np.interp(d, cx['rr'], p, right=0.0) for p in cx['dphi']]) * edge_w(cx, cx['LAT'], cx['LON'])
    dT = -np.gradient(phi, axis=0) / np.gradient(np.log(np.maximum(pc, 1.0)), axis=0) / RD
    return T + dT, ps * np.exp(phi[-1] / (RD * T[-1] * (1 + 0.608 * q[-1])))


def core_wind(cx, val, la, lo, pf, comp):
    """val, pf [nz, N] at the faces; adds the deficit wind (linear in ln p between the analysis levels)"""
    nx, ny = la.shape; d = vi1.dist_km(la, lo, cx['lat0'], cx['lon0']).ravel(); out = np.array(val, float); I = np.where(d < cx['rr'][-1])[0]
    lk = np.log(cx['pk']); prof = np.stack([np.interp(d[I], cx['rr'], p) for p in cx['dV']])
    xk = (lo.ravel()[I] - cx['lon0']) * math.cos(math.radians(cx['lat0'])); yk = la.ravel()[I] - cx['lat0']; r = np.maximum(np.hypot(xk, yk), 1e-6)
    un = -yk / r if comp == 'u' else xk / r
    if cx.get('box') is not None: un = un * edge_w(cx, la.ravel()[I], lo.ravel()[I])
    for m, i in enumerate(I): out[:, i] += un[m] * np.interp(np.log(pf[:, i]), lk, prof[:, m])
    return out


def low_offset(H, LAT, LON, lat0, lon0, R=150.0):
    """(dlat, dlon) that moves the sea-level pressure low (depth-weighted centroid of the deepest part) onto the point; capped at 40 km"""
    LAT, LON = np.asarray(LAT), np.asarray(LON); m = vi1.dist_km(LAT, LON, lat0, lon0) <= R
    p = (H['ps'] * np.exp(G * H['zs'] / (RD * H['T'][-1])))[m]; w = np.maximum(np.percentile(p, 5) - p, 0.0) + 1e-9 * (p == p.min())
    o = np.array([lat0 - (LAT[m] * w).sum() / w.sum(), lon0 - (LON[m] * w).sum() / w.sum()]); k = np.hypot(*o) * 111.2
    return tuple(o * min(1.0, 40.0 / max(k, 1e-6)))


class LbcMove:
    """R5_VI_LBC (22-23 Dec, docs/agents/bc.md part 2): the boundary columns carry the same storm move as the VI-2 start.
    path = the global run's own storm centre, hourly (ring-wind centre followed from the start), linear between; the storm is
    moved by the start's offset (target - global centre at t = 0), constant to t1 h and faded to zero at t2 h. Applied only
    while the storm part can touch the relaxation zone; otherwise the columns pass through untouched."""
    def __init__(self, cols, dt_s, nsave, lat0, lon0, off, box, t1=48.0, t2=96.0, reach=100.0):
        self.dt, self.t1, self.t2, self.box, self.reach = dt_s, t1, t2, box, reach
        step = max(1, int(round(3600.0 / dt_s))); self.h, self.p = [], []; la, lo = lat0, lon0; R = 300.0   # first centre: the same search as relocate()
        for n in range(0, nsave, step):
            t = n * dt_s / 3600.0
            if t > t2: break
            C = cols(n)
            if not (C['lat'][0] + 3 < la < C['lat'][-1] - 3 and C['lon'][0] + 3 < lo < C['lon'][-1] - 3): break   # storm leaves the saved box
            _, la, lo = centre(C, la, lo, R); R = 80.0; self.h.append(t); self.p.append((la, lo))
        P = np.array(self.p); self.d = (lat0 + off[0] - P[0, 0], lon0 + off[1] - P[0, 1])
        if len(P) >= 5: P[2:-2] = np.mean([P[i:len(P) - 4 + i] for i in range(5)], 0)      # 5 h mean: centre search is on 0.1 deg steps
        self.p = P

    def __call__(self, C, n):
        t = n * self.dt / 3600.0; w = float(np.clip((self.t2 - t) / (self.t2 - self.t1), 0.0, 1.0))
        if w <= 0 or t > self.h[-1]: return C
        la, lo = (float(np.interp(t, self.h, self.p[:, i])) for i in (0, 1)); a, o = la + w * self.d[0], lo + w * self.d[1]
        x0, x1, y0, y1 = self.box; c = 111.2 * math.cos(math.radians(la))
        e = min(min(la, a) - y0, y1 - max(la, a)) * 111.2, min(min(lo, o) - x0, x1 - max(lo, o)) * c
        if min(e) > R2 + self.reach: return C
        return relocate(C, a, o, cen=(la, lo))[0]
