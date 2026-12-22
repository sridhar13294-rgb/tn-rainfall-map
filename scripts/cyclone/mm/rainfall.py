"""Prognostic grid-scale rain and snow: fall, evaporation, melting (scale audit #6 part 2; option rain_prog, default 0). jax.
Per physics step, top -> bottom, implicit upstream in space (IFS Cy47r3 Part IV 7.2.5(j), 7.3: hydrometeor sedimentation follows an
implicit upstream approach, level by level from the top; stable for any V dt/dz, positive, conserving by construction):
  W = (W_old + dt (source + F_in) +- melt - dt evap) / (1 + dt V rho/m),   F_out = W V rho/m,   W = m q  (kg m-2)
Rain speed: mass-weighted v(D) = 386.8 D^0.67 (rho0/rho)^0.4, rho0 1 kg m-3, over N(D) = 0.22 L^2.2 exp(-L D) with spherical drops
(Cy47r3 Tables 7.1-7.3, eqs. 7.14-7.21) -> closed form V = 386.8 (rho0/rho)^0.4 G(4.67)/G(4) L^-0.67, L^1.8 = 0.22 pi rho_w / (rho q).
Snow speed 1 m/s (Cy47r3 7.2.5(j)). Melting (eqs. 7.80-7.81): a (cp/Lf)(Tw - T0)/tau, tau = 7200 s / (1 + 0.5 (Tw - T0)).
Evaporation: the same Kessler rate, precipitation fraction and humidity threshold as evapifs.fall_ifs, driven by the flux leaving the
layer. Simplifications (stated): fixed precipitation fraction; no accretion/riming; no freezing of rain; precipitation weight is not in
the air mass; heat LV as in the rest of the model unless lf = 1 (then freezing at the source, -Lf at melting)."""
import math, jax, jax.numpy as jnp
import evapifs
RD, RHOW, T0, LF, CP = 287.04, 1000.0, 273.15, 3.337e5, 1004.6
BE = 0.67 / 1.8
CR = 386.8 * math.gamma(4.67) / math.gamma(4.0)


def v_rain(rq, rho):
    """rq = rho x rain mixing ratio (kg m-3) -> m/s; 0 for no rain."""
    x = jnp.maximum(rq, 1e-12)
    return CR * (1.0 / rho) ** 0.4 * (x / (0.22 * math.pi * RHOW)) ** (0.67 / 1.8) * (rq > 1e-12)


def ice_share(T):
    return 1.0 - jnp.clip((T - 250.16) / 23.0, 0.0, 1.0) ** 2


def step(qr, qs_, src, T, q, qsat, p, ps, mass, sig, a, dt, nsub=2, lf=0.0, v_r=None, v_s=1.0, vscale=1.0):
    """qr, qs_ rain / snow (kg/kg), src grid-scale precipitation formed (kg m-2 s-1 per layer), all [L, X, Y] top first.
    Returns qr', qs', evaporation (kg m-2 s-1 per layer), fusion heating (K/s; 0 if lf = 0), surface rain, surface snow (kg m-2 s-1)."""
    rho = p / (RD * T * (1 + 0.608 * q)); fi = ice_share(T); srs = src * fi; srr = src - srs; h = dt / nsub
    rh_bl = jnp.where(sig > 0.7, 0.8 + 0.2 * (sig - 0.7) / 0.3, 0.8); rls = jnp.minimum(jnp.minimum(0.7 + 0.3 * a / (1.0 - a), rh_bl), 0.9)
    dls = jnp.maximum(rls * qsat - q, 0.0); pr = jnp.sqrt(p / ps[None])
    Tw = T - jnp.maximum(qsat - q, 0.0) * (1329.31 + 0.0074615 * (p - 0.85e5) - 40.637 * (T - 275.0)); dTw = jnp.maximum(Tw - T0, 0.0)
    rm = a * CP / LF * dTw * (1 + 0.5 * dTw) / 7200.0 * mass                                      # kg m-2 s-1
    if lf: rm = jnp.minimum(rm, jnp.maximum(T - T0, 0.0) * CP / LF * mass / dt)                   # cannot cool the layer below 0 C
    g = rho / mass                                                                                # 1/dz
    def lay(c, x):
        Fr, Fs = c; Wr, Ws, sr, ss, m, g_, rho_, d_, pr_, rm_ = x
        Ar = Wr + h * (sr + Fr); As = Ws + h * (ss + Fs); me = jnp.minimum(As, h * rm_); Ar = Ar + me; As = As - me
        if v_r is None:
            # solve w (1 + h V(w) / dz) = Ar, V = B w^BE, by Newton (monotone, convex: converges from the right in a few steps)
            K = h * vscale * g_ * v_rain(g_, rho_); w = Ar
            for _ in range(5): wb = jnp.maximum(w, 1e-20) ** BE; w = jnp.maximum(w - (w + K * w * wb - Ar) / (1 + K * (1 + BE) * wb), 0.0)
            V = v_rain(w * g_, rho_)
        else: V = v_r
        kr = V * vscale * g_; ks = v_s * vscale * g_
        Pr = Ar * kr / (1 + h * kr); Ps = As * ks / (1 + h * ks); P = Pr + Ps
        e = jnp.minimum(a * evapifs.A1 * d_ * (pr_ / evapifs.A2 * P / a) ** evapifs.A3 * m, d_ * m / dt)
        er = e * Pr / jnp.maximum(P, 1e-30); er = jnp.minimum(er, Ar / h); es = jnp.minimum(e * Ps / jnp.maximum(P, 1e-30), As / h)
        Ar = jnp.maximum(Ar - h * er, 0.0); As = jnp.maximum(As - h * es, 0.0); Wr = Ar / (1 + h * kr); Ws = As / (1 + h * ks)
        return (Wr * kr, Ws * ks), (Wr, Ws, er + es, me)
    Wr, Ws = qr * mass, qs_ * mass; z = jnp.zeros_like(ps); ev = jnp.zeros_like(qr); ml = jnp.zeros_like(qr); PR = z; PS = z
    for _ in range(int(nsub)):
        (Fr, Fs), (Wr, Ws, e, me) = jax.lax.scan(lay, (z, z), (Wr, Ws, srr, srs, mass, g, rho, dls, pr, rm))
        ev = ev + e / nsub; ml = ml + me / dt; PR = PR + Fr / nsub; PS = PS + Fs / nsub
    dTf = LF / CP * (srs - ml) / mass if lf else jnp.zeros_like(qr)
    return Wr / mass, Ws / mass, ev, dTf, PR, PS
