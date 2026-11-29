"""Pack one MEGAM forecast (maps_run.py npz) into compact files for the map viewer.
python pack.py FORECAST_NPZ OUT_DIR
Each field becomes field_<name>.png: grey (8-bit) or R=high/G=low byte (16-bit), times stacked vertically, [time*lat, lon] with lat north->south and lon 0..360,
plus meta.json with the grid, times and per-field scaling (value = offset + scale * code)."""
import sys, os, json, datetime as dt, numpy as np
from PIL import Image
SRC, OUT = sys.argv[1], sys.argv[2]; os.makedirs(OUT, exist_ok=True)
Z = np.load(SRC); lon = Z['lon'].astype(float); lat = Z['lat'].astype(float); hours = Z['hours'].tolist()
init = str(Z['init']); order = np.argsort(-lat)                                                   # north to south
def grid(a): a = np.asarray(a, np.float32); return np.transpose(a, (0, 2, 1))[:, order, :]        # model [t, lon, lat] -> [t, lat, lon]
F = {}
def add(name, arr, lo, hi, bits=8, unit='', label=''):
    arr = np.clip(arr, lo, hi); n = 255 if bits == 8 else 65535; sc = (hi - lo) / n
    code = np.round((arr - lo) / sc).astype(np.uint8 if bits == 8 else np.uint16)
    T, NY, NX = code.shape; flat = code.reshape(T * NY, NX)                                       # times stacked vertically
    if bits == 8: img = Image.fromarray(flat, 'L')
    else: img = Image.fromarray(np.stack([(flat >> 8).astype(np.uint8), (flat & 255).astype(np.uint8), np.zeros_like(flat, np.uint8)], -1), 'RGB')
    img.save(os.path.join(OUT, f'field_{name}.png'), optimize=True); F[name] = dict(offset=lo, scale=sc, bits=bits, unit=unit, label=label)
kt = 1 / 0.5144
add('mslp', grid(Z['mslp']), 940, 1060, 16, 'hPa', 'Sea-level pressure')
add('z500', grid(Z['z500']) / 10, 500, 610, 16, 'dam', '500 hPa height')
add('z850', grid(Z['z850']) / 10, 100, 170, 16, 'dam', '850 hPa height')
for lev in ('850', '500', '200'):
    if f'u{lev}' in Z:
        add(f'u{lev}', grid(Z[f'u{lev}']) * kt, -160, 160, 8, 'kt'); add(f'v{lev}', grid(Z[f'v{lev}']) * kt, -160, 160, 8, 'kt')
add('u10', grid(Z['u10']) * kt, -120, 120, 8, 'kt'); add('v10', grid(Z['v10']) * kt, -120, 120, 8, 'kt')
add('t2', grid(Z['t2']) - 273.15, -50, 55, 8, '°C', '2 m temperature')
add('t850', grid(Z['t850']) - 273.15, -40, 40, 8, '°C', '850 hPa temperature')
if 't500' in Z: add('t500', grid(Z['t500']) - 273.15, -50, 5, 8, '°C', '500 hPa temperature')
for lev in ('850', '700', '500'):
    if f'rh{lev}' in Z: add(f'rh{lev}', np.clip(grid(Z[f'rh{lev}']) * 100, 0, 100), 0, 100, 8, '%', f'{lev} hPa relative humidity')
add('tcw', grid(Z['tcw']), 0, 80, 8, 'mm', 'Precipitable water')
rain = grid(Z['rain']); r6 = np.concatenate([np.zeros_like(rain[:1]), np.diff(rain, axis=0)], 0).clip(0)
add('rain6', r6, 0, 255, 16, 'mm', '6-h rain'); add('raintot', rain.clip(0), 0, 2000, 16, 'mm', 'Total rain since start')
r24 = np.stack([rain[i] - rain[max(0, i - 4)] for i in range(len(hours))]).clip(0); add('rain24', r24, 0, 600, 16, 'mm', '24-h rain')

SND = None
if 'snd_lat' in Z:                                                                                # sounding profiles (tap a point) in a box
    slat = Z['snd_lat'].astype(float); slon = Z['snd_lon'].astype(float); so = np.argsort(-slat)
    levs = sorted({int(k[5:]) for k in Z.files if k.startswith('snd_t') and k[5:].isdigit()}, reverse=True)
    def pack16(name, arr, lo, hi):
        arr = np.clip(np.nan_to_num(arr, nan=lo), lo, hi); sc = (hi - lo) / 65535; code = np.round((arr - lo) / sc).astype(np.uint16)
        flat = code.reshape(-1, code.shape[-1])
        Image.fromarray(np.stack([(flat >> 8).astype(np.uint8), (flat & 255).astype(np.uint8), np.zeros_like(flat, np.uint8)], -1), 'RGB').save(os.path.join(OUT, f'snd_{name}.png'), optimize=True)
        return dict(offset=lo, scale=sc)
    cube = lambda v: np.stack([np.transpose(np.asarray(Z[f'snd_{v}{L}'], np.float32), (0, 2, 1))[:, so, :] for L in levs], 1)   # [t, lev, lat, lon]
    SF = dict(t=pack16('t', cube('t'), 150, 330), q=pack16('q', cube('q'), 0, 0.03), u=pack16('u', cube('u') / 0.5144, -200, 200), v=pack16('v', cube('v') / 0.5144, -200, 200),
              ps=pack16('ps', np.transpose(np.asarray(Z['snd_ps'], np.float32) / 100.0, (0, 2, 1))[:, so, :], 400, 1100))
    SND = dict(levs=levs, lat=[round(x, 4) for x in slat[so]], lon=[round(x, 4) for x in slon], fields=SF)
meta = dict(model='MEGAM', grid={128: 'T42 (~310 km)', 256: 'T85 (~140 km)', 512: 'T170 (~78 km)'}.get(len(lon), f'{len(lon)} x {len(lat)}'), init=init, hours=hours, nlat=len(lat), nlon=len(lon), lat=[round(x, 4) for x in lat[order]],
            lon0=float(lon[0]), dlon=float(lon[1] - lon[0]), fields=F, snd=SND)
json.dump(meta, open(os.path.join(OUT, 'meta.json'), 'w'))
print('packed', init, len(hours), 'times', sum(os.path.getsize(os.path.join(OUT, f)) for f in os.listdir(OUT)) // 1024, 'KB')
