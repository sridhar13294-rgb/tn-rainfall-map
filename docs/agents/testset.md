# Package testset (verify, job 2): larger test set X1 and score SC-3

## Registered before any check or score (22 Dec 22:34 IST)
**Selection rule X1 (no model result of these storms was looked at; no hand picking: every storm that passes is taken).** From the 84-start library list (data/cyclone/lib_list.json): (a) at the library's own start and at least 7 of the 9 best-track points 24-72 h later the centre is >= 0.8 deg inside the 9 km box (5.8-19.3N, 75.9-91.1E); (b) 9 best-track points exist from 24 to 72 h; (c) the storm has a name that is unique in both the library and the best-track file (the run scripts find storms by name); (d) start present in libm_cycL2 and in sst_hr_storms84, and as an exact time in the best track; (e) not one of the five storms already used for development. Expected 13 storms, 2008-2025.
**Reserve X2:** storms passing (a), (b), (d) but without a unique name; they need a selection by storm id (option R5_SID, below).
**Use:** candidate vs CMB-A*, paired per storm, both scores (registered R5b definitions and SC-3). Adoption on track needs the paired t interval, not only the sign.
**Coverage check, met if:** every start is 'ok' in libm_cycL2_log.txt, has an SST entry without error, the global start resolves to the library time in code, and hours = 72 is a multiple of the save and map steps.
**SC-3 code check, met if:** sc3_score.py reproduces every stored final_sc2.json (registered definitions) within: track, pressure, wind 0.1; landfall 1 km; corr 0.01; hit 0.
**TRKREC stub, met if:** (i) unset: record keys and values identical to the code without the option; (ii) set: with a synthetic storm moving 8 m/s plus a deeper second low 400 km away the record stays within 1 cell of the storm for 72 h; (iii) no exception when the storm leaves the domain or the start is outside; (iv) the model state is not touched.

## Results (22 Dec 23:02 IST)

**Correction of my verify.md:** I wrote that 30 library storms are usable at their own start. Measured from the library start time (not the first best-track point) it is 27, i.e. 25 new ones: 12 named (X1), 13 unnamed (X2).

### X1: 12 storms, all that pass the rule
| Storm | start (UTC) | class | landfall, hours after start |
|---|---|---|---|
| Khai-Muk | 2008-11-12 00 | CS | Andhra, 94 |
| Ward | 2009-12-10 12 | CS | Sri Lanka, 93 |
| Thane | 2011-12-25 12 | VSCS | Tamil Nadu, 109 |
| Nilam | 2012-10-27 12 | CS | Tamil Nadu, 94 |
| Helen | 2013-11-18 00 | SCS | Andhra, 110 |
| Madi | 2013-12-05 06 | VSCS | library: none; best track reaches TN coast as it dies, 178 |
| Titli | 2018-10-08 00 | VSCS | Andhra/Odisha, 71 |
| Phethai | 2018-12-13 00 | SCS | Andhra, 111 |
| Burevi | 2020-11-29 18 | CS | Sri Lanka, 74 |
| Hamoon | 2023-10-21 06 | VSCS | Bangladesh, outside the box |
| Montha | 2025-10-25 00 | SCS | Andhra, 92 |
| Ditwah | 2025-11-26 18 | CS | Sri Lanka, 17 |
I expected 13; Nisha fails (b) (best track ends before 72 h). Weak spots of the set: only 2 clean Tamil Nadu landfalls; X2 adds 2 more (Nov 2000 ESCS, Nov 2012). Ditwah (5.9N), Ward and Phethai (6.5N) start 100-170 km from the south edge, so moving the storm (VI-2) works with a cut disc there.

### Coverage: met (25/25, X1 and X2)
Checked against the real files: start time present and finite in libm_cycL2_fields.npz, SST key present in sst_hr_storms84.npz, exact best-track time and pressures present. The real selection line of r5_ls.py returns the right storm 25/25. All 48 commands are identical to the finished tn-vi1-nivar command apart from storm, hours, candidate and R5_TRKREC. Pre-launch check exit 0 (one per candidate). NOT run end to end: this machine cannot run the 9 km model.

### 72 h is too short for the landfall gate - use 120 h
Inside 72 h only Titli and Ditwah make landfall; inside 120 h it is 10 of 12. data/cyclone/testset_x1.json holds both lists: queue_72h and queue_120h (24 jobs each: tn-x1-cmba-<storm>, tn-x1-vi2-<storm>; no account set). Same slugs in both - queue ONE list.
| | one job | 24 jobs | each further candidate |
|---|---|---|---|
| 72 h | 0.52 h | 12.4 h | 6.2 h |
| 120 h | 0.78 h | 18.6 h | 9.3 h |
From 12 finished job logs: regional 1428 s (72 h) / 2257 s (120 h), global 390 s (120 h), other 144 s; the 72 h global time (294 s) is extrapolated.

### Reusing the global part: saves little, design only
The collector already uploads each job's lb_<storm>.npz to release model-maps, but job inputs come from era5-cases, and the file is overwritten by any later job of the same storm. Design: a workflow step copies model-maps/lb_<storm>.npz to era5-cases/lbx1_<storm>.npz once per storm after the first candidate; later jobs list it as input and skip the r5_ls part. Saving: 1.3 h of 18.6 for two candidates, 1.3 h of 9.3 (14 %) per further candidate. Worth it from the third candidate on. It is valid only while the global configuration lib84_cand2_sshr and hours stay the same.

### Rain files
scripts/regional/imd_pack.py packs all storms in the data/cases layout (tested with a stand-in for imdlib: same grid, missing values, year limits, existing files kept; the real download is not tested - this network blocks it). Workflow text: docs/agents/testset_imd_workflow.txt. Ditwah's file exists and is kept. Without rain files sc3_score.py still scores everything else.

### SC-3 score: met
scripts/regional/sc3_score.py reproduces all 11 stored score files exactly (corr within 1e-8). A first version missed the 0.01 corr limit twice (0.011 and 0.019: my interpolation keeps coastal cells the registered one drops); the registered branch now uses the registered interpolation, limit unchanged. Usage: sc3_score.py OUT.json CANDDIR:PREFIX BASEDIR:PREFIX LBDIR... --land land_ref_era5.npz

### Past decisions read with SC-3 (rule 10 as registered: worse by up to 2 SE = tolerated)
| Test (vs) | was | with SC-3 | reads differently? |
|---|---|---|---|
| SA-1b terrain (TRG-3c) | adopted | all within tolerance (track +4, landfall +1 km) | no |
| SA-4b cap (TRG-3c) | adopted | track 203 vs 230, but Fengal gains a landfall on Sri Lanka (634 km off) | **YES: would be HELD** |
| SA-D1 soil rain (TRG-3c) | adopted | within tolerance; landfall 156 vs 176 | no |
| SA-7 drag (TRG-3c) | adopted | landfall 162 vs 176, beyond 2 SE; rest same or better | no |
| SA-5b cloud transport (TRG-3c) | held: false/lost landfall | no false or lost landfall, but track 243 vs 230 (+13, 2 SE 12) | held stays, **other reason** |
| SA-2c tau_ifs (SA-4b) | held: Fengal false, Gaja lost | SA-4b already has the Fengal one, Gaja lands in both; track +6 within tolerance, landfall 260 vs 277 | **YES: would pass** |
| CMB-A (TRG-3c) | held: Fengal false | same Fengal false landfall; track 203 vs 230 | no |
| VI-1 (CMB-A*) | held | early track 118 vs 100 km (must fall); no lost or false landfall; 1 h check not measurable for Nivar | held stays, **other reason** |
CMB-A* contains SA-4b, so the Fengal landfall of CMB-A comes with it. Over all 8 tests only two SC-3 differences have a 95 % t interval that excludes zero, both at p = 0.05: SA-7 landfall (3 storms: 2 SE 6 km, interval -27 to -1 km) and SA-4b 72 h pressure (7.0 vs 8.8 hPa). With ~13 comparisons in each of 8 tests about five such hits are expected by chance. These old tests also started three storms outside or at the edge of the box: early-track numbers rest on 3 storms, and all variants there are worse than the global model (203-243 vs 146 km). I would not reopen any of them on this evidence; re-test on X1.
HR-IC and HR-IC+VI-1 have one storm (Nivar): no comparison possible.

### R5_TRKREC: met, safe to switch on
scripts/regional/tests/t_trkrec.py runs the real lines of r5_run.py: unset = identical record; set = other values unchanged, pressure array untouched; storm followed within 6.2 km (< 1 cell) for the 49 h it is inside the box, with a deeper low 400 km away that the domain minimum follows instead; no exception on leaving the box, on a start outside, or on missing values. Limits: 72 h was registered, the synthetic storm leaves the box after 49 h; a deeper low within 160 km would still capture it; a start outside the box is never picked up later (all current starts are inside).
R5_SID (r5_ls.py, r5_run.py): start a storm by best-track id, needed for X2; default unchanged; selection tested, not run.

### Recommended
1. Rain workflow now (no GPU). 2. After the VI-2 result on the 5 storms: queue_120h, 18.6 GPU h, only if VI-2 is the live candidate - swap the candidate otherwise. 3. With 17 storms the detectable track change falls from ~120-200 km to roughly 50-90 km (SD 71-120 km): still too coarse for single physics fixes; use X1 for combined candidates.
