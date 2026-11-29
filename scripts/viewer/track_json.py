"""29 Nov: storm track overlay for the map viewer. python track_json.py FORECAST_NPZ HIND_JSON NAME OUT_DIR [REGION]
real = best-track positions from the past-storm test output (HIND_JSON 'real', hours from the start); model = the forecast's own low:
6-hourly sea-level-pressure minimum, searched within 300 km of the previous model position (first: within 300 km of the real start)."""
import sys, json, numpy as np
Z = np.load(sys.argv[1]); H = json.load(open(sys.argv[2])); NAME = sys.argv[3]; OUT = sys.argv[4]; REG = sys.argv[5] if len(sys.argv) > 5 else 'bay'
r = [x for x in H if x['name'] == NAME][0]; real = [[float(p[0]), float(p[1]), float(p[2]), p[3]] for p in r['real']]
lon = Z['lon'].astype(float); lat = Z['lat'].astype(float); hours = [float(h) for h in Z['hours']]; P = Z['mslp'].astype(np.float32)   # [t, lon, lat]
LO, LA = np.meshgrid(lon, lat, indexing='ij'); la, lo = real[0][1], real[0][2]; model = []
for k, h in enumerate(hours):
    d = np.hypot(LA - la, ((LO - lo + 180) % 360 - 180) * np.cos(np.radians(la))) * 111.2
    j = np.unravel_index(np.argmin(np.where(d <= 300, P[k], np.inf)), d.shape); la, lo = float(LA[j]), float(LO[j])
    model.append([h, round(la, 2), round(lo, 2), round(float(P[k][j]) / (100 if P[k][j] > 2000 else 1), 1)])
json.dump(dict(name=NAME, region=REG, real=real, model=model), open(f'{OUT}/track.json', 'w'))
print('track', NAME, len(real), 'real,', len(model), 'model points; model end', model[-1])
