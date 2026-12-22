# deep: why the 9 km storms deepen too much after ~24 h (package started 22 Dec 22:08 IST)

## A. What the runs show (CMB-A* baseline, hric, vi1g; 6-hourly maps)  - diagnosis before any test
(filled below)

## B. Registered 22 Dec 22:10 IST, before running: TCBL column test (hypothesis H1)
H1: in the storm core the boundary-layer mixing depth is cut to the cloud base of the lowest air (option bl_lcl 1, ~100-300 m when RH is
90-97 %), so surface friction stays in the lowest ~100-300 m -> too strong, too shallow inflow -> tight, too deep storm.
Method: the model's own column code (mm2.column, CMB-A* settings, 75 regional levels, sea) used as a single-column tropical-cyclone
boundary layer with the mesoscale terms of Bryan et al. (2017, BLM; eqs 4 and 10): radius 40 km, gradient wind V, dV/dR = -0.8 V/R, V falling
linearly to 0 at 18 km, f 5e-5; T, q held fixed; 12 h; only the boundary-layer momentum tendency is used.
Cases: V 40 and 20 m/s; low-level humidity RH 95 % (core) and 80 % (outer).
Reference limits at V 40: (i) inflow angle at the lowest level 17-28 deg (Zhang & Uhlhorn 2012: 22.6 +- 2.2 at 10 m; Bryan 2017: 23);
(ii) inflow depth (radial wind falls to 10 % of its peak) 0.7-1.5 km (observed / Bryan ~1.1 km); (iii) Km at 500 m 38-101 m2/s
(Zhang et al. 2011 flight data as quoted by Gopalakrishnan et al. 2013).
H1 supported if the current code misses at least two of the three at V 40, RH 95 % and the mixing depth there is < 400 m.
Fix candidate bl_vh 1 (default 0): mixing depth = max(current depth, h_VH), h_VH = height where g/thv1 (thv(z) - thv1)(z - z1) /
[(u-u1)^2 + (v-v1)^2 + 100 u*^2] exceeds 0.25 (Vogelezang & Holtslag 1996 form, as used for hurricane K-profile schemes in the NOAA paper
repository 49013, eq. 16). Fix accepted for a GPU test if: (a) all three limits met at V 40, RH 95 %; (b) trade-wind guard: V 8 m/s
(f only, no curvature), RH 80 %, trade-wind temperature profile with a 550 m mixed layer: mixing depth changes by <= 20 %; (c) unset = bit-identical column output.

### Result 22 Dec 22:11 IST (scripts/regional/tests/t_tcbl.py)
| case | mixing depth m | inflow angle | inflow depth km | Km 500 m |
|---|---|---|---|---|
| V40 RH95, current code | 100 (cloud base 77 m) | 36.1 | 0.51 | 1.5 |
| V40 RH95, bl_vh 1 | 843 | 23.5 | 0.94 | 47 |
| reference | - | 17-28 (22.6) | 0.7-1.5 (1.1) | 38-101 |
H1 SUPPORTED: the current code misses all three limits. The 100 m is the code's hard minimum. bl_vh 1: (a) all three met; (b) trade-wind guard NOT met
(mixing depth 430 -> 602 m, +40 %, limit 20 %; Km at 500 m only 9.4 -> 10.4). -> bl_vh 1 NOT accepted as registered.
5-why (b): the shear depth is applied also where the turbulence is driven by buoyancy and cloud base is the right limit (the P1 fix of 4 Nov).
### Registered 22 Dec 22:11 IST, before running: bl_vh 2
Same shear depth, weighted by the mechanical share of the mixing velocity in the K-profile's own scale, w_s^3 = u*^3 + 7*0.1*k*w*^3 (Troen & Mahrt 1986,
already used in the code): m = u*^3 / w_s^3, w*^3 = B h_VH; depth = h_old + m (h_VH - h_old). No free number. Same limits (a), (b), (c).

### Result 22 Dec 22:12 IST: bl_vh 2 and (c)
V40 RH95: depth 717 m, angle 25.0 (met), inflow depth 0.81 km (met), Km 500 m 26 (limit 38-101, NOT met). Trade guard +2 % (met). (c) unset: identical (0) - met.
-> neither version meets every registered limit: bl_vh 1 fails only the trade-wind depth guard, bl_vh 2 fails only Km at 500 m.
Also found: our trade test column has a true mixed layer of 550 m but the code's cloud base is 430 m (the known 70-100 m low bias noted in mm2 at bl_lcl 2),
so part of bl_vh 1's +40 % is toward the true depth (information; the limit stays as registered).

## C. Registered 22 Dec 22:13 IST, before running: RJ-9 idealised storm, paired (3-D model on this CPU)
Reed & Jablonowski (2011) vortex (r4_cases.py), 9 km, 84 x 84 (756 km, doubly periodic: small, so only the PAIRED difference is used), CMB-A* settings
(dt 36 s, physics 252 s, convection 1260 s, Smagorinsky 0.25), SST 302.15 K, 48 h if time allows (min 30 h). Runs: base, bl_vh 1, bl_vh 2.
Reading at the last common time: H1's importance is CONFIRMED if bl_vh 1 is >= 5 hPa shallower than base and its composite inflow angle (1-3 RMW)
is closer to 22.6 deg; NOT confirmed if < 5 hPa. One start only, so no significance claim.
