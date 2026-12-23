# Why the 80 km run dries Gaja's core between 12 and 24 h

## Registered before computation (23 Dec 03:56 IST)
Known from rain3.md: T170 minus ERA5 at 24 h: column water -7.9 kg/m2, west-half 700 hPa humidity 43 / 81 %, 500 hPa swirl 1.9 / 4.0 m/s; start (0 h) equal within 1 kg/m2 and 0.6 m/s.
**G5 moisture budget** (T170, 20-min data, 300 km circle moving with the storm, 5 storms, 0-48 h): d(column water)/dt = horizontal flux through the moving edge (storm-relative, by level) + evaporation - rain.
Evaporation is a bulk estimate, the rest is measured; residual must be <= 20 % of the rain, else terms are indicative only.
Split of the edge flux: mean inflow (convergence) and eddy part (dry air in on one side, moist out on the other), by layer (ground-850, 850-600, 600-300 hPa).
Reading: "dry-air import" if the eddy part explains >= half of the 12-24 h loss; "rained out" if rain exceeds convergence + evaporation by >= half of the loss; "convergence collapse" if the mean inflow drops by >= half of what it was at 0-12 h.
**G6 winds or moisture?** Same edge flux at 12 and 24 h with (a) run winds + run humidity, (b) ERA5 winds + run humidity, (c) run winds + ERA5 humidity, (d) both ERA5 (925-300 hPa levels only, same circle about each own centre).
The factor whose swap removes most of the run-minus-ERA5 difference is the leading one.
**G7 where is the mid-level vortex lost?** Mean tangential wind 100-300 km at 850/700/500/400 hPa about each field's own centre, along the chain ERA5 0.25 deg -> library 1.5 deg/13 levels -> T170 grid -> after relocation -> save 0 -> 1, 3, 6, 12, 24 h.
A step "weakens" it if it takes >= 15 % off the 500 hPa value. If the library or the relocation does, a better 80 km start is proposed and coded (default off, own name); if the loss comes after hour 0, a better start is NOT the cure and I say so.
**G8 start vs drift:** the ERA5 1 deg fields at 12 h (truth) give the target swirl.

## Registered 23 Dec 04:19 IST, before the code: option ana_hr (default off) - the 80 km start from ERA5 0.25 deg / 37 levels inside the storm box
Reason (G7, measured): from ERA5 0.25 deg to our hour 0 the 500 hPa swirl falls 13 / 21 / 13 / 4 / 26 % (Nivar, Michaung, Mandous, Fengal, Gaja). Package bc owns the relocation centre (reloc_vo 3); ana_hr only changes the ANALYSIS fed to it, so both combine.
Method: the 37-level pack (hric_fields.npz, 65-100E, 0-28N) averaged 3 x 3 (0.75 deg, the T170 cell) replaces T, q, u, v and sea-level pressure before the relocation, weight 1 inside, falling to 0 over the outer 4 deg of the box; outside the box the library is only re-interpolated to the finer level list.
Local checks, 5 starts, on the T170 grid before relocation: (a) unset: bit-identical fields; (b) outside the box identical to the library at the library's own levels (1e-6); (c) 850 and 500 hPa swirl (100-300 km) >= 95 % of the same ERA5 0.25 deg field averaged to 0.75 deg
and, for 500 hPa, not below today's start in any storm; (d) sea-level pressure step in the 4-deg blending zone: RMS(new - library) <= 1 hPa; (e) finite, q >= 0; (f) after relocation with reloc_vo as now: finite. Then one full Model.init (real spectral start) under the machine lock: swirl at 850/500 hPa kept >= 90 % of (c)'s.
A better swirl at hour 0 is NOT expected to cure Gaja by itself: the later loss (3.7 → 3.4 by 24 h while ERA5 holds 5.0) and the misplacement are separate.

## Results (23 Dec 04:26 IST)
### Main finding: the 80 km start puts Gaja's circulation 179 km from the true place, in dry air
| | Nivar | Michaung | Mandous | Fengal | Gaja |
|---|---|---|---|---|---|
| Circulation centre to best track, before relocation (km) | 45 | 40 | 67 | 78 | **57** |
| after relocation = our hour 0 | 102 | 40 | 25 | 78 | **179** (14.3N instead of 12.7N) |
| Column water in the ring 250-400 km, true place / where we put it | 61.9 / 61.7 | 63.3 / 63.3 | 62.2 / 62.3 | 63.0 / 62.5 | **59.2 / 55.2** |
| driest quarter of that ring | 59.5 / 58.8 | 60.9 / 61.0 | 60.5 / 60.6 | 59.5 / 59.5 | **47.9 / 37.3** |
The analysis had Gaja almost right. The relocation reads the shift from the sea-level-pressure low (a flat trough, 1007.2-1007.3 hPa over ~450 km) and moves the WINDS by it: north, against the dry air. Same defect as found
independently by package bc (their part 2, 23 Dec 03:43); new here is the consequence: only Gaja has dry air within reach, so only Gaja dies of it.

### G5 moisture budget of the 80 km run (300 km circle moving with the storm; mm)
| Gaja | change | mean inflow | eddy (dry in / moist out) | evaporation | rain | residual |
|---|---|---|---|---|---|---|
| 0-6 h | -2.1 | 7.8 | 0.1 | 1.4 | 10.8 | -0.6 |
| 6-12 h | -1.5 | 8.2 | **-2.4** | 1.4 | 8.6 | -0.2 |
| 12-18 h | -1.0 | 8.3 | **-2.3** | 1.6 | 9.4 | 0.8 |
| 18-24 h | -1.8 | 5.2 | **-2.1** | 1.6 | 7.3 | 0.9 |
| Gaja 12-24 h | -2.8 | 13.5 | **-4.4** | 3.2 | 16.8 | 1.7 |
| other 4 storms, 12-24 h | +0.6 to +1.1 | 15.9-20.2 | -1.5 to 0.0 | 2.8-3.9 | 17.6-21.5 | -3.2 to 2.3 |
- 12-24 h loss 2.8 mm, eddy part -4.4 → **dry-air import** by the registered rule (>= half). It comes in between 850 and 300 hPa (-1.8 and -2.4), not in the lowest layer.
- 0-6 h loss: rain exceeds inflow + evaporation → "rained out" there. "Convergence collapse" (half of the 0-12 h inflow) NOT met: 8.0 → 8.3 → 5.2 per 6 h.
- Residual 9-12 % of rain in Gaja to 24 h (met); 21 % at 24-48 h, and 30-90 % in Michaung and Mandous at 0-12 h (cloud water building up is not in the budget) → those periods are indicative only.
- The 24 h loss here is 6.4 mm, less than the 7.9 against ERA5 quoted in rain3.md: that number compared two different places.

### G6 winds or humidity? (925-300 hPa, mean of 6-24 h, mm per 6 h)
| | run minus ERA5 inflow | gap closed by ERA5 winds | by ERA5 humidity |
|---|---|---|---|
| Nivar | -8.0 | 8.2 | 0.2 |
| Michaung | -9.4 | 10.1 | 0.1 |
| Mandous | -8.9 | 9.8 | -0.3 |
| Fengal | -7.2 | 7.2 | 0.0 |
| Gaja | -3.0 | 1.5 | 1.8 |
- **Gaja is the only storm where humidity matters**; there it is half of the gap.
- **In the other four the winds are the whole gap: a second, general fault.** At hour 0 the inflow equals ERA5's; within 3-12 h most of the 925-850 hPa radial inflow is gone (Nivar -1.8 → -0.6 m/s by 3 h, Mandous -2.0 → -0.6, Fengal -2.0 → -1.3 by 12 h;
  ERA5 keeps -1.2 to -3.3). Over the FULL column (which includes the inflow below 925 hPa) the shortfall is smaller but there: run / ERA5 at 12-24 h = 7.3 / 13.4 Michaung, 9.9 / 17.3 Mandous, 8.8 / 9.1 Fengal, 8.6 / 10.8 Gaja, Nivar (6, 18 h) 7.0 / 11.7 mm per 6 h.
  Our inflow is also shallower, in line with the boundary-layer review (review_bl.md). ERA5's inflow is a model-plus-observation value, not a measurement.

### G7 where is the mid-level swirl lost? (500 hPa, 100-300 km, own centre, m/s)
| step | Nivar | Michaung | Mandous | Fengal | Gaja |
|---|---|---|---|---|---|
| ERA5 0.25 deg | 4.7 | 4.7 | 6.3 | 7.2 | 5.0 |
| library 1.5 deg, 13 levels | 4.4 | **3.9** | 6.1 | 7.9 | 5.3 |
| on the T170 grid | 4.4 | 4.1 | 5.9 | 7.0 | **4.4** |
| after relocation | 4.2 | 3.8 | 5.6 | 7.0 | 3.8 |
| run hour 0 | 4.1 | 3.7 | 5.5 | 6.9 | 3.7 |
| run 12 h (ERA5 12 h) | 3.9 | 5.6 (6.8) | 6.7 (10.4) | 7.2 (7.8) | 4.1 (5.0) |
| run 24 h (ERA5 24 h) | 5.9 | 6.5 (8.8) | 8.4 (10.0) | 6.1 (8.5) | **3.4 (5.0)** |
- Start chain: -4 to -26 % (mean -15 %). Registered 15 % per step: the library for Michaung (-17 %), the grid step for Gaja (-17 %); relocation -14 % for Gaja (just under).
- But the larger gap opens AFTER hour 0 in every storm: ERA5 spins up, our run lags. So the start is part of it, not all. Only 5 storms, ERA5 1 deg against T170: differences below about 0.5 m/s mean nothing.

### 5-why (Gaja)
Too weak and dry → its mid-level air dries 6-24 h → dry air enters on the 850-300 hPa levels → the storm sits 180 km too far north, beside that air, with a 26 % weaker mid-level swirl → the relocation moves the winds by the offset of a flat pressure trough, and the start fields are coarse.

### Option ana_hr (80 km start from ERA5 0.25 deg / 37 levels in 65-100E, 0-28N; env R5_GANA=<hric_fields.npz> in r5_ls.py; default off)
Local checks, 5 starts: all met. (b) outside the box 0; (c) swirl against ERA5 at 0.75 deg: 850 hPa 99-103 % (today 83-95 %), 500 hPa 96-111 % (today 87-99 %), no storm below today; (d) sea-level pressure step in the blend zone 0.07-0.11 hPa RMS; (e), (f) finite.
After today's relocation the 500 hPa swirl becomes 4.4 / 4.2 / 6.1 / 7.1 / 5.0 (now 4.2 / 3.8 / 5.6 / 7.0 / 3.8). Gaja's circulation is still misplaced (13.6N, about 100 km) → **ana_hr alone is not the cure; use it with bc's reloc_vo 3.**
Fits the one-combined-model rule: with R5_HRIC the 9 km starts from the same 0.25 deg analysis, so start, boundary and global run agree.

### Full start check of ana_hr (23 Dec 09:29 IST; real Model.init with spectral transform, Gaja and Mandous): met
Unset: the hour-0 state equals the stored GPU run's save 0 (max wind and temperature difference 0.000) → the option changes nothing when off, and this check reproduces the production start.
With ana_hr: 850/500 hPa swirl Gaja 7.3 / 5.1 (now 6.6 / 3.7), Mandous 9.6 / 6.0 (now 8.5 / 5.5) = 98-102 % of the local-check values (limit 90 %); finite.

### What is NOT shown
- That a correctly placed, stronger Gaja survives: no forward run was made. The general inflow loss in the first 3-12 h stays, and could still kill it.
- The cause of that inflow loss (all storms). Candidates: the start is unbalanced after relocation and filtering, slow start-up of the convection scheme, the shallow boundary layer. Not separated here.
- Whether ana_hr helps the storms outside the box or the rest of the globe (nothing changes there by design).

### Recommended GPU tests, by gain per GPU hour
1. **Global run only, Gaja, 48 h (no 9 km run; well under an hour), three starts:** bc's reloc_vo 3; reloc_vo 3 + ana_hr; ana_hr alone. One variant per job. The current run is on disk as the control.
   Command change to r5_ls.py global: R5_GANA=/kaggle/working/hric_fields.npz (input hric_fields.npz) for ana_hr; reloc_vo 3 as a config entry (package bc).
   Reading, fixed now, 300 km about the storm at 24 h: placement is the cause if with reloc_vo 3 the eddy (dry-air) part over 12-24 h falls from -4.4 to above -1.5 mm (the range of the other storms) AND the 500 hPa swirl is >= 4.5 m/s (now 3.4; ERA5 5.0).
   If the dry-air part falls but the swirl does not hold: the inflow loss is the next cause. If neither: my reading is wrong.
2. If 1 is met: the full chain (global with both options + 9 km with R5_HRIC=<the same hric_fields.npz>, R5_MOIST=1) on Gaja, then on all 5 storms, judged by the VI-1 rules.
3. For the general inflow loss: save the global run's tendencies by process for the first 12 h of Mandous (largest shortfall). Diagnosis only.
**Consequence for tests already queued:** VI-2 and HR-IC start the 9 km storm in the right place, but their boundary still comes from the 80 km run with Gaja about 180 km too far north. Read their Gaja result with that in mind (bc's R5_VI_LBC addresses it).

Corrections to rain3.md: "ERA5 keeps the dry air out, our model does not" is incomplete. Our storm was put next to the dry air by our own start. The registered test there (HR-IC / VI-2 with R5_MOIST) stays valid for the 9 km core.
Scripts: docs/agents/rain/{g5,g6,g7,g7a,g9,g10,g11}.py.
