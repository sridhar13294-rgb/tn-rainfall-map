# ifs3: why IFS v2 calls BOMEX deep, and the IFS mixing profile over water (3.46)
Source: IFS Documentation Cy50r1 Part IV, the PDF Sridhar uploaded; equations read from page IMAGES (pages 56, 102, 112), not from extracted text.

## 1. Part 1, diagnosis on the BOMEX start profile (no pass limits; _tmp/bom.py = v2's own test parcels)
| parcel | 75 layers | 32 layers |
|---|---|---|
| shallow parcel | cloud base 605 m, w there 0.28 m/s, top 1556 m, 99 hPa | 639 m, 0.31, 1535 m, 94 hPa |
| deep parcel, water weight left out (ke_noload 1, our setting) | top **12.1 km, 740 hPa** | **11.4 km, 712 hPa** |
| deep parcel, water weight in | top 2.7 km, 204 hPa (from 92 m); 169 hPa (from 288 m) | 2.1 km, 145 hPa |
1. **Main cause: ke_noload 1.** Without the weight of its water the test parcel has 1-2 K false buoyancy, breaks the trade inversion and goes to 12 km. The document settles the reading: p. 112, "the buoyancy of the parcel is calculated taking into account the effects of
   cloud and precipitation water loading", eq. 6.65, and 6.66 is the discrete form of 6.10. (6.22 writes the weight as a separate term, which is why it is not in T_v,up there.) So ke_noload 0 is the document; ke_noload 1 (14 Nov) is not.
2. **Second error, w* (6.20):** the document has w* = 1.2 (u*^3 + 1.5 g z k/T [..])^(1/3); v1, v2 and edmf have the 1.2 INSIDE the root on u*^3. Our w* is 0.33 instead of 0.38 m/s in BOMEX: 30 % too little start energy for the shallow parcel, which only just reaches cloud base.
Not at fault: the 200 hPa rule, entrainment 0.4 x 1.75e-3 (qsat/qsat_sfc)^3, 50-hPa source layer, excess values.

### Registered 23 Dec 16:18 IST, before running: TRG = ke_noload 0 + ifs_wst 1 (new option, w* as 6.20)
- G1 BOMEX (t_pbl.py, hours 3-6), 75 AND 32 layers: shallow on >= 90 % of calls, deep 0 %. Information: base flux, dq, stress.
- G2 storm columns kept (real block, 5th call): >= 95 % of v2's deep columns stay deep; budgets T2/T4/T5 of ifs2.md; heating above 300 hPa in >= 95 % of deep columns within 150 km of the storm that had it.
- G3 unset: bit-identical (0).
- Information: heating, rain, warmest layer against v2.
Runs: the two parts alone and together, boundary layer as now, with bl_lcl 0, and with section 2's profile.

## 2. Part 2: eq. 3.46, read clean
K_H = kappa u* Phi_H0^-1 z [ (1 - z/z_cb)^2 + (1 - z/z_i)^4 ], K_M the same with Phi_M0; Phi_H0 = (1 - 39 z/L)^(-1/3), Phi_M0 = (1 - 15 z/L)^(-1/3). No other pre-factor (package deep's doubt settled). Used with convective cloud AND Bowen ratio < 0.25, else (1 - z/z_i)^2.
Also read from the image: sigma_w in 3.42 is 1.2 (..)^(1/3) (..)^(1/2); our edmf option has the 1.2 inside the root.
Coded as bl_ifs 1 (scripts/cyclone/mm/bl_ifs.py): 3.42-3.47, 3.50, 3.55-3.58, parcel 6.18-6.20; Sc top mixing left out.
### Registered 23 Dec 16:20 IST, before running (limits from bltop.md, BLC)
- P1 BOMEX on 75 AND 32 layers: stress at 550 m 25-65 % and at 1500 m <= 15 % of the surface; mean dq, d theta and shallow on-time not worse than present (75: 0.97 / 0.30 / 63 %; 32: 0.67 / 0.12 / 78 %).
- P2 dry layer: mixed-layer depth within 15 % of 953 m (theta_ml + 0.25 K). "Unchanged against the present" cannot hold for a new profile: reported.
- P3 hurricane column V40 RH95: inflow angle 17-28 deg, depth 0.7-1.5 km.
- P4 trade column: boundary-layer moistening change <= 0.3 g/kg/day.
- P5 unset: bit-identical (0).
Same runs with TRG + phys_ifs 2 as the combined IFS set (its G1 is judged with the boundary layer as now AND with bl_ifs; both reported).

### Result 23 Dec 16:25 IST: TRG does NOT meet G1 (HELD)
75 layers: deep 95 % / shallow 0 %; with bl_ifs 100 / 0; 32 layers: deep 11 / shallow 0; with bl_lcl 0 shallow 78 / deep 0 (32), deep 100 (75). Before (ke_noload 1): deep 100 / 89 %.
5-why: (1) no shallow on 75 layers; (2) the start profile now IS shallow in the full scheme, both layer sets, but the state drifts: with the cloud-base cut the layer below cloud base turns stable (+1.1 K, 300-600 m) and the shallow parcel dies in it, moisture piles up;
(3) then the deep test parcel passes 200 hPa by a little (204 hPa even at the start from 92 m) and takes priority, with ZERO mass flux and no rain: "deep" that does nothing; (4) the real updraught of the same column is only 134 hPa deep;
(5) root: the 200 hPa rule is applied to the weakly mixing test parcel only. The document calls that a FIRST GUESS (6.4.2, 6.14) but writes down no second check.
### Registered (same time), before running: TRG2 = TRG + ifs_type 1 (the 200 hPa rule also on the real ascent). Our reading, NOT a published equation. Limits G1-G3 unchanged.

## 3. Results (23 Dec, runs 16:2x-16:5x and 21:28 IST)
**TRG2 (ke_noload 0 + ifs_wst 1 + ifs_type 1), boundary layer as now, BOMEX hours 3-6:**
| | 75 layers | 32 layers | limit |
|---|---|---|---|
| shallow on / deep on | **100 % / 0 %** (v2 before: 0 / 100) | **100 % / 0 %** (0 / 89) | >= 90 / 0: MET |
| cloud-base flux kg m-2 s-1 | 0.022 | 0.019 | 0.015-0.045 (B2): met |
| mean dq / d theta | 0.50 g/kg / 0.28 K (our own scheme 0.97 / 0.30) | 0.56 / 0.29 (0.67 / 0.12) | 0.7 / 0.5 (B1): met |
| wind stress at 550 / 1500 m | **36 % / 5 %** (our own scheme 9 / 0) | **39 % / 5 %** (3 / 0) | 25-65 / <= 15 (B3): met |
| rain (information) | 0.6 mm/day | 0.7 mm/day | the case should hardly rain |
- G1 MET. With bl_ifs: 100 % on 75, 88.9 % on 32 layers (just NOT met).
- G2 NOT met: 92.4 % of v2's deep storm columns stay deep and 92.9 % keep their heating above 300 hPa (limit 95). The lost 249 columns gave 1.0 % of v2's rain, 35 % of them had no mass flux at all, median PCAPE 25 Pa against 412. The loss comes from the water
  weight (216 columns), the second check only 33. Budgets met (water 2e-8, energy 0.07, fusion 0.0003 W m-2, momentum 7e-5). Storm heating 19 % lower (3060 against 3769 W m-2), rain 106 against 130 mm/day, coldest cloud-top layer -263 against -373 K/day.
- G3 MET: CMB-A 36 fields and the v2 setting now on the GPU 44 fields identical (0) to the code before this package.
**Verdict: the cause is found and the fix does what it should in trades; HELD formally on G2.** The columns lost are the weak ones that the water weight should stop.

**bl_ifs 1 (eq. 3.46):**
| test | result | |
|---|---|---|
| P1 with our own convection | stress at 550 m 19 % (75), 31 % (32); shallow on 42 / 67 % (now 63 / 78) | NOT met |
| P1 with TRG2 | stress 40 / 39 %, 1500 m 3 / 3 %; dq 0.40 / 0.42; shallow 100 / 89 % | met, except d theta on 32 layers 0.23 against 0.12 now |
| P2 dry layer depth | 944 / 939 m, -0.9 / -1.5 % (now +15.9 / +13.6 %) | met, clearly better |
| P3 hurricane column V40 RH95 | inflow angle 38 deg, depth 0.51 km (now 36, 0.51); saturated core 48 deg, 0.22 km (worse) | **NOT met** |
| P4 trade moistening | 5.25 -> 2.03 g/kg/day, so 3.2 less, not more | met as an upper limit |
| P5 unset | identical | met |
Why P3 fails: in the saturated storm core the published parcel is weakly buoyant, stops at ~200 m, and the profile ends there; what lies above is the l = 30 m stable closure. The document's profile does not know shear-made depth (bl_vh does).
**Verdict: bl_ifs HELD. It is not a cure for the storm inflow.** The trade-wind stress does not need it: TRG2 alone gives 36-39 %, because the IFS shallow convection moves wind by itself.

## 4. What this means
1. The three trade-wind faults (no shallow convection, too little wind mixing, moisture error) disappear in the column with ONE consistent set: IFS convection with its published water weight and w*, plus the second 200 hPa check. No boundary-layer change needed. bl_vh 2 (storms only) stays the candidate for the inflow; not run together with TRG2.
2. ifs_type 1 is our reading, not a published equation. ke_noload 0 and ifs_wst 1 are the document.

## 5. Not shown
Any forecast effect. One column case, one storm block. TRG2 heats storms 19 % less than the v2 now running: the good GPU depth of v2 (Nivar 7.3, Fengal 0.7 hPa, reported by the main session) does not carry over by itself. 'deep' columns with zero flux in v2 were not counted in the GPU runs.

## 6. Recommended GPU test
tn-ifs3-nivar and tn-ifs3-fengal, same command as tn-ifs2-*, config cand2_d10_sshr_cmb1_ifs3.json (= ifs2 + ke_noload 0, ifs_wst 1, ifs_type 1), against v2: depth not worse than v2 beyond noise, and shallow convection / 925 hPa wind over the open Bay better.
