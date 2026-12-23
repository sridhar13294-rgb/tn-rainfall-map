# Why the 80 km model loses the storm inflow in the first 3-12 h

## Read before registering (facts from code and config, no run)
- Digital filter: OFF in the storm configuration (dfi_off 1; Model.dfi returns the state unchanged) and save 0 has the full inflow → it cannot be the cause. Ruled out by code.
- Horizontal damping: 4th-order (order 2 in n(n+1)), e-folding 3.6 h at wavenumber 170 → at wavenumber 80 (wavelength 500 km) about 73 h, at 40 about 1100 h. Ruled out by arithmetic for a 300-km inflow in 3-12 h; tested once in the forward runs anyway.
- Time step 20 min, semi-Lagrangian, off-centring 0.05; physics called once per step (compose_equations).
- Convection: own mass-flux scheme with fixed closure time tau_deep 2400 s; cloud scheme starts with zero cloud water.

## FMEA (my scores before any test)
| # | Candidate | Why it could kill the inflow | S O D RPN |
|---|---|---|---|
| H1 | Convective heating too weak or too low in the first hours | in the tropics ascent lives only on heating (weak temperature gradients): without it the layer cools, and gravity waves remove the divergence within 300 km / 50 m/s = 1.7 h | 9 8 6 432 |
| H2 | Heating profile (too low/shallow top) of the present scheme against full IFS convection | same, by height; new 9 km evidence on Nivar | 9 6 7 378 |
| H3 | Boundary-layer friction / shallow mixing | friction drives part of the inflow; too shallow layer loses the inflow above 925 hPa | 7 6 6 252 |
| H4 | Start imbalance from relocation / vertical interpolation (levels, terrain) | unbalanced mass and wind adjust by gravity waves in the first hours | 6 5 5 150 |
| H5 | Condensate spin-up: first condensation fills cloud water | delays rain, not heating | 3 7 4 84 |
| H6 | Time step / off-centring damping of divergent modes | 5 3 5 75 |
| H7 | Horizontal damping | 5 1 3 15 |
| H8 | Digital filter | 5 1 1 5 |

## Registered 23 Dec 09:33 IST, before computation
**A. Stored T170 data (20 min), 5 storms, 300 km circle, 0-12 h.** Ascent at 500 hPa from the mass inflow below 500 hPa; layer-mean temperature change 600-300 hPa; adiabatic cooling by that ascent; heating the run really had (Q = temperature change + cooling - inflow of heat through the edge).
H1 supported if in Nivar, Michaung and Mandous the run's Q over 0-3 h is <= 70 % of what the hour-0 ascent needs AND the ascent falls while the upper layer cools. Not supported if Q >= 90 %.
Control: 30 random sea circles away from storms: is it a storm fault or everywhere?
**B. Semi-prognostic test (physics only, dynamics frozen): current scheme and full IFS convection on the SAME stored T170 states** (hour 0 and 3-hourly to 24 h). Reported: heating profile averaged over 300 km, column heating, share above 500 hPa.
H2 supported if at hour 0-6 IFS gives >= 1.3 x the current scheme's column heating, or >= 1.3 x its heating above 500 hPa, in at least 2 of the 3 storms.
**C. Forward runs on this machine (coarser grid if needed, 12 h, Mandous; then Nivar):** base; IFS convection; no surface stress in the storm region is not physical, so H3 by bl_vh 1; H6 by 10 min step; H7 by diff_x 10; H4 by storm=None (no relocation).
Measure: mean radial mass inflow through 300 km, ground-500 hPa, at 6-12 h relative to hour 0, and rain. A candidate "restores" the inflow if it closes >= 40 % of the drop of the base run. The base must first show the drop on the coarser grid (<= 75 % of hour 0), otherwise that grid is no use.
