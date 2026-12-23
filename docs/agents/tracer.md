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

## Review of cloud transport (SA-5b, R5_CLDADV) against the code
| # | Item | Verdict | Evidence |
|---|---|---|---|
| 1 | Mass-consistent flux | OK | tr_update uses the same acoustic-mean fluxes, mass and face schemes as Qv in all 3 stages; SA-5 check 8.6e-11 |
| 2 | Positivity | OK | pd_limit on the last stage (Skamarock 2006, as Qv); residue is float32 rounding, clipped in physics() |
| 3 | Order dynamics -> physics -> cloud written back | OK | physics works on the moved cloud, stores new cloud at once; its heat and vapour change (cnet) follow over the next 252 s. Same lag as without transport; no water lost over time |
| 4 | Radiation | OK | sees the moved cloud (cls_prog = cfa_n), every 2nd call |
| 5 | Lateral edge | DEFECT | the core is periodic; T, u, v, qv are overwritten by the driver at the edge, but Qc/Qa have no edge treatment: cloud leaving the west edge comes back in at the east edge. The note "no relaxation because the driver has no cloud" missed this. WRF-ARW: zero on inflow, zero-gradient on outflow for all species except vapour (tech note sec. 6.4) |
| 6 | Horizontal mixing | GAP | Smagorinsky mixing acts on Qv and theta, not on Qc/Qa |
| 7 | Cloud source in the moving frame | DESIGN GAP, not fixed | condensation uses dqs from T(now) - T(last call) at the FIXED grid cell. (a) wind carrying cloud to a warmer/colder cell counts as warming/cooling of the cloud; (b) in steady ascent T at the cell does not change, so the cloud source is 0 and all condensation goes through the saturation adjustment, which makes rain at once. IFS drives it with vertical motion + diabatic heating (Cy47r3 ch. 7, our lsc_sub note eq. 7.16). So the 9 km storm core makes little cloud to transport. Fix = feed the core's omega to the cloud scheme and take the rain adjustment net of it; needs its own registered test |
Is #5 the cause of the lost/false landfalls? Not supported: rain in the 10 cells next to the inflow (east) edge after 72 h, SA-5b vs TRG-3c: Gaja 72.8/78.8, Fengal 35.8/36.4, Mandous 48.0/52.1, Michaung 22.6/23.0, Nivar 19.9/20.7 mm - no extra rain where re-entering cloud would show. Cloud itself was not saved, so a radiation effect cannot be excluded. The registered 5-why (start state) stands; VI-1/STR-1 on 22 Dec support it.

## Design of the rain/snow tracers (R5_RAINP=1; mm2 option rain_prog)
- Qr, Qs carried by the dynamics exactly like Qc (positive-definite limiter), open edges always on. Source: grid-scale condensation rain + cloud autoconversion, snow share = ice share of the model's mixed phase. Convective rain still falls at once (as in IFS, where the convection scheme makes its own surface rain).
- rainfall.py, once per physics call (2 sub-steps): implicit upstream fall, top to bottom; rain speed from the Cy47r3 drop-size law in closed form (my integration; the document gives only the integral), snow 1 m/s, melting by wet-bulb temperature (tau 7200 s), evaporation with the Kessler rate the model already uses. aut_ev is included (rain_prog replaces it).
- R5_RAINLF=1 adds freezing heat aloft / melting cooling; keep for a separate test.
- Not included: weight of rain in the air mass (needed at 3 km), accretion, riming, rain freezing.

## Results
- Column checks (rerun after the Newton fix, float64; float32 F1 6.7e-7 / 1.3e-6): F1 8.6e-15 met; F2 surface -1.2e-6, layer flux 1.0e-6 met; F3 +16 to +52 s against limits 260-292 s met (nsub 1, 2, 4 the same); F4 surface 2.57239 vs 2.57238 mm/h, evaporation 7.42761 vs 7.42762 met; F5 ratio 1.11 met (information: 0.65 at 1e-4, 1.63 at 5e-3 kg m-3: the IFS law is slower in drizzle, faster in heavy rain); F6 met.
- W1: present code - 100 % of the cloud that left the west edge came back in at the east edge (DEFECT confirmed). Open edges: 6.6e-10; uniform cloud loses exactly U t / Lx (0.16667). W2 7.9e-8 met.
- D1: rain from 3 km / 8 km at 5 m/s fall, 20 m/s wind lands 1.22 / 3.37 cells downwind, exact 1.36 / 3.54 (limit 1 cell) met; water closure 2e-7.
- U1 met: with the options unset, and with the old cloud transport alone, 3 physics intervals + dynamics are bit-identical to the previous code (mu, U, V, W, Th, phi, Qv, rain, cloud).
- P1 (60 x 48 box round Michaung +48 h, not the full 9 km area; 12 calls): finite; V2 0.065 / 0.125 W m-2 met; V1 p99 9.9e-6 met; **V1 mean 1.61e-6 at call 2, limit 1e-6 -> NOT met.**
  5-why: (1) the excess is only in call 2; calls 3-12 are 6.6e-8 to 1.9e-7; (2) the same run without rain tracers (aut_ev) has 1.59e-6 at call 2; (3) call 1 has 1.6e-3 in both = the known one-time cloud creation at the first call (SA-V D3); (4) call 2 still carries the end of that start, which weighs more in a small storm-centred box than over the full area (SA-V: 2.3e-7); (5) so the residual is the old cloud start, not the rain tracers (they add 2e-8). I do not change the limit: P1 stays NOT met as registered.
- P1 information: grid-scale rain now reaches the ground over calls 2-12 instead of all in call 1 (222 mm/day in one call before). Freezing/melting heat (rain_lf): column budget closes, surface rain -0.2 %.
- C1 coupled run, same box, 2 h, fixed boundaries (information): all finite, no negative rain. Mean rain 8.7 mm (present) vs 6.1 mm + 2.1 mm still in the air (0.77 rain, 1.36 snow); largest cell 63 -> 31 mm. In a 5-day run the delay is ~1-2 h at the start; the spreading of the peaks stays. This can LOWER the heavy-rain hit rate - to watch.

## Not shown
No storm score yet: none of this shows a better forecast. Fall-speed law integration is mine (checked only against Kessler). Fixed 0.3 rain-area fraction. The cloud source gap (review #7) is open and limits what any cloud transport can gain.

## GPU tests, ranked (one variant per job; same command as the current baseline job of that storm, adding only the variables)
1. tn-rp-<storm>: `R5_RAINP=1` before `R5_TOFD=1 ...` in the r5_run command, output name rp_<storm>.json. Expected gain: rain placement on the coast and hills, no instant rain. ~6-7 GPU h for 5 storms (extra cost to be read from the first job). To save time run Nivar and Mandous first (landfall in Tamil Nadu).
2. tn-cb-<storm>: `R5_CLDADV=1 R5_XTRBC=1` = SA-5b re-judged with the edge defect fixed; rain correlation doubled before. Never run R5_CLDADV without R5_XTRBC again.
3. tn-rpc-<storm>: `R5_CLDADV=1 R5_RAINP=1`, only if 1 and 2 each pass.
4. `R5_RAINP=1 R5_RAINLF=1`, last.
R5_RAINP replaces aut_ev (tn-rf1, held): if test 1 goes first, the 5 rf1 jobs are not needed. The base must be the baseline adopted after VI-2 / HR-IC. Suggested rule: CMB-1 (1)-(4), lost/false landfall against it.
