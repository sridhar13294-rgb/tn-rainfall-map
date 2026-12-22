# km3 — readiness for the 3 km stage and the 72.5 E extension

## Registered local tests (22 Dec 22:11 IST, written before any run)
- T1 (defaults unchanged). Old code (branch cases, a separate copy) vs new code with no new env set: (a) L.domain() all arrays, to_regional() of the Michaung start on the full development area: max |difference| 0; (b) r5_run on a cut-down 48 x 48 area, 2 h, same settings as the current runs: every map in the _rain.npz bit-identical. Limit: exactly 0.
- T2 (link, identity). 9 km state written by r5_nest and read back onto the SAME 9 km points (interior of the box): surface pressure max |d| <= 5 Pa; T rms <= 0.05 K; q rms <= 0.05 g/kg; u, v (at faces) rms <= 0.1 m/s; all below 100 hPa.
- T3 (link, 3 km start on a small part with coast/hills). Finite; area-mean (3 km minus 9 km, same area) T <= 0.1 K, q <= 0.1 g/kg, u, v <= 0.1 m/s at each level below 100 hPa; sea-level pressure <= 0.2 hPa.
- T4 (chain). Small 9 km run writes the nest, a small 3 km run (48 x 48, deep convection off) starts from it and is driven by it for 1 h: finite; boundary wiring <= 1e-6; interior mass budget <= 1e-6; max |w| vertical Courant is reported, not judged.
- T5 (terrain). dev9w terrain cannot be built from the present ETOPO file (starts 73.0 E): the new guard must REFUSE it. 3 km terrain: every point inside the source, land share of the 3 km area within 1 % of the 30" source's own share; crest height and steepest slope reported.

## 1. What was fixed to 9 km or to the development area
| Where | Fixed value | Now |
|---|---|---|
| r5_link.domain | 75.0E, 5.0N, 206 x 188, 9000 m, 75 levels, lid 30 hPa, damping 7 km, terrain filter 6 grid lengths | presets `R5_DOM` = dev9 (default), dev9w, tn3; `R5_DOM_ARGS` JSON for anything else. Levels, lid, damping stay (same column at every scale, spec 8a) |
| r5_link bilinear | outside its source it silently holds the edge value | `covers()` stops the run if terrain or boundary data do not cover the area |
| r5_link.to_regional | interface pressures = A + B ps; u, v at the source's mass points | optional true pressures per column and face winds (only for the 9 km -> 3 km link) |
| r5_link.tdfi | 1 h filter | `R5_DFI_S` (default 3600; 0 = none) |
| r5_run | dt 36 s, 4 sound steps, physics every 7 steps (252 s), boundary zone 1 + 4 points, interior = 5 points in | `R5_DT` (default 4 s per km of dx: 36 / 12 s), `R5_NS`, `R5_NPHYS`, `R5_NRELAX` |
| r4phys.make_physics | dx_m 9000 | set from the grid when it is not 9 km. Still 9 km-minded: tau_ifs truncation (ifs_n), sub-grid hill file is 0.5 deg |
| r3d.py | nothing (dx, dt, zones are arguments); vertical spacing from tp_eta | unchanged file |
| r5_ls.py | dt 36 s, physics 7, dev area; LS-2 test box 8-15N 76-80.5E is part of that test | area + dt follow the grid |
| r5b_score.py | tracker edge 10 points; 250 km search radius; 6-hourly | edge = 90 km at any dx; the rest unchanged |
| oro_etopo_pack / hiro_fetch | 5-point blocks (4.6 km); west edge 73 E | block size argument (3 = 2.8 km); `HIRO_W` |
| sa1_terrain.py, gp1_noise.py | 206 x 188 / 9 km thresholds | diagnostics of closed tests, left alone |
| cfg cand2_d10_sshr_cmb1 | mf_capdp 2150, tau_deep, conv_every: chosen at 9 km | 3 km config `cand2_d10_sshr_cmb1_3km` = same + `dp_off` 1, dx_m 3000 |

New option `dp_off` (mm2, default 0): no parameterised deep convection, shallow plume kept.

## 2. The 9 km -> 3 km link (r5_nest.py)
`R5_NEST_OUT=<dir>` makes the 9 km run write its columns over the 3 km area; that directory is then the boundary file of the 3 km run, which uses the same `to_regional()`. Interpolation is exact at 9 km points because the true pressures and the face winds are kept. Terrain: outer 5 rows = 9 km terrain, next 5 blended (WRF does the same: first rows from the coarse grid, next rows weighted [WRF nest tutorial]). Vertical wind and cloud water are NOT passed yet (w starts at 0, cloud is re-diagnosed), as in the 80 -> 9 km link.

## 3. Time step, cost
- dt: WRF limit is 6 s per km of dx [WRF best-practice page, dynamics tutorial]: 18 s at 3 km. We run 4 s per km (36 s) because 54 s broke the vertical limit in our 75 thin layers (D4-6, 14 Dec) -> 12 s. HRRR uses 20 s with 51 levels [Dowell et al. 2022]. Sound step 12/4 = 3 s: horizontal sound Courant 350 x 3 / 3000 = 0.35, identical to now.
- RISK: vertical Courant. Our layers are 238-350 m at 5-13 km height, so Courant 1 is reached at w = 20 m/s with dt 12 s (6.6 m/s with 36 s, 13 m/s with 18 s). wdamp acts above Courant 1. The 3 km run now prints w_max and vcour every hour. If storms exceed it: dt 9 s (+33 % time).
- Physics interval: 60 s (5 steps). At 252 s a 10 m/s updraught climbs 2.5 km between calls. AROME runs dynamics and physics on 60 s [Seity et al. 2011]. Radiation every 5 calls (300 s; WRF advice: 1 min per km = 3 min).
- Measured at 9 km (T4, 38,728 columns): 17.4 s per model hour; every second boundary save dropped saves ~3.6 s -> 2.4 s per boundary conversion (CPU); physics ~0.07 s per call (weak: from the 252 s vs 1188 s runs, which also differ in radiation settings); so ~0.092 s per dynamics step.
- ESTIMATES (scaled by columns, not measured): dev9w (44,368 columns) ~20 s per model hour = 40-52 min per storm. tn3 (99,072 columns): dynamics 71 + physics 11 + boundaries 12 (30 min) or 37 (10 min) = **~95-120 s per model hour, 48 h in ~75-95 min on a T4**. Prognostic rain/snow/graupel would add tracers; not included.
- Memory: full 9 km area (357,700 columns) needed 13.7-15 GB, so tn3 ~4 GB with physics strips, ~6 GB without; T4 has 15. Nest files ~14 MB per save (48 h: 1.4 GB at 30 min, 4 GB at 10 min) - keep them in /tmp on Kaggle, or they are uploaded.

## 4. Physics at 3 km
| Part | Practice elsewhere | Ours | Need |
|---|---|---|---|
| Deep convection | HRRR 3 km: none [Dowell 2022]; AROME 2.5 km: "explicitly resolved" [Seity 2011]; WRF: "not necessary < 4 km". BUT ARP-GEM2 (global, 2.6 km) found the mean state drier/worse without it and kept a diluted scheme [arXiv 2511.00829] | `dp_off` 1, or scheme x 0.71 (`mf_gz`) | test both; do not assume off |
| Shallow convection | kept: AROME parameterises it, HRRR through its boundary-layer scheme | kept | none |
| Cloud + rain | AROME 5 condensates, HRRR Thompson, WSM6: cloud, ice, rain, snow, graupel | one cloud water, not moved by the wind by default; rain reaches the ground in the same step | **BLOCKER for a real 3 km product**: with the deep scheme off ALL heavy rain comes from this scheme. Minimum: cloud moved by wind (R5_CLDADV), prognostic rain + snow (package `tracer`), then graupel |
| Autoconversion | - | Sundqvist rate 1.67e-4 /s (~100 min) designed for grid means | needs collection (accretion) by falling rain; expect too little, too late rain otherwise |
| Boundary layer | 1-D schemes used at 2.5-3 km | same | none; not valid < 1 km |
| Hill form drag | - | 0.5 deg statistics, scales we cannot confirm are still unresolved at 3 km | on/off test |
| SST, land start | - | 0.25 deg | HR-LAND first |

I could not open the WSM6 paper itself (Hong and Lim 2006), so its formulas must be read before coding.

## 5. Test log
- T1a (22:12): 41 grid arrays and 7 start fields, max difference 0 -> met.
- T5 (22:16): dev9w refused by the guard ("covers 73.02-93.98E, needs 72.51-92.01E") -> met. 3 km terrain: land share 0.4855 vs source 0.4874 (area-weighted, 0.2 % of the area) -> met. Western Ghats/Nilgiri crest 2322 m (9 km model 1760 m, source peak 2526 m), Shevaroy/Eastern Ghats 1177 m, steepest slope 0.137. The 2.8 km block file gains 33-57 m on the 4.6 km one.
- T2, first version (22:51): ps max 6.6 Pa (limit 5), T rms 0.061 K (limit 0.05) -> NOT met; q 0.0007 g/kg, u/v 0.0005 m/s. T3 first version: hills met; coast NOT met (T 0.19 K, limit 0.1).
  5-why: the round trip changed T and ps at the grid points themselves -> not interpolation; the writer used the PHYSICS column pressures and temperature, the start builder uses the CORE's; the two sum the vapour weight differently and define a layer's mean pressure differently. Correction (23:02, before the rerun, limits unchanged): the writer now stores the temperature that reproduces the 9 km layer heights, and both sides use the core's pressure relation.
- T2 rerun: ps 2e-5 Pa, T 7e-6 K, q 2e-7 g/kg, u/v < 1e-6 m/s -> met (exact round trip). T3 rerun: hills T 0.007 K, q 0.009, wind 0.055, sea-level pressure 0.02 hPa; coast T 0.009, q 0.010, wind 0.055, 0.006 hPa -> met.
- T1b first attempt: new code stopped by the 1500 s limit at 3.9 h (busy machine); the 4 hourly records it made are identical to the old code's in every digit. Maps start at 6 h, so T1b is repeated.
- T4 first run (04:01, 23 Dec): 9 km writer run and 3 km run (48 x 48, 1 h, deep scheme off) finite; boundary wiring 0.0 -> met; strongest updraught 1.2 m/s, vertical Courant 0.07 (quiet weather, says little about a storm). Mass budget 6.0e-4 (limit 1e-6) -> NOT met. 5-why: the interior mass was summed from 9 points inside (wider boundary zone, 1 + 8), while the core still counted the flux at 5 points (r3d budget_nb default): two different boxes, an accounting error of mine, not lost mass. Fixed (budget_nb follows R5_NRELAX); rerun with the same limit.

## 6. Needs from the main session before any GPU job
1. Terrain to 71 E (workflow `cyclone-wx.yml`, new step; do NOT reuse 'hiro fetch', it overwrites the current file):
```
      - if: contains(github.event.head_commit.message, 'hirow fetch')
        run: |
          pip install -q netCDF4 h5netcdf
          HIRO_W=71 HIRO_NAME=reg_oro_etopo30s_w python scripts/regional/hiro_fetch.py || true
          [ -f /tmp/cyc_out/reg_oro_etopo30s_w.npz ] && python scripts/regional/oro_etopo_pack.py /tmp/cyc_out/reg_oro_etopo30s_w.npz /tmp/cyc_out/reg_oro_etopo_w.npz && gh release upload era5-cases /tmp/cyc_out/reg_oro_etopo_w.npz --clobber || true
```
   71 E is exactly 48 blocks west of 73 E, so every old terrain block is unchanged. Check after the fetch: old and new files identical on the common blocks (limit 0). The 6-grid-length filter runs over the whole area, so terrain near the old west edge (75 E) will still change slightly.
2. The boundary file (70-97 E, 0-25 N) and HR-IC file (65-100 E) already cover 72.5 E.
3. Commands: docs/agents/km3_jobs.json (6 jobs; account to be filled in).

## 7. PROPOSED 3 km plan (for Sridhar to approve; no limit is in force until then)
| Step | What | Pass if |
|---|---|---|
| K0 | Wait for: 9 km passes the stage 5 gate; adopted storm start | - |
| K1 | 72.5E baseline, 5 storms (tn-dev9w-*) | finite; mass budget <= 1e-6; track, landfall, rain not worse than the 75E baseline beyond 2 SE (rule 10); becomes the new baseline |
| K2 | Smoke test tn-km3s-michaung: 6 h of 3 km | finite; budget and wiring <= 1e-6; vertical Courant <= 1.2 (D4-6 limit); GPU memory <= 12 GB; time reported |
| K3 | Boundary check, 48 h, quiet case: 3 km vs 9 km area-mean u, v at 850/200 hPa, T, q (spec 8b) | mean wind difference <= 0.5 m/s, T <= 0.3 K, q <= 0.3 g/kg (my proposal; no source) |
| K4 | Boundary interval 10 vs 30 min, same case | keep 30 min if TN rain and wind maps differ less than K5's variant spread |
| K5 | Deep scheme off vs scheme with mf_gz, 3 storms | the one with better TN rain (correlation AND heavy-rain hit); on a split decision Sridhar decides |
| K6 | Rain physics: cloud moved by wind, prognostic rain + snow, then graupel, one at a time | each as in CMB-1 rules, against the previous step |
| K7 | Stage gate: 5 storms + 5 heavy-rain days without a storm | beats the 9 km on EVERY rain measure over TN (correlation, >= 64.5 mm hit, false alarms, amount bias) and is not worse on wind at landfall; margins vs 9 km, global, ECMWF, GFS |
K1 costs ~5-6 GPU h, K2 ~0.6 h, each 48 h 3 km run ~1.5-2 h with its 9 km parent.

FMEA (severity x likelihood x hard to see): rain made by a scheme built for grid means 9x9x5 = 405; updraughts break the vertical limit in 75 layers 9x5x3 = 135; south edge too close (below) 7x6x6 = 252; boundary spin-up eats the first hours of rain 6x7x5 = 210; cloud not passed at the start/edges 5x9x5 = 225.

**Decision for Sridhar:** the 3 km area starts at 6.2 N but the 9 km area starts at 5.0 N: 1.2 deg (~14 grid cells), while item 5 of the spec asks for >= 2 deg and WRF's tutorial advises a buffer near a third of the parent. Proposal: when 9 km is extended west, also extend it south to 4.0 N (needs ~12 rows more, +6 % cost; terrain starts at 3 N, enough). dev9w as coded keeps 5.0 N.

## 8. Not shown
- No 3 km run on the real area, no GPU run, no storm at 3 km. Times and memory are scaled estimates.
- Whether 3 km rain is any better. With the present rain scheme I expect it is not.
- cloud water and vertical wind are not passed from 9 km to 3 km.
- hill drag statistics at 3 km.

## 9. GPU tests by expected gain per GPU hour
1. tn-km3s-michaung (~0.6 h): tells whether the core survives at 3 km and gives real time/memory.
2. tn-dev9w-michaung, -nivar (~0.8 h each) then the other three: needed baseline; small direct gain.
3. K5 only after the rain physics exists.

## Sources
- WRF namelist best practices: https://www2.mmm.ucar.edu/wrf/site/_sources/namelist.input_best_practices.rst.txt
- WRF dynamics tutorial: https://www2.mmm.ucar.edu/wrf/users/tutorial/presentation_pdfs/201807/skamarock_dynamics.pdf
- WRF nesting tutorial: https://www2.mmm.ucar.edu/wrf/users/tutorial/presentation_pdfs/201607/nest.pdf
- HRRR, Dowell et al. 2022: https://repository.library.noaa.gov/view/noaa/53029/noaa_53029_DS1.pdf
- AROME, Seity et al. 2011: https://www.cnrm-game-meteo.fr/IMG/pdf/seity_2011_mwr.pdf
- ARP-GEM2 at 2.6 km: https://arxiv.org/html/2511.00829v1
- WSM6/WDM6 species: https://www2.mmm.ucar.edu/wrf/site_linked_files/phys_refs/micro_phys/WDM5_6.pdf
- grey-zone factor mf_gz: scale_audit.md #3 (GFS samfdeepcnv.f)

## 10. Final test state (23 Dec)
- T1b rerun: 12 maps max difference 0, all 7 hourly records identical -> met. Scorer on Mandous VI-1: output file identical.
- T4 rerun: mass budget 2.0e-10 (limit 1e-6), finite, wiring 0 -> met.
- T1, T2, T3, T4, T5 all met after two corrections of my own errors (writer's pressure definition; budget box), both logged above. The writer was corrected after T1b's first try; the final writer was exercised in T4 (9 km side finite, wiring 0).
