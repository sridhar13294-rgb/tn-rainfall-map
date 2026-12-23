# Package ops - daily operations (Stage 6) and product gates

## 1. Tests, registered 22 Dec 22:11 IST before running them (scripts/ops/test_ops.py)
- O-1 dry run: a full cycle with the fake backend ends DONE, opens no network connection and starts no outside process; every stage has a time limit.
- O-2 failures: (a) a late ECMWF start falls back to the next allowed source and the product is labelled so; (b) no start at all = FAILED, no product; (c) 9 km failure -> the global-only product, labelled DEGRADED; (d) a stage that fails once is retried once; (e) a run stopped half-way resumes without repeating finished stages; (f) the paid machine's delete step is called on success, failure and time-out; (g) a second cycle cannot start while one is running.
- O-3 no look-ahead: no source is ever chosen before its stated release time, and best-track / ERA5 names are refused for a live cycle.
- O-4 licence gate: with commercial = true, a source without a commercial-use licence on record is refused.
- O-5 products on real 9 km output (VI-1 Nivar): district rain equals scripts/regional/r5b_score.py's own numbers for the same day (hit rate exact, correlation within 1e-6).
- O-6 scorecard: known synthetic cases give hand-computed POD, FAR, ETS; identical models give margin 0 and are NOT called "better"; a really better model is.
- O-7 live start (real files of 16 Nov 2026 12 UTC): scripts/ops/global_run.py runs 6 h at T42 on this machine from the multi-centre start with the advisory storm position, no ERA5 and no best track: finite, and writes the same keys as the present test driver (r5_ls.py).
- O-8 option safety: r5_run.py with R5_STORM unset takes the same storm point as before.

## 2. Results
- O-1 to O-6 and O-8: 16 of 16 checks PASS (dry run; no network, no GPU). First run found one real bug: a resumed cycle kept the deleted machine as "done" (O-2e failed; fixed, rerun passed).
- The first O-7 try stopped at once: a source without a licence record crashed the gate (GEOS). It is now refused with a message.
- O-7 (live start, T42, 6 h): see the last line of this file.

## 3. What runs daily today
| Chain | When | What | State |
|---|---|---|---|
| daily.yml | 09:45, 18:00 IST | TN SMART gauges -> map | live website, untouched |
| forecast.yml | 03:45, 07:00, 15:00 IST | GFS / ECMWF / ICON / GEM maps | live website, untouched |
| cyclone-mmlive.yml + ours_fetch_m.py + consensus.py + vitals.py + live2.py | on request | own global model at 1.5 deg from up to 8 centres, storm position from NCEP/JTWC files | last start files 16 Nov 18 UTC |
| r5_ls.py -> r5_run.py | Kaggle tests | T170 global -> 9 km | needs ERA5, the storm list, best track: cannot run live |

## 4. What changes when the run is live
| Input | Tests use | Live | Consequence |
|---|---|---|---|
| Global start | ERA5 1.5 deg, 13 levels | ECMWF + GFS mean, same grid and levels (existing code) | small change of code; quality to be measured |
| 9 km start (HR-IC) | ERA5 0.25 deg, 37 levels | ECMWF open data 0.25 or 0.1 deg, but only 14 levels (13 at or below 50 hPa) | the HR-IC gain must be re-tested with 13-14 levels before it counts for operations |
| Storm position (VI-1/VI-2) | IBTrACS best track | NCEP tcvitals advisory | live positions are worse than best track; test VI-2 with a displaced start (section 9) |
| No storm | never tested | most days | r5_run runs without a storm if R5_VI is unset; the 9 km model has no fair-weather test yet |
| Sea temperature | ERA5 0.25 deg | OSTIA 0.05 deg, previous day; fallback GFS surface temperature | adapter to write |
| Land state | ERA5 | GFS soil and skin temperature, top layer (existing); ECMWF open data has 4 soil layers | lower soil layers (skin_ifs start) still missing live |

ERA5 is about 5 days behind and IBTrACS comes after the storm: both are for tests only, and the code refuses them in a live cycle.

## 5. Data that exist (pages read 22 Dec 2026)
| Source | Resolution, levels | Ready after the run | Licence for a sold product |
|---|---|---|---|
| ECMWF open data 0.25 deg | 14 levels 1000-10 hPa, 4 soil layers | about 7.6 h (schedule ends 07:34 / 19:34 UTC) | CC BY 4.0: commercial use allowed, credit needed |
| ECMWF open data 0.1 deg (9 km), since 20 Oct 2026 | IFS only; surface and level files separate | 0.25 deg + about 2 h | same |
| GFS 0.25 deg | more levels than ECMWF open data (inventory not checked) | about 3.6 h for the run folder; 4 h planned | open; credit; no NOAA endorsement |
| Canadian GDPS 0.15 deg | - | ~6 h (not measured) | commercial use allowed, credit |
| Meteo-France ARPEGE 0.25 deg | - | - | Licence Ouverte 2.0; text not read, switched off |
| DWD ICON | - | - | terms page not read, switched off |
| UK Met Office 10 km | - | - | CC BY-SA (share-alike): switched off for a sold product |
| OSTIA sea temperature | 0.05 deg | daily 12:00, previous day | free, "any purpose", credit and usage records |
| NOAA OISST | 0.25 deg | daily, delay not stated | terms not stated on the page |
| NCEP tcvitals | storm position, wind, pressure | with the GFS run | NCEP public file |
| JTWC b-deck (NCAR/RAL mirror) | same | few times a day | terms for commercial use not found: switched off |
| IMD advisories (RSMC New Delhi) | official position | PDF only | not machine-readable; use not cleared |
| IMD rain and station data | - | - | an IMD Chennai undertaking bars commercial use and passing data on; commercial buyers pay 100 % |

FOR SRIDHAR, before selling: (1) written permission from IMD and TNSDMA for any of their data shown in, or used to make, the sold product; the TNSDMA terms were not found. (2) A lawyer's view on private severe-weather statements; I found no licence rule for private forecasters, which is not proof that there is none. I am not a lawyer.

IMPORTANT FOR P-1: ECMWF's own 9 km fields are now free. "Sharper than 0.25 deg" is no longer an advantage by itself; the product must beat ECMWF 0.1 deg, which is a harder bar than the one written on 17 Dec.

## 6. Timing, 12 UTC run (best for a morning product)
| Step | From ECMWF 0.25 deg | From ECMWF 0.1 deg |
|---|---|---|
| Start data ready | 01:04 IST | about 03:05 IST |
| Download, prepare (limit 25 min) | 01:15 | 03:20 |
| GPU, global, 9 km dev area (46 min measured on a T4 for 5 days, whole job) | 02:05 | 04:10 |
| Products | 02:10 | 04:15 |
If ECMWF is 90 min late the cycle runs from GFS alone and the product says so. The 0.1 deg time is from ECMWF's "about 2 hours", not measured.

## 7. E2E machines and cost (prices without 18 % GST, billed per minute)
| GPU | Rs/h | Dev area, 1 run (~50 min) | Full 730 x 490 area, 1 run |
|---|---|---|---|
| T4 16 GB | 30 | ~Rs 30 incl. GST | does not fit (measured out of memory) |
| L4 24 GB | 49 | ~Rs 48 if as fast as a T4 (not measured) | too slow (hours) |
| L40S 48 GB | 102 | - | not measured |
| A100 80 GB | 189 (spot 66) | ~Rs 60-110 | 50-90 min -> Rs 185-335 (estimate) |
| H100 80 GB | 379 (spot 70) | - | not measured |
Estimate for the full area: A100 was 4.7x a T4 on the global model; 5 days on a T4 took 160 min (a run that went bad, so a lower bound) to ~6 h (dev-area time x 9.2 cells). The 60 min target is therefore open until measured.
Two dev-area runs a day: ~Rs 1,800 a month on a T4, ~Rs 2,900 on an L4. Two full-area runs a day on an A100: ~Rs 11,000-20,000.
E2E asked for 24 h of balance at each launch (Nov): ~Rs 850 T4, ~1,390 L4, ~5,350 A100 incl. GST. The stored E2E token failed on 2 Dec (HTTP 401): a new one is needed. The A100 precision fix has not been confirmed on an A100. month_cap_rs is 0: nothing can be meant to spend yet; the live backend is not written.

## 8. P-1 scorecard design (register before the first run)
- Period: 1 Oct - 31 Dec 2024 and 2025, one 12 UTC start a day = 184 runs, 5 days, dev area, frozen model version. Tuning on these days is forbidden once scoring starts.
- Start: only what existed that day: ECMWF 0.25 deg step 0 + GFS, advisory storm position, previous-day OSTIA. No ERA5, no best track.
- Opponents: ECMWF open data and GFS, same start hour, same lead, both area-averaged to the same districts. AWS holds ECMWF 0.25 deg from 1 Feb 2024 and GFS (NCAR lists 2015 on). ECMWF 0.1 deg exists only from 20 Oct 2026: a second table for Oct-Dec 2026 on.
- Truth: IMD gridded rain by district (day = 03-03 UTC); TN SMART gauges here start 1 Jan 2026, so not for 2024/2025. Track: IBTrACS.
- Scores (scorecard.py): MAE, POD, FAR, ETS at 64.5 and 115.6 mm, leads day 1-5; track and landfall error by storm. "Better" only if the 95 % interval excludes zero; track needs at least 5 storms, and two seasons may not have 5 in the area - then report the margin, not a win.
- PASS proposal for Sridhar: better on ETS 64.5 mm and MAE for days 1-3 against BOTH, and not worse on FAR; no lead hidden.
- Size (estimate): opponents 4 fields 3-hourly, 1.5 MB each: ~0.25 GB a run, ~45 GB a model if kept global; cut to 0-25N 65-100E on arrival, < 1 GB. Start fields ~0.1 GB a day per centre before cutting to 1.5 deg.
- GPU: 184 x 46 min = 141 T4 hours = ~4.7 weeks of one 30 h Kaggle quota, or ~Rs 5,000 on E2E T4.
P-2: reliability() counts every scheduled day, also those that never started; DEGRADED (global only or GFS-only start) does not count as on time. 30 daily runs allow 1 miss at 95 %.
P-3: compare() returns the margin and interval for both opponents.

## 9. GPU tests recommended (gain per GPU hour)
1. Live-like start, 5 storms (~4 h): run VI-2 with the advisory position instead of best track (R5_STORM='lat,lon,kt' R5_VI=2). Shows how much of the gain survives in real time. Needs the old tcvitals files from the GFS archive for each start.
2. HR-IC with 13 ECMWF-like levels, 5 storms (~4 h), only if HR-IC is adopted.
3. Fair-weather 9 km run, 3 ordinary NE-monsoon days (~2.5 h): R5_VI unset. Most operational days are like this and none has been tested.
4. On E2E when Sridhar is ready: 1 h benchmark of L4 / A100 with the precision gate (day-1 z500 within 0.5 m of T4) and the full area.

## 10. Finding outside this package (for the scoring owner)
r5b_score.py takes global rain at exactly 03 UTC but 9 km rain at the nearest 6-hourly map, so every 9 km rain day is shifted by 3 h (all 5 storms). With linear interpolation the VI-1 means go from corr 0.163 to 0.181 and hit 0.31 to 0.38 (Nivar 0.05 -> 0.20, Gaja 0.70 -> 0.56). It does not change the VI-1 or stage-5 verdict (global 0.51). Exact cure: also save the rain at 03 UTC in r5_run.py. I changed neither file for this.

## 11. Not shown
No live download was tried (this machine cannot reach the data sites). ECMWF 0.1 deg: file path is given as 0p10 on the server and 0p1 in their Python tool - confirm on the first live day. No E2E call was made. The live backend, the OSTIA adapter and the regional start from ECMWF open data are not written. Speed on L4, L40S and H100 is unknown.

## Sources
[ECMWF open data](https://www.ecmwf.int/en/forecasts/datasets/open-data), [ECMWF licence, Oct 2025](https://www.ecmwf.int/node/29497), [9 km from 20 Oct 2026](https://forum.ecmwf.int/t/ecmwfs-9km-data-is-free-and-open-from-tuesday-20th-october/15459), [schedule](https://confluence.ecmwf.int/spaces/DAC/pages/272310483/Dissemination+schedule), [ecmwf-opendata tool](https://github.com/ecmwf/ecmwf-opendata), [AWS archive dates (third party)](https://github.com/KnownStormChaser/master-weather-model-list/blob/main/models/nwp_models/global/eu/ifs.md), [GFS on AWS](https://registry.opendata.aws/noaa-gfs-bdp-pds), [GFS archive](https://gdex.ucar.edu/datasets/d084001/), [GFS folder times](https://nomads.ncep.noaa.gov/pub/data/nccf/com/gfs/prod/gfs.20250714), [OSTIA](https://data.marine.copernicus.eu/product/SST_GLO_SST_L4_NRT_OBSERVATIONS_010_001/description), [Copernicus Marine licence](https://marine.copernicus.eu/user-corner/service-commitments-and-licence), [Canada licence](https://eccc-msc.github.io/open-data/licence/readme_en), [ARPEGE](https://data.gouv.fr/en/datasets/paquets-arpege-resolution-0-25deg), [UK Met Office](https://registry.opendata.aws/met-office-global-deterministic/), [JTWC via NCAR](https://hurricanes.ral.ucar.edu/repository/contributors/), [IMD Chennai data form](https://mausam.imd.gov.in/chennai/mcdata/data_supply.pdf), [IMD data supply](https://dsp.imdpune.gov.in:443/data_supply_service.php), [E2E prices](https://www.e2enetworks.com/pricing.md), [E2E billing](https://docs.e2enetworks.com/docs/tir/Nodes/instance-billing.md)

## 12. O-7 result
PASS (third try): multi-centre start of 16 Nov 2026 12 UTC, storm from the advisory position (11.6N 85.9E, 30 kt), 6 h at T42 in 88 s; finite; same output keys as the test driver. Try 1 stopped on a source without a licence record; try 2 stopped because the regional code defaults to double precision (now set to single inside the script, as every Kaggle run does). Run with OPS_COMMERCIAL=0, because the only record that day was the JTWC mirror, which the licence gate refuses for a sold product.
It proves the wiring only: T42, no 9 km step, no skill check. The "no soil water" warning in the log is a false alarm (a second, by-design call for the soil layers); live soil layers 2-4 do fall back to layer 1.
