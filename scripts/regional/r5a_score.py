"""R5a score (registered 16 Dec 04:35 IST; ERA5 grid note 16 Dec 04:37): MSLP on the ERA5 points of 76-91 E x 6-19 N at
24/48/72 h: RMS(9 km use1 - 9 km use2) must be below RMS(global - ERA5) at each time; both runs finite.
usage: python r5a_score.py ERA5_CASE_NPZ LB_NPZ USE1_JSON USE1_MAPS USE2_JSON USE2_MAPS OUT"""
import sys, json, numpy as np
from scipy.interpolate import RegularGridInterpolator as RGI
ERA, LBF, J1, M1, J2, M2, OUT = sys.argv[1:8]
G_, RD = 9.80616, 287.04
E = np.load(ERA, allow_pickle=True)
def ev(k): return E[k].astype(np.float64) * float(E[k + '__scale']) + float(E[k + '__off'])
msl = ev('msl'); times = [str(t) for t in E['times']]; elat, elon = E['lat'].astype(float), E['lon'].astype(float)
LB = dict(np.load(LBF)); t0 = str(LB['t0']).replace('-', '').replace('T', '')
k0 = times.index(t0)
ELO, ELA = np.meshgrid(elon, elat)                                   # [lat, lon]
box = (ELO >= 76) & (ELO <= 91) & (ELA >= 6) & (ELA <= 19)
def glob_mslp(n):
    T, ps, zs = LB['T'][n], LB['ps'][n], LB['zs']
    m = ps * np.exp(G_ * zs / (RD * (T[-1] + 0.0065 * zs / 2))) / 100.0
    lat, lon = LB['lat'].astype(float), LB['lon'].astype(float)
    f = RGI((lon, lat), m, bounds_error=False, fill_value=np.nan); return f(np.stack([ELO[box], ELA[box]], -1))
def reg_mslp(maps, h):
    z = np.load(maps); lon = z['lon'][:, 0].astype(float); lat = z['lat'][0, :].astype(float)
    f = RGI((lon, lat), z[f'mslp_{h:03d}'].astype(float), bounds_error=False, fill_value=np.nan); return f(np.stack([ELO[box], ELA[box]], -1))
rms = lambda a: float(np.sqrt(np.nanmean(a ** 2)))
j1, j2 = json.load(open(J1)), json.load(open(J2))
fin = all(r['finite'] for r in j1['rec']) and all(r['finite'] for r in j2['rec'])
res = dict(finite=fin, rows=[])
for h in (24, 48, 72):
    e = msl[k0 + h // 6][box]; e = e / 100.0 if np.nanmean(e) > 2000 else e          # file in hPa (packed) or Pa
    n = int(round(h * 3600 / float(LB['dt'])))
    g = glob_mslp(n); r1, r2 = reg_mslp(M1, h), reg_mslp(M2, h)
    row = dict(h=h, rms_use1_use2=rms(r1 - r2), rms_global_era5=rms(g - e), rms_9km_era5=rms(r1 - e), n=int(box.sum()))
    row['ok'] = row['rms_use1_use2'] < row['rms_global_era5']; res['rows'].append(row)
res['PASS'] = bool(fin and all(r['ok'] for r in res['rows']))
print(json.dumps(res, indent=1)); json.dump(res, open(OUT, 'w'), indent=1)
