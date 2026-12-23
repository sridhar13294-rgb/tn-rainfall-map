"""Cloud source following the air (option cld_src, 23 Dec; docs/agents/cloudsrc.md). IFS Cy47r3 Part IV ch. 7: eq. 7.24 (dqs/dt from vertical
motion + diabatic terms), 7.26-7.30 (condensation), 7.35-7.38 (evaporation), 7.22-7.23 (convective detrainment), 7.47-7.50 + 7.64 (autoconversion
with collection, ice). Replaces the fixed-cell dT/dt source of cld_prog. Arrays [L, X, Y], top first."""
import jax, jax.numpy as jnp
G, RD, RV, CP, LV = 9.80616, 287.04, 461.5, 1004.6, 2.5e6


def qs_mix(T, p):
    ew = 611.21 * jnp.exp(17.502 * (T - 273.16) / (T - 32.19)); ei = 611.21 * jnp.exp(22.587 * (T - 273.16) / (T + 0.7)); a = alpha(T)
    e = a * ew + (1.0 - a) * ei; return 0.622 * e / jnp.maximum(p - 0.378 * e, 1.0)


def alpha(T): return jnp.clip((T - 250.16) / 23.0, 0.0, 1.0) ** 2


def rates(T, p):
    """qs, (dqs/dp) along the moist adiabat with the same qs(T, p), dqs/dT, 1 + L/cp dqs/dT"""
    q = qs_mix(T, p); dT = (qs_mix(T + 0.05, p) - qs_mix(T - 0.05, p)) / 0.1; dp = (qs_mix(T, p * 1.001) - qs_mix(T, p * 0.999)) / (0.002 * p)
    g = 1.0 + LV / CP * dT; gma = (RD * T * (1 + 0.608 * q) / (CP * p) - LV / CP * dp) / g          # dT/dp: cp dT = alpha dp - L dqs
    return q, dp + dT * gma, dT, g


def source(T, q, p, ps, mass, sig, land, dt, a0r, q0r, om, M, diab, cond, on_sh, det=None):
    """T, q after the other processes (incl. the saturation adjustment cond, kg/kg/s, whose heat and vapour are already in them).
    Returns new cover, new cloud water, extra net condensation (kg/kg/s, NOT including cond), autoconversion (kg/kg/s), diagnostics."""
    qs, dma, dqT, g = rates(T, p); dqs = dma * (om + G * M) + dqT * diab / g
    rh = jnp.clip(q / qs, 0.0, 1.0); rhcr = jnp.minimum(jnp.where(sig > 0.8, 0.8 + 0.2 * ((jnp.minimum(sig, 1.0) - 0.8) / 0.2) ** 2, 0.8), 0.999)
    qsat_cell = cond > 0
    a0 = jnp.where(qsat_cell, a0r, jnp.minimum(a0r, rh)); ev0 = q0r * (1.0 - jnp.where(a0r > 1e-6, a0 / jnp.maximum(a0r, 1e-6), 1.0)) / dt
    sub = jnp.maximum(qs - q, 1e-7); down = jnp.maximum(-dqs, 0.0)
    da = jnp.where(rh > rhcr, jnp.minimum(dt * (1.0 - a0) ** 2 / (2.0 * sub) * down, 1.0 - a0), 0.0)
    cnd = jnp.minimum((a0 + 0.5 * da) * down, 0.5 * jnp.maximum(q, 0.0) / dt); a1 = jnp.where(qsat_cell, 1.0, a0 + da)
    extra = jnp.maximum(cnd - cond, 0.0)                                                          # the adjustment already condensed the rest
    ev1 = a0 * jnp.maximum(dqs, 0.0); ev2 = 0.333 * a1 * (1.0 - a1) * jnp.where(on_sh[None] > 0, 1e-4, 1e-5) * sub
    x = jnp.maximum(extra - ev0 - ev1 - ev2, -(q0r / dt + cond)); ql = jnp.maximum(q0r + dt * (cond + x), 0.0)
    a2 = jnp.clip(a1 * jnp.clip(1.0 - dt * ev2 / jnp.maximum(ql, 1e-9), 0.0, 1.0), 0.0, 1.0)
    if det is not None:
        ql = ql + dt * det['Lw'] / mass; a2 = jnp.clip(a2 + dt * det['D'] / mass, 0.0, 1.0)
    al = alpha(T); qc0 = jnp.where(land, 5.5e-4, 2.5e-4)
    ki = 1e-3 * jnp.exp(0.03 * (T - 273.15))
    def lay(c, z):
        P, aP = c; ql_, a_, al_, ki_, m_ = z; aP = jnp.maximum(aP, a_); F1 = 1.0 + 100.0 * jnp.sqrt(jnp.maximum(P, 0.0) / jnp.maximum(aP, 0.1))
        qi = ql_ / jnp.maximum(a_, 1e-2); kl = 1.67e-4 * F1 * (1.0 - jnp.exp(-(al_ * qi * F1 / qc0) ** 2)); kc = ki_ * (1.0 - jnp.exp(-((1.0 - al_) * qi / 2e-5) ** 2))
        out = ql_ * (al_ * (1.0 - jnp.exp(-kl * dt)) + (1.0 - al_) * (1.0 - jnp.exp(-kc * dt))) / dt
        return (P + out * m_, aP), out
    z = jnp.zeros_like(ps); _, aut = jax.lax.scan(lay, (z, z), (ql, a2, al, ki, mass))
    ql = jnp.maximum(ql - dt * aut, 0.0)
    return a2, ql, x, aut, dict(cnd=cnd, dqs=dqs, da=da, ev=ev0 + ev1 + ev2)


def ifs_detrain(Cv):
    """detrained air and condensate (kg m-2 s-1 per layer) of ifs_phys / ifs_phys2 from their returned mass flux: what enters a cloud layer
    from below minus what leaves through its top (cloud base: Mb enters), as D_rel inside the schemes."""
    M = Cv['M']; g_ = Cv['dbg']; lu = g_['lprof'] if 'lprof' in g_ else jnp.where(g_['incl'], g_['lu'], jnp.nan); inc = ~jnp.isnan(lu); L = M.shape[0]; ii = jnp.arange(L)[:, None, None]
    kcb = jnp.max(jnp.where(inc, ii, -1), axis=0)
    Min = jnp.where(ii == kcb[None], Cv['Mb'][None], jnp.concatenate([M[1:], M[-1:]], 0)); D = jnp.where(inc, jnp.maximum(Min - M, 0.0), 0.0)
    return dict(D=D, Lw=D * jnp.where(inc, lu, 0.0), Mtop=M)
