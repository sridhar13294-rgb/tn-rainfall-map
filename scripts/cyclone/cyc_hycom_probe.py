"""6 Dec (Stage 2, S2-1): can a daily ocean ANALYSIS for past dates be fetched without an account? Tries HYCOM GOFS 3.1 (expt_93.0,
2018-12 .. 2024-09) and GOFS 3.0/3.1 reanalysis/analysis for older dates through the HYCOM NCSS server, Bay of Bengal box, 0-325 m,
for the start times of Nivar (2020-11-22 06Z), Michaung (2023-12-01 00Z), Gaja (2018-11-10 06Z), Vardah (2016-12-06 06Z).
GitHub 'ocean probe' -> data/cyclone/wx/hycom_probe.json (what worked, sizes, the 0-50 m mean T and mixed-layer depth vs WOA)."""
import json, os, time, urllib.request, io
import numpy as np, xarray as xr
CASES = [('Nivar', '2020-11-22T06:00:00Z'), ('Michaung', '2023-12-01T00:00:00Z'), ('Gaja', '2018-11-10T06:00:00Z'), ('Vardah', '2016-12-06T06:00:00Z')]
SRC = [('GLBy0.08/expt_93.0', 'GOFS 3.1 analysis 2018-12..2024-09'), ('GLBv0.08/expt_93.0', 'GOFS 3.1 analysis 2018-01..2020-02'),
       ('GLBv0.08/expt_92.9', 'GOFS 3.1 analysis 2017-06..2018-01'), ('GLBv0.08/expt_57.7', 'GOFS 3.0 analysis'), ('GLBv0.08/expt_57.2', 'GOFS 3.0 analysis 2016'), ('GLBv0.08/expt_56.3', 'GOFS 3.0 analysis'),
       ('GLBv0.08/expt_53.X/data/2015', 'GOFS 3.1 reanalysis 2015')]
out = {}
for name, t in CASES:
    res = []
    for ex, lab in SRC:
        u = (f'https://ncss.hycom.org/thredds/ncss/{ex}?var=water_temp&var=salinity&north=22&west=78&east=96&south=5&disableProjSubset=on'
             f'&horizStride=2&time={t}&vertCoord=&accept=netcdf')
        t0 = time.time()
        try:
            b = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'megam-probe'}), timeout=600).read()
            d = xr.open_dataset(io.BytesIO(b)); T = d['water_temp'].squeeze(); dep = d['depth'].values
            k50 = dep <= 50; t50 = float(T.sel(depth=dep[k50]).mean()); sst = T.isel(depth=0)
            res.append(dict(src=ex, label=lab, ok=True, bytes=len(b), s=round(time.time() - t0, 1), time=str(d['time'].values.ravel()[0]),
                            depths=len(dep), max_depth=float(dep.max()), shape=list(T.shape), t0_50m=round(t50, 2), sst_mean=round(float(sst.mean()), 2)))
            print(name, ex, 'OK', len(b), flush=True); break
        except Exception as e:
            res.append(dict(src=ex, label=lab, ok=False, err=repr(e)[:200], s=round(time.time() - t0, 1))); print(name, ex, 'FAIL', repr(e)[:120], flush=True)
    out[name] = res
os.makedirs('data/cyclone/wx', exist_ok=True); json.dump(out, open('data/cyclone/wx/hycom_probe.json', 'w'), indent=1)
