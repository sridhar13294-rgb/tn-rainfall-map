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
