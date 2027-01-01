"""IFS Cy50r1 convection v2 (22 Dec 2026; phys_ifs = 2). ifs_phys.py (v1) is unchanged; this copy corrects the deviations found by the line-by-line
review against IFS Documentation Cy50r1 Part IV ch. 6 (docs/agents/ifs2.md lists them, and what is still missing). Changes, tagged [v2-x]:
 a PCAPE counted the condensate load twice (6.22)          b closure uses the NET mass flux, updraught + downdraught (6.23-6.24)
 c QCV with the PCAPE' double-count correction (6.29-6.32), advection in PCAPE_bl (6.33) and in the shallow sub-cloud budget (6.35)
 d deep test parcel starts with w = 1 m/s at its departure level (6.4), not at cloud base
 e mixed-phase saturation (6.43 text; ch. 7) and fusion heat = what really freezes (v1 froze only new condensate but let all of it fall as snow)
 f snow melts by relaxation of the wet-bulb excess (6.53-6.55); rain in sub-freezing air freezes (6.6.6)
 g downdraught starts at the highest level below the MSE minimum where the mixture IS negatively buoyant (6.3.2)
 i deep updraught ends where dT/dz > -3 K/km above 300 hPa (6.3.1)
 h momentum from the same plume, lambda = 0, implicit, CFL 1, u_pert, friction heat (6.57-6.60, 6.10)
Arrays [L, X, Y], index 0 = model top. Water, energy (incl. fusion and friction heat) and momentum conserved per column."""
import jax, jax.numpy as jnp

G, RD, RV, CP, LV, LF = 9.80616, 287.04, 461.5, 1004.6, 2.5e6, 3.34e5
T0, TICE, TBF = 273.16, 235.16, 268.16
EPS_UP, DELTA_DEEP = 1.75e-3, 0.75e-4            # (6.7), (6.8)
TEST_LOAD = True                                  # 14 Nov diagnostic only (overrides ke_load for the test parcel when False)
TAUM = 11800.0                                    # (6.54)
BCD, F1G = 1.949, 3.0                             # (1 + beta Cd), f (1 + gamma)   (6.10)
C00, LCRIT = 1.4e-3, 5e-4                         # (6.44)
EPS_DD = 2e-4                                     # (6.15)
A1, A2, A3 = 5.44e-4, 5.09e-3, 0.5777             # Kessler (6.52)


def qsat(T, p):
    es = 611.2 * jnp.exp(17.67 * (T - 273.15) / (T - 29.65)); return 0.622 * es / jnp.maximum(p - 0.378 * es, 1.0)


def es_mix(T, tice):                              # ch. 7, Buck (1981): alpha e_w + (1 - alpha) e_i, alpha = ((T - tice) / (T0 - tice))^2
    ew = 611.21 * jnp.exp(17.502 * (T - T0) / (T - 32.19)); ei = 611.21 * jnp.exp(22.587 * (T - T0) / (T + 0.7))
    a = jnp.clip((T - tice) / (T0 - tice), 0.0, 1.0) ** 2; return a * ew + (1.0 - a) * ei


def qsat_env(T, p):                               # environment (Tice 250.16 K, ch. 7)
    es = es_mix(T, 250.16); return 0.622 * es / jnp.maximum(p - 0.378 * es, 1.0)


def qsat_up(T, p):                                # deep updraught (Tice 235.16 K, 6.43)
    es = es_mix(T, TICE); return 0.622 * es / jnp.maximum(p - 0.378 * es, 1.0)


def t_from_h(h, z, p, qt, T_guess, mix=None):
    """Temperature and vapour of a parcel with moist static energy h and total water qt at (z, p): dry if unsaturated, else saturation
    adjustment (Newton, 4 iterations). Returns T, qv, l (condensate)."""
    Td = jnp.clip((h - G * z - LV * qt) / CP, 120.0, 400.0)
    Tu = jnp.clip(T_guess, 150.0, 350.0)
    qsat = globals()['qsat'] if mix is None else (lambda T_, p_: jnp.where(mix, qsat_up(T_, p_), globals()['qsat'](T_, p_)))   # [v2-e] mix: deep updraught
    for _ in range(5):
        qs_ = qsat(Tu, p); f_ = CP * Tu + G * z + LV * qs_ - h; df = CP + LV * qs_ * 17.67 * 243.5 / (Tu - 29.65) ** 2
        Tu = jnp.clip(Tu - f_ / df, 150.0, 350.0)
    sat = qt > qsat(Td, p)
    T = jnp.where(sat, Tu, Td); qv = jnp.where(sat, jnp.minimum(qsat(Tu, p), qt), qt)
    return T, qv, jnp.maximum(qt - qv, 0.0)


def alpha_liq(T):                                 # (6.43): liquid share of condensate
    return jnp.where(T >= T0, 1.0, jnp.where(T <= TICE, 0.0, ((T - TICE) / (T0 - TICE)) ** 2))


def plume(env, k0, h0, qt0, K0, mode, qs_ref, land, frac_keep=1.0, f_eps=1.0, micro=False, deep=True, ke_load=True):
    """One bulk ascent from layer k0 upward (scan bottom -> top). mode 0: shallow test parcel eps = 0.8/z + 3e-4 (6.18);
    mode 1: deep test parcel eps = 0.4 x 1.75e-3 f_scale (6.4); mode 2: full updraught eps = 1.75e-3 f_eps (1.3 - RH) f_scale (6.7)
    with detrainment (6.8 deep / 6.9 shallow) and organised detrainment from the decrease of K (6.12). Kinetic energy (6.10).
    frac_keep: share of new condensate kept (test deep parcel 0.5). micro: Sundqvist precipitation (6.44-6.46).
    Returns per layer: act, h_u, qt_u (after precipitation), T_u, l_u, b, K, eta (relative mass flux through the TOP of the layer),
    prc (precipitation produced per unit cloud-base mass flux, kg/kg), li (ice content kg/kg), ent (entrained share), sat flag."""
    T, q, qs, p, z, h, rh, Tv = env
    L = T.shape[0]; ii = jnp.arange(L)
    xs = tuple(a[::-1] for a in (T, q, qs, p, z, h, rh, Tv)) + (ii[::-1],
         jnp.concatenate([(T[:-1] - T[1:]) / jnp.maximum(z[:-1] - z[1:], 1.0), jnp.full_like(T[:1], -0.01)], 0)[::-1])   # environment dT/dz from the layer below
    zb = jnp.zeros_like(h0)

    def step(c, x):
        hu, qtu, lu, K, eta, alive, started, zp, Tup, cb, bp, lip = c
        Te, qe, qse, pe, ze, he, rhe, Tve, k, lap = x
        src = k == k0; above = started & alive
        dz = jnp.where(src, 0.0, jnp.maximum(ze - zp, 0.0))
        fsc = jnp.clip(qse / jnp.maximum(qs_ref, 1e-7), 1e-3, 1.0) ** 3
        if mode == 0: eps = 0.8 / jnp.maximum(ze, 10.0) + 3e-4
        elif mode == 1: eps = 0.4 * EPS_UP * fsc
        else: eps = EPS_UP * f_eps * jnp.maximum(1.3 - rhe, 0.0) * fsc * (bp > 0)               # (6.3.1) entrainment only where the updraught is buoyant
        if mode == 2: dlt = jnp.where(deep, DELTA_DEEP * jnp.maximum(1.6 - rhe, 0.0), eps * jnp.maximum(1.6 - rhe, 0.0))
        else: dlt = 0.0
        # mass-weighted mixing over the layer (entrainment ~ eps dz of the flux)
        ent = eps * dz
        hu1 = jnp.where(src, h0, (hu + ent * he) / (1.0 + ent)); qt1 = jnp.where(src, qt0, (qtu + lu * 0.0 + ent * qe) / (1.0 + ent))
        mx = deep if micro else None
        Tu, qv, lnew_tot = t_from_h(hu1, ze, pe, qt1, jnp.where(src, Te, Tup), mx)
        cond = jnp.maximum(lnew_tot - jnp.where(src, 0.0, lu / (1.0 + ent)), 0.0)          # new condensate formed in this layer
        lkeep = jnp.where(src, lnew_tot, lu / (1.0 + ent) + frac_keep * cond)
        qt1 = jnp.where(src, qt1, qt1 - (1.0 - frac_keep) * cond)                            # test deep parcel: half the new water removed
        frz = jnp.zeros_like(cond); prc = jnp.zeros_like(cond); li = jnp.zeros_like(cond)
        if micro:
            aT = jnp.where(deep, alpha_liq(Tu), 1.0)                                          # shallow stays liquid (since Cy45r1)
            frz = jnp.maximum((1.0 - aT) * jnp.maximum(lnew_tot, 0.0) - jnp.where(src, 0.0, lip / (1.0 + ent)), 0.0); hu1 = hu1 + LF * frz   # [v2-e] ALL condensate, also that carried up, freezes to the share of 6.43
            Tu, qv, lnew_tot = t_from_h(hu1, ze, pe, qt1, Tu, mx); lkeep = jnp.maximum(qt1 - qv, 0.0)
            w = jnp.clip(jnp.sqrt(2.0 * jnp.maximum(K, 1e-4)), 0.1, 15.0)
            cBF = jnp.where(Tu < TBF, 1.0 + 0.5 * jnp.sqrt(jnp.maximum(jnp.minimum(TBF - Tu, TBF - TICE), 0.0)), 1.0)
            fac = jnp.where(deep, 1.0, jnp.where(land, 0.8, 0.9))
            c0 = C00 * (1.0 + 0.3 * aT) * cBF * fac; lcr = LCRIT / cBF
            thr = jnp.where(land, 5e-4, 3e-4)
            a = c0 / (0.75 * w) * (1.0 - jnp.exp(-(lkeep / lcr) ** 2))
            lafter = jnp.where(lkeep > thr, lkeep * jnp.exp(-a * dz), lkeep)
            prc = jnp.where(src, 0.0, lkeep - lafter); lkeep = jnp.where(src, lkeep, lafter); qt1 = qt1 - prc
            li = (1.0 - jnp.where(deep, alpha_liq(Tu), 1.0)) * lkeep
        Tvu = Tu * (1.0 + 0.608 * qv - lkeep)
        b = (Tvu - Tve) / Tve
        # ke_load=False (14 Nov): the kinetic-energy equation (6.10) as written uses Tv,up without condensate loading; PCAPE (6.22) keeps it
        bK = (Tu * (1.0 + 0.608 * qv) - Tve) / Tve if ((not ke_load) or (mode == 1 and not TEST_LOAD)) else b
        mu_ = jnp.where(eps > 0, eps, dlt)
        K1 = jnp.where(src, K0, (K + dz * G * bK / F1G) / (1.0 + dz * mu_ * 2.0 * BCD))
        satn = lnew_tot > 0; cb1 = cb | (satn & ~src)
        if mode == 2: K1 = jnp.where(deep & ~src & (pe < 30000.0) & (lap > -3e-3), 0.0, K1)      # [v2-i] cloud top where the troposphere ends (6.3.1 (ii))
        alive1 = jnp.where(src, True, above & (K1 > 0) & (pe > 5000.0))
        org = jnp.where((K1 < K) & ~src, jnp.clip(jnp.maximum(1.6 - rhe, 0.0) * jnp.sqrt(jnp.maximum(K1, 0.0) / jnp.maximum(K, 1e-8)), 0.0, 1.0), 1.0)
        eta1 = jnp.where(src, 1.0, eta * jnp.exp((eps - dlt) * dz) * org) if mode == 2 else jnp.where(src, 1.0, eta)
        act = jnp.where(src, True, alive1)
        st1 = started | src
        carry = (jnp.where(act, hu1, hu), jnp.where(act, qt1, qtu), jnp.where(act, lkeep, lu), jnp.where(act, K1, K),
                 jnp.where(act, eta1, 0.0), jnp.where(st1, alive1, alive), st1, jnp.where(act | ~st1, ze, zp), jnp.where(act, Tu, Tup), jnp.where(act, cb1, cb), jnp.where(act, b, bp), jnp.where(act, li, lip))
        out = (act & st1, hu1, qt1, Tu, lkeep, b, K1, jnp.where(act & st1, eta1, 0.0), jnp.where(act & st1, prc, 0.0) * jnp.where(act & st1, eta, 0.0),
               jnp.where(act & st1, li, 0.0), jnp.where(act & st1 & ~src, ent, 0.0), (lnew_tot > 0) & act & st1 & ~src)
        return carry, out

    c0_ = (zb, zb, zb, zb, zb, jnp.zeros(h0.shape, bool), jnp.zeros(h0.shape, bool), zb - 1.0, zb + 280.0, jnp.zeros(h0.shape, bool), zb + 1.0, zb)
    _, out = jax.lax.scan(step, c0_, xs)
    return tuple(a[::-1] for a in out)


def implicit_transport(phi, mass, A, Mnet, Fx, S, use_imp, dt):
    """Top-down bi-diagonal solve of m (phi_new - phi)/dt = F_bot - F_top + S, F_bot = A - Mnet phi_new (implicit, cloud layers,
    use_imp) or Fx (explicit, sub-cloud). Returns the tendency (phi_new - phi)/dt."""
    def stp(Ft, x):                                  # solved for the CHANGE d = phi_new - phi: exact flux balance in single precision (v1: rounding ~1e-7 phi m / dt)
        m_k, p0, a_k, mn, fx, s_k, imp = x
        d = jnp.where(imp, (a_k - mn * p0 - Ft + s_k) / (m_k / dt + mn), dt * (fx - Ft + s_k) / m_k)
        return jnp.where(imp, a_k - mn * (p0 + d), fx), d
    _, d = jax.lax.scan(stp, jnp.zeros_like(phi[0]), (mass, phi, A, Mnet, Fx, S, use_imp))
    return d / dt


def convection(T, q, p, mass, zc, ps, H, E, ust, rho, land, dt, dx, dT_bl, dq_bl, u_bl, u, v, use_pbl=True, q_adv=None, T_adv=None, a_qcv=0.8, ke_load=True, adv_in_state=True, w_dz=False, wst620=False, recheck=False, qe_sea=False):
    """IFS convection v2, one call. u, v [L, X, Y]. q_adv, T_adv: advective (dynamics) tendencies; adv_in_state False = T, q do NOT yet contain the last
    dt of advection (held convection at 9 km: state at the start of the interval + boundary-layer forcing). dT_bl, dq_bl: non-convective tendencies (BL diffusion + radiation) for the closures.
    Returns dict(dT, dq, prc (convective precipitation production per layer, kg m-2 s-1, for the cloud scheme), P_sfc (convective
    precipitation at the ground), mask (cloud layers), deep, shallow, M (updraught mass flux per layer, for momentum transport))."""
    L = T.shape[0]; ii = jnp.arange(L)[:, None, None]
    qs = qsat_env(T, p); rh = jnp.clip(q / qs, 0.0, 1.0); h = CP * T + G * zc + LV * q; Tv = T * (1.0 + 0.608 * q)
    env = (T, q, qs, p, zc, h, rh, Tv)
    dp = mass * G
    kL = jnp.full(ps.shape, L - 1)
    # ---- shallow test parcel from the lowest layer (6.18-6.20)
    bflux = G / Tv[-1] * (H / (rho * CP) + 0.61 * T[-1] * E / rho)
    wst = jnp.maximum(jnp.cbrt(1.2 * jnp.maximum(ust, 0.1) ** 3 + 1.5 * 0.4 * zc[-1] * jnp.maximum(bflux, 0.0)), 0.1)
    if wst620: wst = jnp.maximum(1.2 * jnp.cbrt(jnp.maximum(ust, 0.1) ** 3 + 1.5 * 0.4 * zc[-1] * jnp.maximum(bflux, 0.0)), 0.1)   # ifs_wst (23 Dec): (6.20) has 1.2 OUTSIDE the root
    dTx = jnp.clip(1.5 * H / (rho * CP * wst), 0.2, 1.0); dqx = jnp.clip(1.5 * E / (rho * wst), 1e-4, 5e-4)
    h_s0 = h[-1] + CP * dTx + LV * dqx; qt_s0 = q[-1] + dqx
    a_s, hu_s, qtu_s, Tu_s, lu_s, b_s, K_s, _, _, _, _, sat_s = plume(env, kL, h_s0, qt_s0, 0.5 * wst ** 2, 0, qs[-1], land, ke_load=ke_load)
    kcb_s = jnp.max(jnp.where(sat_s, ii, -1), axis=0)                                            # lowest saturated active layer = cloud base
    p_cb_s = jnp.take_along_axis(p, jnp.maximum(kcb_s, 0)[None], 0)[0]
    p_top_s = jnp.min(jnp.where(a_s, p, 1e7), axis=0)
    K_cb_s = jnp.take_along_axis(K_s, jnp.maximum(kcb_s, 0)[None], 0)[0]
    is_sh = (kcb_s >= 0) & (K_cb_s > 0) & (p_cb_s - p_top_s < 20000.0) & (p_cb_s - p_top_s > 0)
    # ---- deep test parcels: departure layers from the 2nd-lowest up to 350 hPa (6.4); lowest 60 hPa: 50-hPa layer-mean source
    kmax = L - 2; kmin = int(max(0, L - 1 - int(0.75 * L)))                                       # static candidate range (masked by p >= 350 hPa below)
    cand = jnp.arange(kmax, kmin - 1, -1)

    def deep_test(kd):
        pk = jnp.take(p, kd, axis=0); in_ml = (ps - pk) < 6000.0
        win = (jnp.abs(p - pk[None]) <= 2500.0) & (p <= ps[None])
        wm = mass * win; h_av = (h * wm).sum(0) / jnp.maximum(wm.sum(0), 1e-6); q_av = (q * wm).sum(0) / jnp.maximum(wm.sum(0), 1e-6)
        hk = jnp.where(in_ml, h_av, jnp.take(h, kd, axis=0)); qk = jnp.where(in_ml, q_av, jnp.take(q, kd, axis=0))
        first = kd == L - 2
        ddT = jnp.where(first, dTx, 0.2); ddq = jnp.where(first, dqx, 1e-4)
        if q_adv is not None:                                                                      # (6.21): + min(3e-4, dq/dt|adv * 600 s) below 700 hPa
            qa_k = jnp.take(q_adv, kd, axis=0)
            ddq = jnp.where(first | (pk < 70000.0), ddq, 1e-4 + jnp.minimum(3e-4, jnp.maximum(qa_k, 0.0) * 600.0))
        kk = jnp.full(ps.shape, kd)
        a_d, hu_d, qtu_d, Tu_d, lu_d, b_d, K_d, _, _, _, _, sat_d = plume(env, kk, hk + CP * ddT + LV * ddq, qk + ddq, 0.5, 1, qs[-1], land, frac_keep=0.5, ke_load=ke_load)
        kcb = jnp.max(jnp.where(sat_d, ii, -1), axis=0); kcb_ = jnp.maximum(kcb, 0)
        pcb = jnp.take_along_axis(p, kcb_[None], 0)[0]; ptop = jnp.min(jnp.where(a_d, p, 1e7), axis=0)
        ok = (kcb >= 0) & (pcb - ptop > 20000.0) & (pk >= 35000.0)
        tk = lambda X: jnp.take_along_axis(X, kcb_[None], 0)[0]
        return ok, kcb_, tk(hu_d), tk(qtu_d), tk(K_d), kk, in_ml
    res = jax.lax.map(deep_test, cand)                                                             # [n_cand, X, Y] each
    ok_all = res[0]; first_ok = jnp.argmax(ok_all, axis=0); any_deep = ok_all.any(0)
    pick = lambda A: jnp.take_along_axis(A, first_ok[None], 0)[0]
    kcb_d, hcb_d, qtcb_d, Kcb_d, kdep_d, inml_d = (pick(r) for r in res[1:])
    is_deep = any_deep
    if recheck:
        # ifs_type (23 Dec): the 200 hPa rule applied to the REAL ascent too. The document calls the test parcel's type a first guess (6.4.2, CUBASEN in 6.14)
        # but does not write a second check down: this step is our reading. A 'deep' column whose full updraught is thinner than 200 hPa becomes shallow.
        tk0 = lambda X, k_: jnp.take_along_axis(X, k_[None], 0)[0]
        a_1 = plume(env, kcb_d, hcb_d, qtcb_d, jnp.maximum(Kcb_d, 0.5), 2, tk0(qs, kcb_d), land, f_eps=1.0, micro=True, deep=is_deep, ke_load=ke_load)[0] & is_deep[None]
        thin = is_deep & (tk0(p, kcb_d) - jnp.min(jnp.where(a_1, p, 1e7), 0) < 20000.0)
        is_deep = is_deep & ~thin
        own = is_sh & thin; gd = thin & ~is_sh                                                 # own shallow parcel if it reached cloud base, else the deep parcel's cloud base
        is_sh = is_sh | thin; kcb_s = jnp.where(gd, kcb_d, kcb_s)
    is_sh = is_sh & ~is_deep
    active = is_deep | is_sh
    # ---- full updraught from cloud base, initialised with the test-parcel values there
    kcb = jnp.where(is_deep, kcb_d, jnp.maximum(kcb_s, 0))
    tk = lambda X, k_: jnp.take_along_axis(X, k_[None], 0)[0]
    h_cb = jnp.where(is_deep, hcb_d, tk(hu_s, kcb)); qt_cb = jnp.where(is_deep, qtcb_d, tk(qtu_s, kcb))
    if recheck: h_cb = jnp.where(gd, hcb_d, h_cb); qt_cb = jnp.where(gd, qtcb_d, qt_cb)
    K_cb = jnp.maximum(jnp.where(is_deep, Kcb_d, tk(K_s, kcb)), 0.5)                               # w at cloud base >= 1 m/s (6.10 text)
    qs_cb = tk(qs, kcb)
    a_u, hu, qtu, Tu, lu, bu, Ku, eta, prc, li, entu, _ = plume(env, kcb, h_cb, qt_cb, K_cb, 2, qs_cb, land, f_eps=jnp.where(is_deep, 1.0, 2.0),
                                                        micro=True, deep=is_deep, ke_load=ke_load)
    incl = a_u & active[None]
    eta = jnp.where(incl, eta, 0.0); prc = jnp.where(incl, prc, 0.0); li = jnp.where(incl, li, 0.0)
    ktop = jnp.min(jnp.where(incl, ii, L), axis=0)
    eta = jnp.where(ii == ktop[None], 0.0, eta)                                                    # everything detrains in the top layer
    # ---- downdraught for unit cloud-base mass flux (6.3.2): LFS = highest level at or below the moist-static-energy minimum, inside the cloud, where the
    # 50/50 mixture kept saturated by evaporating rain is negatively buoyant [v2-g]
    P1u = prc.sum(0)
    hmin_k = jnp.argmin(jnp.where(incl & (ii < kcb[None]), h, 1e12), axis=0)
    can_dd = is_deep & (hmin_k < kcb) & (P1u > 0)
    dzd = jnp.concatenate([jnp.ones_like(zc[:1]), jnp.maximum(zc[:-1] - zc[1:], 1.0)], 0)         # layer k from the layer above
    uu0 = jnp.where(is_deep, tk(u, kdep_d), u[-1]); vu0 = jnp.where(is_deep, tk(v, kdep_d), v[-1])   # updraught wind at cloud base = environment at the departure level (6.4)
    pert = lambda w_: w_ - jnp.minimum(0.3, jnp.abs(w_)) * jnp.sign(w_)                             # (6.58), applied where the updraught wind is set
    uu0, vu0 = pert(uu0), pert(vu0)

    def ustep(c, x):                                                                               # updraught wind, same entrainment as h and q (lambda = 0, 6.57)
        a_, b_ = c; u_, v_, e_, in_ = x
        a1 = jnp.where(in_, (a_ + e_ * u_) / (1.0 + e_), a_); b1 = jnp.where(in_, (b_ + e_ * v_) / (1.0 + e_), b_); return (a1, b1), (a1, b1)
    _, (uu, vu) = jax.lax.scan(ustep, (uu0, vu0), (u[::-1], v[::-1], entu[::-1], (incl & (ii < kcb[None]))[::-1])); uu, vu = uu[::-1], vu[::-1]

    def dstep(c, x):
        hd, qd, ud, vd, on, done = c; k, he, qe, pe, ze, Tve, Te, dzk, hu_k, qu_k, uu_k, vu_k, ue, ve, in_ = x
        mix = EPS_DD * dzk                                                                        # entrainment = detrainment (6.15)
        may = can_dd & ~on & ~done & in_ & (k >= hmin_k) & (k < kcb)
        hd1 = jnp.where(may, 0.5 * (hu_k + he), (hd + mix * he) / (1.0 + mix)); qm = jnp.where(may, 0.5 * (qu_k + qe), (qd + mix * qe) / (1.0 + mix))
        Td, _, _ = t_from_h(hd1, ze, pe, 2.0 * qsat(Te, pe) + 0.05, Te)                          # saturated at constant h (evaporating rain)
        qd1 = qsat(Td, pe); Td = jnp.clip((hd1 - G * ze - LV * qd1) / CP, 150.0, 350.0)
        neg = Td * (1.0 + 0.608 * qd1) < Tve; on1 = (on | may) & neg
        ud1 = jnp.where(may, 0.5 * (uu_k + ue), (ud + mix * ue) / (1.0 + mix)); vd1 = jnp.where(may, 0.5 * (vu_k + ve), (vd + mix * ve) / (1.0 + mix))
        w_ = lambda a_, b_: jnp.where(on1, a_, b_)
        return (w_(hd1, hd), w_(qd1, qd), w_(ud1, ud), w_(vd1, vd), on1, done | (on & ~neg)), (on1, qd1, hd1, jnp.maximum(qd1 - qm, 0.0), ud1, vd1)
    z0_ = jnp.zeros_like(ps); f0_ = jnp.zeros(ps.shape, bool)
    _, (on_d, qd_, hd_, evd, ud_, vd_) = jax.lax.scan(dstep, (z0_, z0_, z0_, z0_, f0_, f0_), (jnp.arange(L), h, q, p, zc, Tv, T, dzd, hu, qtu - lu, uu, vu, u, v, incl))
    p_bot = p + 0.5 * dp
    lin = jnp.clip((ps[None] - p_bot) / 6000.0, 0.0, 1.0)
    Md1 = -0.3 * on_d * lin                                                                        # (6.13), decreased linearly over the lowest 60 hPa
    need = (evd * jnp.abs(Md1)).sum(0)
    Md1 = Md1 * jnp.where(need > 0, jnp.clip(0.5 * P1u / jnp.maximum(need, 1e-12), 0.0, 1.0), 1.0)[None]   # (v1 limit, not in the documentation: evaporation <= half the rain)
    # ---- closures
    zcb = tk(zc, kcb); ztop = jnp.max(jnp.where(incl, zc, 0.0), axis=0); Hc = jnp.maximum(ztop - zcb, 100.0)
    wbar = (jnp.sqrt(2.0 * jnp.maximum(Ku, 0.0)) * incl).sum(0) / jnp.maximum(incl.sum(0), 1)
    if w_dz:                                       # [review 23 Dec, ifs_wdz 1] (6.26): updraught speed averaged over the cloud DEPTH, not over the number of layers (thin low layers bias it slow, tau 12-33 % too long)
        dzl_ = mass / p * RD * Tv; wbar = (jnp.sqrt(2.0 * jnp.maximum(Ku, 0.0)) * incl * dzl_).sum(0) / jnp.maximum((incl * dzl_).sum(0), 1.0)
    tau_c = Hc / jnp.maximum(wbar, 0.5)
    ax = jnp.asarray(jnp.where(dx >= 8e3, 1.0 + 1.6 * dx / 125e3, 1.0 + jnp.log(8e3 / dx) ** 2), T.dtype)                  # (6.27)
    tau = jnp.clip(tau_c * ax, 720.0, 10800.0)
    Tvn = Tu * (1.0 + 0.608 * (qtu - lu))                                                          # [v2-a] no load here: (6.22) subtracts l_up itself
    pc_ = lambda Tv_: (jnp.where(incl, (Tvn - Tv_) / Tv_ - lu, 0.0) * dp).sum(0)
    pcape = pc_(Tv)
    dz_up = jnp.concatenate([jnp.maximum(zc[:-1] - zc[1:], 1.0), jnp.ones_like(zc[:1])], 0)         # layer k to k-1
    dTvdz = jnp.concatenate([(Tv[:-1] - Tv[1:]) / jnp.maximum(zc[:-1] - zc[1:], 1.0), jnp.zeros_like(Tv[:1])], 0)
    Mn1 = jnp.maximum(eta + jnp.concatenate([jnp.zeros_like(Md1[:1]), Md1[:-1]], 0), 0.0)         # [v2-b] net flux through the top of layer k (6.24)
    den_up = (jnp.where(incl, G / Tv * eta * (dTvdz + G / CP) * dz_up, 0.0)).sum(0)
    den = (jnp.where(incl, G / Tv * Mn1 * (dTvdz + G / CP) * dz_up, 0.0)).sum(0)
    subc = (ii > kcb[None]) & (p <= ps[None])
    has_adv = q_adv is not None and T_adv is not None
    dT_e = dT_bl + (T_adv if has_adv else 0.0); dq_e = dq_bl + (q_adv if has_adv else 0.0)       # [v2-c] (6.33), (6.35): diffusion + radiation + ADVECTION
    dTv_bl = dT_e * (1.0 + 0.608 * q) + 0.608 * T * dq_e
    ubm = (jnp.sqrt(u ** 2 + v ** 2) * dp * subc).sum(0) / jnp.maximum((dp * subc).sum(0), 1.0)   # mean sub-cloud wind (6.34)
    tau_bl = jnp.where(land, tau_c, zcb / jnp.maximum(ubm, 2.0))
    pcape_bl = jnp.where(is_deep & inml_d, tau_bl * (dTv_bl * dp * subc).sum(0), 0.0)               # (6.33-6.34), T* = 1 K
    if not use_pbl: pcape_bl = jnp.zeros_like(pcape_bl)
    qcv = jnp.zeros_like(pcape); pc_eff = pcape; satf = jnp.zeros_like(pcape)
    if has_adv and a_qcv:
        top_ = ii >= ktop[None]
        satf = ((q * mass) * top_).sum(0) / jnp.maximum((qs * mass * top_).sum(0), 1e-9)
        a_ = jnp.where(satf > 0.94, 0.0, a_qcv)                                                   # resolved limit (storm inner core): no QCV, hence no double count to remove
        low60 = (ps[None] - p <= 6000.0) & (p <= ps[None])
        qcv = a_ * LV * tau_c / (G * Hc) * ((q / jnp.maximum(qs, 1e-9)) * q_adv * dp * low60).sum(0)     # (6.32)
        sg = -1.0 if adv_in_state else 1.0
        Tv2 = (T + sg * dt * T_adv) * (1.0 + 0.608 * (q + sg * dt * q_adv)); pc2 = pc_(Tv2)          # (6.31)
        P_with, P_wo = (pcape, pc2) if adv_in_state else (pc2, pcape)
        pc_eff = (1.0 - a_) * P_with + a_ * P_wo                                                  # (6.30)
    Mb_deep = jnp.maximum(pc_eff + qcv - pcape_bl, 0.0) / (tau * jnp.maximum(den, 1e-6))          # (6.29)
    hdiff = tk(hu, kcb) - tk(h, kcb)
    Fbl = ((CP * dT_e + LV * dq_e) * mass * subc).sum(0)                                         # (6.35) rhs
    lim = jnp.minimum(jnp.min(jnp.where(eta > 0, 3.0 * mass / (dt * jnp.maximum(eta, 1e-6)), 1e9), axis=0), 2.0)   # (6.70) CFL 3, abs 2 kg m-2 s-1
    Mb0 = jnp.maximum(Fbl, 0.0) / jnp.maximum(hdiff, 1.0)
    Mb_sh = jnp.where(Mb0 > lim, jnp.maximum(Fbl, 0.0) / jnp.maximum(hdiff, 0.75 * CP), Mb0)
    if qe_sea: Mb_deep = jnp.where(land, Mb_deep, jnp.maximum(Mb_deep, Mb_sh))                    # SEAQ-5 (1 Jan 2027), OUR addition: over sea a deep column airs the sub-cloud layer at least as the small-cloud balance (6.35) asks
    Mb = jnp.where(is_deep, Mb_deep, jnp.where(is_sh, Mb_sh, 0.0))
    Mb = jnp.where(active & (hdiff > 0), jnp.clip(Mb, 0.0, lim), 0.0)
    Mu = Mb[None] * eta; Md = Md1 * Mb[None]
    e_down = evd * jnp.abs(Md)                                                                    # rain evaporated into the downdraught, kg m-2 s-1 per layer
    # ---- sub-cloud updraught flux (6.39-6.41): linear in p from cloud base to 0 at the departure level / ground
    pcb_ = tk(p_bot, kcb); kdep = jnp.where(is_deep, kdep_d, L - 1); pdep = jnp.minimum(tk(p_bot, kdep), ps)
    Z = jnp.clip((pdep[None] - p_bot) / jnp.maximum(pdep - pcb_, 1.0)[None], 0.0, 1.0) * (ii > kcb[None]) * (ii < kdep[None])
    sh = lambda X: jnp.concatenate([X[1:], X[-1:]], 0)
    expl = (ii >= kcb[None]) & active[None]; imp = (ii < kcb[None]) & active[None]
    Mup_i = jnp.where(imp, sh(Mu), 0.0); Mdn_i = jnp.where(ii < kcb[None], jnp.maximum(Md, -Mup_i), 0.0); Mnet = Mup_i + Mdn_i
    def flux(xu, xe, xd, sc=1.0):                                                                 # interface fluxes of one quantity: implicit part A, explicit sub-cloud part
        A = Mup_i * sh(jnp.where(incl, xu, xe)) + Mdn_i * xd; F0 = Mb * (tk(xu, kcb) - tk(xe, kcb))
        Fx = jnp.where(ii == kcb[None], F0[None], Z * F0[None]) * expl + jnp.where(ii >= kcb[None], Md * (xd - xe), 0.0)
        return A * sc, Fx * sc
    A_h, Fx_h = flux(hu, h, hd_); A_q, Fx_q = flux(qtu, q, qd_)
    # ---- precipitation: falls with melting / freezing and Kessler evaporation below cloud base (6.49-6.55)
    prod = prc * Mb[None]
    snow_frac = jnp.where(incl & is_deep[None], 1.0 - alpha_liq(Tu), 0.0)
    rhcr = jnp.where(is_deep, jnp.where(land, 0.70, 0.85), jnp.where(land, 0.75, 0.90))
    rh_cl = (rh * incl).sum(0) / jnp.maximum(incl.sum(0), 1)
    cconv = jnp.where(is_deep, 0.05, jnp.clip(0.05 * (1.0 + (jnp.maximum(0.8, rh_cl) - 0.8) / 0.025), 0.05, 0.45))
    Tw = T - jnp.maximum(qs - q, 0.0) * (1329.31 + 0.0074615 * (p - 0.85e5) - 40.637 * (T - 275.0))   # (6.55)
    mrate = mass * CP * jnp.maximum(Tw - T0, 0.0) * (1.0 + 0.5 * jnp.maximum(Tw - T0, 0.0)) / (LF * TAUM)   # (6.53-6.54), kg m-2 s-1

    def fall(c, x):
        Pr, Ps_ = c; prod_k, sf_k, edd_k, T_k, q_k, qs_k, p_k, m_k, mr_k, k = x
        Pr = Pr + prod_k * (1.0 - sf_k); Ps_ = Ps_ + prod_k * sf_k
        rfz = jnp.where(T_k < T0, Pr, 0.0); Pr = Pr - rfz; Ps_ = Ps_ + rfz                          # [v2-f] rain in air below 0 C freezes
        tk_ = jnp.minimum(edd_k, Pr + Ps_); fr = jnp.where(Pr + Ps_ > 0, Pr / jnp.maximum(Pr + Ps_, 1e-12), 1.0)
        Pr = Pr - tk_ * fr; Ps_ = Ps_ - tk_ * (1.0 - fr)
        melt = jnp.minimum(mr_k, Ps_); Pr = Pr + melt; Ps_ = Ps_ - melt
        Ptot = Pr + Ps_
        e = jnp.where((k > kcb) & (Ptot > 0), cconv * A1 * jnp.maximum(rhcr * qs_k - q_k, 0.0) * (jnp.sqrt(p_k / ps) * Ptot / (A2 * cconv)) ** A3, 0.0) * m_k
        e = jnp.minimum(e, Pr); Pr = Pr - e
        return (Pr, Ps_), (melt - rfz, e, tk_, tk_ * (1.0 - fr))
    (Pr_s, Ps_s), (melt, e_sub, e_dd, e_dd_ice) = jax.lax.scan(fall, (jnp.zeros_like(ps), jnp.zeros_like(ps)), (prod, snow_frac, e_down, T, q, qs, p, mass, mrate, jnp.arange(L)))
    S_q = -prod + e_dd + e_sub                                                                     # kg m-2 s-1 per layer (e_dd: what the rain could really supply)
    # fusion heat: ice made in layer k = change of the updraught's ice flux + ice detrained + snow produced [v2-e]; detrained ice sublimates in place
    eta_in = jnp.where(ii == kcb[None], 1.0, sh(eta)) * incl
    D_rel = jnp.maximum(eta_in - eta, 0.0) * incl
    li_in = jnp.where(ii == kcb[None], 0.0, sh(li)); det_i = D_rel * li
    frz = eta * li - eta_in * li_in + det_i + prc * snow_frac
    S_h = LF * ((frz - det_i) * Mb[None] - melt - e_dd_ice)
    dh = implicit_transport(h, mass, A_h, Mnet, Fx_h, S_h, imp, dt)
    dqt = implicit_transport(q, mass, A_q, Mnet, Fx_q, S_q, imp, dt)
    dh = jnp.where(active[None], dh, 0.0); dqt = jnp.where(active[None], dqt, 0.0)
    dT = (dh - LV * dqt) / CP
    # ---- momentum [v2-h]: same plume and solver, all fluxes of a column reduced where the momentum CFL limit 1 is exceeded (6.10 text)
    sm = jnp.minimum(1.0, jnp.min(jnp.where(Mup_i > 0, mass / (dt * jnp.maximum(Mup_i, 1e-9)), 1e9), axis=0))[None]
    A_u, Fx_u = flux(uu, u, ud_, sm); A_v, Fx_v = flux(vu, v, vd_, sm); z3 = jnp.zeros_like(u)
    du = jnp.where(active[None], implicit_transport(u, mass, A_u, Mnet * sm, Fx_u, z3, imp, dt), 0.0)
    dv = jnp.where(active[None], implicit_transport(v, mass, A_v, Mnet * sm, Fx_v, z3, imp, dt), 0.0)
    Dst = jnp.maximum(-(((u + 0.5 * dt * du) * du + (v + 0.5 * dt * dv) * dv) * mass).sum(0), 0.0)    # (6.59), with the mid-step wind: exact kinetic-energy loss
    at = jnp.sqrt(du ** 2 + dv ** 2); dT = dT + Dst[None] * at / jnp.maximum((at * mass).sum(0), 1e-12)[None] / CP   # (6.60)
    mask = (incl | on_d) & active[None]
    lf_col = jnp.where(active, S_h.sum(0), 0.0)
    out = dict(dT=dT, dq=dqt, du=du, dv=dv, prc=jnp.where(active[None], prod, 0.0), P_sfc=jnp.where(active, Pr_s + Ps_s, 0.0), P_snow=jnp.where(active, Ps_s, 0.0), mask=mask,
                deep=is_deep, shallow=is_sh, M=jnp.where(active[None], Mu, 0.0), Mb=Mb, Dst=Dst, lf_fus=lf_col, lf_col=lf_col + Dst,   # lf_col: fusion + friction heat (W m-2), for the column energy budget
                dbg=dict(pcape=pcape, pc_eff=pc_eff, qcv=qcv, pcape_bl=pcape_bl, den=den, den_up=den_up, tau=tau, hdiff=hdiff, Fbl=Fbl, lim=lim, Hc=Hc, satf=satf, sm=sm[0], has_dd=on_d.any(0), mrate=mrate, lu=lu, incl=incl, eta=eta))
    return jax.tree_util.tree_map(lambda a: a.astype(T.dtype) if jnp.issubdtype(a.dtype, jnp.floating) else a, out)   # keep the caller's precision (x64 checks)
