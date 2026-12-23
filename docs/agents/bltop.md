# bltop: one cause for three faults at the top of the boundary layer (package deep, started 23 Dec 16:03 IST)
Faults: (a) storm-core inflow too strong (deep.md); (b) 80 km model: 925 hPa wind +1.8 m/s too fast after 24 h, 10 m wind right (flow80.md); (c) shallow convection almost never starts on the 9 km layers (0 of 1025 sea columns with the IFS trigger).

## 1. Reading (code against the IFS document, Cy47r3 Part IV sec. 3.3, read through a summary tool)
- Our bl_lcl 1 (4 Nov, "IFS EDMF principle") cuts the K-profile at the cloud base of the LOWEST LEVEL's air, height counted from the ground (the code comment itself says 70-100 m too low), and K goes to zero there as (1 - z/h)^2.
- The IFS does not do that: with convective clouds over water its profile has TWO parts, (1 - z/z_cb)^2 and (1 - z/z_i)^4 with z_i the top of the rising parcel in the cloud layer, plus an entrainment coefficient at the top; above that l = 150 m (unstable)
  or 30 m with long-tail functions (stable). So we took the cut and left out everything that carries across it. (Exact pre-factors of eq. 3.46: the extraction is garbled; NOT confirmed.)
**Hypothesis H0 (common cause): K is forced to zero at a height below the true cloud base, with nothing across it.** Expected: (1) momentum stress stops there -> wind above runs free [b, a]; (2) heat and water pile up below it and a thin stable, un-mixed layer
forms between the cap and cloud base -> the test parcel stops in it, just below cloud base -> no shallow convection [c]; (3) 32 thick layers step over the gap, 75 thin ones resolve it.

## 2. Registered 23 Dec 16:05 IST, before running: BOMEX column with the model's own physics
Case: Siebesma et al. (2003) Appendix B (fluxes 8e-3 K m/s and 5.2e-5 m/s, u* 0.28, f 0.376e-4, u_g -10 + 1.8e-3 z, subsidence -0.65 cm/s at 1500 m to 0 at 2100 m, cooling -2 K/day to 1500 m to 0 at 3000 m, drying -1.2e-8 /s below 300 m to 0 at 500 m; thetal 298.7 / 298.7 / 302.4 / 308.2 / 311.85 K
and qt 17.0 / 16.3 / 10.7 / 4.2 / 3.0 g/kg at 0 / 520 / 1480 / 2000 / 3000 m; u -8.75 to 700 m, -4.61 at 3000 m). The paper's table is garbled in the extraction; numbers it does show agree, the rest are the commonly used set (not re-read).
Radiation replaced by the case's. 75 regional layers (252 s, convection every 5th call) and 32 global layers (1200 s). Scores: mean of hours 3-6.
Reference limits: B1 mean |d theta| <= 0.5 K and |d q| <= 0.7 g/kg over 0-2500 m (the LES stays near its start); B2 shallow convection active >= 90 % of calls, cloud-base mass flux 0.015-0.045 kg m-2 s-1 (observed ~0.02-0.03 as cited in our code);
B3 momentum flux at 550 m is 25-65 % of the surface stress and <= 15 % at 1500 m (paper: falls monotonically to zero in mid cloud layer).
**H0 supported if** with the present settings on 75 layers B2 or B3 fails AND removing only the zero at the cap (bl_lcl 0) restores the failing one; and if on 32 layers shallow convection is active where on 75 it is not.
Versions run for diagnosis: present, bl_lcl 0, bl_lcl 2, bl_entr 1, sh_cmt 1, bl_vh 2, bl_vh 3, phys_ifs 2.

### Result 23 Dec 16:11 IST: H0 half right. Two causes, not one
BOMEX, hours 3-6 (75 = 9 km layers, 32 = 80 km layers; convection "present" = our mass-flux scheme, "v2" = phys_ifs 2):
| version | mixing depth | shallow on | cloud-base flux | mean dq g/kg | stress at 550 m / surface |
|---|---|---|---|---|---|
| limits | - | >= 90 % | 0.015-0.045 | <= 0.7 | 25-65 % |
| 75, present | 502 m | 63 % | 0.010 | 0.97 | **9 %** |
| 75, cap off (bl_lcl 0) | 933 | 51 | 0.009 | 1.05 | **35 %** |
| 75, bl_lcl 2 / bl_entr 1 / bl_vh 2 | 502-536 | 63 | 0.010 | 0.97 | 9 % |
| 75, bl_vh 3 / edmf 1 | 518 / 497 | 54 / 30 | 0.009 / 0.007 | 1.00 / 0.84 | 21 / 10 % |
| 75, v2 (cap on / off) | 376 / 933 | 0 / 0 | 0 | 1.51 / 0.75 | 2 / 35 % |
| 32, present | 477 | 78 | 0.021 | 0.67 | **3 %** |
| 32, v2 (cap on / off) | 367 / 1057 | 0 / 0 | 0 | 1.17 / 0.54 | 3 / 33 % |
- **Momentum part SUPPORTED:** the cap lets 3-9 % of the stress through at 550 m, on both layer sets; removing it gives 33-35 %. This one cause explains (b) and, with deep.md, (a).
- **Shallow part NOT supported:** removing the cap does not start shallow convection, and the number of layers is not the reason (v2 0 % on 32 layers too). The 80 km model "has" shallow convection because it runs our own scheme with an easier trigger
  (the parcel only has to make cloud), not the IFS one.
- **Cause of (c), new:** (1) in BOMEX, a case without deep convection, v2 calls the column DEEP at every refresh of the first 50 minutes: its deep test parcel passes the trade inversion, and deep has priority over shallow. (2) The published shallow parcel is marginal even on the
  perfect BOMEX profile (own 5-m code): it reaches cloud base at 585 m with w 0.30 m/s and 0.1 K negative buoyancy, so small errors stop it. Which part of the deep test is at fault belongs to package ifs2's code; not located.
### Registered 23 Dec 16:11 IST, before running: treatment BLC (one setting for 80, 9 and 3 km, built from published parts)
The layer below cloud base is mixed by the K-profile with the cloud-base cut (Hong & Pan / IFS dry part, present); across cloud base wind is carried by the shallow cumulus themselves, with the same mass flux as heat and water (IFS 6.8, option sh_cmt of package flow80);
where shear, not buoyancy, makes the turbulence (storms) the depth follows Vogelezang & Holtslag (1996), weighted by the mechanical share of the mixing velocity (bl_vh 2). Resolution enters only through the fluxes; no dx-dependent number. Setting: bl_vh 2 + sh_cmt 1.
Pass if: BOMEX B3 on 75 AND 32 layers, B1/B2 not worse than present; dry convective layer (heat flux 0.06 K m/s, 4 K/km, no wind, no moisture, 6 h) depth of the mixed layer within 15 % of sqrt(2 (1 + 2 x 0.2) Q t / gamma) = 953 m and unchanged against the present code;
hurricane column as in deep.md (angle 17-28, depth 0.7-1.5 km); 4 Nov P1 (trade column moistening change <= 0.3 g/kg/day). The 3-D parts of the 4 Nov P1 checks need the GPU.

### Result 23 Dec 16:14 IST: BLC does NOT pass as registered (two near misses), but it repairs most of the wind fault
| check | 75 layers | 32 layers | limit | |
|---|---|---|---|---|
| stress at 550 m / surface | 24.7 % (present 9) | 25.3 % (present 3) | 25-65 % | 75 just NOT met, 32 met |
| stress at 1500 m | 4 % | 5 % | <= 15 % | met |
| BOMEX dq / d theta | 0.99 / 0.32 (0.97 / 0.30) | 0.64 / 0.12 (0.67 / 0.12) | 0.7 / 0.5 | 75 dq NOT met, 2 % worse than present; 32 met |
| shallow on / cloud-base flux | 74 % / 0.013 (63 / 0.010) | 67 % / 0.018 (78 / 0.021) | 90 % / 0.015-0.045 | on-time NOT met; flux met on 32 only |
| dry layer depth after 6 h (theta_ml + 0.25 K; analytic 952 m) | 1099 m, +15.4 % | 1070 m, +12 % | 15 % | 75 just NOT met; identical to the present code |
| hurricane column, trade moistening | 25 deg, 0.81 km; +0.02 g/kg/day (deep.md, bl_vh 2) | not run | as there | met |
All of the wind repair comes from sh_cmt (24.7 % without bl_vh 2 too); bl_vh 2 changes nothing in trades and acts only in storms: the two parts do not disturb each other.
When shallow convection is on, its flux is 0.023-0.031 (right size); the low mean comes from gaps of about 40 minutes when it switches off.
### Registered 23 Dec 16:14 IST, before running: SHG (why the gaps?)
Suspect: the test parcel overshoots the inversion, the cloud counts as thicker than 200 hPa, so it is "not shallow", and the deep scheme does not take it either. The same overshoot would make v2 call BOMEX deep. Supported if sh_dmax 30000 Pa (diagnosis only) closes the gaps (on >= 90 %).
**Result 23 Dec 16:15 IST: SHG NOT supported** - output identical with 30000 Pa. On the reference profile the shallow parcel stops at 1745 m (120 hPa of cloud), below the limit.
### Registered 23 Dec 16:15 IST, before running: SHG-2
Reading conv_mf: with mf_wke 0 (our setting) a parcel that was buoyant once dies at the FIRST level of negative buoyancy; just below cloud base it always is slightly negative (0.1 K, section 2). Supported if mf_wke 1 (IFS eq. 6.10: it stops when its speed is used up) gives on >= 90 % on 75 layers. The switch also changes deep convection: diagnosis, not a candidate yet.
**Result 23 Dec 16:16 IST: SHG-2 NOT supported** - on 77 % (75 layers) and 33 % (32 layers, worse). The cause of the 40-minute gaps is not found; I stop here instead of trying switches.

## 3. Answer (23 Dec 16:16 IST)
1. **Wind faults (a) and (b): one common cause, shown in the column** - the 4 Nov cut of the mixing at cloud base, taken over without the parts that carry momentum across it. At 550 m 3-9 % of the surface stress is left, against 25-65 %.
   It is on both layer sets, so 80, 9 and 3 km share it.
2. **Shallow convection (c): a separate cause** in the convection triggers, not the boundary-layer top and not the number of layers. In the IFS package BOMEX is taken as deep convection; in our own scheme shallow convection runs with the right flux but switches off for ~40 min.
3. **ONE treatment proposed: bl_vh 2 + sh_cmt 1**, same setting at all scales: cumulus carry the wind across cloud base in trades, shear sets the depth in storms, cloud base keeps limiting buoyant mixing (so the 4 Nov fix stays). It raises the stress at 550 m from 3-9 % to 25 %.
   **It did NOT pass all registered column limits** (stress 24.7 of 25 % on 75 layers; shallow on 67-74 of 90 %; BOMEX moisture and dry-layer depth also miss, both as in the present code). HELD for adoption; fit for the cheap GPU cause test below.
4. Not a full IFS EDMF: its two-part K-profile over water (eq. 3.46) is the closest published cure, but I could not read its pre-factors, so I did not code it. Needed: a clean copy of IFS Cy47r3 Part IV, page with eq. 3.46.
   sh_cmt works only with our own shallow scheme (sh_ifs2); with phys_ifs 2 it does nothing until (c) is repaired there.

## 4. GPU tests, ranked
1. 80 km only, 48 h, Nivar + Michaung + Fengal, bl_vh 2 + sh_cmt 1 against the present: ~12 min GPU in all (flow80.md's set-up and scoring). Met if the 925 hPa sea wind bias at 24 h falls from +1.8 to <= +0.9 m/s with the 10 m bias within 0.5 m/s.
   Same runs: trade-region 850-925 hPa humidity against the present run (4 Nov P1: day-5 q850 bias <= +0.35 g/kg needs 5 days; 48 h gives the first sign).
2. Only if met: 9 km Nivar and Mandous with the same setting AND boundaries from the new 80 km run (one combined model). Expected: better track and inflow; NOT the depth (BLV-1).
3. For ifs2 (no GPU): why its deep test accepts BOMEX. Column: NLEV=75 python3 scripts/regional/tests/t_pbl.py OUT bomex '{"phys_ifs":2,"ke_noload":1,"q_adv":1,"a_qcv":0.8}'.

Not shown: any forecast effect; BOMEX numbers partly from the commonly used set, the paper's table was garbled; the observed flux 0.02-0.03 and the stress limits are my reading of the paper's text, not digitised curves.
Code: 'flx' in the carry = prescribed surface fluxes for column tests only (absent = unchanged, checked: 0).
Sources: Siebesma et al. 2003 https://cdn.knmi.nl/system/data_center_publications/files/000/066/548/original/siebesma_04_jas_copy1.pdf ; IFS Cy47r3 Part IV https://www.ecmwf.int/sites/default/files/elibrary/2021/20198-ifs-documentation-cy47r3-part-vi-physical-processes.pdf (summary tool).
