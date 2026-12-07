"""S2-4 coastal cold-cell check (registered 7 Dec 20:45 IST).

usage: python3 s2_coast.py DATA_DIR
For each variant-C wake run and every output time with an ERA5 SST field (6-hourly case file up to its end, plus ARCO +168 h):
model min SST over native sea cells in 0-23N 77-95E must be >= ERA5 min SST over the same box at that time - 1 K.
"""
import sys, os, json, numpy as np
from datetime import datetime, timedelta
sys.path.insert(0, os.path.dirname(__file__))
from s2_wake import STORMS, field

YEAR = {'nivar': 2020, 'michaung': 2023, 'vardah': 2016, 'burevi': 2020, 'ockhi': 2017, 'fengal': 2024, 'ditwah': 2025}
BOX = (0.0, 23.0, 77.0, 95.0)


def main():
    D = sys.argv[1]
    w = np.load(os.path.join(D, 'wake_truth.npz'))
    wl, wo = w['lat'].astype(float), w['lon'].astype(float)
    WLA, WLO = np.meshgrid(wl, wo, indexing='ij')
    wbox = (WLA >= BOX[0]) & (WLA <= BOX[1]) & (WLO >= BOX[2]) & (WLO <= BOX[3])
    rows, fails = [], 0
    for n, st in STORMS.items():
        m = np.load(os.path.join(D, f'wake_s2_{n}.npz'))
        ml, mo = m['lat'].astype(float), m['lon'].astype(float)
        MO, ML = np.meshgrid(mo, ml, indexing='ij')            # (lon, lat) like sst
        mbox = (ML >= BOX[0]) & (ML <= BOX[1]) & (MO >= BOX[2]) & (MO <= BOX[3])
        c = np.load(os.path.join(D, f'{n}_{YEAR[n]}.npz'))
        times = [str(t) for t in c['times']]
        CLA, CLO = np.meshgrid(c['lat'].astype(float), c['lon'].astype(float), indexing='ij')
        cbox = (CLA >= BOX[0]) & (CLA <= BOX[1]) & (CLO >= BOX[2]) & (CLO <= BOX[3])
        t0 = datetime.strptime(st, '%Y%m%d%H')
        worst = None
        for k, h in enumerate(int(x) for x in m['hours']):
            ts = (t0 + timedelta(hours=h)).strftime('%Y%m%d%H')
            eras = []
            if ts in times:
                s = field(c, 'sst', times.index(ts)); eras.append(np.nanmin(np.where(cbox, s, np.nan)))
            if h == 168:
                s = w[n + '_s1'].astype(float); s = s - 273.15 if np.nanmean(s) > 100 else s; eras.append(np.nanmin(np.where(wbox, s, np.nan)))
            if not eras:
                continue
            emin = min(eras)                                   # ERA5 SST in deg C
            sst = m['sst'][k].astype(float)
            sea = mbox & (sst > 250)
            j = np.argmin(np.where(sea, sst, np.inf))
            mmin = sst.flat[j] - 273.15
            gap = mmin - emin                                  # negative = model colder
            if worst is None or gap < worst[0]:
                worst = (gap, h, float(mmin), float(emin), float(ML.flat[j]), float(MO.flat[j]))
            if gap < -1.0:
                fails += 1
        rows.append(dict(storm=n, worst_gap=worst[0], hour=worst[1], model_min=worst[2], era5_min=worst[3], lat=worst[4], lon=worst[5]))
        print(f"{n:9s} worst: model min {worst[2]:.2f} C vs ERA5 min {worst[3]:.2f} C at +{worst[1]} h  gap {worst[0]:+.2f} K  at {worst[4]:.1f}N {worst[5]:.1f}E")
    verdict = 'PASS' if fails == 0 else 'FAIL'
    print(f"S2-4: {fails} storm-times colder than ERA5 min - 1 K -> {verdict}")
    json.dump(dict(rows=rows, fails=fails, verdict=verdict), open(os.path.join(D, 's2_coast.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
