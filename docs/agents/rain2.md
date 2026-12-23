# Package rain, part 2: water budget, rain product, larger test set

## Registered before computation (22 Dec 22:13 IST)
### 1 Water budget
Rings 0-100, 100-300, 300-600 km about each model's own centre, per 6 h (9 km maps; T170 lb columns). Terms inside 300 km:
P rain; C moisture convergence through the 300 km circle; E bulk evaporation (rho Ce |V| (qs(SST)-q), Ce 1.2e-3 over sea); dW column change.
Global: C from all levels (full budget, must close: |P-(C+E-dW)| <= 25 % of P, else its terms are only indicative).
9 km: only lowest-level and 850 hPa winds were saved and NO humidity: C_low = inflow between ground and 850 hPa with the T170 humidity at the
same place - an estimate; its reliability is the global's own C_low / C.
- "Too wet for its intensity" if ring rain > 1.5 x the published North Indian Ocean ring value for that class (Jayanthi & Sen Sarma, in the IMD/WMO 2022 training slides).
- Land-only, centre-relative: model rain about the MODEL centre vs IMD rain about the OBSERVED centre over the same kind of points (land) -> removes position error; excess is "real" if ratio > 1.5 on that day.
- Start-up burst present if domain-mean rain of 0-12 h > 1.5 x that of 24-48 h.
- Too wet is called INFLOW-driven if P/(C_low+E) of the 9 km is within +-30 % of the global's, DISCHARGE-driven if above.
- Fengal: decompose the TN deficit into track (rain about the model centre put at the observed centre) and storm (ring rain too small); time over water/land and speed of centre near landfall.
### 2 Rain product (post-processing)
Truth: IMD district means, 18 wet days (5 storms). Candidates few and fixed now: amount = w x 9 km smoothed over radius R + (1-w) x global, R in {0, 50, 100, 150} km, w in {0, 0.25, 0.5, 0.75, 1};
probability of >= 15.6 and >= 64.5 mm = share of points within R_p in {50, 100, 150, 200} km above the threshold, blended with the global's own.
Leave-one-storm-out: R, w chosen on 4 storms (lowest mean RMSE of the square root of rain; Brier score for probabilities), scored on the fifth.
Useful if out-of-sample it beats BOTH the raw 9 km and the global (paired by storm); "shown" only if beyond 2 SE over 5 storms.
A flat reference (observed mean of the other storms per district) is always reported.
### 3 Test set
Count district-days >= 64.5 mm and landfall/heavy days; GPU cost from the measured job times.

## Results (22 Dec 22:36 IST)
### 1 Water budget
**Global budget closes:** P 2.04 vs C + E - dW 1.88 mm/h (8 % of P, corr 0.97) -> met. Its low-level inflow is 1.09 x its full C, so C_low is a fair proxy.
9 km humidity was not saved: 9 km C_low uses T170 humidity -> an estimate. Nivar/Michaung base runs have no 850 hPa wind -> no base budget for them.

| 9 km, > 12 h, 300 km | P mm/h | C_low + E | P/(C_low+E) | same ratio, global | P 9 km / global |
|---|---|---|---|---|---|
| Nivar VI-1 | 2.75 | 2.20 | 1.25 | 1.30 | 0.91 |
| Michaung VI-1 | 1.89 | 1.84 | 1.03 | 1.10 | 1.17 |
| Mandous base / VI-1 | 3.34 / 2.30 | 2.93 / 2.26 | 1.14 / 1.02 | 0.91 | 1.43 / 0.98 |
| Fengal base / VI-1 | 4.42 / 4.20 | 3.72 / 3.60 | 1.19 / 1.17 | 0.95 | 1.36 / 1.31 |
| Gaja base / VI-1 | 0.76 / 0.17 | 1.11 / 0.48 | 0.69 / 0.36 | 0.98 / 0.93 | 0.78 / 0.18 |
By the registered rule the wet storms are INFLOW-driven (within 30 % of the global ratio): the scheme rains out what the winds bring in. No sign of made-up water.

**Rate against published values** (mm/day; our area-weighting of Jayanthi & Sen Sarma ring values: 0-100 km about 76 CS / 72 SCS; 100-300 about 16; near-coast land 1877-1984)
| wind near centre | CMB-A* 0-100 / 100-300 | VI-1 | global |
|---|---|---|---|
| 17-25 m/s | 99 / 44 | 91 / 56 | 89 / 69 |
| 25-33 | 141 / 79 | 112 / 96 | 117 / 109 |
| > 33 | 280 / 112 | 110 / 165 | - |
Rule (> 1.5 x) is exceeded: 0-100 km by CMB-A* only above 25 m/s (3.9 x above 33 m/s, i.e. the over-deep storms); 100-300 km by ALL models incl. the global.
But IMD for our own storms is also far above that climatology (100-200 km: 60-123 mm), so the 100-300 km flag says more about the reference than the models.

**Real excess, position removed** (land only, rain by ring about each storm's own centre, mm/day; rings 100-200 / 200-300 / 300-500 km)
| Day | Observed | CMB-A* | VI-1 | Reading |
|---|---|---|---|---|
| Nivar 26 Nov (landfall) | 123 / 64 / 26 | 98 / 51 / 23 | 130 / 69 / 36 | NOT too wet (ratio 0.8 / 1.1). TN total is 2 x because the storm sits over TN instead of at its coast |
| Nivar 27 Nov | 100 / 24 / 4 | 11 / 8 / 8 | 15 / 10 / 10 | too dry: storm already dead inland |
| Mandous 10 Dec | - / 53 / 13 | - / 117 / 26 | - / 78 / 49 | really too wet: 2.2 x / 1.5 x |
| Mandous 11 Dec | 21 / 18 / 11 | 110 / 96 / 26 | 69 / 48 / 16 | 5 x / 3 x: the model storm is still strong and offshore (81.7E), the real one is inland and dying (78.8E) |
| Fengal 1 Dec | 113 / 36 / 3 | 103 / 48 / 14 | 106 / 51 / 14 | right rain, 4 deg too far north |
| Fengal 2 Dec | 48 / 17 / 13 | 38 / 22 / 6 | 29 / 18 / 5 | about right |
| Gaja 16 Nov | 60 / 43 / 8 | 7 / 3 / 1 | 3 / 1 / 0 (centre within 60 km of the truth) | 10-40 x TOO DRY |

- **Start-up burst: not present** in any storm (0-12 h rain is 0.34-0.81 of 24-48 h; global 0.26-0.62). Inside 100 km CMB-A* does start hotter (Mandous 5.5, Gaja 6.6 mm/h) than VI-1 (0.9, 0.1).
- **Fengal premise corrected:** after the shift the 9 km is NOT dry. TN mean 44.8 mm (VI-1 44.4) vs 44.9 observed on 1 Dec, 22.6 (18.2) vs 29.3 on 2 Dec. The deficit is track only for the 9 km.
  The global is dry even after the shift (25 vs 45; 3.9 vs 29).
- **Mandous:** excess = intensity + lateness (72 h wind 33 / 27 m/s, best track 26; landfall 24 h late or none), not a rain-scheme fault.
- **NEW: Gaja is the real rain failure.** It keeps its place in VI-1 but has almost no rain; model winds near 9-15 m/s against 60 kt (31 m/s) observed at 120 h. Column water near it is the lowest of the five (53-58 kg/m2, others 62-78 at 72 h).
  CMB-A* rains 2.2 mm/h in 0-12 h, then falls to 0.56. The global fails too (0.98 mm/h, 12 m/s). Its good pattern score (0.75) is earned with 2 mm against 26 mm.
  Cause not shown: dry start core (VI-1 cut it from 64 to 53 kg/m2; VI-2 keeps 67) and dry surroundings are candidates. VI-2 vs VI-1 on Gaja tests the first at no extra cost.

5-why (rain amount): TN total wrong -> storm in the wrong place/at the wrong stage -> rain follows inflow, inflow follows the storm -> so fix track, speed and intensity; only Gaja needs a moisture/genesis answer.

### 2 Rain product: the 9 km rain AMOUNT does not yet add value
Leave-one-storm-out, 18 days, 5 storms (RMSE of square-root rain):
| | product | raw 9 km | global | mean of the other storms |
|---|---|---|---|---|
| CMB-A* | 2.54 | 3.10 | 2.53 | 2.43 |
| VI-1 | 2.53 | 3.12 | 2.53 | 2.43 |
- The chosen weight of the 9 km is 0 in 9 of 10 fits. Product minus global 0.02 (0.04) and 0.00 -> NOT useful by the registered rule. It beats the raw 9 km (VI-1 -0.60, 2 SE 0.33), but only by being the global.
- Heavy (>= 64.5 mm) probability: 9 km weight 0 in 9 of 10. Brier 0.061 vs global yes/no 0.076, constant climatology 0.059 -> no skill shown.
- >= 15.6 mm probability: radius 200 km (the largest allowed, so a wider one might be chosen), 9 km weight 0-0.75. Brier 0.213-0.223 vs raw 0.28 (shown), global yes/no 0.258 (-0.035 / -0.045, 2 SE 0.05: not shown), climatology 0.184 (better than the product).
  Overconfident: stated 78 % happens 38 %.
- In part 1 I listed neighbourhood rain as a cheap +0.04-0.06: true for correlation of the 9 km alone, but it does not beat the global.
- scripts/regional/rain_product.py is written (any R, w; thresholds 15.6 / 64.5 / 115.6 / 204.5 mm). Defaults are the test's choice: amount = global only, probability = 200 km with 25 % 9 km; output is marked provisional. NOT ready for users. Refit when VI-2 / HR-IC results exist.

### 3 Larger test set
Now: 5 landfall days (1 nearly dry) and 10 heavy days (>= 1 district >= 64.5 mm): Nivar 3, Michaung 2, Mandous 1, Fengal 2, Gaja 2. Ditwah 2025 has 4 more with IMD data already on disk (one, 24 Nov, is before its start).
Measured cost: 45-57 min of GPU time per run (global + 9 km, 120-156 h). Plan 0.9 h per event, start 72 h before the main day, 120 h run.

| Order | Event (main day) | Start (UTC) | Type | Needs code? |
|---|---|---|---|---|
| 1 | Ditwah 2025 (30 Nov) | 2025-11-28T00 | cyclone, 3 heavy days in reach | no |
| 2 | Vardah 2016 (12 Dec) | 2016-12-09T00 | cyclone, Chennai landfall | no |
| 3 | Burevi 2020 (3 Dec) | 2020-12-01T00 | cyclone, stalled, delta | no |
| 4 | Cuddalore 2015 (9 Nov) | 2015-11-08T06 (first fix) | depression, short lead | no |
| 5 | Delta/Chennai 2021 (10-11 Nov) | 2021-11-08T06 | depression | no |
| 6 | Thane 2011 (30 Dec) | 2011-12-27T00 | cyclone | no |
| 7 | Chennai 2015 (1 Dec) | 2015-11-28T00 | no surface low | yes |
| 8 | Kayalpattinam 2023 (17 Dec) | 2023-12-14T00 | low-pressure area, 946 mm | yes |
| 9 | Tirunelveli 2024 (12 Dec) | 2024-12-09T00 | low-pressure area | yes |
| 10 | Sirkazhi 2022 (11 Nov) | 2022-11-08T00 | low-pressure area | yes |
| 11 | Chennai 2021 (6 Nov) | 2021-11-03T00 | low-pressure area | yes |
| 12 | Chennai 2015 (15 Nov) | 2015-11-12T00 | low-pressure area | yes |
- Expected heavy days at 2 per event (the rate so far): events 1-6 -> about 22; 1-12 -> about 34. To be confirmed from IMD data BEFORE any GPU run.
- GPU: 1-6 = 5.4 h, 1-12 = 11 h per model variant (all 17 events about 15 h). Each candidate version needs the full set again, so: screen on the present 5, run the larger set only for the final candidate and its baseline.
- CPU work first: IMD rain by case_fetch for each event; ERA5 start library with the new times (LIBM_EXTRA); 0.25 deg SST pack for the new starts.
- Code for 7-12: r5_ls.py always passes a storm to the global start and the scorer needs a track; both need a "no storm" path (rain-only score). Not written here.
- Keep it honest: choose the events now, before results. Ditwah and the non-cyclone events were never used in tuning the 9 km -> use them as the independent set.
- What it buys: the landfall-day gap has 2 SE 0.53 with 5 storms; if events scatter the same, about 0.36 with 11 and 0.29 with 17. A 0.4 gap becomes visible, a 0.1 difference still will not.

Sources: Jayanthi & Sen Sarma ring values in https://severeweather.wmo.int/TCFW/NewDelhi_Training2022/5_tcrainfall-bg1.pdf ; TRMM tropical-storm mean about 3 in/day within 50 km: https://www.nhc.noaa.gov/jht/final_rep/R-CLIPER_final.pdf (both read through a summary tool, not page by page).
Reproduce: docs/agents/rain/{p,p2,w1,w2,w3,w4}.py.
