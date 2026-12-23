# Package bc: does the 80 km flow (trade winds) pass smoothly into the 9 km area? (regional_spec 8b)

## 22 Dec 22:09 IST — REGISTERED BC-1b (existing runs, no GPU; written before any number was computed)
Runs: CMB-A* (Mandous, Fengal, Gaja with 850/200 hPa; Nivar, Michaung maps have only the lowest level + MSLP), VI-1 (5), HR-IC (Nivar, Michaung), HR-IC + VI-1 (Nivar, Michaung).
Global = lb_*.npz (boundary run), 850/200 hPa by ln p, bilinear to the 9 km points. Every 6 h to the end of the run.
- B1 (gate, limits of BC-1a unchanged, as registered 21 Dec 09:43): interior (> 20 cells from every edge), 500 km around the 9 km, global and best-track centres masked: |mean u|, |mean v| difference <= 1.0 m/s at 850 and at 200 hPa and |MSLP| <= 1.0 hPa at every time, all storms; linear drift <= 0.5 m/s/day, 0.5 hPa/day. Times with < 3000 points left are reported but not judged. Lowest level: information.
- B2 (information) storm effect: the same without masks, and the difference with/without; run-to-run spread between starts (CMB-A*, VI-1, HR-IC) in the masked area.
- B3 (edge, gate): in bands 0-4, 5-9, 10-19, 20-39 cells from the edge, 24-72 h, sea only: (i) rain rate of the 9 km run in bands 5-9 and 10-19 must be within 0.5-2.0 x the 20-39 band after dividing by the same ratio in the global rain; (ii) grid noise (RMS of 850 hPa wind and MSLP minus their 5 x 5 mean) in 5-9 and 10-19 <= 1.5 x the 20-39 band. Reported per side.
- B4 (information) ERA5: Michaung (era/michaung_2023.npz, whole run) - 9 km and global minus ERA5, same masks: is the 9 km drift towards or away from the truth?
- B5 steering: 300-600 km ring mean 850 and 200 hPa around the BEST-TRACK centre, 9 km minus global, against (9 km motion - global motion) over 6 h steps to 72 h. Reading: steering is a main cause of the 9 km track difference if the 850-hPa ring difference explains >= 50 % of the variance (r^2) of the motion difference with slope 0.5-1.5; <= 20 % → not the cause.
- BL-ratio of the relaxation zone (code reading) and nudging evaluated after these results.

## 22 Dec 22:12 IST — REGISTERED RLX-1 (local CPU test of the relaxation-zone width; before any run)
Why: BC-1b (computed 22:1x, results below) shows a 200 hPa wind mismatch of 4-6 m/s that opens within 3 cells just inside our 1 + 4 cell zone (45 km, less than ONE 78 km global cell). COSMO's guide asks for 10-15 cells and <= 0.25 of the domain; our approved spec (section 3) says 8-10. R3/R3-2 never tested this: their driver had the same 9 km resolution.
Option: R5_NRELAX=<n> (r3d.set_lbc nrelax; default 4 = unchanged). Set-up: dry core, 30 layers, lid 30 hPa, float32, dt 54 s, truth 160 x 104 periodic, window 96 x 64, boundary data every 11 steps, 18 h, widths 4, 9, 14; scored inside nd >= 18 for all widths.
- T1 (coarse driver): truth = 20 m/s westerly + 2 K bubble of 60 km radius starting 135 km inside the window; driver = truth averaged over 8 x 8 cells and interpolated back (the 80 -> 9 km jump). Score: RMS wind and theta error vs truth, hours 6-18.
- T2 (driver disagrees aloft): interior at 20 m/s, driver with +5 m/s southerly wind above 300 hPa (ramp 400-300 hPa). Score: RMS w in the band from the zone's inner edge to 6 cells beyond, and max |w| at nd >= 18, hours 6-18.
- Width recommended for a GPU test if T1 errors <= 1.05 x width 4's (both) AND T2 band RMS w <= 0.7 x width 4's. Otherwise not recommended.
- Unset option bit-identical: the default arrays from set_lbc are unchanged (max diff 0).

## BC-1b results (computed 22 Dec 22:12-22:20 IST; written 22 Dec 22:23). Scripts docs/diag/bc1b_*.py
**B1 NOT met overall: the low-level flow (trade winds, 850 hPa) is carried in with no lasting loss but with short episodes over the limit; the 200 hPa flow is not carried within the limit.** [reg: BC-1b B1 | inputs: 14 run maps, lb_*.npz | fail-5why: below]
Storm-masked interior, 9 km minus global, limit 1.0 m/s / 1.0 hPa at every time:
| | run-mean bias over the 12 runs with upper maps | largest single time | times over 1.0 |
|---|---|---|---|
| u 850 | -0.9 (Michaung) .. +0.2 | 0.6-2.8 | 0/20 (Nivar) .. 9/21 (Michaung) |
| v 850 | -0.1 .. +0.5 | 0.8-2.2 | 0/20 .. 5/24 |
| u 200 | -1.25 .. -0.1 | 1.9-6.1 | 2/20 .. 14/20 |
| v 200 | +0.4 .. +2.0 (same sign in every run) | 2.4-4.6 | 10/20 .. 17/20 |
| MSLP (14 runs) | -0.15 .. +0.17 | 0.47-0.82 | 0 of 304 → met |
- Drift: 850 hPa -0.45..+0.31 m/s/day (met, <= 0.5); MSLP <= 0.12 hPa/day (met); 200 hPa up to 0.92 (NOT met). MSLP was up to 1.63 hPa in BC-1a (old starts); with starts inside the box it is met everywhere.
- B2 storm effect: removing the masks changes 850 hPa run-means by up to 1.1 m/s (Mandous v) and 200 hPa by up to 1.2. Between starts of the same storm (CMB-A*/VI-1/HR-IC) the masked 850 hPa bias changes by <= 0.3 m/s (e.g. Michaung u -0.91/-0.91/-0.86): the environment bias belongs to the storm case, not to the start option.
- Rain and divergence of the interior follow the global model (6 h rain within ~+-30 % in most steps; Gaja is the exception, about half the global rain after 30 h), so the edges do not starve or flood the area.

**B3 edges.** (i) Rain: normalised ratio 0.78-1.82 in bands 5-9 and 10-19 (limits 0.5-2.0) → met in all 14 runs; highest Gaja (1.5-1.8, east/north edge next to the start storm). No rain band along the edges. (ii) Grid noise in band 5-9: 850 hPa 1.25-1.91, MSLP 1.07-1.88 x interior (limit 1.5) → NOT met in 8 of 14 runs (cmba Michaung, Mandous, Gaja; vi1 Michaung, Gaja; hric Nivar, Michaung; hrvi Michaung); band 10-19 is 0.55-1.04 → met. So the disturbance dies within 10 cells; no reflection reaching inward is seen. [reg: BC-1b B3 | inputs: maps 30-72 h | fail-5why: below]
- Where it comes from: RMS 9 km minus global wind by distance from the edge (VI-1, 30-72 h). 200 hPa: 1.4-2.5 m/s at 2-3 cells, 2.3-4.4 at cell 4, 3.8-6.2 at cell 5, then nearly flat (4-9 further in). 850 hPa: 0.8-2.0 → 2.0-3.3. The whole mismatch is taken up in ~3 cells (27 km).

**B4 truth check (Michaung only; ERA5 every 12 h to 108 h).** RMS wind error of the interior environment vs ERA5: 850 hPa global 4.56, 9 km 4.54 (VI-1), 4.45 (HR-IC), 4.32 (both); 200 hPa global 8.23, 9 km 8.60, 8.45, 8.41 m/s. Mean |u850| bias global 1.91 → 9 km 0.69-0.80. So where the 9 km environment leaves the global one it is as close to the truth at 200 hPa (within 5 %) and slightly closer at 850 hPa. One storm.

**B5 steering: NOT the cause of the 9 km track difference.** 132 six-hour steps: ring (300-600 km around the best track) 9 km-global wind difference explains 4 % (u850), 0.5 % (v850), 0.6 % (u200), 0 % (v200) of the motion difference (limit for 'not the cause' 20 %). The global centre is quantised to its 78 km grid, which adds ~3 m/s noise at 6 h, so 24 h steps were added after seeing this (information, 36 windows): 15 %, 1 %, 8 %, 0.4 %. Mid-levels (700-300 hPa) are not saved, so a pure mid-level steering error is not excluded. [reg: BC-1b B5 | inputs: maps, final_sc2.json tracks | fail-5why: n/a]

**fail-5why (B1 200 hPa, B3 noise):** (1) 200 hPa winds differ 4-9 m/s inside; (2) they differ from the first 12-36 h, growing with the storm's rain/outflow, which each model places differently - likely internal evolution, not a leak at the edge (inferred from the timing, not proven); (3) at the edge this difference has to vanish within the relaxation zone; (4) that zone is 1 + 4 cells = 45 km, narrower than one global cell (78 km); (5) root: set_lbc took WRF's default count, while our approved spec (section 3) says 8-10 cells and COSMO asks for 10-15; R3/R3-2 could not show it because their driver had the same 9 km grid. Effect shown: local noise in cells 5-9. Effect on track or rain: not shown.

## Boundary-code audit (r3d.set_lbc / stage_R / qv_update, r5_run)
| Item | Ours | Practice | Verdict |
|---|---|---|---|
| Width | 1 + 4 cells (45 km) | WRF default 1 + 4, user option [1]; COSMO rlwidth default 85 km, "10 to 15 times the grid mesh", <= 0.25 of the domain [2] | too narrow for an 80 → 9 km jump and against our own spec; option R5_NRELAX added |
| Weights | F1 ramp /(10 dt), F2 /(50 dt) on a 5-point smoother | WRF eq. 6.1 [3], same constants | ramp index is off by one: ours 4/3, 1, 2/3, 1/3 vs WRF 1, 2/3, 1/3, 0. Slightly stronger and one cell wider than WRF; harmless, default left alone |
| Outer row | pulled with 1/(2 dt) | WRF sets the value | not exactly specified; explains the MSLP noise in cells 0-4 (scoring already excludes 10 cells) |
| Update | every global step (20 min), linear in time to 252 s | R3-2 asked for 10 min (same-grid driver with fast waves); real driver is an 80 km model with a 20 min step, no finer data exist | acceptable |
| U, V, theta, phi', mu, Qv | all relaxed | WRF: same list [3] | same |
| W | relaxed to 0 (driver has no w) across the zone | WRF: zero-gradient in the specified zone, no relaxation [3] | ours damps real ascent in the zone; grows in importance with a wider zone; watch item |
| Cloud water | not carried at all in current runs | WRF: flow-dependent [3] | belongs to the cloud-transport item |
| Top | 30 hPa lid, implicit w damping in the top 7 km; no wind relaxation | WRF uses the same w-damping method (Klemp et al. 2008, spec section 3) | not re-tested here |

## Large-scale (spectral) nudging: evaluated, NOT coded
- Design if ever needed: U, V only, above 850 hPa, wavelengths > ~1000 km, rate 3e-4 s-1 or weaker (WRF typhoon study: u, v, >= 900 km, 3e-4 s-1 [4]; COSMO defaults pp_sn 850 hPa, wavenumbers 2 [2]; typhoon model nudged to an AI model: U, V, T, > 1000 km, 6 h, humidity left out [5]).
- Why not now: (1) those gains (track error -60..-77 % [4]) come from nudging towards an ANALYSIS; ours would be towards our own 80 km forecast. (2) B4: that forecast is not better than the 9 km environment. (3) B5: environment differences explain <= 15 % of the motion differences. (4) Ceiling: pulling the 9 km flow to the global one can at best bring the global model's track (176 km vs 185-194 now); it cannot make 9 km 'much better than global'. (5) The dev box is 1850 x 1690 km: > 1000 km waves are wavenumber 1 only.
- Reopen if: the driver becomes clearly better than 9 km in the environment (e.g. after GDAS/LETKF starts), or on the 40-100E production area over 5 days if BC-1b drift grows there.
Sources: [1] WRF user guide, lateral boundaries https://www2.mmm.ucar.edu/wrf/users/wrf_users_guide/build/html/dynamics/lat_bdy_conditions.html ; [2] COSMO user guide 5.05 sec. 6.3 https://www.cosmo-model.org/content/model/cosmo/coreDocumentation/cosmo_userguide_5.05.pdf ; [3] WRF-ARW tech note v3 sec. 6.4 https://apps.dtic.mil/sti/pdfs/ADA487419.pdf ; [4] https://www.mdpi.com/2073-4433/16/9/1028 ; [5] https://arxiv.org/html/2504.20852 . All read through the page-reading tool's extract, not the full PDF.

# Part 2: one storm position at all scales (boundary still carries the unmoved storm)

## 23 Dec 03:43 IST — FINDING (input defect in the 80 km start; measured before any new code) and REGISTERED checks
- The global start already has storm relocation (storm_mode relocate + reloc_sub), yet its storm is NOT at the best-track point. Ring-wind (75-300 km, 700-900 hPa) circulation centre, distance to IBTrACS: ERA5 0.25 deg analysis 33 / 16 / 70 / 66 / 59 km (Nivar, Michaung, Mandous, Fengal, Gaja; mean 49) → our T170 start 102 / 40 / 25 / 78 / 179 km (mean 85). The relocation made the wind centre WORSE in 4 of 5.
- 5-why: (1) 9 km start and boundary carry a misplaced storm; (2) the 80 km start puts it there; (3) mm2.bogus takes the SEA-LEVEL-PRESSURE low as the storm centre and shifts the winds by the same amount; (4) in these depressions the low is only 0.8-4.4 hPa deep on a 300 km ring and lies up to 106 km from the wind centre; (5) root: wrong centre used for the wind shift. Known since 29 Nov (reloc_vo registrations): reloc_vo 2 (each level by its own vorticity centre) cut the hour-0 offset 91 → 56 km on 42 storms and 72-h error 341 → 329 km on 83, but was HELD on other gates, so the 9 km chain never got it.
- VI-2 repairs this only in the 9 km START; the boundary run keeps the misplaced storm.
- Two options, both default off: (A) R5_VI_LBC=1: the boundary columns get the same storm move as the start (offset constant to 48 h, faded to 0 at 96 h; only while the storm part, 450 km + offset, can reach the relaxation zone). Uses the existing global run. (B) reloc_vo 3 in the 80 km start: T, q, u, v moved by the ring-wind centre (as VI-2), pressure by its own low, so both lie on the best-track point; then start, boundary and global run all agree - the 'one combined model' solution.
- GLR-1 (local, T170 hour 0, 5 starts; modes 0 = now, 2, 3): a mode is recommended if mean circulation distance <= 45 km, every storm <= 78 km (one cell), pressure low <= 78 km in every storm, ring wind >= 90 % of mode 0's, state finite; mode 0 bit-identical before/after the code change. Best passing mode = lowest mean distance.
- LBC-1 (local, 5 starts, save 0): max wind and MSLP difference start minus boundary in the relaxation zone (cells 0-4), VI-2 now vs VI-2 + (A) vs VI-2 on a GLR-1 start (B). Option sound if the max wind mismatch falls by >= 60 % for Fengal, Gaja and Nivar and no storm gets worse; interior unaffected; unset bit-identical.
- LBC-2 (A over time, Fengal and Gaja, saves 0-72 h hourly): hour-to-hour change of the zone winds with (A) <= 1.5 x that of the unmoved boundary (no jitter from the moving cut-out), finite everywhere.

### 23 Dec 09:49 IST — LBC-1 first run: NOT met, code defect of mine found (limits unchanged, corrected version rerun)
Max wind mismatch start minus boundary in cells 0-4, now → (A): Fengal 4.49 → 2.13, Gaja 7.79 → 4.01, Nivar 2.71 → 0.12, but Mandous 0.81 → 3.00 and Michaung 1.49 → 2.88 m/s (worse). [reg: LBC-1 | inputs: _tmp/lbc.log | fail-5why: below]
- 5-why: (1) the boundary storm was moved by another offset than the start (Gaja 1.0 instead of 1.6 deg); (2) LbcMove searched the global centre from the shifted target, vi2 from the best-track point; (3) the ring-wind maximum is flat in broad depressions, so two search origins end up to 0.7 deg apart; (4) root: centre computed twice. Fix: the first centre uses the identical search as the start.
- Side finding: the ring-wind centre itself is uncertain by ~30-70 km for these storms.

### Results logged 23 Dec 15:28 IST
**RLX-1: width 9 meets its limits, width 14 does not.** [reg: RLX-1 | inputs: _tmp/rlx_reg.log | fail-5why: below]
| Relaxation cells | T1 wind RMS error (m/s) | T1 theta RMS (K) | T2 RMS w just inside the zone (m/s) |
|---|---|---|---|
| 4 (now) | 0.0444 | 0.01624 | 0.00176 |
| 9 | 0.0465 (x 1.047, limit 1.05) | 0.01663 (x 1.024) | 0.00105 (x 0.60, limit 0.7) |
| 14 | 0.0484 (x 1.09) | 0.01731 (x 1.07) | 0.00060 (x 0.34) |
14 fails T1: with a coarse but otherwise right driver, a wider zone imposes more of the smoothed field. Dry, flat test; the T1 cost at 9 is just inside the limit. Agent km3 made the same option independently (R5_NRELAX); its code is the one kept.

**GLR-1: NOT met → reloc_vo 3 stays HELD (default off).** [reg: GLR-1 | inputs: _tmp/glr.log, libm_cycL3 | fail-5why: below]
| Distance to best track (km), T170 hour 0 | Nivar | Michaung | Mandous | Fengal | Gaja | mean |
|---|---|---|---|---|---|---|
| wind centre, now | 102 | 40 | 25 | 78 | 179 | 85 |
| wind centre, reloc_vo 2 | 16 | 130 | 25 | 25 | 60 | 51 |
| wind centre, reloc_vo 3 | 16 | 71 | 57 | 31 | 43 | **44** (limit 45 → met) |
| pressure low, all three modes | 64 | 106 | 74 | 21 | 146 | 82 |
Every storm <= 78 km for the wind centre and ring wind 94-101 % of now (met); pressure low > 78 km for Michaung and Gaja (NOT met). Unset and mode 2 bit-identical to the old code (0.0, T42 start).
5-why: (1) the low is not on the point although its anomaly was moved there; (2) its position does not depend on the mode at all; (3) in Michaung and Gaja it is 1.0 and 0.6 hPa deep in a sloping trough, so the lowest point is set by the slope, not by the storm; (4) root: my check used a quantity that cannot locate these storms. The wind part of the check, the reason for the option, is met. I do not re-word the limit; whether the pressure clause applies to lows under ~1.5 hPa is the main session's / Sridhar's call.

**LBC-1, corrected version: NOT met → R5_VI_LBC HELD; correction registered below.** Max wind mismatch start minus boundary in cells 0-4 (RMS), now → (A): Fengal 4.49 (0.58) → 1.98 (0.04), -56 %; Gaja 7.79 (1.24) → 3.79 (0.21), -51 %; Nivar 2.71 → 0.00; Mandous 0.81 → 0.00; Michaung 1.49 → 0.00 m/s. MSLP Fengal 1.11 → 0.04, Gaja 1.29 → 0.19 hPa. Limit 60 % missed on Fengal and Gaja. LBC-2 met: hourly change ratio 0.99 / 1.00, finite. [reg: LBC-1, LBC-2 | inputs: _tmp/lbc.log | fail-5why: below]
5-why: (1) what is left is only on the two storms within 200 km of the edge; (2) it is the inner-core sharpening, which VI-2 adds in the start only; (3) the boundary cannot carry a 50 km core; (4) root: the start must equal the boundary inside the zone, so the sharpening has to fade out before it.
- REGISTERED LBC-1b (before the run): with R5_VI_LBC=1 the sharpening is scaled from 1 at 135 km to 0 at 54 km from the edge. Same limits as LBC-1, plus: VI-2's own check stays met for Fengal and Gaja (max wind within 25 % of best track inside 200 km, pressure low <= 18 km). Unset: bit-identical VI-2 start.
- REGISTERED GLR-2 (before the run): reloc_vo 3 + ana_hr, same table and limits as GLR-1; and start-boundary mismatch of VI-2 made from that global start.

### 23 Dec 15:34 IST — B5 REDO registered (before the run): the first B5 used the scorer's 9 km pressure centres, which agent verify has since shown to leave the storm. Same limits (r2 >= 50 % = main cause, <= 20 % = not the cause), centre for BOTH models = largest 850 hPa ring wind (75-300 km), followed every 6 h; runs CMB-A* (3 with upper winds), VI-1, HR-IC, VI-2 (5 each).

### Results logged 23 Dec 15:35 IST
**B5 redo: steering is still NOT the cause.** 216 six-hour steps: r2 u850 8 %, v850 0.1 %, u200 0.1 %, v200 0 %; 54 twenty-four-hour steps: 8 / 0.2 / 0.7 / 0.1 % (limit 20 %). Mid-level (700-300 hPa) steering is still not testable (not saved). [reg: B5 redo | inputs: cmba2, vi1g, hric, vi2 maps | fail-5why: n/a]

**LBC-1b: met → R5_VI_LBC is ready for a GPU test.** Max wind and pressure mismatch start minus boundary in cells 0-4 is 0.00 for Fengal, Gaja, Nivar (was 4.49 / 7.79 / 2.71 m/s; 1.11 / 1.29 / 0.60 hPa). Mandous and Michaung were already 0.00 without the fade (storms > 200 km from the edge, not rerun). VI-2's check stays met: max wind 0.96 / 0.92 / 0.95 of best track, pressure low 15.7 / 11.3 / 14.0 km. Unset: VI-2 start bit-identical to 45eb387cb (0.0, Fengal). Disclosed: zero is by construction once both sides carry the same storm; it proves consistency, not forecast skill. [reg: LBC-1b | inputs: docs/diag/bc_lbc1b.py | fail-5why: n/a]

**GLR-2 (reloc_vo 3 + ana_hr): NOT met, same clause.** Wind centre 25 / 71 / 25 / 60 / 31 km, mean 42 (met); ring wind +21 / +7 / +14 / +5 / +13 % vs now (met); pressure low 46 / 106 / 23 / 21 / 109 km (Michaung, Gaja NOT met; lows 1.1 and 0.8 hPa deep). [reg: GLR-2 | inputs: _tmp/glr_hr.log | fail-5why: as GLR-1]
- A corrected global start alone does not make start and boundary equal, because VI-2 still moves the storm by the leftover 25-71 km: max mismatch Fengal 3.0, Gaja 2.2, Nivar 0.7, Mandous 1.2, Michaung 2.0 m/s (Mandous and Michaung slightly worse than now). So option (B) does not replace (A). They combine: (B) puts the global storm right, (A) carries the small rest.

**What this does not show:** any forecast effect. VI-2 (5 storms) already ran with the wrong boundary; whether that hurt it is what the first GPU test measures. In the 80 km model the moved storm changes the whole storm path, so its own track must be re-scored, and the global comparison line changes with it: report against BOTH the old and the new global run.

## Recommended GPU tests (ranked by expected gain per GPU hour)
Base commands = the queued tn-vi2-<storm> job. All new pieces are in branch agent/bc; the files must be in cases first.
1. **Global start, Gaja, 48 h, no 9 km run (3 jobs, each well under 1 h; registered with its reading in gaja.md).** Uses HELD options as a cause test, not adoption. Inputs: libm_cycL3_fields.npz,sst_hr_storms84.npz,hric_fields.npz
   Common: `R5_T0=2018-11-10T12 R3D_X64=0 <X> timeout 5400 python -W ignore ../../regional/r5_ls.py global /kaggle/working/libm_cycL3_fields.npz ../../../data/cyclone/kaggle_cfg/<CFG>.json Gaja 48 /kaggle/working/<slug>_lb.npz`
   - tn-glr-gaja: X empty, CFG lib84_cand2_sshr_rv3
   - tn-glrh-gaja: X = R5_GANA=/kaggle/working/hric_fields.npz, CFG lib84_cand2_sshr_rv3
   - tn-gana-gaja: X = R5_GANA=/kaggle/working/hric_fields.npz, CFG lib84_cand2_sshr
   The reading needs the lb file (~110 MB); check that the workflow uploads it.
2. **VI-2 + R5_VI_LBC, Gaja and Fengal (2 jobs, ~1.4 h each), paired with tn-vi2-*.** The tn-vi2-<storm> command with `R5_VI=2` → `R5_VI=2 R5_VI_LBC=1` and output vi2b_<storm>.json. Suggested reading, to be registered by the main session: helps if the 6-24 h track error (SC-3) falls on both storms and no false landfall is added; no effect if both change by < 20 km → the boundary storm is not what holds VI-2 back.
3. If 1 is good: the full chain on 5 storms (rv3 config [+ R5_GANA], R5_VI=2 R5_VI_LBC=1).
4. **R5_NRELAX=9** on one storm (Gaja), any base: low expected gain (edge noise only; no effect on track or rain shown). Better switched in together with the next baseline change (72.5E area).
Not recommended: spectral nudging (above; with the redo the environment explains <= 8 % of the motion difference).
