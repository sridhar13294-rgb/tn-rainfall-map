"""SN-1c (24 Dec): hold the LARGEST scales of the 9 km wind to the driving model (spectral nudging), storm area left out.
U and V only, cosine modes of total wavelength >= wl km, only above 850 hPa (full from 700 hPa). The modes are fitted by weighted
least squares to (driver - model) with weight 0 within r0 km of either model's storm and 1 beyond r1 km, small ridge; the round
swirl about each centre is fitted at the same time and not applied. Default off (R5_SNUDGE)."""
import math, numpy as np, jax, jax.numpy as jnp


def modes(n, dx_km, wl):
    m = np.arange(0, int(2 * n * dx_km / wl) + 1); return np.cos(np.pi * (np.arange(n)[:, None] + .5) * m[None] / n), m / (2 * n * dx_km)


@jax.jit
def _apply(U, V, BU, BV, Q, S, W, P, aw):
    """joint fit of (dU, dV) = large modes (Q, separately for U and V) + round swirl about the storm centres (S = [2, N, K]); only the modes are applied"""
    n = U.shape[-1]; Du, Dv = (BU - U).reshape(-1, n).astype(jnp.float32), (BV - V).reshape(-1, n).astype(jnp.float32); w = W[:, None]; M = Q.shape[1]
    b = jnp.concatenate([Q.T @ (w * Du), Q.T @ (w * Dv), S[0].T @ (w * Du) + S[1].T @ (w * Dv)]); c = P @ b
    f = lambda F, k: F + (aw * (Q @ c[k * M:(k + 1) * M])).reshape(F.shape).astype(F.dtype); return f(U, 0), f(V, 1)


class Nudge:
    def __init__(s, nx, ny, dx_km, p_mid, tau_h, dtp, wl=1000.0, r0=450.0, r1=650.0, ridge=0.003, nb=6):
        """p_mid [nz] reference mid-level pressure (Pa)"""
        X, kx = modes(nx, dx_km, wl); Y, ky = modes(ny, dx_km, wl); ix, iy = np.where(np.hypot(kx[:, None], ky[None]) <= 1.0 / wl)
        s.Q = np.stack([(X[:, i, None] * Y[None, :, j]).ravel() for i, j in zip(ix, iy)], 1); s.Qj = jnp.asarray(s.Q, jnp.float32); s.sh = (nx, ny)
        s.r0, s.r1, s.ridge, s.nb = r0, r1, ridge, nb; s.a = 1.0 - np.exp(-dtp / (tau_h * 3600.0))
        s.aw = jnp.asarray(s.a * np.clip((85000.0 - np.asarray(p_mid, float)) / 15000.0, 0.0, 1.0), jnp.float32); s.set(None, None, [])
    def set(s, lat, lon, cen):
        """storm centres [(lat, lon), ...] to leave out"""
        N = s.sh[0] * s.sh[1]; w = np.ones(s.sh); K = 2 * s.nb; S = np.zeros((2, N, K))                      # always room for two storms: one compiled shape
        for c, (a, o) in enumerate(cen[:2]):
            x = (lon - o) * math.cos(math.radians(a)) * 111.2; y = (lat - a) * 111.2; r = np.maximum(np.hypot(x, y), 1.0); w = w * np.clip((r - s.r0) / (s.r1 - s.r0), 0.0, 1.0)
            for k in range(s.nb):
                t = np.clip(1.0 - np.abs(r - 300.0 - 200.0 * k) / 200.0, 0.0, 1.0); t = np.where(r > 300.0 + 200.0 * k, 1.0, t) if k == s.nb - 1 else t
                S[0, :, c * s.nb + k] = (-y / r * t).ravel(); S[1, :, c * s.nb + k] = (x / r * t).ravel()
        w = w.ravel(); Q = s.Q; M = Q.shape[1]; A = np.zeros((2 * M + K,) * 2); q = Q.T @ (w[:, None] * Q); A[:M, :M] = A[M:2 * M, M:2 * M] = q
        for k in (0, 1): A[k * M:(k + 1) * M, 2 * M:] = Q.T @ (w[:, None] * S[k])
        A[2 * M:, :2 * M] = A[:2 * M, 2 * M:].T; A[2 * M:, 2 * M:] = sum(S[k].T @ (w[:, None] * S[k]) for k in (0, 1))
        g = np.full(len(A), s.ridge * np.diag(q).mean()); g[0] = g[M] = 0.0; g[2 * M:] = 1e-5 * np.diag(q).mean()                      # ridge on all modes but the two means
        if w.mean() < 0.15:                                                      # too little of the box left to see the large scales: no correction this hour
            s.W, s.S, s.P, s.cen = jnp.zeros(N, jnp.float32), jnp.asarray(S, jnp.float32), jnp.zeros(A.shape, jnp.float32), list(cen); return
        s.W, s.S, s.P, s.cen = jnp.asarray(w, jnp.float32), jnp.asarray(S, jnp.float32), jnp.asarray(np.linalg.inv(A + np.diag(g)), jnp.float32), list(cen)
    def __call__(s, U, V, BU, BV):
        return _apply(U, V, BU, BV, s.Qj, s.S, s.W, s.P, s.aw)


def ring_centre(u, v, lat, lon, seed, R=160.0):
    """point within R km of the seed with the largest mean tangential wind over 75-300 km (steps 0.25 then 0.08 deg); None if the ring leaves the box"""
    best = (0.0, None, None); a0, a1, o0, o1 = lat.min() + .8, lat.max() - .8, lon.min() + .8, lon.max() - .8
    for st, h in ((.25, 7), (.08, 3)):
        b = seed if st == .25 else best[1:]
        if b[0] is None: return None
        for i in range(-h, h + 1):
            for j in range(-h, h + 1):
                a, o = b[0] + i * st, b[1] + j * st; c = math.cos(math.radians(a))
                if math.hypot(a - seed[0], (o - seed[1]) * c) * 111.2 > R or not (a0 < a < a1 and o0 < o < o1): continue
                X = (lon - o) * c; Y = lat - a; r = np.hypot(X, Y); m = (r > .674) & (r <= 2.7); q = float(((v[m] * X[m] - u[m] * Y[m]) / r[m]).mean())
                if q > best[0]: best = (q, a, o)
    return best[1:] if best[1] is not None else None
