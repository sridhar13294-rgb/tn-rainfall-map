"""bl_ifs (23 Dec 2026, docs/agents/ifs3.md): IFS Cy50r1 Part IV sec. 3.3 boundary layer for unstable surfaces, option bl_ifs 1 (default off).
Read from the page images of the PDF. K-profile (3.45), or over water under convective cloud with Bowen ratio < 0.25 the two-part form
K = kappa u* Phi0^-1 z [(1 - z/z_cb)^2 + (1 - z/z_i)^4] (3.46), Phi0 (3.47); z_i, z_cb from the surface parcel of 6.18-6.20 with 3 x entrainment
in cloud, z_i = highest level with w > 0 and Ri < 50; top entrainment (3.50) with K_M = K_H; dry mass flux for heat and water below z_cb
(3.42-3.43); above z_i the local closure (3.55-3.58): l = 150 m unstable, 30 m stable.
Not included (stated): stratocumulus top mixing (3.41, 3.48-3.49)."""
import jax, jax.numpy as jnp
import ifs_phys2 as I2
KARM = 0.4; G, CP, LV, RD = I2.G, I2.CP, I2.LV, I2.RD


def unstable(T, q, u, v, p, zc, zh, th, thv, ps, H, E, ust, rho, mass, dt):
    """[L, X, Y], index 0 = top. Returns Kh, Km at the interior interfaces, dth, dq of the mass flux, z_i, z_cb, cloudy flag."""
    L = T.shape[0]; ii = jnp.arange(L)[:, None, None]; one = jnp.ones_like(T)
    qs = I2.qsat(T, p); h = CP * T + G * zc + LV * q; us = jnp.maximum(ust, 0.1); Bv = H / (rho * CP) + 0.61 * T[-1] * E / rho; B = G / thv[-1] * Bv
    ws = jnp.maximum(1.2 * jnp.cbrt(us ** 3 + 1.5 * KARM * zc[-1] * jnp.maximum(B, 0.0)), 0.1)                                   # (6.20)
    dT = jnp.clip(1.5 * H / (rho * CP * ws), 0.2, 1.0); dq = jnp.clip(1.5 * E / (rho * ws), 1e-4, 5e-4)                    # (6.19)

    def up(c, x):
        hu, qt, K, on, cb, zp, Tup, k0 = c; Te, qe, he, pe, ze, tve = x; src = k0
        dz = jnp.where(src, 0.0, jnp.maximum(ze - zp, 0.0)); eps = (0.8 / jnp.maximum(ze, 10.0) + 3e-4) * jnp.where(cb, 3.0, 1.0); ent = eps * dz
        hu1 = jnp.where(src, he + CP * dT + LV * dq, (hu + ent * he) / (1 + ent)); qt1 = jnp.where(src, qe + dq, (qt + ent * qe) / (1 + ent))
        Tu, qv, l = I2.t_from_h(hu1, ze, pe, qt1, jnp.where(src, Te, Tup)); b = (Tu * (1 + 0.608 * qv - l) - tve) / tve              # water weight in (6.65)
        K1 = jnp.where(src, 0.5 * ws ** 2, (K + dz * G * b / 3.0) / (1 + 2.0 * 1.949 * ent)); on1 = jnp.where(src, True, on & (K1 > 0))
        return (jnp.where(on1, hu1, hu), jnp.where(on1, qt1, qt), K1, on1, jnp.where(on1, cb | (l > 0), cb), jnp.where(on1, ze, zp), jnp.where(on1, Tu, Tup), jnp.zeros_like(src)), (on1, hu1, qt1, (l > 0) & on1)
    z0 = jnp.zeros_like(ps); f0 = jnp.zeros(ps.shape, bool)
    _, (on, hu, qt, sat) = jax.lax.scan(up, (z0, z0, z0, f0, f0, z0, z0 + 290.0, ~f0), tuple((a * one)[::-1] for a in (T, q, h, p, zc, T * (1 + 0.608 * q))))
    on, hu, qt, sat = on[::-1], hu[::-1], qt[::-1], sat[::-1]
    dzc = jnp.maximum(zc[:-1] - zc[1:], 1.0); S = jnp.sqrt((u[:-1] - u[1:]) ** 2 + (v[:-1] - v[1:]) ** 2 + 1e-6) / dzc
    Ri = G * (thv[:-1] - thv[1:]) / (0.5 * (thv[:-1] + thv[1:]) * dzc) / S ** 2
    ok = on & jnp.concatenate([Ri < 50.0, jnp.ones_like(on[-1:])], 0)
    zi = jnp.maximum(jnp.max(jnp.where(ok, zc, 0.0), 0), zc[-1] * 1.5); cb = sat.any(0)
    kcb = jnp.max(jnp.where(sat, ii, -1), 0); zcb = jnp.where(cb, jnp.take_along_axis(zc, jnp.maximum(kcb, 0)[None], 0)[0], zi); zcb = jnp.minimum(zcb, zi)
    oL = -KARM * B / us ** 3; pH = jnp.cbrt(1 - 39 * zh * oL); pM = jnp.cbrt(1 - 15 * zh * oL)                                    # (3.47): 1 / Phi0
    f = lambda z_: jnp.clip(1 - zh / z_[None], 0.0, 1.0); two = cb & (H < 0.25 * LV * E)
    prof = jnp.where(two[None], f(zcb) ** 2 + f(zi) ** 4, f(zi) ** 2); K0 = KARM * us * zh * prof                              # (3.46) / (3.45)
    lam = jnp.where(Ri > 0, 30.0, 150.0); l2 = 1 / (1 / (KARM * zh) + 1 / lam) ** 2; rp = jnp.maximum(Ri, 0.0); rn = jnp.minimum(Ri, 0.0)
    fM = jnp.where(Ri > 0, 1 / (1 + 10 * rp / jnp.sqrt(1 + rp)), jnp.sqrt(1 - 16 * rn)); fH = jnp.where(Ri > 0, 1 / (1 + 10 * rp * jnp.sqrt(1 + rp)), (1 - 16 * rn) ** 0.75)   # (3.58); (3.56) with (3.21)
    inn = zh < zi[None]; Kh = jnp.where(inn, K0 * pH, l2 * S * fH); Km = jnp.where(inn, K0 * pM, l2 * S * fM)
    kt = jnp.sum(~inn, 0) - 1; top = (jnp.arange(L - 1)[:, None, None] == kt[None]) & (Bv > 0)[None]                          # first interface at / above z_i
    Ke = 0.2 * jnp.maximum(Bv, 0.0)[None] * dzc / jnp.maximum(thv[:-1] - thv[1:], 0.1); Kh = jnp.where(top, jnp.maximum(Ke, Kh), Kh); Km = jnp.where(top, jnp.maximum(Ke, Km), Km)   # (3.50)
    r = jnp.clip(zc[-1] / zcb, 0.0, 0.99); wfc = jnp.cbrt(jnp.maximum(B, 0.0) * zi)
    M = 0.1 * rho * 1.2 * jnp.cbrt(us ** 3 + 1.5 * KARM * wfc ** 3 * r) * jnp.sqrt(1 - r) * (zh / zc[-1]) * f(zcb) ** 2             # (3.42-3.43)
    M = jnp.where((zh < zcb[None]) & on[1:] & (Bv > 0)[None], M, 0.0); M = jnp.minimum(M, 0.5 * jnp.minimum(mass[:-1], mass[1:]) / dt)
    thu = (hu - G * zc - LV * qt) / CP * th / T                                                                                    # unsaturated plume below z_cb
    dv_ = lambda F: (jnp.concatenate([F, jnp.zeros_like(F[:1])], 0) - jnp.concatenate([jnp.zeros_like(F[:1]), F], 0)) / mass
    return Kh, Km, dv_(M * (thu[1:] - th[1:])), dv_(M * (qt[1:] - q[1:])), zi, zcb, two
