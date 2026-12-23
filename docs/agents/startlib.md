# A finer start library for both models

## Registered 23 Dec 16:16 IST, before computation (data on disk: hric_fields.npz, 5 starts; today's library)
Method: every candidate start is cut from the same ERA5 0.25 deg / 37-level pack (horizontal mean, level subset), sampled at the T170 nodes, put on the model's 32 layers, and given to the global model's own physics with frozen dynamics (4 calls). No relocation, so only the resolution differs.
Reference "direct ERA5": the same physics on the full 0.25 deg columns, 60 layers.
Score: rain (= heating) at hour 0 within 300 km of the analysed storm; also swirl at 850/500 hPa (100-300 km) and share of columns saturated somewhere.
**Library accepted if** (S1) 5-storm mean hour-0 rain within +-25 % of the reference and no storm below 0.6 x; (S2) swirl at 850 and 500 hPa >= 95 % of the reference in every storm; (S3) saturated share within 15 points of the reference (5-storm mean).
**Which part matters:** 1.5 deg / 37 levels and 0.75 deg / 13 levels are compared with 0.75 deg / 37; the one that loses more is the main fault.
**Live levels:** the 14 ECMWF open-data levels, then 14 + one group of missing levels at a time. The groups that win back most of the loss are "the levels that matter".
Builder checks: writes the same keys as the old library; r5_ls.py and mm2.init read it unchanged; dry run with a fake store.

### First pass read; registered 23 Dec 16:18 before the second pass
Added because of the first pass: (i) 0.5 deg grid (every second 0.25 deg point, no averaging) / 37 levels, same limits S1-S3; (ii) live remedy "ML": the missing 950 and 975 hPa from the 1000 and 925 hPa values with ONE share per level and variable, taken from the OTHER four storms (sea points within 500 km):
X(p) = X925 + a (X1000 - X925). Accepted as a live stop-gap if S1 holds. (iii) which of 950 or 975, and temperature or humidity, carries the effect.

## Results (24 Dec 05:17 IST)
Rain at hour 0 within 300 km, 5-storm mean (mm/h); reference = direct ERA5 0.25 deg, 60 layers = 1.07:
| Start | rain | worst storm / ref | saturated % (ref 45) | swirl 850 / 500 hPa, worst storm |
|---|---|---|---|---|
| 1.5 deg / 13 levels (today) | 0.42 | 0.27 | 20 | 0.82 / 0.75 |
| 1.5 deg / 37 | 1.20 | 0.97 | 29 | 0.82 / 0.75 |
| 0.75 deg / 13 | 0.70 | 0.45 | 33 | 0.96 / 0.94 |
| 0.75 deg / 37 (= ana_hr) | 1.12 | 0.95 | 43 | 0.97 / 0.94 |
| 0.5 deg / 37 | 1.10 | 0.97 | 42 | 0.97 / 0.94 |
| 0.25 deg points / 37 | 1.07 | 0.95 | 45 | 0.98 / 0.95 |
| 0.75 deg / 14 live levels | 0.70 | 0.45 | 33 | 0.96 / 0.94 |
- **Rain needs the LEVELS, swirl needs the finer GRID.** This sharpens inflow80.md: the lost instability is mainly vertical.
- S1 and S3 met by all 37-level starts at 0.75 deg or finer. **S2 (swirl >= 95 % in every storm) NOT met by 0.75 and 0.5 deg** (0.94 at 500 hPa in the worst storm); only the 0.25 deg points pass (0.95). So the storm box is stored at 0.25 deg; 0.5 deg serves the rest of the globe.
  ana_hr averages 3 x 3 points and so sits at 0.94: a small loss, left as it is because it is now part of the adopted baseline.

## Builder: scripts/cyclone/cyc_start.py (+ data/cyclone/start_sets.json: dev5, x1, rainx1 = 23 starts)
- Per start: startr (box 0.25 deg / 37 levels, layout of hric_fields.npz), startg (global 0.5 deg / 29 levels 50-1000 hPa, layout of libm_*), startsst (0.25 deg SST). One file per start instead of one big pack: a job loads only its own.
- Dry run with made-up fields: met. Keys, order and directions equal the old files; r5_link.hric_columns and the model's to_nodes read them; rounding error on real data T 0.016 K, wind 0.004 m/s, q 5e-7.
- Size per start: box about 7 MB, global about 65 MB (estimated from the measured compression 0.53 of raw), all 23 starts about 1.7 GB in 69 files; GitHub allows 2 GB per file.
- Time: the 5-start box library took 35-51 min on GitHub, so about 7-10 min per start: X1 box about 1.5-2 h, everything about 3-4 h; workflow limit 350 min. An estimate; reading 3 variables at once may shorten it.
- NOT tested: the real ERA5 download, the upload, and any model run from startg.
- Caution for startg: it also brings finer terrain and land mask into the 80 km model. That is a second change; test it apart from the finer atmosphere. Until then use the old library + R5_GANA (the adopted way).

Workflow text: docs/agents/startlib_workflow.txt (step 1 = X1 box first).

## Live operation (ECMWF open data has 14 levels)
- The 14 levels bring only 0.70 of 1.07 mm/h, and 45 % in the worst storm: live, the slow first day would come back.
- **The levels that matter are 950 and 975 hPa** (the moist mixed layer near the sea). Adding one group to the 14: 975 alone 1.16, 950 alone 1.37, both 1.40; any group between 900 and 350 hPa or above: 0.58-0.70, no gain.
  Two added levels alone overshoot (+31 %); the full GFS level list gives 1.16 (+8 %, S1 met) and 43 % saturated.
- **What replaces them:** the GFS analysis has 950 and 975 hPa and the 50 hPa steps → ECMWF values + GFS detail (R4 in ops2.md). The numbers above use ERA5 as a perfect GFS: an upper limit, a real GFS file is still to be tried.
- Stop-gap if GFS is late, registered version (temperature, humidity and wind filled from fixed shares): 1.46, +36 %, NOT met. Temperature only: 1.19, S1 would be met, but I saw that after the fact, so it needs a fresh test (X1 starts).
  The shares are very stable over the 5 starts: temperature keeps 0.24 / 0.57 of the 1000-minus-925 hPa difference at 950 / 975 hPa.
Scripts: docs/agents/rain/{sl,sl2}.py.
