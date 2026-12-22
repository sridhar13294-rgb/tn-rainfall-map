# Why the 80 km run dries Gaja's core between 12 and 24 h

## Registered before computation (23 Dec 03:56 IST)
Known from rain3.md: T170 minus ERA5 at 24 h: column water -7.9 kg/m2, west-half 700 hPa humidity 43 / 81 %, 500 hPa swirl 1.9 / 4.0 m/s; start (0 h) equal within 1 kg/m2 and 0.6 m/s.
**G5 moisture budget** (T170, 20-min data, 300 km circle moving with the storm, 5 storms, 0-48 h): d(column water)/dt = horizontal flux through the moving edge (storm-relative, by level) + evaporation - rain.
Evaporation is a bulk estimate, the rest is measured; residual must be <= 20 % of the rain, else terms are indicative only.
Split of the edge flux: mean inflow (convergence) and eddy part (dry air in on one side, moist out on the other), by layer (ground-850, 850-600, 600-300 hPa).
Reading: "dry-air import" if the eddy part explains >= half of the 12-24 h loss; "rained out" if rain exceeds convergence + evaporation by >= half of the loss; "convergence collapse" if the mean inflow drops by >= half of what it was at 0-12 h.
**G6 winds or moisture?** Same edge flux at 12 and 24 h with (a) run winds + run humidity, (b) ERA5 winds + run humidity, (c) run winds + ERA5 humidity, (d) both ERA5 (925-300 hPa levels only, same circle about each own centre).
The factor whose swap removes most of the run-minus-ERA5 difference is the leading one.
**G7 where is the mid-level vortex lost?** Mean tangential wind 100-300 km at 850/700/500/400 hPa about each field's own centre, along the chain ERA5 0.25 deg -> library 1.5 deg/13 levels -> T170 grid -> after relocation -> save 0 -> 1, 3, 6, 12, 24 h.
A step "weakens" it if it takes >= 15 % off the 500 hPa value. If the library or the relocation does, a better 80 km start is proposed and coded (default off, own name); if the loss comes after hour 0, a better start is NOT the cure and I say so.
**G8 start vs drift:** the ERA5 1 deg fields at 12 h (truth) give the target swirl.

## Registered 23 Dec 04:19 IST, before the code: option ana_hr (default off) - the 80 km start from ERA5 0.25 deg / 37 levels inside the storm box
Reason (G7, measured): from ERA5 0.25 deg to our hour 0 the 500 hPa swirl falls 13 / 21 / 13 / 4 / 26 % (Nivar, Michaung, Mandous, Fengal, Gaja). Package bc owns the relocation centre (reloc_vo 3); ana_hr only changes the ANALYSIS fed to it, so both combine.
Method: the 37-level pack (hric_fields.npz, 65-100E, 0-28N) averaged 3 x 3 (0.75 deg, the T170 cell) replaces T, q, u, v and sea-level pressure before the relocation, weight 1 inside, falling to 0 over the outer 4 deg of the box; outside the box the library is only re-interpolated to the finer level list.
Local checks, 5 starts, on the T170 grid before relocation: (a) unset: bit-identical fields; (b) outside the box identical to the library at the library's own levels (1e-6); (c) 850 and 500 hPa swirl (100-300 km) >= 95 % of the same ERA5 0.25 deg field averaged to 0.75 deg
and, for 500 hPa, not below today's start in any storm; (d) sea-level pressure step in the 4-deg blending zone: RMS(new - library) <= 1 hPa; (e) finite, q >= 0; (f) after relocation with reloc_vo as now: finite. Then one full Model.init (real spectral start) under the machine lock: swirl at 850/500 hPa kept >= 90 % of (c)'s.
A better swirl at hour 0 is NOT expected to cure Gaja by itself: the later loss (3.7 → 3.4 by 24 h while ERA5 holds 5.0) and the misplacement are separate.
