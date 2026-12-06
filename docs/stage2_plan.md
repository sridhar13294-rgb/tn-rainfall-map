# Stage 2 plan - the 3-D ocean in the forecast (started 6 Dec 2026)

User 6 Dec 22:41 IST: "Start working on stage 2". Stage 1 stays priority until Day-10 closes (height-split screen running).
Method rules apply (docs/method_rules.md): register each test before its result, stamped verdicts, fail-5why, no gate relaxed.

## Where Stage 2 stands (built Oct 2026, docs/stage2_ocean.md)
- 1-D columns (ocean.py) under every sea point = the ocean Stage 1 uses.
- currents.py (Ekman drift + upwelling) and rgo.py (1.5-layer reduced-gravity ocean, Kelvin/Rossby waves) are wired into mm2.py
  (setting ocean3d = 'ekman' | 'rgo'). rgo under JAX on a T4: 0.057 s per model day, global (tn-oc-jaxspin) -> free.
- Ocean-only skill, real ERA5 fluxes, monsoon 2019: rgo fixes Somalia/Oman coastal cooling (-4.75/-4.87 vs ERA5 -4.82/-5.40) at the
  same RMS as the columns (0.59 vs 0.60).
- Coupled check (Stage 1 item #6, Nov): rgo vs columns -> no track difference -> Stage 1 kept the columns.
- Veros 2 deg spun up 2017-01 -> 2019-05 with ERA5 forcing (tn-oc-jaxspin, recorded 6 Dec): monsoon 2019 corr 0.866, RMS-anom 0.897 -
  NOT better than the 2-month spin-up (0.871 / 0.836) and worse than rgo (0.930 / 0.59); Indian-Ocean RMS drifts up every summer
  (0.66 -> 1.47 K). Veros is parked as the long-range path.

## Root causes already known (from the October tests)
1. Ocean START state is monthly climatology (WOA23) for every past case. cyc_ocean.py can fetch RTOFS only for today, so all hindcasts
   (storms, exam) start from climatology: wrong mixed-layer depth, no barrier layer of that year, no pre-existing cold or warm eddies.
2. Cold wakes about half of ERA5 (-0.51 vs -1.30 K where ERA5 cools > 1 K): forcing too weak in the ocean-only tests (ERA5 winds,
   crude fluxes) plus point 1.
3. Coastal upwelling squeezed into one grid cell south of Sri Lanka (up to -4 to -5.6 K).

## Items and DRAFT gates (for the user to approve; nothing is scored before approval)
- S2-1 Ocean start from a daily analysis for past dates (HYCOM GOFS 3.x, open THREDDS, no account; fallback GLORYS12 if the user
  opens a Copernicus Marine account). Gate: start-state mixed-layer depth and 0-50 m heat content closer to the analysis than WOA on
  the storm cases (trivially true) AND the cold-wake test (S2-3) improves.
- S2-2 SST forecast skill, coupled 10-day runs (exam starts 2020): North Indian Ocean SST RMSE at day 5 and day 10 vs ERA5, ocean
  on ('rgo' + analysed start) lower than BOTH persistence and the columns, by more than 2 SE.
- S2-3 Cold wakes, coupled, 7 Bay storms: mean SST change where ERA5 cools > 1 K within 30 % of ERA5 (now about 50 % short).
- S2-4 Coastal upwelling band: no cell colder than the ERA5 minimum by more than 1 K in the wake set (fix the one-cell squeeze).
- S2-5 Do no harm: with the ocean on, every Stage 1 gate still passes (tracks gate B + 72 h, P3, exam z500, Day-10).
- Adoption: S2-2 to S2-5 all pass -> ocean3d='rgo' + analysed start becomes the default. Veros stays parked (above).
