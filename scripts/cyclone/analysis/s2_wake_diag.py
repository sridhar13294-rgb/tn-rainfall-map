"""S2-3 under-cooling diagnostics (registered 7 Dec 19:57 IST).

usage: python3 s2_wake_diag.py DATA_DIR
T1 PLACEMENT: mean of the 50 most-cooled scorable sea points in the Bay box, model vs ERA5 (each its own 50).
T2 WIND INPUT: sum over 6-hourly times of |U10|^3 over Bay-box sea points, model vs ERA5 case file,
common hours 0..min(168, case end).
"""
import sys, os, json, numpy as np
from datetime import datetime, timedelta
sys.path.insert(0, os.path.dirname(__file__))
from s2_wake import STORMS, BOX, field, era5_change, model_change

YEAR = {'nivar': 2020, 'michaung': 2023, 'vardah': 2016, 'burevi': 2020, 'ockhi': 2017, 'fengal': 2024, 'ditwah': 2025}


def bilin(f, mo, ml, lat, lon):
    LA, LO = np.meshgrid(lat, lon % 360, indexing='ij')
    fi = np.interp(LO, mo, np.arange(len(mo))); fj = np.interp(LA, ml, np.arange(len(ml)))
    i0, j0 = np.floor(fi).astype(int), np.floor(fj).astype(int)
    i1, j1 = np.minimum(i0 + 1, len(mo) - 1), np.minimum(j0 + 1, len(ml) - 1)
    a, b = fi - i0, fj - j0
    return (1-a)*(1-b)*f[i0, j0] + a*(1-b)*f[i1, j0] + (1-a)*b*f[i0, j1] + a*b*f[i1, j1]


def main():
    D = sys.argv[1]
    out = []
    for n, st in STORMS.items():
        p = os.path.join(D, 'wake_s2_' + n + '.npz')
        if not os.path.exists(p):
            continue
        lat, lon, dE = era5_change(D, n, st)
        dM = model_change(p, lat, lon)
        LA, LO = np.meshgrid(lat, lon, indexing='ij')
        box = (LA >= BOX[0]) & (LA <= BOX[1]) & (LO >= BOX[2]) & (LO <= BOX[3])
        ok = box & np.isfinite(dE) & np.isfinite(dM)
        e50 = float(np.sort(dE[ok])[:50].mean()); m50 = float(np.sort(dM[ok])[:50].mean())
        # T2
        c = np.load(os.path.join(D, f'{n}_{YEAR[n]}.npz'))
        times = [str(t) for t in c['times']]
        t0 = datetime.strptime(st, '%Y%m%d%H')
        clat, clon = c['lat'].astype(float), c['lon'].astype(float)
        CLA, CLO = np.meshgrid(clat, clon, indexing='ij')
        cbox = (CLA >= BOX[0]) & (CLA <= BOX[1]) & (CLO >= BOX[2]) & (CLO <= BOX[3])
        m = np.load(p)
        mo, ml = m['lon'].astype(float), m['lat'].astype(float)
        sea_m = m['sst'][0] > 250
        hrs = [int(h) for h in m['hours']]
        we = wm = 0.0; nh = 0
        for k, h in enumerate(hrs):
            ts = (t0 + timedelta(hours=h)).strftime('%Y%m%d%H')
            if ts not in times:
                continue
            i = times.index(ts)
            sst = field(c, 'sst', i)
            sea_e = cbox & np.isfinite(sst)
            ue = np.hypot(field(c, 'u10', i), field(c, 'v10', i))
            um = np.where(sea_m, np.hypot(m['u10'][k].astype(float), m['v10'][k].astype(float)), np.nan)
            umi = bilin(um, mo, ml, clat, clon)
            s = sea_e & np.isfinite(umi)
            we += float((ue[s] ** 3).sum()); wm += float((umi[s] ** 3).sum()); nh = h
            if k == len(hrs) - 1 or nh >= 168:
                pass
        out.append(dict(storm=n, e50=e50, m50=m50, r50=m50 / e50, wind_ratio=wm / we, wind_hours=nh,
                        e_umax=None))
        print(f"{n:9s} T1 top-50 ERA5 {e50:.2f} model {m50:.2f} ratio {m50/e50:.2f} | T2 wind-work model/ERA5 {wm/we:.2f} (0..{nh} h)")
    E = np.mean([r['e50'] for r in out]); M = np.mean([r['m50'] for r in out])
    W = np.mean([r['wind_ratio'] for r in out])
    print(f"MEAN over {len(out)}: T1 ratio {M/E:.2f} ({'PLACEMENT main cause' if M/E >= 0.7 else 'magnitude short'}) | "
          f"T2 wind-work ratio {W:.2f} ({'wind input short' if W < 0.7 else 'wind adequate -> OCEAN branch'})")
    json.dump(out, open(os.path.join(D, 's2_wake_diag.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
