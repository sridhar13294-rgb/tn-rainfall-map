# Package rain: why is the 9 km TN rain pattern worse than the 80 km global?

## Registered before any computation (22 Dec 22:08 IST)
Data: CMB-A* (cmba2; Nivar/Michaung = cmba) and VI-1 runs, global rain in lb_*.npz, IMD 0.25 deg. Scores as r5b_score.py
(district means, correlation on the landfall day) AND on all IMD days covered by the run after hour 24 (more samples).
Decomposition: change ONE thing in the model rain, re-score, same treatment to the global model for a fair gap:
- W window: 9 km maps are 6-hourly but the IMD day edge (03 UTC) lies between them; r5b_score rounds, so the 9 km window can be
  3 h off while the global one is exact. Counterfactual: mean of the maps at +-3 h.
- P position: move each 6 h rain slice by (best-track centre - model centre).
- T timing: best of -24..+24 h in 6 h steps (an upper bound, picks the best, so compared with the same search on global).
- S smoothness: 9 km rain averaged to the global 0.70 deg grid, then the same bilinear -> district path as global. FSS vs scale.
- B amount: correlation is blind to it; report mean ratio, hit and false alarms.
- O terrain/coast; N background rain: share of error in districts > 400 km from the model storm and the observed storm.
Reading: a cause "explains" x of the gap if it closes x of (global corr - 9 km corr), averaged over storm-days, and the paired
change exceeds 2 SE; otherwise "not shown". Causes overlap: shares need not add to 100 %.
Scoring check: a synthetic field (IMD itself on both grids) must score corr >= 0.95 through both paths.
- Added before results (22:08): the all-days sample uses days with observed TN mean >= 1 mm (correlation is undefined on dry days). Path check done:
  IMD itself scores 0.993-0.999 (9 km path) and 0.942-0.986 (global path) -> met, except global/Gaja 0.942 (< 0.95): the 0.7 deg grid itself costs up to 0.06.

## Results (22 Dec 22:12 IST)
Runs CMB-A* / VI-1 against the same global. "Gap" = global corr - 9 km corr.

**1. The headline gap is 5 numbers and is not significant; with all wet days it is a third of the size.**
| Sample | global | CMB-A* | gap (2 SE) | VI-1 | gap (2 SE) |
|---|---|---|---|---|---|
| landfall day, 5 | 0.51 | 0.08 | 0.43 (0.53) | 0.16 | 0.35 (0.39) |
| all wet days, 18 | 0.45 | 0.29 | 0.16 (0.19) | 0.32 | 0.14 (0.14) |
Days of one storm are not independent, so the true uncertainty of the 18-day row is larger than shown.
But three storms are systematically worse: over 12-13 earlier 9 km variants Nivar never exceeds 0.32 (global 0.74), Fengal 12/13 are <= 0.08 except SA-5b 0.56
(global 0.65), Mandous 0.00-0.72 (global 0.89). Michaung (-0.14 vs -0.22) and Gaja (0.75 vs 0.47) are not worse than the global.

**2. Shares of the gap (counterfactual change of the 9 km corr; global treated the same way)**
| Cause | landfall day | all wet days | Verdict by the registered rule |
|---|---|---|---|
| Window 3 h off (scorer) | +0.02 | +0.01 (0.02) | not shown; about 5 % |
| Storm position (slices moved to best track) | +0.01 (0.65) base, +0.06 (0.63) VI-1 | +0.11 (0.20), +0.09 (0.21) | not shown on the mean (about 2/3 of the all-day gap, but noisy) |
| Smoothness: 9 km averaged to 0.70 deg | +0.04 (0.04) | +0.06 (0.04), VI-1 +0.04 (0.03) | SHOWN: about 30-40 % of the all-day gap, about 10 % of the landfall-day gap |
| Position + smoothness | - | 0.30 -> 0.47 (same 16 days: global 0.46) | removes the whole all-day gap; 2 SE 0.20, so not proven |
| Time (best of +-24 h) | gap 0.43 -> 0.17 | 0.16 -> 0.06 (VI-1 0.14 -> 0.14) | upper bound, picks the best; not evidence alone |
| Background rain far (>400 km) from both storms | - | 2 % of squared error (VI-1 9 %, global 2 %) | not a cause |
| Hills/west districts left out | - | gap 0.16 -> 0.12 | small |
Best rigid shift gives 9 km 0.83-0.86, global 0.84-0.87: the SHAPE of the 9 km rain is as good as the global's once placed (free search - optimistic for both).
Landfall-day gap by storm (post hoc, one storm each - indication, not proof):
- Nivar (gap 0.93): position. 9 km storm is about 3 deg too far west (inland) at mid-day; moved: base 0.68 vs global 0.79 on the 14 districts that remain; VI-1 0.20 -> 0.89. Also twice too wet (90 vs 43 mm).
- Mandous (gap 0.89): time. The 9 km storm is late; window +18 h gives 0.76. Also twice too wet (40 vs 19 mm; VI-1 49).
- Fengal (gap 0.58): position. Both models make landfall ~450 km north (16N); moved: 0.07 -> 0.82, global 0.73.
- Counter-example: Gaja gets worse when moved (0.75 -> -0.07), so good unmoved scores can also be luck.

**3. Amount.** Pooled over landfall days the total is right (ratio 1.01, VI-1 1.20) but by cancellation: 2x too wet when the storm is over TN (Nivar, Mandous), 25-50x too dry for Fengal.
RMSE on Nivar 94 and Mandous 64 mm (global 43, 27; a forecast of no rain 66, 39). Heavy districts: base hit 7/26 with 28 false, global 10/26 with 11 false, VI-1 13/26 with 28 false.
FSS at >= 64.5 mm: base 0.08-0.27 (28-361 km), VI-1 0.16-0.36, global 0.21-0.46 -> heavy rain is worse at EVERY scale, so not only double penalty. At >= 15.6 mm VI-1 beats the global from 83 km up (0.42-0.56 vs 0.41-0.48).

**4. Coast.** Observed rain falls from 16.8 mm (0-60 km from the sea) to 6.8 (200-400 km), global 14.9 -> 6.3, 9 km 15.8 -> 10.7: too much rain far inland, consistent with storms carried inland too early/too wet.

**5. What the 0.51 really is.** A fixed pattern (mean of the OTHER storms' observed rain) scores 0.49 - the same as the global. The global resembles that pattern (0.57), the 9 km does not (0.22, VI-1 0.30).
Correlation ignores amount: Fengal global earns 0.65 with 1.9 mm against 44.9 mm observed. Much of the global's score is therefore "wet coast, dry inland", not storm skill.

## Scoring check
- Path met (IMD on itself >= 0.95) except global/Gaja 0.942.
- Defect found: 9 km maps are 6-hourly, the IMD day edge (03 UTC) falls between; int(round(h/6)) shifts the 9 km window by 3 h (late for Nivar, early for the other four); the global window is exact. Effect 0.01-0.02: immaterial. Option R5S_RAINW=1 (default off) uses linear interpolation.
- Option R5S_RAINALL=1 (default off, information): every wet IMD day. Both unset: output byte-identical to vi1g/final_sc2.json (checked).
- Unfair day: Michaung's landfall day is 6 Dec (1.5 mm mean); its floods were on 4-5 Dec, where 9 km has 0.91 / 0.32 and global 0.78 / 0.85. The gate definition is NOT changed; for Sridhar to decide.

## Not shown
- That fixing the track will fix the rain: over all days the position error and rain corr are only weakly related (r -0.24 to -0.29), and the 9 km position error (239-279 km) is no larger than the global's (264).
  The global tolerates the same error because its rain is broad and coast-tied; a sharp 9 km storm does not. So 9 km needs a BETTER track than the global to match its rain score.
- Which physics makes the near-storm rain 2x too much (no water budget was run here). The over-deep storms of CMB-A* are not the whole reason: VI-1 is not over-deep and is still 2x too wet.
- 5 storms only; causes overlap; shares do not add up.

## Model changes, ranked (no rain-formula defect found here -> no model option coded)
1. Early track and translation speed (VI-2, HR-IC): addresses Nivar, Mandous, Fengal = nearly all of the landfall-day gap. Already queued; no extra GPU. Score them with R5S_RAINW=1 R5S_RAINALL=1 beside the registered score.
2. Rain amount near the storm (2x too wet): read precipitation vs vapour convergence near landfall in the IFS and VI-2 runs; rf1 (evaporation of autoconversion rain, coded, held) lowers it but only 9-14 % of that rain.
3. Rain drift/fall time and cloud transport (tracer): spreads rain 2-4 cells; can touch only the smoothness part (+0.04-0.06). SA-5b already gave Fengal 0.56 - one storm.
4. For the product, not the gate: area-mean or neighbourhood rain (and later an ensemble mean) - worth +0.04-0.06 at no GPU cost.
Reproduce: docs/agents/rain/{a,b,c,d,e,g}.py.
