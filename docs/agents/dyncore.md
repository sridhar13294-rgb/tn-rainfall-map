# Package dyncore (verify, job 3): independent audit of the 9 km dynamics

## Registered before running (22 Dec 23:05 IST)
**STR-2 (information, redo of STR-1 with the wind-circulation centre).** For CMB-A*, VI-1, HR-IC, HR-IC+VI-1 (every finished storm), the global model and the best track: motion over 12 h windows from 6 to 54 h minus the deep steering at the storm's own place. Steering = 300-850 hPa pressure-weighted mean wind of the driving global run within 300 km of the storm, storm removed (vi1.fill 400 km), averaged over the window ends. Reported: mean difference vector per run (east, north) with 2 SE over storms. Reading: observed storms should differ by the known beta drift (about 1-3 m/s to the northwest); a run whose difference vector is significantly south/east of the observed one moves wrongly for a reason other than the large-scale flow.
**DYN tests (dry, r3d.py as run at 9 km: single precision, same RK3/acoustic options).** Barotropic vortex (Chan-Williams shape), 20 km grid, 200 x 200, 8 levels, 48 h, doubly periodic. A geostrophic flow is imposed by a constant body force (f x the flow), as a periodic box cannot hold its pressure slope.
- D-1 advection, f-plane, 5 m/s from the east and 5 m/s from the southwest: vortex motion 12-48 h within 5 % of 5 m/s and across-track error <= 0.25 m/s.
- D-2 beta drift, no flow: speed and direction within 10 % and 10 deg of an independent spectral barotropic vorticity model (own code) with the same vortex and beta, AND inside the published range (sources below).
- D-3 Mercator map factors + curvature + f(latitude) as in the real runs: drift within 10 % and 10 deg of D-2's expectation at the same mean beta and f.
- D-4 (information) D-2 with the run's Smagorinsky 0.25 and w damping: change in drift and in peak wind.
- D-5 (information) baroclinic: the VI-1 vortex (Holland 50 km, 1.5, decreasing above 850 hPa) against the analysed-type broad deep vortex on the same beta plane, 12 km grid: difference in self-motion.
**Code audit:** each term compared with the WRF-ARW technical note (Skamarock et al. 2019/2021); size of each deviation estimated or measured.

**Set-up change, 22 Dec 23:22 IST, before any drift result** (only a 6 h timing run of D-2 was seen): the shared machine needs ~25 min per 48 h run, so all DYN runs use 36 h, windows 12-36 h; D-1..D-4 5 levels (a barotropic vortex has no vertical structure); D-5 180 x 180 at 12.5 km, 8 levels. Limits unchanged. The core's default lapse fit is singular on such thick layers, so the tests use its 3-point form.
**Registered: SLFIX check (top-layer defect found while preparing the tests).** Option sl_fix (r3d.refresh_slope, env R5_SLFIX=1, default off): met if unset is bit-identical; set: horizontal push of the lapse correction in the top layer falls from ~2.5e-3 to < 5e-5 m/s2 rms (as the layers below), all other layers unchanged.

## Results (23 Dec 09:47 IST)

**Conclusion: the 9 km dry dynamics move a storm correctly. No defect in the core was found that explains the wrong tracks or the over-deepening.** One real single-precision defect in the top layer was found; its likely effect on storms is small.

### DYN tests
| Test | Result | Limit | Verdict |
|---|---|---|---|
| D-1 flow 5 m/s from the east | 4.99 m/s (99.8 %), across -0.001 m/s | 5 %, 0.25 m/s | met |
| D-1 flow 5 m/s from the southwest | 4.99 m/s (99.8 %), across -0.001 m/s | same | met |
| D-2 beta drift, 15N, 35 m/s vortex | 1.91 m/s toward 328 deg; reference 1.96 toward 326 | 10 %, 10 deg | met on the reference |
| D-3 Mercator + curvature + f(lat) | 1.89 m/s toward 329; reference 1.96 toward 326 | same | met |
| D-4 with the run's Smagorinsky + w damping (information) | 1.89 m/s toward 328; peak wind after 36 h 32.0 instead of 37.3 m/s | - | drift unchanged |
| D-5 VI-1 vortex, 9N (information) | 0.82 m/s toward 323 | - | |
| D-5 broad analysed-type storm, 9N (information) | 1.34 m/s toward 339 | - | |
- D-2 against published values: papers give 2-4 m/s, northwest (barotropic, quoted in the GFDL paper), 2.2 m/s for the GFDL baroclinic storm, 325 deg in the NOAA barotropic study. Ours is 1.91 over 12-36 h and 2.17 over 24-36 h (reference 1.96 and 2.23; still speeding up). The registered 12-36 h window is therefore just BELOW the published 2-4 m/s range -> that part of D-2 is NOT met as registered; the reference model gives the same value for this vortex, so it is the vortex and window, not the core.
- D-4: the diffusion scales with the square of the grid spacing, so on this 20 km grid it is ~5 x stronger than at 9 km. The loss of 5 m/s is not the 9 km value.
- D-5: the VI-1 storm drifts 0.5 m/s slower than the broad storm, mostly less northward (barotropic reference 0.93 vs 1.59): ~45 km per day less poleward motion. Supports the VI-1 fail-5why step 4, but is small against its 120-160 km early errors. The 3-D direction of the broad storm is 22 deg north of the single-layer reference; expected to differ since its wind weakens with height, not checked further.

### STR-2: storm motion against the deep flow, 6-54 h, wind-circulation centre
Differences from the best track, m/s, [95 % t interval]; + = east / north.
| Run | n | total motion, east | total motion, north | motion minus steering, east | north |
|---|---|---|---|---|---|
| Global | 5 | -0.46 [-1.19, +0.27] | +0.24 | -0.98 [-1.95, -0.01] | -0.14 |
| CMB-A* | 5 | -0.62 [-1.33, +0.08] | +0.57 | -1.06 [-3.08, +0.97] | +0.27 |
| VI-1 | 5 | -0.56 [-0.77, -0.34] | +0.42 | -0.76 [-1.87, +0.35] | +0.00 |
| HR-IC | 4 | -0.44 [-1.12, +0.23] | +0.83 | -0.44 [-1.37, +0.50] | +0.30 |
| HR-IC+VI-1 | 3 | -0.64 [-1.48, +0.20] | +0.68 | -0.75 [-3.06, +1.56] | +0.42 |
1. The old STR-1 finding (VI-1 storms differ from the deep flow by 2.3-3.7 m/s, too far south and east) does NOT hold with the right centre: the mean difference is (-0.5, -0.1) m/s.
2. Common to all models, global included: storms move ~0.5 m/s too far WEST (~90 km in 48 h) and tend to go too far north. Only VI-1's westward excess is significant on its own; five rows share the same storms and the same global driver, so they are not independent evidence.
3. Since the global model shows it too, and the 9 km core passes D-1..D-3, look for it in the shared large-scale flow and physics, not in r3d.py.
Limits: steering from the driving global run, not from an analysis; 4 windows per storm; best-track fixes of weak depressions are uncertain by tens of km.

### Term-by-term audit against the WRF-ARW technical note (version 3 text; the version 4 note was not reachable)
| Item | Finding | Size |
|---|---|---|
| f(lat), curvature u tan(lat)/a, map factors | as WRF eq. 2.32-2.34 for an isotropic map; signs correct, also in the backward start filter | tested, D-3 |
| 2 Omega cos(lat) w and u w / a terms | **missing** (WRF has them in real cases) | Liang and Chan 2005: ~0.3 m/s toward the west/southwest at 20N, no pressure change. Adding them would increase our westward excess |
| Moist pressure gradient, vapour | as WRF, alpha/alpha_d included | ok |
| Weight of cloud water and rain | **missing** in the pressure gradient and in w | estimate: surface pressure rises 0.1 hPa per 1 kg/m2 of condensate, i.e. 1-2 hPa for 10-20 kg/m2 in an eyewall (assumed content, not measured). Too small for 20-35 hPa |
| Advection | 5th-order upwind / 3rd-order vertical, upwind side correct; positive-definite vapour | tested, D-1 |
| Acoustic step, divergence damping 0.1, off-centring 0.1, w damping 0.3 at Courant number > 1 | WRF typical values | ok |
| External-mode filter (0.01) | missing | pressure noise only; not measured |
| Smagorinsky (0.25, Prandtl 1/3) | formula as WRF; momentum uses K x Laplacian instead of div(K grad), so it does not conserve momentum | inside 210 km the braking torque is 1.6-1.9 x the conserving form in three CMB-A* cores (0.9 x in VI-1 Fengal); at the radius of maximum wind 2-19 % stronger. It weakens storms, so it is NOT a cause of over-deepening |
| Physics coupling | tendencies held 252 s (convection 1260 s), added in every stage as in WRF; coupling factors for heat, vapour, wind correct | ok by reading |
| Lapse field for the pressure gradient | taken once at the start, never updated | correction terms <= 1.6 m2/s2 in the troposphere; error when the storm moves below ~1 % of its pressure gradient (estimate) |
| **Top layer, single precision** | **DEFECT** see below | |

**Top-layer defect.** The lapse-rate fit uses a window of 0.08 in ln p, but the top layer (30-39 hPa) is 0.25 thick: with no neighbour inside the window the fit is singular in single precision. In the Nivar and Michaung starts it gives lapse values of -20 to +28 instead of 6 to 13, and a fixed grid-scale push of 2.5e-3 to 2.8e-3 m/s2 rms (1.1e-2 max), ~400 x the layer below, for the whole run. Height error up to ~60 m2/s2, i.e. ~0.04 hPa in the column below. It sits in the damping layer, so a small effect on storms is likely but not shown.
Fix: option R5_SLFIX=1 (r3d.refresh_slope sl_fix), default off. Check met: unset bit-identical; set, only the top layer changes and the push falls to 1e-5 m/s2.

**Seen on the way:** CMB-A* Nivar at 48 h has its strongest wind at ~22 km radius (2.4 grid cells), 37 m/s, 958 hPa: a vortex the 9 km grid cannot resolve. Over-deepening is linked with this contraction; its cause must be in heating, surface fluxes or the start, not in the terms above.

### Not shown
Moist dynamics (heating with resolved ascent); behaviour at real 9 km spacing with 75 levels (tests used 12.5-20 km, 5-8 levels); the effect of the missing terms or of R5_SLFIX on any forecast.

### Recommended
1. R5_SLFIX=1 in the next combined candidate, not as its own GPU test (a numerical defect; expected effect below what 5 storms can show). Cmd change: add R5_SLFIX=1 before r5_run.py.
2. No GPU time on the missing w terms or the diffusion form for the over-deepening: sizes or signs are wrong for it. Condensate weight belongs with the cloud-transport step (needed at 3 km).
3. Look for the common westward excess in the global model's flow against ERA5 around the storms (0 GPU).

Files: scripts/regional/r3d.py, r5_run.py (option); scripts/regional/tests/t_drift.py, bve_ref.py; docs/diag/dyncore/.
Sources: WRF-ARW note https://apps.dtic.mil/sti/pdfs/ADA487419.pdf ; Liang and Chan 2005 https://data-ww3.ifremer.fr/BIB/Liang_Chan_JAS2005.pdf ; GFDL storm drift https://www.gfdl.noaa.gov/bibliography/related_files/mb9701.pdf ; NOAA barotropic study https://repository.library.noaa.gov/view/noaa/15147/noaa_15147_DS1.pdf
