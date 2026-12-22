# Package tracer: cloud transport (SA-5b) review + rain/snow as moving tracers (scale audit #6 part 2)

## Registered checks (22 Dec 2026 22:11 IST, before any run)
Options, all default off: R5_XTRBC=1 (open edges + Smagorinsky mixing for the cloud/rain tracers), R5_RAINP=1 (prognostic rain Qr and snow Qs), R5_RAINLF=1 (freezing/melting heat).
- W1 wrap-around: cloud blob near the west edge in uniform wind toward the edge, small grid. Present code: report the share that re-enters on the opposite side (defect if > 1 %). With R5_XTRBC: share on the opposite side < 1e-6; inside total + recorded outflow = start total to 1e-5 (float32); min >= -1e-6 of the maximum.
- W2 with R5_XTRBC the field more than 6 cells from the edges equals the present code's before any cloud has reached the edge, to 1e-5 of the maximum (mixing off).
- F1 column water: d(rain + snow) = source - evaporation - surface precipitation, relative error <= 1e-5 (float32), <= 1e-12 in float64.
- F2 steady state: constant source, no evaporation -> surface precipitation = source to 1e-4; in each layer rho q V = flux to 1e-3.
- F3 pulse with constant speed V falling from height z: mean arrival time = z / V within 2 % + one physics step (252 s).
- F4 instant limit: speeds x 1e4 and the same source -> surface rain and evaporation equal evapifs.fall_ifs (present code) within 1 % in the column sum.
- F5 rain fall speed at rho q = 1e-3 kg m-3 within 30 % of the Kessler/Klemp-Wilhelmson formula (independent source).
- F6 q >= 0 always.
- D1 drift: uniform wind U, rain released at height z with constant V, dynamics 36 s and physics 252 s as in the 9 km run -> centroid of the ground rain displaced by U z / V within 1 cell (9 km); water closed to 1e-5.
- U1 unset options: r3d step and physics call bit-identical to the present code.
- P1 real columns (Michaung +48 h, CMB-A settings, physics only): finite; SA-V budgets V1 mean <= 1e-6 / p99 <= 1e-5 kg m-2 s-1 with rain + snow storage counted, V2 mean <= 2 / p99 <= 20 W m-2.
- 22:22 first column run: F1, F3, F4, F5, F6 met; F2 surface met (-2e-6) but the layer flux check NOT met (13 %): the 3-pass iteration for the
  fall speed had not converged (error shrinks only x 0.37 per pass; the rain CONTENT was up to 13 % off, the flux itself right). Fix: Newton solve (5 steps); all column checks rerun.
