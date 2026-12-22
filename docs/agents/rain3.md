# Package rain, part 3: no-storm path, inputs, moisture output, Gaja

## Registered before computation (22 Dec 22:37 IST)
**G (Gaja cause).** ERA5 every 12 h for Oct-Dec 2018 exists in our store (era5-cases days_2018.npz, 1 deg, 925/850/700/500/200 hPa, column water).
Compared from 10 Nov 12 UTC to 16 Nov: T170 run about the model's own centre AND about the best-track centre, vs ERA5 about the best-track centre; all fields on the same 1 deg grid.
- G1 dry air: model column water within 300 km (or 300-800 km) lower than ERA5 by > 4 kg/m2 on the 24-120 h mean.
- G2 shear: model 200-850 hPa mean-wind shear (200-800 km ring) larger than ERA5 by > 3 m/s on the 24-120 h mean.
- G3 weak vortex from the start: model 850 hPa mean tangential wind 100-300 km at 0-12 h below ERA5 by > 25 %.
- G4 neither: the surroundings are right and the model storm fails to respond (physics: rain/heating too weak for the moisture it has).
Whichever limits are crossed name the cause(s); the first crossed in time is the leading one. The other four storms are the control where ERA5 days files exist.
**M (R5_MOIST).** With R5_MOIST=1 the model state after the run is bit-identical to unset (small-domain test here); column water from the option equals sum(q dp)/g to 1e-6; map file only gains fields.
**N (no storm).** R5_NOSTORM=1: global start called with storm=None, no best-track lookup; unset = same code path and arguments. Dry run here: argument/tag logic with a stubbed global model (the real T170 run needs the GPU).
**S (rain_score.py).** On the 5 storms its landfall-day numbers equal r5b_score with R5S_RAINW=1 to 1e-6.

## Results (22 Dec 23:05 IST)
### G. Gaja: why too weak and too dry
T170 minus ERA5, each about its own centre, 300 km (ERA5 = best track). ERA5 is corrected by observations every 12 h, a free forecast is not.
| h | column water kg/m2 model / ERA5 | RH 700 hPa % | RH 700 west half % | 500 hPa swirl m/s | 850 hPa swirl | shear 200-850 m/s | moisture inflow mm/day |
|---|---|---|---|---|---|---|---|
| 0 | 64.2 / 63.6 | 89 / 84 | 81 / 81 | 4.5 / 5.1 | 5.7 / 6.9 | 7 / 8 | 38 / 40 |
| 12 | 60.1 / 57.8 | 81 / 78 | 72 / 76 | 4.3 / 4.9 | 6.8 / 5.7 | 5 / 9 | 44 / 32 |
| **24** | **53.9 / 61.8** | **59 / 85** | **43 / 81** | **1.9 / 4.0** | 7.4 / 6.7 | 6 / 9 | 24 / 54 |
| 48 | 55.2 / 63.0 | 60 / 84 | 65 / 88 | 3.7 / 8.5 | 7.9 / 9.6 | 8 / 8 | 10 / 35 |
| 72 | 57.2 / 57.1 | 80 / 76 | 88 / 71 | 3.4 / 6.4 | 8.9 / 9.4 | 12 / 7 | 4 / 16 |
| 120 | 57.0 / 58.8 | 59 / 78 | 75 / 86 | 0.6 / 12.6 | 7.5 / 13.6 | 15 / 9 | -6 / 25 |
Registered limits (24-120 h mean):
- G1 dry air: 300 km -2.4 (own centre), -4.4 (best-track centre); 300-800 km -4.3, -2.1 → crossed, but only in 2 of the 4 numbers. First crossed at 24 h.
- G2 shear: +3.3 (own), +1.5 (best track) → crossed on own centre only, and only from 60-72 h on; before that the model's shear is WEAKER than ERA5's → a later effect, not the start.
- G3 weak start vortex: 850 hPa swirl 0-12 h 6.2 / 6.3 → NOT crossed.
- Leading cause by the registered order: **dry air reaches the core between 12 and 24 h**, mainly on the west side at 700 hPa (43 % against 81 %), while the 500 hPa circulation halves. The surroundings are equally dry in ERA5
  (NW sector 27-30 kg/m2 in both), so the dry air is real; ERA5 keeps it out of the core and re-moistens (58 → 62), our model does not.
- Specific to Gaja: at 24-72 h the T170 is as moist as ERA5 or moister for the other four storms (+0 to +9 kg/m2).
9 km runs (T170 humidity only, so the 9 km core moisture itself is unknown):
- CMB-A* rains 2.67 mm/h over 300 km in the first 6 h against an estimated supply of 0.10 → about 15 of the 64 kg/m2 leaves as rain at once; rain then falls to 0.6-0.7 by 30 h. It empties its own core.
- VI-1 starts with a core cut to 53 kg/m2 and never rains more than 0.3 mm/h (supply 0.6-0.8).
**Testable cause:** Gaja needs a moist, deep (500 hPa) core to survive its dry west side; ours loses that in the first day (T170: core dries by 24 h; CMB-A*: rained out in 6 h; VI-1: removed by design).
Test = tn-vi2-gaja and tn-hric-gaja with R5_MOIST=1 (no extra job; needs the option added to the queued command). Prediction, fixed now, 300 km about the 9 km centre:
- if at 24 h column water >= 58 kg/m2 AND 700-400 hPa RH >= 70 %, and 24-72 h rain >= 1.2 mm/h (2 x CMB-A*) → the start core was the cause;
- if it starts moist (>= 62) but is < 56 at 24 h → the model dries it: then convection/advection of dry air is the cause, not the start. Next test then: rain efficiency in the first 6-12 h (IFS convection run), not another start change.
HR-IC alone is the cleaner of the two (ERA5's own core, all levels).
NOT shown: that a moist core is enough for 60 kt; that the 9 km dries the same way as the T170.

### N. No-storm path: met (dry run)
r5_ls.py R5_NOSTORM=1 (needs R5_T0; the storm argument is only a label): global start called with storm=None, tag nostorm=1 in the boundary file. Storm path: identical calls and tags to the previous code (stub test).
Stops BEFORE the global run if the 0.25 deg SST for that start is missing (else it would silently use 1.5 deg SST); storm runs now print a WARNING in that case.
r5_run.py: a nostorm file refuses R5_VI and skips R5_TRKREC's track lookup. NOT tested: the real T170 start with storm=None (needs the GPU; mm2.init has storm=None as its default).

### S. rain_score.py: met
Landfall-day correlation equals r5b_score (R5S_RAINW=1) to 4e-9, mean rain exactly, 5 storms. Adds by-event error bars. On VI-1's 18 wet days: global better by 0.60 (2 SE 0.33, by event) in square-root RMSE.

### Inputs: docs/agents/rain3_inputs.txt
All six start fields, SST and IMD rain are missing; start times, workflow step, .run files and Kaggle command are written there. Order: IMD rain first (count heavy days), then fields, then GPU (6 x 0.9 h = 5.4 h per variant).

### M. R5_MOIST: met (23 Dec 03:41 IST)
Small box (40 x 36 x 75, Mandous boundary data, 1 h = 100 dynamics steps, full physics, CPU): code before the change vs option unset vs R5_MOIST=1 vs a no-storm file with R5_MOIST=1 (+ R5_TRKREC=1):
all 28 state + carry arrays bit-identical in every pair, all old map fields identical; column water = sum(q dp)/g to 5e-8. With a no-storm file, R5_VI=2 stops with a clear message.
New fields per 6 h (and hour 0): cwv, ivtu, ivtv, evap (accumulated; latent heat flux = 2.5e6 x difference / seconds), rhm (700-400 hPa RH), u/v at 700 and 500 hPa. Extra cost: output only, no extra physics call.
The latent heat flux is given as accumulated evaporation (a true 6 h mean), not as an instantaneous flux.
Not tested: the full-size GPU run with these options.
