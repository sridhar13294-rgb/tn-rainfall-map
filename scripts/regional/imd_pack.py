"""IMD 0.25 deg daily rain (days end 03 UTC) for the X1/X2 test storms, packed exactly like data/cases/*/imd_rain.npz (scripts/case_fetch.py):
rain [day, lat 7-15, lon 75.5-81.5] mm float32, below -1 -> NaN; lat, lon, days. One yearly IMD file per season, downloaded once.
usage: python scripts/regional/imd_pack.py [data/cyclone/testset_x1.json] [x1|all]     (needs imdlib; run on GitHub)
Folders: data/cases/<name>_<year>/ (named storms), data/cases/<sid>/ (unnamed). An existing file that covers the days is kept."""
import sys, os, json, datetime as D, collections, numpy as np
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')


def folder(e): return f"{e['name'].lower()}_{e['t0'][:4]}" if e['name'] != 'Unnamed' else e['sid']


def main(js, which):
    import imdlib as imd
    J = json.load(open(js)); S = J['x1'] + (J['x2_reserve_needs_R5_SID'] if which == 'all' else []); by = collections.defaultdict(list); log = {}
    for e in S:
        a = D.date.fromisoformat(e['t0'][:10]); b = a + D.timedelta(days=J['hours'] // 24 + 2); f = f'{ROOT}/data/cases/{folder(e)}/imd_rain.npz'
        need = {str(a + D.timedelta(days=k)) for k in range(1, J['hours'] // 24 + 2)}
        if os.path.exists(f) and need <= {str(x) for x in np.load(f)['days']}: log[folder(e)] = 'kept'; continue
        for y in {a.year, b.year}: by[y].append(e)
        e['_'] = (a, b, f, need)
    os.makedirs('/tmp/imd', exist_ok=True); part = collections.defaultdict(list)
    for y in sorted(by):
        try: ds = imd.get_data('rain', y, y, fn_format='yearwise', file_dir='/tmp/imd').get_xarray()
        except Exception as x:
            for e in by[y]: log[folder(e)] = f'IMD {y} failed: {repr(x)[:200]}'
            continue
        for e in by[y]:
            s = ds['rain'].sel(time=slice(str(e['_'][0] - D.timedelta(days=2)), str(e['_'][1])), lat=slice(7, 15), lon=slice(75.5, 81.5)).transpose('time', 'lat', 'lon')
            if len(s.time): part[folder(e)].append(s)
    for e in S:
        k = folder(e)
        if '_' not in e or not part[k]: continue
        v = np.concatenate([p.values for p in part[k]]).astype(np.float32); v[v < -1] = np.nan; days = [str(x)[:10] for p in part[k] for x in p.time.values]; miss = sorted(e['_'][3] - set(days))
        os.makedirs(os.path.dirname(e['_'][2]), exist_ok=True); np.savez_compressed(e['_'][2], rain=v, lat=part[k][0].lat.values, lon=part[k][0].lon.values, days=np.array(days))
        log[k] = f"saved {v.shape} max {float(np.nanmax(v)):.0f} mm" + (f'; MISSING {miss}' if miss else '')
    json.dump(log, open(ROOT + '/data/cases/testset_x1_imd_log.json', 'w'), indent=1); print(json.dumps(log, indent=1)); return log


if __name__ == '__main__': main(sys.argv[1] if len(sys.argv) > 1 else ROOT + '/data/cyclone/testset_x1.json', sys.argv[2] if len(sys.argv) > 2 else 'x1')
