# Package verify: independent review of how the 9 km model is judged

## Registered before running (22 Dec 22:09 IST)
- V-1 reproduction: own code (scripts/regional/verify_indep.py, written from the text of the criteria, no import of r5b_score.py), same definitions. Met if for CMB-A* and VI-1, all 5 storms, both models: track means within 1 km, 48/72 h pressure within 0.1 hPa, wind within 0.1 m/s, landfall within 1 km, rain corr / hit within 0.01.
- V-2 sensitivity (information): the same runs scored with corrected definitions, one change at a time:
  T1 same seed for both models (best track at t0) ; T2 pressure smoothed to the global cell size for BOTH (9 km field averaged over a 0.35 deg radius) + sub-grid parabola centre for both ; T3 circulation centre (largest mean tangential wind 75-300 km, lowest level) ;
  W1 wind reduced to 10 m with a neutral log profile (z0 from Charnock 0.018) from each model's own lowest level ; L1 coast crossing interpolated in time on the 6 h segment (model and best track) ; R1 9 km rain window interpolated to the exact 03 UTC-03 UTC day.
  Reading: a conclusion "robust" = same sign of (9 km minus global) and of (VI-1 minus CMB-A*) under all variants.
- V-3 power: paired difference SD over storms from the existing 9 km runs; detectable difference at 80 % power, two-sided 5 % (t), and the number of storms needed for 10, 20 and 30 % of the global track error.
- V-4 vi2.core balance: g = d(phi)/dr for V = Vold + dV must equal V^2/r + f V minus the old one; met if the numerical residual of core()'s dphi against an independent integration is < 1 % of its peak; hydrostatic: T' re-integrated in ln p gives back dphi at each level within 5 %; surface-pressure sign and size consistent with dphi at the lowest level.

## Registered 22 Dec 22:11 IST (after V-1/V-2 were seen): V2 = the recommended corrected score, information only
Same seed for both (best track at t0); centre = circulation centre (T3); pressure = lowest smoothed MSLP within 150 km of it (9 km field averaged to the global cell); wind = 10 m log-profile maximum within 250 km; coast crossing interpolated; rain window exact, on (a) the landfall day and (b) the wettest TN day of the IMD file inside the run. No limit: it only shows whether VI-1's reading changes.

## Results (22 Dec 22:33 IST)

### V-1 reproduction: met
All 5 storms, both models, CMB-A* and VI-1: track, pressure and wind differ by 0.0, landfall by at most 0.04 km, rain corr by at most 0.007, hit 0. My first version differed by 0.034 in corr (Gaja global): MY error (a missing-data neighbour with zero weight voided 1 cell in my interpolation); fixed, limit unchanged. The arithmetic of r5b_score.py is right; the defects below are in the definitions.

### Findings, ranked by effect on conclusions
1. **Pressure tracker leaves the storm (HIGH).** VI-1 Mandous 30-54 h: the registered centre is 295/350/358/378/141 km off, the wind-circulation centre 27/99/82/26/40 km. Mandous 24-72 h error is 88 km, not 229. The same happens in CMB-A* Michaung (6 h 297 vs 40; 24 h 449 vs 281) and Nivar 12 h. Cause: lowest single 9 km cell within 250 km of the previous centre, no check that wind circulates round it. Marchok's NCEP tracker averages five parameters, smooths with a 75 km e-folding radius, and rejects centres without cyclonic wind >= 3 m/s within 225 km or > 325 km from the vorticity centre.
2. **Michaung rain is scored on a dry day (HIGH).** Landfall was in Andhra; the scored day (6 Dec 2023) has TN mean 1.5 mm and 0 heavy districts. The heavy days were 4-5 Dec (14.1 and 12.1 mm, 3-4 districts >= 64.5). Corr on 6 Dec: global -0.22, CMB-A* -0.15, VI-1 -0.20; on 4 Dec: 0.78, 0.90, 0.98.
3. **9 km rain window is 3 h wrong for every storm (HIGH for hits).** Maps are 6-hourly and rounded to the nearest; the IMD day ends 03 UTC. 9 km used 72-96 h where 69-93 h was right (Nivar, +3 h), the other four -3 h; the global model used the exact hours. Linear interpolation in the rain total: CMB-A* hit 0.06 -> 0.14, Nivar 0.3 -> 0.7; VI-1 0.31 -> 0.38; corr 0.08 -> 0.10 and 0.16 -> 0.18.
4. **First fix not seeded alike (MEDIUM).** 9 km starts its search at the best-track position at 6 h, the global model at 0 h. With the same seed CMB-A* early track is 135 km, not 121 (Michaung 116 -> 217, Gaja 227 -> 195); VI-1 stays 120.
5. **Hourly record is the domain minimum, not the storm (MEDIUM).** That is what VI-1 check (d) read. Nivar 461 km at 1 h is another low; so check (d) cannot be judged for Nivar from the JSON. Option R5_TRKREC=1 (r5_run.py, default off, output only; compiled, NOT run) records a storm-following centre.
6. **Winds compared at different heights (MEDIUM).** Lowest level centre: 9 km model 30 m, global 85 m, best track 10 m. At 10 m (neutral log profile, Charnock 0.018; an approximation, not the models' own stability) MAE at 48/72 h: global 5.9/8.4 (was 3.7/6.6), CMB-A* 11.1/7.2 (14.5/8.0), VI-1 5.2/7.2 (6.2/6.4). The global wind advantage at 48 h is largely this height effect. IMD averaging period (3 min) could not be confirmed from the IBTrACS document I read; averaging and the 250 km maximum are left as they are.
7. **Landfall = first 6-hourly fix on land (MEDIUM).** Up to 6 h of motion is added, and made/lost is brittle: with a smoothed pressure centre CMB-A* Mandous does make landfall, 42 km off, instead of "none". Interpolating the crossing changes errors by -54 to +22 km. Fengal (430-480 km) is wrong for every model and definition.
8. **Best-track file takes the first available of New Delhi / WMO / US, separately for wind and pressure (LOW-MEDIUM).** Points before 'D' status may mix agencies (1-min and other averaging) in one storm; e.g. Fengal pressure 997 -> 1003 hPa in 6 h on 25 Nov 2024. Verification hours 48/72 h are all in graded periods.
9. Coverage: 164 of 1210 TN cells (coast) have no IMD value and drop out for all models; fair, but the coast is under-weighted. No false-alarm count is in the score: VI-1 Mandous hits all 4 heavy districts with 4 false ones, CMB-A* has 10 false ones and 0 hits.

### V-2: is VI-1's reading robust? (24-72 h track, km: global / CMB-A* / VI-1)
| definition | track | early 6-12 h |
|---|---|---|
| registered | 176 / 194 / 185 | 93 / 121 / 120 |
| T1 same seed | 176 / 194 / 185 | 93 / 135 / 120 |
| T2 smoothed pressure | 169 / 191 / 180 | 100 / 131 / 118 |
| T3 wind circulation | 170 / 191 / **160** | 99 / 100 / 118 |
Robust: VI-1 beats CMB-A* on mean track and on 48 h intensity; CMB-A* is worse than global on track. NOT robust: VI-1 vs global on track (sign flips), VI-1 vs CMB-A* early track (sign flips), Mandous landfall. VI-1's Gaja landfall on Sri Lanka appears in all definitions; but with T3 CMB-A* also lands Gaja on Sri Lanka (9.5N 80.5E).
V2 (all corrections): track 170 / 191 / 160; MSLP 48 h 5.5 / 12.9 / 6.5, 72 h 7.7 / 9.0 / 6.2; wind 48 h 5.9 / 11.1 / 6.0, 72 h 8.4 / 7.2 / 6.8; rain corr landfall day 0.51 / 0.10 / 0.18, wettest day 0.71 / 0.31 / 0.41; hit 0.20 / 0.14 / 0.38. VI-1's registered verdict (HELD) is not changed here.
Nivar, early track, V2: HR-IC 127, HR-IC+VI-1 148, VI-1 144, CMB-A* 111 km.

### V-3 power
| pair (track 24-72 h) | SD over storms | detectable with 5 storms | storms for 20 % / 30 % of 176 km |
|---|---|---|---|
| VI-1 - CMB-A* (registered) | 120 km | 203 km | 94 / 43 |
| VI-1 - CMB-A* (T3) | 71 km | 120 km | 35 / 17 |
| VI-1 - global (registered / T3) | 56 / 80 km | 94 / 135 km | 22 / 11 ; 43 / 20 |
None of the track differences so far is significant (p 0.4-0.9). Five storms can only show a change of 50-115 % of the error, so passes such as "120.4 vs 120.6" or "-9 km" carry no information. SDs come from 5 storms and are themselves rough (factor ~0.6-2.9 at 95 %).
More storms: of the 84 library storms **30 (28 besides Nivar and Michaung) start inside the box and stay in it 24-72 h at the library's own start time: no new input data and no new code**. Tamil Nadu / Sri Lanka ones first: Nov 2000, Dec 2000, Oct 2006, Nisha 2008, Ward 2009, Thane 2011, Nilam 2012, Nov 2012, Burevi 2020, Nov 2021, Ditwah 2025; then Madi, Helen, Khai-Muk, Phethai, Titli, Montha. With later starts 47 storms and 108 starts 24 h apart are possible (start library + 0.25 deg SST must be built on GitHub, no GPU). Starts of one storm are not independent: average per storm first. IMD rain is packed for only 6 cases; the others need the rain file.
Cost: 10 extra storms at 72 h x 2 variants, roughly 12-17 GPU h (scaled from ~1-1.4 h per 120-156 h run).

### V-4 start-state code review
- vi2.core gradient balance: met (own integration, residual 2e-15 of the peak). Hydrostatic: met (0.9-1.5 % of the peak). Signs right: centre pressure -0.5 to -1.7 hPa, warm core +0.4 to +1.4 K.
- vi2.relocate, limits (no bug): (i) wind and pressure are moved together to another latitude, so f changes: ratio 1.12 for Gaja, 1.09 Nivar, 0.92 Fengal -> up to ~12 % imbalance of the Coriolis part; the start filter must adjust it. (ii) The boundary still carries the UNMOVED storm: in the 8-cell boundary zone the start differs from the boundary data by up to 4.6 m/s and 1.3 hPa (Fengal), 4.1 / 1.4 (Gaja), 3.1 / 0.7 (Nivar). First suspects if VI-2 fails on Fengal or Gaja; the global run's storm stays in the old place all along.
- hric_columns: no error found. Layers below 1000 hPa take the 1000 hPa value, so the 30 m wind starts at the ~100 m wind.
- hric_land: soil water uses only the top 7 cm layer to fill a 150 mm bucket and one porosity 0.45 for all soils (same mapping as landinit.py, so consistent). A rain day or dry spell will over/under-fill the deep store; use layers 1-3 weighted by depth if HR-LAND is tested. Not tested here.

### Not shown
That the circulation centre is the best definition (weak storms can have broad circulation centres too; Mandous has no landfall with it); effect of wind averaging period; any new model result.

### Recommended (ranked)
1. Register V2 definitions as score version SC-3 for all models, re-score every stored run, keep the old numbers beside them (0 GPU).
2. Score TN rain on the wettest day and the landfall day, with false alarms (0 GPU).
3. Add 10-15 library-start storms for the final CMB-A* vs best-candidate comparison before any adoption by track. Cmd change: storm name, no R5_T0, library libm_cycL2, hours 72.
4. Add R5_TRKREC=1 to future runs after one smoke run (0 extra GPU).
Files: scripts/regional/verify_indep.py (own scorer with variants), scripts/regional/r5_run.py (R5_TRKREC option).
Sources: NCEP tracker, https://www.emc.ncep.noaa.gov/gmb/tpm/emchurr/tcgen/conf_preprint.trkr.pdf ; IBTrACS v4r01, https://www.ncei.noaa.gov/sites/default/files/2025-04/IBTrACS_version4r01_Technical_Details.pdf
