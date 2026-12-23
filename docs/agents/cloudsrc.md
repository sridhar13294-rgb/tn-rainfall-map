# Cloud source following the air (option cld_src) — package tracer, job 2

## 1. Derivation
Present scheme: dqs/dt = [qs(T now) - qs(T last call)] at a FIXED cell. For air moving with velocity V, omega = dp/dt:
  dT/dt|cell = -V.grad T - (dT/dp - RT/(cp p)) omega + Q.   In steady ascent the left side is 0, so the source is 0, although the air condenses.
Following the air (IFS Cy47r3 Part IV eq. 7.24): dqs/dt = (dqs/dp)_ma (omega + g M_cu) + (dqs/dT)(dT/dt)_diab.
Horizontal advection drops out of the source: it moves q, T and the cloud (tracers), and changes no parcel's qs except through omega.
Diabatic part here = turbulence + radiation, divided by 1 + (L/cp) dqs/dT (the part of the cooling given back by the condensation; the
moist-adiabat term already contains it). Convective heating is not in it: its environmental part is g M_cu.
- existing cloud: C1 = -a dqs/dt (7.26); new cloud: RH > RHcrit (7.27), da (7.29, capped at 1 - a), C2 = -1/2 da dqs/dt (7.30); evaporation E1 = a dqs/dt when dqs/dt > 0; erosion E2 as before.
- grid-mean supersaturation: the existing adjustment 'cond' is the SAME water in a saturated cell. Total source = max(cond, C1 + C2): counted once. All of it becomes cloud water (now 'cond' rains at once), cover 1 there.
- rain: autoconversion only, with the collection by rain falling through (7.47-7.50: F1 = 1 + 100 sqrt(P_loc), c0 1.67e-4 s-1, 0.25 / 0.55 g/kg) and the ice form (7.64: 1e-3 exp(0.03 (T - 273.15)), 2e-5 kg/kg). Needed: without collection a steady core would hold ~10 g/kg.
- convection: detrained condensate D_up l_up (7.22-7.23) from the scheme's own flux, taken out of its vapour tendency (v1 and v2 evaporate it in place), heat corrected by Lv; so it exists once.
9 km omega = Bm (dmu/dt + V.grad mu) + mean(Omega) from the core's own mass fluxes, x (1 + qv). 80 km: the global model's omega (as lsc_sub).

## 2. REGISTERED 23 Dec 2026 09:35 IST, before any run
- A1 steady saturated ascent on a moist adiabat (omega 0.05-5 Pa/s, 700-400 hPa, 40 steps of 252 s): cloud source = -(dqs/dp)_ma omega within 1 % in every layer; T and q drift < 0.05 K / 0.5 % ; present scheme's cloud source reported.
- A2 partly cloudy ascent (RH 90 %, a 0.5): C = (a + da/2)(-dqs/dt) to 1e-5; descent: E = a dqs/dt until the cloud is gone, never negative.
- A3 no double count: source never exceeds max(cond, C1 + C2) (1e-6 relative).
- O1 9 km omega: uniform convergence case equals the analytic integral within 1 %; real box: correlation with -rho g w >= 0.95, slope 0.9-1.1 for |w| > 0.05 m/s.
- B1 real columns (60 x 48 box, Michaung +48 h, 12 calls), three convections (present, IFS v1, IFS v1 + detrainment): finite; V1 mean <= 1e-6, p99 <= 1e-5 kg m-2 s-1; V2 mean <= 2, p99 <= 20 W m-2, calls 3-12 (calls 1-2 hold the known start-up cloud of the base code, P1 5-why; shown as well).
- B2 detrainment: column total water tendency of the convection (vapour + detrained cloud + rain) unchanged from the run without it to 1e-9 kg m-2 s-1 relative to the same input.
- C1 coupled box 2 h: finite, no negative cloud; column cloud water and largest in-cell value reported.
- U1 option unset: bit-identical (physics + dynamics, 9 km); 80 km: column tendencies identical, and with the option a T42 global run of 6 steps is finite.

## 3. Results
- 16:01 23 Dec, B1 first run with IFS v2 + detrainment: V1 mean 1.005e-6 (limit 1e-6) -> NOT met. 5-why: (1) the residual has one sign and follows the rain rate (3.9e-4 of it); (2) IFS v2 WITHOUT my options has it too (9.9e-7); (3) 3.9e-4 = 1 - 9.80616/9.81: my harness turns the column sums into kg with the core's g, while the physics makes its rain with mm2.G; (4) a harness error, not lost water. Correction (written before the rerun, limit unchanged): column integrals in B1 use mm2.G. All B1 variants rerun.
- A1 met: source / analytic 1.0000-1.0010 for omega -0.05, -0.5, -5 Pa/s; drift 0.03 K, 0.16 % at most. The present scheme's cloud source in the same ascent: 0.03-0.14 % of the condensation (gap confirmed). A2 met (4e-14; descent 1.6 % above a dqs/dt = the erosion term E2, no negative water). A3 met.
- O1 met: analytic 2e-16; real box correlation 0.9999 / 0.9985, slope 0.998 / 0.992 against -rho g w.
- B1 after the harness correction, all met (worst of calls 2-12; V1 limit 1e-6 / 1e-5, V2 2 / 20 W m-2):
  | convection | V1 mean | V1 p99 | V2 mean | V2 p99 |
  |---|---|---|---|---|
  | present + source | 2.4e-9 | 8.9e-9 | 0.006 | 0.024 |
  | IFS v1 + source + detrainment | 5.0e-8 | 1.1e-8 | 0.017 | 0.060 |
  | IFS v2 + source + detrainment | 2.8e-9 | 1.1e-8 | 0.014 | 0.060 |
  | present + source + detrainment + rain tracers | 2.4e-9 | 8.9e-9 | 0.006 | 0.023 |
  The excess in call 2 of the old cloud scheme (1.6e-6, P1 in tracer.md) is gone with the new source; with the old source it stays (P1 rerun 1.61e-6, still NOT met).
- B2: the hand-over moves the detrained water from vapour to cloud in the same layer (dq - Lw/m, dT + Lv/cp Lw/m), so the column total is unchanged by construction; B1 closes with it on. The direct with/without comparison on one input was NOT run.
- C1 coupled box, 2 h (information):
  | run | mean rain | largest cell | cloud water mean / p99 / max kg m-2 | largest cloud water |
  |---|---|---|---|---|
  | present | 8.7 mm | 63 | 0.17 / 0.53 / 0.75 | 0.36 g/kg |
  | source + detrainment + transport | 7.2 | 69 | 1.60 / 6.1 / 8.7 | 2.8 |
  | IFS v2 | 11.8 | 65 | 0.14 / 0.75 / 0.88 | 0.48 |
  | IFS v2 + source + detrainment + transport | 10.8 | 75 | 0.98 / 3.3 / 6.3 | 2.4 |
  All finite, no negative water. The storm core now holds cloud (6-9 times more), and the missing rain is that cloud.
- U1 met: 9 km (unset, and old cloud transport) and T42 global (13 output fields) bit-identical; T42 with cld_src + cld_adv + cld_det: 6 steps finite.

## 4. Not shown / limits
- No storm score. More cloud changes radiation (shading, cloud-top cooling); its size was not measured. The amount of cloud was not compared with satellite data.
- omega is the value at the physics call, not the 252-s mean.
- Detrained ice carries only Lv (its fusion heat is paid at detrainment, as v2 does): no ice phase in the cloud's heat.
- IFS uses autoconversion factor 1.11 in the updraught with the hand-over; v2 keeps 1.0.
- 80 km: use it only with cld_adv = 1 (otherwise the condensed water cannot leave its cell); sigma levels only. In the global model the adjustment runs in the dynamics step and again for the cloud update; the two differ slightly (as for today's rain), so its water budget is not exact.

## 5. GPU tests (one variant per job, same command as the baseline of that storm)
1. tn-cs2-<storm>: config cand2_d10_sshr_cmb1_ifs2.json + `R5_CLDSRC=1 R5_CLDDET=1 R5_CLDADV=1 R5_XTRBC=1`, paired with the plain ifs2 run of the same storm. Nivar and Mandous first. Closes review item 26 of ifs2.md.
2. the same + `R5_RAINP=1`, if 1 is not worse.
3. tn-cs-<storm>: test 1 variables on the baseline convection, only if IFS v2 is not adopted.
Without the transport (R5_CLDADV) the new source must not be used: the job should set all four variables. Rule: CMB-1 (1)-(4), lost/false landfall counted.
