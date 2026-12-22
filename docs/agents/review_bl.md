# Independent review of package deep's root-cause claim (reviewer: package rain)
Claim: "the boundary-layer mixing depth is cut to ~100 m in the storm core by the cloud-base cap (bl_lcl 1) -> too strong inflow, too tight core, over-deepening."

## Registered before computation (23 Dec 03:44 IST). Aim: refute.
Known when registering: deep's numbers (docs/agents/deep.md on agent/deep) and the abstracts/papers listed below; none of my own results.
**V (my tool is valid).** Own column code (numpy, written from Bryan et al. 2017 eqs 4, 10, 15, 16 and their K scheme eq 1: l_inf 75 m; R 40 km, V 40 m/s falling to 0 at 18 km, dV/dR -8e-4, f 5e-5, theta 300 K + 5 K/km, no heat flux)
must give their single-column result: surface inflow angle 23 +- 4 deg, inflow depth 1.1 +- 0.25 km. If not, my column results do not count.
**C1 (inflow).** The model's K-profile re-coded by me, with the cap at the cloud base of the lowest air. Refuted if at V 40 and near-surface RH 90 % the angle with the cap is within 5 deg of the uncapped one. RH sweep 80-98 %: state from which RH the cap matters.
**C2 (is it the cap?).** Same cap, but the free-air mixing changed to Bryan's (l_inf 75 m, MOIST stability in saturated air) instead of ours (30 m, dry stability). If this alone brings angle and depth to within the reference ranges, the cap is not THE cause (weakened: two candidates).
**C3 (more inflow or only a thinner layer?).** Column-integrated inward mass transport, capped / uncapped. If within +-20 %, the "too strong inflow" is the same air in a thinner layer, and "over-deepening" does not follow from C1.
**C4 (tight core).** Own axisymmetric boundary-layer model (radius-height, fixed pressure field, 9 km cells): cap vs uncapped. "Tight core" supported if the peak updraft moves inward by >= 9 km or its strength rises >= 20 %.
**C5 (real storms).** From the stored 9 km maps: if the cap is the cause, the inflow angle at a given swirl must be the same high value in VI-1 and HR-IC as in CMB-A* (same boundary-layer code). If VI-1 has normal angles (within 5 deg of 22.6) at the same swirl, the claim is weakened.
  Also depth change per 6 h against inflow angle within storms: does the angle grow before the deepening, or with it?
**C6 (depth over real fields).** Mixing depth from the code's formula on T170 columns (no 9 km humidity was saved) at 24-48 h: storm core, outer storm, trade-wind sea, TN land day and night. "~100 m in the core" confirmed if the median within 100 km of the centre is <= 200 m.
**Verdict rule.** Supported: C1, C3 or C4, C5, C6 all in favour and C2 does not remove it. Weakened: C1 and C6 in favour but any of C2-C5 against. Refuted: C1 or C6 against.

## Results (23 Dec 03:54 IST)
**V tool check.** First attempt NOT met (31 deg, 0.61 km): I held temperature fixed, the paper lets it mix. Corrected to the paper's set-up (limit unchanged): 21.8 deg, 1.04 km (paper 23, 1.1) → met.

**C1 inflow: in favour of the claim.** Column, V 40 m/s: capped / uncapped surface angle 25.6 / 17.7 (RH 80 %), 28.1 / 18.0 (90 %), 29.6 / 18.0 (95 %); inflow depth 590-690 m / 1.2-1.4 km.
My capped value is lower than deep's 36 deg. The cap matters at EVERY humidity from 80 % up, not only in nearly saturated air. Uncapped, the code over-mixes (K at 500 m 124-137 m2/s; flight data 38-101).

**C2 is it the cap? AGAINST: there is a second, equal partner.** Keep the cap and only change the free-air mixing above it (ours: 30 m length, sharp dry stability cut 1/(1+10 Ri)^2) to Bryan's form (75 m, moist stability):
angle 20.9, depth 1.2 km, K(500 m) 67 at RH 90 and 95 % → all in range WITH the cap at 100-194 m. Neither half alone does it (moist only 26, length only 25-27).
So the fault is "no mixing above a shallow cap", i.e. cap AND too weak mixing above it. The existing option fa_ltg (length 30 m) does not cure it (axisymmetric test 33.5 deg).

**C3 more inflow or a thinner layer?** In the column the capped layer carries 0.84-0.91 of the uncapped inward mass → by itself AGAINST. But the column has no radial structure; see C4.

**C4 tight core: in favour, and stronger than deep showed.** Axisymmetric boundary layer over a FIXED pressure field, 9 km cells, core RH 92 % (cap 148 m):
| V, radius | version | angle 1-3 radii | peak inflow m/s | mass inflow at the radius of max wind | peak updraft at | boundary-layer wind / gradient wind |
|---|---|---|---|---|---|---|
| 40, 40 km | uncapped | 17 | -9 | 0.9 | 40 km | 1.01 |
| | **capped (code)** | **32** | **-20** | **2.4** | **31 km**, 2 x stronger | **1.21** |
| | capped + Bryan mixing above | 21 | -11 | 0.9 | 40 km | 1.04 |
| 25, 60 km | uncapped / capped / + Bryan | 17 / 29 / 19 | -6 / -11 / -6 | 0.9 / 1.8 / 1.0 | 49 / 40 / 58 km | 1.02 / 1.20 / 1.03 |
With radial advection the inflow through the core more than doubles. 32 deg is what the 9 km maps show (32-39). Raising the floor of the cap to 300 m changes nothing, 500 m little (31 deg); about 800 m is needed (24 deg).
Limit: pressure is fixed, so this shows the forcing toward a tight core, NOT how many hPa follow.

**C5 real storms: in favour, with a limit.** Storm-relative angle at 30 m over sea, by swirl speed (n = 6-hourly times):
| swirl m/s | CMB-A* | HR-IC | VI-1 | HR-IC + VI-1 |
|---|---|---|---|---|
| 12-17 | 24.4 (18) | 27.9 (11) | 29.8 (8) | 25.2 (10) |
| 17-22 | 26.7 (9) | 27.8 (13) | 28.9 (15) | 29.2 (12) |
| 22-30 | 32.1 (16) | 31.9 (17) | 43.8 (3) | - |
| 30+ | 39.4 (4) | 38.3 (5) | - | - |
Same angle at the same swirl in every start type → it belongs to the common physics, not to the start. Observed is about 22.6 at all these speeds (hurricanes).
But the angle is nearly normal below 17 m/s and grows with the swirl (corr 0.82); it hardly predicts the next 6 h of deepening (corr 0.15, 46 cases; previous 6 h 0.31) → it looks like an AMPLIFIER of a strong storm, not the trigger. Times within a storm are not independent.

**C6 "about 100 m": NOT met as registered.** T170 columns within 100 km of the centre, 24-48 h: median 287 m [255-318], RH 87 % (limit 200 m).
The T170 storm is a poor stand-in for the 9 km core (my test design). Information, not the registered test: deep's idealised 9 km run at 15 h has RH 92 % and a cap of 168-171 m inside 100 km (96-98 % of points <= 200 m).
So "~100 m" is exaggerated (150-190 m at 92 %); C1 and C4 show the exact value does not matter below ~500 m. The real 9 km humidity at 24-48 h has never been saved (R5_MOIST gives 700-400 hPa only).
Elsewhere (T170): trade-wind sea 389 m (850 uncapped; 93 % of columns capped), TN land 639 m at 11:30 IST (1066), 996 m at 17:30 (1531), 190-260 m at night. ERA5 start fields: core RH 81-89 %.

## Code checks
- K-profile: K = kappa w_s z (1 - z/h)^2 agrees with Hong et al. / Noh et al. 2006 (A1). Differences: (1) critical Richardson number 0.25 with thermal excess (MRF 0.5, YSU 0, IFS 0.25);
  (2) the cut at cloud base: neither the Hong et al. papers nor hurricane K-profiles have it. In the IFS cloud base limits only the DRY part; its cloudy layer keeps turbulent mixing (EDMF). We took the limit without the mixing above it.
  (3) stability above is dry even in cloud; YSU uses a cloud-modified Richardson number (Noh et al. A16b).
- What else uses the depth: only heat and moisture mixing (Kh = Km) and, when switched on, sbl_ifs, edmf, bl_entr, pbl_tm. Convection trigger, clouds and gustiness do NOT use it directly.
  So any fix also lifts moisture out of the lowest layer and raises evaporation - this can deepen a storm and is not in anybody's column test (T, q held fixed).
- The published support is mixed. Gopalakrishnan et al. 2013: quarter diffusivity gives -34 hPa, but that case had the inflow DEPTH closest to observations. Bryan 2012 (abstract): maximum intensity is NOT controlled by the vertical
  mixing length but by the horizontal one. deep's 34 hPa must not be used as our expected size.

## One combined model
bl_vh acts in mm2.py, so it also changes the 80 km global model (sea). T170 columns 24-48 h: bl_vh 1 deepens 71 % of far sea columns by > 20 % (median 375 → 643 m) - it largely undoes the 4 Nov fix; bl_vh 2 10 % (375 → 403), storm core 31 %.
Test for the global: the 4 Nov gates (boundary-layer moistening sigma 0.82-0.95 <= 1.2 g/kg/day; day-5 tropics 850 hPa T >= -1.5 K and q <= +0.35 g/kg), the z500 exam and the storm track set, with the option ON in both models.
A better-targeted fix is to leave the cap and repair the mixing above it (longer length, moist stability in cloud): in calm trades the wind shear is small, so it should act little there. Expected, not tested.

## Is VI-1's better intensity explained? No.
VI-1 has the same angle at the same swirl, so the fault is still in it. It gets less deep because it seldom reaches the speeds where the fault bites (swirl >= 22 m/s in 3 of 74 sea times against 20 of 74 for CMB-A*) and its wind maximum is wide (about 90 km).
That fits "weaker, wider start", as logged on 22 Dec, and an amplifier that needs a strong core. "No moist core" (deep's wording) is not needed and not shown.

## VERDICT: WEAKENED - the mechanism is real, the claim is too narrow, and the hPa effect is unproven
- By the letter of my rule C6 not met means "refuted". I do not use that word, and say so openly: C6 used the 80 km columns, which cannot represent the 9 km core. The coordinator may take the literal reading.
- Stands: our boundary layer gives a 1.5-2 x too strong inflow and a pull toward a tight core in strong storms, in every start type (C1, C4, C5).
- Does not stand: "the cap" as the single cause (C2), "~100 m" as the number, and any claim about the size of the over-deepening. It is an amplifier; what starts the deepening is open.

## Smallest deciding GPU test
One job: Nivar, HR-IC start or CMB-A*, bl_vh 1 (the strongest version: a cause test, not a candidate), 60 h instead of 120 (about 0.4-0.5 GPU h), with R5_MOIST=1.
Why one storm is enough: Nivar's 48 h pressure error was -29 to -38 hPa in nine different variants, so a change >= 10 hPa stands clear of that spread. Fix the reading before the run:
- angle (1-3 radii, swirl >= 22) down by >= 5 deg AND 48 h error better than -26 hPa → supported as the main cause;
- angle down but pressure change < 5 hPa → inflow is a symptom; look elsewhere (rain/heating, horizontal mixing);
- angle unchanged → the option does not reach the 3-D storm.
Between 5 and 10 hPa: undecided, add Mandous. A candidate for adoption needs the repaired mixing above the cap (or bl_vh 2), 5 storms, and the global test above.
Also save the mixing depth and lowest-level humidity every 6 h, otherwise the number in the claim stays unmeasured.

Sources: Bryan et al. 2017 https://repository.library.noaa.gov/view/noaa/16163/noaa_16163_DS1.pdf ; Gopalakrishnan et al. 2013 https://www.aoml.noaa.gov/wp-content/uploads/2019/09/Paper2_jas-d-11-0340.1.pdf ;
Bryan 2012 (abstract) https://impacts.ucar.edu/en/publications/effects-of-surface-exchange-coefficients-and-turbulence-length-sc/ ; Noh et al. 2006 https://data-ww3.ifremer.fr/BIB/Noh_etal_MWR2006.pdf .
Read through a summary tool, not page by page. NOT read: Hong et al. 2006 itself (abstract only reachable), the IFS chapter (statements on it come from the code comments and general knowledge). Zhang & Uhlhorn 22.6 deg and the 38-101 m2/s flight range are taken from deep's text.
Scripts: docs/agents/review_bl/.
