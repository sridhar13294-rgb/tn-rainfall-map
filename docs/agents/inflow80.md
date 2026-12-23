# Why the 80 km model loses the storm inflow in the first 3-12 h

## Read before registering (facts from code and config, no run)
- Digital filter: OFF in the storm configuration (dfi_off 1; Model.dfi returns the state unchanged) and save 0 has the full inflow → it cannot be the cause. Ruled out by code.
- Horizontal damping: 4th-order (order 2 in n(n+1)), e-folding 3.6 h at wavenumber 170 → at wavenumber 80 (wavelength 500 km) about 73 h, at 40 about 1100 h. Ruled out by arithmetic for a 300-km inflow in 3-12 h; tested once in the forward runs anyway.
- Time step 20 min, semi-Lagrangian, off-centring 0.05; physics called once per step (compose_equations).
- Convection: own mass-flux scheme with fixed closure time tau_deep 2400 s; cloud scheme starts with zero cloud water.

## FMEA (my scores before any test)
| # | Candidate | Why it could kill the inflow | S O D RPN |
|---|---|---|---|
| H1 | Convective heating too weak or too low in the first hours | in the tropics ascent lives only on heating (weak temperature gradients): without it the layer cools, and gravity waves remove the divergence within 300 km / 50 m/s = 1.7 h | 9 8 6 432 |
| H2 | Heating profile (too low/shallow top) of the present scheme against full IFS convection | same, by height; new 9 km evidence on Nivar | 9 6 7 378 |
| H3 | Boundary-layer friction / shallow mixing | friction drives part of the inflow; too shallow layer loses the inflow above 925 hPa | 7 6 6 252 |
| H4 | Start imbalance from relocation / vertical interpolation (levels, terrain) | unbalanced mass and wind adjust by gravity waves in the first hours | 6 5 5 150 |
| H5 | Condensate spin-up: first condensation fills cloud water | delays rain, not heating | 3 7 4 84 |
| H6 | Time step / off-centring damping of divergent modes | 5 3 5 75 |
| H7 | Horizontal damping | 5 1 3 15 |
| H8 | Digital filter | 5 1 1 5 |

## Registered 23 Dec 09:33 IST, before computation
**A. Stored T170 data (20 min), 5 storms, 300 km circle, 0-12 h.** Ascent at 500 hPa from the mass inflow below 500 hPa; layer-mean temperature change 600-300 hPa; adiabatic cooling by that ascent; heating the run really had (Q = temperature change + cooling - inflow of heat through the edge).
H1 supported if in Nivar, Michaung and Mandous the run's Q over 0-3 h is <= 70 % of what the hour-0 ascent needs AND the ascent falls while the upper layer cools. Not supported if Q >= 90 %.
Control: 30 random sea circles away from storms: is it a storm fault or everywhere?
**B. Semi-prognostic test (physics only, dynamics frozen): current scheme and full IFS convection on the SAME stored T170 states** (hour 0 and 3-hourly to 24 h). Reported: heating profile averaged over 300 km, column heating, share above 500 hPa.
H2 supported if at hour 0-6 IFS gives >= 1.3 x the current scheme's column heating, or >= 1.3 x its heating above 500 hPa, in at least 2 of the 3 storms.
**C. Forward runs on this machine (coarser grid if needed, 12 h, Mandous; then Nivar):** base; IFS convection; no surface stress in the storm region is not physical, so H3 by bl_vh 1; H6 by 10 min step; H7 by diff_x 10; H4 by storm=None (no relocation).
Measure: mean radial mass inflow through 300 km, ground-500 hPa, at 6-12 h relative to hour 0, and rain. A candidate "restores" the inflow if it closes >= 40 % of the drop of the base run. The base must first show the drop on the coarser grid (<= 75 % of hour 0), otherwise that grid is no use.

### Registered 23 Dec 15:57 IST, before computation
**D. Start smoothing.** The start columns are less often saturated than ERA5 0.25 deg (seen above: 20 / 0 / 38 % of columns against 60 / 9 / 73 %, Nivar / Michaung / Mandous). Test: current physics (frozen dynamics) on the hour-0 T170 columns of today's start and of the ana_hr start.
Supported as a cause if ana_hr raises the hour-0 rain by >= 30 % in at least 2 of the 3 storms.
**E. Inflow by height.** Mean radial wind at 300 km by level, hour 0 against 6-12 h (stored T170 data). "Shallower, not weaker" if the mass inflow below 500 hPa keeps >= 85 % while the 925-700 hPa part loses >= 30 %.
Local forward runs (C): T85 on this machine was killed for lack of memory; T42/T63 cannot hold a 300 km storm. C is therefore NOT run locally and goes to the GPU proposals.

## Results (23 Dec 16:14 IST)
**Correction of my own finding (gaja.md).** "The inflow falls to 55-60 % of ERA5 within 3-12 h in Nivar, Michaung, Mandous" was too simple. It mixed single-time ERA5 values, and the run's own ascent at 500 hPa does not fall in Michaung or Fengal (it rises).
What holds: a FIRST-DAY deficit. Storm rain within 300 km, T170 / ERA5 (mm/day; day ends 03 UTC; ERA5 rain is itself a model product, days available for 3 storms):
| | first day | second day | third day |
|---|---|---|---|
| Nivar | 26 / 58 (45 %) | 52 / 47 | 91 / 70 |
| Michaung | 27 / 42 (64 %) | 59 / 60 | 57 / 68 |
| Fengal | 42 / 40 | 57 / 39 | 94 / 50 |
Later the run rains as much as or more than ERA5, so this is a slow start, not a permanent weakness.

**A. Ascent and heating: H1 as registered NOT supported (1 of 3).** Heating between 600 and 300 hPa in 0-3 h against what the hour-0 ascent needs: Nivar 68 % (ascent 428 → 174 hPa/day by 6 h, layer cools 0.4-0.5 K), Mandous 90 %; Michaung starts with almost no ascent (48 hPa/day), so the ratio says nothing.
Control circles over open sea are too noisy to read.

**E. Inflow by height: not simply "shallower".** Mass inflow through 300 km, 6-12 h against hour 0:
| | total below 500 hPa | 940-700 hPa | below 940 hPa |
|---|---|---|---|
| Nivar | 0.63 | 0.26 | 1.68 |
| Michaung | 1.77 | 1.05 | 2.12 |
| Mandous | 0.60 | 0.57 | 1.47 |
| Fengal | 1.86 | 0.48 | 1.60 |
| Gaja | 0.60 | 0.73 | 2.34 |
In every storm the lowest layer's inflow GROWS 1.5-2.3 x, while in 4 of 5 the inflow at 940-700 hPa falls by 27-74 %. Two things at once: the deep inflow that heating must sustain fades, and friction feeds a layer that is too thin (same fault as review_bl.md).

**B. Would the full IFS convection cure it? No: H2 NOT supported.** Same stored states, dynamics frozen. (Test sound: the current scheme gives 0.96 x the run's own rain, corr 0.97.) Total heating relative to the current scheme:
| | v1, 0-6 h | v2, 0-6 h | v1, 12-24 h | v2, 12-24 h |
|---|---|---|---|---|
| Nivar | 0.76 | 0.94 | 0.78 | 1.54 |
| Michaung | 0.51 | 0.58 | 0.57 | 0.88 |
| Mandous | 0.87 | 1.53 | 0.56 | 1.26 |
| Fengal | 0.30 | 0.92 | 0.29 | 0.77 |
| Gaja | 0.79 | 1.12 | 0.56 | 1.29 |
v1 heats LESS than the current scheme in every storm: it would make the slow start worse. This is an independent third sign, on real storm columns of the 80 km model, that v1 is a general brake (package deep, ifs_why.md).
v2 reaches the registered 1.3 x in one of the three storms only. Limit of the test: frozen states made by the current scheme; v2's moisture-advection term is zero here.

**D. Start smoothing: SUPPORTED, the leading cause.** Same physics, hour-0 columns of today's start against the ana_hr start (ERA5 0.25 deg, 37 levels), rain within 300 km (mm/h; convective part in brackets):
| | today | ana_hr | ratio |
|---|---|---|---|
| Nivar | 0.61 (0.34) | 1.60 (1.52) | 2.6 |
| Michaung | 0.46 (0.19) | 1.21 (1.12) | 2.6 |
| Mandous | 0.27 (0.09) | 0.89 (0.85) | 3.3 |
| Fengal | 0.73 (0.65) | 0.90 (0.88) | 1.2 |
| Gaja | 2.07 (1.07) | 3.28 (1.81) | 1.6 |
Limit was 1.3 x in 2 of 3: met in 3 of 3. The convection scheme hardly fires on today's start and fires at once on the detailed one. Mechanism: the start library has 13 levels and 1.5 deg; that smooths the moist, unstable layers and the saturated columns
(saturated somewhere: 20 / 0 / 38 % of columns today against 60 / 9 / 73 % in ERA5 0.25 deg for Nivar / Michaung / Mandous). Whether the levels or the horizontal smoothing matters more was not separated.
NOT shown: that this lasts. One frozen moment is not a forecast; the extra rain could be a short burst. Only a forward run tells.

**C. Forward runs: not done.** T85 ran out of memory on this machine.

## FMEA after the tests
| Candidate | Status |
|---|---|
| Smoothed start (added, D) | leading; fits all 5 storms; needs a forward run |
| H3 too thin friction layer | real, shapes the inflow by height; its effect on the first-day rain untested |
| H1 heating too weak at the start | true as a symptom (rain 45-64 % of ERA5 in Nivar and Michaung); the registered heating test met only in Nivar |
| H2 convection scheme | not the cause; v1 would worsen it |
| H4 relocation imbalance | open: it moves the low and the wind by one offset; bc's reloc_vo 3 tests it |
| H5 condensate spin-up | open, minor: the early moisture budget misses 2-4 mm per 6 h in three storms |
| H6 time step, H7 damping | H7 ruled out by arithmetic; H6 untested, low |
| H8 digital filter | ruled out: it is off |

## Smallest global-only GPU tests (no 9 km run; 48 h; one variant per job)
1. **Nivar with ana_hr** (R5_GANA=<hric_fields.npz>), control on disk. Nivar has the largest deficit. Reading set now, storm rain within 300 km, hours 0-21: SUPPORTED if it rises from 26 to >= 42 mm/day (half the gap to ERA5's 58) and the 940-700 hPa inflow at 6-12 h is >= 0.6 x hour 0 (now 0.26);
   REFUTED if rain stays < 32. Guard: hours 21-45 not above 1.5 x ERA5 (71 mm/day).
2. The same run is already part of the Gaja placement test (gaja.md): do **Gaja with reloc_vo 3 + ana_hr** second, so both faults are read from two jobs.
3. Only if 1 fails: Nivar with bl_vh 2 (friction layer).
Do NOT spend GPU time on IFS v1 in the global model for this fault.

## Should the global model get the same IFS convection? (one combined model)
- In principle yes: the user's rule is one physics package at every scale, and the closure time of the IFS scheme already depends on grid size. But the order matters:
  (1) v1 must not go in anywhere until starvation is excluded (tests IFSBL and IFS2-G are registered). (2) v2 first has to pass on the 9 km. (3) Then it goes into BOTH models together, never one alone: a 9 km run fed by a different physics gets different humidity and heating at its edge.
- History against a quick switch: the package was parked on 12 Nov for a day-1 rain spin-up and cooling (850 / 700 hPa day-2 bias -1.14 / -1.04 K, limit 0.6). The code has been corrected since, so those numbers must be measured again.
- The spin-up seen then may partly have been THIS fault (the same smoothed start library). Test the scheme on a good start before judging it.
- Exams it would have to pass, in order of cost, each against the present global model:
  a. local column and budget checks; b. day-1 rain and evaporation within 15 % of ERA5, day-2 850 and 700 hPa bias <= 0.6 K (12 Nov rule);
  c. boundary-layer moistening at sigma 0.82-0.95 <= 1.2 g/kg/day (4 Nov gate); d. z500 exam day 1 / 5 / 10 not worse beyond its tolerance; e. storm set: track, and pressure within +-5 hPa (Rule 1; the present model fails this gate itself);
  f. storm forming (genesis) not lower; g. Tamil Nadu rain within its gate; h. 75-level stability run.
  Current limits must be copied from docs/rootcause.md at registration, not from this list.
Scripts: docs/agents/rain/{ia,ib,ib2,ic,id,ie,if,fw}.py.
