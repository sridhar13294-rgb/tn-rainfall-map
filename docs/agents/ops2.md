# Package ops, job 2 - live inputs, exact rain day, degraded-start test, products, licences

## 1. Tests, registered 23 Dec 03:45 IST before running them
- P-1 GRIB reader (scripts/ops/ec_start.py), files made on disk with ecCodes in the published layout (one 0.25 deg file; 0.1 deg split into -sfc and -pl), scanning north to south, longitudes starting at 180: known fields come back within the GRIB packing error (T 0.05 K, wind 0.05 m/s, q 1e-5 kg/kg, surface pressure 5 Pa); a missing field or level = refused with its name; no interpolation of a missing level.
- P-2 the npz it writes runs unchanged through r5_link.hric_columns and hric_land (soil 1-4, skin), finite, for both resolutions.
- P-3 price of the 14 live levels (real ERA5 0.25 deg data, 5 test starts): columns from 14 levels vs from 37 levels through the same hric_columns, layers below 100 hPa, points 5-20N 75-92E. ACCEPTABLE for operations if the RMS difference is <= half the HR-IC error reduction already measured on 21 Dec at 850 hPa (T <= 0.10 K, u and v <= 0.3 m/s at 850 hPa) and, near the storm (300 km), the peak lowest-km wind changes <= 1 m/s. Otherwise a remedy is needed. All-layer numbers are information.
- P-4 SST reader (scripts/ops/sst.py): a packed OSTIA-style file: 0.25 deg means of sea cells within 0.01 K of the known field; land never mixed in; a map older than 3 days, or with < 60 % of the expected sea, or values outside 270-310 K = refused; fallback order OSTIA -> OISST -> GFS surface, the source is written in the file.
- P-5 rain at 03 UTC (r5_run.py R5_RAIN03=1): small domain, real run: every other output bit-identical with and without the option; the saved value equals the linear value at exactly 03:00 between the two physics steps around it; keys do not disturb the present scorers (they read names starting 'rain_').
- P-6 products: district numbers equal products.py; every taluk has a value or 'no gauge'; track cone and landfall shares from a known synthetic case within 2 percentage points of the exact answer; no wording above the evidence: chance words appear only with a calibration table, and an official-warning reference is always present.

## 2. P-3 result (23 Dec 03:56 IST): NOT acceptable -> remedy tests registered here before running
Worst storm at 850 hPa: T 0.29 K, u 0.48, v 0.65 m/s (limits 0.10 / 0.3); peak low-level wind change 0.34 m/s (met). 5-storm means between the live levels are larger: 775-825 hPa T 0.59 K, humidity 1.15 g/kg, wind 1.1-1.2 m/s. So the T error alone (0.24 K at 850 hPa) is as large as the coarse global start's whole error (0.26-0.35 K, HR-IC 21 Dec): most of HR-IC's temperature gain would be lost live.
fail-5why: straight lines in ln p between 925, 850, 700, 600 and 500 hPa miss the real bends (moist-layer top, trade inversion, melting level); the loss is vertical, not horizontal, so the 0.1 deg set (same 14 levels) does not help.
P-3b, remedies on the same data and with the SAME limits; each fills the 23 missing levels first, then hric_columns runs unchanged: (R1) monotone cubic (PCHIP) in ln p; (R2) R1 + temperature corrected so each layer's thickness equals the analysed geopotential difference (hypsometric relation; the height field is offered live); (R3) R2 + the mean missing detail (true minus R2) of the OTHER four starts, by level, sea and land apart (leave-one-out). (R4) live only: detail from the GFS analysis, which has more levels - cannot be tested here (no GFS file with those levels on this machine).

## 3. Degraded-start tests (design, nothing run on a GPU)
**How wrong is a live storm position?** Published numbers: best track against satellite fixes, Bay of Bengal: mean 40 km; <= 50 km in 62 % and >= 100 km in 6 % of cases; intensity equal in 85.5 % of cases ([Mausam 652](https://mausamjournal.imd.gov.in/index.php/MAUSAM/article/view/652)). Mean location error over sea about 55 km for 1961-2010; Dvorak intensity at least T0.5, about 5-20 kt ([Mausam 70, 635](https://pdfs.semanticscholar.org/5aba/541d46789cf5fc3339b863df7e19fc8f366c.pdf)). JTWC says its final tracks "frequently do differ significantly from the real-time" ones but gives no number ([NRL report](https://www.metoc.navy.mil/jtwc/products/best-tracks/JTWC_TC_Best_Tracks_NRL_Report.pdf)). No number for real-time DEPRESSION fixes in this basin was found; these are weaker systems, so 40 km is probably optimistic.
**OPS-A, ordinary error:** each start moved 40 km, wind +-5 kt. **OPS-B, bad day (about 1 case in 16):** 100 km, +-5 kt. Directions fixed now, before any run (72 deg apart; B turned by 36 deg), sign of the wind error alternating.
| Storm | best track | OPS-A R5_STORM | OPS-B R5_STORM |
|---|---|---|---|
| Nivar | 7.8,86.1,20 | 8.16,86.10,15 | 8.53,86.63,15 |
| Michaung | 8.8,85.8,20 | 8.91,86.15,25 | 8.52,86.67,25 |
| Mandous | 8.0,90.2,25 | 7.71,90.41,20 | 7.10,90.20,20 |
| Fengal | 6.1,83.1,25 | 5.81,82.89,30 | 5.82,82.24,30 |
| Gaja | 12.7,90.7,30 | 12.81,90.35,25 | 13.43,90.16,25 |
Command = the finished tn-vi2-<storm> command with `R5_STORM=<value>` put in front of BOTH programs (new option in r5_ls.py: the 80 km start uses the same wrong position, as it would live) and the output renamed vi2a_/vi2b_<storm>.json. Example, Nivar A:
`R5_STORM=8.16,86.10,15 R3D_X64=0 timeout 5400 python -W ignore ../../regional/r5_ls.py global ... ; R5_STORM=8.16,86.10,15 R5_RAIN03=1 R5_TOFD=1 R5_VI=2 R5_CONVEV=5 ... r5_run.py ... vi2a_nivar.json 1 ...`
**Rule (register in rootcause.md before the first run):** VI-2 is good enough for operations if OPS-A keeps at least half of VI-2's improvement over CMB-A* on 24-72 h track and 48 h pressure, with no lost or false landfall that VI-2 does not have. OPS-B is information. Only run if VI-2 is adopted. Cost ~3.9 GPU h each.
**HR-IC-14:** same storms, HR-IC start cut to the 14 live levels. The job makes the file itself: put
`python -W ignore ../../ops/test_levels.py /kaggle/working/hric_fields.npz /kaggle/working/hric14.npz;` before the r5_run command and set `R5_HRIC=/kaggle/working/hric14.npz`. (The script's own check also prints; harmless.) Only if HR-IC is adopted - on 4 storms it showed no clear gain (rootcause 23 Dec 03:42), so today this test is NOT worth GPU time.

## 4. P-3b result (23 Dec 04:38 IST): no remedy that uses ECMWF alone meets the limits
RMS against the 37-level columns, 5-start mean (worst storm). Limits, worst storm at 850 hPa: T 0.10 K, wind 0.3 m/s.
| Way of filling | T 850 | wind 850 (u, v) | T 800 | humidity 800 | wind 800 (u, v) |
|---|---|---|---|---|---|
| straight lines (now) | 0.24 (0.29) K | 0.39, 0.41 (0.48, 0.65) m/s | 0.59 K | 1.15 g/kg | 1.13, 1.17 |
| R1 cubic | 0.23 (0.29) | 0.37, 0.38 (0.46, 0.61) | 0.60 | 1.09 | 1.09, 1.12 |
| R2 cubic + heights | 0.18 (0.20) | same as R1 | 0.27 | 1.09 | 1.09, 1.12 |
| R3 + mean detail | 0.19 (0.21) | same | 0.27 | 1.10 | 1.09, 1.13 |
R2 halves the temperature error between levels (the analysed heights hold that information) but wind and humidity detail is simply not in 14 levels. All NOT met.
**R4, registered here:** detail from the GFS analysis (0.25 deg, 25-50 hPa steps in the troposphere: [inventory of the 0.5 deg file](https://www.nco.ncep.noaa.gov/pmb/products/gfs/gfs.t00z.pgrb2.0p50.f003.shtml); the 0.25 deg list is checked by the reader). filled = ECMWF by R2/R1 + (GFS - the same filling of GFS from the 14 levels). Checks: (a) if GFS = ECMWF + any field linear in ln p, the filled levels are exact to 0.02 K / 0.02 m/s / 0.02 g/kg; (b) the 14 ECMWF levels stay untouched; (c) PROXY only, because no real GFS file with these levels is on this machine: 'GFS' = ERA5 smoothed to 1.5 deg; report the error, no pass claim.
