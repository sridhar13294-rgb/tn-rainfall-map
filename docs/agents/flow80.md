# Package flow80 (verify, job 4): the 80 km flow around the storms against ERA5, and review of IFS convection v2

## Registered before running (23 Dec 09:51 IST)
**Part 1 (information, no pass limit).** For the five driving runs (T170, starts as used at 9 km), 0-120 h, every 12 h, at the BEST-TRACK position (same place for model and ERA5, so storm position errors do not enter through the sampling): (a) wind by level 925-200 hPa in the ring 2-6 deg and the disk 0-5 deg of data/cyclone/steering_era5.json (same definition computed from the model); (b) 500 hPa height and ridge latitude, box 70-96E, where ERA5 maps are on disk. Growth: bias at 0-12, 24-48, 60-96, 108-120 h, per level, mean and 95 % t interval over storms. Reading: bias at 0-12 h = start data; growth in the first 48 h = physics or missing scales; bias in the ring but not the disk = environment, disk only = the storm itself.
**Part 2, review of phys_ifs 2 (ifs_phys2.py at a1f62fcae), limits set before running.** Inputs: the package's real block and synthetic columns, then broken on purpose.
- C-1 closure: my own computation of PCAPE, QCV, denominator, tau and mass flux from the document (6.22-6.32) against v2 on the same updraught: median ratio within 2 %, 99 % of deep columns within 5 %.
- C-2 budgets in single precision, all attack sets: water |sum dq m + rain| p99.9 <= 1e-5 kg/m2/s; energy |cp dT + Lv dq - (fusion + friction)| p99.9 <= 5 W/m2; fusion = Lf x snow at the ground p99.9 <= 1 W/m2; momentum |sum m du| <= 1e-3 sum m |du|.
- C-3 after one held interval (1260 s): no NaN, humidity >= -1e-6 kg/kg everywhere, |dT| <= 10 K, wind change <= 10 m/s.
- C-4 stability: scheme alone applied 20 times to the same column with fixed boundary forcing: level-to-level noise of moist static energy in the lowest 100 hPa must not grow by more than a factor 2 over its start.
Attack sets: real block; synthetic; +4 K and saturated below 850 hPa; saturated storm column; very dry; 1 K / 1 g/kg level noise; high ground (pressure x 0.75); strong advection input (x 10); zero wind; 3 km spacing.
Fit for a 5-storm GPU test if C-1..C-4 are met, or if what fails is shown to be harmless on the real block.
