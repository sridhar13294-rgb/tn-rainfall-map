# Package flow80 (verify, job 4): the 80 km flow around the storms against ERA5, and review of IFS convection v2

## Registered before running (23 Dec 09:51 IST)
**Part 1 (information, no pass limit).** For the five driving runs (T170, starts as used at 9 km), 0-120 h, every 12 h, at the BEST-TRACK position (same place for model and ERA5, so storm position errors do not enter through the sampling): (a) wind by level 925-200 hPa in the ring 2-6 deg and the disk 0-5 deg of data/cyclone/steering_era5.json (same definition computed from the model); (b) 500 hPa height and ridge latitude, box 70-96E, where ERA5 maps are on disk. Growth: bias at 0-12, 24-48, 60-96, 108-120 h, per level, mean and 95 % t interval over storms. Reading: bias at 0-12 h = start data; growth in the first 48 h = physics or missing scales; bias in the ring but not the disk = environment, disk only = the storm itself.
**Part 2, review of phys_ifs 2 (ifs_phys2.py at a1f62fcae), limits set before running.** Inputs: the package's real block and synthetic columns, then broken on purpose.
- C-1 closure: my own computation of PCAPE, QCV, denominator, tau and mass flux from the document (6.22-6.32) against v2 on the same updraught: median ratio within 2 %, 99 % of deep columns within 5 %.
- C-2 budgets in single precision, all attack sets: water |sum dq m + rain| p99.9 <= 1e-5 kg/m2/s; energy |cp dT + Lv dq - (fusion + friction)| p99.9 <= 5 W/m2; fusion = Lf x snow at the ground p99.9 <= 1 W/m2; momentum |sum m du| <= 1e-3 sum m |du|.
- C-3 after one held interval (1260 s): no NaN, humidity >= -1e-6 kg/kg everywhere, |dT| <= 10 K, wind change <= 10 m/s.
- C-4 stability: scheme alone applied 20 times to the same column with fixed boundary forcing: level-to-level noise of moist static energy in the lowest 100 hPa must not grow by more than a factor 2 over its start.
Attack sets: real block; synthetic; +4 K and saturated below 850 hPa; saturated storm column; very dry; 1 K / 1 g/kg level noise; high ground (pressure x 0.75); strong advection input (x 10); zero wind; 3 km spacing.
Fit for a 5-storm GPU test if C-1..C-4 are met, or if what fails is shown to be harmless on the real block.

**Added 23 Dec 15:29 IST before running (main question: is v2's 6 x heating right?).** On the merged code (with the cloud-top fix): C-5 consistency: the convective heating of one call must equal what eq. 6.25 demands, i.e. PCAPE left after the call / before = 1 - dt/tau within +-0.15 (median of deep columns with no limiter). C-6 balance: 40 calls (14 h) with steady cooling of 4 K/day above the boundary layer and steady surface fluxes: over the last 20 calls the mean convective heating must equal the forcing within 20 %, for v1 and v2 alike. If C-5 and C-6 hold, the 6 x is a one-time adjustment of a foreign state; if C-6 fails with too much heating, an error remains.

## Part 2 result (23 Dec 15:57 IST): IFS convection v2

**Answer: the 6 x heating is the closure doing what the document asks, on a foreign state. It is a one-time adjustment, not a remaining error in the closure. v2 is fit for the queued CAUSE test (3 storms), not yet for adoption: shallow convection hardly ever starts, and four weak points below can change its strength.**

| Check | Result | Verdict |
|---|---|---|
| C-1 my own PCAPE, PCAPE', QCV, tau, base mass flux from 6.22-6.32, same updraught | ratio 1.000 (1-99 %: 1.000-1.000), 546 columns | met |
| C-2 budgets, 10 attack sets | water <= 4e-8, energy <= 0.14 W/m2 (p99.9), fusion 0.000, momentum <= 7e-5 | met |
| C-3 one interval | cloud-top fix was not yet in: |dT| > 10 K in 4 % of real columns (max 13.7 K at 83 hPa); humidity below -1e-6 in 0.2 % (synthetic), 1.5 % (warm), 3 % (noise) of columns, none on the real block; wind change 10.3 m/s at most, 70 m/s with 1 K / 1 g/kg noise | NOT met |
| C-4 noise after 20 repeats | grows 12-100 x, but my design was wrong: the fixed boundary forcing alone grows it 12 x in 6 calls. Without forcing v2: 0.11 -> 0.26 K, 0.33 -> 0.65 K (v1 0.20, 0.35) | NOT met as registered; no instability seen in the control |
| C-5 one call removes what 6.25 demands | removed / demanded 0.90 (real), 0.82 (synthetic) | met |
| C-6 14 h with steady cooling | convective heating late: real 307 W/m2 against 370 demanded; synthetic 211 against 376 | met / NOT met, on the LOW side |

Why 6 x is not an error:
1. The +48 h state was made by CMB-A*, which leaves much instability (median PCAPE 256-408 Pa in my samples). 6.25 removes it in tau, median ~1200 s: about 1 K over the column in 20 minutes gives kW/m2 for one call.
2. It then stops. Without new forcing the rain falls from 95 to 1 mm/day within 6 calls (2 h). With steady cooling, the heating is ~2000 W/m2 in the first 40 minutes, 435 up to 3.5 h, then ~310, the size of the forcing, not 6 x. v1 is the opposite: too little at first (297), then above the forcing (~425).
3. C-6 synthetic is too low because my surface supply (135 W/m2) is far below the cooling (376), so no scheme can balance it (v1 258). A limit I set badly; not evidence against v2.
Consequence: **ignore the first ~3 h of the v2 runs**; a jump in rain and pressure there is expected. What it does to a cyclone cannot be judged from columns.

Remaining weak points in v2, by size:
1. **Shallow convection never starts.** 0 of 1025 (real) and 1 of 522 (synthetic) sea columns without deep convection. My own fine-step parcel (10 m steps) agrees: it stops at ~380 m, just below cloud base (~410 m). So the code follows the document; the model's boundary layer is slightly too stable at its top. Effect: no trade-cumulus transport of water or momentum. v1 is the same.
2. **Which buoyancy drives the updraught speed (6.10).** Condensate weight left out (as set, ke_noload 1) or in: heating 3746 / 3003 (real), 883 / 267 W/m2 (synthetic). The text supports both readings (6.10 and 6.22 without, 6.65 with). Largest free choice.
3. **Hold time.** Convection is held 1260 s but tau is ~1200 s (median): one call removes ~95 %, so the next interval has 28-34 % of the columns still deep: on/off flicker. In the IFS the step is 450 s. 38-72 % of deep columns also sit at the mass-flux limit.
4. **Mean updraught speed (6.26)** is averaged over the number of layers, not over cloud depth: tau 12 % (real) to 33 % (synthetic) too long, so v2 is too WEAK here. Option ifs_wdz 1 added, default off.
Cloud tops: I found the same overshoot independently (34 % of real columns changed > 5 K in 21 min); the merged fix agrees with mine in kind.

GPU advice: run the three cause tests as queued. Judge after 3 h: 48 h pressure bias against CMB-A*, rain within 100 km, temperature at 100-300 hPa. If v2 improves depth, next variant ke_noload 0. Do not read v2 as adopted IFS physics while shallow convection is off.

## Part 1 result: the 80 km flow

**Most likely cause of the westward excess: too little vertical mixing of wind between about 500 m and 1.5 km. The easterlies there run away from the surface drag within the first 6-24 h. It is physics, not the start data.**

Storm-free environment, 3 storms with ERA5 maps (Nivar, Michaung, Fengal), east-wind bias m/s (mean; + = too westerly):
| Level | 0 h | 12 h | 24-48 h | 60-84 h | 96-120 h |
|---|---|---|---|---|---|
| 925 hPa, 11-21N | +0.1 | -1.3 | -2.2 | -3.2 | -2.5 |
| 925 hPa, 3-11N | -0.0 | -1.3 | -1.9 | +0.6 | +2.1 |
| 850 hPa, 11-21N | +0.0 | -0.8 | -1.0 | -1.8 | -0.8 |
| 700 hPa, 11-21N | +0.0 | +0.4 | -0.7 | -1.7 | -2.5 |
| 500 hPa, 11-21N | +0.1 | +0.2 | -0.1 | -1.0 | -2.1 |
| 200 hPa, 11-21N | -0.0 | +0.9 | +0.4 | -2.7 | -2.9 |
1. Start: no bias at any level. By 12 h all three storms are 0.8-1.9 m/s too easterly at 925 hPa.
2. Over sea the 925 hPa wind SPEED is too high by 0.3 (6 h), 1.0 (12 h), 1.8 (24 h), 3.6 m/s (48 h), in all 3 storms, while the 10 m wind is right (-0.1 at 12 h, +0.1 at 24 h). Over land the same. A flow that is right at 10 m and too fast at 750 m is not being braked: the drag does not reach it.
3. Same defect as in deep.md (mixing depth cut at cloud base) and the inactive shallow convection above. Both are missing momentum mixing in the cloudy layer.
4. Deep-layer effect at 24-48 h: ring 2-6 deg around the best track, five storms: -0.7 [-1.8, +0.5] m/s east (95 % t), the size of the westward storm excess but not significant with 5 storms. After 60 h the sign differs by storm.
5. The 500 hPa ridge is right to within 0.5 deg for 36 h; later it is 1-2 deg too far north in Michaung and Fengal. Not the early cause.
6. Second, slower error: the upper troposphere cools. 300 hPa -0.8 K at 12 h, -1.8 K at 60 h; 200 hPa -1.3 K, -2.8 K. Upper winds become ~3 m/s too easterly after 60 h (200 hPa ring at 108-120 h: -3.5 [-5.8, -1.1]). It adds to the westward push later.
Limits: ERA5 maps for 3 storms only (Mandous and Gaja only as ring values); storms cut out with 6 deg; ERA5 winds over the Bay are themselves partly model.

**Option added:** sh_cmt 1 (mm2.py, default off): shallow cumulus moves momentum with its own mass flux (IFS 6.8). Block test: unset identical to the old code (0). Where it acts, it slows the 900-950 hPa easterlies by 2.8 m/s per day, the size needed; but only 1 % of the columns have shallow convection at 12 h on the 9 km layers (0 at the start, 0.8 % at +48 h). So alone it will do little there; its activity in the 32-level global model is not known.

**Smallest global-only test (not registered by me as adopted, needs the main session):** r5_ls.py global stage only, 48 h, Nivar + Michaung + Fengal, one job per variant, ~4 min GPU per storm: (A) bl_vh 2; (B) bl_vh 3; (C) sh_cmt 1. Control = the existing lb files. Met if the 925 hPa sea wind-speed bias at 24 h falls from +1.8 to <= +0.9 m/s and the 10 m bias stays within 0.5 m/s. Score with scripts/regional/tests/flow80_maps.py. About 40 minutes of GPU for all three. No small ERA5 pull is needed for this; for Mandous and Gaja a 6-hourly map pull as in the era5-cases workflow would complete the set.

By the way: data/cases/era5/imd_tn_2000_2025.npz already holds IMD rain over Tamil Nadu for 2000-2025; check it before relying on the new download.
Files: scripts/regional/tests/t_ifs2_review.py, flow80.py, flow80_maps.py; options ifs_wdz, sh_cmt.

### Corrections and additions, 23 Dec 16:02 IST
- C-3 on the merged code (with the cloud-top fix): temperature change at most 6.9 K per interval (met); humidity still goes below zero in 0.15-0.2 % of columns (down to -0.16 g/kg) -> C-3 stays NOT met on that point, small. The caller must clip it, which makes a little water; watch the water budget of the first GPU run.
- ifs_wdz: unset bit-identical. Set, the heating rises only 1 % (real, held back by the mass-flux limit) and 22 % (synthetic).
- sh_cmt in the global model: an earlier size check (docs/rootcause.md, T85, 24 h, 0.22-0.29 of the tropics) shows shallow convection IS active there, unlike on the 9 km layers. At 2.8 m/s per day where active that is about 0.6-0.8 m/s per day on average, roughly a third to a half of the 925 hPa error growth (1.8 m/s in the first day). So test (C) is worth running in the global model; (A)/(B) address the rest.
