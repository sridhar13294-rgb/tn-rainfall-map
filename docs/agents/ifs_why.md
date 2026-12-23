# ifs_why: why does the first IFS convection (phys_ifs 1) stop Nivar's over-deepening? (package deep, started 23 Dec 09:32 IST)
**My forecast was wrong.** docs/agents/deep.md (23 Dec) said the phys_ifs 1 runs were "expected NOT to help", from a column with prescribed ascent. tn-ifs-nivar: 48 h pressure error 0.5 hPa (base 35.6).
Why the column misled: its ascent is fixed, so it cannot show what decides the storm - whether the column heating calls for MORE ascent. The hand-over share alone is not a forecast.

## 1. Registered 23 Dec 09:33 IST, before computing
Hypotheses (phys_ifs 1 = v1; base = present scheme):
- W1 false cooling: v1 loses energy (package ifs2: 31 W m-2 mean over deep columns, up to 242). For a cyclone the size that counts is the sea's enthalpy flux (~200-300 W m-2) minus radiation. SUPPORTED if in the forced column the
  false loss at F = 3 and 6 mm/h is >= 25 % of the surface enthalpy flux, and closing it (option lf_fix, energy closed) raises the column's mid-tropospheric temperature at 24 h by >= 0.5 K.
- W2 earlier stabilisation: v1 rains over more columns in the first hours, so no instability is left for a burst. SUPPORTED if in the Nivar maps the area with rain >= 1 mm within 300 km in hours 0-6 is >= 1.5 x base and the
  base's burst (>= 100 mm cell) comes later in a region that had < half of v1's early rain.
- W3 weaker feedback: the core rain grows less with the wind. From maps: slope of rain inside 150 km against mean wind at 100-300 km; SUPPORTED if v1's slope is <= half the base's before 48 h.
- W4 drying: column vapour is not in these maps (no R5_MOIST) - cannot be judged from the runs; column only.
- W5 heating height: heating-weighted mean pressure of the scheme + grid heating in the column; SUPPORTED if v1 differs by >= 50 hPa from base at F = 3.
More than one may hold. A 3-D proof needs the pair v1 / v1 + lf_fix on the GPU.

### Result 23 Dec 09:34 IST, maps (Nivar, CMB-A* / v1, rain within 300 km of the observed centre)
| 6-h window ending | mean rain mm | cells >= 50 mm % | largest cell | core rain < 150 km | wind 100-300 km |
|---|---|---|---|---|---|
| 6 | 10 / 13 | 0 / 0 | 91 / 76 | 7 / 19 | 5.7 / 4.9 |
| 12 | 12 / 17 | 2.4 / 0.1 | 120 / 71 | 14 / 14 | 5.2 / 7.4 |
| 18 | 17 / 20 | 5.7 / 0.6 | 320 / 86 | 30 / 16 | 7.1 / 8.3 |
| 30 | 20 / 20 | 4.6 / 1.0 | 235 / 165 | 36 / 25 | 9.0 / 10.2 |
| 48 | 33 / 26 | 12 / 13 | 347 / 111 | 84 / 42 | 11.2 / 10.9 |
- W2 NOT supported: raining area the same (1.00 / 0.89 in hours 0-6), and the later burst cells had the same early rain (12.4 / 13.0 mm).
- W3 NOT supported as registered: core rain grows 11.0 (base) and 7.1 (v1) mm/6 h per m/s; v1 is 65 % of base, limit 50 %. Direction as expected.
- NEW, found after seeing the data (information): for the first 30 h both runs rain THE SAME total within 300 km and have the same outer wind. The difference is where: the base packs it into few cells and the core, v1 spreads it.
### Registered 23 Dec 09:34 IST, before running: WTG-1 (a column whose ascent RESPONDS, the fault of CAP-1)
Weak-temperature-gradient column (Sobel & Bretherton 2000; Raymond & Zeng 2005): between 850 and 150 hPa the ascent removes the temperature departure from a fixed reference profile within tau = 3 h, linear to 0 at the ground below 850;
same reference for all; T and q free, 5 days, scores days 3-5; wind 10, 15, 20, 25 m/s, sea 28.5 C. Versions: base, v1, v1 + lf_fix (energy closed), v2 (ifs2 branch).
Readings: burst-prone = rain rising steeply with wind. W1 SUPPORTED if v1 rains <= 60 % of base at 20 m/s and lf_fix returns at least half of the difference. If lf_fix changes < 20 % of the difference, false cooling is NOT the reason.

### Result 23 Dec 09:46 IST. First a fault in my own column test
CAP-1/2/3 used centred vertical advection with a 252-s forward step: unstable above ~1 Pa/s. That produced the NaN at 12 mm/h in ALL versions and **the 38 K cooling at 500 hPa: my artefact, not a fault of v2**. Corrected (upwind, 36-s sub-steps):
v2 at 6 mm/h -2.7 K, at 12 mm/h -3.3 K (base -1.0 / -0.3, v1 -1.6 / -2.6). The earlier shares barely move for base and v1; v2's change:
| forcing mm/h | scheme's share base / v1 / v2 | sea enthalpy flux W m-2 base / v1 / v2 | lowest-level humidity g/kg |
|---|---|---|---|
| 0.5 | 92 / 30 / 97 % | 130 / 13 / 148 | 20.8 / 24.3 / 20.2 |
| 1 | 63 / 16 / 90 | 137 / 14 / 138 | 20.7 / 24.3 / 20.7 |
| 3 | 32 / 8 / 65 | 159 / 14 / 166 | 20.3 / 24.3 / 19.5 |
| 6 | 20 / 4 / 63 | 168 / 15 / 200 | 20.0 / 24.3 / 20.7 |
| 12 | 10 / 1 / 51 | 161 / 12 / 227 | 20.4 / 24.2 / 17.8 |
(CAP-3, share >= 50 % at 3 mm/h: with the corrected test v2 meets it, 65 %. The 48 % in deep.md is superseded.)
- W1 (false cooling) NOT supported: loss 7-11 W m-2 = 4-6 % of the base's sea flux (it exceeds 25 % only of v1's own, choked flux); closing it (lf_fix) changes 500 hPa by 0.02-0.12 K (limit 0.5) and nothing else.
- W5 (heating height) NOT supported: 549 vs 544 hPa at 3 mm/h (limit 50).
- **NEW W7: v1 chokes the sea's heat supply.** Under v1 the lowest layer fills up to 24.3 g/kg (saturated against the 28.5 C sea) and the enthalpy flux falls to a tenth (14 vs 159 W m-2). v2 and the base keep it open.
- WTG-1: v1 (with or without lf_fix) shuts down completely (rain 0.03-0.05 mm/h, flux 5-8 W m-2) at every wind; base 0.3-0.8 mm/h; v2 0.25-1.4 with large swings (95 % value up to 4.0; two winds went non-finite - my responsive ascent
  is not robust with v2, cause not separated). W1's registered reading: v1 <= 60 % of base met, lf_fix returns 0 % of the difference -> **false cooling is NOT the reason.**
### Registered 23 Dec 09:46 IST, before running: W7 test
Forced column at 1 and 3 mm/h: (a) flux of v1 / base at 6, 12, 24 h - W7 can matter for Nivar's first 48 h only if v1 is < 50 % of base by 12 h; (b) is it the cloud-base cap (100 m mixing depth in moist air) together with v1's missing ventilation?
Yes if v1 with bl_lcl 0 recovers >= half of the lost flux. (c) map evidence: domain water budget is not available (no R5_MOIST) - the sea flux of the real run cannot be confirmed from the stored files.

### Result 23 Dec 09:59 IST, W7 test: (a) and (b) met in the column
| sea enthalpy flux W m-2 after | 1 h | 3 h | 6 h | 12 h | 24 h |
|---|---|---|---|---|---|
| base, 3 mm/h | 181 | 160 | 158 | 164 | 148 |
| v1 | 184 | 135 | 71 | **23** | 10 |
| v1, cloud-base cap off (bl_lcl 0) | 197 | 178 | 154 | 129 | 113 |
| v1 + bl_vh 2 | 186 | 148 | 117 | 109 | 109 |
(a) v1 is at 14 % of the base after 12 h (limit 50 %). (b) removing the cap returns 73 % of the lost flux (85 % at 1 mm/h; limit 50 %).
Mechanism in the column: v1's weak convection does not carry vapour out of the lowest layer -> it moistens -> its cloud base sinks -> our cap cuts the mixing to 100 m -> the thin layer saturates -> evaporation stops.
Two known defects lock each other: v1's starved closure (condensate load counted twice, package ifs2 #11) and our cloud-base cap (deep.md).

## 2. Answer, with its strength
- **Best-supported reason why v1 stops Nivar's over-deepening: it starves the storm of sea heat - probably the right pressure for a wrong reason.** Shown in a column; NOT shown in the storm: neither humidity nor evaporation of tn-ifs-nivar was saved.
  For it: rain over the whole area is equal for 30 h and then 12-21 % lower than the base (36-60 h). Against a full shut-off: v1 still reaches 977 hPa / 41 m/s at 72 h; in 3-D, wind brings in drier air and mixes, which my column lacks.
- Second difference, seen in the maps: v1 spreads the same rain wider (cells >= 50 mm at 12-18 h: 0.6 vs 5.7 %). Why, I cannot say: in the forced column v1 hands MORE to the grid than the base. Open.
- Ruled out in the column: false cooling (W1), heating height (W5). Not supported by the maps: earlier stabilisation (W2). Undecided: core feedback (W3, 65 % of base, limit 50 %), drying (W4).
- One storm only. v1's gain on Nivar should not be adopted as a fix before the sea flux of a real run is seen.

### PREDICTION for v2 on Nivar (23 Dec 09:59 IST, before any v2 GPU run)
v2 re-opens the sea flux (166 against 159 base, 14 v1 at 3 mm/h) and keeps 51-65 % of the core rain in the scheme (base 10-32 %).
1. 48 h pressure bias between -10 and -28 hPa (base -36, v1 about 0): the over-deepening comes back in part. My single best guess: -18.
2. Largest 6-h cell rain in hours 12-18: 80-160 mm (base 320, v1 86); share of cells >= 50 mm within 300 km below 3 % (base 5.7).
3. Wind maximum inside 60 km reaches 12 m/s later than in the base (18 h) by at least 6 h.
Wrong if: bias better than -8 hPa (then starvation is not needed to explain v1, spreading the rain is enough) or worse than -30 (then the scheme's share of the rain does not matter either).

## 4. GPU tests (each: tn-ifs-nivar's command + the change, + R5_CORE3D=1 R5_MOIST=1; about 1.2 h each)
1. **v2 on Nivar** (cfg cand2_d10_sshr_cmb1_ifs2) - tests the prediction. 2. **v1 + bl_vh 2 on Nivar** (add "bl_vh": 2 to the _ifs config) - the deciding test of starvation: if the 48 h depth returns by >= 10 hPa, v1's gain was starvation.
3. CMB-A* on Nivar once more with the outputs on is NOT needed first: the v1 and v2 runs already give humidity and evaporation.
The remaining tn-ifs-* (phys_ifs 1) jobs: run them only with R5_MOIST=1 R5_CORE3D=1; without them they cannot answer this.

## 2b. New runs read 23 Dec 15:28 IST (information, own reading of the maps; registered verdicts are the main session's). The v2 prediction above is unchanged.
| 48 h pressure bias hPa | base | v1 | sea rain over the domain 24-48 h, v1 / base |
|---|---|---|---|
| Nivar | -36 | 0 | 0.81 |
| Mandous | -21 | -11 | 0.84 |
| Fengal (72 h) | -17 (-32) | -8 (-22) | 0.79 |
| Michaung | +1 | +5 | 0.75 |
- v1 makes ALL four storms weaker, including Michaung, which was not too deep. That looks like a general brake, not a cure aimed at the fault.
- Sea rain is 7-16 % lower in v1 in the first day and 16-25 % lower on the second. Less evaporation would do this, but the column's 85-90 % loss of sea flux cannot be the size in the runs: starvation, if real, is partial there.
- v1 cuts the bursts but not everywhere (Mandous 166 mm at 6-12 h against 261; Fengal 179 against 117).
- RP-1 Nivar (falling rain as tracer): 48 h 960 hPa against 958, largest cell at 12-18 h 232 mm against 320. The bursts are smaller, not gone (>= 100 mm), and the depth does not change: neither of RP-1's two readings is reached on this storm.
  Instant fall-out of rain is therefore not shown to be the cause; my lead candidate (deep.md J3) is weaker, not refuted.

## 3. R5_CORE3D=1 (output only) - registered 23 Dec 09:48 IST: with the option on, every state and carry array after 1 h of a 40 x 36 box round Michaung is bit-identical (0) to the run without it; unset run identical to the code of branch cases;
fields finite, column vapour from the box = the model's; heating at an active convection call not zero.
**Result 23 Dec 15:28 IST: MET.** 28 state and carry arrays: branch cases vs new code unset 0; unset vs on 0; the standard maps identical. Fields finite; column mass closes (surface pressure minus layer sum = lid 3000 Pa); heating non-zero in all schemes that act.
Box size full 9 km domain: 57 x 57 x 75, 15 MB per time, 44 MB for 12, 24, 48 h (hours via R5_CORE3D_H). Keys c3_<field>_<hhh> in *_rain.npz; index of the box corner and centre in c3_ij. One side physics call per time.
Tested for CMB-A settings in a small box; NOT tested with R5_RAINP, phys_ifs 2 or on the GPU. The heating is the value at that moment (convection held up to 21 min), not a 6-h mean.
