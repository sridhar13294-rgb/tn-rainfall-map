# IFS convection v2 (phys_ifs 2) for the 9 km model — package ifs2

Source for every equation: ECMWF, IFS Documentation Cy50r1 Part IV, chapter 6 (pages 97-113; the PDF Sridhar uploaded, also
https://www.ecmwf.int/sites/default/files/elibrary/062026/81734-ifs-documentation-cy50r1-part-4-physical-processes.pdf); saturation: ch. 7, Buck (1981) constants.

## 1. REGISTERED 22 Dec 22:12 IST — local tests for v2, written BEFORE any v2 run
State: Michaung +48 h (lb_michaung index 144), CMB-A settings, 6 physics calls (conv_every 5), harness = SA-V (t_sav.py) copy. No dynamics.
- T1 bit-identity: with phys_ifs unset and with phys_ifs 1 (+ q_adv 1, a_qcv 0.8), every tendency and carry field after 6 calls is identical (max |diff| 0) between the old and new code (48-row block through the storm).
- T2 budgets (SA-V limits, calls 2-6, worst call): water mean <= 1e-6, p99 <= 1e-5 kg m-2 s-1; energy mean <= 2, p99 <= 20 W m-2, with fusion heat and convective friction heat counted; column KE tendency p99.9 <= 0.5 W m-2.
- T3 sanity: finite; max rain <= 200 mm/h; storm-core columns (150 km) heated above 300 hPa >= CMB-A's share.
- T4 fusion identity: convective fusion heat = Lf x (snow reaching the ground), per column |diff| <= 1 W m-2 (p99.9). This is stricter than SA-V, which took the scheme's own fusion number as given. v1 is measured with the same test (information).
- T5 momentum: |sum m du| <= 1e-3 of sum m |du| over convecting columns; friction heat >= 0.
- T6 bookkeeping: no dynamics between calls -> |q_adv| <= 1e-9 kg/kg/s, |T_adv| <= 1e-6 K/s.
- T7 response to the new input: imposed uniform advective moistening +2e-8 kg/kg/s below 850 hPa raises the deep cloud-base mass flux in >= 95 % of deep columns with column saturation <= 0.94, and leaves the QCV term exactly 0 above 0.94.
All met -> v2 recommended for a GPU test. Any failure -> held, 5-why here.
- Amendment 22:13 (before any run): the 9 km coupler also applies the cloud scheme's net condensation (r4phys.physics: dT + Lv/cp cnet, dq - cnet); the SA-V harness does not, so T6 is run with the harness changed to do the same (all variants). Limits unchanged.

## 2. Line-by-line review of v1 (ifs_phys.py) against Cy50r1 ch. 6
"Size" is measured in section 4 (put the v1 form back into v2, one at a time). OK = same as the document.

| # | Part (eq.) | v1 code | Document | Verdict / v2 |
|---|---|---|---|---|
| 1 | Trigger, shallow parcel (6.18-6.20) | eps 0.8/z + 3e-4, dT, dq, w*, depth < 200 hPa | same | OK |
| 2 | Trigger, deep parcel w (6.4) | w reset to 1 m/s at cloud base: inhibition below the cloud ignored | w = 1 m/s at the DEPARTURE level, then (6.10) | DEFECT -> v2-d |
| 3 | Trigger, moisture advection (6.21) | coded; input wrong at 9 km, see 4a | +min(3e-4, dq/dt adv x 600 s) below 700 hPa | v2-c |
| 4 | Trigger, departure levels, 50-hPa mean in the lowest 60 hPa, 50 % rain-out, 200 hPa depth | same | same | OK |
| 4a | Input q_adv (coupling) | total change - tnd[q]; the 9 km coupler ALSO removes the cloud scheme's net condensation (cnet) - counted as "advection" | dynamics tendency only | DEFECT (only if q_adv is on, i.e. the planned "v1 + q_adv" job; tn-ifs-* v1 jobs do not use it) -> fixed for v2. The 21 Dec IFS-Q check could not see it: its harness does not apply cnet |
| 4b | q_adv time window | last 252-s step only | the scheme's own time step | v2: mean over the held-convection interval |
| 5 | Entrainment (6.7), deep/shallow factor 1/2, buoyant only, (qsat/qsat_b)^3 | same | same | OK |
| 6 | Turbulent + organised detrainment (6.8, 6.9, 6.12) | same | same | OK |
| 7 | Saturation (6.43 text, ch. 7) | water only, everywhere | mixed ice/water by alpha | DEVIATION: RH too low above ~6 km, so too much entrainment/detrainment, too little condensate -> v2-e |
| 8 | Freezing (6.43) | only NEW condensate freezes; cloud carried up past 0 C is later counted as snow/ice without having released its fusion heat | all updraught condensate has ice share 1 - alpha | DEFECT: false column cooling = Lf x that water -> v2-e |
| 9 | Kinetic energy (6.10), 1.949, f(1+gamma)=3 | same; implicit in the upper level, not centred (6.66) | centred | small numerical difference, kept |
| 10 | Cloud top: also dT/dz <= -3e-3 test | missing | present | kept (stated) |
| 11 | PCAPE (6.22) | buoyancy WITH condensate load, then minus l_up again | load once | DEFECT: closure starved -> v2-a |
| 12 | Closure denominator (6.23-6.24) | updraught flux only | updraught + downdraught | DEVIATION -> v2-b |
| 13 | tau (6.26-6.27) | tau_c (1 + 1.6 dx/125 km) = 1.115 tau_c at 9 km, 720-10800 s | same; other branch below 8 km | OK at 9 km; the < 8 km branch added in v2 (needed at 3 km) |
| 14 | QCV (6.29-6.32) | QCV added, PCAPE not corrected, no dT/dt adv | PCAPE' = 0.2 PCAPE + 0.8 PCAPE'' | DEVIATION -> v2-c. With held convection the 9 km state already lacks the interval's advection, handled by adv_in_state |
| 15 | PCAPE_bl (6.33-6.34) | diffusion + radiation; lowest-level wind | + advection; mean sub-cloud wind | DEVIATION -> v2-c |
| 16 | Shallow closure (6.35-6.37) | diffusion + radiation | + advection | DEVIATION -> v2-c |
| 17 | Mid-level convection (6.4.3, 6.38) | absent | present | MISSING, still (column call has no omega at 9 km) |
| 18 | Downdraught start (6.3.2) | only at the moist-static-energy minimum itself; never searched lower | highest level below it where the mixture sinks | DEFECT: most deep columns had no downdraught -> v2-g |
| 19 | Downdraught M = -0.3 Mb, 2e-4, linear to 0 over 60 hPa | same | same | OK; Nordeng organised entrainment (6.16) MISSING; "evaporation <= half the rain" is ours, not in the document |
| 20 | Downdraught evaporation | water added even where the falling rain could not supply it | conserving | DEFECT, small (water residual up to 7e-6 kg m-2 s-1) -> v2 |
| 21 | Autoconversion (6.44-6.46) | same; deep factor 1.0 | 1.11 only with the hand-over to the cloud scheme | OK (no hand-over here) |
| 22 | Rain carried and its weight in the updraught (6.47-6.48, 6.65) | rain leaves at once (docs/ifs_package.md wrongly says "same") | fallout V = 21.18 r^0.2 | MISSING, small |
| 23 | Kessler evaporation below base (6.49-6.52) | same | same (Cy50r1 switches it off for deep because of the hand-over) | OK |
| 24 | Melting (6.53-6.55) | all snow melts in the first layer above 0 C | relaxation of wet-bulb excess, 11800 s | DEVIATION: cooling spike in one layer -> v2-f |
| 25 | Rain below 0 C freezes | absent | present | v2-f |
| 26 | Detrained condensate (6.56) | evaporates in place | feeds the prognostic cloud | MISSING, still. Same as the current 9 km scheme (cld_det off). Next largest item: needs cld_det + an ice sink (cld_sed / cld_iaut), its own test |
| 27 | Momentum (6.57-6.58) | mm2 Gregory-Kershaw Cu 0.7, updraught only, explicit, always from the lowest level | lambda = 0, up + down, implicit, CFL 1, u_pert | DEVIATION -> v2-h |
| 28 | Friction heat (6.59-6.60) | absent (docs/ifs_package.md says added) | present | v2-h |
| 29 | Half-level values (6.63) | upwind | along the moist adiabat | DEVIATION, numerical, kept |
| 30 | Stability of s (6.67), sub-cloud m = 1/2 reset (6.5) | absent | present | kept (stated) |
| 31 | CFL 3, 2 kg m-2 s-1 (6.70) | same | same | OK |

The document's equations are used; the Fortran source was not consulted (GitHub access to other repositories is closed to this session),
so where the text is ambiguous (22: load in 6.10 or not; 27: where u_pert acts) v2 states its choice in the code.

- REGISTERED 23 Dec 03:42 T7b (T7 failed, section 3; its check design mixed the QCV term with the plume's own response). On inputs NOT used so far for this question (Michaung +48 h GLOBAL columns on 75 layers with simple surface fluxes, _tmp/synth.py): (i) QCV > 0 in 100 % of deep columns with saturation <= 0.94, exactly 0 above; (ii) where the updraught profile is unchanged (closure denominator equal to 1e-6), the mass flux is non-zero and below its limit, it rises in >= 95 %. T7 itself stays NOT met.

## 3. Test results, first v2 code (before the cloud-top fix v2-i; final code: section 5)
Block tests: 24 x 188 columns through the storm, real inputs of the 5th physics call (_tmp/grab_run.py), production single precision.
- T1 bit-identity MET: CMB-A 36 fields and v1 + q_adv 41 fields, max |diff| 0. ifs_phys.py itself is untouched.
- T4 fusion identity: v2 MET (p99.9 0.0003 W m-2). v1 (information) FAILS it: false cooling of the column, 31 W m-2 mean over deep columns, up to 242 W m-2. SA-V's "V2 met" (21 Dec) for v1 did not show this because it took the scheme's own fusion number as given: that pass was circular.
- T5 momentum MET (ratio 5e-5 at most; friction heat 0-21 W m-2). In 77 % of active columns the momentum flux is cut by the CFL-1 limit because the held-convection step is 1260 s: friction by cumulus is then weaker than in the IFS (450 s step).
- T7 NOT met: mass flux up in 81 % (limit 95 %). 5-why: (1) 177 of 936 columns did not rise; (2) 74 have zero mass flux in both runs and 10 sit at the mass-flux limit, so they cannot rise; (3) in the other 93 the moister air changes the plume itself (higher RH, less mixing, the closure denominator up 17 %), so less base flux is needed; (4) the QCV term itself is positive in 100 % and exactly 0 above 0.94 saturation; (5) root: my limit asked for the net response, not for the term. T7b (registered before its run, other inputs): MET, 100 % and 99.0 % (n 203).

## 4. Size of each deviation, before v2-i (v1 form put back into v2, one at a time; same block; block means)
| v1 form put back | deep columns | base mass flux | rain mm/day | remark |
|---|---|---|---|---|
| none (= v2, no advection) | 3295 | 0.125 | 95 | v1 as a whole: 3754 columns, 0.046, 23 mm/day |
| load counted twice in PCAPE | 3295 | 0.061 | 44 | median PCAPE 255 (v2) vs 40 Pa (v1): by far the largest |
| water-only saturation | 3293 | 0.112 | 86 | heating above 300 hPa 318 vs 363 W m-2 |
| deep parcel w reset at base | 3755 | 0.182 | 97 | triggers 14 % more columns |
| updraught-only closure | 3295 | 0.120 | 93 | |
| melt at once | 3295 | 0.125 | 95 | moves 165 W m-2 of cooling from 300-600 to 600-850 hPa |
| downdraught only from the minimum | 3295 | 0.124 | 97 | downdraughts in 42 % (v1) vs 85 % (v2) of deep columns |
| no friction heat | 3295 | 0.125 | 95 | about 5 W m-2 |
Still missing: rain load in the updraught about 0.1 g/kg (p90 0.2; buoyancy equivalent 0.03-0.06 K, small); half-level humidity (6.63) about 450 J/kg in
the Lv q flux, none in moist static energy; mid-level convection: at most 27 % of the block's columns (needs ascent, not checked);
detrained condensate to the cloud scheme: not sized.

### Finding 23 Dec 10:07 after the full-grid run (T2, T3, T6 met there): cloud tops overshoot into the stratosphere
Storm column: updraught reaches 83 hPa and dumps all its remaining mass flux in that one layer: -669 K/day (cooling -10 K in one 1260-s step), +300 K/day at 140 hPa.
v1 has the same top. Cause: review item 10, which I had wrongly rated harmless: the document also ends the updraught where the environment's lapse
rate is weaker than 3 K/km (6.3.1, "tropospheric stability"). Fix v2-i: deep updraught stops above 300 hPa where dT/dz > -3e-3 K/m (the 300 hPa bound is
my reading of "tropospheric", so that low-level inversions do not cut the cloud).
REGISTERED T8, before the fixed code is run: no deep column with convective cooling stronger than -200 K/day above 300 hPa (block inputs); T1-T6 are repeated on the fixed code, same limits.
Information: strongest heating/cooling v1 vs v2.

## 5. FINAL CODE (v2 with a-i): results
| Test | Result |
|---|---|
| T1 bit-identity (unset; v1 + q_adv) | MET, 0 difference (done before v2-i, which touches ifs_phys2.py only) |
| T2 budgets, full grid, 6 calls | MET: water 2.4e-7 / 7.0e-6; energy 0.044 / 0.109 W m-2; KE -0.036 W m-2 |
| T3 sanity | MET: finite, max rain 13.1 mm/h, core columns heated above 300 hPa 100 % (CMB-A 100 %) |
| T4 fusion identity | MET: p99.9 0.0003 W m-2 (v1: 31 mean, up to 242) |
| T5 momentum | MET: 8.5e-5; friction heat >= 0 |
| T6 bookkeeping with the cloud's net condensation | MET: 3.8e-12 kg/kg/s, 6.1e-8 K/s |
| T7 net response >= 95 % | NOT met: 81 % first code, 54 % final code (38 % of the columns sit at the mass-flux limit; 83 % among the others) |
| T7b the QCV term itself | MET: 100 % / 99.4 % (n 168) |
| T8 no cooling < -200 K/day aloft | NOT met: 4 of 3020 columns (v1: 774 of 2324). All 4 are on one edge row where the lapse rate is -3.0 to -3.1 K/km, exactly at the document's limit |
Two registered limits are not met, so v2 is HELD by its own rule; the GPU test needs the main session's decision. Both causes are explained above and neither is a budget error.
The carry keeps its structure and types (needed by the GPU loop); r5_run itself has not been run with v2.

Same +48 h state, one convection call, full grid:
| | CMB-A | IFS v1 | v2 |
|---|---|---|---|
| deep columns (of 38,728) | 7,851 | 6,216 | 13,792 |
| convective heating, column mean W m-2 | 193 | 170 | 1,171 |
| mean rain mm/day (that call) | 8.9 | 8.3 | 42 |
| heating peak at 250-650 hPa, share of deep columns | 57 % | 6 % | 25 % |
**Warning: v2 heats 6 times more than CMB-A here.** The state was made by another convection scheme and is far from v2's balance, and nothing adjusts in
this test, so the size in a real run is unknown; it can also deepen storms further. The heating maximum sits at the cloud top (about 150 hPa, median
212 K/day) in most columns, in v1 as well; SA-V's V4 asks for >= 80 % at 250-650 hPa, which none of the three schemes meets in this state.
With v2-i put in, the double load in PCAPE matters less (rain 106 vs 130 mm/day in the block): part of its earlier size was the overshoot.

## 6. Consequence for tn-ifs-* (v1) results
v1 has a false column cooling, a starved closure, overshooting tops and too few downdraughts. Its storm scores judge that code, not the IFS scheme.

## 7. Not shown
Any forecast effect. T7/T8 aside: mid-level convection, detrained condensate to the cloud scheme, rain load, organised downdraught entrainment, half-level (6.63) values are still missing.

## 8. Recommended GPU tests (jobs ready in docs/agents/ifs2_jobs.json; account to be set)
1. tn-ifs2-nivar and tn-ifs2-fengal first (the two worst over-deepeners; about 1-1.4 h each): stop if a run is not finite or 48/72 h MSLP bias is deeper than CMB-A*'s.
2. The other three storms, then the CMB-1 rules (1)-(4) against CMB-A*.
3. Later, separate: detrained condensate into the prognostic cloud (cld_det + an ice sink).
Change against the tn-ifs-* command: config cand2_d10_sshr_cmb1_ifs2.json and output ifs2_<storm>.json, nothing else. Memory: +6 arrays of 75 x 206 x 188 (about 70 MB) compared with v1.
