"""Idealised beta-drift test (1 Dec, Tracks 5-why): resting standard atmosphere (rest_test.py), physics OFF, no DFI, one bogus vortex.
Textbook: a TC-like vortex on a resting beta plane drifts ~1-3 m/s north-westward (NH). python beta_test.py LIB_NPZ GRID HOURS LAT LON VMAX_KT [U15 FLAT]: U15 = solid-body zonal wind (m/s at 15N), balanced; FLAT 1 = no orography"""
import sys, datetime as dt, numpy as np
sys.path.insert(0, '.'); import mm2, landinit
import os
Z = ({k: np.load(os.path.join(sys.argv[1], k + '.npy'), mmap_mode='r') for k in ('f2','f3','lats','lons','levs','v2','v3')} if os.path.isdir(sys.argv[1]) else np.load(sys.argv[1])); GR = sys.argv[2]; H = int(sys.argv[3]); SLA, SLO, VK = float(sys.argv[4]), float(sys.argv[5]), float(sys.argv[6]); U15 = float(sys.argv[7]) if len(sys.argv) > 7 else 0.0; FLAT = len(sys.argv) > 8 and sys.argv[8] == '1'
V3 = [str(v) for v in Z['v3']]; V2 = [str(v) for v in Z['v2']]; levs = Z['levs'].astype(float); f2 = np.asarray(Z['f2'][0])
T0, LR, G, R = 288.15, 0.0065, 9.80665, 287.04
def t_std(p_hpa): return np.where(p_hpa > 226.32, T0 * (p_hpa / 1013.25) ** (R * LR / G), 216.65)
zs = f2[V2.index('geopotential_at_surface')] / G
if FLAT: zs = np.zeros_like(zs)
ps = 101325.0 * np.clip(1 - LR * zs / T0, 0.3, None) ** (G / (R * LR))
# solid-body zonal flow u = U0 cos(lat) (U0 = U15 / cos 15 deg), gradient-wind balanced: Phi = Phi0 - (a Omega U0 + U0^2 / 2) sin^2(lat),
# applied as a barotropic surface-pressure change dln ps = dPhi / (R T_surface) (temperature unchanged)
U0 = U15 / np.cos(np.radians(15.0)); A_E, OM = 6.371e6, 7.292e-5
latg = np.asarray(Z['lats'], float)[:, None] * np.ones((1, len(Z['lons'])))
dPhi = -(A_E * OM * U0 + U0 ** 2 / 2.0) * np.sin(np.radians(latg)) ** 2
ps = ps * np.exp(dPhi / (R * T0))
f3 = {v: np.array(Z['f3'][0, V3.index(v)]) for v in V3}
f3['temperature'][:] = t_std(levs)[:, None, None]; f3['specific_humidity'][:] = 0.0
f3['u_component_of_wind'][:] = (U0 * np.cos(np.radians(latg)))[None]; f3['v_component_of_wind'][:] = 0.0
pz = levs[:, None, None] * 100.0; f3['geopotential'][:] = np.where(levs[:, None, None] > 226.32,
    G * T0 / LR * (1 - (pz / 101325.0) ** (R * LR / G)), G * (11000.0 + R * 216.65 / G * np.log(22632.0 / pz))) + dPhi[None]
t0 = dt.datetime(2020, 1, 1)
M = mm2.Model(GR, 32, None, {'rd_si': 1, 'phys_off': True})
st, cr = M.init(f3, Z['levs'], Z['lats'], Z['lons'], ps, zs, f2[V2.index('sea_surface_temperature')], f2[V2.index('land_sea_mask')],
                storm=dict(lat=SLA, lon=SLO, vmax_kt=VK), when=t0, **landinit.land_kwargs(f2, V2))
M.build(t0)
out = M.run_wx(st, cr, H, 6)
la, lo = np.asarray(M.lat), np.asarray(M.lon); LO, LA = np.meshgrid(lo, la, indexing='ij')
c = (SLA, SLO); trk = []
for k in range(len(out['mslp'])):
    P = np.asarray(out['mslp'][k]); d = np.hypot(LA - c[0], ((LO - c[1] + 180) % 360 - 180) * np.cos(np.radians(c[0]))) * 111.2
    j = np.unravel_index(np.argmin(np.where(d <= 300, P, np.inf)), P.shape)
    c = (float(LA[j]), float(LO[j])); trk.append((6 * k, c[0], c[1], float(P[j]) / 100.0)); print('h %3d  %6.2fN %7.2fE  pmin %7.1f hPa' % trk[-1], flush=True)
def vec(a, b, dt_h):
    return np.array([((b[2] - a[2] + 180) % 360 - 180) * np.cos(np.radians((a[1] + b[1]) / 2)) * 111.2, (b[1] - a[1]) * 111.2]) / (dt_h * 3.6)
k12 = [t for t in trk if t[0] == 12][0]; kE = trk[-1]
v = vec(k12, kE, kE[0] - 12); hdg = (np.degrees(np.arctan2(v[0], v[1])) + 360) % 360
print('DRIFT 12-%d h: %.2f m/s toward %.0f deg (east %+.2f, north %+.2f m/s)' % (kE[0], np.hypot(*v), hdg, v[0], v[1]))
