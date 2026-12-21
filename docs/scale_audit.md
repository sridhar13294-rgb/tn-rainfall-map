# MEGAM-R 9 km — resolution audit of ALL physics and inputs (SA, started 16 Dec 16:36 IST)

Question (Sridhar, 16 Dec 16:31/16:35): the physics was built and tuned for the 80 km global model. Which parts must change
at 9 km — not only convection?

Method: FMEA over every process the 9 km run calls (config `cand2_d10_sshr` + r5_run extras), each checked in code.
S = severity for the 9 km goal (beat global on track, intensity, TN rain), O = how likely the 80 km setting is wrong at 9 km,
D = how hard it is to detect with our current checks (10 = invisible). RPN = S×O×D. The scores are my judgement.
"Code" = what our run does now, verified in mm2.py / r4phys.py / r5_run.py / config. "9 km practice" = what ECMWF (IFS at
9 km) or other operational models do; marked (check) where I must confirm it against the source before using it.

| # | Process | Code now (9 km run) | Why 80 km setting may be wrong at 9 km | 9 km practice | S | O | D | RPN |
|---|---|---|---|---|---|---|---|---|
| 1 | Terrain + coastline (INPUT) | ERA5 0.25° (~28 km) height and land mask interpolated to 9 km (reg_oro_fetch.py) | the 9 km grid sees ~28 km mountains: Western/Eastern Ghats too low and smooth, coast blurred; rain on hills and landfall point depend on it | IFS 9 km uses ~1 km source data filtered to the grid | 8 | 9 | 7 | 504 |
| 2 | Deep convection closure time | fixed tau_deep 2400 s (tau_ifs off); same as global | the grid now resolves part of the ascent; the scheme and the grid compete for the same instability | IFS: tau = cloud depth / updraft speed × (1 + 264/N), N = truncation (~1279 at 9 km) | 9 | 8 | 5 | 360 |
| 3 | Convection grey-zone share | scheme assumes it does ALL convection (no scale-aware reduction) | at 9 km part of the cloud is resolved → double counting or the grid running away | GFS scale-aware SAS / Grell-Freitas reduce scheme mass flux with updraft area fraction (check); IFS keeps full scheme at 9 km | 8 | 6 | 6 | 288 |
| 4 | Convection tuning (entrainment 1.75e-3, trigger, CAPE threshold) | tuned on T170, 32 levels; 9 km has 75 levels | thinner layers and resolved ascent change the parcel test and plume; SA-V 18 Dec: 26 % of convecting columns within 150 km of the storm stop at ~350 hPa (congestus) | IFS re-tunes per resolution cycle (check) | 7 | 6 | 6 | 252 |
| 5 | Cloud water and cloud fraction transport | cld_prog=2 but cld_adv OFF → cloud stays in its column | at 80 km and 20 min clouds barely leave a cell; at 9 km wind moves them 1+ cells in 3-15 min → cloud, radiation and rain in the wrong place | IFS advects cloud water, ice, rain, snow, fraction | 7 | 8 | 7 | 392 |
| 6 | Rain and snow fall | rain leaves instantly to the ground; no drift; no prognostic rain | at 9 km rain drifts ~1 cell while falling; evaporation below cloud base matters for cold pools in storms | IFS prognostic rain/snow with fall speeds | 6 | 6 | 7 | 252 |
| 7 | Sub-grid orography drag (blocking, gravity waves, turbulent form drag) | tofd=0 and gwd off in 9 km run; global uses tofd=1 with 0.5° sub-grid stats | sub-grid height variance must be computed for 9 km cells; the 0.5° statistics would double-count resolved hills. Now OFF entirely → low-level winds over hills too fast? | IFS: sdor etc. recomputed for each grid from ~1 km data | 6 | 7 | 6 | 252 |
| 8 | Land roughness z0 | z0_land 0.1 m (constant) | at 80 km z0 can carry some hill effect; at 9 km should be vegetation-based; affects land wind and the Nivar coastal wind spike | IFS: z0 from land cover; separate orographic part | 5 | 5 | 5 | 125 |
| 9 | Boundary layer | K-profile, implicit, every 252 s (fixed by TRG-3c) | near 9 km the PBL scheme is still valid (big eddies ~1-2 km); main 9 km issue was the time step (GP-1) | IFS same scheme at 9 km | 5 | 3 | 4 | 60 |
| 10 | Surface fluxes over sea (ck, charnock, cd_cap 2.4e-3, gust 1 m/s) | same as global | at 9 km winds in the eyewall are much stronger; drag cap and enthalpy coefficient control intensity (Nivar too deep, Mandous too deep) | IFS charnock + high-wind drag limit; gustiness from convective velocity (check) | 8 | 5 | 5 | 200 |
| 11 | Cloud cover / critical RH | rhc 0.8 in the cover scheme; cld_prog=2 | critical RH stands in for sub-grid humidity spread, which shrinks as cells get smaller | IFS prognostic cloud fraction; resolution dependence of RHcrit (check) | 5 | 6 | 6 | 180 |
| 12 | Radiation | every 2 physics calls (504 s); same scheme | fine at 9 km (3-D effects small); depends on clouds being in the right place (#5) | IFS same, called ~hourly at 9 km | 3 | 2 | 4 | 24 |
| 13 | Land start (INPUT) | soil water and temperature from the 0.7° global run (land_from_global) | 9 km coastline/land cells get coarse soil values; affects land heating and rain over TN | IFS uses its own 9 km land analysis | 5 | 6 | 6 | 180 |
| 14 | Sea surface temperature (INPUT) | sst_hr_storms84 (check its resolution); held fixed (B1 ocean) | storm cold wake ~50-100 km wide is resolvable at 9 km | IFS couples an ocean (B1/B2) | 6 | 5 | 6 | 180 |
| 15 | Dynamics-physics coupling / time steps | dynamics 36 s, physics 252 s, convection 1260 s (TRG-3c) | addressed by GP-1 / TRG-3c | IFS 9 km: one 450 s step for all | 6 | 3 | 3 | 54 |
| 16 | Convective momentum transport (cmt_mf, tau_cmt 6 h) | same as global | at 9 km resolved flow already mixes momentum; tau_cmt 6 h is an 80 km choice | IFS CMT inside the mass flux (check) | 4 | 4 | 6 | 96 |
| 17 | Domain size / lateral edge (75-92E, 5-20.1N dev area) | 206x188 at 9 km | storm centre near the boundary gets global-model steering, not its own | SA-E 17 Dec missed it; SA-S 20 Dec: Fengal starts outside (3.7-4.6N), Gaja 141 km from the east edge | 8 | 6 | 6 | 288 |

## Order of work (highest RPN first, inputs before tuning — the "check the inputs" rule)
1. #1 terrain/coast input (504): get ~1 km terrain (GMTED2010 or SRTM-derived, public) filtered to 9 km, plus a 9 km land mask. Local check first: Ghats height and TN coastline error of the current input vs the 1 km source.
2. #5 cloud advection (392): the switch exists (cld_adv) in the global code; check whether the 9 km dynamics can carry the extra tracers.
3. #2/#3/#4 convection set (360/288/252): turn on tau_ifs with N set from the 9 km spacing, then the grey-zone share. Each is ONE variant per Kaggle job, judged on all R5b criteria with margins vs global.
4. #7 sub-grid drag recomputed for 9 km cells (needs the 1 km terrain from step 1).
5. #10 sea fluxes at high wind; #6 rain fall; #11, #13, #14, #8, #16.
Each step is registered in docs/rootcause.md with its pass test before it runs. TRG-3c is still judged first (Gaja, Fengal tonight).

## Design note #3 grey zone (17 Dec 17:0x, before code; test registered only after SA-4b result, since SA-4a showed the cap already makes 9 km convection too weak and a grey-zone cut works the other way)
Source: GFS scale-aware SAS (Han et al., WRF phys ref SAS_part2.pdf): m_b = (1 - s1)(1 - s2) m_b,org; s1 = 1 - (1/pi)(atan(s_con (Dx - D1)) + pi/2), s_con = tan(0.4 pi)/(D1 - D2), D1 5000 m, D2 1000 m (reconstructed from a garbled extraction - check the printed equation before coding); s2 = resolved w averaged cloud base-top / convective updraft w; also CIN threshold x (1 - s1), detrainment x s1. At Dx 9 km: s1 ~ 0.10, so the grid-size part alone cuts m_b ~10 %; the w part depends on the storm core. Plan: option mf_sa (off = graph unchanged), s2 from the plume's own w_up (tau_ifs code, eq. 6.10) and the regional model's resolved w.

## Design note #6 rain fall (17 Dec 21:4x, before code)
Code now: rain made in a layer falls to the ground in the same physics step, evaporating in the layers below (k_evap / evap_ifs) - so the vertical part (evaporation under cloud base, cold pools) already exists; what is missing at 9 km is the TIME (a 10 km fall at ~5 m/s takes ~30 min) and the DRIFT (30 min x 10-20 m/s = 2-4 cells, more in a cyclone's outer bands). Plan: prognostic rain (and snow) mixing ratio as a tracer, implicit top-down sedimentation as cld_sed (q'(1 + dt V/dz) = q + dt F_in/m) with an IFS-type fall speed (check Cy47r1 Part IV 7.2 for the rain V formula before coding), carried by the regional advection through the same tracer path as cld_adv. It therefore depends on SA-5b (cloud transport) working; registered and coded after the SA-5b 5-storm result. Local screening first: Michaung start, rain-at-ground pattern shift vs instant fall must be 1-4 cells downwind, budget closed to 1e-6.

## Found by SA-V (18 Dec, CPU checks)
- D1 land soil misses cloud-scheme (autoconversion) rain - shared code; fix as an option (off = unchanged), test registered separately.
- D2 autoconversion rain has no below-cloud evaporation - folded into #6 rain fall.
- D3 one-time cloud creation at the first call (~0.08 kg m-2) - minor.
| 18 | Start state: observed vortex not in the 9 km start (0.47 deg global field interpolated) | no vortex initialisation | 9 km spins up a different vortex in 6-18 h (Gaja, Michaung, SA-S 20 Dec) | 9 | 8 | 6 | 432 |

## Design note #18 VI-1 vortex initialisation (20 Dec 04:2x, before code; registered after Sridhar's test-area decision)
Method (as in operational hurricane models, Kurihara et al. 1993 / HWRF vortex relocation): (1) find the start-state vortex near the IBTrACS t0 position (850 hPa vorticity / MSLP minimum within 300 km); (2) split the start fields into environment + vortex with a smoothing filter (disturbance = field - filtered field, inside a radius ~600 km); (3) move the vortex part to the IBTrACS t0 position; (4) if the IBTrACS central pressure is deeper than the start vortex, scale the vortex part (wind and pressure together, hydrostatic/gradient-wind consistent) toward the IBTrACS value, capped at x2; (5) leave everything beyond the radius unchanged. Checks to register: local (CPU) - mass and dry-air conservation of the change, vortex centre at IBTrACS within 1 grid cell, no new extrema outside the radius, 6 physics+dynamics steps finite; then 5 storms on Kaggle paired vs CMB-A, judged by the CMB-1 rules + 6-12 h track error (the spin-up symptom) must fall.

## #3 grey zone - formula settled (21 Dec 18:3x)
The 17 Dec design note's s1 ~ 0.10 at 9 km came from a garbled extraction. The operational GFS code (samfdeepcnv.f, ccpp-physics) uses
sigma = 3.14 (0.2 / eps_b)^2 / A_grid with eps_b (cloud-base entrainment) clamped to 7e-5 ... 3e-4 m-1, Mb x (1 - sigma)^2 only for dx < 15 km.
Our plume's cloud-base entrainment is >= 3e-4 m-1 (entr 1.75e-3 x (1.3 - RH)), so sigma = 0.017 and the factor is 0.966 at 9 km (3 % less
cloud-base mass flux), 0.71 at 3 km, 1 at 80 km. Coded as option mf_gz (default 0). At 9 km the effect is within the noise of every test
so far, so no 9 km GPU test is spent on it; it is switched on and tested with the 3 km model, where it matters.

## #6 rain fall - status 21 Dec
Part 1 DONE (RF-1, option aut_ev): the cloud scheme's autoconversion rain now falls through the column and evaporates below cloud (9-14 % evaporated in the Michaung +48 h test); GPU test held.
Part 2 (fall TIME and DRIFT): needs rain as a prognostic tracer moved by the 9 km dynamics, i.e. the same tracer path as cloud transport (R5_CLDADV / SA-5b). It cannot be checked without the dynamics (this machine cannot run the 9 km dynamics - memory), and it builds on cloud transport, which is held for re-judgement after the start-state fixes. Planned order: VI-1/HR-IC results → SA-5b re-judged → rain tracer (implicit top-down sedimentation as cld_sed, IFS Cy47r1 rain fall speed) → GPU.
