# deep: why the 9 km storms deepen too much after ~24 h (package started 22 Dec 22:08 IST)

## A. What the runs show (CMB-A* baseline, hric, vi1g; 6-hourly maps)  - diagnosis before any test
All from _rain.npz maps, centred on the pressure minimum; lowest level = 30 m; Vt / Vr = azimuthal means.
| Storm, hour | depth hPa (obs total error) | Vt max @ radius | strongest inflow | rain inside 100 km, 6 h |
|---|---|---|---|---|
| Nivar 18 h | 8 | 14 m/s @ 22 km | -6 | 48 mm |
| Nivar 30 h | 21 | 25 @ 22 | -13 | 56 |
| Nivar 48 h | 50 (-36) | 37 @ 22 | **-31** | 134 |
| Mandous 42 h | 30 | 28 @ 37 | -15 | 77 |
| Fengal 60 h | 32 | 29 @ 37 | -15 | 48 |
| VI-1 Nivar 48 h | 7 (+8) | 12 @ 7 | -6 | 38 |
1. Inflow is far too strong. Over 48 storm times at sea with Vt >= 17 m/s the inflow angle (1-3 x radius of max wind) is **33.8 deg** (sd 5.8; Nivar 36-38)
   against 22.6 +- 2.2 deg observed at 10 m (Zhang & Uhlhorn 2012, 1600 dropsondes, 18 hurricanes). At Nivar's peak the inflow is 80 % of the swirl.
2. The core is too small: Nivar's radius of maximum wind is 22 km (2.4 grid lengths) from 18 h on.
3. Core rain is too heavy: ~57 mm/6 h (storm stage) and ~140 (hurricane stage) inside 100 km against ~19 and ~76 inside 50 km in the TRMM
   climatology (R-CLIPER report: 3 and 12 inch/day; read off its text) - 3x and 1.8x.
4. Timing: the tight core forms at 12-18 h and then deepens steadily ~1.2 hPa/h until landfall. The bias is there in EVERY physics variant so far
   (Nivar 48 h: TRG-3c -29, SA-1b -31, SA-4b -33, SA-7 -32, SA-D1 -30, SA-2c -30, SA-5b -38, CMB-A -36, HR-IC -36): terrain, convection cap,
   closure time, hill drag, cloud transport and start winds do not control it -> a common part of the chain.
5. A published model shows the same picture from one cause: in HWRF, cutting the boundary-layer diffusivity to 1/4 raised the peak inflow from 6-9 to 27-33 m/s,
   shrank the radius of maximum wind from 51 to 22 km and deepened the storm from 959 to 925 hPa (Gopalakrishnan et al. 2013, JAS).

## B. Registered 22 Dec 22:10 IST, before running: TCBL column test (hypothesis H1)
H1: in the storm core the boundary-layer mixing depth is cut to the cloud base of the lowest air (option bl_lcl 1, ~100-300 m when RH is
90-97 %), so surface friction stays in the lowest ~100-300 m -> too strong, too shallow inflow -> tight, too deep storm.
Method: the model's own column code (mm2.column, CMB-A* settings, 75 regional levels, sea) used as a single-column tropical-cyclone
boundary layer with the mesoscale terms of Bryan et al. (2017, BLM; eqs 4 and 10): radius 40 km, gradient wind V, dV/dR = -0.8 V/R, V falling
linearly to 0 at 18 km, f 5e-5; T, q held fixed; 12 h; only the boundary-layer momentum tendency is used.
Cases: V 40 and 20 m/s; low-level humidity RH 95 % (core) and 80 % (outer).
Reference limits at V 40: (i) inflow angle at the lowest level 17-28 deg (Zhang & Uhlhorn 2012: 22.6 +- 2.2 at 10 m; Bryan 2017: 23);
(ii) inflow depth (radial wind falls to 10 % of its peak) 0.7-1.5 km (observed / Bryan ~1.1 km); (iii) Km at 500 m 38-101 m2/s
(Zhang et al. 2011 flight data as quoted by Gopalakrishnan et al. 2013).
H1 supported if the current code misses at least two of the three at V 40, RH 95 % and the mixing depth there is < 400 m.
Fix candidate bl_vh 1 (default 0): mixing depth = max(current depth, h_VH), h_VH = height where g/thv1 (thv(z) - thv1)(z - z1) /
[(u-u1)^2 + (v-v1)^2 + 100 u*^2] exceeds 0.25 (Vogelezang & Holtslag 1996 form, as used for hurricane K-profile schemes in the NOAA paper
repository 49013, eq. 16). Fix accepted for a GPU test if: (a) all three limits met at V 40, RH 95 %; (b) trade-wind guard: V 8 m/s
(f only, no curvature), RH 80 %, trade-wind temperature profile with a 550 m mixed layer: mixing depth changes by <= 20 %; (c) unset = bit-identical column output.

### Result 22 Dec 22:11 IST (scripts/regional/tests/t_tcbl.py)
| case | mixing depth m | inflow angle | inflow depth km | Km 500 m |
|---|---|---|---|---|
| V40 RH95, current code | 100 (cloud base 77 m) | 36.1 | 0.51 | 1.5 |
| V40 RH95, bl_vh 1 | 843 | 23.5 | 0.94 | 47 |
| reference | - | 17-28 (22.6) | 0.7-1.5 (1.1) | 38-101 |
H1 SUPPORTED: the current code misses all three limits. The 100 m is the code's hard minimum. bl_vh 1: (a) all three met; (b) trade-wind guard NOT met
(mixing depth 430 -> 602 m, +40 %, limit 20 %; Km at 500 m only 9.4 -> 10.4). -> bl_vh 1 NOT accepted as registered.
5-why (b): the shear depth is applied also where the turbulence is driven by buoyancy and cloud base is the right limit (the P1 fix of 4 Nov).
### Registered 22 Dec 22:11 IST, before running: bl_vh 2
Same shear depth, weighted by the mechanical share of the mixing velocity in the K-profile's own scale, w_s^3 = u*^3 + 7*0.1*k*w*^3 (Troen & Mahrt 1986,
already used in the code): m = u*^3 / w_s^3, w*^3 = B h_VH; depth = h_old + m (h_VH - h_old). No free number. Same limits (a), (b), (c).

### Result 22 Dec 22:12 IST: bl_vh 2 and (c)
V40 RH95: depth 717 m, angle 25.0 (met), inflow depth 0.81 km (met), Km 500 m 26 (limit 38-101, NOT met). Trade guard +2 % (met). (c) unset: identical (0) - met.
-> neither version meets every registered limit: bl_vh 1 fails only the trade-wind depth guard, bl_vh 2 fails only Km at 500 m.
Also found: our trade test column has a true mixed layer of 550 m but the code's cloud base is 430 m (the known 70-100 m low bias noted in mm2 at bl_lcl 2),
so part of bl_vh 1's +40 % is toward the true depth (information; the limit stays as registered).

## C. Registered 22 Dec 22:13 IST, before running: RJ-9 idealised storm, paired (3-D model on this CPU)
Reed & Jablonowski (2011) vortex (r4_cases.py), 9 km, 84 x 84 (756 km, doubly periodic: small, so only the PAIRED difference is used), CMB-A* settings
(dt 36 s, physics 252 s, convection 1260 s, Smagorinsky 0.25), SST 302.15 K, 48 h if time allows (min 30 h). Runs: base, bl_vh 1, bl_vh 2.
Reading at the last common time: H1's importance is CONFIRMED if bl_vh 1 is >= 5 hPa shallower than base and its composite inflow angle (1-3 RMW)
is closer to 22.6 deg; NOT confirmed if < 5 hPa. One start only, so no significance claim.

### Registered 22 Dec 22:33 IST, before running: trade-wind effect check (information for the bl_vh 1 guard miss, does not replace it)
The reason for the guard is the P1 error of 4 Nov (boundary-layer scheme moistening sigma 0.82-0.95, gate <= +1.2 g/kg/day). In the trade column at 12 h:
boundary-layer moisture tendency averaged over sigma 0.82-0.95 for current / bl_vh 1 / 2; bl_vh 1 is harmless there if it changes it by <= 0.3 g/kg/day.

### Result, trade-wind effect check
Boundary-layer moistening sigma 0.82-0.95: current 5.25, bl_vh 1 5.67 (+0.42, limit 0.3: NOT met), bl_vh 2 5.27 (+0.02, met) g/kg/day (the high absolute value is the
fixed, artificial profile). Current code's depth vs core humidity at V 40: RH 95 % 100 m, 90 % 189 m, 85 % 307 m; bl_vh 2: 717 / 772 / 808 m with Km(500 m)
26 / 35 / 41. So bl_vh 2 is the version that leaves the trades alone; its only miss is Km at RH 95 % (26 vs 38).

## D. FMEA of the storm-energy chain (sizes for a 50 hPa storm; _tmp/pi.py, V^2 scaling with Emanuel-type potential intensity)
| # | Item | Code now | Size / sign if corrected | S O D RPN |
|---|---|---|---|---|
| 1 | Boundary-layer mixing depth in the core | cut to cloud base, floor 100 m (bl_lcl 1) | published quarter-diffusivity case: 34 hPa (959 vs 925); ours is even less mixed (Km 1.5 vs 50) | 9 9 8 **648** |
| 2 | Below-cloud rain evaporation of cloud-scheme rain (RF-1, held) | none | 9-14 % of that rain; size in hPa not estimated; weaker storm | 5 7 6 210 |
| 3 | Fixed sea temperature, no cold wake | fixed SST | -13 hPa per 1 K of core cooling; needs the wake size for these storms (not found out here) | 6 7 5 210 |
| 4 | Convection / grid-scale split (cap 2150, no scale factor) | see A4 | variants moved Nivar 48 h by <= 7 hPa | 6 4 5 120 |
| 5 | Drag cap at the wrong height (SF-1, cd_cap10) | Cd10 3.0-3.4e-3 above 35 m/s | the fix RAISES the ceiling: +12 hPa deeper -> not a cure; do it after #1 | 5 8 3 120 |
| 6 | No dissipative heating | absent | adding it: +24 hPa deeper (ceiling) -> its absence hides part of the error; add only after #1 is right | 5 9 5 225 (opposite sign) |
| 7 | Rain/cloud weight not in the dynamics | absent | 4.6 kg/m2 = 0.45 hPa of weight at 20 mm/h; small | 3 9 5 135 |
| 8 | Horizontal diffusion | Smagorinsky cs 0.25 (mixing length 2.25 km) as WRF | not low against WRF practice; not tested | 5 3 5 75 |
| 9 | Exchange coefficient Ck | 1.2e-3 with height factor, met SF-1 | -5 hPa per 10 % | 4 2 3 24 |
5-Why: storms too deep -> core spins up too tight and too fast -> friction inflow 1.5x too steep and 2x too shallow -> stress is not mixed above ~100 m ->
the mixing depth is capped at the cloud base of the lowest air, and storm-core air is nearly saturated so that cloud base is ~80-300 m -> the cap (P1 fix, 4 Nov) was
designed for trade cumulus and has no exception for shear-driven layers. Same mechanism explains why VI-1 storms over-deepen less: they start without a moist core (in part; not tested).

## C. result: NOT DECIDED (test design too weak)
Both runs reached only 15 h (260 s of CPU per 3 model hours, shared lock; machine restarted). The weak analytic storm is still settling: base 1006.5 / bl_vh 1 1006.6 hPa,
inflow angle 16.2 / 13.4 deg. The registered minimum (30 h) was not reached -> no reading. A stronger start in a smaller box is needed on this machine.

## C2. Registered 23 Dec 03:41 IST, before running: RJ-9b, hurricane-strength start
As C, but 64 x 64 (576 km), pressure drop 3500 Pa and size 120 km (instead of 1115 Pa / 282 km), 24 h, base / bl_vh 1 / bl_vh 2, one lock slot each. Reading at 12-24 h (mean of 3-hourly
outputs): importance CONFIRMED if the fix gives (i) inflow angle nearer 22.6 deg by >= 5 deg and (ii) pressure minimum >= 5 hPa shallower at 24 h; if only (i): the inflow
mechanism is confirmed in 3-D but its effect on depth is not. One start: no significance claim.

## E. Corrections after the independent review (docs/agents/review_bl.md), 23 Dec 04:00 IST
- "The cap is THE cause" is too narrow: the fault is the cap together with almost no mixing above it (review C2). The angle is near normal below 17 m/s of swirl and
  grows with it (24-29 at 12-22, 32 at 22-30, 39 above 30), so this error is an AMPLIFIER of a strong storm; what starts the tight core at 12-18 h is open (section G).
- The 34 hPa in the FMEA is NOT our expected size: Bryan (2012, abstract) finds maximum intensity not controlled by the vertical mixing length. FMEA row 1: size unknown.
- New runs: HR-IC over-deepens Mandous too (21-29 m/s core at 24-36 h, radius 22-37 km, inflow 11-17 m/s) - same picture from the detailed start.

## F. Registered 23 Dec 04:00 IST, before running: bl_vh 3 (keep the cloud-base cap, repair the shear mixing above it)
K = l^2 (S^2 - max(N^2, 0))^(1/2) where positive, 1/l^2 = 1/(k z)^2 + 1/l_inf^2, l_inf 75 m (Bryan et al. 2017 eq 1-2, value from Bryan 2012); N^2 = a N_m^2 + (1 - a) N_d^2 with the
model's own cloud fraction a, N_m the moist value in saturated air (Durran & Klemp 1982 leading term; condensate-loading term left out, stated). max(N^2, 0): only SHEAR mixes here, buoyant cloud
layers stay with the cumulus schemes (selective, my choice, no number). Applied as max(existing K, this K), sea and land, not inside the stable boundary layer (sbl_ifs keeps it).
Checks (t_tcbl.py extended; each limit fixed now):
(a) V 40 core column (surface RH 95 %, saturated above cloud base, a = 1): angle 17-28, inflow depth 0.7-1.5 km, Km(500 m) 38-101; (a') same with 90 % (saturated above);
(b) trades 8 m/s: mixing depth unchanged by construction; boundary-layer moistening sigma 0.82-0.95 changes by <= 0.3 g/kg/day (as before); (b') the 4 Nov gate itself is a 3-D global average (<= 1.2) - cannot be run here, listed for the 80 km test;
(c) TN land day column (mixed layer 1500 m, 5 m/s, a dry) and night column (stable, 10 m/s jet at 300 m): Km below 2 km changes by <= 20 % (mean absolute, layer-weighted);
(d) evaporation at V 40 changes by <= 15 % against the current code (information if exceeded: more fuel); (e) unset identical.

### Result 23 Dec 04:01 IST, bl_vh 3
| check | value | limit | |
|---|---|---|---|
| (a) core RH 95 %: angle / depth / Km 500 m | 22.9 deg / 1.23 km / 68 (code now 36.4 / 0.51 / 1.4) | 17-28 / 0.7-1.5 / 38-101 | met |
| (a') core RH 90 % | 23.0 / 1.22 / 68 (now 32.1 / 0.60 / 2.6) | same | met |
| (b) trades: moistening change | -0.15 g/kg/day | 0.3 | met |
| (c) TN land day / night Km change | 0 % / 31 % | 20 % | night NOT met |
| (d) evaporation at V 40 | +10 % (RH 95), +4 % (RH 90) | 15 % | met |
NOT accepted. 5-why: at night the 10 m/s jet has Ri 0.25-1; Bryan's form still mixes there (stops at Ri 1), ours is nearly off -> a change of the CLEAR-air mixing, which was not the fault.
The fault is the missing mixing in the CLOUDY layer above the cap (IFS: cloud base limits only the dry part). Note: without cloud (fraction 0) bl_vh 3 hardly helps (34 deg) - it works through the moist stability.
### Registered 23 Dec 04:01 IST, before running: bl_vh 4
As bl_vh 3 but only for the cloudy part: K = max(existing, a l^2 (S^2 - max(N_m^2, 0))^(1/2)). Clear air is then unchanged by construction. Same limits (a)-(e), plus (f) partial cloud a = 0.5: angle <= 28 deg.

### Result 23 Dec 04:02 IST, bl_vh 4: ALL registered limits met (LATER WITHDRAWN, see section I: it does not reach the 3-D storm)
(a) core RH 95 %: 23.4 deg / 1.23 km / Km 67; (a') RH 90 %: 24.5 / 1.07 / 65; (b) trades, (c) land day and night: unchanged (0; clear columns by construction); (d) evaporation +9 % / +2 %;
(e) unset identical (0); (f) half cloud: 26.0 / 26.2 deg, Km 42.
Limits of this evidence: it works only where the model's own cloud fraction is large between 100 and 1000 m in the core - never saved from a 9 km run; my trade column has cloud 0, real trades have some.
Code comments: bl_vh 1-4 all in mm2.py; option value 4.

## G. What triggers the tight core at 12-18 h? (23 Dec 04:03 IST)
**G1 (observation, information; _tmp/trig.py logic = 6-h rain in single 9 km cells vs azimuthal wind inside 60 km, sea times).** In 13 storm runs (CMB-A*, HR-IC, VI-1) the first cell-scale rain
burst (>= 100 mm in 6 h in one 9 km cell) came BEFORE or WITH the first tight core (12 m/s azimuthal mean inside 60 km) in 11 of 12 runs that formed a core (exception VI-1 Michaung: core 30 h, burst
36 h, 96 mm at 24 h); the 13th (VI-1 Gaja) had neither. Bursts reach 120-330 mm/6 h in depressions of 25-30 kt. VI-1 delays the burst by 6-36 h and the core with it: that is how it "fixes" the depth.
The burst is in all 8 physics variants of Nivar (12-18 h); weakest and latest with the slower closure SA-2c. Order in time is not proof of cause.
**G2 (code).** Our deep scheme's cloud-base mass flux is capped at 0.3 x 2150 Pa / (g x 1260 s) = 0.052 kg m-2 s-1 (conv_mf, mf_cap 0.3, mf_capdp 2150, conv_every 5): about 0.052 x 0.018 = 9e-4 kg m-2 s-1,
i.e. 3-4 mm/h of rain at most (more with entrainment). The IFS package in this repo (ifs_phys.py line 209, eq. 6.70) allows a Courant number of 3 per layer and 2 kg m-2 s-1.
Hypothesis T1: once the depression's moisture convergence exceeds the capped scheme, the column saturates and all further rain is made by the GRID (no limit, single cells) -> burst -> heating on 1-2 cells -> tight core.
### Registered 23 Dec 04:03 IST, before running: CAP-1 forced-column test
Model column (sea, 75 levels, CMB-A* settings, dt 252 s, convection every 5 calls), T and q free, wind 10 m/s fixed, prescribed ascent (sine in pressure, 950-150 hPa) whose moisture convergence is F = 1, 3, 6, 12 mm/h;
24 h, scores over 12-24 h: share of rain made by the deep scheme, column saturated fraction. T1 SUPPORTED if at F = 3 mm/h (tropical-storm mean, R-CLIPER 3 in/day) the present scheme's share is < 50 % and at 6 mm/h its rain
no longer grows (within 20 % of its F = 3 value), while phys_ifs (cfg _cmb1_ifs) keeps >= 50 % at 6 mm/h. NOT supported if the present scheme's share stays >= 50 % at 6 mm/h.

### Result 23 Dec 04:05 IST, CAP-1: T1 NOT SUPPORTED as registered (hand-over to the grid is real, but the cap is not shown to be its cause)
Share of rain made by the deep scheme (12-24 h) at forcing F: present scheme 93 % (0.5 mm/h), 64 % (1), 39 % (2), **30 % (3)**, 20 % (6); its own rain 0.59 -> 1.30 mm/h. phys_ifs: 30, 17, 9, 9, **7 %**.
F = 12 mm/h went non-finite in both (my fixed-ascent forcing, no wind response): not used.
- met: < 50 % at 3 mm/h. NOT met: the scheme's rain still grows 31 % from 3 to 6 mm/h (limit 20 %), and phys_ifs, which has a 10 x looser limit, keeps 7 % instead of >= 50 %.
- 5-why: the forced ascent cools and moistens the column faster than either scheme dries it; once saturated the grid condenses at once and without limit. Loosening the cap alone would not help (next lines).
- Consequence (information): the queued full-IFS runs should NOT be expected to stop the cell-scale bursts; in this column the IFS package hands over even earlier.
### Registered 23 Dec 04:05 IST, before running: CAP-2 (what moves the hand-over?)
Same column, one change each: mf_cap 3 (cap 10 x looser), tau_deep 1200 s (faster closure), entr 0.9e-3 (half the mixing), aut_ev 1. A lever is "effective" if the scheme's share at F = 3 mm/h rises from 30 % to >= 50 %.

### Result, CAP-2: NO lever is effective
Share at F = 3 mm/h: base 30 %; mf_cap 3 30 % (identical output: the cap does NOT bind here -> G2's cap hypothesis is cleared); tau_deep 1200 s 31 %; entr halved 32 %; aut_ev 30 % (identical:
in a saturated column all grid rain is direct condensation, so the held rain-evaporation test RF-1 cannot act on it).
So at 9 km any depression with more than ~1.5 mm/h of moisture convergence rains through the grid scale, whatever the convection settings. What limits a single saturated grid cell is then only the dynamics,
horizontal mixing, and the cooling/drag of falling rain - which our grid rain does not have (it reaches the ground in the same step, evaporates only below 80 % humidity, and has no weight). That is the open trigger candidate T2 (package tracer builds the prognostic rain).

## H. GPU cause test BLV-1, Mandous (23 Dec 09:30 IST; reading as registered in rootcause.md 23 Dec 03:55): **SYMPTOM ONLY** (Nivar still to come)
| CMB-A* vs + bl_vh 1, sea times with Vt >= 17 (13 each) | base | bl_vh 1 |
|---|---|---|
| inflow angle 1-3 radii | 29.6 | **22.8** (observed 22.6) |
| pressure at 48 h (observed 995) | 974 | 973 |
| depth against surroundings 36 / 48 / 60 h | 25 / 27 / 23 | 26 / 28 / 23 |
| core rain inside 100 km, 30-48 h, mm/6 h | 52 73 77 59 | 63 86 92 77 |
The option reaches the storm and repairs the inflow completely (-6.8 deg, limit 5), but the depth does not change (limit 5 hPa). **My root-cause claim (boundary-layer mixing -> over-deepening) is refuted for Mandous.**
What stands: a real defect with a repair (bl_vh 4) for wind structure; it is not the cause of the depth. The core rain is HIGHER with the repair, so the depth follows the heating, not the inflow angle.

## I. Next: what limits the heating? Registered 23 Dec 09:30 IST, before running
**CAP-3** (information on package ifs2's corrected scheme, its branch as of a1f62fcae, column of CAP-1): share of rain made by the scheme at F = 3 mm/h with phys_ifs 2 (its config). "Takes the core rain back from the grid" if >= 50 %.
**CAP-3 result: 48 % (limit 50) -> just NOT met**, but far better than the present scheme: share 92 / 84 / 75 / 48 / 32 % at 0.5 / 1 / 2 / 3 / 6 mm/h (present 93 / 64 / 39 / 30 / 20; phys_ifs 1: 30 / 17 / 9 / 9 / 7);
saturated part of the column at 2 mm/h 17 % instead of 57 %. WARNING for package ifs2: at F = 6 mm/h the column cooled 38 K at 500 hPa in 24 h (present scheme -1 K). My forcing cannot respond
(fixed ascent) and my harness counts the cloud scheme's condensation in q_adv, so this may be my artefact - to be checked before a GPU run.

**C2 result: stopped, NOT DECIDED.** GPU test BLV-1 answers the depth question on a real storm. State when stopped (12 / 15 h): base 990.2 / 993.6 hPa, 30.1 / 30.2 deg; bl_vh 4 989.2 / 990.2 hPa, 30.7 / 26.3 deg.
**bl_vh 4 does not reach the 3-D storm (information, from the saved states).** Below 60 km radius the model's cloud fraction is 0.10 at 100-600 m and 0.60 at 600-1500 m although humidity is 91-94 % and 100 %;
at 60-150 km it is 0-0.12. The missing mixing sits at 100-600 m, where the option is multiplied by ~0.1. My column check assumed cloud 1 (and 0.5): the assumption was wrong. -> bl_vh 4 WITHDRAWN as candidate.
bl_vh 2 does not need cloud: 24-25 deg at RH 85-95 %, trades +2 % depth, +0.02 g/kg/day; it misses only Km(500 m) at RH 95 % (26, limit 38). It remains HELD; Sridhar's / the main session's choice.

## J. Where this leaves the root cause
1. REFUTED as cause of the depth: boundary-layer mixing (BLV-1 Mandous). Cleared in the column: the convection cap, closure time, entrainment, rain evaporation aut_ev. Cleared by runs: terrain, hill drag, start winds.
2. SHOWN: a burst of single-cell grid-scale rain precedes or accompanies every tight core but one; the present deep scheme hands over to the grid at ~1.5 mm/h, about half of an average tropical storm's core rain.
3. LEAD CANDIDATE, not proven: grid-scale rain takes over the core, with 100-400 mm/6 h in single cells and no fall time, weight or cooling. Falsified if a run that moves core rain back to the scheme, or spreads it (rain as tracer),
   removes the bursts and the 48 h depth does not change by >= 5 hPa.
4. Unknown: actual cold wake of these storms; core humidity/temperature of the 9 km runs (never saved in 3-D).

## K. GPU tests, ranked by expected gain per GPU hour (each: CMB-A* command + the change; same start and length as its CMB-A* run; Nivar and Mandous first, ~2 h per test)
1. Rain as a moving tracer (package tracer): add `R5_RAINP=1`. 2. Corrected IFS convection (package ifs2): config `cand2_d10_sshr_cmb1_ifs2.json`, after the 38 K check.
   Suggested reading for both (fix before the run): SUPPORTED if the largest 6-h cell rain at 6-30 h falls below 100 mm AND 48 h depth is >= 10 hPa shallower; heating cause refuted if the bursts vanish and the depth changes < 5 hPa.
   The queued phys_ifs 1 runs (tn-ifs-*) are expected NOT to help: the scheme's share is 7-30 %.
3. tn-rf1-* (aut_ev, 5 held jobs): drop; the option changes nothing in a saturated column and R5_RAINP replaces it.
4. bl_vh 2 (inflow repair, wind structure): only after the depth is fixed, with the 4 Nov gates in the 80 km model. 5. cd_cap10 and dissipative heating: last; both deepen the storm.
Save in every run: 3-D T, q and cloud inside 200 km at 24 and 48 h, or the next 5-why is blind again.

## Sources (read through a summary tool, not page by page)
Zhang & Uhlhorn 2012 abstract: https://scholarship.miami.edu/esploro/outputs/journalArticle/Hurricane-Sea-Surface-Inflow-Angle-and/991031648013602976 ; Bryan et al. 2017: https://repository.library.noaa.gov/view/noaa/16163/noaa_16163_DS1.pdf ;
Bryan & Rotunno 2009: https://www2.mmm.ucar.edu/people/rotunno/Papers/Bryan-Rotunno2009b.pdf ; Gopalakrishnan et al. 2013: https://www.aoml.noaa.gov/wp-content/uploads/2019/09/Paper2_jas-d-11-0340.1.pdf ;
PBL depth formula: https://repository.library.noaa.gov/view/noaa/49013/noaa_49013_DS1.pdf ; R-CLIPER: https://www.nhc.noaa.gov/jht/final_rep/R-CLIPER_final.pdf . Emanuel-type scaling and Durran & Klemp 1982 not opened (the latter via review_bl).

## CORRECTIONS 23 Dec 09:59 IST (details in ifs_why.md)
- "phys_ifs 1 runs are expected NOT to help" was WRONG for Nivar (48 h error 0.5 hPa). A column with prescribed ascent cannot forecast a storm.
- The 38 K cooling with v2 and the NaN at 12 mm/h were my test's unstable vertical advection. Corrected CAP-3: v2's share at 3 mm/h 65 % (limit 50) -> MET.
